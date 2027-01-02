"""Tests of the finder on the tab 'Overzicht' of the review page (aid/review/overview_find.py, with the case file of
aid/review/dossier.py): the search, the cases it shows, the case file of a press, its documents, the way to the tab "Beoordelen" and
the language switch, all through the handlers of the page by name, no browser. The cases are made up under tmp_path."""
import re
from copy import deepcopy
from datetime import timedelta
from html import unescape

from aid.case import open_case
from aid.madeup.generate import BOLD, Row, Text, pdf_bytes
from aid.review import app as app_module
from aid.review import dossier, finder, look, overview_find
from aid.review.i18n import STRINGS
from aid.review.page import import_gradio
from aid.tests.css_rules import blocks, rule, selectors
from aid.tests.fakes import case_result
from aid.tests.figures_fixture import put_case
from aid.tests.test_overview_tab import NOW, block_of, function, handler, held, inside, overview_page, tab_of
from aid.tests.test_review_layout_b import followers

NL, EN = STRINGS["nl"], STRINGS["en"]
HOUR, DAY = timedelta(hours=1), timedelta(days=1)
PRINTED = pdf_bytes([[Row([Text(0, "Orderbevestiging 250101", BOLD, 14)])], [Row([Text(0, "Tweede blad", BOLD, 14)])]], "made-up confirmation")
SEARCHED = ("found", "html", "case", "state")                    # what overview_find_search gives, in the order of its outputs
PRESSED = ("case", "review", "html", "docs", "note", "unshown", "pages", "state")
UNSEARCHED = {"found": None, "text": "", "case": None, "pending": False, "unshown": [], "failed": None, "press": 0, "now": {"press": 0, "drawn": False}}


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
    st = deepcopy(UNSEARCHED) if st is None else st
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
    return re.findall(r'<tr class="is-press" data-case="([^"]*)"', markup)


def words(markup: str) -> str:
    """The words of the markup as a browser shows them."""
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]*>", " ", markup))).strip()


def hidden(update) -> bool:
    return update.get("visible") is False


# --- where it stands and what it reads ---

def test_the_field_stands_at_the_top_of_the_list_and_its_results_and_a_case_file_are_views_of_their_own(tmp_path):
    page = page_of(tmp_path)[0]
    assert held(block_of(page, "overview-find")) == ["overview-find-text", "overview-find-go", "overview-find-sign"]
    assert block_of(page, "overview-find") in block_of(page, "overview-side").children
    field, period, go = (block_of(page, f"overview-find-{name}") for name in ("text", "period", "go"))
    assert (field.placeholder, field.label) == ("Zaak terugvinden", "Zoeken op inkooporder, leverancier, artikel of bestandsnaam") and not field.value
    assert [label for label, _ in period.choices] == ["30 dagen", "12 maanden", "Alles"] and period.value == "all"
    assert go.value == "Zoeken" and "ia-hidden-carrier" in go.elem_classes                               # the sign in the field presses it, and Enter searches
    results, found, case = (block_of(page, f"overview-{name}") for name in ("results", "found", "case"))
    assert results.children == [found, case, *results.children[2:]] and not found.visible and not case.visible
    assert found.elem_classes == case.elem_classes == ["ia-ov-view"]
    assert held(found) == ["overview-find-title", "overview-found-list", "overview-found-close"]
    assert held(found.children[1]) == ["overview-find-period"]                                            # in the frame that the page library puts round it
    assert held(case) == ["overview-case-back", "overview-case-from", "overview-case-open", "overview-case-close", "overview-case-note", "overview-case-file",
                          "overview-case-papers"]
    assert held(block_of(page, "overview-case-papers")) == ["overview-case-docs", "overview-case-unshown", "overview-case-pages"]
    assert "Gevonden zaken" in words(block_of(page, "overview-case-back").value) and 'data-act="overview-back"' in block_of(page, "overview-case-back").value
    for name in ("found", "case"):                                                                    # pressed by the script
        assert "ia-hidden-carrier" in block_of(page, f"overview-{name}-close").elem_classes
    assert "Gevonden zaken" in words(block_of(page, "overview-find-title").value)


def test_building_loading_and_opening_the_tab_reads_no_case(tmp_path, monkeypatch):
    def refused(*args, **kwargs):
        raise AssertionError("a part of the finder read before it was asked")

    for module, name in ((finder, "find"), (dossier, "dossier"), (dossier, "documents"), (app_module, "_pages")):
        monkeypatch.setattr(module, name, refused)
    page = page_of(tmp_path)[0]
    handler(page, "overview_open_read")("nl", {"open": None, "lang": "nl", "read": False})       # the tab opened
    handler(page, "overview_changed_read")("nl", {"open": None, "lang": "nl", "read": False})
    handler(page, "overview_find_relabel")("en", deepcopy(UNSEARCHED))                              # and the language switched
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
    assert "2 zaken." in words(shown["html"]) and "1 zaak met s02." in words(searched(page, "s02")["html"])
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

