"""Tests of the list of the settings sections (the rail): the state words under the names (aid/review/rail.py), the style element
that the page fills with them (settings-rail-style), the chip of the test mode (test-mode-chip), the style rules of the list
(RAIL_CSS of aid/review/look.py) and the keyboard of the two tab lists (PAGE_JS)."""
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from aid.review import layout, look, rail
from aid.review import status as aid_status
from aid.review.i18n import STRINGS
from aid.review.page import build_app, import_gradio, rail_facts
from aid.review.status import Assistant, Launcher, Mailbox
from aid.settings import Settings
from aid.tests.conftest import SETTINGS, deps
from aid.tests.helpers import ANDERS_LAYOUT, EXPORT_COLUMNS
from aid.tests.test_settings_tab import CLIENT_ID, TENANT_ID, tab

TABS = ("regels", "leveranciers", "koppelingen", "lezen", "exact", "extras", "assistent")
NOW = datetime(2026, 12, 3, 10, 0)


def marks(**given) -> dict:
    values = {"mailbox": "connected", "exact_set": 3, "exact_total": 3, "assistant": "running"} | given
    return rail.rail_marks(**values)


def words(found: dict, language: str = "nl") -> dict:
    return {key: rail.mark_word(mark, STRINGS[language]) for key, mark in found.items()}


# --- the state words ---

@pytest.mark.parametrize("state, tone, dutch, english", [
    ("connected", "done", "Gekoppeld", "Linked"),
    ("not_connected", "attention", "Nog niet verbonden", "Not connected yet"),
    ("lapsed", "problem", "Aanmelding verlopen", "Sign-in lapsed"),
    ("signed_out", "problem", "Niet aangemeld", "Not signed in"),
    ("store", "problem", "Aanmelden lukt niet", "Sign-in fails"),
    ("not_read", "problem", "Niet gelezen", "Not read"),
    ("orders_not_read", "problem", "Map niet gelezen", "Folder not read"),
    ("no_mailbox", "info", "Bewaakte map", "Watched folder"),
    ("unknown", "info", "Onbekend", "Unknown"),
])
def test_marks_for_each_mailbox_state(state, tone, dutch, english):
    """Under "Postvak" the state of the work mailbox: linked, not connected yet, its sign-in lapsed, a folder chosen while nobody is
    signed in, a store of the sign-in that this PC refuses, a mailbox or its folder of purchase orders that cannot be read though somebody
    is signed in, or no mailbox at all, in which case the assistant works from the watched folder; a state that cannot be read says so."""
    found = marks(mailbox=state)
    assert list(found) == ["koppelingen", "lezen", "exact", "assistent"] and state in rail.MAILBOX_STATES
    assert found["koppelingen"].tone == tone
    assert words(found)["koppelingen"] == dutch and words(found, "en")["koppelingen"] == english


def test_the_questions_that_did_not_go_out_stand_under_the_mailbox_but_never_hide_a_problem_of_it():
    """A question to a supplier that was not sent waits for the buyer, so it takes the place of a state in which all is well or that
    needs nothing; a mailbox that fails comes first, because then no question can go out."""
    for state in ("connected", "not_connected", "no_mailbox", "unknown"):
        assert marks(mailbox=state, unsent=6)["koppelingen"] == rail.RailMark("attention", "rail_state:unsent", (("n", 6),)), state
    assert words(marks(unsent=6))["koppelingen"] == "6 vragen niet verstuurd"
    assert words(marks(unsent=6), "en")["koppelingen"] == "6 questions not sent"
    assert (words(marks(unsent=1))["koppelingen"], words(marks(unsent=1), "en")["koppelingen"]) == (
        "1 vraag niet verstuurd", "1 question not sent")
    for state in ("lapsed", "signed_out", "store", "not_read", "orders_not_read"):
        assert marks(mailbox=state, unsent=6)["koppelingen"] == marks(mailbox=state)["koppelingen"], state


@pytest.mark.parametrize("reader, reading, tone, dutch, english", [
    ("parser", "works", "info", "Zonder AI", "Without AI"),
    ("llm", "works", "info", "Copilot", "Copilot"),
    ("azure_openai", "works", "info", "Azure OpenAI", "Azure OpenAI"),
    ("foundry", "works", "info", "Foundry", "Foundry"),
    ("llm", "down", "problem", "Copilot werkt niet", "Copilot does not work"),
    ("foundry", "down", "problem", "Foundry werkt niet", "Foundry does not work"),
    ("llm", "refused", "attention", "Copilot weigert", "Copilot refuses"),
    ("azure_openai", "no_key", "problem", "Sleutel ontbreekt", "Key missing"),
])
def test_marks_for_each_way_of_reading(reader, reading, tone, dutch, english):
    """Under "Documenten lezen" the way in use while it works, a quiet word, else what is wrong with it."""
    found = marks(reader=reader, reading=reading)
    assert (found["lezen"].tone, words(found)["lezen"], words(found, "en")["lezen"]) == (tone, dutch, english)


