"""Tests of the tab 'Overzicht' of the review page (aid/review/overview_tab.py, its HTML in aid/review/overview.py, its strings in
aid/review/i18n.py), through its handlers by name as the page holds them: no browser. The orders and the cases are made up under tmp_path,
the PO store and the cases root of a settings file as the review command reads them. What a press writes is read back from the notes."""
import json
import threading
from datetime import date, datetime, timedelta
from pathlib import Path

from aid import changed_orders as changed_module
from aid import unconfirmed
from aid.decider import NoDecider
from aid.execution.writer import PreparedWriter
from aid.pipeline import Deps, read_with_parser
from aid.po_store import PoStore
from aid.review import overview, overview_find, overview_page as page_parts, overview_tab
from aid.review.i18n import STRINGS
from aid.review.page import build_app, import_gradio
from aid.settings import load_settings
from aid.tests.conftest import SETTINGS
from aid.tests.test_changed_orders import LINES, SECOND, line, print_of, put, run
from aid.tests.test_overview import about, card, foot, read, rows, shows, side, tables
from aid.tests.test_unconfirmed import put_case, put_order, snapshot
from aid.unconfirmed import MARKS_FILE, notes, open_orders

NOW = datetime(2026, 12, 22, 9, 0)                   # a Tuesday
NL, EN = STRINGS["nl"], STRINGS["en"]
UNREAD = {"open": None, "lang": "nl", "read": False}
READ = {"open": None, "lang": "nl", "read": True}
CHANGED_PRESSED = ("html", "state", "note")          # what overview_changed_pressed gives, in the order of its outputs
OPEN_PRESSED = (*CHANGED_PRESSED, "tab")             # overview_open_pressed gives the label of the tab too: it counts the orders that wait
OPEN_READ = (*CHANGED_PRESSED, "all", "undo", "tab")  # overview_open_read gives the line of the fold of the old orders and its button as well
MARKED = (*OPEN_READ[:5], "day", "tab")              # and overview_all_marked the field of the date
RELABEL = ("tab", "intro", "open", "changed", "refresh", "note", "fold", "help", "day", "go", "all", "undo", "changed_note")
SAME = {"__type__": "update"}


def settings_file(tmp_path: Path, **values) -> Path:
    """A made-up settings file with relative folders, holding the tests' settings and the values given."""
    data = json.loads(SETTINGS.model_dump_json()) | {"cases_root": "cases", "po_store_root": "po_store", "watched_folder": "inbox",
                                                       "reader": "parser", "ask_wait_working_days": 3,
                                                       "supplier_emails": {"S07": "inkoop@example.com"}, "buyer_name": "Jan"} | values
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(data, indent=4), encoding="utf-8")
    return path


class Clock:
    """A clock that the test moves: the Deps of the page ask it the time of a note and of a tick of the timer."""

    def __init__(self, now: datetime):
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def overview_page(tmp_path: Path, share: bool = False, file: bool = True, mailer=None, clock=None, **values) -> tuple:
    """The review page on a made-up settings file (none when file is False) with an empty PO store and an empty cases root, its clock at
    22 December 2026, 9:00 (or the clock given), and the mailer given (none by default): (the page, the Deps, the PO store's folder, the
    cases root)."""
    path = settings_file(tmp_path, **values)
    settings = load_settings(path)
    settings.cases_root.mkdir(parents=True, exist_ok=True)
    settings.po_store_root.mkdir(parents=True, exist_ok=True)
    d = Deps(settings=settings, store=PoStore(settings.po_store_root, settings.authorization_limit), reader=read_with_parser, decider=NoDecider(),
             writer=PreparedWriter(settings.cases_root / "prepared"), mailer=mailer, clock=clock or (lambda: NOW))
    return build_app(d, settings_file=path if file else None, share=share), d, settings.po_store_root, settings.cases_root


def handler(page, name: str):
    [found] = [f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
    return found


def function(page, name: str):
    [found] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
    return found


def tab_of(page):
    gr = import_gradio()
    [tab] = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == NL["overview_tab"]]
    return tab


def inside(block) -> list:
    return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]


def held(block) -> list[str]:
    """The element ids of what a block holds itself, in its order."""
    return [child.elem_id for child in block.children if getattr(child, "elem_id", None)]


def block_of(page, elem_id: str):
    [found] = [block for block in inside(tab_of(page)) if getattr(block, "elem_id", None) == elem_id]
    return found


def opened(page, language: str = "nl", st: dict | None = None) -> dict:
    """What overview_open_read gives, by the names of its outputs."""
    return dict(zip(OPEN_READ, handler(page, "overview_open_read")(language, dict(UNREAD) if st is None else st), strict=True))


def pressed(page, act, po="", lang="", language: str = "nl", st: dict | None = None) -> dict:
    """What overview_open_pressed gives for a press that sends act, po and lang as the page's script does, by the names of its outputs."""
    event = import_gradio().EventData(None, {"act": act, "po": po, "lang": lang})
    return dict(zip(OPEN_PRESSED, handler(page, "overview_open_pressed")(language, dict(READ) if st is None else st, event), strict=True))


def numbers(shown: dict) -> list[str]:
    return [row[0] for row in rows(shown["html"])]


def changed_pressed(page, act, po="", lang="", key="", language: str = "nl", st: dict | None = None) -> dict:
    """What overview_changed_pressed gives for a press that sends act, po, lang and key as the page's script does, by the names of its outputs."""
    event = import_gradio().EventData(None, {"act": act, "po": po, "lang": lang, "key": key})
    return dict(zip(CHANGED_PRESSED, handler(page, "overview_changed_pressed")(language, dict(READ) if st is None else st, event), strict=True))


def current(d: Deps, cases: Path, po: str = "250103"):
    """The changed order of the number as the module gives it now."""
    return next(order for order in changed_module.changed_orders(d.store, cases, d.settings, NOW.date()).orders if order.po_number == po)


def key_of(order) -> str:
    return f"{order.version}:{order.print_id or ''}"


def with_orders(store: Path, cases: Path) -> None:
    """Three orders that wait and one that does not wait long enough, one order with a confirmation, one that was confirmed and has changed."""
    put_order(store, "250106", supplier="S07", printed="2026-12-01", days=("2026-12-20", "2027-01-15"))
    put_order(store, "250107", supplier="S08", printed="2026-12-08", days=("2027-01-15",))
    put_order(store, "250108", supplier="S07", printed="2026-12-18", days=("2027-01-15",))        # sent on a Friday: 2 working days
    put_order(store, "250109", supplier="S07", printed="2026-11-20", days=("2027-01-15",))
    put_case(cases, "250109", at=datetime(2026, 12, 2, 9, 0))                                       # confirmed
    v1 = put(store, print_of("250103", 1, LINES))
    run(cases, "250103", v1)
    put(store, print_of("250103", 2, [LINES[0], line("2", "KM-0302", "6", price="38.75"), LINES[2]]), filed=SECOND)