def test_a_press_on_a_result_opens_its_case_file(tmp_path):
    page, d, cases = page_of(tmp_path)
    open_case = a_case(cases, "250101", "S01")
    closed = a_case(cases, "250102", "S02", status="closed", ago=2 * HOUR)
    st = searched(page)["state"]
    shown = press(page, st, open_case)
    assert shown["case"].get("visible") is True and shown["state"]["case"] == open_case
    assert f'data-of-case="{open_case}"' in shown["html"] and "ia-dossier-title" in shown["html"] and "250101" in words(shown["html"])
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
    assert press(page, deepcopy(UNSEARCHED), found)["html"] == {"__type__": "update"}              # nothing was searched: nothing to press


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
    assert handler(page, "overview_find_documents")("nl", deepcopy(UNSEARCHED))[2] == {"__type__": "update"}            # no case open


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
    assert tabs == chosen == {"__type__": "update"} and hidden(button) and note == "Deze zaak staat niet meer bij Beoordelen."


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


# --- a closed or waiting case of the start page of "Beoordelen" ---

OPENED = ("tab", "case", "review", "html", "docs", "note", "unshown", "pages", "mark", "state")          # what overview_find_opened gives, in its order


def opened(page, case_id, st=None, language="nl") -> dict:
    """What a press on a row of the start page gives for the case id that the browser sends, once the case file that follows it is read."""
    event = import_gradio().EventData(None, {"case": case_id})
    st = deepcopy(UNSEARCHED) if st is None else st
    shown = dict(zip(OPENED, handler(page, "overview_find_opened")(language, st, event), strict=True))
    html, docs = handler(page, "overview_find_opened_case")(language, shown["state"])
    return shown | ({"html": html, "docs": docs} if shown["state"]["pending"] else {})


def test_a_press_on_a_closed_or_waiting_case_of_the_start_page_opens_its_case_file(tmp_path, monkeypatch):
    """It opens on the tab "Overzicht" without a search, also with a tab that was never opened. "Openen bij Beoordelen" stands there only for
    a case that the page has open, which a case that waits for its order is."""
    page, d, cases = page_of(tmp_path)
    for case_id, on_beoordelen in ((a_case(cases, "250101", status="closed"), False), (a_case(cases, "250102", status="waiting"), False),
                                   (a_case(cases, "250103", status="review", ago=2 * HOUR), True)):
        shown = opened(page, case_id)
        assert shown["tab"]["selected"] == "overzicht" and shown["case"].get("visible") is True and shown["review"].get("visible") is on_beoordelen
        assert f'data-of-case="{case_id}"' in shown["html"] and "ia-dossier-title" in shown["html"] and shown["docs"].get("visible") is True
        assert shown["note"] == shown["unshown"] == "" and hidden(shown["pages"])
        assert shown["state"] == UNSEARCHED | {"case": case_id, "pending": True, "press": 1, "now": {"press": 1, "drawn": False}}
        assert re.fullmatch(rf'<span data-at="\d+" data-case="{re.escape(case_id)}"></span>', shown["mark"])
    monkeypatch.setattr("time.time_ns", lambda: 1_798_906_920_317_629_900)                      # a clock that steps seldom, as on Windows before Python 3.13
    assert opened(page, case_id)["mark"] != opened(page, case_id)["mark"]                       # each press is a new one, of the same case too


def test_an_earlier_search_stays_behind_a_case_of_the_start_page(tmp_path):
    page, d, cases = page_of(tmp_path)
    first, second = a_case(cases, "250101"), a_case(cases, "250102", status="closed", ago=2 * HOUR)
    st = press(page, searched(page, "250101")["state"], first)["state"]
    state = opened(page, second, st)["state"]
    assert (state["case"], state["text"], state["found"]) == (second, "250101", st["found"])
    assert handler(page, "overview_find_case_close")(state)[-1]["found"] is st["found"]


