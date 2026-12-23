"""Tests of the days that do not count as working days (the setting non_working_days, aid/messaging/working_days.py): the deadline of a wait
skips them for every caller, the settings refuse an entry that cannot be read, and the public holidays of a year are computed."""
from datetime import date, datetime

import pytest
from pydantic import ValidationError

from aid.messaging import SentRecord, _covered, _deadline, due_reminders, ended_waits, halfway, record_sent
from aid.messaging.working_days import WaitDays, days_off, dutch_public_holidays, holiday_entries, wait_days
from aid.case import open_case
from aid.settings import Settings
from aid.tests.conftest import SETTINGS

CHRISTMAS = ["25-12-2026", "26-12-2026"]
TUESDAY = datetime(2026, 12, 22, 9, 0)


def settings_with(*entries: str) -> Settings:
    return Settings.model_validate(SETTINGS.model_dump() | {"non_working_days": list(entries)})


def question(tmp_path, sent_at: datetime, name: str = "250101"):
    case = open_case(tmp_path / "cases", "confirmation", [], name, sent_at)
    record_sent(case, SentRecord(message_id="m" + name, to=["s@example.com"], subject="s", sent_at=sent_at.isoformat(), template="quantity_unit"))
    return case


def test_the_deadline_is_what_it_was_without_days_off():
    assert _deadline(datetime(2026, 11, 20, 16, 0), 3) == datetime(2026, 11, 25, 16, 0)
    assert _deadline(TUESDAY, 3) == datetime(2026, 12, 25, 9, 0)
    assert _deadline(TUESDAY, 3, off=days_off(CHRISTMAS)) == datetime(2026, 12, 28, 9, 0)
    assert _deadline(TUESDAY, WaitDays(3, days_off(CHRISTMAS))) == datetime(2026, 12, 28, 9, 0) and WaitDays(3) + 1 == 4


def test_a_period_counts_each_of_its_days():
    off = days_off(["28-12-2026 t/m 1-1-2027", "24-12-2026"])
    assert off == {date(2026, 12, 24), *(date(2026, 12, day) for day in (28, 29, 30, 31)), date(2027, 1, 1)}
    assert _deadline(datetime(2026, 12, 23, 9, 0), 2, off) == datetime(2027, 1, 4, 9, 0)      # 23 Dec is no day of the wait; 25 and 4 Jan are


def test_a_question_of_22_december_does_not_come_back_on_christmas_day(tmp_path):
    """ended_waits, due_reminders and halfway take the days off from the wait the settings give."""
    question(tmp_path, TUESDAY)
    plain, off = wait_days(SETTINGS), wait_days(settings_with(*CHRISTMAS))
    christmas = datetime(2026, 12, 25, 10, 0)
    assert [wait.message_id for wait in ended_waits(tmp_path / "cases", christmas, plain)[0]] == ["m250101"]
    assert ended_waits(tmp_path / "cases", christmas, off)[0] == []
    assert [wait.message_id for wait in ended_waits(tmp_path / "cases", datetime(2026, 12, 28, 10, 0), off)[0]] == ["m250101"]
    assert halfway(TUESDAY, plain) == datetime(2026, 12, 23, 21, 0) and halfway(TUESDAY, off) == datetime(2026, 12, 23, 21, 0)
    long_wait = WaitDays(4, days_off(["24-12-2026"]))
    assert halfway(TUESDAY, long_wait) == datetime(2026, 12, 25, 9, 0)                       # two working days: 23 and 25 December
    assert due_reminders(tmp_path / "cases", datetime(2026, 12, 23, 22, 0), off) != []        # half the wait has passed
    assert due_reminders(tmp_path / "cases", datetime(2026, 12, 25, 22, 0), off) != []        # the deadline lies on 28 December: not yet past
    assert due_reminders(tmp_path / "cases", datetime(2026, 12, 25, 22, 0), plain) == []       # without the days off it is past since 25 December 9:00


def test_an_escalation_covers_the_questions_whose_wait_ended_by_the_days_off(tmp_path):
    earlier = TUESDAY
    questions = [SentRecord(message_id="a", to=[], subject="s", sent_at=earlier.isoformat(), template="quantity_unit"),
                 SentRecord(message_id="b", to=[], subject="s", sent_at=datetime(2026, 12, 24, 9, 0).isoformat(), template="quantity_unit")]
    at = datetime(2026, 12, 25, 12, 0)
    assert _covered(questions, "b", at, wait_days(SETTINGS)) == ["a", "b"]
    assert _covered(questions, "b", at, wait_days(settings_with(*CHRISTMAS))) == ["b"]


def test_the_settings_refuse_an_entry_that_cannot_be_read():
    assert settings_with("25-12-2026", "28-12-2026 t/m 1-1-2027").non_working_days == ["25-12-2026", "28-12-2026 t/m 1-1-2027"]
    for bad in ("kerst", "31-02-2026", "30-12-2026 t/m 28-12-2026", "week 52", ""):
        with pytest.raises(ValidationError) as refused:
            settings_with("25-12-2026", bad)
        assert "entry 2 must be a day such as 25-12-2026 or a period such as 28-12-2026 t/m 1-1-2027" in str(refused.value)


def test_the_setting_is_empty_by_default_and_left_out_of_a_dump_while_it_is():
    assert SETTINGS.non_working_days == [] and "non_working_days" not in SETTINGS.model_dump(mode="json")
    assert settings_with("25-12-2026").model_dump(mode="json")["non_working_days"] == ["25-12-2026"]


def test_the_dutch_public_holidays_are_computed_without_good_friday_and_liberation_day():
    names = dict((day, name) for day, name in dutch_public_holidays(2026))
    assert names == {date(2026, 1, 1): "New Year's Day", date(2026, 4, 6): "Easter Monday", date(2026, 4, 27): "King's Day",
                     date(2026, 5, 14): "Ascension Day", date(2026, 5, 25): "Whit Monday", date(2026, 12, 25): "Christmas Day",
                     date(2026, 12, 26): "Second Christmas Day"}
    assert date(2026, 4, 3) not in names and date(2026, 5, 5) not in names             # Good Friday, Liberation Day
    assert [day for day, _ in dutch_public_holidays(2025) if day.month == 4] == [date(2025, 4, 21), date(2025, 4, 26)]     # King's Day on the 26th
    assert date(2027, 3, 29) in dict(dutch_public_holidays(2027)) and holiday_entries(2026)[-1] == "26-12-2026"
    assert days_off(holiday_entries(2026)) == set(names)
