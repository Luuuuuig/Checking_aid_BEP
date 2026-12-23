"""Tests of the finder on the tab 'Overzicht' of the review page (aid/review/overview_find.py, with the case file of
aid/review/dossier.py): the search, the cases it shows, the case file of a press, its documents, the way to the tab "Beoordelen" and
the language switch, all through the handlers of the page by name, no browser. The cases are made up under tmp_path."""
import re
from datetime import timedelta
from html import unescape

from aid.case import open_case
from aid.madeup.generate import BOLD, Row, Text, pdf_bytes
from aid.review import app as app_module
from aid.review import dossier, finder, look, overview_find
from aid.review.i18n import STRINGS
from aid.review.page import import_gradio
from aid.tests.fakes import case_result
from aid.tests.figures_fixture import put_case
from aid.tests.test_overview_tab import NOW, block_of, function, handler, inside, overview_page, tab_of
from aid.tests.test_review_layout_b import followers

NL, EN = STRINGS["nl"], STRINGS["en"]
HOUR, DAY = timedelta(hours=1), timedelta(days=1)
PRINTED = pdf_bytes([[Row([Text(0, "Orderbevestiging 250101", BOLD, 14)])], [Row([Text(0, "Tweede blad", BOLD, 14)])]], "made-up confirmation")
SEARCHED = ("found", "html", "case", "state")                    # what overview_find_search gives, in the order of its outputs
PRESSED = ("case", "review", "html", "docs", "note", "unshown", "pages", "state")
UNSEARCHED = {"found": None, "case": None, "pending": False, "unshown": [], "failed": None}


def page_of(tmp_path, **values):
    """The review page on an empty PO store and cases root: (the page, the Deps, the cases root)."""
    page, d, _, cases = overview_page(tmp_path, **values)
    return page, d, cases


def a_case(cases, po="250101", supplier="S01", status="review", ago=HOUR, name="conf.pdf", content=PRINTED) -> str:
    """A case of the order, opened `ago` before the page's clock, and its id."""
    root = put_case(cases, po, NOW - ago, status=status, supplier=supplier, name=name, content=content,
                    error="ReaderError: no text layer" if status == "failed" else None)
    return root.name


def searched(page, text="", period="all", language="nl", st=None) -> dict:
    """What "Zoeken" gives, by the names of its outputs."""
    st = dict(UNSEARCHED) if st is None else st
    return dict(zip(SEARCHED, handler(page, "overview_find_search")(language, st, text, period), strict=True))


def press(page, st, case_id, language="nl") -> dict:
    """What a press of a result gives for the case id that the browser sends, once the case file that follows it is read."""
    event = import_gradio().EventData(None, {"case": case_id})
    shown = dict(zip(PRESSED, handler(page, "overview_find_press")(language, st, event), strict=True))
    html, docs, state = handler(page, "overview_find_case")(language, shown["state"])
    if shown["state"]["pending"]:
        return shown | {"html": html, "docs": docs, "state": state}
    assert html == docs == {"__type__": "update"}                                 # nothing was pressed: nothing is read
    return shown


def listed(markup: str) -> list[str]:
    """The case ids of the rows of a list of the finder, in their order."""
    return re.findall(r'<tr data-case="([^"]*)"', markup)


def words(markup: str) -> str:
    """The words of the markup as a browser shows them."""
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]*>", " ", markup))).strip()


def hidden(update) -> bool:
    return update.get("visible") is False


# --- where it stands and what it reads ---

def test_the_finder_stands_above_the_lists_as_one_row_with_nothing_under_it(tmp_path):
    gr = import_gradio()
    page = page_of(tmp_path)[0]
    ids = [child.elem_id for child in tab_of(page).children if getattr(child, "elem_id", None)]
    assert ids[:3] == ["overview-intro", "overview-head", "overview-find"] and ids.index("overview-find") < ids.index("overview-open")
    field, period, go = (block_of(page, f"overview-find-{name}") for name in ("text", "period", "go"))
    assert field.placeholder == "Order, leverancier, artikel of bestandsnaam" and not field.value
    assert [label for label, _ in period.choices] == ["laatste 30 dagen", "laatste 12 maanden", "alles"] and period.value == "all"
    assert go.value == "Zoeken"
    closers = [block_of(page, f"overview-{name}-close").value for name in ("found", "case")]
    assert closers == ["Resultaten sluiten", "Sluiten"]                              # each says what it closes when both stand
    assert not block_of(page, "overview-found").visible and not block_of(page, "overview-case").visible
    for block in (block_of(page, "overview-find-row"), field, period, go):
        assert block.visible is not False
    assert isinstance(block_of(page, "overview-find-row"), gr.Row)


