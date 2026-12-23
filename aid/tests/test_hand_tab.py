"""Tests of the tab 'In Exact invoeren' of the review page (aid/review/page.py; its list in aid/review/hand_list.py, its strings in
aid/review/i18n.py), through its handlers by name as the page holds them: no browser. The cases are made-up cases run as the runner
runs them, their changes prepared in <cases_root>/prepared, where the page of the review command reads the list."""
import html
import itertools
import json
import os
import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qsl, urlsplit

from aid.case import load_case
from aid.execution.by_hand import MARKS_FILE, changes, mark, open_changes
from aid.execution.ops import WriteOp
from aid.execution.writer import PREPARED_FILE, PreparedWriter, WriteLog, WriteLogEntry, undo_case
from aid.notify import list_link
from aid.pipeline import record_dispositions, run_case
from aid.po_store import PoStore
from aid.pricelist import store_current
from aid.review.hand_list import ids_of
from aid.review.i18n import STRINGS
from aid.review.page import _literal, _undo_choices, build_app, import_gradio
from aid.review.intake import INTAKE_FILE
from aid.runner import SET_ASIDE_REASON, _Loop, _pass, build_deps
from aid.settings import load_settings, update_settings_file
from aid.sources.mailbox import NO_ORDER_LINES
from aid.sources.upload import open_upload_case
from aid.tests.conftest import SETTINGS, deps, preprocess_file
from aid.tests.helpers import EXPORT_COLUMNS, shown_headings, skipped_headings

PO = {"MU08": "250108", "MU14": "250114"}             # MU08 prepares a price on PO line 1 and the article's price, MU14 a delivery date
SHOWN = ("tab", "intro", "rows", "block", "note", "seen")    # what each handler of the list gives, in the order of its outputs
NL, EN = STRINGS["nl"], STRINGS["en"]
LIST_HANDLERS = {"list_opened", "changes_entered", "changes_dropped", "block_entered", "hand_relabel", "copies_opened", "done_opened", "change_reopened",
                 "change_put_back"}
ROWS = ["Inkooporder 250108 (S08), regel 1 (KM-0801): prijs 12,50 → 12,70",
        "Inkooporder 250114 (S14), regel 1 (KM-1401): leverdatum 16-11-2026 → week 48 (2026): 23-11-2026 t/m 27-11-2026",
        "artikel KM-0801: nieuwe inkoopprijs 12,70 (geen vorige prijs in deze wijziging)"]

NOT_FOUND = " Niet gevonden in de export: code van de leverancier, valuta, eenheid."      # the sentence of what the export gave


def settings_file(tmp_path: Path, **values) -> Path:
    """A made-up settings file with relative folders, holding the tests' settings and the values given."""
    data = json.loads(SETTINGS.model_dump_json()) | {"cases_root": "cases", "po_store_root": "po_store", "watched_folder": "inbox",
                                                       "reader": "parser"} | values
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(data, indent=4), encoding="utf-8")
    return path


def tab_page(tmp_path: Path, madeup_out: Path, cases=("MU08", "MU14"), share: bool = False, file: bool = True,
             limit: Decimal | None = None, **values) -> tuple:
    """The review page on a made-up settings file (none when file is False) with the values given, the made-up cases given run before
    as the runner runs them, with the prepared writer into <cases_root>/prepared as the review command builds it: (the page, that
    folder, the Deps). With a limit, the page's store compares the totals with it instead of the tests' made-up limit."""
    path = settings_file(tmp_path, **values)
    settings = load_settings(path)
    prepared = settings.cases_root / "prepared"
    d = deps(tmp_path, madeup_out, writer=PreparedWriter(prepared)).model_copy(update={"settings": settings})
    for minute, name in enumerate(cases):
        case = open_upload_case(settings.cases_root, [madeup_out / f"{name}_conf.pdf"], PO[name], "confirmation", datetime(2026, 11, 12, 9, minute))
        record_dispositions(case, run_case(case, d))
    if limit is not None:
        d = d.model_copy(update={"store": PoStore(d.store.root, limit)})
    return build_app(d, settings_file=path if file else None, share=share), prepared, d


def handler(page, name: str):
    """The function of that name behind the page's listeners: one function, which more than one listener may call."""
    [found] = {f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == name}
    return found


def shown(page, name: str, *args) -> dict:
    """What a handler of the list gives, by name."""
    outputs = handler(page, name)(*args)
    assert len(outputs) == len(SHOWN)
    return dict(zip(SHOWN, outputs))


def value_of(listed: dict, words: str) -> str:
    """The value of the row of the list whose text holds the words."""
    [value] = [value for text, value in listed["rows"]["choices"] if words in text]
    return value


def hand_tab(page):
    gr = import_gradio()
    [tab] = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == NL["hand_tab"]]
    return tab


def inside(block) -> list:
    return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]


def test_the_label_counts_the_open_changes(tmp_path, madeup_out):
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    tab = hand_tab(page)                                      # as the page is built: the label without a number
    [refresh] = [block for block in inside(tab) if isinstance(block, gr.Button) and block.value == NL["refresh"]]
    [fill] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "list_opened"]
    assert sorted(fill.targets) == sorted([(page._id, "load"), (tab._id, "select"), (refresh._id, "click")])     # read again when selected
    listed = shown(page, "list_opened", "nl")
    assert listed["tab"] == {"__type__": "update", "label": "In Exact invoeren (3)"} and shown(page, "list_opened", "en")["tab"]["label"] == "Enter in Exact (3)"
    assert [text for text, _ in listed["rows"]["choices"]] == ROWS and listed["rows"]["value"] == []
    assert (listed["intro"], listed["note"]) == (NL["hand_intro"], "")
    price, date, article = (value_of(listed, words) for words in ("prijs 12,50", "leverdatum", "inkoopprijs"))
    assert listed["seen"] == {"po:250108": [price], "po:250114": [date], "articles": [article]}      # the rows shown, per block
    for change in open_changes(prepared):
        mark(prepared, change.ids, "entered", datetime(2026, 11, 12, 10, 0))
    listed = shown(page, "list_opened", "nl")
    assert listed["tab"]["label"] == "In Exact invoeren" and listed["rows"]["choices"] == [] and listed["block"]["choices"] == []
    assert listed["intro"] == f"{NL['hand_intro']}\n\n{NL['hand_nothing_attach_many'].format(n=2)}"    # the two confirmations still wait in Exact
    assert NL["hand_nothing"] == "Er is niets in te voeren. Nieuwe wijzigingen komen hier vanzelf na een controle of een besluit op Beoordelen."
    assert shown(page, "list_opened", "en")["intro"].endswith(f"\n\n{EN['hand_nothing_attach_many'].format(n=2)}")


def test_an_article_price_from_a_case_does_not_take_its_old_value_from_the_export(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=("MU08",))
    root = d.settings.cases_root
    exported = articles_export(tmp_path, "artikelen.csv", [["KM-0801", "Ring", "12,40"]])
    store_current(root, Path(exported), ARTICLE_COLUMNS, True, datetime(2026, 11, 11, 9), "S08")
    before = (prepared / PREPARED_FILE).read_bytes()
    [change] = [change for change in open_changes(prepared) if change.article_code == "KM-0801"]

    for language, expected in (
        ("nl", "artikel KM-0801: nieuwe inkoopprijs 12,70 (geen vorige prijs in deze wijziging)"),
        ("en", "article KM-0801: new purchase price 12.70 (no previous price recorded for this change)"),
    ):
        rows = shown(page, "list_opened", language)["rows"]["choices"]
        assert (expected, "+".join(change.ids)) in rows
    assert (change.old_value, change.new_value) == (None, "12.70")
    assert (prepared / PREPARED_FILE).read_bytes() == before


def test_ticked_rows_are_entered_or_dropped(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    root = d.settings.cases_root
    kept = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}       # the cases' files and the prepared rows
    listed = shown(page, "list_opened", "nl")
    price, date, article = (value_of(listed, words) for words in ("prijs 12,50", "leverdatum", "inkoopprijs"))
    entered = shown(page, "changes_entered", [price], "nl")
    assert entered["note"] == "1 wijziging verwerkt in de werklijst." and entered["tab"]["label"] == "In Exact invoeren (2)"
    assert [value for _, value in entered["rows"]["choices"]] == [date, article] and entered["rows"]["value"] == []
    dropped = shown(page, "changes_dropped", [date, article], "nl")
    assert dropped["note"] == "2 wijzigingen vervallen: de assistent vraagt er niet meer om." and dropped["tab"]["label"] == "In Exact invoeren"
    marks = [json.loads(line) for line in (prepared / MARKS_FILE).read_text(encoding="utf-8").splitlines()]
    assert [(line["entry_id"], line["mark"], line["at"], line["by"]) for line in marks] == [
        (ids_of(price)[0], "entered", "2026-11-12T09:00:00", "buyer"), (ids_of(date)[0], "dropped", "2026-11-12T09:00:00", "buyer"),
        (ids_of(article)[0], "dropped", "2026-11-12T09:00:00", "buyer")]                  # at the time of the page's clock
    # Nothing of a case changed, nor the prepared rows: the marks are the one file written. The review tab's own undo list is as it
    # was: it offers writes made in a system, and these changes were only prepared.
    assert {path: path.read_bytes() for path in kept} == kept
    assert sorted(path for path in root.rglob("*") if path.is_file() and path not in kept) == [prepared / MARKS_FILE]
    assert {path.name for path in kept if path.parent == prepared} == {PREPARED_FILE}
    for case_id in sorted(path.name for path in root.iterdir() if (path / "case.json").exists()):
        assert _undo_choices(load_case(root, case_id), NL) == []
    # the same in English, the three put back on the list first
    for value in (price, date, article):
        mark(prepared, ids_of(value), "reopened", datetime(2026, 11, 12, 11, 0))
    assert shown(page, "changes_entered", [price, date], "en")["note"] == "2 changes processed in the worklist."
    assert shown(page, "changes_dropped", [article], "en")["note"] == "1 change is dropped: the assistant no longer asks for it."
    assert [change.state for change in open_changes(prepared)] == []


def test_a_whole_block_is_entered(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    [price] = [change for change in open_changes(prepared) if change.kind == "po_line_price"]
    # a second change of PO 250108, the quantity of line 2, prepared for the same case as a close of the review page prepares it
    PreparedWriter(prepared).apply(WriteOp(kind="po_line_quantity", po_number="250108", version=1, line_id="2", old_value="50", new_value="60"),
                                   price.case_ids[0], "B01", {}, datetime(2026, 11, 12, 9, 30))
    listed = shown(page, "list_opened", "nl")
    assert listed["block"]["choices"] == [("Inkooporder 250108 (S08)", "po:250108"), ("Inkooporder 250114 (S14)", "po:250114"),
                                          ("Artikelprijzen", "articles")]
    assert (listed["block"]["value"], listed["block"]["label"]) == (None, "Inkooporder of artikelprijzen") and listed["tab"]["label"] == "In Exact invoeren (4)"
    done = shown(page, "block_entered", "po:250108", listed["seen"], "nl")
    assert done["note"] == "2 wijzigingen verwerkt in de werklijst." and done["tab"]["label"] == "In Exact invoeren (2)"
    assert [choice for choice, _ in done["block"]["choices"]] == ["Inkooporder 250114 (S14)", "Artikelprijzen"]
    assert [change.kind for change in open_changes(prepared)] == ["article_price", "po_line_date"]   # the article's price is a block of its own
    assert shown(page, "block_entered", "articles", done["seen"], "en")["note"] == "1 change processed in the worklist."
    gone = shown(page, "block_entered", "po:250108", listed["seen"], "nl")                          # pressed again in a tab not read again
    assert gone["note"] == ("Order 250108, regel 1: niet afgevinkt. Deze regel was al in een ander venster afgehandeld.\n\n"
                            "Order 250108, regel 2: niet afgevinkt. Deze regel was al in een ander venster afgehandeld.")
    assert gone["tab"]["label"] == "In Exact invoeren (1)"


def test_nothing_ticked_writes_nothing(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    for language, nothing in (("nl", []), ("en", None)):
        strings = STRINGS[language]
        for name in ("changes_entered", "changes_dropped"):
            result = shown(page, name, nothing, language)
            assert result["note"] == strings["hand_tick_first"] and result["tab"]["label"] == strings["hand_tab_count"].format(n=3)
        assert shown(page, "block_entered", None if language == "nl" else "", {}, language)["note"] == strings["hand_choose_first"]
    assert (NL["hand_tick_first"], EN["hand_tick_first"]) == ("Selecteer eerst één of meer regels.", "Select one or more rows first.")
    assert not (prepared / MARKS_FILE).exists() and len(open_changes(prepared)) == 3


def test_the_query_selects_the_tab(tmp_path, madeup_out):
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    [tabs] = [block for block in page.blocks.values() if isinstance(block, gr.Tabs) and "page-tabs" in (block.elem_classes or [])]
    assert [(tab.label, tab.id) for tab in tabs.children] == [(NL["review_tab"], "beoordelen"), (NL["hand_tab"], "invoeren"),
                                                              (NL["overview_tab"], "overzicht"), (NL["pricelist_tab"], "prijslijst"),
                                                              (NL["files_tab"], "bestanden"), (NL["settings_tab"], "instellingen")]
    [load] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "opened"]
    assert load.targets == [(page._id, "load")] and load.outputs[-1] is tabs
    link = list_link(d.settings)                              # the digest's link, read as the page reads the query of its address
    assert link == "http://localhost:7860/?tab=invoeren"
    case, wanted, selected = load.fn("nl", SimpleNamespace(query_params=dict(parse_qsl(urlsplit(link).query))))
    assert selected == {"__type__": "update", "selected": "invoeren"}
    assert "value" not in case and wanted is None
    for query in ({}, {"tab": "instellingen"}, {"tab": "Invoeren"}, {"case": "250108_20261112T090000"}):
        assert load.fn("nl", SimpleNamespace(query_params=query))[2] == {"__type__": "update"}, query


def test_the_tab_offers_nothing_on_a_share_link(tmp_path, madeup_out):
    for share, file, key in ((True, True, "settings_share"), (False, False, "settings_no_file")):
        page, prepared, d = tab_page(tmp_path / key, madeup_out, share=share, file=file)
        tab = hand_tab(page)
        assert [type(child).__name__ for child in tab.children] == ["Markdown"] and tab.children[0].value == NL[key]
        assert not {getattr(f.fn, "__name__", "") for f in page.fns.values()} & LIST_HANDLERS
        [relabel] = [f.fn for f in page.fns.values() if tab in f.outputs]
        assert relabel("en") == (EN[key], {"__type__": "update", "label": "Enter in Exact"}), key
    assert NL["settings_share"] == "Niet beschikbaar op een openbare link"
    own = tab_page(tmp_path / "own", madeup_out)[0]                                         # the page of this PC has them all
    assert LIST_HANDLERS <= {getattr(f.fn, "__name__", "") for f in own.fns.values()}


# --- what the brief's tests above leave to the tab: the lines under the intro, the language, the controls and the texts ---

def test_the_tab_says_how_many_lines_could_not_be_read(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    with open(prepared / PREPARED_FILE, "ab") as f:
        f.write(b"9f0e1d2c,250108_20261112T090000,250108,1,2,,po_line_quan")             # the last line, cut while it is written
    listed = shown(page, "list_opened", "nl")
    assert listed["intro"] == f"{NL['hand_intro']}\n\n1 regel van de lijst kon niet worden gelezen; vernieuw de lijst over een minuut."
    assert listed["tab"]["label"] == "In Exact invoeren (3)"                                # the lines around it are read
    (prepared / MARKS_FILE).write_text('{"entry_id": "9f0e", "mark": "ent', encoding="utf-8")
    assert shown(page, "list_opened", "en")["intro"].endswith("\n\n2 lines of the list could not be read; refresh the list in a minute.")
    assert shown(page, "list_opened", "nl")["intro"].endswith("\n\n2 regels van de lijst konden niet worden gelezen; vernieuw de lijst over een minuut.")


def test_a_file_of_the_list_that_cannot_be_opened_leaves_the_tab_as_it_was_with_a_note(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "nl")
    price = value_of(listed, "prijs 12,50")
    (prepared / MARKS_FILE).mkdir()                                  # a folder where the marks belong: the file cannot be opened
    same = {"__type__": "update"}
    for name, args in (("list_opened", ("nl",)), ("changes_entered", ([price], "nl")), ("changes_dropped", ([price], "nl")),
                       ("block_entered", ("po:250108", listed["seen"], "nl"))):
        result = shown(page, name, *args)
        assert result["note"] in [NL["settings_failed"].format(code=code) for code in ("IsADirectoryError", "PermissionError")], name
        assert result["tab"] == {"__type__": "update", "label": "In Exact invoeren (?)"}, name          # not a list with nothing to enter
        assert [result[part] for part in ("intro", "rows", "block", "seen")] == [same] * 4, name
    relabelled = handler(page, "hand_relabel")("en", [price], None)
    assert relabelled[0] == {"__type__": "update", "label": "Enter in Exact (?)"} and relabelled[4].startswith("This did not work (")
    assert relabelled[6] == {"__type__": "update", "value": "Refresh the list"}


def test_a_list_that_cannot_be_understood_has_a_sentence_of_its_own(tmp_path, madeup_out):
    """Task 43, the second review round, W22 (the check's finding 9): a prepared_changes.csv that was saved from a spreadsheet with
    another separator cannot be understood. The tab says so in a sentence a buyer can act on, without the class name of the
    error: the file was changed outside the assistant, and whom to tell. The rows stay as they were and the label shows "(?)".
    A file that cannot be opened keeps the page's own note with the class of the error (the test above)."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "nl")
    price = value_of(listed, "prijs 12,50")
    rows = prepared / PREPARED_FILE
    good = rows.read_bytes()
    rows.write_bytes(good.replace(b",", b";"))
    sentence = ("De lijst In Exact invoeren kan niet worden gelezen: het bestand is buiten de assistent gewijzigd. Geef dit door aan de "
                "onderzoeker.")
    same = {"__type__": "update"}
    for name, args in (("list_opened", ("nl",)), ("changes_entered", ([price], "nl")), ("changes_dropped", ([price], "nl")),
                       ("block_entered", ("po:250108", listed["seen"], "nl"))):
        result = shown(page, name, *args)
        assert result["note"] == sentence == NL["hand_list_changed"], name
        assert result["tab"] == {"__type__": "update", "label": "In Exact invoeren (?)"}, name
        assert [result[part] for part in ("intro", "rows", "block", "seen")] == [same] * 4, name
    relabelled = handler(page, "hand_relabel")("en", [price], None)
    assert relabelled[4] == ("The list Enter in Exact cannot be read: the file was changed outside the assistant. Pass this on to the "
                             "researcher.")
    assert rows.read_bytes() == good.replace(b",", b";")                         # the page wrote nothing to it
    rows.write_bytes(good)
    again = shown(page, "list_opened", "nl")
    assert again["tab"]["label"] == listed["tab"]["label"] and "kan niet worden gelezen" not in str(again["note"])
    assert (NL["hand_tab_unread"], EN["hand_tab_unread"]) == ("In Exact invoeren (?)", "Enter in Exact (?)")


def test_an_order_above_the_authorization_shows_the_hint_and_no_amount(tmp_path, madeup_out):
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out, limit=Decimal("100.13"))         # PO 250114 (272.40) above it, PO 250108 (58.50) not
    listed = shown(page, "list_opened", "nl")
    assert listed["intro"] == f"{NL['hand_intro']}\n\n**Inkooporder 250114 (S14)** {NL['hand_hint']}"
    assert [text for text, _ in listed["rows"]["choices"]] == ROWS and [label for label, _ in listed["block"]["choices"]][1] == "Inkooporder 250114 (S14)"
    english = shown(page, "list_opened", "en")["intro"]
    assert english.endswith("**Purchase order 250114 (S14)** Note: after this change the purchase order must be approved again.")
    seen = json.dumps([listed, english], default=str)
    assert not [amount for amount in ("100.13", "100,13", "272.4", "272,4", "58.5", "58,5") if amount in seen]
    config = json.dumps(page.config, default=str)                                          # the page as the browser gets it
    assert "100.13" not in config and "100,13" not in config
    assert [block for block in inside(hand_tab(page)) if isinstance(block, gr.Markdown) and "100" in str(block.value)] == []


def test_switching_the_language_relabels_the_tab_and_keeps_what_is_ticked(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    price = value_of(shown(page, "list_opened", "nl"), "prijs 12,50")
    (tab, intro, rows, block, note, seen, refresh, entered_above, dropped_above,
     whole, tick_all, tick_none) = handler(page, "hand_relabel")("en", [price, "gone"], "po:250114")
    assert tab == {"__type__": "update", "label": "Enter in Exact (3)"} and (intro, note) == (EN["hand_intro"], "")
    assert [text for text, _ in rows["choices"]][0] == "Purchase order 250108 (S08), line 1 (KM-0801): price 12.50 → 12.70"
    assert rows["value"] == [price] and (block["value"], block["label"]) == ("po:250114", "Purchase order or article prices")   # a row no longer listed is let go
    assert seen["po:250108"] == [price]
    assert [update["value"] for update in (refresh, entered_above, dropped_above, whole, tick_all, tick_none)] == [
        "Refresh the list", "Enter in Exact (1)", "Do not enter (1)", "Enter group", "Select all", "Clear selection"]
    assert entered_above["interactive"] is True and dropped_above["interactive"] is True
    empty_relabel = handler(page, "hand_relabel")("nl", [], "po:999")
    assert empty_relabel[3]["value"] is None
    assert (empty_relabel[7], empty_relabel[8]) == (
        {"__type__": "update", "value": NL["hand_entered"], "interactive": False},
        {"__type__": "update", "value": NL["hand_dropped"], "interactive": False},
    )


def test_the_tab_is_wired_as_the_page_shows_it(tmp_path, madeup_out):
    """The tab's fixed controls in their order, and the trigger, the inputs and the outputs of each of its handlers: every press reads
    the list again and shows it. Each control exists when the page is built, none inside a rendered function, and the buttons stand
    outside the rows."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    tab = hand_tab(page)
    language = [block for block in page.blocks.values() if isinstance(block, gr.Radio) and block.label == NL["language"]][0]

    [fill] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "list_opened"]
    state = fill.outputs[-1]

    def name(component) -> str:
        if component is tab:
            return "tab"
        if component is language:
            return "language"
        if component is state:
            return "seen"
        if isinstance(component, gr.Button):
            return f"button {component.value}"
        return getattr(component, "label", None) or getattr(component, "elem_id", None) or type(component).__name__

    def bound(fn_name: str) -> tuple:
        [f] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == fn_name]
        return (sorted((name(page.blocks[block]) if block != page._id else "page", event) for block, event in f.targets),
                [name(component) for component in f.inputs], [name(component) for component in f.outputs])

    order = [name(block) for block in inside(tab) if isinstance(block, (gr.Markdown, gr.Button, gr.CheckboxGroup, gr.Dropdown))]
    entered, dropped, whole, refresh = (f"button {NL[key]}" for key in ("hand_entered", "hand_dropped", "hand_block_entered", "refresh"))
    chooser = "Inkooporder of artikelprijzen"                                   # the dropdown of the blocks
    tick_all, tick_none = (f"button {NL[key]}" for key in ("hand_tick_all", "hand_tick_none"))    # every row ticked, or none
    assert order[:11] == ["hand-intro", refresh, "hand-new", tick_all, tick_none, entered, dropped, "hand-note", "hand-rows", chooser,
                          whole]                                              # the pair above with its answer, and none under the rows
    # the press for one price list (Task 42), the press that takes its prices off again, and where the sheet to type from stands (the
    # download button itself is no gr.Button)
    assert order[11:15] == ["Prijslijst", f"button {NL['hand_pricelist_entered']}", f"button {NL['pricelist_not_entered']}",
                            "hand-pricelist-download-note"]
    # the tasks of the price lists (18 December 2026), above the two sections under the list: heading, buttons, a tick box per task
    assert order[15:20] == ["price-todo-summary", "button Alle taken selecteren", "button Taakselectie wissen",
                            "button Geselecteerde taken afronden", "price-todo-items"]
    assert order[20:] == ["hand-confirmations", "hand-done", "Afgehandelde wijziging", f"button {NL['hand_reopen']}",
                          f"button {NL['hand_put_back']}", "hand-done-note",
                          f"button {NL['blk_undo_last']}", f"button {NL['blk_open_folder']}"]  # the two sections of Task 35 under the list, then the
    # two buttons of the blocks (switch hand_helpers), which the style shows only with them
    listed = ["tab", "hand-intro", "hand-rows", chooser, "hand-note", "seen"]
    assert bound("list_opened") == (sorted([("page", "load"), ("tab", "select"), (refresh, "click")]), ["language"], listed)
    assert bound("changes_entered") == ([(entered, "click")], ["hand-rows", "language"], listed)
    assert bound("changes_dropped") == ([(dropped, "click")], ["hand-rows", "language"], listed)
    assert bound("block_entered") == ([(whole, "click")], [chooser, "seen", "language"], listed)
    assert bound("hand_relabel") == ([("language", "change")], ["language", "hand-rows", chooser],
                                     [*listed, refresh, entered, dropped, whole, tick_all, tick_none])
    [rows] = [block for block in inside(tab) if isinstance(block, gr.CheckboxGroup) and block.elem_id == "hand-rows"]
    assert rows.show_label is False and rows.choices == [] and isinstance(tab.parent, gr.Tabs) and rows.elem_classes == ["hand-rows"]
    # one tick box under the other: a style rule given to the page through the head of an HTML block of the tab, for the group's class
    # (the other HTML block of the tab carries the copy buttons of the rows: test_each_row_has_its_copy_buttons_on_the_page)
    [style] = [block for block in inside(tab) if isinstance(block, gr.HTML) and block.elem_id not in ("hand-copy", "hand-table",
                                                                                                "hand-confirmations-table")]   # round 2: the tables
    assert ".hand-rows .wrap" in style.head and "flex-direction: column" in style.head and style.head.startswith("<style>")
    # a list without a row is not drawn as an empty bar under the pair: the rule hides it, and leaves it in the page for the script of
    # the copy buttons, which looks for it there
    assert ".form:has(> .block.hand-rows):not(:has(input)) { display: none; }" in style.head