def test_an_unknown_reader_or_state_of_it_is_refused():
    for wrong in ({"reader": "other"}, {"reading": "slow"}):
        with pytest.raises(ValueError):
            marks(**wrong)


def test_the_names_of_the_services_are_those_of_the_four_ways():
    """rail.py names a service in a sentence without the page's texts; the four ways of "Documenten lezen" name it by theirs."""
    for reader, name in rail.SERVICE_NAMES.items():
        assert {STRINGS[code][f"readview:name:{reader}"] for code in ("nl", "en")} == {name}


def test_marks_for_exact_none_some_all_set():
    """Under "Koppeling met Exact" what is still to do of its three parts: nothing ("Ingesteld"), some ("Nog 2 in te stellen") or
    everything ("Nog niet ingesteld")."""
    assert (marks(exact_set=3)["exact"].tone, words(marks(exact_set=3))["exact"]) == ("done", "Ingesteld")
    assert (marks(exact_set=1)["exact"].tone, words(marks(exact_set=1))["exact"]) == ("attention", "Nog 2 in te stellen")
    assert words(marks(exact_set=2), "en")["exact"] == "1 still to set up"
    assert (marks(exact_set=0)["exact"].tone, words(marks(exact_set=0))["exact"]) == ("attention", "Nog niet ingesteld")
    assert words(marks(exact_set=0), "en")["exact"] == "Not set yet"
    for wrong in (-1, 4):
        with pytest.raises(ValueError):
            marks(exact_set=wrong)


def test_marks_for_the_assistant():
    """Under "Stand van de assistent" the state that stands at the foot of the bar, in the same word and the same tone."""
    assert (marks(assistant="running")["assistent"].tone, words(marks(assistant="running"))["assistent"]) == ("done", "Loopt")
    assert (marks(assistant="stopped")["assistent"].tone, words(marks(assistant="stopped"))["assistent"]) == ("problem", "Staat stil")
    assert (marks(assistant="unknown")["assistent"].tone, words(marks(assistant="unknown"), "en")["assistent"]) == ("info", "State unknown")
    for state, tone in layout.BAR_TONES.items():
        found = marks(assistant=state)
        assert (found["assistent"].tone, words(found)["assistent"], words(found, "en")["assistent"]) == (
            tone, STRINGS["nl"][f"bar_state:{state}"], STRINGS["en"][f"bar_state:{state}"]), state
    with pytest.raises(ValueError):
        marks(assistant="asleep")
    with pytest.raises(ValueError):
        marks(mailbox="maybe")


def test_every_mark_is_a_tone_of_a_status_row_with_a_word_in_both_languages():
    """A state is never told by colour alone: each mark has a word in both languages, and a tone of the status rows of
    aid/review/rows.py, whose icon the list draws beside the word while the tone is loud."""
    from aid.review.rows import ICONS, ROW_TONES
    assert set(rail.LOUD) <= set(ICONS)
    found = [mark for mailbox in rail.MAILBOX_STATES for assistant in rail.ASSISTANT_STATES for exact_set in range(4) for unsent in (0, 1, 7)
             for mark in marks(mailbox=mailbox, assistant=assistant, exact_set=exact_set, unsent=unsent).values()]
    found += [marks(reader=reader, reading=reading)["lezen"] for reader in ("parser", *rail.SERVICE_NAMES) for reading in rail.READING_STATES]
    for mark in set(found):
        assert mark.tone in ROW_TONES and mark.word.startswith(("rail_state:", "bar_state:", "readview:name:")), mark
        for language in ("nl", "en"):
            word = rail.mark_word(mark, STRINGS[language])
            assert word and "{" not in word, mark


def test_the_rail_words_exist_in_both_languages():
    keys = [f"rail_state:{name}" for name in ("connected", "not_connected", "lapsed", "signed_out", "watched_folder", "unsent_one", "unsent",
                                              "reading_down", "no_key", "set", "to_set", "not_set", "not_read", "orders_not_read", "unknown")]
    keys += [f"rail_group:{name}" for name in ("daily", "setup", "state")] + ["test_mode_chip"]
    for key in keys:
        assert STRINGS["nl"][key] and STRINGS["en"][key] and STRINGS["nl"][key] != STRINGS["en"][key], key
    assert (STRINGS["nl"]["test_mode_chip"], STRINGS["en"]["test_mode_chip"]) == ("Proefstand aan", "Test mode on")
    assert [STRINGS["nl"][f"rail_group:{name}"] for name in ("daily", "setup", "state")] == ["Dagelijks", "Inrichting", "Stand"]