def test_building_loading_and_opening_the_tab_reads_no_case(tmp_path, monkeypatch):
    def refused(*args, **kwargs):
        raise AssertionError("a part of the finder read before it was asked")

    for module, name in ((finder, "find"), (dossier, "dossier"), (dossier, "documents"), (app_module, "_pages")):
        monkeypatch.setattr(module, name, refused)
    page = page_of(tmp_path)[0]
    handler(page, "overview_open_read")("nl", {"open": None, "lang": "nl", "read": False})       # the tab opened
    handler(page, "overview_changed_read")("nl", {"open": None, "lang": "nl", "read": False})
    handler(page, "overview_find_relabel")("en", dict(UNSEARCHED))                              # and the language switched
    for f in page.fns.values():
        if getattr(f.fn, "__name__", "").startswith("overview_find"):
            assert (page._id, "load") not in f.targets and (tab_of(page)._id, "select") not in f.targets


# --- the search ---

def test_a_search_shows_the_cases_that_it_finds(tmp_path):
    page, d, cases = page_of(tmp_path)
    first = a_case(cases, "250101", "S01")
    second = a_case(cases, "250102", "S02", status="closed", ago=2 * HOUR)
    shown = searched(page)
    assert listed(shown["html"]) == [first, second] and shown["found"].get("visible") is True and hidden(shown["case"])
    assert [case.case_id for case in shown["state"]["found"].cases] == [first, second]
    assert listed(searched(page, "s02")["html"]) == [second] and listed(searched(page, "250101")["html"]) == [first]
    english = searched(page, "250101", language="en")["html"]
    assert "For review" in words(english)


def test_a_search_that_finds_nothing_says_so(tmp_path):
    page, d, cases = page_of(tmp_path)
    a_case(cases)
    shown = searched(page, "zzz")
    assert listed(shown["html"]) == [] and NL["find_none"] in unescape(shown["html"])


def test_the_period_leaves_the_older_cases_out(tmp_path):
    page, d, cases = page_of(tmp_path)
    young = a_case(cases, "250101", ago=20 * DAY)
    older = a_case(cases, "250102", ago=40 * DAY)
    oldest = a_case(cases, "250103", ago=400 * DAY)
    assert listed(searched(page, period="month")["html"]) == [young]
    assert listed(searched(page, period="year")["html"]) == [young, older]
    assert listed(searched(page, period="all")["html"]) == [young, older, oldest]
    assert listed(searched(page, period="what")["html"]) == [young, older, oldest]            # a value that is none of ours: any time


def test_a_waiting_line_stands_while_the_search_runs(tmp_path):
    page = page_of(tmp_path)[0]
    found, html, case = handler(page, "overview_find_waiting")("nl")
    assert found.get("visible") is True and hidden(case) and words(html) == "Bezig met zoeken..."
    assert words(handler(page, "overview_find_waiting")("en")[1]) == "Searching..."


def test_zoeken_and_enter_in_the_field_search_with_the_waiting_line_first(tmp_path):
    page = page_of(tmp_path)[0]
    field, go = block_of(page, "overview-find-text"), block_of(page, "overview-find-go")
    waiting, search = function(page, "overview_find_waiting"), function(page, "overview_find_search")
    assert sorted(waiting.targets) == sorted([(go._id, "click"), (field._id, "submit")])
    assert waiting.queue is False and search.targets == [(None, "then")]
    assert not [f for f in page.fns.values() if (field._id, "change") in f.targets or (field._id, "input") in f.targets]


def test_a_search_that_fails_shows_one_line_and_the_lists_stand(tmp_path, monkeypatch):
    page, d, cases = page_of(tmp_path)
    a_case(cases)

    def broken(*args, **kwargs):
        raise PermissionError("C:\\secret-folder")

    monkeypatch.setattr(finder, "find", broken)
    shown = searched(page)
    assert words(shown["html"]) == "Dit deel kon niet worden gelezen (PermissionError). De rest van het overzicht staat er gewoon."
    assert "secret" not in shown["html"] and shown["found"].get("visible") is True and shown["state"]["found"] is None