def test_a_case_of_the_start_page_that_cannot_be_read_is_one_line_and_what_is_no_case_opens_nothing(tmp_path, monkeypatch):
    page, d, cases = page_of(tmp_path)
    case_id = a_case(cases, status="closed")
    (cases / case_id / "case.json").write_text("{", encoding="utf-8")
    for sent in (case_id, "../cases", "no-such-case"):
        shown = opened(page, sent)
        assert words(shown["html"]) == words(f"<p>{NL['dossier_unreadable_case']}</p>") and hidden(shown["review"]) and hidden(shown["docs"])
    for sent in ("", None, 7, [case_id], {"case": case_id}):
        shown = opened(page, sent)
        assert all(shown[name] == {"__type__": "update"} for name in OPENED if name != "state") and shown["state"] == UNSEARCHED
    monkeypatch.setattr(finder, "is_open", lambda *args: 1 / 0)
    assert hidden(opened(page, case_id)["review"])
    marked = opened(page, '"><b>x</b>')["mark"]
    assert "<b>" not in marked and "&lt;b&gt;" in marked


def test_the_press_on_the_start_page_is_bound_once_and_the_file_of_the_last_one_stays(tmp_path):
    """The case file is read after every press, also while that of an earlier one is on its way, and leaves the state as the last press made it:
    the page library leaves out a step that is under way already unless it may run more than once (trigger_mode)."""
    page, d, cases = page_of(tmp_path)
    press_there, read = function(page, "overview_find_opened"), function(page, "overview_find_opened_case")
    assert [(page.blocks[block].elem_id, event) for block, event in press_there.targets] == [("review-start-table", "submit")]
    assert press_there.queue is False and press_there.show_progress == "hidden" and page.fns[read.trigger_after] is press_there
    before, asked = function(page, "overview_find_press").outputs, press_there.outputs
    assert [block for block in asked if block in before] == before and "page-tabs" in asked[0].elem_classes and asked[-2].elem_id == "overview-case-from"
    after_a_result = function(page, "overview_find_case")
    assert (read.inputs, read.outputs) == (after_a_result.inputs, after_a_result.outputs[:2]) and read.trigger_mode == "multiple"


# --- what comes late ---

NOTHING = {"__type__": "update"}


def meanwhile(monkeypatch, where, name: str, act) -> list:
    """`act` happens once, while the function `name` of the module `where` is at work: as another press of the buyer does, which the page answers
    beside a step that takes long. Gives the list of what it gave."""
    real, given = getattr(where, name), []

    def slow(*args, **more):
        result = real(*args, **more)
        if not given:
            given.append(None)
            given[0] = act()
        return result

    monkeypatch.setattr(where, name, slow)
    return given


def two_cases(tmp_path, **values):
    """The page with two closed cases, their ids, and the state after a search that found both."""
    page, d, cases = page_of(tmp_path, **values)
    first, second = a_case(cases, "250101", status="closed"), a_case(cases, "250102", status="closed", ago=2 * HOUR)
    return page, first, second, searched(page)["state"]


def test_the_pages_of_a_case_that_come_late_do_not_stand_beside_another_case(tmp_path, monkeypatch):
    """Found on 30 December 2026: a document of 30 pages takes seconds, and its pages came beside the case that the buyer had opened by then.
    They are left out, and the state stays that of the case that is open, so that its own documents, and the language switch, are its own."""
    for opens in (press, opened):
        page, first, second, st = two_cases(tmp_path / opens.__name__)
        shown = opens(page, first, st) if opens is opened else opens(page, st, first)
        documents = handler(page, "overview_find_documents")
        other = meanwhile(monkeypatch, overview_find, "_pages_of", lambda: opened(page, second, shown["state"]))
        assert documents("nl", shown["state"]) == (NOTHING,) * 4, opens.__name__
        docs, note, pages, state = documents("nl", other[0]["state"])
        assert hidden(docs) and note == "" and [caption for _, caption in pages["value"]] == ["conf.pdf (1/2)", "conf.pdf (2/2)"] and state["case"] == second
        monkeypatch.undo()


def test_the_pages_of_a_case_that_was_closed_meanwhile_are_not_shown(tmp_path, monkeypatch):
    """By the way back, by a view of the list and by a search; also when its documents cannot be drawn."""
    for name, give in (("overview_find_case_close", lambda page, st: (st,)), ("overview_find_close", lambda page, st: (st,)),
                       ("overview_find_search", lambda page, st: ("nl", st, "2501", "all"))):
        page, first, second, st = two_cases(tmp_path / name)
        shown = press(page, st, first)
        meanwhile(monkeypatch, overview_find, "_pages_of", lambda: handler(page, name)(*give(page, shown["state"])))
        assert handler(page, "overview_find_documents")("nl", shown["state"]) == (NOTHING,) * 4, name
        monkeypatch.undo()
    page, first, second, st = two_cases(tmp_path / "broken")
    shown = press(page, st, first)

    def broken(paths):
        handler(page, "overview_find_case_close")(shown["state"])
        raise OSError("gone")

    monkeypatch.setattr(overview_find, "_pages_of", broken)
    assert handler(page, "overview_find_documents")("nl", shown["state"]) == (NOTHING,) * 4


