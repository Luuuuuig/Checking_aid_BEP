"""Tests of the section "Extra functies" without the page (aid/review/extras.py): the table of its rows held against the class
Settings, what each row needs and whether that is there, what a tick refuses, the Dutch public holidays, and the texts of every row in
both languages."""
import json
import re
from datetime import date
from html import escape as html_text

import pytest

from aid.review import contact, extras
from aid.review.i18n import STRINGS
from aid.settings import Settings
from aid.tests.conftest import SETTINGS

NINE = ("scan_reading", "pack_size_conversion", "combined_lines", "proven_by_amounts", "follow_up_messages", "templates_after_service_failure",
        "reread_missing_lines", "body_as_confirmation", "stuck_files_to_review")
ADVISED = ("review_shortcuts", "hand_helpers", "linked_confirmations", "several_orders_to_buyer", "standard_charges",
           "stuck_files_to_review", "desktop_alerts", "safety_mode", "confirmation_notes", "scan_reading")
WHOLE = ("scan_reading", "body_as_confirmation", "reread_missing_lines", "templates_after_service_failure", "several_orders_to_buyer",
         "stuck_files_to_review", "parallel_readings", "confirmation_notes", "pack_size_conversion", "combined_lines", "proven_by_amounts", "standard_charges",
         "linked_confirmations", "review_shortcuts", "safety_mode", "follow_up_messages", "ai_messages", "non_working_days",
         "hand_helpers", "keep_pricelist_copy", "desktop_alerts")
FOUND = extras.Facts(ocr=True, layouts=3, windows=True)
NO_OCR = FOUND._replace(ocr=False)


def settings(**values) -> Settings:
    return Settings.model_validate(SETTINGS.model_dump() | values)


def row(name: str) -> extras.Extra:
    return next(extra for extra in extras.EXTRAS if extra.setting == name)


def test_the_table_holds_the_twenty_one_rows_under_six_headings_in_the_order_of_the_task():
    assert tuple(extra.setting for extra in extras.EXTRAS) == WHOLE
    assert extras.GROUPS == ("read", "compare", "decide", "messages", "exact", "warn")
    assert [extra.group for extra in extras.EXTRAS] == ["read"] * 8 + ["compare"] * 5 + ["decide"] * 2 + ["messages"] * 3 + ["exact"] * 2 + ["warn"]
    assert {extra.kind for extra in extras.EXTRAS} == {"tick", "number", "lines"}
    assert row("parallel_readings").kind == "number" and row("non_working_days").kind == "lines"
    assert row("standard_charges").under == ("standard_charge_words", "standard_charge_max")


def test_the_nine_settings_that_exist_are_in_the_table_and_only_scans_are_read_by_default():
    fields = Settings.model_fields
    for name in NINE:
        assert name in fields and row(name).kind == "tick" and fields[name].default is (name == "scan_reading")
        assert name in [extra.setting for extra in extras.present(SETTINGS)]
    for extra in extras.present(SETTINGS):
        assert extra.setting in fields


def test_a_row_whose_setting_the_class_does_not_have_is_left_out():
    shown = [extra.setting for extra in extras.present(SETTINGS)]
    assert shown == [name for name in WHOLE if name in Settings.model_fields]
    assert "hand_helpers" not in Settings.model_fields or "hand_helpers" in shown


def test_every_default_of_a_row_is_off():
    for extra in extras.present(SETTINGS):
        assert extras.is_on(extra, SETTINGS) is False, extra.setting
    assert extras.count_on(SETTINGS) == 0


def test_the_count_follows_the_ticks_and_the_rail_word_says_it():
    on = settings(scan_reading=True, combined_lines=True, follow_up_messages=True)
    assert extras.count_on(on) == 3
    counted = {found: extras.count_on(settings(scan_reading=True), found) for found in (True, False)}
    assert counted == {True: 1, False: 0}                    # on in the settings, but this PC cannot read a scan: not counted as on
    assert extras.rail_word(0, STRINGS["nl"]) == "Alles uit" and extras.rail_word(3, STRINGS["nl"]) == "3 aan"
    assert extras.rail_word(0, STRINGS["en"]) == "All off" and extras.rail_word(3, STRINGS["en"]) == "3 on"


