"""Rules that the aid suggests from what the buyer keeps deciding the same way, supplier by supplier. It does not import the page library,
it reads the buyer's decisions from the files of the cases (aid/review/history.py), and the only things it writes are a "Nee" (decline,
one line in a file of its own under the cases root) and, on the buyer's press of "Ja", the supplier's setting (accept). Nothing is switched
on by itself: habits only says what the buyer could set, and the setting stays as the settings file has it until he presses.

habits gives a Habit for each supplier and each of two rules, from the decisions the buyer carried out on the review page (history.py: a
case that counts, one decision for each kind of point of a case, in the order of the time of the close):
- "price": the rule "Prijsverschil altijd overnemen", the supplier's setting price_taken_over_suppliers. A point "price above threshold" that
  the buyer decided "confirm", without the tick that also takes the article's price over (a decision with the tick is another decision, which
  ends the run), TIMES["price"] = 8 times in a row, on at least DAYS = 3 different days. The rule takes a price over whatever its size and
  never touches the article's price, so a longer run is asked for than for the other rule, and the largest difference of the run is said.
- "incoterm": the rule "geen vraag over een ontbrekende leveringsconditie", the setting incoterm_not_needed_suppliers. A point on the
  required information whose value the order has and the document lacks (the Incoterm), which the buyer decided "keep" or "confirm" (left it
  or acknowledged it), TIMES["incoterm"] = 5 times in a row. Another Incoterm than the order's is another point, which neither makes a run nor
  ends one.
The run is the decisions of the end of the supplier's own list, each a point of that kind, in the order they were closed: any other decision
ends it, and so does a case in which anything was undone (history.py: an undo is recorded in its steps/09_close.json) or a price taken over
was marked "Niet invoeren" on the list "In Exact invoeren" (history.py: Facts.dropped). A try-out, a cart and
a case finished as replaced are left out by history.py, so they are no decision. The points of a case count as one decision for the kind
(a case with three price points all taken over counts once, and is "mixed", which ends a run, when they were decided differently).

No Habit is made for a supplier whose setting holds the rule already (names are compared as the settings write them), and none for six months
after the buyer said "Nee" to it: decline appends {"supplier", "rule", "at"} to <cases_root>/suggestions_declined.jsonl (DECLINED_FILE), and a
line that cannot be read is passed over. The suggestion is back when six calendar months have passed to the minute (31 August gives the last
day of February).

accept writes the supplier into its list as the settings tab saves a supplier and as save_lead_time of aid/review/point_help.py does
(supplier_update inside the lock of update_settings_file, only the setting that changes handed to the file, so that every other key keeps its
bytes), and answers with the Saved of that module: "saved", "unchanged" for a supplier that has the rule already, or "failed" with the class of
the error of a file that cannot be read or written, never a value.

sentence gives what the buyer reads, in the language of `strings` (STRINGS of aid/review/i18n.py): how often he decided so, over which period
and, for a price, the largest difference, and that the rule then holds for every difference, however large; yes_label and no_label the two
buttons (plain text: the supplier's name stands in it as it is). html draws the sentences, each as an item with the key of its habit in
data-habit, everything from a file escaped; find gives the habit of a key.
"""
import calendar
import json
import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from html import escape
from pathlib import Path
from typing import NamedTuple

from aid.messaging import _append_line
from aid.review import history, status
from aid.review.buyer_settings import supplier_update
from aid.review.point_help import Saved
from aid.settings import Settings, update_settings_file

KINDS = ("price", "incoterm")
RULES = {"price": "price_taken_over_suppliers", "incoterm": "incoterm_not_needed_suppliers"}       # the setting of each rule
TICKS = {"price": "price", "incoterm": "incoterm"}                                                  # its part of the supplier form (SUPPLIER_TICKS)
TIMES = {"price": 8, "incoterm": 5}              # the decisions in a row that make a suggestion
DAYS = 3                                         # the days a price run must cover
MONTHS = 6                                       # the months after a "Nee" in which the suggestion is not made again
PRICE_REASON = "price above threshold"           # the reason of the points of the price rule (R05 of aid/routing.py)
DECLINED_FILE = "suggestions_declined.jsonl"     # in the cases root: the buyer's "Nee", a line each
_TAKEN = {"price": ("confirm",), "incoterm": ("keep", "confirm")}