# --- the style element ---

def test_rail_css_names_each_tab_id_and_escapes_words():
    """The style element addresses each section by the id of its tab, and every word in it is a string of CSS: a quote, a backslash,
    a line break or a < in a word cannot end the string or the element."""
    css = rail.rail_css(marks(extras_on=3), 22)
    for tab_id in TABS:
        assert f'#settings-sections [role="tab"][data-tab-id="{tab_id}"]' in css, tab_id
    assert '--ia-rail-count: "22";' in css and '--ia-rail-state: "Gekoppeld";' in css and '--ia-rail-state: "Loopt";' in css
    nasty = {"nl": STRINGS["nl"] | {"rail_state:connected": 'a"b\\c\nd</style><script>', "rail_group:daily": "}{x"}}
    css = rail.rail_css(marks(), 22, nasty)
    assert '--ia-rail-state: "a\\"b\\\\c\\a d\\3c /style\\3e \\3c script\\3e ";' in css
    assert "</style" not in css and "<script" not in css and '--ia-rail-group: "}{x" / ""' not in css
    assert css.count("{") == css.count("}") and rail.css_string("}{x") == '"\\7d \\7b x"'
    style = rail.rail_style(marks(), 22, nasty)
    assert style.startswith("<style>") and style.endswith("</style>") and style.count("</style>") == 1


def test_rail_css_has_the_three_group_headings_in_both_languages():
    """The three groups of the list: "Dagelijks" above "Uw regels", "Inrichting" above "Postvak" and "Stand" above "Stand van de
    assistent", and the title of the list, the name of the tab, above them; as generated content without a name for a screen reader
    ('/ ""'), so that a tab's name stays its label with its state word. One style element holds both languages: the rules of Dutch, and
    after them those of English under the root that says it is in English, so that the words change with the page at once."""
    css = rail.rail_css(marks(), 3)
    for language, root in (("nl", ""), ("en", ':root[lang="en"] ')):
        strings = STRINGS[language]
        for tab_id, group in (("regels", "daily"), ("koppelingen", "setup"), ("assistent", "state")):
            rules = re.findall(rf'^{re.escape(root)}#settings-sections \[role="tab"\]\[data-tab-id="{tab_id}"\] \{{([^}}]*)\}}', css, re.M)
            assert any(f'--ia-rail-group: {rail.css_string(strings[f"rail_group:{group}"])};' in rule for rule in rules), (language, tab_id)
        assert f'{root}{rail.LIST} {{ --ia-rail-title: {rail.css_string(strings["settings_tab"])}; }}' in css.splitlines()
    assert "Dagelijks" in css and "Daily" in css and css.index("Dagelijks") < css.index("Daily")
    assert "Daily" not in rail.rail_css(marks(), 3, {"nl": STRINGS["nl"]})


def test_rail_css_marks_only_what_waits_or_is_wrong_and_names_no_address():
    """A section that waits for the buyer or where something is wrong has the icon of its tone before its word, both in the colour of
    that tone, drawn through one mask; a section where all is well has its word alone, so that the list is quiet. The icons are inline:
    the only address in the element is the name of the SVG namespace, which a browser does not ask for."""
    from aid.tests.css_rules import rule
    css = rail.rail_css(marks(mailbox="lapsed", exact_set=1, assistant="running", reader="llm"), 4)
    for tab_id, tone in (("koppelingen", "problem"), ("exact", "attention")):
        first = rule(css, rail.SECTION.format(tab_id=tab_id))
        assert first["--ia-rail-tone"] == f"var(--ia-{tone})" and first["--ia-rail-weight"] == "600" and first["--ia-rail-pad"] == "21px"
        assert first["--ia-rail-mask"].startswith('url("data:image/svg+xml,') and "linear-gradient(currentColor" in first["--ia-rail-dot"]
    for tab_id in ("lezen", "assistent"):
        assert set(rule(css, rail.SECTION.format(tab_id=tab_id))) <= {"--ia-rail-state", "--ia-rail-group"}, tab_id
    assert css.count("--ia-rail-mask") == css.count("http") == css.count("http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg") == 2
    assert "#" not in css.replace("#settings-sections", "") and "url(http" not in css
    quiet = rail.rail_css(marks(), 4)
    assert "--ia-rail-mask" not in quiet and "--ia-rail-tone" not in quiet