def copy_data(element: str) -> tuple[dict, str, str]:
    """What the element of the copy buttons carries for the page's script: the buttons of each row by the value of its tick box, and
    the two lines of a press."""
    [(rows, copied, failed)] = re.findall(r'<div id="hand-copy-data" hidden data-rows="([^"]*)" data-copied="([^"]*)" data-failed="([^"]*)" '
                                          r'data-done="[^"]*" data-not-done="[^"]*"></div>', element)
    return json.loads(html.unescape(rows)), html.unescape(copied), html.unescape(failed)


def copies_of(page, language: str):
    """What copies_opened gives, which the page binds to the list's own triggers and after each press: any of them, the same function."""
    return [f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "copies_opened"][0](language)


def test_each_row_has_its_copy_buttons_on_the_page(tmp_path, madeup_out):
    """Behind each row of the list the page puts copy buttons, so that the buyer pastes into Exact what the row asks instead of
    typing it: the order number, the article and the new value. copies_opened gives them to the page's script in a hidden element,
    by the value of each row's tick box, in the page's language; a week is no date to paste, so that row offers its order and its
    article only. The element, with the line that says what a press copied, stands in the column of the two buttons at the top,
    which stays in view while a long list scrolls, so that the buyer sees the line wherever the press was."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "nl")
    price, date, article = (value_of(listed, words) for words in ("prijs 12,50", "leverdatum", "inkoopprijs"))
    element = copies_of(page, "nl")
    rows, copied, failed = copy_data(element)
    assert rows == {
        price: [["250108", "Kopieer 250108", "Kopieer 250108, inkoopordernummer"], ["KM-0801", "Kopieer KM-0801", "Kopieer KM-0801, artikelcode"],
                ["12,70", "Kopieer 12,70", "Kopieer 12,70, nieuwe waarde"]],
        date: [["250114", "Kopieer 250114", "Kopieer 250114, inkoopordernummer"], ["KM-1401", "Kopieer KM-1401", "Kopieer KM-1401, artikelcode"]],
        article: [["KM-0801", "Kopieer KM-0801", "Kopieer KM-0801, artikelcode"], ["12,70", "Kopieer 12,70", "Kopieer 12,70, nieuwe waarde"]]}
    assert (copied, failed) == ("Gekopieerd: {text}", "Kopiëren is niet gelukt. Typ {text} over in Exact.") == (NL["hand_copied"], NL["hand_copy_failed"])
    assert 'data-done="Gekopieerd" data-not-done="Niet gekopieerd"' in element       # the word the pressed button shows for a moment
    assert element.endswith('<p id="hand-copy-said" role="status" aria-live="polite"></p>')        # read out as it changes, the focus left alone
    english_element = copies_of(page, "en")
    english, copied, failed = copy_data(english_element)
    assert english[price] == [["250108", "Copy 250108", "Copy 250108, purchase order number"], ["KM-0801", "Copy KM-0801", "Copy KM-0801, item code"],
                              ["12.70", "Copy 12.70", "Copy 12.70, new value"]]
    assert (copied, failed) == ("Copied: {text}", "Copying did not work. Type {text} into Exact.")
    assert 'data-done="Copied" data-not-done="Not copied"' in english_element
    # the element stands in the column that stays in view, under the answer of the two buttons, as the page is built: empty of rows,
    # in Dutch, and without a box of its own
    tab = hand_tab(page)
    parts = inside(tab)
    [carrier] = [block for block in parts if isinstance(block, gr.HTML) and block.elem_id == "hand-copy"]
    [column] = [block for block in parts if getattr(block, "elem_id", None) == "hand-actions"]
    assert column.children[-1] is carrier and column.children[-2].elem_id == "hand-note"
    assert copy_data(carrier.value) == ({}, NL["hand_copied"], NL["hand_copy_failed"])
    assert (carrier.container, carrier.padding, carrier.js_on_load, carrier.visible) == (False, False, None, True)
    # a row that left the list has no buttons any more
    shown(page, "changes_entered", [price], "nl")
    assert set(copy_data(copies_of(page, "nl"))[0]) == {date, article}
    # a text of a document stands inside its attribute whatever it holds: a code with a quote, an angle and an ampersand
    odd = 'KM"<b>&\'x'
    made = PreparedWriter(prepared).apply(WriteOp(kind="article_price", po_number="250108", version=1, article_code=odd, new_value="3.00"),
                                          "250108_20261112T090000", "R04", {}, datetime(2026, 11, 12, 9, 30))
    element = copies_of(page, "nl")
    assert copy_data(element)[0][made.entry_id][0] == [odd, f"Kopieer {odd}", f"Kopieer {odd}, artikelcode"]
    assert "<b>" not in element and odd not in element                       # the code stands escaped: read back whole, never as markup
    # a list that cannot be read leaves the buttons as they were, as it leaves the rows
    (prepared / PREPARED_FILE).write_bytes((prepared / PREPARED_FILE).read_bytes().replace(b",", b";"))
    assert copies_of(page, "nl") == {"__type__": "update"}


def test_the_copy_buttons_are_read_again_with_the_list(tmp_path, madeup_out):
    """copies_opened runs when the page loads, when the tab is selected, with "Lijst vernieuwen", when the language switches, and
    after each press of the tab that can change the list, so that the buttons belong to the rows shown."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    language = [block for block in page.blocks.values() if isinstance(block, gr.Radio) and block.label == NL["language"]][0]
    [carrier] = [block for block in page.blocks.values() if isinstance(block, gr.HTML) and block.elem_id == "hand-copy"]
    fills = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "copies_opened"]
    assert all(f.outputs == [carrier] and f.inputs == [language] and f.show_progress == "hidden" for f in fills)
    [list_fill] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "list_opened"]
    triggered = sorted(target for f in fills for target in f.targets if target[0] is not None)
    assert triggered == sorted([*list_fill.targets, (language._id, "change")])
    # the read that shares the language switch skips the queue, so that the switch is no slower for it; a read after a press keeps it
    assert [f.queue for f in fills if f.targets != [(None, "then")]] == [False] and all(f.queue for f in fills if f.targets == [(None, "then")])
    presses = {"changes_entered", "changes_dropped", "block_entered", "pricelist_entered", "pricelist_not_entered", "change_reopened",
               "change_put_back", "last_undone"}
    after = sorted(f.trigger_after for f in fills if f.targets == [(None, "then")])
    assert after == sorted(key for key, f in page.fns.items() if getattr(f.fn, "__name__", "") in presses) and len(after) == 8


def test_the_pages_script_draws_the_copy_buttons_and_the_style_gives_them_their_place():
    """The buttons are drawn in the browser by the page's load script (aid/review/look.py, PAGE_JS), which reads the hidden element
    and puts a holder with the buttons after each tick box by the box's name, the value of its row; a press copies the button's text
    through the browser's clipboard, never ticks the row, says what it copied in the line that stays in view, and shows the word
    "Gekopieerd" or "Niet gekopieerd" on the button itself for a moment. The style puts each row and its buttons on one line, in the
    look of the page's small secondary buttons, and lets both give way in a narrow window. Without the script the list is as it
    was. No test here runs a browser: this one pins the parts of the script and the style, and aid/tests/check_copy_buttons.js is
    the check in a real browser, run by hand on the made-up set (its head says how) before a change of the script is merged."""
    from aid.review import look
    script, css = look.PAGE_JS, look.PAGE_CSS
    for part in ("getElementById('hand-copy-data')", "#hand-rows [data-testid=\"checkbox-group\"]", "dataset.rows", "classList.add('hand-copies')",
                 "(box.querySelector('input') || {}).name", "box.after(holder)", "button.dataset.copy = text", "button.textContent = words",
                 "navigator.clipboard.writeText", "document.execCommand('copy')", "event.preventDefault()", "getElementById('hand-copy-said')",
                 "attributeFilter: ['name', 'data-rows']", "setAttribute('aria-label'", "button.type = 'button'",
                 "words.split('{text}').join(", "button.focus({ preventScroll: true })", "clearTimeout(button.copiedTimer)",
                 "data.dataset.done : data.dataset.notDone"):
        assert part in script, part
    assert "innerHTML" not in script and "http" not in script                   # a text of a document is never read as markup; no address
    assert ".replace('{text}'" not in script                                     # nor as a pattern: a code may hold a dollar sign
    assert Path("aid/tests/check_copy_buttons.js").is_file()
    for rule in (".block.hand-rows input, .hand-copy button { scroll-margin-top: 148px; }",
                 ".block.hand-rows .wrap label { font-size: 14px; line-height: 20px; }",
                 ".block.hand-rows .wrap.hand-copies { display: grid; grid-template-columns: minmax(0, max-content) minmax(0, max-content); "
                 "justify-content: start; align-items: center; gap: 8px 12px; padding-right: 4px; }",
                 ".hand-copy { display: flex; flex-wrap: wrap; gap: 8px; }",
                 f".hand-copy button {{ min-height: 32px; max-width: 100%; padding: 4px 12px; font-size: 14px; line-height: 20px; "
                 f"font-weight: 600; color: {look.INK}; background: {look.SURFACE}; border: 1px solid {look.CONTROL}; border-radius: 4px; "
                 "cursor: pointer; text-align: left; overflow-wrap: break-word; }",
                 f".hand-copy button:hover {{ background: {look.SURFACE_2}; border-color: {look.MUTED}; }}",
                 f".hand-copy button.copied {{ color: {look.TONES['done'].text}; background: {look.TONES['done'].tint}; "
                 f"border-color: {look.TONES['done'].mark}; }}",
                 f".hand-copy button.refused {{ color: {look.TONES['problem'].text}; background: {look.TONES['problem'].tint}; "
                 f"border-color: {look.TONES['problem'].mark}; }}",
                 "#hand-copy, #hand-copy .html-container { margin: 0; padding: 0; }",
                 f"#hand-copy-said {{ margin: 0; font-size: 14px; line-height: 20px; font-weight: 600; "
                 f"color: {look.TONES['done'].text}; }}",
                 "#hand-copy-said:not(:empty) { margin-top: 8px; }",
                 f"#hand-copy-said.refused {{ color: {look.TONES['problem'].text}; }}"):
        assert rule in css, rule


def test_the_documents_say_what_the_copy_buttons_do():
    """The manual's section 2.6, its Dutch guide for the buyer, the README and the page's own description name the copy buttons with
    the page's words: what each copies, that a press ticks nothing, the line of what was copied, the row without a value to paste,
    and that pasting into Exact depends on how the virtual application is set up."""
    section = " ".join(manual_sections()["2.6"].split())
    for sentence in ('**Copying.** Behind each row stand buttons that copy what the row asks, so that you paste it into Exact (Ctrl+V) and do not type it',
                     '"Kopieer 250108" copies the order number, "Kopieer KM-0801" the article code of the line and "Kopieer 12,70" the new value.',
                     "The words on a button are the text it copies, in the form the row shows",
                     'A press ticks nothing and changes nothing: the line under the two buttons at the top, which stays in view while the '
                     'list scrolls, says what was copied, "Gekopieerd: 12,70", and the button itself reads "Gekopieerd" for a moment.',
                     "A row whose new value is a week or a range of days has no button for the value, because you choose the day",
                     f'When the browser gives the page no clipboard, the line says "{NL["hand_copy_failed"].format(text="12,70")}" and the '
                     'button reads "Niet gekopieerd".',
                     "Exact is opened as a virtual application (section 3.10): whether a text copied in the browser can be pasted there "
                     "depends on how that application is set up, so try it once."):
        assert sentence in section, sentence
    assert section.index("**The list.**") < section.index("**Copying.**") < section.index("**Ticking.**")
    manual = " ".join(Path("aid/MANUAL.md").read_text(encoding="utf-8").split())
    for sentence in ('Achter elke regel staan knoppen die kopiëren wat u in Exact invoert: "Kopieer 250108" kopieert het ordernummer, '
                     '"Kopieer KM-0801" de artikelcode en "Kopieer 12,70" de nieuwe waarde; plak de tekst in Exact met Ctrl+V.',
                     'Zo\'n knop vinkt niets aan: onder de twee knoppen bovenaan staat wat er gekopieerd is, bijvoorbeeld "Gekopieerd: '
                     '12,70", en op de knop zelf staat even "Gekopieerd".',
                     'Komt de tekst niet in Exact aan, typ hem dan over: Exact draait in een eigen venster, dat een gekopieerde tekst niet '
                     'altijd overneemt.',
                     'Staat er "Kopiëren is niet gelukt. Typ 12,70 over in Exact.", typ de waarde dan ook over.',
                     "Is de nieuwe waarde een week of een periode, dan is er geen knop voor de waarde en kiest u de dag zelf."):
        assert sentence in manual, sentence
    readme = " ".join(Path("aid/README.md").read_text(encoding="utf-8").split())
    assert ("with buttons behind it that copy the order number, the article code and the new value for pasting into Exact, to tick "
            "as entered or as not to enter") in readme
    from aid.review import page as page_module
    described = " ".join(page_module.__doc__.split())
    assert ('behind each row its copy buttons, "Kopieer 250108", "Kopieer KM-0801" and "Kopieer 12,70", which copy the order number, the '
            "article code and the new value for pasting into Exact and tick nothing") in described
    assert (NL["hand_copy"].format(text="250108"), NL["hand_copied"].format(text="12,70")) == ("Kopieer 250108", "Gekopieerd: 12,70")
    assert (NL["hand_copy_done"], NL["hand_copy_not_done"]) == ("Gekopieerd", "Niet gekopieerd")


def test_the_texts_of_the_tab_in_both_languages():
    hand = {key for key in NL if key.startswith("hand_")}
    assert hand == {key for key in EN if key.startswith("hand_")}
    brief = {"hand_tab": ("In Exact invoeren", "Enter in Exact"), "hand_tab_count": ("In Exact invoeren ({n})", "Enter in Exact ({n})"),
             "hand_intro": ("Er is nog geen verbinding met Exact. Voer de wijzigingen zelf in Exact in, selecteer ze hier en klik op In Exact invoeren.",
                            "There is no connection to Exact yet. Enter the changes in Exact yourself, select them here and click Enter in Exact."),
             "hand_nothing": ("Er is niets in te voeren. Nieuwe wijzigingen komen hier vanzelf na een controle of een besluit op Beoordelen.",
                              "There is nothing to enter. New changes appear here automatically after a check or a decision on Review."),
             "hand_done_empty": ("Nog geen wijzigingen verwerkt in de laatste 14 dagen.",
                                 "No changes processed in the last 14 days yet."),
             "hand_block_po": ("Inkooporder {number} ({supplier})", "Purchase order {number} ({supplier})"),
             "hand_block_articles": ("Artikelprijzen", "Article prices"),
             "hand_row:po_line_price": ("regel {line} ({item}): prijs {old} → {new}", "line {line} ({item}): price {old} → {new}"),
             "hand_row:po_line_date": ("regel {line} ({item}): leverdatum {old} → {new}", "line {line} ({item}): delivery date {old} → {new}"),
             "hand_row:po_line_quantity": ("regel {line} ({item}): aantal {old} → {new}", "line {line} ({item}): quantity {old} → {new}"),
             "hand_row:article_price": ("artikel {item}: inkoopprijs {old} → {new}", "article {item}: purchase price {old} → {new}"),
             "hand_unknown": ("onbekend", "unknown"),
             "hand_hint": ("Let op: na deze wijziging moet de inkooporder opnieuw gefiatteerd worden.",
                           "Note: after this change the purchase order must be approved again."),
             "hand_entered": ("In Exact invoeren", "Enter in Exact"),
             "hand_entered_count": ("In Exact invoeren ({n})", "Enter in Exact ({n})"),
             "hand_dropped": ("Niet invoeren", "Do not enter"),
             "hand_dropped_count": ("Niet invoeren ({n})", "Do not enter ({n})"),
             "hand_block_entered": ("Groep invoeren", "Enter group"),
             "hand_block": ("Inkooporder of artikelprijzen", "Purchase order or article prices"),
             "hand_tick_first": ("Selecteer eerst één of meer regels.", "Select one or more rows first."),
             "hand_entered_one": ("1 wijziging verwerkt in de werklijst.", "1 change processed in the worklist."),
             "hand_entered_many": ("{n} wijzigingen verwerkt in de werklijst.", "{n} changes processed in the worklist."),
             "hand_dropped_one": ("1 wijziging vervalt: de assistent vraagt er niet meer om.", "1 change is dropped: the assistant no longer asks for it."),
             "hand_dropped_many": ("{n} wijzigingen vervallen: de assistent vraagt er niet meer om.",
                                   "{n} changes are dropped: the assistant no longer asks for them."),
             "hand_unreadable_many": ("{n} regels van de lijst konden niet worden gelezen; vernieuw de lijst over een minuut.",
                                      "{n} lines of the list could not be read; refresh the list in a minute."),
             # the review round: Z2, Z4 and Z9
             "hand_row:article_price_back": ("artikel {item}: inkoopprijs {old} terugzetten naar de prijs van daarvoor",
                                             "article {item}: purchase price {old} back to the price before it"),
             "hand_tab_unread": ("In Exact invoeren (?)", "Enter in Exact (?)"),
             "hand_nothing_noted": ("Er is niets genoteerd: de aangevinkte regels staan niet meer open (al afgehandeld, of vervangen door een "
                                    "nieuwere waarde). De lijst is bijgewerkt.",
                                    "Nothing was noted: the ticked rows are no longer open (already handled, or replaced by a newer value). "
                                    "The list has been updated.")}
    assert {key: (NL[key], EN[key]) for key in brief} == brief
    assert (NL["refresh"], EN["refresh"]) == ("Lijst vernieuwen", "Refresh the list")         # the button of the review tab's own list
    for strings in (NL, EN):
        texts = [strings[key] for key in hand]
        assert not [text for text in texts if re.search(r"\bR\d{2}\b|—|–", text)]               # no rule code, no dash as punctuation


# --- the review round: the block press, the undo through the manual's recipe, the press that notes nothing ---

def test_the_block_button_marks_only_the_rows_the_page_showed(tmp_path, madeup_out):
    """A change prepared after the list was read stays open when the buyer presses "Groep invoeren" (Z1): another
    line of the order, and a newer value of the line he entered, which replaces the value he saw; the note counts what was marked."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "nl")                                    # what the buyer sees: one row of PO 250108
    [price] = [change for change in open_changes(prepared) if change.kind == "po_line_price"]
    writer = PreparedWriter(prepared)
    newer_line = writer.apply(WriteOp(kind="po_line_date", po_number="250108", version=1, line_id="1", old_value="2026-11-16",
                                      new_value="2026-11-30"), price.case_ids[0], "R02", {}, datetime(2026, 11, 12, 9, 30)).entry_id
    done = shown(page, "block_entered", "po:250108", listed["seen"], "nl")
    assert done["note"] == "1 wijziging verwerkt in de werklijst." and done["tab"]["label"] == "In Exact invoeren (3)"
    states = {change.ids[0]: change.state for change in changes(prepared)[0]}
    assert states[price.ids[0]] == "entered" and states[newer_line] == "open"   # the date he never saw stays on the list
    assert "Inkooporder 250108 (S08), regel 1 (KM-0801): leverdatum 16-11-2026 → 30-11-2026" in [text for text, _ in done["rows"]["choices"]]
    # a newer document asks 12.90 for the line while the buyer enters 12.70 from the list he read
    other, other_prepared, _ = tab_page(tmp_path / "other", madeup_out)
    seen = shown(other, "list_opened", "nl")["seen"]
    [price] = [change for change in open_changes(other_prepared) if change.kind == "po_line_price"]
    newer = PreparedWriter(other_prepared).apply(WriteOp(kind="po_line_price", po_number="250108", version=1, line_id="1", old_value="12.50",
                                                         new_value="12.90"), price.case_ids[0], "R04", {}, datetime(2026, 11, 12, 9, 30)).entry_id
    pressed = shown(other, "block_entered", "po:250108", seen, "nl")
    assert pressed["note"] == ("Order 250108, regel 1: niet afgevinkt. De prijs is intussen 12,90 (u zag 12,70). "
                               "Pas Exact aan en vink de regel dan af.")           # 12.70 was replaced: nothing is noted, and 12.90 is asked
    states = {change.ids[0]: change.state for change in changes(other_prepared)[0]}
    assert states[price.ids[0]] == "replaced" and states[newer] == "open" and not (other_prepared / MARKS_FILE).exists()
    assert "Inkooporder 250108 (S08), regel 1 (KM-0801): prijs 12,50 → 12,90 (was 12,70, vandaag gewijzigd)" in [text for text, _ in pressed["rows"]["choices"]]


def test_an_undo_through_the_manuals_recipe_cancels_a_change_not_entered_and_asks_back_one_entered(tmp_path, madeup_out):
    """MANUAL 3.10's recipe, undo_case through the runner's writer (Z2): with nothing entered, MU08's two changes leave the list and
    nothing is asked for its order; with both entered, the list asks to put the price back and the article's price from before."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    [case_id] = [path.name for path in d.settings.cases_root.iterdir() if path.name.startswith("250108_")]
    runner = build_deps(d.settings, {})                                          # the recipe of the manual, as it stands there
    assert runner.writer.path.parent == prepared
    undo_case(d.settings.cases_root / case_id, runner.writer, datetime(2026, 11, 12, 11, 0))
    listed = shown(page, "list_opened", "nl")
    assert listed["tab"]["label"] == "In Exact invoeren (1)" and [text for text, _ in listed["rows"]["choices"]] == ROWS[1:2]
    entered, entered_prepared, entered_deps = tab_page(tmp_path / "entered", madeup_out)
    for change in open_changes(entered_prepared):
        if change.po_number == "250108":
            mark(entered_prepared, change.ids, "entered", datetime(2026, 11, 12, 10, 0))
    [case_id] = [path.name for path in entered_deps.settings.cases_root.iterdir() if path.name.startswith("250108_")]
    undo_case(entered_deps.settings.cases_root / case_id, build_deps(entered_deps.settings, {}).writer, datetime(2026, 11, 12, 11, 0))
    for language, rows in (("nl", ["Inkooporder 250108 (S08), regel 1 (KM-0801): prijs 12,70 → 12,50", ROWS[1],
                                   "artikel KM-0801: inkoopprijs 12,70 terugzetten naar de prijs van daarvoor"]),
                           ("en", ["Purchase order 250108 (S08), line 1 (KM-0801): price 12.70 → 12.50",
                                   "Purchase order 250114 (S14), line 1 (KM-1401): delivery date 16-11-2026 → week 48 (2026): 23-11-2026 to 27-11-2026",
                                   "article KM-0801: purchase price 12.70 back to the price before it"])):
        listed = shown(entered, "list_opened", language)
        assert [text for text, _ in listed["rows"]["choices"]] == rows, language
        assert listed["tab"]["label"] == STRINGS[language]["hand_tab_count"].format(n=3)