class Habit(NamedTuple):
    """A rule that the buyer could set for a supplier (see the module docstring)."""
    kind: str                                    # "price" or "incoterm"
    supplier: str                                # as the order names it
    rule: str                                    # the setting that holds the rule: RULES[kind]
    times: int                                   # the decisions in a row at the end of the supplier's list
    days: int                                    # the different days of the closes of those decisions
    first: date                                  # the day of the first of them and the day of the last
    last: date
    largest: Decimal | None                      # for a price: the largest difference of the run, in percent of the order's price

    @property
    def key(self) -> str:
        """What names the habit on the page: its kind and its supplier."""
        return f"{self.kind}:{self.supplier}"


class _Point(NamedTuple):
    """What a case says to one rule of one supplier: when it was closed, and whether its decision is the one the rule would make."""
    closed: datetime
    case_id: str
    taken: bool                                  # the decision the rule would make; any other (or an undo, or a dropped price) ends the run
    difference: Decimal | None


def habits(cases_root: Path, settings: Settings, now: datetime) -> list[Habit]:
    """The suggestions of the module docstring at `now`, the price rule first and each rule's suppliers in their order; none for a cases
    root that is not there. Nothing is written."""
    root, now = Path(cases_root), status._local(now)
    refused = _declined(root, now)
    points: dict[tuple[str, str], dict[str, _Point]] = {}            # by rule and supplier, by case: the decision of the case
    for facts in history.history(root, now).cases:
        if not facts.supplier or facts.closed is None:
            continue
        for decision in facts.decisions:
            kind = _kind(decision)
            if kind is None:
                continue
            taken = decision.choice in _TAKEN[kind] and not (kind == "price" and decision.article) and not (facts.undone or facts.dropped)
            known = points.setdefault((kind, facts.supplier), {}).get(facts.case_id)
            points[(kind, facts.supplier)][facts.case_id] = _Point(
                facts.closed, facts.case_id, taken and (known is None or known.taken),
                max((value for value in (decision.difference, known.difference if known else None) if value is not None), default=None))
    found = []
    for (kind, supplier), by_case in points.items():
        if supplier in getattr(settings, RULES[kind]) or (supplier, RULES[kind]) in refused:
            continue
        run = []
        for point in sorted(by_case.values(), key=lambda point: (point.closed, point.case_id), reverse=True):
            if not point.taken:
                break
            run.append(point)
        days = {point.closed.date() for point in run}
        if len(run) >= TIMES[kind] and (kind != "price" or len(days) >= DAYS):
            largest = max((point.difference for point in run if point.difference is not None), default=None)
            found.append(Habit(kind, supplier, RULES[kind], len(run), len(days), min(days), max(days), largest if kind == "price" else None))
    return sorted(found, key=lambda habit: (KINDS.index(habit.kind), habit.supplier))


def _kind(decision: history.Decision) -> str | None:
    """The rule a decision of a case speaks to: "price" for a point "price above threshold", "incoterm" for a missing Incoterm, else None."""
    if decision.reason == PRICE_REASON and decision.field == "price":
        return "price"
    if decision.field == "required_info" and decision.missing:
        return "incoterm"
    return None


# --- the "Nee" ---

def decline(cases_root: Path, habit: Habit, at: datetime) -> None:
    """Note that the buyer refused the suggestion at `at`: one line, {"supplier", "rule", "at"}, appended in one write to DECLINED_FILE in
    the cases root, which is made when it is not there. The suggestion is not made again for MONTHS months."""
    line = {"supplier": habit.supplier, "rule": habit.rule, "at": at.isoformat(timespec="seconds")}
    _append_line(Path(cases_root) / DECLINED_FILE, json.dumps(line, ensure_ascii=False))