def test_rail_needs_no_page_library():
    found = subprocess.run([sys.executable, "-B", "-c", "import sys, aid.review.rail; print('gradio' in sys.modules)"],
                           capture_output=True, text=True, check=True)
    assert found.stdout.strip() == "False"


def test_the_chip_says_the_test_mode_with_icon_and_word():
    for language in ("nl", "en"):
        chip = rail.chip_html(STRINGS[language])
        words = STRINGS[language]["test_mode_chip"]               # also the name of the chip, for the width where only its icon shows
        assert chip.startswith(f'<span class="ia-chip tone-attention" role="img" aria-label="{words}" title="{words}">') and f">{words}</span>" in chip
        assert '<svg class="ia-icon ia-icon-attention"' in chip and "http" not in chip


# --- the facts behind the words ---

def assistant(mailbox: str = "read", lapsed: datetime | None = None, late: bool = False, stopped: bool = False,
              given_up: bool = False) -> Assistant:
    return Assistant(last_pass=NOW, late=late, launcher=Launcher(True, NOW, 1, given_up), stopped=stopped,
                     mailbox=Mailbox(mailbox, NOW, NOW, 0, lapsed), reader="parser", copilot=None, refused=0, store_refused=False)


def made(**values) -> Settings:
    return SETTINGS.model_copy(update={"po_layout": None, "export_columns": {}, "article_columns": {}, "test_mode": False} | values)


def test_rail_facts_read_the_state_the_page_shows():
    """The facts of the rail come from what the page shows today: the state of the mailbox of aid/review/status.py, the three parts of "Koppeling met Exact" (the PO layout, the export columns and the article columns), the
    state of the assistant (a pass of the runner that is not late, no STOP file and a launcher that has not given up), the number of
    suppliers and the test mode."""
    settings = made(supplier_lead_times={"S01": 10, "S02": 5}, supplier_emails={"S03": "s03@example.com"}, review_suppliers=[],
                    messages_off_suppliers=[])
    assert rail_facts(settings, assistant()) == {"mailbox": "connected", "exact_set": 0, "exact_total": 3, "assistant": "running",
                                                 "supplier_count": 3, "test_mode": False}
    assert rail_facts(settings, assistant("unread"))["mailbox"] == "connected"
    assert rail_facts(settings, assistant("pending"))["mailbox"] == "not_connected"
    assert rail_facts(settings, assistant("off"))["mailbox"] == "no_mailbox"
    assert rail_facts(settings, assistant("read", lapsed=NOW))["mailbox"] == "lapsed"
    # a mailbox that cannot be read is not "Gekoppeld" while the foot of the bar says that it is not read, nor is one of which the folder
    # with purchase orders cannot be read; a sign-in that lapsed says more than the error it causes
    fails = aid_status.MailboxError(NOW, "missing", "404")
    failing, orders = assistant("read"), assistant("read")
    failing = failing._replace(mailbox=failing.mailbox._replace(error=fails))
    orders = orders._replace(mailbox=orders.mailbox._replace(orders=fails, folder="Inkooporders"))
    assert (rail_facts(settings, failing)["mailbox"], rail_facts(settings, failing)["assistant"]) == ("not_read", "mailbox")
    assert (rail_facts(settings, orders)["mailbox"], rail_facts(settings, orders)["assistant"]) == ("orders_not_read", "orders")
    assert rail_facts(settings, failing._replace(mailbox=failing.mailbox._replace(lapsed=NOW)))["mailbox"] == "lapsed"
    for stopped in ({"late": True}, {"stopped": True}, {"given_up": True}):
        assert rail_facts(settings, assistant(**stopped))["assistant"] == "stopped", stopped
    # an assistant that has not made a pass yet is "Staat stil", in the tone of a problem, as the strip of "Beoordelen" counts it
    # among its problems (no_pass_ever of aid/review/status.py)
    assert rail_facts(settings, assistant(late=True)._replace(last_pass=None))["assistant"] == "stopped"
    # an assistant that runs but cannot sign in or read says that, as the foot of the bar does, and one that stands still that first
    down = aid_status.Copilot(NOW, "sign_in", None, 0)
    for wrong, state in (({"store_refused": True}, "sign_in"), ({"reader": "llm", "copilot": down}, "reading"), ({"reader": "llm", "refused": 2}, "refused")):
        assert rail_facts(settings, assistant()._replace(**wrong))["assistant"] == state, wrong
        assert rail_facts(settings, assistant()._replace(late=True, **wrong))["assistant"] == "stopped", wrong
    assert rail_facts(settings, assistant("read", lapsed=NOW))["assistant"] == "sign_in"
    unknown = rail_facts(settings, None)
    assert (unknown["mailbox"], unknown["assistant"]) == ("unknown", "unknown")
    # while the settings file cannot be read nothing says that all is well, and a problem that is known comes first
    assert rail_facts(settings, assistant(), unread=True)["assistant"] == "unknown"
    assert rail_facts(settings, assistant(stopped=True), unread=True)["assistant"] == "stopped"
    full = made(po_layout=ANDERS_LAYOUT, export_columns=EXPORT_COLUMNS, article_columns={"item_code": "Artikel", "price": "Prijs"},
                    test_mode=True)
    assert (rail_facts(full, assistant())["exact_set"], rail_facts(full, assistant())["test_mode"]) == (3, True)
    assert rail_facts(made(export_columns=EXPORT_COLUMNS), assistant())["exact_set"] == 1


