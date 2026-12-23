"""The days that count as working days for the wait on a supplier's answer, and the Dutch public holidays of a year.

Saturday and Sunday never count. With the setting non_working_days (aid/settings.py) the days and periods it names do not count either, so
that a question of 22 December does not come back on Christmas Day as "no answer". WaitDays is the wait in working days with those days
in hand: an int, so that every caller that passes the wait on to ended_waits, halfway, due_reminders and the rest works as before, and
_deadline of aid/messaging reads the days that do not count from it. wait_days(settings) is how a caller gets it from the settings.

dutch_public_holidays(year) computes the public holidays of a year for a button of the settings page that offers them. It gives New Year's
Day, Easter Monday, King's Day (27 April, or the 26th when the 27th is a Sunday), Ascension Day, Whit Monday and both Christmas days. Good
Friday and Liberation Day (5 May) are left out on purpose: most companies work on those days, and each can be added by hand.
"""
from datetime import date, timedelta

from aid.settings import Settings, non_working_period


class WaitDays(int):
    """The wait in working days (an int) and the days that do not count, a frozenset of dates in `off`."""
    off: frozenset[date]

    def __new__(cls, days: int, off: frozenset[date] = frozenset()):
        made = super().__new__(cls, days)
        made.off = frozenset(off)
        return made


def days_off(entries: list[str]) -> frozenset[date]:
    """Every day named by the entries of non_working_days, a period with each of its days; an entry that cannot be read is passed over (the
    settings refuse such an entry, so none reaches here)."""
    found: set[date] = set()
    for entry in entries:
        try:
            first, last = non_working_period(entry)
        except ValueError:
            continue
        found.update(first + timedelta(days=number) for number in range((last - first).days + 1))
    return frozenset(found)


def wait_days(settings: Settings) -> WaitDays:
    """The wait of the settings in working days, with the days its non_working_days name."""
    return WaitDays(settings.ask_wait_working_days, days_off(settings.non_working_days))


def easter(year: int) -> date:
    """Easter Sunday of the year (the anonymous Gregorian computus)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def dutch_public_holidays(year: int) -> list[tuple[date, str]]:
    """The Dutch public holidays of the year as (day, name in English), in date order: New Year's Day, Easter Monday, King's Day (27 April,
    the 26th when the 27th is a Sunday), Ascension Day, Whit Monday, Christmas Day and the second Christmas Day. Good Friday and Liberation
    Day are not in the list: most companies work on those days (add them by hand where yours does not)."""
    pascha = easter(year)
    kings = date(year, 4, 27)
    if kings.weekday() == 6:
        kings = date(year, 4, 26)
    return sorted([(date(year, 1, 1), "New Year's Day"), (pascha + timedelta(days=1), "Easter Monday"), (kings, "King's Day"),
                   (pascha + timedelta(days=39), "Ascension Day"), (pascha + timedelta(days=50), "Whit Monday"),
                   (date(year, 12, 25), "Christmas Day"), (date(year, 12, 26), "Second Christmas Day")])


def holiday_entries(year: int) -> list[str]:
    """The public holidays of the year as entries of non_working_days, day first: "25-12-2026"."""
    return [f"{day.day}-{day.month}-{day.year}" for day, _ in dutch_public_holidays(year)]