def _declined(root: Path, now: datetime) -> set[tuple[str, str]]:
    """The (supplier, rule) pairs that the buyer refused less than MONTHS months before `now`."""
    found = set()
    for line in status._lines(root / DECLINED_FILE):
        supplier, rule, at = line.get("supplier"), line.get("rule"), status._time(line.get("at"))
        if isinstance(supplier, str) and isinstance(rule, str) and at is not None and now < _later(at, MONTHS):
            found.add((supplier, rule))
    return found


def _later(moment: datetime, months: int) -> datetime:
    """The moment `months` calendar months after it, on the same day of the month, else the last day of that month."""
    month = moment.month - 1 + months
    year, month = moment.year + month // 12, month % 12 + 1
    return moment.replace(year=year, month=month, day=min(moment.day, calendar.monthrange(year, month)[1]))


# --- the "Ja" ---

def accept(settings_file: Path, habit: Habit) -> Saved:
    """Write the supplier into the setting of the habit's rule, as the supplier form of the settings tab writes it (see the module
    docstring)."""
    unchanged: list[bool] = []

    def build(held: Settings) -> dict:
        """The setting that changes when the supplier is put on the list, built from the settings the file holds inside the lock."""
        values, _ = supplier_update(held, habit.supplier, {TICKS[habit.kind]: True}, "nl", chosen=True)       # the name as the order gives it
        written = {field: value for field, value in values.items() if value != getattr(held, field)}
        if not written:                                                      # the supplier has the rule already
            unchanged.append(True)
        return written

    try:
        settings = update_settings_file(Path(settings_file), build)
    except (OSError, ValueError) as error:
        return Saved("failed", error=type(error).__name__)
    return Saved("unchanged" if unchanged else "saved", settings)


# --- the words ---

def sentence(habit: Habit, strings: dict[str, str]) -> str:
    """What the buyer reads under the suggestion, in the language of `strings` (see the module docstring); plain text."""
    key = f"figures_habit:{habit.kind}" if habit.kind == "incoterm" or habit.largest is not None else "figures_habit:price_plain"
    return strings[key].format(supplier=habit.supplier, times=habit.times, first=f"{habit.first:%d-%m-%Y}", last=f"{habit.last:%d-%m-%Y}",
                               largest=_percent(habit.largest, strings) if habit.largest is not None else "")


def _percent(number: Decimal, strings: dict[str, str]) -> str:
    """A percentage with one decimal at most ("25%", "12,3%")."""
    return format(number.quantize(Decimal("0.1"), ROUND_HALF_UP).normalize(), "f").replace(".", strings["figures_decimal"]) + "%"


def yes_label(habit: Habit, strings: dict[str, str]) -> str:
    """The button that sets the rule for the supplier; plain text."""
    return strings[f"figures_habit_yes:{habit.kind}"].format(supplier=habit.supplier)


def no_label(strings: dict[str, str]) -> str:
    """The button that refuses the suggestion for six months."""
    return strings["figures_habit_no"]


def html(found: list[Habit], strings: dict[str, str]) -> str:
    """The sentence of each habit as an item of a list, with the key of the habit in data-habit; a line for no habit at all."""
    if not found:
        return f'<p class="ia-fig-none">{escape(strings["figures_habits_none"])}</p>'
    items = "".join(f'<li class="ia-fig-habit" data-habit="{escape(habit.key, quote=True)}">{_days(escape(sentence(habit, strings)))}</li>' for habit in found)
    return f'<div class="ia-fig ia-fig-habits"><ul class="ia-fig-habit-list">{items}</ul></div>'


def _days(text: str) -> str:
    """The days in the escaped sentence ("05-10-2026") each in a span that does not break at its hyphens, so that a day never stands on two lines."""
    return re.sub(r"\d{2}-\d{2}-\d{4}", lambda found: f'<span class="ia-fig-nowrap">{found.group()}</span>', text)


def find(found: list[Habit], key: str) -> Habit | None:
    """The habit whose key it is, as html names it; None for no habit."""
    return next((habit for habit in found if habit.key == key), None)