@pytest.mark.parametrize("language", ["nl", "en"])
def test_every_row_has_its_texts_in_both_languages(language):
    strings = STRINGS[language]
    for group in extras.GROUPS:
        assert strings[f"extra_group:{group}"]
    for extra in extras.EXTRAS:
        for part in ("label", "sentence", "help"):
            assert strings[f"extra:{extra.setting}:{part}"].strip(), (extra.setting, part)
        for state in extras.need_states(extra):
            assert strings[f"extra_need:{extra.setting}:{state}"].strip(), (extra.setting, state)
    for key in ("settings_section:extras", "extra_intro", "extra_needs", "extra_refused_unreadable", "extra_holidays_button",
                "extra_holidays_added", "extra_words_label", "extra_max_label", "rail_state:extras_off", "rail_state:extras_on"):
        assert strings[key].strip(), key


def test_the_labels_are_those_of_the_task():
    nl = STRINGS["nl"]
    assert nl["extra:review_shortcuts:label"] == "Sneller beslissen: één keuze voor alle punten, sneltoetsen, en de volgende zaak vanzelf openen"
    assert nl["extra:safety_mode:label"] == "Veilige stand: sluit een zaak alleen als elke waarde op de bevestiging is teruggevonden"
    assert nl["extra:standard_charges:label"] == "Vracht- en verpakkingskosten zonder vraag overnemen"
    assert nl["extra:linked_confirmations:label"] == "Een nieuwere bevestiging bij dezelfde order volgen"
    assert nl["extra:several_orders_to_buyer:label"] == "Een document met meer dan één order aan u voorleggen"
    assert nl["extra:parallel_readings:label"] == "Aantal documenten dat de assistent tegelijk leest"
    assert nl["extra:non_working_days:label"] == "Dagen die niet meetellen als werkdag"
    assert nl["extra:hand_helpers:label"] == "Hulp bij het invoeren in Exact: alles van één order bij elkaar"
    assert nl["extra:desktop_alerts:label"] == "Melding op het scherm als de assistent stilvalt"
    assert nl["extra:scan_reading:label"] == "Gescande documenten lezen"


@pytest.mark.parametrize("language", ["nl", "en"])
def test_a_text_that_sends_the_buyer_to_a_press_names_it_as_it_stands_on_the_page(language):
    """The presses of a handled change, the message of a case with the press of the AI service under it, and a function in the list of
    "Extra functies" have other words or another place than they had before the page was laid out anew."""
    strings = STRINGS[language]
    for key, names in {"effect_listed_entered": ("hand_tab", "enter_view:done", "enter_reopen", "enter_put_back"),
                       "extra:ai_messages:help": ("short:ask", "closing_message"),
                       "pricelist_scan_refused:off": ("settings_tab", "settings_section:extras", "extra:scan_reading:short")}.items():
        for name in names:
            assert strings[name] in strings[key], (key, name)


def test_the_sentences_are_short_and_the_texts_hold_no_dash_and_name_no_ai_tool():
    for language in ("nl", "en"):
        for key, text in STRINGS[language].items():
            if key.startswith(("extra:", "extra_", "rail_state:extras")):
                assert "\u2014" not in text and "\u2013" not in text, key
                if key.endswith(":sentence"):
                    assert len(text) <= 260, key


def test_scan_reading_needs_text_recognition_and_is_refused_without_it():
    need = extras.need(row("scan_reading"), settings(), NO_OCR)
    assert (need.state, need.refuses) == ("missing", True)
    ready = extras.need(row("scan_reading"), settings(), FOUND)
    assert (ready.state, ready.refuses) == ("ok", False)
    assert STRINGS["nl"]["extra_refuse:scan_reading"].startswith("Tekstherkenning ontbreekt op deze pc")
    assert "uw beheerder" in STRINGS["nl"]["extra_refuse:scan_reading"]
    assert "your administrator" in STRINGS["en"]["extra_refuse:scan_reading"]


def test_a_row_with_a_need_that_is_partly_there_may_be_ticked_and_says_what_is_missing():
    on = {"reader": "parser"}
    for name in ("reread_missing_lines", "templates_after_service_failure", "safety_mode", "parallel_readings"):
        found = extras.need(row(name), settings(**on), FOUND)
        assert (found.state, found.refuses) == ("partly", False), name
    assert extras.need(row("reread_missing_lines"), settings(reader="llm"), FOUND).state == "ok"
    assert extras.need(row("reread_missing_lines"), settings(reader="azure_openai"), FOUND).state == "partly"      # Copilot is the one that asks again
    assert extras.need(row("templates_after_service_failure"), settings(reader="llm"), FOUND).values == {"n": 3}
    assert extras.need(row("body_as_confirmation"), settings(), FOUND).state == "partly"
    assert extras.need(row("body_as_confirmation"), settings(mail_folder="AAMkADMadeUp="), FOUND).state == "ok"
    assert extras.need(row("desktop_alerts"), settings(), FOUND._replace(windows=False)).state == "partly"
    assert extras.need(row("desktop_alerts"), settings(), FOUND).state == "ok"