def test_the_pages_are_drawn_once_for_a_press_that_came_twice_and_again_for_a_case_that_is_opened_again(tmp_path, monkeypatch):
    page, first, second, st = two_cases(tmp_path)
    drawn, real = [], overview_find._pages_of
    monkeypatch.setattr(overview_find, "_pages_of", lambda paths: drawn.append(1) or real(paths))
    documents, shown = handler(page, "overview_find_documents"), press(page, st, first)
    after = documents("nl", shown["state"])[-1]
    for state in (shown["state"], after):                                                         # the second press began before the first was done, or after
        docs, note, pages, kept = documents("nl", state)
        assert note == "" and docs == pages == kept == NOTHING
    assert len(drawn) == 1
    assert handler(page, "overview_find_drawing")("nl", after) == NL["overview_find_drawing"]
    assert documents("nl", after)[2]["visible"] is True and drawn.pop() == 1                      # a press after them asks anew: what was drawn may not have arrived
    again = press(page, after, first)
    assert documents("nl", again["state"])[2]["visible"] is True and len(drawn) == 2


def test_a_step_from_before_a_case_was_opened_again_changes_nothing(tmp_path, monkeypatch):
    """The same case, opened again after another search: the state of before would bring back the cases of the first search, and take the press
    that is still to be read for one that was."""
    page, first, second, st = two_cases(tmp_path)
    shown = press(page, searched(page, "250101")["state"], first)["state"]

    def again():
        event = import_gradio().EventData(None, {"case": first})
        return handler(page, "overview_find_press")("nl", searched(page, "", st=handler(page, "overview_find_case_close")(shown)[-1])["state"], event)[-1]

    now = meanwhile(monkeypatch, overview_find, "_pages_of", again)
    assert handler(page, "overview_find_documents")("nl", shown) == (NOTHING,) * 4
    assert now[0]["pending"] and {case.case_id for case in now[0]["found"].cases} == {first, second}
    assert f'data-of-case="{first}"' in handler(page, "overview_find_case")("nl", now[0])[0]


def test_a_case_file_that_comes_late_does_not_take_the_place_of_another(tmp_path, monkeypatch):
    """The file of the case that was pressed last stays, whichever of the two is read first, from a search and from the start page; so does
    the language switch leave a file that was opened while it drew the one before in the other language."""
    page, first, second, st = two_cases(tmp_path)
    event = import_gradio().EventData(None, {"case": first})
    before = handler(page, "overview_find_press")("nl", st, event)[-1]
    other = meanwhile(monkeypatch, dossier, "dossier", lambda: opened(page, second, before))
    assert handler(page, "overview_find_case")("nl", before) == (NOTHING,) * 3 and f'data-of-case="{second}"' in other[0]["html"]
    monkeypatch.undo()
    before = handler(page, "overview_find_opened")("nl", other[0]["state"], event)[-1]
    other = meanwhile(monkeypatch, dossier, "dossier", lambda: press(page, before, second))
    assert handler(page, "overview_find_opened_case")("nl", before) == (NOTHING,) * 2 and other[0]["state"]["case"] == second
    monkeypatch.undo()
    state = press(page, before, second)["state"]
    meanwhile(monkeypatch, dossier, "dossier", lambda: opened(page, first, state))
    relabelled = handler(page, "overview_find_relabel")("en", {**state, "unshown": [("bon.pdf", "PdfiumError")]})
    assert relabelled[9] == relabelled[11] == NOTHING                            # nor the line that names the documents that could not be drawn


def test_each_press_has_a_step_of_its_own_also_while_that_of_an_earlier_one_is_under_way(tmp_path):
    """The page library leaves out a step that is under way already, unless it may run more than once: the case that was pressed last would
    then keep its waiting line."""
    page = page_of(tmp_path)[0]
    for name in ("overview_find_case", "overview_find_opened_case", "overview_find_documents"):
        assert function(page, name).trigger_mode == "multiple", name


# --- closing and the language ---

def test_the_way_back_takes_the_case_file_away_and_another_view_the_results_too(tmp_path):
    page, d, cases = page_of(tmp_path)
    case_id = a_case(cases)
    st = press(page, searched(page)["state"], case_id)["state"]
    case, html, pages, note, unshown, state = handler(page, "overview_find_case_close")(st)
    assert hidden(case) and html == "" and hidden(pages) and note == unshown == "" and state["case"] is None and state["found"] is not None
    found, case, state = handler(page, "overview_find_close")(st)
    assert hidden(found) and hidden(case) and state == UNSEARCHED | {"press": state["press"], "now": {"press": state["press"], "drawn": False}}