def test_a_press_that_notes_nothing_says_so(tmp_path, madeup_out):
    """Two browser tabs read the list; the first ticks the price as entered, the second, not read again, drops the same row: nothing
    is noted, and the note says why (Z9). One change noted keeps its own note."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    first, second = shown(page, "list_opened", "nl"), shown(page, "list_opened", "nl")
    assert shown(page, "changes_entered", [value_of(first, "prijs 12,50")], "nl")["note"] == "1 wijziging verwerkt in de werklijst."
    late = shown(page, "changes_dropped", [value_of(second, "prijs 12,50")], "nl")
    assert late["note"] == "Order 250108, regel 1: niet van de lijst gehaald. Deze regel was al in een ander venster afgehandeld."
    assert late["tab"]["label"] == "In Exact invoeren (2)"
    assert shown(page, "changes_entered", [value_of(second, "prijs 12,50")], "en")["note"] == (
        "Order 250108, line 1: not ticked off. This row was already handled in another window.")
    assert [json.loads(line)["mark"] for line in (prepared / MARKS_FILE).read_text(encoding="utf-8").splitlines()] == ["entered"]


def manual_sections() -> dict[str, str]:
    """The manual's sections by their number ("2.6", "3.10", "7"), each with its own text only."""
    sections, number = {}, None
    for line in Path("aid/MANUAL.md").read_text(encoding="utf-8").splitlines():
        if (heading := re.match(r"#{2,3} (\d+(?:\.\d+)?)\.? ", line)) is not None:
            number = heading[1]
        if number is not None:
            sections[number] = sections.get(number, "") + line + "\n"
    return sections


def test_the_documents_say_what_the_tab_does():
    """The manual's section 2.6 quotes the tab word for word, 2.1 and the Dutch guide the digest's line, 3.10 says why the aid writes
    nothing in Exact and what a program door would need; no sentence says any more that the researcher applies the prepared changes
    by hand, and the README names no one where it says what the aid needs."""
    manual, whole = manual_sections(), Path("aid/MANUAL.md").read_text(encoding="utf-8")
    assert manual["2.6"].startswith("### 2.6 The tab In Exact invoeren\n") and manual["2.8"].startswith("### 2.8 Your settings on the page\n")
    for key in ("hand_intro", "hand_entered", "hand_dropped", "hand_block", "hand_block_entered", "hand_tick_first", "hand_hint", "hand_nothing",
                "hand_entered_one", "hand_dropped_one", "hand_unreadable_one", "refresh"):
        assert f"\"{NL[key]}\"" in manual["2.6"], key                                    # quoted word for word
    for row in ROWS:
        assert row in manual["2.6"] or row.split(", ", 1)[-1] in manual["2.6"], row
    assert "In Exact in te voeren: 2 wijzigingen. Open het tabblad In Exact invoeren: <link>" in manual["2.1"]
    guide = manual["7"]
    assert "\"(voorbereid)\" betekent: nog niet in Exact. Het staat op het tabblad In Exact invoeren." in guide
    assert "\"Postvak niet verbonden: meld u opnieuw aan op het tabblad Instellingen, onder Postvak en AI\"" in guide and "meld je" not in whole
    for words in ("researcher applies", "applies those changes by hand", "onderzoeker voert", "onderzoeker draait", "changes to apply by hand"):
        assert words not in whole, words
    door = manual["3.10"]
    for words in ("`exact_base_url` stays empty", "Entity Services of Exact on a company server", "an Exact user for the aid with rights on purchase orders",
                  "the name of that server and of the database", "whether the Entity Services let a line of an existing purchase order be updated",
                  "implements the Writer protocol", "stands in front of the prepared writer", "never reaches the list"):
        assert words in door, words
    # the corrections of the settings' review round: the reasons as the page shows them, and the save note of the connections
    reasons = manual["2.4"]
    assert (f"| messages off for this supplier | {NL['reason:messages off for this supplier']} | {EN['reason:messages off for this supplier']} |"
            in reasons) and NL["reason:messages off for this supplier"] == NL["settings_supplier_messages_off"]
    assert "| new supplier | Nieuwe leverancier | New supplier | Until as many cases of this supplier are closed as" in reasons
    assert f"\"{NL['settings_buyer_saved']}\"" in manual["3.14"] and "De controle neemt dit over" not in whole
    readme = Path("aid/README.md").read_text(encoding="utf-8")
    [needs] = [paragraph for paragraph in readme.split("\n\n") if "It answers only a request that names that host" in paragraph]
    assert not [name for name in ("Remy", "Johan", "Yijie") if name in needs] and "Remy" not in readme
    assert "the company's written permission" in needs and "What waits on the company's answer" not in readme
    assert "tab \"In Exact invoeren\"" in readme and "Microsoft sign-in on the settings tab" in readme
    assert "It answers only a request that names that host (127.0.0.1 or localhost, alone or with the page's port)" in readme
    assert "`--share` opens a public share link for the made-up set only: it is refused with company settings (exit code 2)." in readme


def test_the_documents_say_what_the_review_round_settled():
    """The review round in the documents: the block's button notes what the tab showed (Z1), an undo on the list (Z2), a list that
    cannot be read (Z4), what the buyer does in Exact himself (Z5), the article rows as the tab shows them (Z6), the rows one under
    the other with the buttons above and below (Z7), no name of a person and no waiting on an answer (Z8), and the wording of a
    change dropped and of a press that notes nothing (Z9)."""
    manual, whole = manual_sections(), Path("aid/MANUAL.md").read_text(encoding="utf-8")
    readme = Path("aid/README.md").read_text(encoding="utf-8")
    guide = manual["7"]
    # Z1 and Z7
    assert "as the tab showed them when the list was last read" in manual["2.6"] and "stays on the list" in manual["2.6"]
    # round 2 (gate of 4 December): the pair stands above the table only, on the line of the tick-all, as the page has it
    assert "one under the other" in manual["2.6"] and "above the table, on one line with" in manual["2.6"]
    assert "above the rows and again below them" not in manual["2.6"]
    # Z2: the undo of a change not entered takes it off the list, the undo of one entered asks the old value back
    for number in ("2.6", "3.10"):
        assert "off the list" in manual[number] and "the old value back" in manual[number], number
    assert f"\"{NL['hand_row:article_price_back'].format(item='KM-0801', old='12,70')}\"" in manual["3.10"]
    assert "off the list" in manual["4.3"]
    # Z2a: an undo takes away only its own case's request
    assert "A change that another case asked too stays on the list for that case." in manual["2.6"]
    assert "it takes away only its own case's request in that change" in manual["3.10"] and "for that case alone" in manual["3.10"]
    # Z4: the digest's line and the tab's label while the list cannot be read
    assert ("\"De lijst In Exact invoeren kon niet worden gelezen. Open het tabblad om te zien wat er nog in te voeren is: <link>\""
            in manual["2.1"])
    assert f"\"{NL['hand_tab_unread']}\"" in manual["2.6"] and "kon niet worden gelezen" in guide
    # Z5: the confirmation and the status are the buyer's to do in Exact, and the digest says so
    for number in ("2.1", "2.2", "2.6"):
        assert "attach the confirmation and set the status Bevestigd in Exact yourself" in manual[number], number
    assert "the buyer attaches the confirmation and sets the status Bevestigd in Exact himself" in manual["3.10"]
    assert "the buyer attaches the confirmation and sets the status Bevestigd in Exact himself" in readme
    assert "\"(zelf in Exact doen)\"" in manual["2.1"] and "\"in Exact zelf te doen\"" in manual["2.1"]
    assert "\"(zelf in Exact doen)\"" in guide and "voegt u de bevestiging zelf toe in Exact" in guide
    for words in ("the aid attaches the confirmation", "Then the aid attaches", "sets the PO to Bevestigd", "voegt de assistent de bevestiging toe",
                  "heeft de assistent al verwerkt", "every change it makes, and every change you confirm"):
        assert words not in whole and words not in readme, words
    # Z6: the article rows as the tab shows them
    assert "a row \"artikel <code>: inkoopprijs ...\" after the rows of the orders" in manual["2.2"] and "under \"Artikelprijzen\"" not in whole
    page_doc = Path("aid/review/page.py").read_text(encoding="utf-8").split('"""')[1]
    assert "and after them the article prices, each named \"artikel KM-0801:" in page_doc and "in blocks per purchase order" not in page_doc
    # Z8: roles, no names, and nothing waits on an answer
    assert "checks orders for the buyer. It does two checks." in manual["1"] and "bel of mail de onderzoeker.\n" in guide
    assert "The researcher decided on 2 November 2026" in readme and "docs/meetings/" in readme and "_Feedback_" not in readme
    for words in ("has not come yet", "his answer", "waits on", "'s answer"):
        assert words not in manual["3.1"] and words not in manual["3.3"], words
    assert "Microsoft sign-in on the settings tab" in manual["3.1"] and "the company's written permission" in manual["3.1"]
    assert "In Exact invoeren" in manual["3.1"] and "Microsoft sign-in on the settings tab" in manual["3.3"]
    # Z9
    assert "as long as no other value was asked for that line in between" in manual["2.6"]
    assert f"\"{NL['hand_nothing_noted']}\"" in manual["2.6"]


def test_the_language_switch_relabels_the_buttons_as_gradio_applies_it(tmp_path, madeup_out):
    """gradio takes the value out of an update as it applies it to its output, so one update given to two outputs would relabel only
    the first: each button of the tab gets its own update, and all of them read English after the switch (found in the browser)."""
    from gradio.blocks import postprocess_update_dict

    page, prepared, d = tab_page(tmp_path, madeup_out)
    [relabel] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "hand_relabel"]
    applied = [postprocess_update_dict(output, update) if isinstance(update, dict) else update
               for output, update in zip(relabel.outputs, relabel.fn("en", [], None))]
    assert [update["value"] for update in applied[6:]] == ["Refresh the list", "Enter in Exact", "Do not enter",
                                                          "Enter group", "Select all", "Clear selection"]


def test_in_the_test_mode_the_tab_says_to_enter_the_changes_in_the_test_exact_only(tmp_path, madeup_out):
    """Amendment 1(a) of Task 33 (Task 34's rule 14): while test_mode is true the tab carries the line of the test mode right under its
    intro, in the page's language, also when nothing is to be entered; without the test mode the intro is as it was."""
    page, prepared, d = tab_page(tmp_path / "off", madeup_out)
    assert shown(page, "list_opened", "nl")["intro"] == NL["hand_intro"]
    page, prepared, d = tab_page(tmp_path / "on", madeup_out, test_mode=True)
    assert shown(page, "list_opened", "nl")["intro"] == f"{NL['hand_intro']}\n\n{NL['hand_test_mode']}"
    assert shown(page, "list_opened", "en")["intro"] == f"{EN['hand_intro']}\n\n{EN['hand_test_mode']}"
    for change in open_changes(prepared):
        mark(prepared, change.ids, "entered", datetime(2026, 11, 12, 10, 0))
    assert shown(page, "list_opened", "nl")["intro"] == (f"{NL['hand_intro']}\n\n{NL['hand_test_mode']}\n\n"
                                                         f"{NL['hand_nothing_attach_many'].format(n=2)}")
    assert NL["hand_test_mode"] == "Proefstand: voer deze wijzigingen alleen in het test-Exact in."
    assert EN["hand_test_mode"] == "Test mode: enter these changes in the test Exact only."


def test_a_change_of_a_try_out_document_is_marked_in_and_out_of_the_test_mode(tmp_path, madeup_out):
    """Ruling Y4(d) of Task 33, finding 5: a change that only a try-out document asked carries "(proefdocument)" behind its row
    ("(try-out document)" in English), in the tick boxes and in its block, whether the test mode is on or off, so that a made-up change
    is never shown as one to enter in the real Exact; the changes of the suppliers' own confirmations carry nothing."""
    from aid.tryout import confirmation_pdf, made_from

    for mode in (True, False):
        page, prepared, d = tab_page(tmp_path / str(mode), madeup_out, test_mode=mode)
        made = tmp_path / str(mode) / "proef.pdf"
        made.write_bytes(confirmation_pdf(made_from(d.store, "250101"), "price_small", datetime(2026, 11, 12, 9, 30)))
        case = open_upload_case(d.settings.cases_root, [made], "250101", "confirmation", datetime(2026, 11, 12, 9, 30))
        record_dispositions(case, run_case(case, d))
        for language, mark_text in (("nl", "(proefdocument)"), ("en", "(try-out document)")):
            listed = shown(page, "list_opened", language)
            texts = [text for text, _ in listed["rows"]["choices"]]
            assert [text for text in texts if text.endswith(f" {mark_text}")] == [text for text in texts if "250101" in text or "KM-1001" in text]
            assert len([text for text in texts if text.endswith(f" {mark_text}")]) == 2, (mode, language)
        assert [text for text, _ in shown(page, "list_opened", "nl")["rows"]["choices"] if not text.endswith(" (proefdocument)")] == ROWS


# --- Task 35: the two sections under the list, the tick taken back and the put-back ---

DONE = ("done", "done_choice", "reopen", "put_back", "done_note", "confirmations")    # what done_opened gives, in the order of its outputs
DONE_HANDLERS = {"done_opened", "change_reopened", "change_put_back"}


def done_of(page, name: str, *args) -> dict:
    """What a handler of the sections under the list gives, by name: done_opened its six outputs, the two buttons the list's six as
    well, before them (the first function of that name; done_opened is bound to several events)."""
    found = [f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == name][0]
    outputs = found(*args)
    if name == "done_opened":
        assert len(outputs) == len(DONE)
        return dict(zip(DONE, outputs))
    assert len(outputs) == len(SHOWN) + len(DONE)
    return dict(zip(SHOWN, outputs[:len(SHOWN)])) | dict(zip(DONE, outputs[len(SHOWN):]))


def chosen_of(sections: dict, words: str) -> str:
    """The value of the handled change whose text holds the words."""
    [value] = [value for text, value in sections["done_choice"]["choices"] if words in text]
    return value


def test_a_tick_and_a_drop_are_taken_back_and_a_seen_change_is_not(tmp_path, madeup_out):
    """'Weer op de lijst zetten' puts a change the buyer ticked or dropped himself on the list again (the mark reopened); for a change
    the aid saw in a newer purchase order it writes nothing and says to choose 'Oude waarde op de lijst zetten'."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    listed = shown(page, "list_opened", "nl")
    price, date = value_of(listed, "prijs 12,50"), value_of(listed, "leverdatum")
    shown(page, "changes_entered", [price], "nl")
    shown(page, "changes_dropped", [date], "nl")
    sections = done_of(page, "done_opened", "nl", None)
    assert sections["done"] == ("**Afgehandeld in de laatste 14 dagen**\n\n" + NL["hand_unchecked_one"] + "\n\n"
                                "- Inkooporder 250108 (S08), regel 1 (KM-0801): prijs 12,50 → 12,70 (door u afgevinkt op 12-11-2026, nog niet gecontroleerd)\n"
                                "- Inkooporder 250114 (S14), regel 1 (KM-1401): leverdatum 16-11-2026 → week 48 (2026): 23-11-2026 t/m 27-11-2026 (niet ingevoerd, op 12-11-2026)")
    assert [value for _, value in sections["done_choice"]["choices"]] == [price, date] and sections["done_choice"]["label"] == "Afgehandelde wijziging"
    again = done_of(page, "change_reopened", chosen_of(sections, "prijs 12,50"), "nl")
    assert again["done_note"] == "De regel staat weer op de lijst." and again["tab"]["label"] == "In Exact invoeren (2)"
    assert [text for text, _ in again["rows"]["choices"]] == [ROWS[0], ROWS[2]] and [v for _, v in again["done_choice"]["choices"]] == [date]
    back = done_of(page, "change_reopened", date, "en")
    assert back["done_note"] == "The row is on the list again." and back["tab"]["label"] == "Enter in Exact (3)"
    assert back["done"] == f"**Handled in the last 14 days**\n\n{EN['hand_done_empty']}" and back["done_choice"]["choices"] == []
    marks = [json.loads(line) for line in (prepared / MARKS_FILE).read_text(encoding="utf-8").splitlines()]
    assert [(line["entry_id"], line["mark"]) for line in marks[-2:]] == [(ids_of(price)[0], "reopened"), (ids_of(date)[0], "reopened")]
    # a change the aid saw itself is not taken back: nothing is written, and the note says what to do instead
    mark(prepared, ids_of(price), "seen", datetime(2026, 11, 12, 10, 0), by="version 2")
    sections = done_of(page, "done_opened", "nl", None)
    assert sections["done"].endswith("- Inkooporder 250108 (S08), regel 1 (KM-0801): prijs 12,50 → 12,70 (gezien in versie 2 van de inkooporder)")
    before = (prepared / MARKS_FILE).read_bytes()
    for language in ("nl", "en"):
        refused = done_of(page, "change_reopened", price, language)
        assert refused["done_note"] == STRINGS[language]["hand_reopen_seen"] and refused["tab"]["label"] == STRINGS[language]["hand_tab_count"].format(n=2)
    assert NL["hand_reopen_seen"] == ("Deze wijziging heeft de assistent zelf in Exact gezien. Kies Oude waarde op de lijst zetten als de oude waarde "
                                      "terug moet.")
    assert (prepared / MARKS_FILE).read_bytes() == before
    assert done_of(page, "change_reopened", None, "nl")["done_note"] == "Kies eerst een wijziging bij Afgehandelde wijziging."   # nothing chosen
    assert done_of(page, "change_put_back", "", "en")["done_note"] == "Choose a change under Handled change first."               # (K8)
    assert (prepared / MARKS_FILE).read_bytes() == before


def test_the_put_back_note_never_says_undone(tmp_path, madeup_out):
    """'Oude waarde op de lijst zetten' prepares the old value: the note says that it is not put back in Exact yet and names the row the list now
    holds, never that the change is undone, and the change stays among the handled ones. The review tab's own undo, which the page's
    writer only prepares, says the same."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    price = value_of(shown(page, "list_opened", "nl"), "prijs 12,50")
    shown(page, "changes_entered", [price], "nl")
    put = done_of(page, "change_put_back", price, "nl")
    assert put["done_note"] == ("Nog niet teruggedraaid in Exact. Op de lijst staat nu: Inkooporder 250108 (S08), Terugzetten: regel 1 (KM-0801): "
                                "prijs 12,70 → 12,50. Voer de oude waarde in Exact in en vink de regel af.")
    assert "Inkooporder 250108 (S08), Terugzetten: regel 1 (KM-0801): prijs 12,70 → 12,50" in [text for text, _ in put["rows"]["choices"]]
    assert put["tab"]["label"] == "In Exact invoeren (3)" and [value for _, value in put["done_choice"]["choices"]] == [price]
    assert done_of(page, "change_put_back", price, "en")["done_note"] == "The put-back is on the list already."
    # the review tab: a write made in a system, undone through the page's prepared writer, is a put-back on the list as well
    [case_id] = [path.name for path in d.settings.cases_root.iterdir() if path.name.startswith("250108_")]
    made = WriteLogEntry(entry_id="0" * 31 + "1", case_id=case_id, status="done", previous="50", new="60", rule_id="B01", evidence={},
                         op=WriteOp(kind="po_line_quantity", po_number="250108", version=1, line_id="2", old_value="50", new_value="60"),
                         timestamp="2026-11-12T09:30:00")
    WriteLog(d.settings.cases_root / case_id).append(made)
    text, _ = handler(page, "do_undo")(case_id, made.entry_id, "nl")
    assert text == ("Nog niet teruggedraaid in Exact. Op de lijst staat nu: Inkooporder 250108 (S08), Terugzetten: regel 2 (KM-0802): aantal "
                    "60 → 50. Voer de oude waarde in Exact in en vink de regel af.")
    for words in (put["done_note"], text, done_of(page, "change_put_back", price, "nl")["done_note"]):
        assert "ngedaan" not in words and "ndone" not in words
    assert NL["undone"].startswith("Ongedaan gemaakt")                       # kept for a write a writer made undone in a system