def test_a_row_that_needs_a_way_to_send_says_so_when_messages_only_go_to_a_file(monkeypatch):
    monkeypatch.setenv("AID_MAIL_PASSWORD", "made-up")
    for name in ("follow_up_messages",):
        assert extras.need(row(name), settings(send_via="file"), FOUND).state == "partly", name
        assert extras.need(row(name), settings(send_via="smtp", smtp_host="mail.example.org", smtp_user="aid@example.org"),
                           FOUND).state == "ok", name
        assert extras.need(row(name), settings(), FOUND).state == "partly", name
        assert extras.need(row(name), settings(mail_folder="AAMkADMadeUp=", ms_tenant_id="00000000-0000-0000-0000-000000000000",
                                                     ms_client_id="11111111-1111-1111-1111-111111111111"), FOUND).state == "ok", name


def test_the_rows_that_need_nothing_say_so():
    for name in ("pack_size_conversion", "combined_lines", "proven_by_amounts", "stuck_files_to_review", "several_orders_to_buyer",
                 "review_shortcuts", "hand_helpers", "standard_charges", "non_working_days"):
        assert extras.need(row(name), settings(), NO_OCR).state == "none", name


def test_the_need_is_told_in_a_line_with_its_state_in_words_and_escaped():
    need = extras.need(row("scan_reading"), settings(), FOUND)
    html = extras.need_html(need, row("scan_reading"))
    assert "Nodig:" in html and "tekstherkenning op deze pc, gevonden" in html and "Needed:" in html and "tone-done" in html
    html = extras.need_html(extras.need(row("scan_reading"), settings(), NO_OCR), row("scan_reading"))
    assert "niet gevonden" in html and "tone-attention" in html and "is-refusing" in html          # it cannot be turned on: always in the tone
    held = extras.need_html(extras.need(row("reread_missing_lines"), settings(reader="parser"), FOUND), row("reread_missing_lines"))
    assert "tone-attention" in held and "is-refusing" not in held                                   # grey while it is off (view_extras.py)
    assert extras.need_html(extras.need(row("combined_lines"), settings(), FOUND), row("combined_lines")) == ""      # it needs nothing: no line


def test_a_need_that_the_buyer_can_meet_leads_to_the_section_where_it_is_set():
    """Every need that is not met and is set on this tab holds a link to its section, and says so in no other words."""
    ways = {}
    for extra in extras.EXTRAS:
        for state in extras.need_states(extra):
            html = extras.need_html(extras.Need(state, {"n": 3}, False), extra)
            assert "zie Postvak" not in html and "see Mailbox" not in html
            found = re.findall(r'data-ia-go="(\w+)"', html)
            assert len(found) <= 1
            if found:
                ways[extra.setting, state] = found[0]
    assert set(ways.values()) == {"koppelingen", "lezen"}
    assert ways["body_as_confirmation", "partly"] == ways["follow_up_messages", "partly"] == "koppelingen"
    assert ways["reread_missing_lines", "partly"] == ways["ai_messages", "noreader"] == "lezen"
    assert all(state != "ok" for _, state in ways) and ("scan_reading", "missing") not in ways        # that one is for the administrator


def test_the_values_to_write_are_the_setting_alone_and_a_refused_value_says_why():
    assert extras.tick_values(row("scan_reading"), True) == {"scan_reading": True}
    assert extras.tick_values(row("scan_reading"), False) == {"scan_reading": False}
    assert extras.number_values(row("parallel_readings"), "3") == ({"parallel_readings": 3}, None)
    for wrong in ("0", "5", "x", ""):
        assert extras.number_values(row("parallel_readings"), wrong)[0] == {}
        assert extras.number_values(row("parallel_readings"), wrong)[1] == "extra_refused_number"
    assert extras.lines_values("non_working_days", " 25-12-2026 \n\n28-12-2026 t/m 01-01-2027\n") == {
        "non_working_days": ["25-12-2026", "28-12-2026 t/m 01-01-2027"]}
    assert extras.lines_values("non_working_days", "") == {"non_working_days": []}
    assert extras.amount_values("standard_charge_max", "50,5") == ({"standard_charge_max": "50.5"}, None)
    assert extras.amount_values("standard_charge_max", "") == ({"standard_charge_max": None}, None)
    assert extras.amount_values("standard_charge_max", "abc")[1] == "extra_refused_amount"
    assert extras.amount_values("standard_charge_max", "-3")[1] == "extra_refused_amount"