def test_a_supplier_named_as_markup_is_text(tmp_path):
    page, d, cases = page_of(tmp_path)
    case_id = a_case(cases, supplier="<b>x</b>")
    shown = searched(page)
    assert "<b>x</b>" not in shown["html"] and "&lt;b&gt;x&lt;/b&gt;" in shown["html"]
    case_file = press(page, shown["state"], case_id)["html"]
    assert "<b>x</b>" not in case_file and "&lt;b&gt;x&lt;/b&gt;" in case_file


# --- the case file ---

def test_a_press_on_a_result_opens_its_case_file_under_the_results(tmp_path):
    page, d, cases = page_of(tmp_path)
    open_case = a_case(cases, "250101", "S01")
    closed = a_case(cases, "250102", "S02", status="closed", ago=2 * HOUR)
    st = searched(page)["state"]
    shown = press(page, st, open_case)
    assert shown["case"].get("visible") is True and shown["state"]["case"] == open_case
    assert f'data-case="{open_case}"' in shown["html"] and "ia-dossier-title" in shown["html"] and "250101" in words(shown["html"])
    assert shown["review"].get("visible") is True and shown["docs"].get("visible") is True and hidden(shown["pages"])
    assert shown["note"] == shown["unshown"] == ""
    shown = press(page, shown["state"], closed)
    assert "250102" in words(shown["html"]) and hidden(shown["review"]) and shown["state"]["case"] == closed


def test_a_case_id_that_was_not_among_the_results_opens_nothing(tmp_path):
    page, d, cases = page_of(tmp_path)
    found = a_case(cases, "250101", "S01")
    other = a_case(cases, "250102", "S02")
    st = searched(page, "250101")["state"]
    for sent in (other, "../cases", "", None, 7, [found], {"case": found}):
        shown = press(page, st, sent)
        assert all(shown[name] == {"__type__": "update"} for name in PRESSED if name != "state") and shown["state"]["case"] is None
    assert press(page, dict(UNSEARCHED), found)["html"] == {"__type__": "update"}              # nothing was searched: nothing to press


def test_a_case_that_is_damaged_after_the_search_is_one_line(tmp_path):
    page, d, cases = page_of(tmp_path)
    case_id = a_case(cases)
    st = searched(page)["state"]
    (cases / case_id / "case.json").write_text("{", encoding="utf-8")
    shown = press(page, st, case_id)
    assert words(shown["html"]) == words(f"<p>{NL['dossier_unreadable_case']}</p>")
    assert hidden(shown["docs"]) and shown["case"].get("visible") is True


def test_the_case_file_that_cannot_be_drawn_is_one_line(tmp_path, monkeypatch):
    page, d, cases = page_of(tmp_path)
    case_id = a_case(cases)
    st = searched(page)["state"]

    def broken(*args, **kwargs):
        raise RuntimeError("C:\\secret-folder")

    monkeypatch.setattr(dossier, "dossier", broken)
    shown = press(page, st, case_id)
    assert "Dit deel kon niet worden gelezen (RuntimeError)." in words(shown["html"]) and "secret" not in shown["html"]


def test_a_press_shows_its_waiting_line_before_the_case_file_is_read(tmp_path, monkeypatch):
    page, d, cases = page_of(tmp_path)
    case_id = a_case(cases)
    st = searched(page)["state"]

    def refused(*args, **kwargs):
        raise AssertionError("the case file was read in the event of the press")

    monkeypatch.setattr(dossier, "dossier", refused)
    event = import_gradio().EventData(None, {"case": case_id})
    shown = dict(zip(PRESSED, handler(page, "overview_find_press")("nl", st, event), strict=True))
    assert words(shown["html"]) == "Even geduld, het dossier wordt gelezen." and shown["case"].get("visible") is True
    pressed, read = function(page, "overview_find_press"), function(page, "overview_find_case")
    assert pressed.queue is False and read.targets == [(None, "then")]


# --- the documents ---