def test_the_sections_under_the_list_are_wired(tmp_path, madeup_out):
    """Under the list: the section of the handled changes (its text, the dropdown 'Afgehandelde wijziging' with the two buttons, a note)
    and the section of the confirmations, fixed controls each. done_opened reads both when the page loads, when the tab is selected,
    with 'Lijst vernieuwen', when the language switches and after each press of the list; the two buttons give the list and the
    sections."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    tab = hand_tab(page)
    language = [block for block in page.blocks.values() if isinstance(block, gr.Radio) and block.label == NL["language"]][0]
    order = [block for block in inside(tab) if isinstance(block, (gr.Markdown, gr.Button, gr.CheckboxGroup, gr.Dropdown))]
    names = [getattr(block, "elem_id", None) or getattr(block, "label", None) or block.value for block in order]
    assert names[-8:-2] == ["hand-confirmations", "hand-done", "Afgehandelde wijziging", "Weer op de lijst zetten", "Oude waarde op de lijst zetten",
                            "hand-done-note"] and names[-2:] == ["hand-undo-last", "hand-open-folder"]      # the two buttons of the blocks last
    confirmations_md, done_md, choice, reopen, put_back, note = order[-8:-2]
    fills = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "done_opened"]
    outputs = [done_md, choice, reopen, put_back, note, confirmations_md]
    assert all(f.outputs == outputs and f.inputs == [language, choice] for f in fills)
    [list_fill] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "list_opened"]
    presses = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") in ("changes_entered", "changes_dropped", "block_entered",
                                                                                   "pricelist_entered", "pricelist_not_entered", "last_undone")]
    triggered = sorted(target for f in fills for target in f.targets if target[0] is not None)
    assert triggered == sorted([*list_fill.targets, (language._id, "change")])
    after = sorted(f.trigger_after for f in fills if f.targets == [(None, "then")])
    assert after == sorted(key for key, f in page.fns.items() if f in presses)
    for name, button in (("change_reopened", reopen), ("change_put_back", put_back)):
        [f] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
        assert f.targets == [(button._id, "click")] and f.inputs == [choice, language] and f.outputs == [*list_fill.outputs, *outputs]
    english = done_of(page, "done_opened", "en", None)
    assert (english["done_choice"]["label"], english["reopen"]["value"], english["put_back"]["value"]) == (
        "Handled change", "Put on the list again", "Put old value on the list")
    assert english["confirmations"].startswith("## Confirmations to attach\n\n2 confirmations of the last 7 days: attach them in Exact and set "
                                               "the status to Bevestigd.\n\n- 12-11-2026: purchase order 250108 (S08), file MU08\\_conf.pdf")


def test_the_confirmations_section_lists_what_to_attach_in_exact(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    sections = done_of(page, "done_opened", "nl", None)
    assert sections["confirmations"] == ("## Bevestigingen om bij te voegen\n\n"
                                         "2 bevestigingen van de laatste 7 dagen: voeg ze in Exact bij en zet de status op Bevestigd.\n\n"
                                         "- 12-11-2026: inkooporder 250108 (S08), bestand MU08\\_conf.pdf\n"
                                         "- 12-11-2026: inkooporder 250114 (S14), bestand MU14\\_conf.pdf")
    assert sections["done"] == f"**Afgehandeld in de laatste 14 dagen**\n\n{NL['hand_done_empty']}" and sections["done_note"] == ""
    late = d.model_copy(update={"clock": lambda: datetime(2026, 11, 20, 9, 0)})
    later_page = build_app(late, settings_file=tmp_path / "settings.json")
    assert done_of(later_page, "done_opened", "nl", None)["confirmations"] == ""                     # more than 7 days later: none


def test_the_texts_of_the_sections_in_both_languages():
    brief = {"hand_put_back_row": ("Terugzetten: {row}", "Put back: {row}"),
             "hand_exact_shows": ("Exact toont nu {value}.", "Exact now shows {value}."),
             "hand_done": ("Afgehandeld in de laatste 14 dagen", "Handled in the last 14 days"),
             "hand_done_ticked": ("(door u afgevinkt op {date})", "(ticked by you on {date})"),
             "hand_done_seen": ("(gezien in versie {n} van de inkooporder)", "(seen in version {n} of the purchase order)"),
             "hand_done_dropped": ("(niet ingevoerd, op {date})", "(not entered, on {date})"),
             "hand_reopen": ("Weer op de lijst zetten", "Put on the list again"),
             "hand_put_back": ("Oude waarde op de lijst zetten", "Put old value on the list"),
             "hand_done_choice": ("Afgehandelde wijziging", "Handled change"),
             "hand_reopened": ("De regel staat weer op de lijst.", "The row is on the list again."),
             "hand_reopen_seen": ("Deze wijziging heeft de assistent zelf in Exact gezien. Kies Oude waarde op de lijst zetten als de oude waarde terug moet.",
                                  "The assistant saw this change in Exact itself. Choose Put old value on the list if the old value must return."),
             "hand_put_back_listed": ("Nog niet teruggedraaid in Exact. Op de lijst staat nu: {row}. Voer de oude waarde in Exact in en vink de regel af.",
                                      "Not put back in Exact yet. The list now holds: {row}. Enter the old value in Exact and tick the row."),
             "hand_put_back_on_list": ("Het terugzetten staat al op de lijst.", "The put-back is on the list already."),
             "hand_put_back_done": ("Deze wijziging is al teruggedraaid.", "This change was put back already."),
             "hand_put_back_unknown": ("Van dit artikel kent de assistent de oude prijs niet; zet die zelf terug in Exact.",
                                       "The assistant does not know the old price of this article; put it back in Exact yourself."),
             "hand_confirmations": ("Bevestigingen om bij te voegen", "Confirmations to attach"),
             "hand_confirmation": ("{date}: inkooporder {number} ({supplier}), bestand {file}", "{date}: purchase order {number} ({supplier}), file {file}"),
             "hand_attach_only": ("alleen bijvoegen: er staat nog iets open", "attach only: something is still open"),
             # the review round's rulings K4, K8 and K9, and the second round's K10 and K13 (which replaced K2's one note by two)
             "hand_put_back_newer_open": ("Terugdraaien kan nu niet: er staat een nieuwere wijziging op de lijst, {row}. Laat die eerst "
                                          "vallen; daarna kunt u deze wijziging terugdraaien.",
                                          "Cannot put back now: a newer change is on the list, {row}. Drop that one first; then you can "
                                          "put this change back."),
             "hand_put_back_newer_entered": ("Terugdraaien kan nu niet: er is een nieuwere wijziging ingevoerd, {row}. Draai die eerst terug "
                                             "en vink het terugzetten af; daarna kunt u deze wijziging terugdraaien.",
                                             "Cannot put back now: a newer change was entered, {row}. Put that one back first and tick its "
                                             "put-back off; then you can put this change back."),
             "hand_put_back_lost": ("Terugdraaien kan nu niet: het terugzetten zou niet op de lijst komen. Er is niets geschreven; geef dit "
                                    "door aan de onderzoeker.",
                                    "Cannot put back now: the put-back would not reach the list. Nothing was written; pass this on to the "
                                    "researcher."),
             # the third round's K21 and K23
             "hand_put_back_not_needed": ("Terugdraaien is niet nodig: op de lijst staat al een wijziging naar de oude waarde, {row}. Voer die "
                                          "in Exact in en vink die af.",
                                          "No need to put back: the list already holds a change to the old value, {row}. Enter it in Exact "
                                          "and tick it off."),
             "hand_put_back_newer_never": ("Terugdraaien kan nu niet: er is een nieuwere wijziging ingevoerd, {row}, die de assistent niet kan "
                                           "terugdraaien. Zet de oude waarde zelf terug in Exact.",
                                           "Cannot put back now: a newer change was entered, {row}, which the assistant cannot put back. Put "
                                           "the old value back in Exact yourself."),
             "hand_reopen_put_back": ("Deze wijziging is teruggedraaid; zij komt niet terug op de lijst.",
                                      "This change was put back; it does not come back on the list."),
             "hand_done_choose_first": ("Kies eerst een wijziging bij Afgehandelde wijziging.", "Choose a change under Handled change first."),
             "hand_done_seen_export": ("(gezien in een export uit Exact)", "(seen in an export from Exact)")}
    assert {key: (NL[key], EN[key]) for key in brief} == brief
    # beyond the brief: an order whose supplier is unknown, and three notes for what the brief leaves open
    beyond = {"hand_confirmation_alone": ("{date}: inkooporder {number}, bestand {file}", "{date}: purchase order {number}, file {file}"),
              "hand_put_back_not_entered": ("Deze wijziging is niet ingevoerd; in Exact is er niets terug te draaien.",
                                            "This change was not entered; there is nothing to put back in Exact."),
              "hand_put_back_cannot": ("De assistent kan deze wijziging niet terugdraaien; zet de oude waarde zelf terug in Exact.",
                                       "The assistant cannot put this change back; put the old value back in Exact yourself."),
              "hand_reopen_not": ("De wijziging komt niet terug op de lijst: er is intussen een andere wijziging voor dezelfde regel of hetzelfde artikel.",
                                  "The change does not return to the list: there is another change for the same line or article by now.")}
    assert {key: (NL[key], EN[key]) for key in beyond} == beyond
    for strings in (NL, EN):
        assert not [key for key in [*brief, *beyond] if re.search(r"\bR\d{2}\b|—|–|ngedaan|ndone", strings[key])]
    assert "hand_put_back_newer" not in NL and "hand_put_back_newer" not in EN          # replaced by its two notes (K13)


def test_the_documents_say_what_task_35_added():
    """The manual's 2.6 quotes the sections under the list and their notes word for word, 3.10 says how a new PDF ticks a change off
    and how a put-back is made and recorded, and the Dutch guide says when the aid ticks a change itself, since Task 43 in the two
    sentences of the answer to check A7, which took the place of the brief's one; no sentence says any more that a tick cannot be
    taken back on the page or that the confirmations are listed nowhere."""
    manual, whole = manual_sections(), Path("aid/MANUAL.md").read_text(encoding="utf-8")
    for key in ("hand_done", "hand_done_choice", "hand_reopen", "hand_put_back", "hand_reopened", "hand_reopen_seen", "hand_reopen_not",
                "hand_put_back_on_list", "hand_put_back_done", "hand_put_back_unknown", "hand_put_back_not_entered", "hand_put_back_cannot",
                "hand_confirmations"):
        assert f"\"{NL[key]}\"" in manual["2.6"], key
    for words in ("(door u afgevinkt op 18-11-2026)", "(gezien in versie 2 van de inkooporder)", "(niet ingevoerd, op 18-11-2026)",
                  "Inkooporder 250108 (S08), Terugzetten: regel 1 (KM-0801): prijs 12,70 → 12,50",
                  "Inkooporder 250108 (S08), regel 1 (KM-0801): prijs 12,50 → 12,70. Exact toont nu 12,80.",
                  NL["hand_put_back_listed"].format(row="Inkooporder 250108 (S08), Terugzetten: regel 1 (KM-0801): prijs 12,70 → 12,50"),
                  "18-11-2026: inkooporder 250108 (S08), bestand MU08_conf.pdf", f"({NL['hand_attach_only']})", "a day inside the new week counts"):
        assert words in manual["2.6"], words
    for words in ("`reconcile` of `aid/execution/by_hand.py`", "\"version <n>\"", "\"list of changes\"", "`undo` of `aid/review/close.py`",
                  "`undo_entry`", "`<cases_root>/pricelists/`", '"mark": "puts_back"', "check A7"):
        assert words in manual["3.10"], words
    assert ("Laat u Exact de inkooporder na de wijziging opnieuw versturen, dan vinkt de assistent de wijziging zelf af. Doet u dat niet, "
            "vink de wijziging dan af op het tabblad In Exact invoeren: de assistent vergelijkt latere documenten dan met de waarde die u "
            "hebt ingevoerd.") in manual["7"]
    assert "\"Weer op de lijst zetten\"" in manual["7"] and "\"Oude waarde op de lijst zetten\"" in manual["7"]
    for words in ("A tick cannot be taken back on the page", "niet terugnemen", "lists them nowhere yet", "on no list yet",
                  "nog op geen lijst", "which it lists nowhere yet"):
        assert words not in whole, words
    assert "\"Nog niet teruggedraaid in Exact. Op de lijst staat nu: ...\"" in manual["2.2"]


def test_a_put_back_the_writer_cannot_prepare_is_named_by_its_error_and_writes_nothing(tmp_path, madeup_out):
    """A writer that cannot prepare the put-back (its folder cannot be written) leaves everything as it was: the note names the class
    of the error, the list is shown as it is, and no put-back is linked."""
    from aid.execution.writer import WriterError

    class Refusing:
        name = "refusing"

        def apply(self, *args):
            raise WriterError("made-up: the folder cannot be written")

    page, prepared, d = tab_page(tmp_path, madeup_out)
    price = value_of(shown(page, "list_opened", "nl"), "prijs 12,50")
    shown(page, "changes_entered", [price], "nl")
    refusing = build_app(d.model_copy(update={"writer": Refusing()}), settings_file=tmp_path / "settings.json")
    before = (prepared / MARKS_FILE).read_bytes()
    put = done_of(refusing, "change_put_back", price, "nl")
    assert put["done_note"] == "Dit is niet gelukt (WriterError)." and put["tab"]["label"] == "In Exact invoeren (2)"
    assert (prepared / MARKS_FILE).read_bytes() == before and [value for _, value in put["done_choice"]["choices"]] == [price]


# --- the review round of Task 35 ---

def test_a_tick_taken_back_after_its_put_back_says_that_the_change_was_put_back(tmp_path, madeup_out):
    """The reviewers' sequence (K4): the buyer ticks MU08's price, puts it back, drops the put-back and takes the tick back. The change
    does not come back on the list, since its put-back would cancel it (the buyer asked for the old value); nothing is written, and the
    note says so truly. The note about another change is given only when another change of the line really came in."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    price = value_of(shown(page, "list_opened", "nl"), "prijs 12,50")
    shown(page, "changes_entered", [price], "nl")
    done_of(page, "change_put_back", price, "nl")
    put = value_of(shown(page, "list_opened", "nl"), "Terugzetten")
    shown(page, "changes_dropped", [put], "nl")
    before = (prepared / MARKS_FILE).read_bytes()
    for language, said in (("nl", "Deze wijziging is teruggedraaid; zij komt niet terug op de lijst."),
                           ("en", "This change was put back; it does not come back on the list.")):
        taken = done_of(page, "change_reopened", price, language)
        assert taken["done_note"] == said and price not in [value for _, value in taken["rows"]["choices"]]
    assert (prepared / MARKS_FILE).read_bytes() == before
    other, other_prepared, other_deps = tab_page(tmp_path / "other", madeup_out)
    ticked = value_of(shown(other, "list_opened", "nl"), "prijs 12,50")
    shown(other, "changes_entered", [ticked], "nl")
    [case_id] = [path.name for path in other_deps.settings.cases_root.iterdir() if path.name.startswith("250108_")]
    PreparedWriter(other_prepared).apply(WriteOp(kind="po_line_price", po_number="250108", version=1, line_id="1", old_value="12.50",
                                                 new_value="12.90"), case_id, "R04", {}, datetime(2026, 11, 12, 9, 30))   # a newer change
    assert done_of(other, "change_reopened", ticked, "nl")["done_note"] == NL["hand_reopen_not"]


def test_the_documents_say_what_the_review_round_of_task_35_settled():
    """The manual after the review round: a look counts only when it came after the change (K1, 3.10 and 2.6), a put-back never
    replaces a newer change (K2), the pre-check says that a put-back waits on the list (K3, 2.5), the take-back that meets its own
    put-back (K4), the 7 days of the confirmations (K5, 2.1, 2.2 and 2.6), reopen() in 3.10 (K6), and the wording of K8 and K9."""
    manual = manual_sections()
    two_six, three_ten, guide = manual["2.6"], manual["3.10"], manual["7"]
    assert "given it after the newest row of the change was prepared" in three_ten and "nor the version of the change" not in three_ten
    assert "counts only when the aid was given it after the change was asked" in two_six
    assert "\"terugzetten staat op de lijst In Exact invoeren\"" in manual["2.5"]
    assert f"\"{NL['hand_reopen_put_back']}\"" in two_six and "only when another change for that line or article came in" in two_six
    for number in ("2.1", "2.2", "2.6"):
        assert "7 days after the aid last prepared the attachment or the status" in manual[number], number
    assert "`reopen(" in three_ten and '"reopened", datetime.now())' not in three_ten and "writes the mark whatever the state" in three_ten
    assert f"\"{NL['hand_done_choose_first']}\"" in two_six
    assert "stays among the handled ones as it was, next to its put-back" in two_six and f"\"{NL['hand_put_back_done']}\"" in two_six
    assert ("came in after the put-back, it replaced the put-back on the list, also one you had dropped, as a newer value replaces any "
            "older change; while that newer change is on the list, or is entered or seen and Exact still holds it, a press says "
            f"\"{NL['hand_reopen_not']}\"") in two_six                                                         # (K22)
    assert f"\"{NL['hand_done_seen_export']}\"" in two_six
    assert "kies die dan bij \"Afgehandelde wijziging\"" in guide and "kies haar dan" not in guide and '.".' not in guide
    assert "tot dan blijft de wijziging zelf als ingevoerd staan" not in guide and "naast haar terugzetregel" in guide


# --- the second review round of Task 35 ---