# --- the page ---

def handler(page, name: str):
    """The first function of that name bound on the page (rail_filled is bound once with its triggers and once after each save)."""
    return fns_named(page, name)[0].fn


def fns_named(page, name: str) -> list:
    return [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]


def blocks_with(page, elem_id: str) -> list:
    return [block for block in page.blocks.values() if getattr(block, "elem_id", None) == elem_id]


def test_the_rail_style_is_filled_on_load_select_language_and_timer(tmp_path, madeup_out):
    """One new handler, rail_filled, fills the hidden style element of the head (settings-rail-style) and the chip of the test mode
    (test-mode-chip): when the page loads, when the settings tab is chosen, at the language switch (without the queue, as the other
    relabels) and at the page's timer, and after each save of the mailbox, of a part of Exact and of the test mode's switch, and
    after a supplier is saved or removed (the count beside "Leveranciers"), and after the last working settings file is put back. It takes the language only."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out)
    nl = STRINGS["nl"]
    [style] = blocks_with(page, "settings-rail-style")
    [chip] = blocks_with(page, "test-mode-chip")
    [head] = blocks_with(page, "page-head")
    assert isinstance(style, gr.HTML) and isinstance(chip, gr.HTML) and style.parent is head and chip.parent is head
    assert style.visible == "hidden" and chip.visible is False
    language = fns_named(page, "review_texts")[0].inputs[0]
    [settings_tab] = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == nl["settings_tab"]]
    [timer] = [block for block in page.blocks.values() if isinstance(block, gr.Timer)]
    filled = fns_named(page, "rail_filled")
    [first] = [f for f in filled if f.targets != [(None, "then")]]
    assert sorted(first.targets, key=str) == sorted([(page._id, "load"), (settings_tab._id, "select"), (language._id, "change"),
                                                    (timer._id, "tick")], key=str)
    for f in filled:
        assert f.inputs == [language] and f.outputs == [style, chip] and f.queue is False and f.show_progress == "hidden"
    after = {getattr(page.fns[f.trigger_after].fn, "__name__", "") for f in filled if f.targets == [(None, "then")]}
    after -= {"extra_number_saved", "extra_lines_saved", "extra_sub_saved"}        # rows of settings that the class gets at the merge
    assert after == {"save_settings", "sign_in_browser", "sign_in_code", "sign_out", "exact_saved", "exact_numbers_saved", "export_saved",
                     "articles_saved", "test_mode_saved", "save_supplier", "remove_supplier", "extra_tick_saved", "extras_holidays_saved", "help_contact_saved",
                     "advised_pressed", "advised_put_back", "restore_pressed",
                     # what changes the words of "Postvak" and "Documenten lezen" besides
                     "mail_ids_saved", "sending_saved", "mailbox_unlinked", "read_ids_saved", "sign_in_copilot", "sign_in_copilot_code",
                     "read_signed_out", "reader_shown", "save_azure_openai", "remove_azure_openai_key", "save_foundry", "remove_foundry_key"}


def test_rail_filled_gives_the_style_and_the_chip(tmp_path, madeup_out):
    """The handler reads the settings file and the files of the assistant, as the page does: the count of the suppliers, the state
    words in both languages and the chip, in the page's language, while the test mode is on."""
    path, page, _ = tab(tmp_path, madeup_out, supplier_lead_times={"S01": 10, "S02": 4}, test_mode=True)
    style, chip = handler(page, "rail_filled")("nl")
    assert style.startswith("<style>") and '--ia-rail-count: "2";' in style
    for word in ("Bewaakte map", "Zonder AI", "Nog niet ingesteld", "Dagelijks", "Watched folder", "Without AI", "Not set yet", "Daily"):
        assert f'"{word}"' in style, word
    assert chip["visible"] is True and "Proefstand aan" in chip["value"]
    again, chip = handler(page, "rail_filled")("en")
    assert again == style and "Test mode on" in chip["value"]
    path.write_text(path.read_text(encoding="utf-8").replace('"test_mode": true', '"test_mode": false'), encoding="utf-8")
    assert handler(page, "rail_filled")("nl")[1]["visible"] is False


