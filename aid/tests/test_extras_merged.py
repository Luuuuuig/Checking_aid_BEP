"""Tests of the rows of "Extra functies" whose settings other packages add (parallel_readings, the days that do not count, the list of words
and the largest amount of standard_charges, and the ticks of the rest): the class Settings gets those fields here, as the merge gives them,
so that every kind of row (tick, number, lines, amount, the fields under a tick, the holidays button) is driven through the page."""
import json
from datetime import date
from decimal import Decimal

import pytest
from pydantic import Field

from aid.review import extras
from aid.review.i18n import STRINGS
from aid.settings import Settings, load_settings
from aid.tests.test_extras_tab import named, saver
from aid.tests.test_settings_tab import tab

TICKS = ("several_orders_to_buyer", "standard_charges", "linked_confirmations", "review_shortcuts", "safety_mode", "plain_messages", "hand_helpers",
         "desktop_alerts")


@pytest.fixture
def merged(monkeypatch):
    """The class Settings with the settings that the other packages add, off by default and left out of a dump while off."""
    gone = [name for name in extras_fields() if name not in Settings.model_fields]
    for name, (annotation, info) in extras_fields().items():
        if name in gone:
            info.annotation = annotation
            monkeypatch.setitem(Settings.model_fields, name, info)
    Settings.model_rebuild(force=True)
    yield
    monkeypatch.undo()
    Settings.model_rebuild(force=True)


def extras_fields() -> dict:
    fields = {name: (bool, Field(default=False, exclude_if=lambda value: not value)) for name in TICKS}
    fields["parallel_readings"] = (int, Field(default=1, ge=1, le=4, exclude_if=lambda value: value == 1))
    fields["standard_charge_words"] = (list[str], Field(default_factory=list, exclude_if=lambda value: not value))
    fields["standard_charge_max"] = (Decimal | None, Field(default=None, exclude_if=lambda value: value is None))
    fields["non_working_days"] = (list[str], Field(default_factory=list, exclude_if=lambda value: not value))
    return fields


def test_all_nineteen_rows_are_there_once_the_settings_exist(merged, tmp_path, madeup_out):
    assert [extra.setting for extra in extras.present()] == [extra.setting for extra in extras.EXTRAS]
    path, page, _ = tab(tmp_path, madeup_out)
    for extra in extras.EXTRAS:
        saver(page, extra.setting)
    assert json.loads(load_settings(path).model_dump_json()).keys().isdisjoint(extras_fields())      # all off: nothing in a dump


def test_the_number_of_documents_read_together_is_saved_at_once_and_refuses_what_is_no_number_from_1_to_4(merged, tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out)
    save = saver(page, "parallel_readings")
    done = save("3", "nl")
    assert done[0] == "3" and load_settings(path).parallel_readings == 3 and done[1]["value"] == STRINGS["nl"]["extra_saved"]
    assert extras.count_on(load_settings(path)) == 2                      # with the reading of scans, which is on by default
    before = path.read_bytes()
    for wrong in ("0", "5", "x"):
        refused = save(wrong, "nl")
        assert refused[0] == "3" and refused[1]["value"] == STRINGS["nl"]["extra_refused_number"] and path.read_bytes() == before
    assert save("1", "en")[0] == "1" and load_settings(path).parallel_readings == 1 and extras.count_on(load_settings(path)) == 1


def test_the_days_that_do_not_count_are_saved_when_the_field_is_left_one_to_a_line(merged, tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out)
    save = saver(page, "non_working_days")
    done = save("25-12-2026\n\n 28-12-2026 t/m 01-01-2027 \n", "nl")
    assert done[0] == "25-12-2026\n28-12-2026 t/m 01-01-2027" and load_settings(path).non_working_days == ["25-12-2026", "28-12-2026 t/m 01-01-2027"]
    same = save("25-12-2026\n28-12-2026 t/m 01-01-2027", "nl")
    assert same[0] == {"__type__": "update"}                              # nothing changed: nothing written
    assert extras.count_on(load_settings(path)) == 2


def test_the_button_adds_the_holidays_of_this_year_and_the_next_and_saves_them(merged, tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out)
    button = named(page, "extras_holidays_saved")
    shown, note = button("24-12-2026", "nl")
    days = load_settings(path).non_working_days
    assert days[0] == "24-12-2026" and f"25-12-{date.today().year}" in days and f"25-12-{date.today().year + 1}" in days and shown == "\n".join(days)
    assert STRINGS["nl"]["extra_holidays_added"] in note["value"] and "Goede Vrijdag" in note["value"]
    assert button(shown, "nl")[0] == shown                                  # pressed again: nothing is added twice


def test_standard_charges_shows_its_words_and_its_amount_under_the_tick_while_it_is_on(merged, tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out)
    ticked = saver(page, "standard_charges")(True, "nl")
    assert ticked[0] is True and ticked[3]["visible"] is True and load_settings(path).standard_charges is True
    assert saver(page, "standard_charges")(False, "nl")[3]["visible"] is False
    words, amount = saver(page, "standard_charge_words"), saver(page, "standard_charge_max")
    assert words("vracht\n verpakking \n", "nl")[0] == "vracht\nverpakking" and load_settings(path).standard_charge_words == ["vracht", "verpakking"]
    assert amount("50,5", "nl")[0] == "50,5" and load_settings(path).standard_charge_max == Decimal("50.5")
    assert extras.amount_text(load_settings(path), "standard_charge_max", "en") == "50.5"       # a point in English, as in "Uw regels"
    bad = amount("abc", "nl")
    assert bad[0] == "abc" and bad[1]["value"] == STRINGS["nl"]["extra_refused_amount"] and load_settings(path).standard_charge_max == Decimal("50.5")
    assert amount("", "nl")[0] == "" and load_settings(path).standard_charge_max is None


def test_the_rows_open_with_what_the_file_holds_under_the_ticks_too(merged, tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out, standard_charges=True, standard_charge_words=["vracht"], parallel_readings=2,
                        non_working_days=["25-12-2026"])
    opened = next(f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "extras_opened")
    values = opened.fn("nl")
    names = [extra.setting for extra in extras.present()]
    assert values[names.index("parallel_readings")] == "2" and values[names.index("non_working_days")] == "25-12-2026"
    assert values[names.index("standard_charges")] is True
    ticks = len(names)
    assert values[ticks]["visible"] is True and values[ticks + 1] == "vracht" and values[ticks + 2] == ""


def test_the_language_switch_relabels_every_kind_of_row(merged, tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out)
    relabel = next(f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "extras_relabelled")
    out = relabel.fn("en")
    assert len(out) == len(relabel.outputs)
    assert out[2 + 6] == {"__type__": "update", "label": STRINGS["en"]["extra:scan_reading:label"],
                          "info": STRINGS["en"]["extra:scan_reading:sentence"]}