def marks(cases: Path) -> list[dict]:
    path = cases / MARKS_FILE
    return [json.loads(text) for text in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


# --- the tab and what it reads when it is opened ---

def test_the_tab_stands_between_in_exact_invoeren_and_prijslijst(tmp_path):
    gr = import_gradio()
    page = overview_page(tmp_path)[0]
    [tabs] = [block for block in page.blocks.values() if isinstance(block, gr.Tabs) and "page-tabs" in (block.elem_classes or [])]
    assert [(tab.label, tab.id) for tab in tabs.children] == [
        ("Beoordelen", "beoordelen"), ("In Exact invoeren", "invoeren"), ("Overzicht", "overzicht"), ("Prijslijst", "prijslijst"),
        ("Bestanden", "bestanden"), ("Instellingen", "instellingen")]
    assert tab_of(page).id == overview.TAB == "overzicht"


def test_nothing_is_read_when_the_page_is_built_nor_at_its_start(tmp_path, monkeypatch):
    def refused(*args, **kwargs):
        raise AssertionError("the tab read a list before it was opened")

    monkeypatch.setattr(overview_tab, "open_orders", refused)
    monkeypatch.setattr(overview_tab, "changed_orders", refused)
    page = overview_page(tmp_path)[0]
    tab = tab_of(page)
    mine = {name: function(page, name) for name in ("overview_open_read", "overview_changed_read", "overview_relabel", "overview_open_pressed")}
    for name, f in mine.items():
        assert (page._id, "load") not in f.targets, name
    reads = sorted([(tab._id, "select"), (block_of(page, "overview-refresh")._id, "click")])
    assert sorted(mine["overview_open_read"].targets) == sorted(mine["overview_changed_read"].targets) == reads
    relabelled = handler(page, "overview_relabel")("en", dict(UNREAD), dict(UNREAD))             # a switch of the language reads nothing either
    assert relabelled[0]["label"] == "Overview"


def test_the_orders_that_wait_are_shown_when_the_tab_is_opened(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    shown = opened(page)
    assert rows(shown["html"]) == [["250106", "S07", "01-12-2026", "15 werkdagen", "20-12-2026 verstreken"],
                                   ["250107", "S08", "08-12-2026", "10 werkdagen", "15-01-2027"]]
    assert side(shown["html"], "ia-ov-count") == "2 orders wachten langer dan 3 werkdagen."
    assert foot(shown["html"]) == ["1 order wacht nog niet lang genoeg."]
    assert shown["state"] == {"open": None, "lang": "nl", "read": True} and shown["note"] == ""
    english = opened(page, "en")["html"]
    assert rows(english)[0] == ["250106", "S07", "01-12-2026", "15 working days", "20-12-2026 passed"]
    assert side(english, "ia-ov-count") == "2 orders have been waiting for more than 3 working days."


def test_the_orders_that_changed_are_shown_when_the_tab_is_opened(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    html, state = handler(page, "overview_changed_read")("nl", dict(UNREAD))
    assert rows(html) == [["250103", "S07", "05-11-2026", "20-11-2026 versie 2", "1 wijziging"]]
    assert side(html, "ia-ov-count") == "1 order is veranderd nadat de leverancier hem bevestigde."
    assert state["read"] is True
    assert rows(handler(page, "overview_changed_read")("en", dict(UNREAD))[0]) == [["250103", "S07", "05-11-2026", "20-11-2026 version 2", "1 change"]]


def test_the_tab_has_the_quiet_lines_when_nothing_waits(tmp_path):
    page = overview_page(tmp_path)[0]
    html = opened(page)["html"]
    assert side(html, "ia-ov-count") == "Geen order wacht langer dan 3 werkdagen op een bevestiging." and not read(html).find("table")
    html = handler(page, "overview_changed_read")("nl", dict(UNREAD))[0]
    assert side(html, "ia-ov-count") == "Geen bevestigde order is daarna veranderd." and not read(html).find("table")


def test_a_part_that_cannot_be_read_shows_one_line_and_leaves_the_other_part_standing(tmp_path, monkeypatch):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)

    def broken(*args, **kwargs):
        raise OSError("the disk of C:\\secret-folder is gone")

    monkeypatch.setattr(overview_tab, "open_orders", broken)
    shown = opened(page)
    [line_] = read(shown["html"]).find("p", "ia-ov-failed")
    assert line_.text() == "Dit deel kon niet worden gelezen (OSError). De rest van het overzicht staat er gewoon."
    assert "secret-folder" not in shown["html"] and not read(shown["html"]).find("table")
    assert shown["state"]["read"] is True                                                           # read: the language switch draws it again
    assert read(shown["html"]).find("h2")[0].text() == "Zonder bevestiging"
    assert rows(handler(page, "overview_changed_read")("nl", dict(UNREAD))[0]) == [["250103", "S07", "05-11-2026", "20-11-2026 versie 2", "1 wijziging"]]
    monkeypatch.undo()
    monkeypatch.setattr(overview_tab, "changed_orders", broken)
    assert len(rows(opened(page)["html"])) == 2
    html = handler(page, "overview_changed_read")("en", dict(UNREAD))[0]
    assert read(html).find("p", "ia-ov-failed")[0].text() == "This part could not be read (OSError). The rest of the overview is as it was."


def test_the_language_switch_gives_the_label_and_the_lists_in_the_language_once_they_were_read(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    relabel = lambda language, one, two: dict(zip(RELABEL, handler(page, "overview_relabel")(language, one, two)))      # noqa: E731
    shown = relabel("en", dict(UNREAD), dict(UNREAD))
    assert (shown["tab"]["label"], shown["refresh"]["value"], shown["note"]) == ("Overview", "Refresh the list", "")
    assert (shown["fold"]["label"], shown["day"]["label"]) == (
        "Leave out old orders in one go", "Stop showing everything from before this date")
    assert shown["go"]["value"] == "Leave out"
    assert shown["open"] == SAME and shown["changed"] == SAME                                       # not read yet: filled when opened
    shown = relabel("en", dict(READ), dict(READ))
    assert rows(shown["open"])[0][3] == "15 working days" and rows(shown["changed"])[0][3] == "20-11-2026 version 2"
    assert relabel("nl", dict(READ), dict(READ))["tab"]["label"] == "Overzicht (2)"                  # the number that the read counted stays


def test_refresh_reads_the_lists_again(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    refresh = block_of(page, "overview-refresh")
    assert refresh.value == NL["refresh"]
    assert (refresh._id, "click") in function(page, "overview_open_read").targets
    assert numbers(opened(page)) == []
    put_order(store, "250106", supplier="S07", printed="2026-12-01", days=("2026-12-20",))
    assert numbers(opened(page)) == ["250106"]


def test_the_tab_offers_nothing_on_a_share_link_or_without_a_settings_file(tmp_path):
    mine = {"overview_open_read", "overview_changed_read", "overview_relabel", "overview_open_pressed"}
    for share, file, key in ((True, True, "settings_share"), (False, False, "settings_no_file")):
        page = overview_page(tmp_path / key, share=share, file=file)[0]
        tab = tab_of(page)
        assert [type(child).__name__ for child in tab.children] == ["Markdown"] and tab.children[0].value == NL[key]
        assert not {getattr(f.fn, "__name__", "") for f in page.fns.values()} & mine
        [relabel] = [f.fn for f in page.fns.values() if tab in f.outputs]
        assert relabel("en") == (EN[key], {"__type__": "update", "label": "Overview"}), key
    own = overview_page(tmp_path / "own")[0]
    assert mine <= {getattr(f.fn, "__name__", "") for f in own.fns.values()}


def test_reading_changes_nothing_on_disk(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    before = snapshot(store, cases)
    opened(page)
    handler(page, "overview_changed_read")("nl", dict(UNREAD))
    handler(page, "overview_relabel")("en", dict(READ), dict(READ))
    assert snapshot(store, cases) == before and not (cases / MARKS_FILE).exists()


# --- a press on a line ---

def test_the_presses_of_the_list_are_bound_to_its_click_and_answer_in_the_note(tmp_path):
    page = overview_page(tmp_path)[0]
    press = function(page, "overview_open_pressed")
    html, note, state = block_of(page, "overview-open"), block_of(page, "overview-note"), press.outputs[1]
    assert press.targets == [(html._id, "click")] and press.outputs == [html, state, note, tab_of(page)] and press.show_progress == "hidden"
    assert [type(block).__name__ for block in press.inputs] == ["Radio", "State"] and press.inputs[1] is state
    assert function(page, "overview_open_read").outputs == [html, state, note, block_of(page, "overview-all-now"), block_of(page, "overview-all-back"),
                                                            tab_of(page)]
    assert "answer" in note.elem_classes and note.value == ""
    assert html.js_on_load == overview.SCRIPT and "trigger('click'" in overview.SCRIPT


def test_a_press_on_a_line_opens_it_and_a_second_press_closes_it_and_another_line_takes_its_place(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    shown = pressed(page, "open", "250106")
    assert shown["state"] == {"open": "250106", "lang": "nl", "read": True} and shown["note"] == ""
    text = card(shown["html"]).find("pre")[0].text()
    assert text.startswith("Geachte heer, mevrouw,") and "250106" in text and "01-12-2026" in text
    assert numbers(shown) == ["250106", "250107"]
    shown = pressed(page, "open", "250107", st=shown["state"])
    assert shown["state"]["open"] == "250107" and card(shown["html"]).find("h3")[0].text() == "Herinnering voor 250107"
    assert "inkooporder 250107" in card(shown["html"]).find("pre")[0].text()
    shown = pressed(page, "open", "250107", st=shown["state"])
    assert shown["state"]["open"] is None and not read(shown["html"]).find("aside")


def test_the_language_of_the_message_is_chosen_with_a_press_and_kept_while_another_line_opens(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    shown = pressed(page, "open", "250106")
    shown = pressed(page, "lang", lang="en", st=shown["state"])
    assert shown["state"] == {"open": "250106", "lang": "en", "read": True}
    text = card(shown["html"]).find("pre")[0].text()
    assert text.startswith("Dear Sir or Madam,") and "250106" in text and "1 December 2026" in text
    assert [b.attrs["aria-pressed"] for b in card(shown["html"]).find("button", "ia-ov-choice")] == ["false", "true", "false"]
    shown = pressed(page, "open", "250107", st=shown["state"])
    text = card(shown["html"]).find("pre")[0].text()
    assert shown["state"]["lang"] == "en" and text.startswith("Dear Sir or Madam,") and "250107" in text and "8 December 2026" in text
    german = pressed(page, "lang", lang="de", st=shown["state"])
    text = card(german["html"]).find("pre")[0].text()
    assert text.startswith("Sehr geehrte Damen und Herren,") and "250107" in text and "08.12.2026" in text
    unknown = pressed(page, "lang", lang="fr", st=german["state"])
    assert unknown["state"]["lang"] == "de"


def test_the_message_is_the_one_of_the_module_with_the_buyers_name_and_a_link_to_the_suppliers_address(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    detail = card(pressed(page, "open", "250106")["html"])
    order = next(o for o in open_orders(d.store, cases, d.settings, NOW.date()).orders if o.po_number == "250106")
    mail = unconfirmed.reminder(order, d.settings, "nl")
    assert detail.find("pre")[0].raw() == mail.text and "Jan" in mail.text.splitlines()[-1]                  # the buyer's name from the settings
    assert detail.find("a", "ia-ov-mail")[0].attrs["href"] == mail.mailto
    assert not card(pressed(page, "open", "250107")["html"]).find("a", "ia-ov-mail")             # S08: no address in the settings
    said = card(pressed(page, "open", "250107")["html"]).find("div", "ia-ov-noaddress")[0].text()
    assert said.startswith("Het e-mailadres van deze leverancier is niet bekend.")


def test_i_have_sent_this_notes_that_the_supplier_was_asked_and_the_line_says_so_and_stays_on_the_list(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    shown = pressed(page, "open", "250106")
    shown = pressed(page, "asked", "250106", st=shown["state"])
    assert marks(cases) == [{"what": "asked", "po": "250106", "at": "2026-12-22T09:00:00"}]
    assert notes(cases).asked == {"250106": date(2026, 12, 22)}
    assert numbers(shown) == ["250106", "250107"] and shown["state"] == {"open": None, "lang": "nl", "read": True}
    assert rows(shown["html"])[0][1] == "S07 herinnerd op 22-12-2026" and not read(shown["html"]).find("aside")
    assert shown["note"] == "Genoteerd: u hebt de leverancier van inkooporder 250106 op 22-12-2026 herinnerd."
    again = pressed(page, "open", "250106", st=shown["state"])
    assert "22-12-2026" in card(again["html"]).find("pre")[0].text()                                    # the text says that the supplier was asked before
    english = pressed(page, "asked", "250107", language="en")
    assert english["note"] == "Noted: on 22-12-2026 you reminded the supplier of purchase order 250107."
    assert rows(english["html"])[1][1] == "S08 reminded on 22-12-2026"


def test_no_confirmation_needed_leaves_the_order_out_and_show_again_brings_it_back(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    shown = pressed(page, "open", "250106")
    shown = pressed(page, "not_needed", "250106", st=shown["state"])
    assert marks(cases) == [{"what": "not_needed", "po": "250106", "at": "2026-12-22T09:00:00"}]
    assert numbers(shown) == ["250107"] and shown["state"]["open"] is None
    assert shown["note"] == "Inkooporder 250106 staat niet meer in de lijst. U vindt hem terug onder Weggelaten."
    assert shows(shown["html"]) == [("list", "In de lijst 1"), ("left", "Weggelaten 1")] and foot(shown["html"]) == ["1 order wacht nog niet lang genoeg."]
    assert tables(shown["html"])[1:] == [("is-left", [["250106", "S07", "01-12-2026", "Weer tonen"]])]
    assert unconfirmed.open_orders(d.store, cases, d.settings, NOW.date()).noted[0].po_number == "250106"
    shown = pressed(page, "back", "250106", st=shown["state"])
    assert marks(cases)[1] == {"what": "back", "po": "250106", "at": "2026-12-22T09:00:00"}
    assert numbers(shown) == ["250106", "250107"] and [which for which, _ in tables(shown["html"])] == ["is-list"]
    assert shown["note"] == "Inkooporder 250106 staat weer in de lijst."
    assert pressed(page, "not_needed", "250107", language="en")["note"] == (
        "Purchase order 250107 is no longer in the list. You can find it again under Left out.")


def test_a_press_that_does_not_fit_the_lists_writes_nothing(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    before = snapshot(store, cases)
    for act, po in (("asked", "250999"), ("not_needed", "250108"), ("not_needed", "250109"), ("back", "250106"), ("back", "250999"), ("asked", "250103")):
        shown = pressed(page, act, po)
        assert shown["note"] == "Deze order staat niet meer in de lijst. De lijst is opnieuw gelezen.", (act, po)
        assert numbers(shown) == ["250106", "250107"] and shown["state"]["open"] is None
    assert snapshot(store, cases) == before and not (cases / MARKS_FILE).exists()
    stale = pressed(page, "asked", "250999", st={"open": "250999", "lang": "nl", "read": True})
    assert stale["state"]["open"] is None
    assert pressed(page, "open", "250999")["state"]["open"] is None and not read(pressed(page, "open", "250108")["html"]).find("aside")


def test_a_press_that_is_none_of_ours_is_passed_over(tmp_path):
    gr = import_gradio()
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    before = snapshot(store, cases)
    press = handler(page, "overview_open_pressed")
    for data in (None, "open", [], {}, {"act": 5}, {"act": ["open"], "po": ["250106"]}, {"act": "delete", "po": "250106"}, {"act": "open", "po": 7},
                 {"act": "open", "po": ["250106"]}, {"act": "asked"}, {"act": "asked", "po": None}, {"act": "back", "po": 5},
                 {"act": "lang", "lang": ["en"]}, {"act": "lang"}):
        html, state, note, label = press("nl", dict(READ), gr.EventData(None, data))
        assert numbers({"html": html}) == ["250106", "250107"] and note == "" and state == READ, data
        assert label["label"] == "Overzicht (2)"
    odd = press("nl", dict(READ), gr.EventData(None, {"act": "open", "po": "250106", "lang": 5}))
    assert odd[1] == {"open": "250106", "lang": "nl", "read": True}
    assert snapshot(store, cases) == before and not (cases / MARKS_FILE).exists()
    assert press("nl", None, gr.EventData(None, {"act": "open", "po": "250106"}))[1] == {"open": "250106", "lang": "nl", "read": True}


def test_a_note_that_cannot_be_written_is_said_with_the_class_of_the_error_and_nothing_changes(tmp_path, monkeypatch):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)

    def refused(*args, **kwargs):
        raise PermissionError("C:\\cases\\unconfirmed_marks.jsonl is held by another program")

    monkeypatch.setattr(overview_tab, "mark", refused)
    shown = pressed(page, "asked", "250106", st={"open": "250106", "lang": "en", "read": True})
    assert shown["note"] == "Dit is niet gelukt (PermissionError)." and "held by" not in shown["note"]
    assert shown["state"] == {"open": "250106", "lang": "en", "read": True} and numbers(shown) == ["250106", "250107"]
    assert card(shown["html"]).find("pre")                                                         # the line stays open
    assert not (cases / MARKS_FILE).exists()


def test_a_list_that_cannot_be_read_at_a_press_shows_one_line(tmp_path, monkeypatch):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)

    def broken(*args, **kwargs):
        raise OSError("gone")

    monkeypatch.setattr(overview_tab, "open_orders", broken)
    shown = pressed(page, "asked", "250106")
    assert read(shown["html"]).find("p", "ia-ov-failed")[0].text().startswith("Dit deel kon niet worden gelezen (OSError).")
    assert shown["note"] == "" and not (cases / MARKS_FILE).exists()


def test_the_note_shows_the_number_as_it_is_and_never_as_markup(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    put_order(store, "25_06 `x` [y]", supplier="<b>x</b>", printed="2026-12-01", days=("2026-12-20",))
    shown = pressed(page, "not_needed", "25_06 `x` [y]")
    assert shown["note"] == "Inkooporder 25\\_06 \\`x\\` \\[y\\] staat niet meer in de lijst. U vindt hem terug onder Weggelaten."
    assert marks(cases)[0]["po"] == "25_06 `x` [y]"
    html = pressed(page, "back", "25_06 `x` [y]")["html"]
    assert rows(html)[0][:2] == ["25_06 `x` [y]", "<b>x</b>"] and "<b>x</b>" not in html


def test_the_open_line_stays_open_when_the_language_of_the_page_switches(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    state = {"open": "250106", "lang": "de", "read": True}
    shown = dict(zip(RELABEL, handler(page, "overview_relabel")("en", state, dict(READ))))
    assert card(shown["open"]).find("pre")[0].text().startswith("Sehr geehrte Damen und Herren,")
    assert card(shown["open"]).find("div", "ia-ov-lang")[0].attrs["aria-label"] == "Language of the message" and shown["note"] == ""


def test_a_press_writes_only_its_own_note_and_the_times_are_those_of_the_pages_clock(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    before = snapshot(store, cases)
    pressed(page, "asked", "250106")
    pressed(page, "not_needed", "250107")
    after = snapshot(store, cases)
    assert [path for path in after if path not in before or after[path] != before[path]] == [str(cases / MARKS_FILE)]
    assert marks(cases) == [{"what": "asked", "po": "250106", "at": "2026-12-22T09:00:00"},
                            {"what": "not_needed", "po": "250107", "at": "2026-12-22T09:00:00"}]


# --- a press on a changed order ---

def test_the_presses_of_the_changed_orders_are_bound_to_their_click_and_answer_beside_their_list(tmp_path):
    page = overview_page(tmp_path)[0]
    press = function(page, "overview_changed_pressed")
    html, note = block_of(page, "overview-changed"), block_of(page, "overview-changed-note")
    assert press.targets == [(html._id, "click")] and press.outputs == [html, press.outputs[1], note] and press.show_progress == "hidden"
    assert [type(block).__name__ for block in press.inputs] == ["Radio", "State"] and press.inputs[1] is press.outputs[1]
    assert press.outputs[1] is not function(page, "overview_open_pressed").outputs[1]            # each part has its own state
    assert html.js_on_load == overview.SCRIPT
    # the answer stands in the view that was pressed, in the place of the line under its title, and is brought into view when it is not
    assert "answer" in note.elem_classes and note.value == "" and note is not block_of(page, "overview-note")
    [column] = [block for block in inside(tab_of(page)) if html in getattr(block, "children", [])]
    assert column.children[column.children.index(html) - 1] is note
    [key] = [key for key, f in page.fns.items() if f is press]
    [after] = [f for f in page.fns.values() if f.trigger_after == key]
    assert after.fn is None and "overview-changed-note" in after.js and "scrollIntoView" in after.js and after.targets == [(None, "then")]


def test_the_answer_beside_the_changed_orders_is_cleared_by_a_refresh_and_by_the_language_switch(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    note = block_of(page, "overview-changed-note")
    cleared = function(page, "overview_changed_note_cleared")
    assert cleared.targets == function(page, "overview_changed_read").targets and cleared.outputs == [note]
    assert handler(page, "overview_changed_note_cleared")() == ""
    relabelled = dict(zip(RELABEL, handler(page, "overview_relabel")("en", dict(READ), dict(READ)), strict=True))
    assert relabelled["changed_note"] == "" and function(page, "overview_relabel").outputs[-1] is note


def test_a_press_on_a_changed_order_opens_it_with_each_change_in_a_sentence_and_the_message_that_asks_for_a_new_confirmation(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    shown = changed_pressed(page, "open", "250103")
    assert shown["state"] == {"open": "250103", "lang": "nl", "read": True} and shown["note"] == ""
    detail = card(shown["html"])
    assert [li.text() for li in detail.find("li")] == ["Regel 2 (KM-0302): de hoeveelheid is gewijzigd van 4 naar 6."]
    assert about(shown["html"]) == "S07, bevestigd op 05-11-2026, veranderd op 20-11-2026 (versie 2)"
    order = current(d, cases)
    mail = changed_module.update_request(order, d.settings, "nl")
    assert detail.find("pre")[0].raw() == mail.text and detail.find("a", "ia-ov-mail")[0].attrs["href"] == mail.mailto
    assert [li.text() for li in detail.find("li")] == [text[2:] for text in mail.text.splitlines() if text.startswith("- ")]
    english = changed_pressed(page, "lang", lang="en", st=shown["state"], language="en")
    assert english["state"]["lang"] == "en" and card(english["html"]).find("pre")[0].raw() == changed_module.update_request(order, d.settings, "en").text
    assert card(english["html"]).find("li")[0].text() == "Line 2 (KM-0302): the quantity has changed from 4 to 6."
    german = changed_pressed(page, "lang", lang="de", st=english["state"])
    assert card(german["html"]).find("pre")[0].text().startswith("Sehr geehrte Damen und Herren,")
    assert changed_pressed(page, "lang", lang="fr", st=german["state"])["state"]["lang"] == "de"
    closed = changed_pressed(page, "open", "250103", st=shown["state"])
    assert closed["state"]["open"] is None and not read(closed["html"]).find("aside")
    assert changed_pressed(page, "open", "250999")["state"]["open"] is None


def test_seen_notes_the_change_at_its_version_and_print_and_the_order_leaves_the_list_with_a_way_back(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    order = current(d, cases)
    shown = changed_pressed(page, "open", "250103")
    shown = changed_pressed(page, "seen", "250103", key=key_of(order), st=shown["state"])
    assert marks(cases) == [{"what": "seen", "po": "250103", "version": 2, "print": order.print_id, "at": "2026-12-22T09:00:00"}]
    assert notes(cases).seen == {"250103": [(2, order.print_id)]}
    assert rows(shown["html"]) == [] and shown["state"] == {"open": None, "lang": "nl", "read": True}
    assert shown["note"] == ("Genoteerd: u hebt de wijziging van inkooporder 250103 gezien. De order blijft uit de lijst tot er een nieuwe versie komt.")
    assert shows(shown["html"]) == [("list", "Nieuw 0"), ("left", "Gezien 1")]
    assert tables(shown["html"]) == [("is-left", [["250103", "S07", "20-11-2026 versie 2", "Weer tonen"]])]
    assert changed_module.changed_orders(d.store, cases, d.settings, NOW.date()).noted[0].po_number == "250103"
    shown = changed_pressed(page, "back", "250103", st=shown["state"])
    assert marks(cases)[1] == {"what": "back", "of": "seen", "po": "250103", "at": "2026-12-22T09:00:00"}
    assert [row[0] for row in rows(shown["html"])] == ["250103"] and shows(shown["html"])[1] == ("left", "Gezien 0")
    assert shown["note"] == "Inkooporder 250103 staat weer in de lijst."
    english = changed_pressed(page, "seen", "250103", key=key_of(order), language="en")
    assert english["note"] == ("Noted: you have seen the change of purchase order 250103. It stays out of the list until a new version comes in.")
    assert open_orders(d.store, cases, d.settings, NOW.date()).left_out == 0                    # the note is about the change only


def test_seen_is_not_noted_for_a_version_the_buyer_has_not_seen(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    old_key = key_of(current(d, cases))
    shown = changed_pressed(page, "open", "250103")
    put(store, print_of("250103", 3, [LINES[0], line("2", "KM-0302", "8", price="38.75"), LINES[2]]), filed=SECOND + timedelta(days=2))
    shown = changed_pressed(page, "seen", "250103", key=old_key, st=shown["state"])
    assert not (cases / MARKS_FILE).exists()
    assert shown["note"] == "Inkooporder 250103 is intussen opnieuw veranderd. Bekijk de nieuwe wijzigingen en druk dan op Gezien."
    assert shown["state"]["open"] == "250103" and rows(shown["html"])[0][3] == "22-11-2026 versie 3"
    assert card(shown["html"]).find("li")[0].text() == "Regel 2 (KM-0302): de hoeveelheid is gewijzigd van 4 naar 8."
    new_key = key_of(current(d, cases))
    assert new_key != old_key and new_key.startswith("3:")
    shown = changed_pressed(page, "seen", "250103", key=new_key, st=shown["state"])
    assert marks(cases)[0]["version"] == 3 and rows(shown["html"]) == []
    assert changed_pressed(page, "seen", "250103", key="", st=dict(READ))["note"] == "Deze order staat niet meer in de lijst. De lijst is opnieuw gelezen."


def test_a_press_on_a_changed_order_that_does_not_fit_the_list_writes_nothing(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    before = snapshot(store, cases)
    for act, po in (("seen", "250999"), ("seen", "250106"), ("back", "250103"), ("back", "250999")):
        shown = changed_pressed(page, act, po, key="2:x")
        assert shown["note"] == "Deze order staat niet meer in de lijst. De lijst is opnieuw gelezen.", (act, po)
        assert [row[0] for row in rows(shown["html"])] == ["250103"] and shown["state"]["open"] is None
    stale = changed_pressed(page, "seen", "250999", st={"open": "250999", "lang": "nl", "read": True})
    assert stale["state"]["open"] is None
    assert snapshot(store, cases) == before and not (cases / MARKS_FILE).exists()
    gr = import_gradio()
    press = handler(page, "overview_changed_pressed")
    for data in (None, "open", [], {}, {"act": 5}, {"act": ["seen"], "po": ["250103"]}, {"act": "delete", "po": "250103"}, {"act": "open", "po": 7},
                 {"act": "seen"}, {"act": "seen", "po": None, "key": 5}, {"act": "back", "po": 5}, {"act": "lang", "lang": ["en"]}):
        html, state, note = press("nl", dict(READ), gr.EventData(None, data))
        assert [row[0] for row in rows(html)] == ["250103"] and note == "" and state == READ, data
    assert press("nl", None, gr.EventData(None, {"act": "open", "po": "250103"}))[1] == {"open": "250103", "lang": "nl", "read": True}
    assert snapshot(store, cases) == before


def test_a_seen_note_that_cannot_be_written_is_said_with_the_class_of_the_error_and_nothing_changes(tmp_path, monkeypatch):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    key = key_of(current(d, cases))

    def refused(*args, **kwargs):
        raise PermissionError("C:\\cases\\unconfirmed_marks.jsonl is held by another program")

    monkeypatch.setattr(overview_tab, "mark_seen", refused)
    shown = changed_pressed(page, "seen", "250103", key=key, st={"open": "250103", "lang": "en", "read": True})
    assert shown["note"] == "Dit is niet gelukt (PermissionError)." and "held by" not in shown["note"]
    assert shown["state"] == {"open": "250103", "lang": "en", "read": True} and card(shown["html"]).find("pre")
    assert not (cases / MARKS_FILE).exists()
    monkeypatch.undo()
    changed_pressed(page, "seen", "250103", key=key)
    monkeypatch.setattr(overview_tab, "mark_back", refused)
    shown = changed_pressed(page, "back", "250103")
    assert shown["note"] == "Dit is niet gelukt (PermissionError)." and len(marks(cases)) == 1


def test_a_changed_list_that_cannot_be_read_at_a_press_shows_one_line(tmp_path, monkeypatch):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)

    def broken(*args, **kwargs):
        raise OSError("gone")

    monkeypatch.setattr(overview_tab, "changed_orders", broken)
    shown = changed_pressed(page, "seen", "250103", key="2:x")
    assert read(shown["html"]).find("p", "ia-ov-failed")[0].text().startswith("Dit deel kon niet worden gelezen (OSError).")
    assert shown["note"] == "" and not (cases / MARKS_FILE).exists()


def test_the_note_of_a_changed_order_shows_its_number_as_it_is_and_the_sentences_are_escaped(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    po = "25_01 `x` [y]"
    v1 = put(store, print_of(po, 1, LINES, supplier="<b>x</b>"))
    run(cases, po, v1)
    put(store, print_of(po, 2, [LINES[0], line("2", "<i>KM-0302</i>", "6", price="38.75"), LINES[2]], supplier="<b>x</b>"), filed=SECOND)
    order = current(d, cases, po)
    shown = changed_pressed(page, "open", po)
    assert rows(shown["html"])[0][:2] == [po, "<b>x</b>"] and "<b>x</b>" not in shown["html"] and "<i>" not in shown["html"]
    shown = changed_pressed(page, "seen", po, key=key_of(order), st=shown["state"])
    assert shown["note"].startswith("Genoteerd: u hebt de wijziging van inkooporder 25\\_01 \\`x\\` \\[y\\] gezien.")
    assert marks(cases)[0]["po"] == po


def test_the_two_parts_keep_their_own_state_and_the_open_line_of_the_changed_part_stays_open_when_the_language_switches(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    one = pressed(page, "open", "250106")
    two = changed_pressed(page, "open", "250103", st=dict(READ))
    assert one["state"]["open"] == "250106" and two["state"]["open"] == "250103"
    shown = dict(zip(RELABEL, handler(page, "overview_relabel")("en", one["state"], {"open": "250103", "lang": "de", "read": True})))
    assert card(shown["open"]).find("pre")[0].raw() == unconfirmed.reminder(
        next(o for o in open_orders(d.store, cases, d.settings, NOW.date()).orders if o.po_number == "250106"), d.settings, "nl").text
    assert card(shown["changed"]).find("pre")[0].text().startswith("Sehr geehrte Damen und Herren,")
    assert card(shown["changed"]).find("li")[0].text() == "Line 2 (KM-0302): the quantity has changed from 4 to 6."


def test_seen_and_asked_write_into_the_one_file_of_the_notes_without_touching_each_other(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    changed_pressed(page, "seen", "250103", key=key_of(current(d, cases)))
    pressed(page, "asked", "250106")
    assert [(line_["what"], line_["po"]) for line_ in marks(cases)] == [("seen", "250103"), ("asked", "250106")]
    assert notes(cases).asked == {"250106": date(2026, 12, 22)} and list(notes(cases).seen) == ["250103"]


# --- the old orders: every order sent before a day left out in one go, and taken back ---

def marked(page, text, language: str = "nl", st: dict | None = None) -> dict:
    """What overview_all_marked gives for the text of the field of the date, by the names of its outputs."""
    return dict(zip(MARKED, handler(page, "overview_all_marked")(text, language, dict(READ) if st is None else st), strict=True))


def undone(page, language: str = "nl", st: dict | None = None) -> dict:
    return dict(zip(OPEN_READ, handler(page, "overview_all_undone")(language, dict(READ) if st is None else st), strict=True))


def old_orders(store: Path, cases: Path) -> None:
    with_orders(store, cases)
    put_order(store, "250101", supplier="S07", printed="2026-11-25", days=("2027-01-15",))          # long ago
    put_order(store, "250102", supplier="S07", printed="2026-11-30", days=("2027-01-15",))          # the day before the day chosen below


def test_the_tab_is_a_list_with_its_search_and_its_views_and_the_work_beside_it(tmp_path):
    """The list at the left, and in the work a column for each view; what the new list presses for the buyer stays in the page out of sight."""
    page = overview_page(tmp_path)[0]
    whole = block_of(page, "overview-page")
    assert tab_of(page).children[0] is whole and whole.elem_classes == ["ia-view"] and held(whole) == ["overview-side", "overview-work"]
    side_, work = block_of(page, "overview-side"), block_of(page, "overview-work")
    assert (side_.elem_classes, work.elem_classes) == (["ia-list"], ["ia-work"])
    assert held(side_) == ["overview-side-head", "overview-intro", "overview-refresh", "overview-find", "overview-rows"]
    assert held(work) == ["overview-view-open", "overview-view-changed", "overview-results", "overview-habits", "overview-activity", "overview-suppliers"]
    assert held(block_of(page, "overview-view-open")) == ["overview-note", "overview-open", "overview-all"]
    assert held(block_of(page, "overview-view-changed")) == ["overview-changed-note", "overview-changed"]
    hidden = [block.elem_id for block in inside(whole) if "ia-hidden-carrier" in (getattr(block, "elem_classes", None) or [])]
    assert hidden == ["overview-intro", "overview-refresh", "overview-find-go", "overview-all-help", "overview-found-close", "overview-case-from", "overview-case-close"]


def test_the_line_of_the_old_orders_stands_with_the_orders_left_out_and_is_wired(tmp_path):
    gr = import_gradio()
    page = overview_page(tmp_path)[0]
    fold = block_of(page, "overview-all")
    assert isinstance(fold, gr.Accordion) and fold.open is True and fold.label == "Oude orders in \u00e9\u00e9n keer weglaten"      # its label is out of sight
    day, go, back, now = (block_of(page, name) for name in ("overview-all-day", "overview-all-go", "overview-all-back", "overview-all-now"))
    assert (day.label, day.placeholder, go.value, back.value, back.visible) == ("Alles van v\u00f3\u00f3r deze datum niet meer tonen", "dd-mm-jjjj",
                                                                                "Weglaten", "Alles weer tonen", False)
    assert [child.elem_id for child in inside(fold) if getattr(child, "elem_id", None)] == [
        "overview-all", "overview-all-help", "overview-all-row", "overview-all-before", "overview-all-day", "overview-all-after", "overview-all-go",
        "overview-all-said", "overview-all-now", "overview-all-back"]
    line_ = " ".join(read(block_of(page, name).value).find("span")[1].text() for name in ("overview-all-before", "overview-all-after"))
    assert line_ == "Alles van v\u00f3\u00f3r niet meer tonen"                                                  # the date stands between the two pieces
    html, note = block_of(page, "overview-open"), block_of(page, "overview-note")
    one = function(page, "overview_all_marked")
    assert sorted(one.targets) == sorted([(go._id, "click"), (day._id, "submit")]) and one.show_progress == "hidden"
    assert one.inputs[0] is day and one.inputs[2] is function(page, "overview_open_pressed").outputs[1]
    assert one.outputs == [html, one.inputs[2], note, now, back, day, tab_of(page)]
    two = function(page, "overview_all_undone")
    assert two.targets == [(back._id, "click")] and two.outputs == [html, one.inputs[2], note, now, back, tab_of(page)]
    assert "answer" in now.elem_classes and now.value == ""


def test_a_date_chosen_leaves_out_every_order_sent_before_it_and_the_fold_says_which_day(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    old_orders(store, cases)
    assert numbers(opened(page)) == ["250106", "250101", "250102", "250107"]
    shown = marked(page, "01-12-2026")
    assert marks(cases) == [{"what": "all_until", "day": "2026-11-30", "at": "2026-12-22T09:00:00"}]
    assert numbers(shown) == ["250106", "250107"]                                     # the order sent on the day chosen stays
    assert shown["all"] == "Gedaan. Nu weggelaten: alles van v\u00f3\u00f3r 01-12-2026."
    assert shown["undo"] == {"__type__": "update", "value": "Alles weer tonen", "visible": True}
    assert shown["day"] == {"__type__": "update", "value": ""} and shown["note"] == ""
    assert shows(shown["html"])[1] == ("left", "Weggelaten 2") and foot(shown["html"]) == ["1 order wacht nog niet lang genoeg."]
    assert side(shown["html"], "ia-ov-count", "is-left").endswith(" 2 orders van v\u00f3\u00f3r de datum staan hier niet apart.")
    assert [which for which, _ in tables(shown["html"])] == ["is-list"] and notes(cases).until == date(2026, 11, 30)
    assert unconfirmed.open_orders(d.store, cases, d.settings, NOW.date()).noted == ()           # no single order was noted
    again = opened(page)
    assert again["all"] == "Nu weggelaten: alles van v\u00f3\u00f3r 01-12-2026." and again["undo"]["visible"] is True and numbers(again) == ["250106", "250107"]
    english = marked(page, "2-12-2026", "en", st={"open": "250106", "lang": "en", "read": True})
    assert english["all"] == "Done. Left out now: everything from before 02-12-2026." and marks(cases)[1]["day"] == "2026-12-01"
    assert numbers(english) == ["250107"] and english["state"] == {"open": None, "lang": "en", "read": True}     # the order that was open left the list
    kept = marked(page, "2-12-2026", "en", st={"open": "250107", "lang": "en", "read": True})
    assert card(kept["html"]).find("pre") and kept["state"]["open"] == "250107"


def test_the_date_is_read_in_the_forms_of_the_page(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    old_orders(store, cases)
    for text in ("1-12-2026", "01.12.2026", "01/12/2026", "2026-12-01", "  01-12-2026  "):
        marked(page, text)
        assert marks(cases)[-1]["day"] == "2026-11-30", text
    assert len(marks(cases)) == 5
    marked(page, "22-12-2026")                                                          # today is the first day to show: everything before it goes
    assert marks(cases)[-1]["day"] == "2026-12-21" and numbers(opened(page)) == []


def test_a_field_that_is_empty_or_holds_no_date_or_a_day_after_today_writes_nothing_and_the_fold_says_why(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    old_orders(store, cases)
    before = snapshot(store, cases)
    for text, said in ((None, "Vul eerst een datum in, bijvoorbeeld 01-12-2026."), ("", "Vul eerst een datum in, bijvoorbeeld 01-12-2026."),
                       ("  ", "Vul eerst een datum in, bijvoorbeeld 01-12-2026."), ("x", "Deze datum kan ik niet lezen. Typ hem zo: 01-12-2026."),
                       ("31-02-2026", "Deze datum kan ik niet lezen. Typ hem zo: 01-12-2026."),
                       ("1-12-26", "Deze datum kan ik niet lezen. Typ hem zo: 01-12-2026."),
                       ("23-12-2026", "Kies een datum van vandaag of eerder."), ("2027-01-01", "Kies een datum van vandaag of eerder.")):
        shown = marked(page, text)
        assert shown["all"] == said and shown["html"] == SAME and shown["day"] == SAME and shown["undo"] == SAME, text
        assert shown["state"] == READ and shown["note"] == ""
    assert snapshot(store, cases) == before and not (cases / MARKS_FILE).exists()
    assert marked(page, "x", "en")["all"] == "I cannot read this date. Type it like this: 01-12-2026."
    assert marked(page, "", "en")["all"] == "Fill in a date first, for example 01-12-2026."
    assert marked(page, "23-12-2026", "en")["all"] == "Choose today's date or an earlier one."


def test_a_day_that_cannot_be_written_is_said_with_the_class_of_the_error_and_nothing_changes(tmp_path, monkeypatch):
    page, d, store, cases = overview_page(tmp_path)
    old_orders(store, cases)

    def refused(*args, **kwargs):
        raise PermissionError("C:\\cases\\unconfirmed_marks.jsonl is held by another program")

    monkeypatch.setattr(overview_tab, "mark", refused)
    shown = marked(page, "01-12-2026")
    assert shown["all"] == "Dit is niet gelukt (PermissionError)." and shown["html"] == SAME and shown["day"] == SAME
    assert not (cases / MARKS_FILE).exists()


def test_all_back_takes_the_last_day_back_and_the_one_before_it_counts_again(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    old_orders(store, cases)
    marked(page, "26-11-2026")
    marked(page, "01-12-2026")
    assert numbers(opened(page)) == ["250106", "250107"]
    shown = undone(page)
    assert marks(cases)[-1] == {"what": "back", "of": "all_until", "at": "2026-12-22T09:00:00"}
    assert numbers(shown) == ["250106", "250102", "250107"] and shown["all"] == "Teruggedraaid. Nu weggelaten: alles van v\u00f3\u00f3r 26-11-2026."
    assert shown["undo"]["visible"] is True and shown["note"] == ""
    shown = undone(page, "en")
    assert numbers(shown) == ["250106", "250101", "250102", "250107"] and shown["all"] == "Taken back. All orders are shown again."
    assert shown["undo"] == {"__type__": "update", "value": "Show everything again", "visible": False}
    count = len(marks(cases))
    shown = undone(page)                                                                   # a press with nothing to take back writes nothing
    assert len(marks(cases)) == count and shown["all"] == "Teruggedraaid. Alle orders worden weer getoond." and shown["undo"]["visible"] is False


def test_the_orders_noted_one_by_one_stay_as_they_are_when_the_day_is_set_and_taken_back(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    old_orders(store, cases)
    pressed(page, "not_needed", "250107")
    marked(page, "01-12-2026")
    shown = undone(page)
    assert numbers(shown) == ["250106", "250101", "250102"]
    assert tables(shown["html"])[1:] == [("is-left", [["250107", "S08", "08-12-2026", "Weer tonen"]])]
    assert [(line_["what"], line_.get("of")) for line_ in marks(cases)] == [("not_needed", None), ("all_until", None), ("back", "all_until")]


def test_the_line_of_the_fold_is_empty_while_no_day_is_left_out_and_the_language_switch_gives_the_fold_its_words(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    old_orders(store, cases)
    shown = opened(page)
    assert shown["all"] == "" and shown["undo"] == {"__type__": "update", "value": "Alles weer tonen", "visible": False}
    unconfirmed.mark(cases, "all_until", [], datetime(2026, 12, 1, 14, 0))               # a note of the buyer's own, as an earlier press wrote it
    assert opened(page)["all"] == "Nu weggelaten: alles van v\u00f3\u00f3r 02-12-2026." and opened(page)["undo"]["visible"] is True
    relabelled = dict(zip(RELABEL, handler(page, "overview_relabel")("en", dict(READ), dict(READ))))
    assert relabelled["fold"] == {"__type__": "update", "label": "Leave out old orders in one go"}
    assert relabelled["help"] == ("Choose the first day that you still want to see. Orders that were sent before that day are no longer shown. "
                                  "You can take this back.")
    assert relabelled["day"] == {"__type__": "update", "label": "Stop showing everything from before this date", "placeholder": "dd-mm-yyyy"}
    assert relabelled["go"] == {"__type__": "update", "value": "Leave out"}
    assert relabelled["all"] == "Left out now: everything from before 02-12-2026." and relabelled["undo"]["value"] == "Show everything again"
    back = dict(zip(RELABEL, handler(page, "overview_relabel")("nl", dict(READ), dict(READ))))
    assert back["day"]["placeholder"] == "dd-mm-jjjj" and back["help"].startswith("Kies de eerste dag") and back["all"].startswith("Nu weggelaten")


# --- the assistant sends nothing from this tab ---

class WatchedMailer:
    """A mailer that notes every use of it, whatever the use: the tab must never touch it."""

    def __init__(self):
        self.used: list[str] = []

    def __getattr__(self, name):
        self.used.append(name)
        raise AttributeError(name)


def test_under_each_message_stands_that_the_buyer_sends_it_himself(tmp_path):
    """The sentence stands with the message, where it is read; the first sentence of the tab, which said it before, is out of sight."""
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    for language, words_ in (("nl", "U verstuurt het bericht zelf."), ("en", "You send the message yourself.")):
        for shown in (pressed(page, "open", "250106", language=language), changed_pressed(page, "open", "250103", language=language)):
            [said] = card(shown["html"]).find("p", "ia-ov-self")
            assert said.text() == words_
    intro = block_of(page, "overview-intro")
    assert intro.elem_classes == ["ia-hidden-carrier"] and function(page, "overview_relabel").outputs[1] is intro
    shown = dict(zip(RELABEL, handler(page, "overview_relabel")("en", dict(UNREAD), dict(UNREAD))))
    assert shown["intro"] == "The assistant and the buttons here send nothing: you send each message yourself."


def test_no_press_of_the_tab_sends_a_message_or_writes_anything_but_its_notes(tmp_path):
    spy = WatchedMailer()
    page, d, store, cases = overview_page(tmp_path, mailer=spy)
    old_orders(store, cases)
    before = snapshot(store, cases)
    key = key_of(current(d, cases))
    opened(page)
    handler(page, "overview_changed_read")("nl", dict(UNREAD))
    for act, po, lang in (("open", "250106", ""), ("lang", "", "en"), ("lang", "", "de"), ("asked", "250106", ""), ("not_needed", "250107", ""),
                          ("back", "250107", ""), ("open", "250101", "")):
        pressed(page, act, po, lang)
    for act, po, lang, which in (("open", "250103", "", ""), ("lang", "", "de", ""), ("seen", "250103", "", key), ("back", "250103", "", "")):
        changed_pressed(page, act, po, lang, which)
    marked(page, "01-12-2026")
    undone(page)
    handler(page, "overview_relabel")("en", dict(READ), dict(READ))
    after = snapshot(store, cases)
    assert spy.used == [] and not (cases / "outbox").exists()
    assert sorted(path for path in after if path not in before or after[path] != before[path]) == [str(cases / MARKS_FILE)]
    assert {line_["what"] for line_ in marks(cases)} == {"asked", "not_needed", "back", "seen", "all_until"}


def test_the_modules_of_the_tab_import_no_way_to_send_a_message():
    source = "".join(Path(module.__file__).read_text(encoding="utf-8") for module in (overview, overview_tab, page_parts))
    forbidden = ("smtplib", "send_message", "sendmail", "Mailer", "FileMailer", "mailer_of", "requests", "urllib.request", "httpx", "webbrowser",
                 "os.startfile")
    assert [word for word in forbidden if word in source] == []


# --- the label of the tab counts the orders that wait ---

def timer_of(page):
    gr = import_gradio()
    [ticker] = [block for block in page.blocks.values() if isinstance(block, gr.Timer)]
    return ticker


def ticked(page, language: str = "nl") -> dict:
    """What the timer's tick gives the label of the tab."""
    return handler(page, "overview_label_ticked")(language)


def counting(monkeypatch, store_reads: list) -> None:
    """Note each read of the orders without a confirmation that the tab makes."""
    real = overview_tab.open_orders

    def noted(*args, **kwargs):
        store_reads.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(overview_tab, "open_orders", noted)


def test_the_label_has_no_number_until_it_is_counted_and_the_timer_counts_it_and_the_start_of_the_page_does_not(tmp_path):
    page = overview_page(tmp_path)[0]
    assert tab_of(page).label == "Overzicht"
    tick = function(page, "overview_label_ticked")
    assert tick.targets == [(timer_of(page)._id, "tick")] and tick.outputs == [tab_of(page)] and tick.show_progress == "hidden"
    assert [type(block).__name__ for block in tick.inputs] == ["Radio"]
    for name in ("overview_label_ticked", "overview_open_read", "overview_changed_read"):
        assert (page._id, "load") not in function(page, name).targets, name


def test_the_timer_counts_the_orders_that_wait_longer_than_the_setting_and_not_the_changed_ones(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    assert ticked(page) == {"__type__": "update", "label": "Overzicht (2)"} and ticked(page, "en") == {"__type__": "update", "label": "Overview (2)"}
    page, d, store, cases = overview_page(tmp_path / "shorter", ask_wait_working_days=1)
    with_orders(store, cases)
    assert ticked(page)["label"] == "Overzicht (3)"                                           # 250108 waits 2 working days, more than 1
    page, d, store, cases = overview_page(tmp_path / "none")
    assert ticked(page) == {"__type__": "update", "label": "Overzicht"}                        # nothing waits: no number


def test_the_count_is_made_at_most_once_a_minute_by_the_clock_of_the_page(tmp_path, monkeypatch):
    clock = Clock(NOW)
    page, d, store, cases = overview_page(tmp_path, clock=clock)
    with_orders(store, cases)
    reads: list = []
    counting(monkeypatch, reads)
    ticked(page)
    ticked(page)
    assert len(reads) == 1
    clock.now = NOW + timedelta(seconds=59)
    assert ticked(page)["label"] == "Overzicht (2)" and len(reads) == 1
    put_order(store, "250105", supplier="S07", printed="2026-12-01", days=("2027-01-15",))        # another order waits, which the next count finds
    clock.now = NOW + timedelta(seconds=60)
    assert ticked(page)["label"] == "Overzicht (3)" and len(reads) == 2
    clock.now = NOW - timedelta(hours=1)                                                          # a clock that went back: counted again
    ticked(page)
    assert len(reads) == 3


def test_a_read_of_the_tab_or_a_press_gives_the_label_the_number_at_once_and_the_timer_then_waits_its_minute(tmp_path, monkeypatch):
    page, d, store, cases = overview_page(tmp_path)
    old_orders(store, cases)
    shown = opened(page)
    assert shown["tab"] == {"__type__": "update", "label": "Overzicht (4)"}
    reads: list = []
    counting(monkeypatch, reads)
    assert ticked(page)["label"] == "Overzicht (4)" and reads == []
    assert pressed(page, "open", "250106")["tab"]["label"] == "Overzicht (4)" and pressed(page, "lang", lang="en")["tab"]["label"] == "Overzicht (4)"
    assert pressed(page, "not_needed", "250107")["tab"]["label"] == "Overzicht (3)"
    assert pressed(page, "asked", "250106")["tab"]["label"] == "Overzicht (3)"
    assert pressed(page, "back", "250107")["tab"]["label"] == "Overzicht (4)"
    assert marked(page, "22-12-2026")["tab"] == {"__type__": "update", "label": "Overzicht"}      # every order left out: no number
    assert undone(page)["tab"]["label"] == "Overzicht (4)"
    assert undone(page, "en")["tab"]["label"] == "Overview (4)"
    assert marked(page, "x")["tab"] == SAME and function(page, "overview_changed_pressed").outputs[-1] is not tab_of(page)


def test_a_count_that_cannot_be_made_leaves_the_label_as_it_is(tmp_path, monkeypatch):
    clock = Clock(NOW)
    page, d, store, cases = overview_page(tmp_path, clock=clock)
    with_orders(store, cases)

    def broken(*args, **kwargs):
        raise OSError("gone")

    monkeypatch.setattr(overview_tab, "open_orders", broken)
    assert ticked(page) == SAME                                                                  # nothing known yet: no number
    assert opened(page)["tab"] == SAME and pressed(page, "open", "250106")["tab"] == SAME
    monkeypatch.undo()
    assert opened(page)["tab"]["label"] == "Overzicht (2)"
    monkeypatch.setattr(overview_tab, "open_orders", broken)
    clock.now = NOW + timedelta(hours=1)
    assert ticked(page) == SAME                                                                   # the count fails: the label is left as it is
    assert opened(page)["tab"]["label"] == "Overzicht (2)"                                         # and the number that was counted last is not forgotten


def test_a_tick_that_comes_while_another_is_counting_does_not_wait_for_it(tmp_path, monkeypatch):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    real, entered, release = overview_tab.open_orders, threading.Event(), threading.Event()

    def slow(*args, **kwargs):
        entered.set()
        assert release.wait(30)
        return real(*args, **kwargs)

    monkeypatch.setattr(overview_tab, "open_orders", slow)
    first: list = []
    worker = threading.Thread(target=lambda: first.append(ticked(page)))
    worker.start()
    assert entered.wait(30)
    assert ticked(page) == SAME                                                                   # no second count, and no waiting
    release.set()
    worker.join(30)
    assert first == [{"__type__": "update", "label": "Overzicht (2)"}]


def test_the_language_switch_keeps_the_number_that_is_known(tmp_path):
    page, d, store, cases = overview_page(tmp_path)
    with_orders(store, cases)
    relabel = lambda language, one, two: dict(zip(RELABEL, handler(page, "overview_relabel")(language, one, two)))      # noqa: E731
    assert relabel("en", dict(UNREAD), dict(UNREAD))["tab"]["label"] == "Overview"                # not counted yet
    ticked(page)
    assert relabel("en", dict(UNREAD), dict(UNREAD))["tab"]["label"] == "Overview (2)"          # the tab was never opened, the number is known
    assert relabel("nl", dict(READ), dict(READ))["tab"]["label"] == "Overzicht (2)"
    put_order(store, "250105", supplier="S07", printed="2026-12-01", days=("2027-01-15",))
    assert relabel("en", dict(READ), dict(READ))["tab"]["label"] == "Overview (3)"              # a part that is read again counts what it reads


def test_counting_three_hundred_orders_is_quick_and_reading_the_files_again_is_left_to_the_minute(tmp_path, monkeypatch):
    page, d, store, cases = overview_page(tmp_path)
    for n in range(300):
        put_order(store, str(251000 + n), supplier="S07", printed="2026-11-20", days=("2027-01-15",))
        if n % 3 == 0:
            put_case(cases, str(251000 + n), at=datetime(2026, 12, 2, 9, 0, n % 60))
    assert ticked(page)["label"] == "Overzicht (200)"
    reads: list = []
    counting(monkeypatch, reads)
    for _ in range(20):
        ticked(page)
    assert reads == []


# --- the places of the parts that other modules make ---

def test_a_part_that_cannot_be_built_is_one_line_in_its_place_and_the_rest_stands(tmp_path, monkeypatch):
    gr = import_gradio()

    def broken(*arguments):
        raise ValueError("the finder cannot be built")

    monkeypatch.setattr(overview_find, "build", broken)
    page, d, store, cases = overview_page(tmp_path)
    assert held(block_of(page, "overview-work")) == ["overview-view-open", "overview-view-changed", "overview-results", "overview-habits",
                                                     "overview-activity", "overview-suppliers"]
    results = block_of(page, "overview-results")
    assert isinstance(results, gr.Column) and [type(child).__name__ for child in results.children] == ["Markdown"]
    assert results.children[0].value == "Dit deel kon niet worden gelezen (ValueError). De rest van het overzicht staat er gewoon."
    assert rows(opened(page)["html"]) == [] and side(opened(page)["html"], "ia-ov-count").startswith("Geen order wacht")