PAGE_CLOCK = datetime(2026, 11, 12, 9, 0)          # the time of deps(), in the local time of the tests


def state_shown(style: str, language: str = "nl") -> str:
    """The word under "Stand van de assistent" in the style element of the list."""
    root = ':root[lang="en"] ' if language == "en" else ""
    [word] = re.findall(rf'^{re.escape(root + rail.SECTION.format(tab_id="assistent"))} .*--ia-rail-state: "([^"]*)"', style, re.M)
    return word


@pytest.mark.parametrize("notes, values, stopped, state", [
    ({}, {}, False, "running"),
    ({}, {}, True, "stopped"),
    ({"mailbox_lapsed": {"since": "2026-11-12T08:40:00"}}, {"ms_tenant_id": TENANT_ID, "ms_client_id": CLIENT_ID, "mail_folder": "F1"}, False, "sign_in"),
    ({"copilot": {"since": "2026-11-12T08:15:00", "error": "Copilot refused: 400 BadRequest", "waiting": 1}}, {"reader": "llm"}, False, "reading"),
    ({"copilot_cases": {"250109_20261112T083000": {"refused": 1}}}, {"reader": "llm"}, False, "refused"),
])
def test_the_list_and_the_foot_of_the_bar_never_tell_two_things(tmp_path, madeup_out, notes, values, stopped, state):
    """The word under "Stand van de assistent" is the one at the foot of the bar, whatever is wrong: both come from the most urgent of
    the problems of aid/review/status.py. While the settings file has a slip nothing in the list says that all is well: the slip is a
    problem of its own, which only a stopped assistant and a lapsed sign-in go before."""
    path, page, _ = tab(tmp_path, madeup_out, **values)
    (tmp_path / "cases").mkdir(exist_ok=True)
    held = tmp_path / "cases" / aid_status.STATE_FILE
    held.write_text(json.dumps(notes), encoding="utf-8")
    os.utime(held, ((PAGE_CLOCK - timedelta(minutes=1)).timestamp(),) * 2)
    if stopped:
        (path.parent / aid_status.STOP_FILE).write_text("", encoding="utf-8")
    style = handler(page, "rail_filled")("nl")[0]
    assert handler(page, "bar_filled")() == layout.bar_foot_html(state, False)
    assert (state_shown(style), state_shown(style, "en")) == (STRINGS["nl"][f"bar_state:{state}"], STRINGS["en"][f"bar_state:{state}"])
    path.write_text("{ no json", encoding="utf-8")
    unread = state if state in ("stopped", "sign_in") else "settings"
    assert state_shown(handler(page, "rail_filled")("nl")[0]) == STRINGS["nl"][f"bar_state:{unread}"]


def test_the_chip_shows_only_in_the_test_mode(tmp_path, madeup_out):
    """The chip "Proefstand aan" stands in the head on every tab while the test mode is on, and is hidden otherwise; a settings file
    that cannot be read leaves the chip and the rail as the settings in use say, without an error."""
    path, page, _ = tab(tmp_path, madeup_out)
    assert handler(page, "rail_filled")("nl")[1]["visible"] is False
    path.write_text("{ no json", encoding="utf-8")
    style, chip = handler(page, "rail_filled")("nl")
    assert style.startswith("<style>") and chip["visible"] is False