def test_what_a_row_shows_is_read_back_from_the_settings():
    on = settings(scan_reading=True)
    assert extras.is_on(row("scan_reading"), on) is True
    assert extras.shown_lines(settings()) == ""


def test_the_dutch_public_holidays_of_a_year():
    assert extras.holidays(2026) == [date(2026, 1, 1), date(2026, 4, 6), date(2026, 4, 27), date(2026, 5, 14), date(2026, 5, 25),
                                     date(2026, 12, 25), date(2026, 12, 26)]
    assert extras.holidays(2027)[:3] == [date(2027, 1, 1), date(2027, 3, 29), date(2027, 4, 27)]
    assert date(2025, 4, 26) in extras.holidays(2025) and date(2025, 4, 27) not in extras.holidays(2025)      # King's Day on a Sunday: the 26th
    assert date(2028, 5, 25) in extras.holidays(2028) and date(2028, 6, 5) in extras.holidays(2028)             # Ascension, Whit Monday
    for year in (2026, 2027, 2028):
        assert all(day.year == year for day in extras.holidays(year)) and len(extras.holidays(year)) == 7
    assert not any(day == date(2026, 4, 3) or day == date(2026, 5, 5) for day in extras.holidays(2026))       # Good Friday, Liberation Day


def test_the_button_adds_the_holidays_of_this_year_and_the_next_and_keeps_what_stands():
    text = extras.with_holidays("24-12-2026 t/m 01-01-2027\n25-12-2026", date(2026, 12, 22))
    lines = text.splitlines()
    assert lines[0] == "24-12-2026 t/m 01-01-2027" and lines.count("25-12-2026") == 1
    assert "26-12-2026" in lines and "27-04-2027" in lines and "29-03-2027" in lines and "01-01-2026" in lines
    assert len(lines) == len(set(lines))
    assert extras.with_holidays(text, date(2026, 12, 22)) == text              # pressed twice: nothing is added twice
    assert extras.with_holidays("", date(2027, 1, 7)).splitlines()[0] == "01-01-2027"


def test_the_explanation_of_a_function_stands_in_both_languages_and_escapes():
    """The full name and the sentence, and the longer help under it, which is open: nothing is folded in the pane."""
    extra = row("scan_reading")
    about, helps = extras.about_html(extra), extras.help_html(extra)
    for language in ("nl", "en"):
        strings = STRINGS[language]
        assert html_text(strings["extra:scan_reading:label"]) in about and html_text(strings["extra:scan_reading:sentence"]) in about
        assert html_text(strings["extra:scan_reading:help"]) in helps
    assert "<details" not in about + helps
    contact.use("Helpdesk <b>x</b>")
    try:
        assert "<b>" not in extras.help_html(extra)
    finally:
        contact.use(None)


def test_the_name_of_a_row_is_a_press_of_its_own_with_its_signs_in_words():
    """The name is a button that names its function, no label of the switch, so that a press on it reads and switches nothing. Beside a
    switch it is no stop of the Tab key; without one it is. The star and the sign of a missing need have words for a screen reader."""
    html = extras.name_html(row("review_shortcuts"), True)
    assert html.count("<button") == 1 and 'type="button"' in html and 'data-extra="review_shortcuts"' in html and 'tabindex="-1"' in html
    assert "aanbevolen voor de start" in html and "advised for the start" in html and "er ontbreekt nog iets" not in html
    html = extras.name_html(row("safety_mode"), False)
    assert "aanbevolen voor de start" not in html and "er ontbreekt nog iets" in html and "something is still missing" in html
    html = extras.name_html(row("parallel_readings"), False)
    assert "tabindex" not in html and [f"is-{n}" in html for n in range(0, 6)] == [False, True, True, True, True, False]
    html = extras.name_html(row("non_working_days"), False)
    assert "tabindex" not in html and "geen" in html and "ingevuld" in html
    assert "niet opgeslagen" in html and "niet opgeslagen" in extras.name_html(row("standard_charges"), True)          # a row with a field
    assert "niet opgeslagen" not in extras.name_html(row("review_shortcuts"), True)


