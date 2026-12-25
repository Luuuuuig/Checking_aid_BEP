"""What the assistant did, per week or per month: how many cases came in, what became of them, how many changes the buyer entered in
Exact, and why cases came to the buyer and why reading failed. It does not import the page library, it reads the files of the cases
(aid/review/history.py) and writes nothing, and it gives its data as records (Period) and beside them its HTML (html) and its table
for a file (table).

periods gives a Period for each week (from its Monday) or month (from its first day) from the first case or change there is to the
period of the page's clock, newest first, a period with nothing in it included. Each case that counts (history.py leaves out a try-out,
a cart and a case finished as replaced) is counted once, in the period in which it came in, by its state as the page lists it:
- closed_by_assistant: "closed_itself", a case the assistant closed itself;
- closed_by_buyer: "closed_by_you";
- waiting_supplier: "waiting", the case waits for the supplier's answer;
- with_buyer: "review", the case waits for the buyer;
- failed: "failed" and "handled": the reading failed, whether or not the buyer handled the case himself;
- in_progress: "reading", "copilot_wait" and "waiting_po", which wait for the assistant, the AI service or the purchase order and ask
  nothing of the buyer (the page says "Niets te doen" of each).
These six add up to came_in, so that every case is in a column. entered is not a part of them: it counts the changes of the list "In
Exact invoeren" whose last mark is "entered", in the period of that mark. reasons holds, for each reason why cases came to the buyer,
the number of cases of the period that had a review item with it (the first line of its reason, a case once for each reason), and
failures the number of failed cases of the period for each reason of status.REASONS; both most frequent first, then by their text.

html draws the periods as a table, a row to a period, with, under it, the six most frequent reasons and the reasons for which reading
failed over the first LAST periods it is given, in the words of the page (the label of reason_label in the language of `strings`; a
reason the page has no words for is "another reason", never its own text). Everything that comes from a file is escaped. table gives the
same numbers for a file for Excel (aid/review/excel_file.py): the titles of the columns, and a row for each period; save writes that file.
"""
from collections import Counter
from datetime import date, datetime, timedelta
from html import escape
from pathlib import Path
from typing import NamedTuple

from aid.review import history
from aid.review.excel_file import folder_of, write_table
from aid.review.i18n import reason_label
from aid.review.rows import ICONS

BY = ("week", "month")
LAST = 4                                         # the periods the reasons are counted over
MOST = 6                                         # the most reasons shown
COLUMNS = ("came_in", "closed_by_assistant", "closed_by_buyer", "waiting_supplier", "with_buyer", "failed", "in_progress", "entered")
PART = {"closed_itself": "closed_by_assistant", "closed_by_you": "closed_by_buyer", "waiting": "waiting_supplier", "review": "with_buyer",
        "failed": "failed", "handled": "failed", "waiting_po": "in_progress", "copilot_wait": "in_progress", "reading": "in_progress"}


class Period(NamedTuple):
    """A week or a month (see the module docstring)."""
    start: date                                  # the Monday of the week, or the first day of the month
    by: str                                      # "week" or "month"
    came_in: int
    closed_by_assistant: int
    closed_by_buyer: int
    waiting_supplier: int
    with_buyer: int
    failed: int
    in_progress: int
    entered: int                                 # changes entered in Exact, by the time of their mark
    reasons: tuple[tuple[str, int], ...]         # why cases came to the buyer: the first line of a reason and its cases
    failures: tuple[tuple[str, int], ...]        # why reading failed: a key of status.REASONS and its cases
    skipped: int = 0                             # folders and files that could not be read, in no period (History.skipped)


def periods(cases_root: Path, now: datetime, by: str = "week") -> list[Period]:
    """The periods of the module docstring, newest first, up to the period of `now`; none while no case has come in and no change was
    entered and everything could be read (else the period of `now` stands, so that the table can say what could not). `by` is "week" or
    "month"; any other raises ValueError."""
    if by not in BY:
        raise ValueError(f"cannot count by {by!r}: it is one of {BY}")
    found = history.history(cases_root, now)
    counts: dict[date, Counter] = {}
    reasons: dict[date, Counter] = {}
    failures: dict[date, Counter] = {}
    for facts in found.cases:
        start = _start(facts.opened.date(), by)
        counts.setdefault(start, Counter()).update(("came_in", PART[facts.state]))
        reasons.setdefault(start, Counter()).update(facts.reasons)
        if facts.state in ("failed", "handled"):
            failures.setdefault(start, Counter())[facts.fail or "other"] += 1
    for entry in found.entered:
        counts.setdefault(_start(entry.at.date(), by), Counter())["entered"] += 1
    if found.skipped and not counts:
        counts[_start(_local(now).date(), by)] = Counter()
    if not counts:
        return []
    start, first = max(max(counts), _start(_local(now).date(), by)), min(counts)
    found_periods = []
    while start >= first:
        count = counts.get(start, Counter())
        found_periods.append(Period(start, by, *(count[column] for column in COLUMNS), _most(reasons.get(start)), _most(failures.get(start)),
                                    found.skipped))
        start = _before(start, by)
    return found_periods


def _start(day: date, by: str) -> date:
    """The first day of the week or the month the day is in."""
    return day - timedelta(days=day.weekday()) if by == "week" else day.replace(day=1)


def _before(start: date, by: str) -> date:
    """The start of the period before the one that begins on `start`."""
    return start - timedelta(days=7) if by == "week" else (start - timedelta(days=1)).replace(day=1)


def _local(moment: datetime) -> datetime:
    """The time in the local time of this PC, without a zone."""
    return moment.astimezone().replace(tzinfo=None) if moment.utcoffset() is not None else moment


