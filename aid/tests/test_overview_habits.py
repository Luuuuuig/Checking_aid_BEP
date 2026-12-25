"""Tests of the suggestions for a fixed rule on the tab 'Overzicht' of the review page (aid/review/overview_habits.py, the suggestions of
aid/review/habits.py), through the handlers of the page by name, no browser. The decisions are made up under tmp_path as
aid/tests/test_habits.py makes them; what a press writes is read back from the files."""
import json
import re
from datetime import datetime, timedelta
from html import unescape
from pathlib import Path

from aid.review import habits
from aid.review.i18n import STRINGS
from aid.review.page import import_gradio
from aid.settings import load_settings
from aid.tests.test_habits import MONDAY, incoterm_case, weekly
from aid.tests.test_overview_tab import block_of, function, handler, inside, overview_page, tab_of
from aid.tests.test_unconfirmed import snapshot

NL, EN = STRINGS["nl"], STRINGS["en"]
PRICE_SENTENCE = ("U nam het prijsverschil van S07 de laatste 8 keer over, tussen 05-10-2026 en 23-11-2026 (grootste verschil: 5%). ")
UNREAD = {"read": False, "shown": [], "said": None, "failed": None}


def page_of(tmp_path, share: bool = False, file: bool = True) -> tuple:
    """The review page on an empty PO store and cases root: (the page, the settings file, the cases root)."""
    page, d, _, cases = overview_page(tmp_path, share=share, file=file)
    return page, tmp_path / "settings.json", cases


def read(page, st=None, language="nl") -> tuple:
    """What the read after the lists gives: (the update of the part, the state)."""
    return handler(page, "overview_habits_read")(language, dict(UNREAD) if st is None else st)


def press(page, st, act, key, language="nl") -> tuple:
    event = import_gradio().EventData(None, {"act": act, "po": "", "lang": "", "key": key})
    return handler(page, "overview_habits_pressed")(language, st, event)


def words(markup: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]*>", " ", markup))).strip()


def keys(markup: str) -> list[str]:
    return [unescape(key) for key in re.findall(r'<li class="ia-fig-habit" data-habit="([^"]*)"', markup)]