def two_documents(cases, po="250104") -> str:
    """A case of the order with a damaged document before the confirmation of two pages, and its id."""
    folder = cases.parent / "docs" / po
    folder.mkdir(parents=True)
    (folder / "damaged.pdf").write_bytes(b"%PDF-1.4\n% made up\n")
    (folder / "conf.pdf").write_bytes(PRINTED)
    case = open_case(cases, "confirmation", [folder / "damaged.pdf", folder / "conf.pdf"], po, NOW - HOUR)
    case.write_step(8, "result", case_result(case.case_id, "review", supplier="S01"))
    return case.case_id


def test_the_documents_are_drawn_on_a_press_each_by_itself(tmp_path):
    page, d, cases = page_of(tmp_path)
    case_id = two_documents(cases)
    assert [path.name for path in dossier.documents(cases, case_id)] == ["damaged.pdf", "conf.pdf"]
    st = press(page, searched(page)["state"], case_id)["state"]
    docs, note, pages, st = handler(page, "overview_find_documents")("nl", st)
    assert hidden(docs) and pages.get("visible") is True
    assert [caption for _, caption in pages["value"]] == ["conf.pdf (1/2)", "conf.pdf (2/2)"]
    assert all(image.size[0] > 500 for image, _ in pages["value"])
    assert [name for name, _ in st["unshown"]] == ["damaged.pdf"] and note == overview_find.unshown_note("nl", st["unshown"])
    assert note.startswith("damaged")
    assert handler(page, "overview_find_documents")("nl", dict(UNSEARCHED))[2] == {"__type__": "update"}            # no case open


def test_a_case_without_a_drawable_document_offers_no_press(tmp_path):
    page, d, cases = page_of(tmp_path)
    case_id = a_case(cases, name="cart.html", content=b"<html></html>")
    shown = press(page, searched(page)["state"], case_id)
    assert hidden(shown["docs"]) and "cart.html" in words(shown["html"])


# --- the tab "Beoordelen" ---

def test_the_case_that_the_review_tab_has_open_is_opened_there(tmp_path):
    gr = import_gradio()
    page, d, cases = page_of(tmp_path)
    case_id = a_case(cases)
    failed = a_case(cases, "250102", status="failed", ago=2 * HOUR)
    st = press(page, searched(page)["state"], case_id)["state"]
    go = function(page, "overview_find_open_review")
    [tabs, chosen, button, note] = go.outputs
    assert isinstance(tabs, gr.Tabs) and "page-tabs" in tabs.elem_classes and chosen.label == NL["case"]
    for wanted, state in ((case_id, st), (failed, press(page, searched(page)["state"], failed)["state"])):
        tabs_update, case_update, button_update, said = go.fn("nl", state)
        assert tabs_update["selected"] == "beoordelen" and case_update["value"] == wanted and said == ""
        assert wanted in [value for _, value in case_update["choices"]]


def test_a_case_that_left_the_review_tab_meanwhile_is_not_opened_there(tmp_path):
    page, d, cases = page_of(tmp_path)
    case_id = a_case(cases, status="failed")
    st = press(page, searched(page)["state"], case_id)["state"]
    (cases / case_id / "handled_by_hand.json").write_text('{"at": "2026-12-22T08:00:00"}', encoding="utf-8")
    tabs, chosen, button, note = handler(page, "overview_find_open_review")("nl", st)
    assert tabs == chosen == {"__type__": "update"} and hidden(button) and note == "Deze zaak staat niet meer op het tabblad Beoordelen."


def test_the_case_list_on_beoordelen_is_read_after_the_way_there(tmp_path):
    """"Openen op het tabblad Beoordelen" sets the hidden "Zaak". When the case found is the one already chosen, that is no change of
    "Zaak", so the case list is chained after the press, as after every listener that sets "Zaak": it takes the dropdown's renewed
    choices and its value as the browser sends them."""
    page, d, cases = page_of(tmp_path)
    assert list(followers(page, "overview_find_open_review").values()) == [["case_list_followed"]]
    [press_there] = [key for key, f in page.fns.items() if getattr(f.fn, "__name__", "") == "overview_find_open_review"]
    [after] = [f for f in page.fns.values() if f.trigger_after == press_there]
    assert after.queue is False and after.preprocess is False and after.show_progress == "hidden"
    assert [block.label for block in after.inputs] == [NL["case"], NL["language"]]
    assert [block.elem_id for block in after.outputs] == ["review-case-list"]