def test_a_tick_of_a_change_two_confirmations_asked_is_not_taken_back_after_its_put_back(tmp_path, madeup_out):
    """The checkers' sequence through the page's handlers (second review round, K11): MU08's confirmation came in twice, so its price
    is one row of two cases. The buyer ticks it and presses "Oude waarde op de lijst zetten"; "Weer op de lijst zetten" on the change then says
    K4's note in both languages and writes nothing, and the put-back stays on the list; the same once the put-back was dropped."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    again = open_upload_case(d.settings.cases_root, [madeup_out / "MU08_conf.pdf"], "250108", "confirmation", datetime(2026, 11, 12, 9, 30))
    record_dispositions(again, run_case(again, d))
    price = value_of(shown(page, "list_opened", "nl"), "prijs 12,50")
    assert len(price.split("+")) == 2                                          # one row, the entries of two cases
    shown(page, "changes_entered", [price], "nl")
    assert done_of(page, "change_put_back", price, "nl")["done_note"].startswith("Nog niet teruggedraaid in Exact.")
    row = "Inkooporder 250108 (S08), Terugzetten: regel 1 (KM-0801): prijs 12,70 → 12,50"
    for dropped in (False, True):
        if dropped:
            shown(page, "changes_dropped", [value_of(shown(page, "list_opened", "nl"), "Terugzetten")], "nl")
        before = (prepared / MARKS_FILE).read_bytes()
        for language, said in (("nl", "Deze wijziging is teruggedraaid; zij komt niet terug op de lijst."),
                               ("en", "This change was put back; it does not come back on the list.")):
            taken = done_of(page, "change_reopened", price, language)
            assert taken["done_note"] == said, (dropped, language)
        assert (row in [text for text, _ in shown(page, "list_opened", "nl")["rows"]["choices"]]) is not dropped
        assert "prijs 12,50 → 12,70" not in " ".join(text for text, _ in shown(page, "list_opened", "nl")["rows"]["choices"])
        assert (prepared / MARKS_FILE).read_bytes() == before
        assert [(change.new_value, change.state) for change in changes(prepared)[0] if change.kind == "po_line_price"] == [
            ("12.70", "entered"), ("12.50", "dropped" if dropped else "open")]


def test_the_documents_say_what_the_second_review_round_settled():
    """The manual and by_hand's docstring after the second review round: K2's refusal says how it lifts (K13, 2.6 and the Dutch guide),
    the guard of K10, the time that counts for a look is when the aid filed it (K14, 2.6, 3.10 and the docstring), the export beside
    the new PDF (K16, 2.1, 2.6 and Change.marked_by) and the 7 days per confirmation (K17)."""
    import inspect

    import aid.execution.by_hand as by_hand

    manual = manual_sections()
    two_one, two_six, three_ten, guide = manual["2.1"], manual["2.6"], manual["3.10"], manual["7"]
    newer = "Inkooporder 250108 (S08), regel 1 (KM-0801): prijs 12,70 → 12,90"
    for key in ("hand_put_back_newer_open", "hand_put_back_newer_entered"):
        assert f"\"{NL[key].format(row=newer)}\"" in two_six, key
    assert "Handel die eerst af" not in two_six and "handel die dan eerst af" not in guide
    assert "once its own put-back is entered or seen" in two_six
    assert "laat die dan eerst vallen" in guide and "draai die dan eerst terug en vink het terugzetten af" in guide
    assert f"\"{NL['hand_put_back_lost']}\"" in two_six
    docstring = " ".join(by_hand.__doc__.split())                             # its lines wrapped
    for text in (two_six, three_ten, docstring):
        assert "counts as new" in text and ("when the aid was given" in text or "when the store was given" in text)
    assert "never ticks it off" not in two_six.split("**Seen by the aid itself.**")[1].split("\n")[0]
    assert "never by one from before the buyer entered the change" not in three_ten
    assert "no print that Exact made before the buyer entered the change" not in docstring
    assert "check in Exact" in two_six and "put-backs it ticked off as seen" in two_six
    tick = next(line for line in two_six.splitlines() if line.startswith("**What a tick is.**"))
    handled = next(line for line in two_six.splitlines() if line.startswith("**Handled changes.**"))
    assert "export" in tick and '"export"' in tick and f"\"{NL['hand_done_seen_export']}\"" in handled
    assert "in a new PDF of the purchase order or in an export from Exact" in two_one
    assert '"export"' in inspect.getsource(by_hand.Change)
    assert "for that confirmation" in two_six and "for that order" not in two_six


# --- the third review round of Task 35 ---

def test_the_documents_say_what_the_third_review_round_settled():
    """The manual after the third review round: 2.5 says what happens while the list cannot be read (K24, since the fourth round
    K30's sentence); 2.6's advice after a stop names a lapsed sign-in of the mailbox (K24); 2.6 and the Dutch guide say what K20 to
    K23 make true, and the promises that no longer hold are gone."""
    manual = manual_sections()
    two_five, two_six, guide = manual["2.5"], manual["2.6"], manual["7"]
    assert "While the list cannot be read" in two_five and "amber" in two_five
    assert "the sign-in of the mailbox had lapsed, check in Exact" in two_six
    newer = "Inkooporder 250108 (S08), regel 1 (KM-0801): prijs 12,70 → 12,50"
    assert f"\"{NL['hand_put_back_not_needed'].format(row=newer)}\"" in two_six
    article = "artikel KM-0801: nieuwe inkoopprijs 12,90 (geen vorige prijs in deze wijziging)"
    assert f"\"{NL['hand_put_back_newer_never'].format(row=article)}\"" in two_six
    assert "A put-back is a row of its own" in two_six and "makes a new put-back" in two_six
    assert "unless the marks say that Exact holds this change's old value already" in two_six
    assert "or once the marks say that Exact no longer holds its value" in two_six
    assert "as Exact then holds this change's value again" not in two_six
    assert "voer die dan in Exact in en vink die af" in guide and "zet de oude waarde dan zelf terug in Exact" in guide


def test_the_documents_say_what_the_fourth_review_round_settled():
    """The manual and the writer's docstring after the fourth review round: 2.5 says that while the list cannot be read no prepared
    change counts as made, with the line's reason (K30), in place of the sentence that only a waiting put-back counts as entered; 2.6's
    advice after a stop or a lapsed sign-in says when to check (K33); 3.10, in both its paragraphs on the undo, and the writer's
    docstring say that "Oude waarde op de lijst zetten" undoes an entry a second time (K33), and 3.10 names the recipe's limits (K33)."""
    import aid.execution.writer as writer

    manual = manual_sections()
    two_five, two_six, three_ten = manual["2.5"], manual["2.6"], manual["3.10"]
    assert "no prepared change counts as made" in two_five and '"de lijst In Exact invoeren kon niet worden gelezen"' in two_five
    assert "a put-back that waits counts as entered" not in two_five
    assert "check in Exact, once it runs again or the sign-in works again, the put-backs it ticked off as seen" in two_six
    assert "at its next start" not in two_six
    second = "undoes a change a second time once its first put-back was replaced or dropped and nothing newer stands in the way"
    undo, tab = (paragraph for paragraph in three_ten.split("\n\n") if paragraph.startswith(("**The undo.**", "**Put back from the tab.**")))
    assert second in undo and "Each change is undone once." not in undo
    assert second in tab and "a second press does not prepare it again." not in tab
    assert ("an undo made with it that a later case's request for the same value joins, or whose change's tick is taken back, may be "
            "passed over by the list; prefer \"Oude waarde op de lijst zetten\" on the tab") in three_ten
    doc = " ".join((writer.__doc__ or "").split())
    assert "undoes an entry a second time once its first put-back was replaced or dropped and nothing newer stands in the way" in doc


# --- the redesign of the page (chunk 4): the answer of the tick buttons in view, the label on the page's timer ---

def test_the_answer_of_the_tick_buttons_stands_under_them_and_stays_in_view(tmp_path, madeup_out):
    """B4.1 of the redesign: the note that answers every press of the list stands right under the pair of tick buttons above the
    rows, in one column (hand-actions) that the page's style keeps at the top of the window while the list scrolls; that pair holds
    the one filled button of the tab, and the pair under the rows is small and secondary. The confirmations to attach in Exact, a
    task of every day, stand before the handled changes, under a heading of their own with a line that counts them, and the block
    of the style rule stays the last child of the tab."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    tab = hand_tab(page)
    by_id = {block.elem_id: block for block in inside(tab) if getattr(block, "elem_id", None)}
    actions, note, rows, new = by_id["hand-actions"], by_id["hand-note"], by_id["hand-rows"], by_id["hand-new"]
    assert isinstance(actions, gr.Column) and actions.parent is tab
    pair, answer, copied_line = actions.children                          # the pair, right under it its answer, then the line of a copy
    assert copied_line is by_id["hand-copy"]
    assert isinstance(pair, gr.Row) and answer is note and note.elem_classes == ["answer"]
    above = pair.children                                                 # the two that tick every row or none come first
    assert [(button.value, button.variant) for button in above] == [
        (NL["hand_tick_all"], "secondary"), (NL["hand_tick_none"], "secondary"), (NL["hand_entered"], "primary"), (NL["hand_dropped"], "secondary")]
    children = tab.children

    def top(block):
        """The child of the tab that holds the block (the page library puts a group of tick boxes in a form block of its own)."""
        return block if block.parent is tab else top(block.parent)
    assert children.index(new) + 1 == children.index(actions) == children.index(top(rows)) - 1  # under the intro and the new line
    below = children[children.index(top(rows)) + 1]                    # no second pair under the rows: the pair above stays in view
    assert not (isinstance(below, gr.Row) and any(getattr(button, "value", None) == NL["hand_entered"] for button in below.children))
    assert sum(1 for block in inside(tab) if isinstance(block, gr.Button) and block.value == NL["hand_entered"]) == 1
    buttons = [block for block in inside(tab) if isinstance(block, gr.Button)]
    assert [button for button in buttons if button.variant == "primary"] == above[2:3]          # the one filled button of the tab
    for name in ("changes_entered", "changes_dropped", "block_entered", "pricelist_entered"):      # every press of the list answers there
        [press] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
        assert any(output is note for output in press.outputs), name
    # the confirmations before the handled changes, and the style block last
    assert [block.elem_id for block in inside(tab) if isinstance(block, gr.Markdown)] == [
        "hand-intro", "hand-new", "hand-note", "hand-pricelist-download-note", "price-todo-summary", "hand-confirmations", "hand-done", "hand-done-note"]
    [*_, style] = [child for child in children if not isinstance(child, (gr.State, gr.Button))]    # the states and the two buttons of the blocks
    assert isinstance(style, gr.HTML) and ".hand-rows .wrap" in style.head
    # the section of the confirmations: its heading, the line that counts them, then a line each
    for language, strings in (("nl", NL), ("en", EN)):
        text = done_of(page, "done_opened", language, None)["confirmations"]
        assert text.startswith(f"## {strings['hand_confirmations']}\n\n{strings['hand_confirmations_many'].format(n=2)}\n\n- "), language
        assert len(text.split("\n\n")[2].splitlines()) == 2, language
    one = tab_page(tmp_path / "one", madeup_out, cases=("MU08",))[0]
    assert done_of(one, "done_opened", "nl", None)["confirmations"] == (
        f"## {NL['hand_confirmations']}\n\n{NL['hand_confirmations_one']}\n\n- 12-11-2026: inkooporder 250108 (S08), bestand MU08\\_conf.pdf")
    texts = {"hand_confirmations": ("Bevestigingen om bij te voegen", "Confirmations to attach"),
             "hand_confirmations_one": ("1 bevestiging van de laatste 7 dagen: voeg haar in Exact bij en zet de status op Bevestigd.",
                                        "1 confirmation of the last 7 days: attach it in Exact and set the status to Bevestigd."),
             "hand_confirmations_many": ("{n} bevestigingen van de laatste 7 dagen: voeg ze in Exact bij en zet de status op Bevestigd.",
                                         "{n} confirmations of the last 7 days: attach them in Exact and set the status to Bevestigd."),
             "hand_intro": ("Er is nog geen verbinding met Exact. Voer de wijzigingen zelf in Exact in, selecteer ze hier en klik op In Exact invoeren.",
                            "There is no connection to Exact yet. Enter the changes in Exact yourself, select them here and click Enter in Exact."),
             "hand_block": ("Inkooporder of artikelprijzen", "Purchase order or article prices"),
             "hand_block_entered": ("Groep invoeren", "Enter group")}
    assert {key: (NL[key], EN[key]) for key in texts} == texts
    manual = manual_sections()["2.6"]
    assert "stays at the top of the window while the list scrolls" in manual and "with the answer of every press right under it" in manual
    assert f"\"{NL['hand_confirmations_many'].format(n=2)}\"" in manual and "before the handled changes" in manual


def test_the_texts_say_there_is_no_connection_to_exact_yet():
    """The target design of 2 December 2026: the aid writes into Exact once it is connected. So no text says that it never
    writes there; each says that there is no connection yet, and the manual and the README say what the aid does once there is."""
    manual, readme = Path("aid/MANUAL.md").read_text(encoding="utf-8"), Path("aid/README.md").read_text(encoding="utf-8")
    for words in ('It writes nothing in Exact yet, because there is no connection to Exact (section 3.10). Once connected, it writes changes '
                  'within the margins itself, writes what the buyer accepts with the button on "In Exact invoeren", and sets the order to '
                  '"Bevestigd" with the PDF files attached.',
                  "**You enter the changes in Exact.** Until there is a connection to Exact, the aid changes nothing in Exact itself (section 3.10):",
                  "The aid changes nothing in Exact yet: there is no connection, and from your seat no program reaches Exact.",
                  f"Under the line \"{NL['hand_intro']}\"",
                  "Until there is a connection to Exact, attach that file to the order in Exact and set its status to Bevestigd; then the aid "
                  "does this after each case.",
                  "**The list.** The aid writes nothing in Exact yet, because there is no connection.",
                  "No command builds a write route into Exact yet; it is built once IT names a route.",
                  "The aid connects to Exact through what Exact itself delivers, and, until a connection exists, it changes nothing in Exact.",
                  "dus zolang er geen verbinding met Exact is, voegt u de bevestiging zelf toe in Exact en zet u de order daar zelf op Bevestigd, zoals nu.",
                  "**Let op:** zolang er geen verbinding met Exact is, verandert de pagina zelf niets in Exact.",
                  "is de zaak afgesloten: voeg dan, zolang er geen verbinding met Exact is, de bevestiging zelf toe aan de order in Exact",
                  "**In Exact invoeren.** Zolang er geen verbinding met Exact is, verandert de assistent zelf niets in Exact.",
                  "Only with a program's write route, which no installation has yet (section 3.10), the label can also be",
                  "as its tests run it; no installation shows any of it yet.",
                  "The import prepares its changes; it writes nothing to Exact yet.",
                  "Zolang er geen verbinding met Exact is, verandert de assistent niets in Exact. Staat er \"De gegevens zijn veranderd"):
        assert words in manual, words
    assert ("The aid writes nothing in Exact yet: there is no connection, so until there is one the buyer enters each change" in readme
            and "Once connected, the aid writes changes within the margins itself, writes what the buyer accepts with the button, and sets "
                "Bevestigd with the PDF files attached." in readme
            and "`exact_base_url` must stay empty: no command builds a write route into Exact yet, and" in readme)
    for stale in ("no installation does)", "no installation does (", "The aid changes nothing in Exact itself", "verandert zelf niets in Exact.", "writes nothing in Exact at all",
                  "de pagina verandert zelf niets", "The aid writes nothing in Exact.", "and it changes nothing in Exact",
                  "which no installation has (", "no installation shows any of it;", "the aid writes nothing in Exact, and",
                  "always prepares its changes", "In Exact verandert de assistent niets", "write route into Exact:", "write route into Exact,",
                  "no installation has and no command builds (", "no command builds:", "which no command builds;"):
        assert stale not in manual + readme, stale
    for strings in (NL, EN):
        assert not [key for key, text in strings.items() if re.search(
            r"verandert zelf niets in Exact|in Exact verandert de assistent|changes nothing in Exact itself|and changes nothing in Exact", text)]


def test_the_hand_tab_label_follows_the_list_and_leaves_the_ticks(tmp_path, madeup_out):
    """B4.2 of the redesign: the page's timer gives the tab its label with the number of open changes, as a read of the list gives it,
    and a line under the intro while changes came in that the list on screen does not hold (its rows as the last read showed them),
    through a handler of its own (hand_label_ticked) that reads the list, writes nothing and gives neither the rows, the note nor the
    blocks, so that the buyer's ticks stay as they are; that line goes when the list on screen is read again (hand_new_cleared). Neither
    is on a page opened on a public share link or without a settings file."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=("MU14",))
    tab = hand_tab(page)
    by_id = {block.elem_id: block for block in inside(tab) if getattr(block, "elem_id", None)}
    new = by_id["hand-new"]
    assert (new.value, new.visible) == ("", False)                         # hidden until the timer finds a change the list does not hold
    [timer] = [block for block in page.blocks.values() if isinstance(block, gr.Timer)]
    language = [block for block in page.blocks.values() if isinstance(block, gr.Radio) and block.label == NL["language"]][0]
    [fill] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "list_opened"]
    [tick] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "hand_label_ticked"]
    assert tick.targets == [(timer._id, "tick")] and tick.inputs == [language, fill.outputs[-1]] and tick.outputs == [tab, new]
    assert tick.show_progress == "hidden" and (timer._id, "tick") not in fill.targets         # the read of the list stays off the timer
    hidden = {"__type__": "update", "value": "", "visible": False}
    listed = shown(page, "list_opened", "nl")
    assert tick.fn("nl", listed["seen"]) == ({"__type__": "update", "label": "In Exact invoeren (1)"}, hidden)
    # MU08 comes in: its price and its article price, two changes the list on screen does not hold
    case = open_upload_case(d.settings.cases_root, [madeup_out / "MU08_conf.pdf"], PO["MU08"], "confirmation", datetime(2026, 11, 12, 9, 5))
    record_dispositions(case, run_case(case, d))
    for language_now, strings in (("nl", NL), ("en", EN)):
        label, line = tick.fn(language_now, listed["seen"])
        assert label == {"__type__": "update", "label": strings["hand_tab_count"].format(n=3)}, language_now
        assert line == {"__type__": "update", "value": strings["hand_new_rows_many"].format(n=2), "visible": True}, language_now
    again = shown(page, "list_opened", "nl")["seen"]                       # read again: the list holds all three
    assert tick.fn("nl", again)[1] == hidden and tick.fn("nl", {})[1]["value"] == NL["hand_new_rows_many"].format(n=3)
    one_off = {block: values for block, values in again.items() if block != "articles"}       # the article price not on screen
    assert tick.fn("en", one_off)[1] == {"__type__": "update", "value": EN["hand_new_rows_one"], "visible": True}
    # a change the list holds stays held when a second case asks it too: no new line for it
    twice = open_upload_case(d.settings.cases_root, [madeup_out / "MU14_conf.pdf"], PO["MU14"], "confirmation", datetime(2026, 11, 12, 9, 6))
    record_dispositions(twice, run_case(twice, d))
    assert tick.fn("nl", again) == ({"__type__": "update", "label": "In Exact invoeren (3)"}, hidden)
    kept = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    for _ in range(3):
        tick.fn("nl", again)
    assert {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()} == kept      # a tick writes nothing
    # a list that cannot be read leaves the label and the line as they are
    (prepared / MARKS_FILE).mkdir()
    assert tick.fn("nl", again) == (SAME, SAME)
    # the line goes when the list on screen is read again: the tab selected, its refresh, the language switch and every press of the tab
    [cleared] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "hand_new_cleared"]
    assert cleared.fn() == hidden and cleared.outputs == [new] and cleared.inputs == [] and cleared.show_progress == "hidden"
    presses = [target for f in page.fns.values() if getattr(f.fn, "__name__", "") in (
        "changes_entered", "changes_dropped", "block_entered", "pricelist_entered", "change_reopened", "change_put_back") for target in f.targets]
    assert sorted(cleared.targets) == sorted([*[target for target in fill.targets if target[0] != page._id], (language._id, "change"), *presses])
    assert len(cleared.targets) == 9 and (tab._id, "select") in cleared.targets
    # neither on a public share link nor without a settings file, where the tab keeps its one relabel
    for share, file, key in ((True, True, "settings_share"), (False, False, "settings_no_file")):
        other = tab_page(tmp_path / key, madeup_out, cases=(), share=share, file=file)[0]
        assert not {getattr(f.fn, "__name__", "") for f in other.fns.values()} & {"hand_label_ticked", "hand_new_cleared"}, key
        [relabel] = [f.fn for f in other.fns.values() if hand_tab(other) in f.outputs]
        assert relabel("nl") == (NL[key], {"__type__": "update", "label": "In Exact invoeren"}), key
    texts = {"hand_new_rows_one": ("Er is 1 nieuwe wijziging bijgekomen: druk op Lijst vernieuwen.", "1 new change came in: press Refresh the list."),
             "hand_new_rows_many": ("Er zijn {n} nieuwe wijzigingen bijgekomen: druk op Lijst vernieuwen.",
                                    "{n} new changes came in: press Refresh the list.")}
    assert {key: (NL[key], EN[key]) for key in texts} == texts
    manual = manual_sections()["2.6"]
    assert f"\"{NL['hand_new_rows_many'].format(n=2)}\"" in manual and "every 30 seconds" in manual


def test_the_style_keeps_the_pair_in_view_and_gives_each_standing_line_its_look(tmp_path, madeup_out):
    """The style rules of aid/review/look.py for the parts of chunk 4 (spec 3.5): the column of the top pair and its answer
    (hand-actions) stays at the top of the window on the page's ground while the list scrolls, above the tick rows that pass under
    it, which needs the page's container to clip what overflows rather than hide it; a tick box or a copy button the keyboard reaches stops 148 px
    under the top of the window, below that column; the line of the changes that came in (hand-new) has the look of every standing
    message, a notice; the sentence in the place of an empty table (files-empty, as the three of Beoordelen) is muted; and a button
    beside a field, as "Groep invoeren" beside the dropdown of the blocks, stands level with the field, not with its
    label: the page library's row puts its parts at the top."""
    from aid.review import look
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=())
    by_id = {block.elem_id: block for block in page.blocks.values() if getattr(block, "elem_id", None)}
    css = look.PAGE_CSS
    for rule in (".gradio-container { overflow: clip; }",
                 f"#hand-actions {{ position: sticky; top: 0; z-index: 41; background: {look.GROUND}; gap: 0; padding: 8px 0; margin-bottom: -8px; }}",
                 "#hand-note:has(.prose p) { margin-top: 8px; }",
                 ".block.hand-rows input, .hand-copy button { scroll-margin-top: 148px; }",
                 f".block.notice, #pricelist-notice {{ background: {look.TINT}; border: 0; border-left: 4px solid {look.CONTROL}; border-radius: 6px; "
                 "padding: 12px 16px; }",
                 f".block.empty-line .prose, .block.empty-line .prose * {{ color: {look.MUTED}; }}",
                 ".row > .form ~ button { align-self: flex-end; }"):
        assert rule in css, rule
    assert (by_id["hand-new"].elem_classes, by_id["files-empty"].elem_classes) == (["notice"], ["empty-line"])
    # the rule reads the row as the page library lays it out: the field inside a form block of its own, the button after that block
    [block_row] = [block for block in page.blocks.values() if isinstance(block, gr.Row)
                   and any(isinstance(child, gr.Button) and child.value == NL["hand_block_entered"] for child in block.children)]
    form, button = block_row.children
    assert type(form).__name__ == "Form" and [field.label for field in form.children] == [NL["hand_block"]] and isinstance(button, gr.Button)


def test_the_style_keeps_lijst_vernieuwen_on_one_line(tmp_path, madeup_out):
    """"Lijst vernieuwen" of In Exact invoeren and of Bestanden stands in a narrow column beside a text, which at a width of 683 px
    (a zoom of 200 percent) broke its words over two lines: the column takes the button's natural width as its start, and the
    button keeps its words on one line at the right end of its column. The rules read the rows as the page lays them out: the
    button alone in the column right after the column of hand-intro or files-done."""
    from aid.review import look
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=())
    css = look.PAGE_CSS
    for rule in (".column:has(> #hand-intro) + .column, .column:has(> #files-done) + .column { flex-basis: auto; }",
                 ".column:has(> #hand-intro) + .column > button, #files-refresh { width: auto; min-width: 160px; white-space: nowrap; "
                 "align-self: flex-end; }"):
        assert rule in css, rule
    for text_id, refresh_id in (("hand-intro", None), ("files-done", "files-refresh")):
        [row] = [block for block in page.blocks.values() if isinstance(block, gr.Row) and len(block.children) == 2
                 and isinstance(block.children[0], gr.Column) and [getattr(child, "elem_id", None) for child in block.children[0].children] == [text_id]]
        text_column, button_column = row.children
        assert isinstance(text_column, gr.Column) and isinstance(button_column, gr.Column)
        [button] = button_column.children
        assert isinstance(button, gr.Button) and button.value == NL["refresh"] and button.elem_id == refresh_id


# --- the tab 'Bestanden' (Task 37): files given on the page, and what became of them ---

FILES_HANDLERS = {"files_opened", "file_given", "file_chosen", "file_duplicate_checked", "file_rechecked", "files_relabel"}
FILES_OPENED = ("intro", "table", "note", "kept")           # what files_opened gives, in the order of its outputs
FILE_GIVEN = ("note", "table", "upload", "kept")            # what file_given gives
FILES_RELABEL = ("tab", "title", "intro", "upload", "give", "recheck", "note", "done", "refresh", "table", "kept")     # what files_relabel gives
_UPLOADS = itertools.count()                                # a folder of its own for each upload


def files_tab(page):
    gr = import_gradio()
    [tab] = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == NL["files_tab"]]
    return tab


def uploaded(tmp_path: Path, name: str, data: bytes) -> str:
    """A file as the page library hands an upload to its handler: the path of its copy, under its own name in a folder of its own."""
    folder = tmp_path / "gradio" / str(next(_UPLOADS))
    folder.mkdir(parents=True)
    (folder / name).write_bytes(data)
    return str(folder / name)


def kept_of(page) -> dict:
    """What the tab keeps for a page opened anew (its gr.State, the last input of file_given), as the page library gives it to the
    first event of a session."""
    [f] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "file_given"]
    return dict(f.inputs[-1].value)


def files_opened(page, language: str, kept: dict | None = None) -> dict:
    return dict(zip(FILES_OPENED, handler(page, "files_opened")(language, kept or kept_of(page)), strict=True))


def file_given(page, upload: str | None, language: str, kept: dict | None = None) -> dict:
    return dict(zip(FILE_GIVEN, handler(page, "file_given")(upload, language, kept or kept_of(page)), strict=True))


def files_relabel(page, language: str, kept: dict | None = None) -> dict:
    return dict(zip(FILES_RELABEL, handler(page, "files_relabel")(language, kept or kept_of(page)), strict=True))


def files_of(*folders: Path) -> dict:
    """Every file under the folders, with its bytes."""
    return {path: path.read_bytes() for folder in folders if folder.exists() for path in folder.rglob("*") if path.is_file()}


def test_a_confirmation_given_on_the_tab_shows_its_case_after_a_pass(tmp_path, madeup_out):
    """Rules 1 to 3 of Task 37: the confirmation given on the tab lies whole in the watched folder of the settings under its own name,
    and the page wrote nothing else, no case and nothing in the PO store. The runner's next pass opens its case as for any file saved
    there, and the list "Laatst verwerkt" then names it in the page's language, with what the case is now (findings 3 and 4 of the
    owner's test); the same confirmation given again is received before, the newest line first."""
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=())
    root, watched = d.settings.cases_root, d.settings.watched_folder
    kept = files_of(root, d.store.root, tmp_path / "po_store")
    conf = (madeup_out / "MU01_conf.pdf").read_bytes()
    upload = uploaded(tmp_path, "MU01_conf.pdf", conf)
    given = file_given(page, upload, "nl")
    assert given["note"] == ("MU01\\_conf\\.pdf staat in de wachtrij. De uitkomst verschijnt na verwerking onder Laatst verwerkt.")
    assert given["upload"] == {"__type__": "update", "value": None} and given["table"]["data"] == []
    assert [path.name for path in watched.iterdir()] == ["MU01_conf.pdf"] and (watched / "MU01_conf.pdf").read_bytes() == conf
    assert Path(upload).exists() and files_of(root, d.store.root, tmp_path / "po_store") == kept       # rule 2
    _pass(_Loop(d))
    assert files_opened(page, "nl")["table"] == {"headers": ["Tijd", "Bestand", "Wat de assistent deed"], "data": [
        ["12-11-2026 09:00", "MU01_conf.pdf", "Zaak geopend voor inkooporder 250101. Nu: vanzelf afgesloten."]]}
    assert files_opened(page, "en")["table"] == {"headers": ["Time", "File", "What the assistant did"], "data": [
        ["12-11-2026 09:00", "MU01_conf.pdf", "Case opened for purchase order 250101. Now: closed by itself."]]}
    assert len(list(root.glob("250101_*/steps/08_result.json"))) == 1 and (watched / "processed" / "MU01_conf.pdf").exists()
    assert file_given(page, uploaded(tmp_path, "MU01_conf.pdf", conf), "en")["note"] == (
        "MU01\\_conf\\.pdf is queued. The result appears under Handled last after processing.")
    _pass(_Loop(d))
    assert [row[1:] for row in files_opened(page, "nl")["table"]["data"]] == [
        ["MU01_conf.pdf", "Al eerder ontvangen: niets gedaan"], ["MU01_conf.pdf", "Zaak geopend voor inkooporder 250101. Nu: vanzelf afgesloten."]]


def test_the_files_tab_offers_nothing_on_a_share_link(tmp_path, madeup_out):
    """Rule 7: on a public share link and without a settings file the tab says only that it is not available, as the settings tab does,
    and none of its handlers is on the page."""
    for share, file, key in ((True, True, "settings_share"), (False, False, "settings_no_file")):
        page, prepared, d = tab_page(tmp_path / key, madeup_out, cases=(), share=share, file=file)
        tab = files_tab(page)
        assert [type(child).__name__ for child in tab.children] == ["Markdown"] and tab.children[0].value == NL[key]
        assert not {getattr(f.fn, "__name__", "") for f in page.fns.values()} & FILES_HANDLERS
        [relabel] = [f.fn for f in page.fns.values() if tab in f.outputs]
        assert relabel("en") == (EN[key], {"__type__": "update", "label": "Files"}), key
    own = tab_page(tmp_path / "own", madeup_out, cases=())[0]                               # the page of this PC has them all
    assert FILES_HANDLERS <= {getattr(f.fn, "__name__", "") for f in own.fns.values()}