def test_the_seven_inner_tabs_stay_in_order_with_their_ids(tmp_path, madeup_out):
    """The rail is the settings' own gr.Tabs, drawn as a column: the seven sections keep their ids and order, the tab opens on
    "Uw regels", and the list wraps where it has no room rather than moving sections into the page library's menu."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out)
    [sections] = [block for block in page.blocks.values() if isinstance(block, gr.Tabs) and block.elem_id == "settings-sections"]
    assert [child.id for child in sections.children] == list(TABS) == list(rail.SECTIONS) and sections.selected == "regels"
    assert sections.overflow_behavior == "wrap"


def test_the_tab_without_settings_file_still_shows_its_line(tmp_path, madeup_out):
    """On a public link and without a settings file the tab shows its one line as today: the head still holds the empty style
    element and the hidden chip, and nothing fills them."""
    gr = import_gradio()
    shared = tab(tmp_path / "share", madeup_out, share=True)[1]
    without = build_app(deps(tmp_path / "nofile", madeup_out))
    for other in (shared, without):
        [settings] = [block for block in other.blocks.values() if isinstance(block, gr.Tab) and block.label == STRINGS["nl"]["settings_tab"]]
        assert [type(child).__name__ for child in settings.children] == ["Markdown"]
        assert fns_named(other, "rail_filled") == []
        [style] = blocks_with(other, "settings-rail-style")
        [chip] = blocks_with(other, "test-mode-chip")
        assert style.value == "" and chip.visible is False


# --- the style rules and the keyboard ---

def test_rail_css_is_written_in_style_variables_under_the_bans():
    """The rules of the bar and the rail name colours, corners and shadows only as --ia-* variables, so that a look restyles them;
    they hold no hex colour, no !important, no overflow: hidden, no clip-path, no prefers-color-scheme and no address."""
    css = look.RAIL_CSS
    assert css.strip() and css in look.PAGE_CSS
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", re.sub(r"#[a-z][\w-]*", "", css))
    for banned in ("!important", "overflow: hidden", "clip-path", "prefers-color-scheme", "http", "url(", "rgb(", "rgba("):
        assert banned not in css, banned
    assert "content: var(--ia-rail-group) / \"\"" in css and "content: var(--ia-rail-state)" in css
    for selector in re.findall(r"^([^{}@/\n][^{}\n]*)\{", css, re.M):
        for part in selector.split(","):
            assert re.match(r"\s*#settings-sections", part), part


def test_the_rows_of_the_rail_have_the_form_of_every_list():
    """The sections of the settings stand in the list at the left, which the skeleton lays out (aid/review/layout.py). A row there and a
    row of any other list (ia-item) have the same form: the full width, 14 px type, the same room at the sides, and the chosen one on
    the ground of a chosen row with a mark of 3 px at its left edge."""
    from aid.review import layout
    from aid.tests.css_rules import rule
    listed = '#settings-sections > .tab-wrapper > [role="tablist"] > [role="tab"]'
    mine, other = rule(look.RAIL_CSS, listed), rule(layout.PARTS_CSS, ".ia-item")
    for name in ("width", "margin", "font-size", "line-height", "border-radius"):
        assert mine[name] == other[name], name
    assert mine["padding"] == "7px calc(20px - var(--ia-tab-in, 0px))" and other["padding"] == "4px calc(20px - var(--ia-tab-in, 0px))"
    assert mine["font-weight"] == rule(layout.PARTS_CSS, ".ia-item-a > span:first-child")["font-weight"] == "600"
    chosen = rule(look.RAIL_CSS, f'{listed}[aria-selected="true"]')["background"]
    assert chosen == rule(layout.PARTS_CSS, '.ia-item[aria-current="true"]')["background"]


def test_page_js_gives_each_tab_list_one_tab_stop_and_arrow_keys():
    """The page library's tabs have no keyboard of their own: each tab is a stop of the Tab key and the arrows do nothing. The load
    script gives the page tabs and the rail one stop each (the chosen tab), moves the focus with the arrows, Home and End, opens a
    tab with Enter or space only (so that an arrow never runs a section's select), and names the rail as a vertical list."""
    js = look.PAGE_JS
    for part in ("ArrowDown", "ArrowUp", "ArrowLeft", "ArrowRight", "Home", "End", "aria-orientation", "vertical", "tabIndex",
                 "#settings-sections > .tab-wrapper > [role=\"tablist\"]", ".page-tabs > .tab-wrapper > [role=\"tablist\"]"):
        assert part in js, part
    assert "__RAIL__" not in js and '"Instellingen"' in js and '"Settings"' in js and "http" not in js


def test_page_js_names_the_orientation_each_tab_list_is_drawn_in():
    """Under 1100 px the rail is drawn as a row of tabs above the content, so its aria-orientation follows the direction in which
    the list is drawn (a column is vertical, a row horizontal), read again when the window changes size."""
    js = look.PAGE_JS
    assert "getComputedStyle(list).flexDirection" in js and "addEventListener('resize', tablists)" in js
    assert "'horizontal'], " not in js and "'vertical']]" not in js


def narrow_block(css: str, condition: str) -> str:
    """The body of the @media rule of a style sheet with that condition."""
    start = css.index(f"@media {condition} {{")
    return css[start:css.index("\n}\n", start)]


def test_at_200_percent_the_rail_takes_one_row():
    """At 200 percent zoom of a window of 1366 px (a window of 683 by 384 CSS px) the rail as a box of two rows of tabs pushed the
    content off the first screen of a settings section. Below 1100 px the rail is one row of tabs above the content that scrolls
    sideways when it has no room, in a box of little padding; the bar at the left stays (aid/tests/test_layout.py)."""
    narrow = narrow_block(look.RAIL_CSS, "(max-width: 1099.98px)")
    assert "#settings-sections > .tab-wrapper { padding: 4px; }" in narrow
    assert '#settings-sections > .tab-wrapper > [role="tablist"] { flex-direction: row; flex-wrap: nowrap; }' in narrow
    tab = re.search(r'#settings-sections > \.tab-wrapper > \[role="tablist"\] > \[role="tab"\] \{([^}]*)\}', narrow)[1]
    assert "flex: none;" in tab and "white-space: nowrap;" in tab and "padding: 6px 12px;" in tab
    assert "flex-wrap: wrap" not in narrow


# --- a section opens at its top ---

def in_a_browser(tmp_path, content: str, script: str, steps: str):
    """What `steps` (statements of a browser test that fill `seen`) give on a page of `content` on which `script` ran; skipped where
    there is no browser tooling."""
    if shutil.which("node") is None or not Path("/opt/node-tools/node_modules/playwright").is_dir():
        pytest.skip("no browser tooling here")
    file = tmp_path / "steps.js"
    file.write_text("""const { chromium } = require('/opt/node-tools/node_modules/playwright');
(async () => {
  const browser = await chromium.launch(); const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });
  const seen = [];
  await page.setContent(%s); await page.evaluate(%s);
  %s
  console.log(JSON.stringify(seen)); await browser.close();
})();
""" % (json.dumps(content), json.dumps(script), steps), encoding="utf-8")
    done = subprocess.run(["node", str(file)], capture_output=True, text=True, timeout=90)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def test_another_section_of_the_settings_opens_at_its_top(tmp_path):
    """Far down in a long section the rail stays in view; a press on another section brings the page back to the top of the settings, so
    that the new section is read from its first line. A press on the section that is open, and a press while the top is in view, move
    nothing."""
    assert rail.SECTION_TOP_JS in look.PAGE_JS
    content = ("<style>body { margin: 0 }</style><div style='height: 60px'></div><div id='settings-sections'><div class='tab-wrapper' style='position: sticky; top: 16px'><div role='tablist'>"
               "<button role='tab' aria-selected='true' id='one'>Uw regels</button><button role='tab' aria-selected='false' id='two'>Extra functies</button>"
               "</div></div><div style='height: 4000px'></div></div>")
    steps = """const at = () => page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done(Math.round(scrollY))))));
  await page.evaluate(() => scrollTo(0, 1500)); await page.click('#one'); seen.push(await at());
  await page.click('#two'); seen.push(await at());
  await page.evaluate(() => scrollTo(0, 20)); await page.click('#two'); seen.push(await at());"""
    assert in_a_browser(tmp_path, content, rail.SECTION_TOP_JS, steps) == [1500, 60, 20]


def test_the_open_section_stays_in_view_in_the_strip_of_a_window_that_becomes_small(tmp_path):
    """Below 1100 px the sections stand in a strip that scrolls sideways. After a zoom to 200 % with "Extra functies" open the strip began at "Uw
    regels" and the open section was out of view. The strip follows, as that of the cases does, and the page itself keeps its place."""
    names = "".join(f"<button role='tab' aria-selected='{str(n == 5).lower()}' style='flex: none; width: 150px'>{n}</button>" for n in range(7))
    content = ("<style>body { margin: 0 }</style><div style='height: 60px'></div><div id='settings-sections'><div class='tab-wrapper' style='overflow-x: auto'>"
               f"<div role='tablist' style='display: flex'>{names}</div></div><div style='height: 4000px'></div></div>")
    steps = """const at = () => page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => {
    const [one, strip] = ['[aria-selected="true"]', '.tab-wrapper'].map((which) => document.querySelector(which).getBoundingClientRect());
    done([one.left >= strip.left && one.right <= strip.right, document.querySelector('.tab-wrapper').scrollLeft, scrollY]); }))));
  await page.setViewportSize({ width: 1200, height: 700 }); seen.push(await at());
  await page.evaluate(() => scrollTo(0, 500)); await page.setViewportSize({ width: 600, height: 350 }); seen.push(await at());"""
    assert in_a_browser(tmp_path, content, rail.SECTION_TOP_JS, steps) == [[True, 0, 0], [True, 300, 500]]


def test_the_two_buttons_of_the_state_section_stay_on_one_line():
    """"Hulpbestand maken" and "Zelftest starten" are as wide as their words, in the column of their own of their row."""
    [button] = re.findall(r"^\.ia-btn \{([^}]*)\}", layout.LAYOUT_CSS, re.M)
    assert "white-space: nowrap" in button and "width:" not in button
    [row] = re.findall(r"^#settings-sections #assistant-help \.ia-help-row \{([^}]*)\}", look.PAGE_CSS, re.M)
    assert "grid-template-columns: 24px minmax(0, 1fr) auto" in row