# --- closing and the language ---

def test_sluiten_takes_the_results_and_the_case_file_away(tmp_path):
    page, d, cases = page_of(tmp_path)
    case_id = a_case(cases)
    st = press(page, searched(page)["state"], case_id)["state"]
    case, html, pages, note, unshown, state = handler(page, "overview_find_case_close")(st)
    assert hidden(case) and html == "" and hidden(pages) and note == unshown == "" and state["case"] is None and state["found"] is not None
    found, case, state = handler(page, "overview_find_close")(st)
    assert hidden(found) and hidden(case) and state == UNSEARCHED


def test_the_language_switch_draws_what_is_shown_again_and_closes_nothing(tmp_path):
    page, d, cases = page_of(tmp_path)
    case_id = a_case(cases)
    relabel = lambda st: handler(page, "overview_find_relabel")("en", st)                              # noqa: E731
    outputs = function(page, "overview_find_relabel").outputs
    names = [block.elem_id for block in outputs if block.elem_id]
    quiet = dict(zip(names, [value for block, value in zip(outputs, relabel(dict(UNSEARCHED)), strict=True) if block.elem_id]))
    assert quiet["overview-find-go"]["value"] == "Search" and quiet["overview-found-list"] == {"__type__": "update"}
    assert [label for label, _ in quiet["overview-find-period"]["choices"]] == ["last 30 days", "last 12 months", "any time"]
    assert [quiet[f"overview-{name}-close"]["value"] for name in ("found", "case")] == ["Close the results", "Close"]
    st = press(page, searched(page)["state"], case_id)["state"]
    shown = dict(zip(names, [value for block, value in zip(outputs, relabel(st), strict=True) if block.elem_id]))
    assert listed(shown["overview-found-list"]) == [case_id] and "For review" in words(shown["overview-found-list"])
    assert "Why it came to you" in words(shown["overview-case-file"]) or "Documents" in words(shown["overview-case-file"])
    assert shown["overview-case-open"] == {"__type__": "update", "value": "Open on the tab Review"}
    for block in ("overview-found-list", "overview-case-file"):
        assert not isinstance(shown[block], dict)                                               # redrawn, and neither hidden nor shown


def test_nothing_of_the_finder_stands_on_a_share_link_or_without_a_settings_file(tmp_path):
    for share, file in ((True, True), (False, False)):
        page = overview_page(tmp_path / f"{share}{file}", share=share, file=file)[0]
        ids = {getattr(block, "elem_id", None) for block in inside(tab_of(page))}
        assert not ids & {"overview-find", "overview-find-row", "overview-found", "overview-case"}
        assert not [f for f in page.fns.values() if getattr(f.fn, "__name__", "").startswith("overview_find")]


def test_the_finder_stands_at_the_edge_of_the_lists_and_its_choice_of_period_is_not_cut_off():
    """The HTML parts of the finder have no padding of their own, as the two lists have none, and the frame of the round choices gives
    their borders room: the page library clips that frame, with round corners of its own."""
    css = look.OVERVIEW_CSS
    [flush] = [selectors for selectors in re.findall(r"(?m)^([^{}\n]*) \{ padding: 0; \}$", css) if "#overview-found-list" in selectors]
    for part in ("overview-find-title", "overview-found-list", "overview-case-file"):
        assert f"#{part} > .html-container" in flush, part
    [room] = re.findall(r"(?m)^#overview-find-period, #overview-activity-by \{([^}]*)\}", css)
    assert "padding: 0 2px;" in room and "margin: 0 -2px;" in room and "border-radius: var(--ia-radius-s);" in room


def test_the_results_stand_in_a_frame_of_about_ten_rows_and_the_open_one_is_marked():
    """The frame and the mark of the pressed row are rules of this tab's own component: the classes of the finder's table stay in the
    finder's block of style rules."""
    css = look.OVERVIEW_CSS
    assert re.search(r"(?m)^#overview-found-list \.ia-scroll \{ max-height: min\(480px, 62vh\);", css)
    assert re.search(r"(?m)^#overview-found-list tbody tr\.ia-open td \{ background: var\(--ia-accent-tint\); \}", css)
    assert ".ia-find" not in css