def test_the_upload_field_takes_any_file_and_the_tab_answers_in_its_language(tmp_path, madeup_out):
    """Amendment 8: the upload field takes any file, so that the page library refuses none in English before the handler runs: a .docx
    and an empty file pass its preprocessing, and the tab answers with the brief's sentences in the page's language, the name of the
    file as it was given and shown as it is. A refused file writes nothing. A press without a file says so. With the export's columns
    set, a spreadsheet is taken and the sentence of the types names the export (amendment 1)."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=())
    [field] = [block for block in inside(files_tab(page)) if isinstance(block, gr.File)]
    assert field.file_types is None and field.type == "filepath" and field.file_count == "single"
    for name, data, dutch, english in (
            ("notes.docx", b"made-up", "notes\\.docx is niet aangenomen: de assistent leest pdf, png en e-mail (.eml).",
             "notes\\.docx was not accepted: the assistant reads PDF, PNG and e-mail (.eml)."),
            ("leeg.pdf", b"", "leeg\\.pdf is niet aangenomen: het bestand is leeg.", "leeg\\.pdf was not accepted: the file is empty."),
            ("Orderregels.csv", b"a;b", "Orderregels\\.csv is niet aangenomen: de assistent leest een export uit Exact pas als de kolommen "
             "zijn ingesteld onder Instellingen, Koppeling met Exact.", "Orderregels\\.csv was not accepted: the assistant reads an export "
             "from Exact only once its columns are set under Settings, Connection to Exact."),
            ("notes_v[1].docx", b"made-up", "notes\\_v\\[1\\]\\.docx is niet aangenomen: de assistent leest pdf, png en e-mail (.eml).",
             "notes\\_v\\[1\\]\\.docx was not accepted: the assistant reads PDF, PNG and e-mail (.eml).")):
        upload = uploaded(tmp_path, name, data)
        assert preprocess_file(field, upload) == upload, name                               # the page library lets it through
        assert (file_given(page, upload, "nl")["note"], file_given(page, upload, "en")["note"]) == (dutch, english), name
    assert not d.settings.watched_folder.exists()
    assert (file_given(page, None, "nl")["note"], file_given(page, None, "en")["note"]) == ("Kies eerst een bestand.", "Choose a file first.")
    page, prepared, d = tab_page(tmp_path / "set", madeup_out, cases=(), export_columns=EXPORT_COLUMNS)
    assert file_given(page, uploaded(tmp_path, "notes.docx", b"made-up"), "nl")["note"] == (
        "notes\\.docx is niet aangenomen: de assistent leest pdf, png, e-mail (.eml) en een export uit Exact (Excel of csv).")
    assert file_given(page, uploaded(tmp_path, "notes.docx", b"made-up"), "en")["note"] == (
        "notes\\.docx was not accepted: the assistant reads PDF, PNG, e-mail (.eml) and an export from Exact (Excel or CSV).")
    assert file_given(page, uploaded(tmp_path, "Orderregels.csv", b"a;b"), "nl")["note"].startswith("Orderregels\\.csv staat in de wachtrij.")
    assert [path.name for path in d.settings.watched_folder.iterdir()] == ["Orderregels.csv"]


def test_the_files_tab_stands_before_the_settings_and_is_wired(tmp_path, madeup_out):
    """The tab 'Bestanden' stands between 'In Exact invoeren' and 'Instellingen' (amendment 4): the four tabs in their order. It has
    fixed controls only: the title, the intro, the upload field and its button, which is inactive while no file is chosen (ruling O9),
    the note, then the heading "Laatst verwerkt" with "Lijst vernieuwen", the table and the sentence in its place while it has no line
    (the redesign's B4.4), and what the tab keeps for the session. The list is read when the page loads, when the tab is selected and
    with "Lijst vernieuwen"; the button gives the file and reads the list; the field makes the button active or inactive; the
    language switch relabels everything and clears the note."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=())
    tab = files_tab(page)
    language = [block for block in page.blocks.values() if isinstance(block, gr.Radio) and block.label == NL["language"]][0]
    assert [child.label for child in tab.parent.children] == [NL["review_tab"], NL["hand_tab"], NL["overview_tab"], NL["pricelist_tab"],
                                                              NL["files_tab"], NL["settings_tab"]]

    [kept] = [block for block in inside(tab) if isinstance(block, gr.State)]          # what the tab keeps for the session, in the tab

    def name(component) -> str:
        if component is tab:
            return "tab"
        if component is language:
            return "language"
        if component is kept:
            return "kept"
        if isinstance(component, gr.Button):
            return f"button {component.value}"
        return getattr(component, "elem_id", None) or getattr(component, "label", None) or type(component).__name__

    def bound(fn_name: str) -> tuple:
        [f] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == fn_name]
        return (sorted((name(page.blocks[block]) if block != page._id else "page", event) for block, event in f.targets),
                [name(component) for component in f.inputs], [name(component) for component in f.outputs])

    give, recheck_btn, refresh = f"button {NL['files_give']}", f"button {NL['files_recheck']}", f"button {NL['refresh']}"
    order = [name(block) for block in inside(tab) if isinstance(block, (gr.Markdown, gr.Button, gr.File, gr.Dataframe))]
    assert order == ["files-title", "files-intro", "files-upload", give, recheck_btn, "files-note", "files-done", refresh, "files-table", "files-empty"]
    assert bound("files_opened") == (sorted([("page", "load"), ("tab", "select"), (refresh, "click")]), ["language", "kept"],
                                     ["files-intro", "files-table", "files-note", "kept"])
    assert bound("file_given") == ([(give, "click")], ["files-upload", "language", "kept"], ["files-note", "files-table", "files-upload", "kept"])
    assert bound("file_chosen") == ([("files-upload", "change")], ["files-upload"], [give])
    assert bound("files_relabel") == ([("language", "change")], ["language", "kept"],
                                      ["tab", "files-title", "files-intro", "files-upload", give, recheck_btn, "files-note", "files-done", refresh,
                                       "files-table", "kept"])
    [table] = [block for block in inside(tab) if isinstance(block, gr.Dataframe)]
    [button] = [block for block in inside(tab) if isinstance(block, gr.Button) and block.value == NL["files_give"]]
    assert table.interactive is False and button.interactive is False and isinstance(tab.parent, gr.Tabs)
    assert kept_of(page) == {"last": None, "failed": False}
    relabelled = files_relabel(page, "en")
    assert [relabelled[key] for key in FILES_RELABEL[:7]] == [
        {"__type__": "update", "label": "Files"}, "## Add a file", EN["files_intro"],
        {"__type__": "update", "label": "Choose a file"}, {"__type__": "update", "value": "Give to the assistant"},
        {"__type__": "update", "value": "Check again"}, ""]
    assert (relabelled["done"], relabelled["refresh"]) == ("## Handled last", {"__type__": "update", "value": "Refresh the list"})
    assert relabelled["table"] == {"headers": ["Time", "File", "What the assistant did"], "data": []}
    assert relabelled["kept"] == {"last": None, "failed": False}


def applied(page, name: str, *args) -> None:
    """The page as the first function of that name leaves it for the inputs: the visibility and the value of each update it gives set
    on its block, and a text it gives for a Markdown set as that Markdown's value, as the page library shows them."""
    [f, *_] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
    for block, given in zip(f.outputs, f.fn(*args), strict=True):
        if isinstance(given, dict) and given.get("__type__") == "update":
            for key in ("visible", "value"):
                if key in given:
                    setattr(block, key, given[key])
        elif isinstance(given, str) and type(block).__name__ == "Markdown":
            block.value = given


def test_each_tab_has_its_headings_in_order(tmp_path, madeup_out):
    """B2.4 of the redesign, with B3.8: on each tab the headings the page shows follow its one h1, the tool's name in the head of the
    page, without skipping a level: an h2 heads each block of a tab and an h3 only a part inside a block. Each tab is walked as the
    buyer sees it once the page has read it: "Beoordelen" with a case in review chosen (its decisions, then its documents and the
    comparison with its three lists), "In Exact invoeren" with the confirmations to attach, which chunk 4 heads with an h2,
    "Prijslijst" with a supplier's stored prices and the part of its price list shown (it has no heading), and "Bestanden" with its
    two blocks, "Bestand toevoegen" and "Laatst verwerkt". The sections of "Instellingen" have a test of their own in
    test_settings_tab.py, and "Beoordelen" with a write to undo, whose part has an h3, is walked in test_review.py (B3.8)."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out, article_columns=ARTICLE_COLUMNS, article_decimal_comma=True)
    assert [block.value for block in page.blocks.values() if isinstance(block, gr.Markdown) and str(block.value).startswith("# ")] == [
        f"# {NL['title']}"]
    case = open_upload_case(d.settings.cases_root, [madeup_out / "MU07_conf.pdf"], "250107", "confirmation", datetime(2026, 11, 12, 9, 5))
    record_dispositions(case, run_case(case, d))                       # a price above the threshold: in review
    [show] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "show"]
    [state] = [given for block, given in zip(show.outputs, show.fn(case.case_id, "nl"), strict=True) if isinstance(block, gr.State)]
    assert state["case_id"] == case.case_id and state["lists"]["flags"]
    applied(page, "case_framed", case.case_id, "nl")
    applied(page, "record_shown", state, "nl")
    applied(page, "list_opened", "nl")
    applied(page, "done_opened", "nl", None)
    called(page, "prices_filed", PRICES_FILED, articles_export(tmp_path, "artikelen.csv", [["KM-1001", "Slang", "12,50"]]), "S01", "nl", None)
    applied(page, "pricelist_opened", "S01", "nl")
    applied(page, "pricelist_supplier_chosen", "S01", None, "nl")
    tabs = {block.id: block for block in page.blocks.values() if isinstance(block, gr.Tab)}
    shown = {name: shown_headings(tabs[name]) for name in ("beoordelen", "invoeren", "prijslijst", "bestanden")}
    # Beoordelen in layout B (round 2 of the redesign): the case list, the documents with the comparison under them, the decisions
    assert shown == {"beoordelen": [f"## {NL['review_cases']}", f"## {NL['documents']}", f"## {NL['record']}", f"### {NL['flags']}",
                                    f"### {NL['uncompared']}", f"### {NL['matches']}", f"## {NL['decisions']}"],
                     "invoeren": [f"## {NL['hand_confirmations']}"], "prijslijst": [],
                     "bestanden": [f"## {NL['files_title']}", f"## {NL['files_done']}"]}
    assert {name: skipped_headings(headings) for name, headings in shown.items()} == dict.fromkeys(shown, [])
    assert tabs["prijslijst"].children and [block for block in inside(tabs["prijslijst"]) if getattr(block, "elem_id", None) == "pricelist-list-part"
                                            and block.visible is True]                 # the walk went through the shown part


def test_the_intro_names_the_export_only_while_its_columns_are_set(tmp_path, madeup_out):
    """Amendment 1: the tab's intro names the export from Exact only while export_columns is set, read from the settings file as it is
    now, so that a save of part 2 of the block "Koppeling met Exact" shows at the next read of the tab."""
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=())
    assert files_opened(page, "nl")["intro"] == NL["files_intro"] and "export" not in NL["files_intro"] + EN["files_intro"]
    update_settings_file(tmp_path / "settings.json", {"export_columns": EXPORT_COLUMNS})       # as part 2 of the block saves them
    assert files_opened(page, "nl")["intro"] == NL["files_intro_export"] and files_relabel(page, "en")["intro"] == EN["files_intro_export"]


def test_a_try_out_given_on_the_tab_is_a_case_marked_as_a_try_out(tmp_path, madeup_out):
    """Amendment 9: a try-out confirmation given on the tab is handled as any file, and its line is marked as Task 33 marks its case.
    Ruling O10 (c): the mark stands behind every line that names a case made from a try-out, the outcomes guess and recheck as well,
    and behind no line of a supplier's case. What the case is now follows the mark (findings 3 and 4 of the owner's test)."""
    from aid.review.intake import append
    from aid.tryout import confirmation_pdf, made_from
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=(), test_mode=True, authorization_limit=None)
    pdf = confirmation_pdf(made_from(d.store, "250108"), "price_small", datetime(2026, 11, 12, 8, 59))
    file_given(page, uploaded(tmp_path, "PROEF orderbevestiging 250108.pdf", pdf), "nl")
    _pass(_Loop(d))
    assert files_opened(page, "nl")["table"]["data"] == [
        ["12-11-2026 09:00", "PROEF orderbevestiging 250108.pdf", "Zaak geopend voor inkooporder 250108 (proefdocument). Nu: vanzelf afgesloten."]]
    assert files_opened(page, "en")["table"]["data"][0][2] == "Case opened for purchase order 250108 (try-out document). Now: closed by itself."
    [tryout] = [path.name for path in d.settings.cases_root.glob("250108_*")]
    supplier = open_upload_case(d.settings.cases_root, [madeup_out / "MU01_conf.pdf"], "250101", "confirmation", datetime(2026, 11, 12, 9, 1))
    append(d.settings.cases_root, [("a.pdf", "guess", tryout), ("b.pdf", "recheck", tryout), ("c.pdf", "guess", supplier.case_id),
                                   ("d.pdf", "recheck", supplier.case_id)], datetime(2026, 11, 12, 9, 2))
    assert [row[2] for row in files_opened(page, "nl")["table"]["data"][:4]] == [
        "Inkooporder 250101 is binnen: de wachtende zaak is opnieuw gecontroleerd. Nu: wordt gelezen.",
        "Zaak geopend voor inkooporder 250101, afgeleid: kijk de zaak na. Nu: wordt gelezen.",
        "Inkooporder 250108 is binnen: de wachtende zaak is opnieuw gecontroleerd (proefdocument). Nu: vanzelf afgesloten.",
        "Zaak geopend voor inkooporder 250108, afgeleid: kijk de zaak na (proefdocument). Nu: vanzelf afgesloten."]


def test_a_list_that_cannot_be_read_says_so_and_leaves_the_table(tmp_path, madeup_out):
    """An intake file that cannot be read leaves the table as it was, and the note names the class of the error, as the tab In Exact
    invoeren says it. Ruling O13: the next read that succeeds clears that note, and only that note. Ruling O10 (c): a give while the file
    cannot be read gives the file and leaves the table, and so does a language switch, whose note then names the error in the new
    language; the table stays as it was, its headers too, until the list can be read. Ruling O19: such a switch keeps the upload given
    last, and a file given between a read that failed and one that succeeds keeps its note."""
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=())
    intake_file = d.settings.cases_root / INTAKE_FILE
    intake_file.mkdir(parents=True)
    failed = {language: [STRINGS[language]["settings_failed"].format(code=code) for code in ("IsADirectoryError", "PermissionError")]
              for language in ("nl", "en")}
    opened = files_opened(page, "nl")
    assert opened["table"] == {"__type__": "update"} and opened["note"] in failed["nl"] and opened["kept"] == {"last": None, "failed": True}
    relabelled = files_relabel(page, "en", opened["kept"])
    assert relabelled["table"] == {"__type__": "update"} and relabelled["note"] in failed["en"] and relabelled["kept"]["failed"] is True
    assert relabelled["tab"] == {"__type__": "update", "label": "Files"}
    intake_file.rmdir()
    again = files_opened(page, "nl", relabelled["kept"])
    assert again["note"] == "" and again["kept"] == {"last": None, "failed": False} and again["table"]["data"] == []
    assert files_opened(page, "nl", again["kept"])["note"] == {"__type__": "update"}           # a note of a give stays as it is
    intake_file.mkdir()
    upload = uploaded(tmp_path, "MU01_conf.pdf", b"%PDF-1.4 made-up")
    given = file_given(page, upload, "nl", again["kept"])
    assert given["note"].startswith("MU01\\_conf\\.pdf staat in de wachtrij.") and given["table"] == {"__type__": "update"}
    assert [path.name for path in d.settings.watched_folder.iterdir()] == ["MU01_conf.pdf"] and given["kept"]["failed"] is False
    # ruling O19: a language switch that cannot read the list keeps the upload given last, so that the same upload again gives nothing
    relabelled = files_relabel(page, "en", given["kept"])
    assert relabelled["kept"] == {"last": given["kept"]["last"], "failed": True}
    assert file_given(page, upload, "en", relabelled["kept"])["note"] == {"__type__": "update"}
    # a file given between a read that failed and a read that succeeds: the note of the give is no note of the list, and stays
    failed = files_opened(page, "nl", given["kept"])
    gave = file_given(page, uploaded(tmp_path, "MU02_conf.pdf", b"%PDF-1.4 made-up"), "nl", failed["kept"])
    assert failed["kept"]["failed"] is True and gave["kept"]["failed"] is False
    intake_file.rmdir()
    assert files_opened(page, "nl", gave["kept"])["note"] == {"__type__": "update"}


def test_one_press_gives_one_file_and_its_note_stays(tmp_path, madeup_out):
    """Ruling O9 (finding 10): "Aan de assistent geven" is active only while a file is chosen. A second give of the same upload (a double
    click sends the same uploaded file twice) puts nothing into the watched folder and leaves the note of the first, and so does a
    press that finds the field emptied by the press before it; a call without a file when no give came before it says 'Kies eerst een
    bestand.'. The same file chosen again is a new upload (the page library writes it anew), given again under the name _2, which its
    note names (ruling O10 (c)); a refused file's note stays the same way."""
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=())
    watched = d.settings.watched_folder
    chosen = handler(page, "file_chosen")
    assert chosen(None) == {"__type__": "update", "interactive": False} and chosen("") == {"__type__": "update", "interactive": False}
    conf = (madeup_out / "MU01_conf.pdf").read_bytes()
    upload = uploaded(tmp_path, "MU01_conf.pdf", conf)
    assert chosen(upload) == {"__type__": "update", "interactive": True}
    first = file_given(page, upload, "nl")
    accepted = "MU01\\_conf\\.pdf staat in de wachtrij. De uitkomst verschijnt na verwerking onder Laatst verwerkt."
    assert first["note"] == accepted and first["upload"] == {"__type__": "update", "value": None} and first["kept"]["last"] is not None
    nothing = {"note": {"__type__": "update"}, "table": {"__type__": "update"}, "upload": {"__type__": "update"}, "kept": first["kept"]}
    assert file_given(page, upload, "nl", first["kept"]) == nothing                       # a double click: the same upload again
    assert file_given(page, None, "nl", first["kept"]) == nothing                         # a press that finds the field emptied
    assert [path.name for path in watched.iterdir()] == ["MU01_conf.pdf"]
    assert file_given(page, None, "nl")["note"] == "Kies eerst een bestand." and file_given(page, None, "en")["note"] == "Choose a file first."
    stat = Path(upload).stat()
    os.utime(upload, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))           # chosen again: the page library writes it anew
    second = file_given(page, upload, "nl", first["kept"])
    assert second["note"] == ("MU01\\_conf\\_2\\.pdf staat in de wachtrij. De uitkomst verschijnt na verwerking onder Laatst verwerkt.")
    assert sorted(path.name for path in watched.iterdir()) == ["MU01_conf.pdf", "MU01_conf_2.pdf"] and second["kept"] != first["kept"]
    refused = uploaded(tmp_path, "notes.docx", b"made-up")
    note = file_given(page, refused, "en", second["kept"])
    assert note["note"].startswith("notes\\.docx was not accepted") and file_given(page, refused, "en", note["kept"])["note"] == {"__type__": "update"}
    assert file_given(page, None, "en", note["kept"])["note"] == {"__type__": "update"}


NAMES = ["# kop.docx", "1. lijst.docx", "- streep.docx", "+ plus.docx", "www.example.com.pdf", "sales@s01.example.com.docx",
         "a&amp;b &lt;i&gt; &copy;.docx", "[link](x) `code` _em_ $$x$$ {b}.docx", "x  y   z.docx", "~~doorgehaald~~.docx"]


def test_the_note_shows_the_name_as_it_is(tmp_path, madeup_out):
    """Ruling O12 (finding 13): every character of the file's name that Markdown or HTML reads is made harmless, at the start of the line
    too, so that the note shows the name as text, without a heading, a list, a quote, code, emphasis, a link, an entity or a formula,
    and with its spaces: rendered (with strike-through, as the page library renders it), the note is one paragraph that reads as the
    name and the sentence once its white space is folded as a browser folds it; no mark of an autolink is left; the note shows no
    formula at all (ruling O19: the white space is folded before the comparison, so that only the no-break spaces keep a name's
    spaces)."""
    from markdown_it import MarkdownIt
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=())
    [field] = [block for block in inside(files_tab(page)) if isinstance(block, gr.Markdown) and block.elem_id == "files-note"]
    assert field.latex_delimiters == []
    renderer = MarkdownIt("commonmark").enable("strikethrough")
    for name in NAMES:
        note = file_given(page, uploaded(tmp_path, name, b"made-up"), "nl")["note"]
        html = renderer.render(note)
        assert html.startswith("<p>") and html.count("<p>") == 1 and not re.search(r"<(?!/?p>)", html), name
        text = re.sub(r"&(amp|lt|gt|quot);", lambda m: {"amp": "&", "lt": "<", "gt": ">", "quot": '"'}[m[1]], html[3:-5])
        shown = re.sub(r"[ \t\n]+", " ", text)              # as a browser shows it: white space folded, a no-break space kept as a space
        key = "files_accepted" if name.endswith(".pdf") else "files_refused:type"            # the PDF lies in the watched folder as given
        assert shown.replace("\u00a0", " ") == STRINGS["nl"][key].format(name=name), name
        assert "www." not in note and re.search(r"(?<!\\)@", note) is None, name                # no autolink of a web or e-mail address
    for name in ("> quote *em* <b>|.docx",):               # characters Windows forbids in a file name still render as text via _literal
        note = STRINGS["nl"]["files_refused:type"].format(name=_literal(name))
        html = renderer.render(note)
        assert html.startswith("<p>") and html.count("<p>") == 1 and not re.search(r"<(?!/?p>)", html), name
        text = re.sub(r"&(amp|lt|gt|quot);", lambda m: {"amp": "&", "lt": "<", "gt": ">", "quot": '"'}[m[1]], html[3:-5])
        shown = re.sub(r"[ \t\n]+", " ", text)
        assert shown.replace("\u00a0", " ") == STRINGS["nl"]["files_refused:type"].format(name=name), name


FILES_LABELS = ("files_outcome:", "files_skipped:", "files_error")          # the keys of the labels of the tab's table


def label_patterns() -> dict[str, re.Pattern]:
    """The Dutch label of each key of the tab's table as a pattern, a placeholder standing for any text."""
    return {key: re.compile(re.sub(r"\\\{\w+\\\}", "(.+?)", re.escape(value))) for key, value in NL.items() if key.startswith(FILES_LABELS)}


# The references to sections 2.7 and 2.8 in the manual, section by section, each read by hand: each one to 2.7 is to the tab "Bestanden"
# or to what its table says (the lines of intake.jsonl, a file set aside after 30 days), each one to 2.8 to the settings on the page. A
# reference added, moved or taken away fails the test until it is read and counted here.
# The merge with Task 41 added three, read as the others: in 2.5 the grey banner's line names the tab "Bestanden" (2.7), and in the
# cart's walk of 3.17 step 2 names that tab (2.7) and step 3 the settings of the tab "Instellingen" (2.8).
REFERENCES = {"1": {"2.7": 1}, "2.2": {"2.7": 2, "2.8": 1}, "2.3": {"2.8": 1}, "2.5": {"2.7": 1}, "3.1": {"2.7": 3}, "3.2": {"2.8": 2},
              "3.3": {"2.7": 1}, "3.6": {"2.7": 2}, "3.7": {"2.7": 1, "2.8": 2}, "3.12": {"2.7": 3}, "3.13": {"2.7": 3}, "3.16": {"2.8": 1},
              "3.14": {"2.7": 1}, "3.15": {"2.8": 1}, "3.17": {"2.7": 8, "2.8": 3}, "4.1": {"2.8": 1}, "4.2": {"2.8": 2}, "4.5": {"2.7": 1},
              "5": {"2.7": 3, "2.8": 1}}
# 3.2, 3.7 and 3.17 each send the reader to "Uw eigen adressen in de proefstand" in 2.8, the own addresses of the test mode; 3.14 sends
# the reader to 2.7 for a purchase order of the folder for purchase orders that stays unread and is set aside, and 3.15 to 2.8 for the
# setting that sends every case of the first weeks to the buyer.