def _most(counter: Counter | None) -> tuple[tuple[str, int], ...]:
    """The counted things most frequent first, and by their text for as many."""
    return tuple(sorted((counter or {}).items(), key=lambda found: (-found[1], found[0])))


# --- the HTML ---

def html(found: list[Period], strings: dict[str, str]) -> str:
    """The periods as the table of the module docstring with the two lists under it, in the language of `strings` (STRINGS[language]
    of aid/review/i18n.py); a line saying that no case came in yet for no period. Right under the table, what could not be read and is not
    counted (history.skipped_sentence)."""
    if not found:
        return f'<p class="ia-fig-none">{escape(strings["figures_none"])}</p>'
    sentence = history.skipped_sentence(found[0].skipped, strings)
    skipped = f'<p class="ia-fig-note tone-attention">{ICONS["attention"]}<span>{escape(sentence)}</span></p>' if sentence else ""
    by = found[0].by
    head = [f'<th scope="col">{escape(strings[f"figures_col:{by}"])}</th>']
    for column in COLUMNS:
        note = strings.get(f"figures_help:{column}")
        title = f' title="{escape(note, quote=True)}"' if note else ""
        head.append(f'<th scope="col" class="ia-r"{title}>{escape(strings[f"figures_col:{column}"])}</th>')
    body = []
    for period in found:
        cells = "".join(f'<td class="ia-r{" ia-zero" if number == 0 else ""}">{number}</td>' for number in _numbers(period))
        body.append(f'<tr><th scope="row">{escape(_label(period, strings))}</th>{cells}</tr>')
    why, failed = _gather(found[:LAST], strings)
    last = _last(len(found[:LAST]), by, strings)
    return (f'<div class="ia-fig ia-fig-activity"><div class="ia-fig-scroll" tabindex="0"><table class="ia-table ia-fig-table">'
            f'<thead><tr>{"".join(head)}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'
            f'<div class="ia-fig-blocks">{skipped}{_block(strings["figures_why"].format(last=last), why, strings["figures_why_none"], "ia-fig-why")}'
            f'{_block(strings["figures_fail"].format(last=last), failed, strings["figures_fail_none"], "ia-fig-fail")}</div></div>')


def _block(title: str, rows: list[tuple[str, int]], none: str, name: str) -> str:
    """A heading with a list of what is counted, each as its words and its number, or the words for nothing."""
    if not rows:
        return f'<div class="ia-fig-block"><h4>{escape(title)}</h4><p>{escape(none)}</p></div>'
    items = "".join(f'<li><span class="ia-fig-label">{escape(label)}</span><span class="ia-fig-count">{number}</span></li>' for label, number in rows)
    return f'<div class="ia-fig-block"><h4>{escape(title)}</h4><ul class="{name}">{items}</ul></div>'


def _gather(found: list[Period], strings: dict[str, str]) -> tuple[list[tuple[str, int]], list[tuple[str, int]]]:
    """The MOST most frequent reasons why cases came to the buyer and the reasons why reading failed over these periods, each in
    words: reasons that the page labels with the same words are one reason."""
    why, failed = Counter(), Counter()
    for period in found:
        for reason, number in period.reasons:
            why[reason_label(reason, strings) or strings["reason:other"]] += number
        for key, number in period.failures:
            text = strings.get(f"fail:{key}") or strings["fail:other"]
            failed[text[:1].upper() + text[1:]] += number
    return list(_most(why)[:MOST]), list(_most(failed))


def _last(count: int, by: str, strings: dict[str, str]) -> str:
    """The periods that the lists count, in words: "laatste week", "laatste 4 weken"."""
    return strings[f"figures_last:{by}_one"] if count == 1 else strings[f"figures_last:{by}_many"].format(n=count)


def _label(period: Period, strings: dict[str, str]) -> str:
    """A period as its row is named: the day its week begins, as the page writes a day, or its month and year."""
    if period.by == "week":
        return f"{period.start:%d-%m-%Y}"
    return f"{strings['figures_months'].split(',')[period.start.month - 1]} {period.start.year}"


def _numbers(period: Period) -> tuple[int, ...]:
    """The counts of a period, in the order of COLUMNS."""
    return tuple(getattr(period, column) for column in COLUMNS)


# --- the table for a file ---

def table(found: list[Period], strings: dict[str, str]) -> tuple[list[str], list[list]]:
    """The titles of the columns and a row for each period, to write as a file for Excel: the week as its first day, the month as
    "2026-12", and the counts as numbers."""
    by = found[0].by if found else "week"
    head = [strings[f"figures_col:{by}"], *(strings[f"figures_col:{column}"] for column in COLUMNS)]
    return head, [[period.start if by == "week" else f"{period.start:%Y-%m}", *_numbers(period)] for period in found]


def save(cases_root: Path, found: list[Period], strings: dict[str, str], now: datetime) -> Path:
    """The table of the periods as a file for Excel in the folder of the overviews under the cases root (aid/review/excel_file.py), named
    by the language, the way of counting and the day of `now`, "overzicht-week-2026-12-22.csv", with under it how many cases could not be
    read; a file of that name is replaced. Raises OSError (a PermissionError while Excel holds the file) when it cannot be written, and
    then there is no new file."""
    by = found[0].by if found else "week"
    name = f"{strings['figures_file:activity']}-{strings[f'figures_file:{by}']}-{now:%Y-%m-%d}.csv"
    head, rows = table(found, strings)
    sentence = history.skipped_sentence(found[0].skipped if found else 0, strings)
    return write_table(folder_of(cases_root), name, head, [*rows, [], [sentence]] if sentence else rows)