def held(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_nothing_is_drawn_and_no_heading_while_there_is_no_suggestion(tmp_path):
    page, settings_file, cases = page_of(tmp_path)
    box = block_of(page, "overview-habits-list")
    assert box.visible is False and box.value == ""
    update, st = read(page)
    assert update["visible"] is False and update["value"] == "" and st["read"] is True


def test_a_suggestion_stands_in_a_view_of_its_own_with_its_sentence_and_two_buttons(tmp_path):
    page, settings_file, cases = page_of(tmp_path)
    weekly(cases, "S07", 8)
    update, st = read(page)
    markup = update["value"]
    assert update["visible"] is True and keys(markup) == ["price:S07"] and st["shown"] == ["price:S07"]
    assert "Voorstellen voor een vaste regel" in words(markup) and PRICE_SENTENCE in words(markup)
    assert "U koos hier steeds hetzelfde. De assistent kan het voortaan zelf doen." in words(markup)
    assert 'data-part="habits" data-count="1"' in markup                                                  # the row in the list at the left shows the number
    buttons = re.findall(r'<button type="button" class="ia-btn( is-quiet)? ia-ov-button" data-act="([a-z]+)" data-key="price:S07" '
                         r'data-focus-after="title">([^<]*)</button>', markup)
    assert '<span tabindex="-1" data-focus="title">' in markup                 # an answer puts the focus there, and not on the next suggestion
    assert buttons == [("", "yes", "Ja, voor S07 altijd overnemen"), (" is-quiet", "no", "Nee, blijf het vragen")]
    english = read(page, language="en")[0]["value"]
    assert "Suggestions for a fixed rule" in words(english) and "Yes, always take over for S07" in words(english)


def test_the_suggestions_are_read_after_the_lists_in_an_event_of_their_own(tmp_path, monkeypatch):
    def refused(*args, **kwargs):
        raise AssertionError("the suggestions were read before the tab was opened")

    monkeypatch.setattr(habits, "habits", refused)
    page = page_of(tmp_path)[0]
    ids = {getattr(f.fn, "__name__", ""): key for key, f in page.fns.items()}
    mine = function(page, "overview_habits_read")
    assert mine.targets == [(None, "then")] and mine.trigger_after == ids["overview_changed_read"]
    assert (page._id, "load") not in mine.targets
    relabelled = handler(page, "overview_habits_relabel")("en", dict(UNREAD))                  # a switch of the language reads nothing
    assert relabelled == {"__type__": "update"}


def test_ja_writes_the_one_setting_of_the_rule_and_nothing_else(tmp_path):
    page, settings_file, cases = page_of(tmp_path)
    weekly(cases, "S07", 8)
    st = read(page)[1]
    before, files = held(settings_file), snapshot(cases)
    update, st = press(page, st, "yes", "price:S07")
    after = held(settings_file)
    assert after == before | {"price_taken_over_suppliers": ["S07"]} and snapshot(cases) == files
    assert load_settings(settings_file).price_taken_over_suppliers == ["S07"]
    pressed = handler(page, "overview_habits_pressed")                                      # the rules of the page itself hold the supplier
    live = pressed.__closure__[pressed.__code__.co_freevars.index("live")].cell_contents
    assert live.now().settings.price_taken_over_suppliers == ["S07"]
    assert keys(update["value"]) == [] and update["visible"] is True and NL["settings_buyer_saved"] in words(update["value"])
    assert st["shown"] == [] and read(page, st)[0]["visible"] is False                   # the next read has nothing left


def test_nee_notes_the_refusal_and_the_suggestion_stays_away(tmp_path):
    page, settings_file, cases = page_of(tmp_path)
    weekly(cases, "S07", 8)
    st = read(page)[1]
    before, files = held(settings_file), snapshot(cases)
    update, st = press(page, st, "no", "price:S07")
    lines = (cases / "suggestions_declined.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines] == [{"supplier": "S07", "rule": "price_taken_over_suppliers", "at": "2026-12-22T09:00:00"}]
    assert held(settings_file) == before and {Path(name).name for name in set(snapshot(cases)) - set(files)} == {"suggestions_declined.jsonl"}
    assert NL["figures_habit_declined"] in words(update["value"]) and keys(update["value"]) == []
    assert read(page, st)[0]["visible"] is False


def test_a_save_that_fails_says_so_and_leaves_the_suggestion(tmp_path, monkeypatch):
    page, settings_file, cases = page_of(tmp_path)
    weekly(cases, "S07", 8)
    st = read(page)[1]
    before = held(settings_file)

    def refused(*args, **kwargs):
        raise PermissionError("C:\\secret-folder")

    monkeypatch.setattr(habits, "update_settings_file", refused)
    update, st = press(page, st, "yes", "price:S07")
    assert words(update["value"]).count(NL["help_unavailable"]) == 1 and keys(update["value"]) == ["price:S07"]
    assert "secret" not in update["value"] and held(settings_file) == before


def test_at_most_three_are_shown_and_the_next_come_once_they_are_answered(tmp_path):
    page, settings_file, cases = page_of(tmp_path)
    for supplier in ("S01", "S02", "S03", "S04"):
        weekly(cases, supplier, 8)
    update, st = read(page)
    assert keys(update["value"]) == ["price:S01", "price:S02", "price:S03"]
    update, st = press(page, st, "no", "price:S02")
    assert keys(update["value"]) == ["price:S01", "price:S03"]                      # no fourth one comes in its place
    update, st = press(page, st, "yes", "price:S01")
    update, st = press(page, st, "no", "price:S03")
    assert keys(update["value"]) == ["price:S04"] and st["shown"] == ["price:S04"]


def test_a_press_for_a_suggestion_that_is_not_shown_does_nothing(tmp_path):
    page, settings_file, cases = page_of(tmp_path)
    for supplier in ("S01", "S02", "S03", "S04"):
        weekly(cases, supplier, 8)
    st = read(page)[1]
    before, files = held(settings_file), snapshot(cases)
    for act, key in (("yes", "price:S04"), ("yes", "price:S99"), ("no", ""), ("yes", None), ("delete", "price:S01"), ("yes", ["price:S01"])):
        update, after = press(page, st, act, key)
        assert update == {"__type__": "update"} and after == st, (act, key)
    assert held(settings_file) == before and snapshot(cases) == files
    assert press(page, dict(UNREAD), "yes", "price:S01")[0] == {"__type__": "update"}          # nothing was shown: nothing to answer


def test_a_supplier_named_as_markup_is_text(tmp_path):
    page, settings_file, cases = page_of(tmp_path)
    for n in range(5):
        incoterm_case(cases, "<b>x</b>", MONDAY + timedelta(days=7 * n))
    markup = read(page)[0]["value"]
    assert "<b>x</b>" not in markup and "&lt;b&gt;x&lt;/b&gt;" in markup and keys(markup) == ["incoterm:<b>x</b>"]


def test_suggestions_that_cannot_be_read_are_one_line(tmp_path, monkeypatch):
    page = page_of(tmp_path)[0]

    def broken(*args, **kwargs):
        raise OSError("C:\\secret-folder")

    monkeypatch.setattr(habits, "habits", broken)
    update, st = read(page)
    assert update["visible"] is True and "secret" not in update["value"]
    assert words(update["value"]) == ("Voorstellen voor een vaste regel Dit deel kon niet worden gelezen (OSError). "
                                      "De rest van het overzicht staat er gewoon.")


def test_the_language_switch_draws_the_suggestions_and_the_answer_again(tmp_path):
    page, settings_file, cases = page_of(tmp_path)
    weekly(cases, "S07", 8)
    weekly(cases, "S08", 8, start=datetime(2026, 9, 7, 10, 0))
    st = read(page)[1]
    st = press(page, st, "no", "price:S07")[1]
    shown = handler(page, "overview_habits_relabel")("en", st)
    assert EN["figures_habit_declined"] in words(shown["value"]) and keys(shown["value"]) == ["price:S08"] and "visible" not in shown
    assert "Yes, always take over for S08" in words(shown["value"])


def test_nothing_of_the_suggestions_stands_on_a_share_link_or_without_a_settings_file(tmp_path):
    for share, file in ((True, True), (False, False)):
        page = overview_page(tmp_path / f"{share}{file}", share=share, file=file)[0]
        assert not {getattr(block, "elem_id", None) for block in inside(tab_of(page))} & {"overview-habits", "overview-habits-list"}
        assert not [f for f in page.fns.values() if getattr(f.fn, "__name__", "").startswith("overview_habits")]