def test_the_documents_say_what_the_files_tab_does():
    """The manual's new section 2.7 quotes the tab word for word, its settings section is 2.8 and every reference follows; the hint of a
    case that waits for its order names the tab (amendment 2), in 2.2 and in the Dutch guide, and no sentence tells the buyer any more
    to drag or save a document into the folder the aid reads; the guide gives the brief's sentence and the cart's (amendment 5).
    Ruling O10 (b): every label that the table of 2.7 quotes is a label of the tab, and every label of the tab is quoted there; every
    quote of the guide's paragraph "Bestanden" is a text of the page or a part of one; and the references to 2.7 and 2.8 are those
    read by hand (REFERENCES)."""
    manual, whole = manual_sections(), Path("aid/MANUAL.md").read_text(encoding="utf-8")
    files = manual["2.7"]
    patterns = label_patterns()
    table = [line for line in files.splitlines() if line.startswith('| "')]
    first = [re.match(r'\| "([^"]+)" \|', line)[1] for line in table]
    quoted = [quote for line in table for quote in re.findall(r'"([^"]+)"', line)]
    for label in first:
        assert any(pattern.fullmatch(label) for pattern in patterns.values()), label
    for key, pattern in patterns.items():
        assert any(pattern.fullmatch(quote) for quote in quoted), key
    [paragraph] = [line for line in manual["7"].splitlines() if line.startswith("**Bestanden.**")]
    for quote in re.findall(r'"([^"]+)"', paragraph):
        assert (any(pattern.fullmatch(quote) for pattern in patterns.values()) or any(quote in value for value in NL.values())), quote
    references = {}
    for number, text in manual.items():
        body = text.split("\n", 1)[1]
        for target in ("2.7", "2.8"):
            if found := len(re.findall(rf"(?<![\d.]){re.escape(target)}(?!\d)", body)):
                references.setdefault(number, {})[target] = found
    assert references == REFERENCES
    # rulings O3, O8, O11 and O14: what the table shows, a file set aside, the lines that wait, a pass cut off
    assert "the last 20 lines" in files and "each case checked again" in files and "names its document alone, without its e-mail" in files
    assert "30 days after its first line" in files and "starts its 30 days anew" in files
    assert "for 30 days" in manual["3.13"] and "\"Export uit Exact zonder orderregels: niets gedaan\"" in manual["3.13"]
    assert "those it set aside after 30 days" in manual["3.1"] and "is set aside after 30 days" in manual["3.6"]
    assert "writes them before the lines of a later pass" in manual["3.6"] and "lost only when the runner stops" in manual["3.6"]
    assert "stopped in the middle of a pass" in manual["4.5"] and "and so does a file it could not read for 30 days" in manual["3.17"]
    assert "a line for each document, each attachment of an e-mail and each case checked again" in files
    assert f"as \"{NO_ORDER_LINES}\"" in manual["3.13"]                         # the digest's reason as the scan gives it
    # the second review round: O18 (a set-aside told three times), O20 (30 days in the older sentences), O21 and O22
    assert f"as \"{SET_ASIDE_REASON.format(n=30)}\"" in files and f"as \"{SET_ASIDE_REASON.format(n=30)}\"" in manual["3.6"]
    assert "not read after 30 days; moved to processed/" in manual["3.6"] and "a line that waits because the file cannot be written" in manual["3.6"]
    assert "for 30 days, so once the layout is right within that time" in manual["3.12"]
    assert "until the layout is saved, for 30 days at most" in manual["3.17"]
    assert "stays in the inbox for 30 days" in manual["5"] and f"\"{NL['files_error:version']}\"" in manual["5"]
    four_five = manual["4.5"]
    for words in ("its error line, a skip line or \"Al eerder ontvangen: niets gedaan\"", "The purchase order or the case exists all the same",
                  "is named only in `cases/review_items.jsonl`", "it loses only the lines that still waited",
                  "leaves its old case in review beside the new one"):
        assert words in four_five, words
    assert "({ } ! $ * and the backtick" in files and "naming the file as it lies in `inbox/`" in files
    assert files.startswith("### 2.7 The tab Bestanden\n") and manual["2.8"].startswith("### 2.8 Your settings on the page\n")
    for key in ("files_title", "files_intro", "files_choose", "files_give", "files_done", "refresh", "files_column:time", "files_column:file",
                "files_column:what", "files_choose_first"):
        assert f"\"{NL[key]}\"" in files, key                                           # quoted word for word
    for key, name in (("files_accepted", "Inkooporder 250108.pdf"), ("files_refused:type", "Inkooporder 250108.docx"),
                      ("files_refused:empty", "Inkooporder 250108.pdf"), ("files_refused:export", "Orderregels.xlsx")):
        assert f"\"{NL[key].format(name=name)}\"" in files, key
    assert "een export uit Exact (Excel of csv)" in files and "3.17" in files and "--share" in files
    assert "\"Inkooporder 250101 is binnen: de wachtende zaak is opnieuw gecontroleerd\"" in files
    assert "The page has six tabs: \"Beoordelen\" (this section), \"In Exact invoeren\" (section 2.6), \"Overzicht\" (section 2.9), \"Prijslijst\" (section 4.3), " \
           "\"Bestanden\" (section 2.7) and \"Instellingen\" (section 2.8)." in manual["2.2"]         # the tab Prijslijst came with Task 42
    assert f"\"{NL['waiting_hint:po'].format(number='250101')}\"" in manual["2.2"]
    assert "geef dan de pdf of de e-mail van Exact op het tabblad Bestanden" in manual["7"]
    for words in ("folder the assistant reads", "sleep dan de pdf", "save the PDFs into `inbox/`", "sla het op in de map inbox",
                  "put it into `inbox/` again", "put the file into `inbox/` again"):
        assert words not in whole, words
    assert "map die de assistent leest" not in manual["2.2"] + manual["5"] + manual["7"]       # the hints, the troubleshooting, the guide
    guide = manual["7"]
    assert "Komt een document niet vanzelf binnen, geef het dan op het tabblad Bestanden." in guide
    assert ("Voor een winkelwagen: maak eerst in Exact de export van de orderregels en geef die aan de assistent op het tabblad Bestanden."
            in guide)
    for section in ("3.1", "3.3", "3.7", "3.13", "3.17", "5"):
        assert "section 2.7" in manual[section] or "tab \"Bestanden\"" in manual[section], section
    readme = Path("aid/README.md").read_text(encoding="utf-8")
    assert "tab \"Bestanden\"" in readme and "intake.jsonl" in readme


# --- the redesign of the page (chunk 4): the table of the tab 'Bestanden' on the page's timer, a sentence in place of an empty one ---

def test_the_files_table_follows_by_itself(tmp_path, madeup_out):
    """B4.4 of the redesign: the page's timer reads the table "Laatst verwerkt" again every 30 seconds, as files_opened reads it, so
    that what the runner did with a file given shows within a minute without a press, through a handler of its own (files_ticked)
    that gives the table, shown while it has a line, and the sentence in its place while it has none (files-empty), and nothing else:
    neither the field, the note nor what the tab keeps. It runs as well with every other read of the table (the page loaded, the tab
    selected, "Lijst vernieuwen", "Aan de assistent geven", the language switch), so that the table and the sentence never stand
    together; it writes nothing, and an intake file that cannot be read leaves both as they are. The drop zone is 120 px high (round 2). None
    of it is on a page opened on a public share link or without a settings file, where the tab keeps its one line."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=())
    tab = files_tab(page)
    by_id = {block.elem_id: block for block in inside(tab) if getattr(block, "elem_id", None)}
    table, empty, refresh, give = (by_id[f"files-{part}"] for part in ("table", "empty", "refresh", "give"))
    assert tab.children[tab.children.index(table) + 1] is empty                  # the sentence stands in the place of the table
    assert (empty.value, empty.visible, empty.elem_classes, table.visible) == (NL["files_empty"], False, ["empty-line"], True)
    assert by_id["files-upload"].height == 120                                   # round 2 of the redesign: 120 px
    [timer] = [block for block in page.blocks.values() if isinstance(block, gr.Timer)]
    language = [block for block in page.blocks.values() if isinstance(block, gr.Radio) and block.label == NL["language"]][0]
    [opened] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "files_opened"]
    [tick] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "files_ticked"]
    assert sorted(tick.targets) == sorted([(page._id, "load"), (timer._id, "tick"), (tab._id, "select"), (refresh._id, "click"),
                                           (give._id, "click"), (language._id, "change")])
    assert tick.inputs == [language] and tick.outputs == [table, empty] and tick.show_progress == "hidden"
    assert (timer._id, "tick") not in opened.targets           # the read that may clear the note of a failed read stays off the timer
    # an intake file that cannot be read: the screen keeps what it showed
    intake_file = d.settings.cases_root / INTAKE_FILE
    intake_file.mkdir(parents=True)
    assert tick.fn("nl") == ({"__type__": "update"}, {"__type__": "update"})
    intake_file.rmdir()
    # no line yet: the sentence in place of the table, whose headers follow the language all the same
    for language_now, strings in (("nl", NL), ("en", EN)):
        listed, line = tick.fn(language_now)
        assert listed == {"__type__": "update", "value": files_opened(page, language_now)["table"], "visible": False}, language_now
        assert line == {"__type__": "update", "value": strings["files_empty"], "visible": True}, language_now
    # a file given, which the runner handles at its next pass: the table as files_opened reads it, without a press
    file_given(page, uploaded(tmp_path, "MU01_conf.pdf", (madeup_out / "MU01_conf.pdf").read_bytes()), "nl")
    _pass(_Loop(d))
    for language_now, strings in (("nl", NL), ("en", EN)):
        listed, line = tick.fn(language_now)
        assert listed == {"__type__": "update", "value": files_opened(page, language_now)["table"], "visible": True}, language_now
        assert line == {"__type__": "update", "value": strings["files_empty"], "visible": False}, language_now
    assert tick.fn("nl")[0]["value"]["data"] == [
        ["12-11-2026 09:00", "MU01_conf.pdf", "Zaak geopend voor inkooporder 250101. Nu: vanzelf afgesloten."]]
    kept = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    for _ in range(3):
        tick.fn("nl")
    assert {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()} == kept      # a tick writes nothing
    # neither on a public share link nor without a settings file, where the tab keeps its one line and its one relabel
    for share, file, key in ((True, True, "settings_share"), (False, False, "settings_no_file")):
        other = tab_page(tmp_path / key, madeup_out, cases=(), share=share, file=file)[0]
        assert "files_ticked" not in {getattr(f.fn, "__name__", "") for f in other.fns.values()}, key
        assert [type(child).__name__ for child in files_tab(other).children] == ["Markdown"], key
        [relabel] = [f.fn for f in other.fns.values() if files_tab(other) in f.outputs]
        assert relabel("nl") == (NL[key], {"__type__": "update", "label": NL["files_tab"]}), key
    assert (NL["files_empty"], EN["files_empty"]) == (
        "Nog geen bestanden verwerkt. Wat de assistent met een bestand doet, komt hier vanzelf.",
        "No files handled yet. What the assistant does with a file appears here by itself.")
    manual = manual_sections()
    assert f"\"{NL['files_empty']}\"" in manual["2.7"] and "every 30 seconds" in manual["2.7"]
    assert "\"Tijd\" (when the runner handled the file, as \"12-11-2026 09:00\")" in manual["2.7"]
    [guide] = [line for line in manual["7"].splitlines() if line.startswith("**Bestanden.**")]
    assert "elke 30 seconden" in guide and "druk op \"Lijst vernieuwen\" om het te zien" not in guide


# --- the tab 'Prijslijst' and the one press for the article prices of a price list (Task 42) ---

from datetime import timedelta  # noqa: E402

from aid.pricelist import current_prices, kept_columns, stored_prices  # noqa: E402
from aid.review.pricelist_page import LIST_COLUMNS, carry_out  # noqa: E402
from aid.tests.helpers import write_sheet  # noqa: E402

COLUMN_FIELDS = tuple(f"column:{column}" for column in LIST_COLUMNS)                            # the five column fields of the tab
PRICELIST_OPENED = ("notice", "body", "supplier", "state", "list_part")                        # what each handler of the tab gives
SUPPLIER_CHOSEN = ("state", "list_part", *COLUMN_FIELDS, "table", "note", "carry", "viewed")
PRICES_FILED = ("export_note", "export", "supplier", "state", "list_part", "given", "notice")
PRICES_REMOVED = ("export_note", "supplier", "state", "list_part", "table", "note", "carry", "viewed", "notice")
LIST_CHOSEN = (*COLUMN_FIELDS, "table", "note", "carry", "viewed")
PRICELIST_SHOWN = ("table", "note", "carry", "viewed", "began")
CARRIED_OUT = ("table", "note", "carry", "viewed")
PRICELIST_RELABEL = ("tab", "notice", "intro", "supplier", "remove", "state", "export", "file_button", "export_note", "list", *COLUMN_FIELDS, "hint",
                     "view", "table_empty", "table", "note", "carry", "viewed")
PRICELIST_HANDLERS = {"pricelist_opened", "pricelist_supplier_chosen", "pricelist_export_chosen", "prices_filed", "prices_removed", "pricelist_file_chosen",
                      "pricelist_column_chosen", "pricelist_shown", "pricelist_carried_out", "pricelist_relabel", "pricelist_record_shown",
                      "pricelist_tier_shown"}
ARTICLE_COLUMNS = {"item_code": "Artikel", "price": "Inkoopprijs"}                              # as part 3 of the block saves them
SAME = {"__type__": "update"}
OWN = ["item_code", "price", "basis", "valid_from", "valid_to"]                                # a list with the aid's own titles: its fields


def pricelist_tab(page):
    gr = import_gradio()
    [tab] = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == NL["pricelist_tab"]]
    return tab


def called(page, name: str, names: tuple, *args) -> dict:
    """What a handler of the tab 'Prijslijst' gives, by the names of its outputs."""
    return dict(zip(names, handler(page, name)(*args), strict=True))


def articles_export(tmp_path: Path, name: str, rows: list[list], titles: tuple = ("Artikel", "Omschrijving", "Inkoopprijs")) -> str:
    """A made-up export of articles as the page library hands an upload over: a title above the row of column titles, then the rows."""
    folder = tmp_path / "gradio" / str(next(_UPLOADS))
    return str(write_sheet(folder / name, [["Artikelen van een leverancier (verzonnen voorbeeld)"], [], list(titles), *rows]))


def price_list(tmp_path: Path, name: str, rows: list[tuple], titles: tuple = ("item_code", "price", "basis", "valid_from", "valid_to")) -> str:
    """A made-up price list as the page library hands an upload over: its row of titles, then the rows."""
    folder = tmp_path / "gradio" / str(next(_UPLOADS))
    return str(write_sheet(folder / name, [list(titles), *[list(row) for row in rows]]))


class Clock:
    """A clock that the test moves: the page's Deps ask it the time of an export, of a press and of a tick."""

    def __init__(self, now: datetime):
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def later(self, minutes: int = 1) -> None:
        self.now += timedelta(minutes=minutes)


def pricelist_page(tmp_path: Path, madeup_out: Path, cases=(), **values) -> tuple:
    """The review page with the columns of the export of articles set, on a clock that the test moves: (the page, the Deps, the clock)."""
    path = settings_file(tmp_path, **({"article_columns": ARTICLE_COLUMNS, "article_decimal_comma": True} | values))
    settings = load_settings(path)
    clock = Clock(datetime(2026, 11, 20, 9, 15))
    d = deps(tmp_path, madeup_out, writer=PreparedWriter(settings.cases_root / "prepared")).model_copy(update={"settings": settings, "clock": clock})
    for minute, name in enumerate(cases):
        case = open_upload_case(settings.cases_root, [madeup_out / f"{name}_conf.pdf"], PO[name], "confirmation", datetime(2026, 11, 12, 9, minute))
        record_dispositions(case, run_case(case, d))
    return build_app(d, settings_file=path), d, clock


def test_the_price_list_tab_shows_the_view_and_puts_the_changes_on_the_list(tmp_path, madeup_out):
    """The tab's flow (amendment 4): the export of a supplier's articles is given and stored; the supplier's price list is viewed, which
    writes nothing (rule 3); the press puts exactly the changes of the view on the list In Exact invoeren and keeps the list's columns
    for the supplier (rules 4 and 9), beside the stored prices and never in the settings file (ruling Z9 of the review round), and
    shows the table again with what became of each row (ruling Z10); a price ticked as entered is the current price at the next view
    (amendment 2)."""
    page, d, clock = pricelist_page(tmp_path, madeup_out)
    root = d.settings.cases_root
    opened = called(page, "pricelist_opened", PRICELIST_OPENED, None, "nl")
    assert opened["notice"] == {"__type__": "update", "value": "", "visible": False} and opened["body"] == {"__type__": "update", "visible": True}
    assert (opened["supplier"]["choices"], opened["supplier"]["value"]) == ([], None)
    assert opened["state"] == "Kies eerst een leverancier." and opened["list_part"] == {"__type__": "update", "visible": False}
    chosen = called(page, "pricelist_supplier_chosen", SUPPLIER_CHOSEN, " S01 ", None, "nl")
    assert chosen["state"] == ("Van S01 zijn nog geen inkoopprijzen opgenomen. Geef eerst de export van de artikelen van deze leverancier "
                               "uit Exact.") and chosen["list_part"] == {"__type__": "update", "visible": False}
    export = articles_export(tmp_path, "artikelen S01.csv", [["KM-1001", "Slang", "12,50"], ["KM-1002", "Klem", "8,00"], ["KM-1003", "Ring", "op aanvraag"]])
    filed = called(page, "prices_filed", PRICES_FILED, export, " S01 ", "nl", None)
    assert filed["export_note"] == "Inkoopprijzen van S01 opgenomen: 2 artikelen; 1 rij overgeslagen." + NOT_FOUND
    assert filed["export"] == {"__type__": "update", "value": None} and filed["given"] is not None
    assert (filed["supplier"]["choices"], filed["supplier"]["value"]) == (["S01"], "S01")
    assert filed["state"] == "Inkoopprijzen van S01 opgenomen op 20-11-2026 09:15 uit artikelen S01\\.csv: 2 artikelen."
    assert filed["list_part"] == {"__type__": "update", "visible": True}
    assert current_prices(root, "S01") == ({"KM-1001": "12.50", "KM-1002": "8.00"}, "2026-11-20T09:15:00")
    clock.later(15)
    listed = price_list(tmp_path, "prijslijst.csv", [("KM-1001", "12,70", "", "", ""), ("KM-1002", "8,00", "", "", ""), ("KM-9999", "4,10", "", "", "")])
    fields = called(page, "pricelist_file_chosen", LIST_CHOSEN, listed, "S01", "nl")
    offered = [("(staat niet in het bestand)", ""), *[(title, title) for title in OWN]]
    assert [fields[name] for name in COLUMN_FIELDS] == [{"__type__": "update", "choices": offered, "value": title} for title in OWN]
    assert fields["carry"] == {"__type__": "update", "interactive": False} and fields["viewed"] is None
    before = files_of(tmp_path)
    viewed = called(page, "pricelist_shown", PRICELIST_SHOWN, listed, "S01", *OWN, "nl")
    assert viewed["table"] == {"headers": ["Artikel", "Inkoopprijs in Exact", "Prijs op de lijst", "Uitkomst"],
                               "data": [["KM-1001", "12,50", "12,70", "prijs verandert"], ["KM-1002", "8,00", "8,00", "ongewijzigd"],
                                        ["KM-9999", "", "", "artikel niet bekend in Exact"]]}
    assert viewed["note"] == ("1 prijs verandert, 1 blijft gelijk, 1 rij overgeslagen. "
                              f"{NL['pricelist_unknown_one'].format(articles='KM' + chr(92) + '-9999')}")   # the line of new articles (17 November)
    assert viewed["carry"] == {"__type__": "update", "interactive": True} and viewed["viewed"]["supplier"] == "S01"
    assert files_of(tmp_path) == before                                                    # rule 3: a view writes nothing anywhere
    clock.later(1)
    settings_before = (tmp_path / "settings.json").read_bytes()
    done = called(page, "pricelist_carried_out", CARRIED_OUT, listed, "S01", *OWN, viewed["viewed"], "nl")
    assert done == {"table": viewed["table"], "note": ("1 prijswijziging staat op de lijst In Exact invoeren. "
                                                       f"{NL['pricelist_unknown_one'].format(articles='KM' + chr(92) + '-9999')}"),
                    "carry": {"__type__": "update", "interactive": False}, "viewed": None}
    [change] = open_changes(root / "prepared")
    assert (change.article_code, change.old_value, change.new_value, change.case_ids) == ("KM-1001", "12.50", "12.70", ["pricelist_S01_20261120T093100"])
    [logged] = WriteLog(root / "pricelists" / "2026-11-20").entries()
    assert logged.entry_id == change.ids[0] and logged.evidence["file"] == "prijslijst.csv"
    assert kept_columns(root) == {"S01": dict(zip(LIST_COLUMNS, OWN))}                       # kept for the supplier, as data
    assert (tmp_path / "settings.json").read_bytes() == settings_before                      # the press never changes the settings file
    written = sorted(path.relative_to(root).as_posix() for path in files_of(root))
    [table] = [name for name in written if re.fullmatch(r"pricelists/2026-11-20/comparison_20261120T093100_[0-9a-f]{8}\.csv", name)]
    assert [name for name in written if name != table] == [                                 # P27: the press is recorded with its table
        "exact/article_prices.json", "exact/pricelist_columns.json", "prepared/prepared_changes.csv", "pricelists/2026-11-20/write_log.jsonl",
        "pricelists/record.jsonl"]
    # the tab In Exact invoeren shows the row, and the same press again changes nothing more
    assert [text for text, _ in shown(page, "list_opened", "nl")["rows"]["choices"]] == ["artikel KM-1001: inkoopprijs 12,50 → 12,70"]
    again = called(page, "pricelist_carried_out", CARRIED_OUT, listed, "S01", *OWN, None, "nl")
    assert again == {"table": SAME, "note": SAME, "carry": {"__type__": "update", "interactive": False}, "viewed": None}
    assert len(WriteLog(root / "pricelists" / "2026-11-20").entries()) == 1
    # the same list viewed and carried out again adds no row to the list (rule 5)
    clock.later(1)
    second = called(page, "pricelist_shown", PRICELIST_SHOWN, listed, "S01", *OWN, "nl")
    assert second["table"]["data"][0] == ["KM-1001", "12,50", "12,70", "prijs verandert"]     # not entered yet: Exact holds the old price
    assert called(page, "pricelist_carried_out", CARRIED_OUT, listed, "S01", *OWN, second["viewed"], "nl")["note"] == (
        f"1 prijswijziging staat op de lijst In Exact invoeren. {NL['pricelist_unknown_one'].format(articles='KM' + chr(92) + '-9999')}")
    [change] = open_changes(root / "prepared")
    assert len(change.ids) == 2 and shown(page, "list_opened", "nl")["tab"]["label"] == "In Exact invoeren (1)"
    # ticked as entered, the new price is the current price: the list then leaves it as it is
    clock.later(1)
    ticked = shown(page, "changes_entered", [value_of(shown(page, "list_opened", "nl"), "KM-1001")], "nl")
    assert ticked["note"] == "1 wijziging verwerkt in de werklijst."
    clock.later(1)
    third = called(page, "pricelist_shown", PRICELIST_SHOWN, listed, "S01", *OWN, "en")
    assert third["table"] == {"headers": ["Article", "Purchase price in Exact", "Price on the list", "Outcome"],
                              "data": [["KM-1001", "12.70", "12.70", "unchanged"], ["KM-1002", "8.00", "8.00", "unchanged"],
                                       ["KM-9999", "", "", "article not known in Exact"]]}
    assert third["note"] == f"0 prices change, 2 stay the same, 1 row passed over. {EN['pricelist_unknown_one'].format(articles='KM' + chr(92) + '-9999')}"
    assert called(page, "pricelist_carried_out", CARRIED_OUT, listed, "S01", *OWN, third["viewed"], "en")["note"] == (
        f"0 price changes are on the list Enter in Exact. {EN['pricelist_unknown_one'].format(articles='KM' + chr(92) + '-9999')}")
    assert len(prepared_lines(root)) == 2