def test_the_language_switch_draws_what_is_shown_again_and_closes_nothing(tmp_path):
    page, d, cases = page_of(tmp_path)
    case_id = a_case(cases)
    relabel = lambda st: handler(page, "overview_find_relabel")("en", st)                              # noqa: E731
    outputs = function(page, "overview_find_relabel").outputs
    names = [block.elem_id for block in outputs if block.elem_id]
    quiet = dict(zip(names, [value for block, value in zip(outputs, relabel(deepcopy(UNSEARCHED)), strict=True) if block.elem_id]))
    assert quiet["overview-find-go"]["value"] == "Search" and quiet["overview-found-list"] == {"__type__": "update"}
    assert [label for label, _ in quiet["overview-find-period"]["choices"]] == ["30 days", "12 months", "Any time"]
    assert [quiet[f"overview-{name}-close"]["value"] for name in ("found", "case")] == ["Close", "Close"]
    assert "Cases found" in words(quiet["overview-find-title"]) and quiet["overview-find-text"]["placeholder"] == "Find a case"
    st = press(page, searched(page, "250101")["state"], case_id)["state"]
    shown = dict(zip(names, [value for block, value in zip(outputs, relabel(st), strict=True) if block.elem_id]))
    assert listed(shown["overview-found-list"]) == [case_id] and "For review" in words(shown["overview-found-list"])
    assert "1 case with 250101." in words(shown["overview-found-list"])                       # what was searched is kept with the results
    assert "Why it came to you" in words(shown["overview-case-file"]) or "Documents" in words(shown["overview-case-file"])
    assert shown["overview-case-open"] == {"__type__": "update", "value": "Open in Review"}
    for block in ("overview-found-list", "overview-case-file"):
        assert not isinstance(shown[block], dict)                                               # redrawn, and neither hidden nor shown


def test_nothing_of_the_finder_stands_on_a_share_link_or_without_a_settings_file(tmp_path):
    for share, file in ((True, True), (False, False)):
        page = overview_page(tmp_path / f"{share}{file}", share=share, file=file)[0]
        ids = {getattr(block, "elem_id", None) for block in inside(tab_of(page))}
        assert not ids & {"overview-find", "overview-find-row", "overview-found", "overview-case"}
        assert not [f for f in page.fns.values() if getattr(f.fn, "__name__", "").startswith("overview_find")]


def test_the_pages_of_a_document_stand_without_the_presses_of_the_page_library(tmp_path):
    """As at an open case, whose script opens a page in a tab of its own here too (view_case.py). The library's own view shows it smaller,
    under signs in English of which one offers the picture to a website."""
    pages = block_of(page_of(tmp_path)[0], "overview-case-pages")
    assert (pages.allow_preview, pages.buttons) == (False, [])


def test_the_cases_found_scroll_in_their_table_and_their_columns_keep_their_width():
    """The frame of the results is that of every table of the tab, and a long file name does not push the state out of view."""
    assert rule(look.OVERVIEW_CSS, ".ia-ov-frame")["overflow"] == "auto"
    assert rule(look.FIND_CSS, ".ia-find")["table-layout"] == "fixed"
    assert rule(look.FIND_CSS, ".ia-find td")["overflow-wrap"] == "break-word"


def test_the_case_file_scrolls_beside_the_documents_which_scroll_in_a_pane_of_their_own():
    case = rule(look.FIND_CSS, "#overview-case")
    assert '"body papers papers"' in case["grid-template-areas"] and case["grid-template-columns"].startswith("var(--ia-panel-w) ")
    assert rule(look.FIND_CSS, ".ia-dossier-parts")["overflow"] == "auto"
    pages = rule(look.FIND_CSS, "#overview-case-pages")
    assert (pages["flex"], pages["min-height"]) == ("1 1 0", "0")


def test_in_a_small_window_the_documents_stand_under_the_whole_text_of_the_case_file():
    """The text takes the height it needs there: with a height that may shrink, the press for the documents lay over its last lines. The
    documents get their height from the column round their pane, since the pane has one of its own on itself (100%), which was then none."""
    small = {name: body for head, body in blocks(look.FIND_CSS)["(max-width: 1099.98px)"] for name in selectors(head)}
    assert small[".ia-dossier-parts"]["min-height"] == "auto" and small[".ia-dossier-parts"]["overflow"] == "visible"
    assert small["#overview-case-papers:has(> #overview-case-pages)"] == {"height": "80vh"} and "#overview-case-pages" not in small