def test_the_line_of_the_advised_functions_counts_them_or_names_the_last_ones():
    assert "alle 11 staan aan." in extras.advised_words([], 11) and "all 11 are on." in extras.advised_words([], 11)
    assert "Scans lezen staat nog uit." in extras.advised_words(["scan_reading"], 11)
    few = extras.advised_words(["scan_reading", "review_shortcuts", "safety_mode"], 11)
    assert "Scans lezen, Sneller beslissen en Veilige stand staan nog uit." in few and "Read scans, Decide faster and Safety mode are still off." in few
    assert "nog 4 uit." in extras.advised_words(["scan_reading"] * 4, 11)


def test_the_example_file_and_a_dump_stay_as_they_were_while_everything_is_off():
    dump = json.loads(SETTINGS.model_dump_json())
    for name in WHOLE:
        if name != "parallel_readings":
            assert name not in dump or dump[name] in (False, [], None), name
    for name in NINE:
        assert (name in dump) is (name == "scan_reading"), name              # on by default, so always in a dump


def test_the_facts_count_the_example_layouts_of_confirmations_and_look_for_the_text_recognition_without_a_fault():
    found = extras.facts()
    assert found.layouts >= 3 and isinstance(found.ocr, bool) and isinstance(found.windows, bool)


# Settings that are a switch and have no row, each with the reason.
NO_ROW = {"always_take_delivery_date": "it stands in the section Uw regels",
          "sender_as_supplier_address": "it stands in the section Uw regels",
          "template_first": "it stands in the section Documenten lezen, with the reader",
          "tables_in_messages": "the form of before, for the record of the made-up batch alone: no page sets it"}


def switches() -> list[str]:
    """Every setting that is a bool, off by default and left out of a dump while it is."""
    return [name for name, field in Settings.model_fields.items() if field.annotation is bool and field.default is False and field.exclude_if]


def test_every_switch_of_the_settings_has_a_row_or_a_reason_for_having_none():
    rows = {extra.setting for extra in extras.EXTRAS}
    for name in switches():
        assert name in rows or name in NO_ROW, f"{name}: give it a row in aid/review/extras.py, or say in NO_ROW why it has none"
    assert not rows & set(NO_ROW) and set(NO_ROW) <= set(switches())


def test_the_advised_functions_are_those_of_the_task_and_scans_only_with_text_recognition():
    assert set(extras.ADVISED) == set(ADVISED)
    assert [extra.setting for extra in extras.advised(FOUND)] == [name for name in WHOLE if name in ADVISED]
    assert [extra.setting for extra in extras.advised(NO_OCR)] == [name for name in WHOLE if name in ADVISED and name != "scan_reading"]
    on = settings(hand_helpers=True, safety_mode=True)
    off = [extra.setting for extra in extras.advised_off(on, FOUND)]
    assert len(off) == len(ADVISED) - 2 and "hand_helpers" not in off


@pytest.mark.parametrize("language", ["nl", "en"])
def test_every_function_has_a_short_name_and_the_head_promises_only_what_is_true(language):
    strings = STRINGS[language]
    names = [strings[f"extra:{extra.setting}:short"] for extra in extras.EXTRAS]
    assert all(3 < len(name) <= 32 for name in names) and len(set(names)) == len(names)
    kept = strings["advised_unchanged"]
    assert "Exact" in kept and ("grens" not in kept and "limit" not in kept)          # settings take a difference beyond a limit over
    assert ("meer punten" in strings["advised_safety"]) or ("more points" in strings["advised_safety"])


def test_the_ai_service_writes_messages_only_with_a_reader_that_asks_a_service():
    llm = {"reader": "llm", "ms_tenant_id": "contoso.example.com", "ms_client_id": "11111111-1111-1111-1111-111111111111"}
    extra = row("ai_messages")
    ready_to = extras.need(extra, settings(**llm), FOUND)
    assert (ready_to.state, ready_to.refuses) == ("ok", False)
    none = extras.need(extra, settings(reader="parser"), FOUND)
    assert (none.state, none.refuses, extras.refusal_key(extra, none)) == ("noreader", True, "extra_refuse:ai_messages:noreader")
    for found in (ready_to, none):
        assert extras.need_html(found, extra)


def test_the_readable_messages_are_no_choice_any_more():
    """Every question is in plain sentences (1 January 2027): the tick and its words are gone, in both languages."""
    assert "plain_messages" not in {extra.setting for extra in extras.EXTRAS}
    for strings in STRINGS.values():
        assert not [key for key in strings if "plain_messages" in key or key in ("extra_idle:ai_messages", "extra_refuse:ai_messages")]