def test_a_carry_out_gives_the_tab_in_exact_invoeren_its_count_at_once(tmp_path, madeup_out):
    """Finding P4 of the rehearsal of 16 November: after "Op de lijst In Exact invoeren zetten" the label "In Exact invoeren (n)"
    followed only at the page's timer, up to 30 seconds later. The press is followed by the read of that label alone
    (hand_label_read, which the tab returns), without the queue, so that hand_label_ticked stays bound once, to the timer, and
    nothing the buyer ticked on that tab is touched."""
    gr = import_gradio()
    page, d, clock = pricelist_page(tmp_path, madeup_out)
    tab = hand_tab(page)
    language = [block for block in page.blocks.values() if isinstance(block, gr.Radio) and block.label == NL["language"]][0]
    [carry] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "pricelist_carried_out"]
    chained = [f for f in page.fns.values() if f.trigger_after == carry._id]
    assert sorted(getattr(f.fn, "__name__", "") for f in chained) == ["hand_label_read", "pricelist_record_shown", "pricelist_tier_shown",
                                                                    "pricelist_waiting_shown"]
    [after] = [f for f in chained if getattr(f.fn, "__name__", "") == "hand_label_read"]
    assert after.inputs == [language] and after.outputs == [tab]
    assert after.queue is False and after.show_progress == "hidden"
    [tick] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "hand_label_ticked"]
    assert tick.outputs[0] is tab
    export = articles_export(tmp_path, "artikelen S01.csv", [["KM-1001", "Slang", "12,50"], ["KM-1002", "Klem", "8,00"]])
    called(page, "prices_filed", PRICES_FILED, export, "S01", "nl", None)
    clock.later(1)
    listed = price_list(tmp_path, "prijslijst.csv", [("KM-1001", "12,70", "", "", ""), ("KM-1002", "8,40", "", "", "")])
    assert after.fn("nl") == {"__type__": "update", "label": NL["hand_tab"]}
    viewed = called(page, "pricelist_shown", PRICELIST_SHOWN, listed, "S01", *OWN, "nl")
    called(page, "pricelist_carried_out", CARRIED_OUT, listed, "S01", *OWN, viewed["viewed"], "nl")
    assert after.fn("nl") == {"__type__": "update", "label": "In Exact invoeren (2)"}
    assert after.fn("en") == {"__type__": "update", "label": EN["hand_tab_count"].format(n=2)}
    (d.settings.cases_root / "prepared" / MARKS_FILE).mkdir()                # a list that cannot be read leaves the label as it is
    assert after.fn("nl") == SAME
    manual = manual_sections()["2.6"]
    assert '"Op de lijst In Exact invoeren zetten" on the tab "Prijslijst"' in manual


def test_the_copy_buttons_are_bound_before_the_read_of_the_list(tmp_path, madeup_out):
    """Finding P5 of the rehearsal of 16 November: rows that a price list had just put on the list showed for about a second without
    their copy buttons, because the client runs the listeners of the tab's selection in the order they were bound, and the read of
    the copy buttons (copies_opened, without the queue) came after three reads on the queue. It is bound before the read of the
    list, so that the buttons are there when the rows arrive."""
    page, _, _ = tab_page(tmp_path, madeup_out)
    tab = hand_tab(page)
    on_select = [getattr(f.fn, "__name__", "") for f in page.fns.values() if (tab._id, "select") in f.targets]
    assert on_select.index("copies_opened") < on_select.index("list_opened")
    assert on_select[0] == "copies_opened"


def prepared_lines(cases_root: Path) -> list[str]:
    """The rows of the prepared changes, without the row of titles."""
    return (cases_root / "prepared" / PREPARED_FILE).read_text(encoding="utf-8").splitlines()[1:]


def test_without_article_prices_the_tab_says_how_to_give_them(tmp_path, madeup_out):
    """Rule 7, as amendment 4 words it: while the columns of the export of articles are not set, the tab shows one sentence and nothing
    else; with the columns set and no supplier chosen it asks for one; for a supplier without stored prices it says how to give them
    and offers no price list; a stored file that cannot be read is nothing stored, with a sentence that says so."""
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=())
    opened = called(page, "pricelist_opened", PRICELIST_OPENED, None, "nl")
    assert opened["notice"] == {"__type__": "update", "visible": True, "value": (
        "De kolommen van de export van de artikelen zijn nog niet ingesteld. Dat gebeurt bij de installatie: Instellingen, Koppeling met "
        "Exact, deel 3.")}
    assert opened["body"] == {"__type__": "update", "visible": False} and [opened[name] for name in ("supplier", "state", "list_part")] == [SAME] * 3
    assert called(page, "pricelist_opened", PRICELIST_OPENED, None, "en")["notice"]["value"] == (
        "The columns of the export of the articles are not set yet. That is done at the installation: Settings, Connection to Exact, part 3.")
    # every press of the tab says the same while the columns are not set, and writes nothing
    export = articles_export(tmp_path, "artikelen.csv", [["KM-1001", "Slang", "12,50"]])
    assert called(page, "prices_filed", PRICES_FILED, export, "S01", "nl", None)["export_note"] == NL["pricelist_unset"]
    assert not (d.settings.cases_root / "exact").exists()
    # the columns set, as part 3 of the block saves them: the tab opens at its next read
    update_settings_file(tmp_path / "settings.json", {"article_columns": ARTICLE_COLUMNS, "article_decimal_comma": True})
    opened = called(page, "pricelist_opened", PRICELIST_OPENED, None, "nl")
    assert opened["notice"] == {"__type__": "update", "value": "", "visible": False} and opened["body"] == {"__type__": "update", "visible": True}
    assert opened["state"] == "Kies eerst een leverancier." and opened["list_part"] == {"__type__": "update", "visible": False}
    assert called(page, "pricelist_opened", PRICELIST_OPENED, None, "en")["state"] == "Choose a supplier first."
    listed = price_list(tmp_path, "prijslijst.csv", [("KM-1001", "12,70", "", "", "")])
    for supplier, dutch, english in ((None, "Kies eerst een leverancier.", "Choose a supplier first."),
                                     ("S02", NL["pricelist_state_none"].format(supplier="S02"), EN["pricelist_state_none"].format(supplier="S02"))):
        for language, sentence in (("nl", dutch), ("en", english)):
            assert called(page, "pricelist_supplier_chosen", SUPPLIER_CHOSEN, supplier, listed, language)["state"] == sentence
            viewed = called(page, "pricelist_shown", PRICELIST_SHOWN, listed, supplier, *OWN, language)
            assert viewed["note"] == sentence and viewed["viewed"] is None and viewed["carry"] == {"__type__": "update", "interactive": False}
            assert viewed["table"]["data"] == []
    assert not (d.settings.cases_root / "prepared").exists() and not (d.settings.cases_root / "exact").exists()
    # a stored file that cannot be read: nothing stored, and a sentence on the tab, never a traceback
    called(page, "prices_filed", PRICES_FILED, export, "S01", "nl", None)
    assert list(stored_prices(d.settings.cases_root)) == ["S01"]
    (d.settings.cases_root / "exact" / "article_prices.json").write_text("{\"suppliers\": {\"S01\": 12", encoding="utf-8")
    for language, sentence in (("nl", "De opgenomen inkoopprijzen kunnen niet worden gelezen. Geef de export van de artikelen opnieuw."),
                               ("en", "The filed purchase prices cannot be read. Give the export of the articles again.")):
        opened = called(page, "pricelist_opened", PRICELIST_OPENED, "S01", language)
        assert opened["notice"] == {"__type__": "update", "value": sentence, "visible": True} and opened["supplier"]["choices"] == []
        assert opened["state"] == STRINGS[language]["pricelist_state_none"].format(supplier="S01")
        assert opened["list_part"] == {"__type__": "update", "visible": False}
    again = called(page, "prices_filed", PRICES_FILED, articles_export(tmp_path, "artikelen.csv", [["KM-1001", "Slang", "12,50"]]), "S01", "nl", None)
    assert again["export_note"] == "Inkoopprijzen van S01 opgenomen: 1 artikel; 0 rijen overgeslagen." + NOT_FOUND
    assert again["notice"] == {"__type__": "update", "value": "", "visible": False}


def test_one_press_marks_the_article_prices_of_one_list(tmp_path, madeup_out):
    """Rule 10: on the tab In Exact invoeren the article prices of one price list are marked as entered with one press: the price lists
    with article prices still to enter are offered, the newest first, and the press marks the rows of the list chosen as the page showed
    them, each only while it is open; the same press again notes nothing more."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    root = d.settings.cases_root
    lists = ("row", "choice", "button", "kept")
    opened = [f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "pricelists_opened"][0]      # bound to several events
    nothing = dict(zip(lists, opened("nl", None), strict=True))
    assert nothing["row"] == {"__type__": "update", "visible": False} and nothing["choice"]["choices"] == [] and nothing["kept"] == {}
    first = carry_out(Path(price_list(tmp_path, "s01.csv", [("KM-1001", "12.70"), ("KM-1002", "8.40")], titles=("item_code", "price"))), "S01",
                      {"KM-1001": "12.50", "KM-1002": "8.00"}, {}, root, datetime(2026, 11, 20, 9, 30))
    carry_out(Path(price_list(tmp_path, "s02.csv", [("KM-2001", "3.30")], titles=("item_code", "price"))), "S02", {"KM-2001": "3.20"}, {}, root,
              datetime(2026, 11, 20, 9, 40))
    carry_out(Path(price_list(tmp_path, "s08.csv", [("KM-0801", "12.70")], titles=("item_code", "price"))), "S08", {"KM-0801": "12.50"}, {}, root,
              datetime(2026, 11, 21, 8, 5))                  # the price that the confirmation of PO 250108 asked too: one change
    listed = shown(page, "list_opened", "nl")
    assert listed["tab"]["label"] == "In Exact invoeren (6)"
    offered = dict(zip(lists, opened("nl", None), strict=True))
    s01, s02, s08 = ("pricelist_S01_20261120T093000", "pricelist_S02_20261120T094000", "pricelist_S08_20261121T080500")
    assert offered["row"] == {"__type__": "update", "visible": True}
    assert offered["choice"] == {"__type__": "update", "label": "Prijslijst", "value": None,
                                 "choices": [("S08 (21-11-2026 08:05)", s08), ("S02 (20-11-2026 09:40)", s02), ("S01 (20-11-2026 09:30)", s01)]}
    assert offered["button"] == {"__type__": "update", "value": "Prijslijst invoeren"}
    assert offered["kept"][s01] == [entry.entry_id for entry in first.updated] and len(offered["kept"][s08]) == 1
    english = dict(zip(lists, opened("en", s02), strict=True))
    assert (english["choice"]["label"], english["choice"]["value"], english["button"]["value"]) == (
        "Price list", s02, "Enter price list")
    assert shown(page, "pricelist_entered", None, offered["kept"], "nl")["note"] == NL["hand_choose_first"]
    assert not (prepared / MARKS_FILE).exists()
    done = shown(page, "pricelist_entered", s01, offered["kept"], "nl")
    assert done["note"] == "2 wijzigingen verwerkt in de werklijst." and done["tab"]["label"] == "In Exact invoeren (4)"
    marks = [json.loads(line) for line in (prepared / MARKS_FILE).read_text(encoding="utf-8").splitlines()]
    assert [(line["entry_id"], line["mark"], line["by"]) for line in marks] == [(entry.entry_id, "entered", "buyer") for entry in first.updated]
    assert sorted(change.article_code for change in open_changes(prepared) if change.kind == "article_price") == ["KM-0801", "KM-2001"]
    again = shown(page, "pricelist_entered", s01, offered["kept"], "nl")                    # the same press again: nothing more is noted
    assert again["note"].count("Deze regel was al in een ander venster afgehandeld.") == 2 and len((prepared / MARKS_FILE).read_text(encoding="utf-8").splitlines()) == 2
    after = dict(zip(lists, opened("nl", s01), strict=True))
    assert [value for _, value in after["choice"]["choices"]] == [s08, s02] and after["choice"]["value"] is None
    # the list of S08 holds the article price that the confirmation asked too: one change, entered with the list
    assert shown(page, "pricelist_entered", s08, after["kept"], "en")["note"] == "1 change processed in the worklist."
    [article] = [change for change in changes(prepared)[0] if change.article_code == "KM-0801"]
    assert article.state == "entered" and len(article.ids) == 2 and len(article.case_ids) == 2
    # the row stands between the block's press and the confirmations, and its press reads the sections and the price lists again
    tab = hand_tab(page)
    [button] = [block for block in inside(tab) if isinstance(block, gr.Button) and block.value == NL["hand_pricelist_entered"]]
    [choice] = [block for block in inside(tab) if isinstance(block, gr.Dropdown) and block.label == NL["hand_pricelist"]]
    [row] = [block for block in inside(tab) if isinstance(block, gr.Row) and block.elem_id == "hand-pricelists"]
    assert button in inside(row) and choice in inside(row) and row.visible is False      # shown only while a price list has rows to enter
    order = [block for block in inside(tab) if isinstance(block, (gr.Markdown, gr.Button, gr.Dropdown))]
    assert [getattr(block, "elem_id", None) or getattr(block, "label", None) or block.value for block in order][8:19] == [
        "Inkooporder of artikelprijzen", NL["hand_block_entered"], "Prijslijst", NL["hand_pricelist_entered"], "hand-pricelist-dropped",
        "hand-pricelist-download-note",
        "price-todo-summary", "price-todo-all", "price-todo-none", "price-todo-done", "hand-confirmations"]     # the tasks of the price lists between
    [press] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "pricelist_entered"]
    [fill] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "list_opened"]
    assert press.targets == [(button._id, "click")] and press.inputs[0] is choice and press.outputs == fill.outputs
    fills = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "pricelists_opened"]
    assert all(f.outputs[:3] == [row, choice, button] for f in fills)
    language = [block for block in page.blocks.values() if isinstance(block, gr.Radio) and block.label == NL["language"]][0]
    assert sorted(target for f in fills for target in f.targets if target[0] is not None) == sorted([*fill.targets, (language._id, "change")])
    assert (NL["hand_pricelist_entered"], EN["hand_pricelist_entered"]) == ("Prijslijst invoeren",
                                                                            "Enter price list")


def test_step6_put_back_label_dropdown_empty_and_readme_command(tmp_path, madeup_out):
    """WP18 step 6: the put-back button says it prepares a row on the list rather than changing Exact, the two dropdown
    buttons have their own empty-selection message, and aid/README.md gives the Part 3 test command."""
    assert NL["hand_put_back"] == "Oude waarde op de lijst zetten"
    assert EN["hand_put_back"] == "Put old value on the list"
    assert "Terugdraaien in Exact" not in NL["hand_reopen_seen"] and NL["hand_put_back"] in NL["hand_reopen_seen"]
    assert "Put back in Exact" not in EN["hand_reopen_seen"] and EN["hand_put_back"] in EN["hand_reopen_seen"]
    assert "Terugdraaien in Exact" not in NL["hand_reopen_written"] and NL["hand_put_back"] in NL["hand_reopen_written"]
    assert "Put back in Exact" not in EN["hand_reopen_written"] and EN["hand_put_back"] in EN["hand_reopen_written"]
    page, prepared, d = tab_page(tmp_path, madeup_out)
    for language in ("nl", "en"):
        strings = STRINGS[language]
        assert strings["hand_choose_first"] != strings["hand_tick_first"]
        assert shown(page, "block_entered", None, {}, language)["note"] == strings["hand_choose_first"]
        assert shown(page, "pricelist_entered", None, {}, language)["note"] == strings["hand_choose_first"]
        assert shown(page, "changes_entered", [], language)["note"] == strings["hand_tick_first"]
        assert shown(page, "changes_dropped", [], language)["note"] == strings["hand_tick_first"]
    manual = manual_sections()
    put_back_q = chr(34) + NL["hand_put_back"] + chr(34)
    choose_q = chr(34) + NL["hand_choose_first"] + chr(34)
    assert put_back_q in manual["2.2"] and "Terugdraaien in Exact" not in manual["2.2"]
    assert put_back_q in manual["2.6"] and "Terugdraaien in Exact" not in manual["2.6"]
    assert choose_q in manual["2.6"]
    readme = Path("aid/README.md").read_text(encoding="utf-8")
    part3_cmd = "python -B -W error -m pytest aid/tests -q -p no:cacheprovider --basetemp " + chr(60) + "a temporary folder" + chr(62) + " -k " + chr(34) + "not real_launcher" + chr(34)
    assert part3_cmd in readme
    assert (chr(10) + "python3 -m pytest aid/tests -q" + chr(10)) not in readme


def test_tick_buttons_stay_inactive_until_a_row_is_ticked_and_show_the_count(tmp_path, madeup_out):
    """WP19 item 3: on In Exact invoeren, the two buttons that act on ticked rows start inactive, become active with the count
    once at least one row is ticked, keep the count on a language switch, and return to inactive without a count when cleared."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    tab = hand_tab(page)
    by_id = {block.elem_id: block for block in inside(tab) if getattr(block, "elem_id", None)}
    pair = by_id["hand-actions"].children[0]
    _, _, entered_btn, dropped_btn = pair.children                        # after the two that tick every row or none
    rows = by_id["hand-rows"]
    language = [block for block in page.blocks.values() if isinstance(block, gr.Radio) and block.label == NL["language"]][0]

    assert (entered_btn.value, entered_btn.interactive) == (NL["hand_entered"], False)
    assert (dropped_btn.value, dropped_btn.interactive) == (NL["hand_dropped"], False)

    [sync] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "tick_buttons"]
    assert sync.targets == [(rows._id, "change")]
    assert sync.inputs == [rows, language] and sync.outputs == [entered_btn, dropped_btn]
    assert sync.queue is False and sync.show_progress == "hidden"

    listed = shown(page, "list_opened", "nl")
    price = value_of(listed, "prijs 12,50")
    date = value_of(listed, "leverdatum")

    for lang, strings in (("nl", NL), ("en", EN)):
        assert sync.fn([], lang) == (
            {"__type__": "update", "value": strings["hand_entered"], "interactive": False},
            {"__type__": "update", "value": strings["hand_dropped"], "interactive": False},
        )
        assert sync.fn([price], lang) == (
            {"__type__": "update", "value": strings["hand_entered_count"].format(n=1), "interactive": True},
            {"__type__": "update", "value": strings["hand_dropped_count"].format(n=1), "interactive": True},
        )
        assert sync.fn([price, date], lang) == (
            {"__type__": "update", "value": strings["hand_entered_count"].format(n=2), "interactive": True},
            {"__type__": "update", "value": strings["hand_dropped_count"].format(n=2), "interactive": True},
        )

    manual = manual_sections()
    assert "inactive until" in manual["2.6"].lower() and "how many" in manual["2.6"].lower()
    assert "pas actief" in manual["7"].lower() and "hoeveel" in manual["7"].lower()


def test_hand_tab_rows_and_empty_action_bar_layout_repairs():
    """Follow-up of work package 19: on In Exact invoeren, row labels sit at 14/20 so long rows fit on one line beside their
    copy buttons at 1366 px wide, and #hand-actions collapses its empty answer and copy-feedback slots instead of leaving a wide
    blank band above the list."""
    from aid.review import look
    css = look.PAGE_CSS
    rules = [line.strip() for line in css.splitlines() if "{" in line]
    assert ".block.hand-rows .wrap label { font-size: 14px; line-height: 20px; }" in css
    assert f"#hand-actions {{ position: sticky; top: 0; z-index: 41; background: {look.GROUND}; gap: 0; padding: 8px 0; margin-bottom: -8px; }}" in css
    assert "#hand-note:has(.prose p) { margin-top: 8px; }" in css
    assert f"#hand-copy-said {{ margin: 0; font-size: 14px; line-height: 20px; font-weight: 600; color: {look.TONES['done'].text}; }}" in css
    assert "#hand-copy-said:not(:empty) { margin-top: 8px; }" in css
    assert [rule for rule in rules if rule.startswith("#hand-actions {")] == [
        f"#hand-actions {{ position: sticky; top: 0; z-index: 41; background: {look.GROUND}; gap: 0; padding: 8px 0; margin-bottom: -8px; }}"]
    assert [rule for rule in rules if rule.startswith("#hand-copy-said {")] == [
        f"#hand-copy-said {{ margin: 0; font-size: 14px; line-height: 20px; font-weight: 600; color: {look.TONES['done'].text}; }}"]
    assert "anywhere" not in css
    assert not [rule for rule in rules if any(part in rule for part in ("#hand-actions", "#hand-note", "#hand-copy-said", ".hand-rows"))
                and "!important" in rule]




# --- P31, Task 12a, row 1.5: the tab takes the picture kinds while scan_reading is on ---

def test_the_tab_takes_pictures_while_scan_reading_is_on_and_says_so(tmp_path, madeup_out):
    """With scan_reading on in the settings as they are now (read from the file at each handler), the tab takes a JPEG and a TIFF file
    into the watched folder, and its intro, the note of a file it refuses and the words of its drop zone name the picture kinds, each
    with the export named as well while its columns are set; with the setting off a .jpg or .tif is refused with today's words, naming
    PDF, PNG and e-mail. A file of another type is refused either way."""
    from aid.review.page import _literal
    page, prepared, d = tab_page(tmp_path, madeup_out, cases=())
    watched = d.settings.watched_folder
    off = file_given(page, uploaded(tmp_path, "foto.jpg", b"made-up"), "nl")
    assert off["note"] == NL["files_refused:type"].format(name=_literal("foto.jpg")) and not watched.exists()
    assert files_opened(page, "nl")["intro"] == NL["files_intro"] and "tiff" not in NL["files_refused:type"]
    assert "jpeg" not in handler(page, "files_words_styled")("nl")
    update_settings_file(tmp_path / "settings.json", {"scan_reading": True})                  # as the installation sets it
    assert files_opened(page, "nl")["intro"] == NL["files_intro_pictures"] and files_relabel(page, "en")["intro"] == EN["files_intro_pictures"]
    for name in ("foto.jpg", "scan.TIF", "twee.tiff", "foto.jpeg"):
        given = file_given(page, uploaded(tmp_path, name, b"made-up"), "nl")
        assert given["note"] == NL["files_accepted"].format(name=_literal(name)), name
    assert sorted(path.name for path in watched.iterdir()) == ["foto.jpeg", "foto.jpg", "scan.TIF", "twee.tiff"]
    refused = file_given(page, uploaded(tmp_path, "notes.docx", b"made-up"), "nl")
    assert refused["note"] == NL["files_refused:type_pictures"].format(name=_literal("notes.docx"))
    assert refused["note"].endswith("de assistent leest pdf, png, jpeg, tiff en e-mail (.eml).")
    assert file_given(page, uploaded(tmp_path, "notes.docx", b"made-up"), "en")["note"].startswith("notes\\.docx was not accepted: the assistant reads PDF, PNG, JPEG, TIFF")
    assert handler(page, "files_words_styled")("nl") == (
        '<style>#files-upload, #pricelist-list { --ia-files-drop: "Sleep een bestand hierheen of klik om te kiezen"; } '
        '#files-upload { --ia-files-types: "pdf, png, jpeg, tiff of e-mail (.eml), één bestand"; }</style>')
    update_settings_file(tmp_path / "settings.json", {"export_columns": EXPORT_COLUMNS})
    assert files_opened(page, "nl")["intro"] == NL["files_intro_export_pictures"]
    assert file_given(page, uploaded(tmp_path, "notes.docx", b"made-up"), "nl")["note"] == NL["files_refused:type_export_pictures"].format(
        name=_literal("notes.docx"))
    assert "jpeg, tiff, e-mail (.eml) of een export uit Exact" in handler(page, "files_words_styled")("nl")
    update_settings_file(tmp_path / "settings.json", {"scan_reading": False})
    assert files_opened(page, "nl")["intro"] == NL["files_intro_export"]
    assert file_given(page, uploaded(tmp_path, "foto2.jpg", b"made-up"), "nl")["note"] == NL["files_refused:type_export"].format(
        name=_literal("foto2.jpg"))
