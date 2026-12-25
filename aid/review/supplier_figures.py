"""The figures of one supplier for the yearly talk with it: what happened to the orders sent to it in a period, from the files of the
aid. It does not import the page library, it reads the PO store and the files of the cases (aid/order_reads.py, aid/review/history.py)
and writes nothing, and it gives its data as records (SupplierFigures) and beside them its HTML (html) and its table for a file (table).
Nothing in it is called good or bad: it counts, and says on what it rests.

figures gives a SupplierFigures for each supplier that was sent an order in the period, by name, a supplier the store does not name last.
An order is sent on the day it prints (the date of its version), else the day the store first filed it, as aid/unconfirmed.py has it, and
it is in the period from `first` to `last`, both days included. Each figure is about those orders and what happened to them since,
whenever it happened:
- confirmed: the orders with at least one confirmation (a case that counts for the order: aid/order_reads.py and aid/review/history.py leave
  out a try-out, a cart and a case finished as replaced, so that the case that replaced it counts); of the others, left_out: those that the
  buyer's notes leave out of the list of orders without a confirmation (he noted that none is needed, or that every order up to a day is
  known, aid/order_reads.py), which would otherwise show every order that was sent before the aid was in use as one that never got a
  confirmation; not_yet: those that have waited no longer than the setting ask_wait_working_days, as that list counts the wait; the rest,
  `unconfirmed`, never got one. confirm_days is the middle value of the working days from the day an order was sent to the day of its
  first confirmation (Saturday, Sunday and the days of the setting non_working_days skipped: working_days_since of aid/unconfirmed.py);
- confirmations: every confirmation of those orders (an order can have two, the second a correction); compared: those whose comparison
  with the order is known; differed: those that differ from the order in at least one of four things, which in_price, in_date,
  in_quantity (a unit counts with it) and in_lines count each (history.py has the rules: a value that the document leaves out is no
  difference, and neither is the Incoterm);
- price_sums: the price differences that were taken over, one sum for each currency, since an order in another currency counts apart
  (the currency the order states; none is a group of its own). For each line of an order it is the last price taken over less the price
  before the first one was taken over, per piece (divided by the line's price basis) times the quantity of the line, signed: a supplier
  who raised a price and then lowered it again gives the net change, once, whether the buyer had entered the first change in Exact or
  not. What an undo undid, or what the buyer marked "Niet invoeren", is not counted (history.py). price_lines counts the lines in the
  sums, price_unvalued the lines with a price taken over whose quantity the case does not say (they are left out of the sums);
- late_lines and late_days: the lines whose confirmed delivery date is later than the date asked, and the middle value of the days they
  are later (a day counts as itself, a week as its Friday and a range as its last day, as the routing counts a date); a line counts by
  what the newest confirmation of the order says of it, so that a second confirmation that moves a date, or agrees with the order,
  replaces the first;
- questions, answered and answer_days: the questions the aid or the buyer sent to the supplier about those orders (a reminder is none),
  how many were answered, and the middle value of the working days from a question to its first answer.
based_on says for each figure how many orders it rests on, and `few` names the figures that rest on fewer than FEW orders but on at least
one: the file names them. The figures do not say whether the goods came on the confirmed day, since the assistant sees no receipts:
note gives that sentence, and html and the file say it.

html draws one row for each supplier and a cell for each figure, in the words of the language of `strings` (STRINGS of aid/review/i18n.py):
two lines in an ordinary row, so that a list of many suppliers can be read down. A supplier with fewer than FEW orders in the period is marked
once, by a word beside its number of orders; only the kinds of difference that occurred are named; and the line under the table says what
the word means and that a number of days is the middle value. Everything that comes from a file, the supplier's name above all, is escaped.
table gives the same figures for a
file for Excel (aid/review/excel_file.py): the titles of the columns, with a column for each currency, and a row for each supplier, the
counts and the sums as numbers; save writes that file, with the sentence of `note` under it.
"""
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from html import escape
from pathlib import Path
from typing import NamedTuple

from aid.messaging.working_days import WaitDays, wait_days
from aid.order_reads import latest_sent, notes, stored_orders
from aid.review import history
from aid.review.excel_file import folder_of, write_table
from aid.review.rows import ICONS
from aid.settings import Settings
from aid.unconfirmed import working_days_since

FEW = 5                                          # a figure that rests on fewer orders says so
BASES = ("confirmed", "confirm_days", "differed", "prices", "late", "asked", "answers")      # the figures that say how many orders they rest on
COLUMNS = ("supplier", "orders", "confirmed", "differed", "prices", "late", "questions")     # the columns of the HTML


class SupplierFigures(NamedTuple):
    """The figures of one supplier in a period (see the module docstring)."""
    supplier: str | None                         # None for the orders whose supplier the store does not name
    orders: int
    confirmed: int
    not_yet: int                                 # the orders without a confirmation that wait within the wait
    left_out: int                                # those that the buyer's notes leave out of the orders without a confirmation
    confirm_days: Decimal | None
    confirmations: int
    compared: int
    differed: int
    in_price: int
    in_date: int
    in_quantity: int
    in_lines: int
    price_sums: tuple[tuple[str | None, Decimal], ...]       # by currency, alphabetical, none last
    price_lines: int
    price_unvalued: int
    late_lines: int
    late_days: Decimal | None
    questions: int
    answered: int
    answer_days: Decimal | None
    based_on: dict[str, int]                     # for each of BASES, the orders the figure rests on
    skipped: int = 0                             # folders and files that could not be read, whose cases count nowhere (History.skipped)

    @property
    def unconfirmed(self) -> int:
        """The orders that got no confirmation, that the buyer left out of the list of them and that have waited longer than the wait."""
        return self.orders - self.confirmed - self.not_yet - self.left_out

    @property
    def few(self) -> tuple[str, ...]:
        """The figures (of BASES) that rest on at least one order and on fewer than FEW."""
        return tuple(name for name in BASES if 0 < self.based_on[name] < FEW)


def figures(store, cases_root: Path, settings: Settings, first: date, last: date, today: date | None = None) -> list[SupplierFigures]:
    """The figures of each supplier that was sent an order from `first` to `last` (see the module docstring); `today` is the day the wait
    of an order without a confirmation is counted to (the day of the clock by default). A store or a cases root that is not there holds
    nothing. Nothing is written."""
    first, last, today = _day(first), _day(last), _day(today) if today else _today()
    orders, _ = stored_orders(Path(store.root))
    marks = notes(Path(cases_root))
    by_order: dict[str, list[history.Facts]] = {}
    found = history.history(cases_root)
    for facts in found.cases:                    # oldest first, so that each order's confirmations are
        if facts.po_number:
            by_order.setdefault(facts.po_number, []).append(facts)
    tallies: dict[str | None, _Tally] = {}
    wait = wait_days(settings)
    for order in orders:
        sent = order.printed if order.printed is not None else order.filed
        if first <= sent <= last:
            left_out = marks.unneeded(order.po_number) or marks.known(latest_sent(order))
            tallies.setdefault(order.supplier, _Tally()).add(sent, by_order.get(order.po_number, []), wait, today, left_out)
    named = sorted(tallies, key=lambda name: (name is None, (name or "").casefold(), name or ""))
    return [tallies[name].figures(name)._replace(skipped=found.skipped) for name in named]


def _day(value: date | datetime) -> date:
    """The day of a date or of a time, so that a caller may give either as the first or the last day of a period."""
    return value.date() if isinstance(value, datetime) else value


def _today() -> date:
    """The day of the clock; a test puts its own here."""
    return date.today()


def middle(values: list[int]) -> Decimal | None:
    """The middle value of the numbers: the one in the middle of the sorted list, or the middle of the two in the middle; None for none."""
    ordered = sorted(values)
    if not ordered:
        return None
    half = len(ordered) // 2
    return Decimal(ordered[half]) if len(ordered) % 2 else Decimal(ordered[half - 1] + ordered[half]) / 2


class _Tally:
    """What the orders of one supplier add up to while figures goes through them."""

    def __init__(self):
        """Nothing counted yet."""
        self.orders = self.confirmed = self.not_yet = self.left_out = self.confirmations = self.compared = self.differed = 0
        self.differs = {"price": 0, "date": 0, "quantity": 0, "lines": 0}
        self.confirm_days: list[int] = []
        self.sums: dict[str | None, Decimal] = {}
        self.price_lines = self.price_unvalued = 0
        self.late: list[int] = []
        self.questions = self.answered = 0
        self.answer_days: list[int] = []
        self.rests = dict.fromkeys(("compared", "priced", "late", "asked", "answers"), 0)      # the orders each figure rests on

    def add(self, sent: date, cases: list[history.Facts], wait: WaitDays, today: date, left_out: bool) -> None:
        """Count one order sent on `sent` and its confirmations (`cases`, oldest first); `wait` is the wait with the days on which nobody
        works, and `left_out` says that the buyer's notes leave it out of the orders without a confirmation."""
        self.orders += 1
        if not cases:
            if left_out:
                self.left_out += 1
            elif working_days_since(sent, today, wait.off) <= wait:
                self.not_yet += 1
            return
        self.confirmed += 1
        self.confirm_days.append(working_days_since(sent, cases[0].opened.date(), wait.off))
        self.confirmations += len(cases)
        compared = [facts for facts in cases if facts.compared]
        self.compared += len(compared)
        self.rests["compared"] += bool(compared)
        for facts in compared:
            self.differed += bool(facts.differences)
            for kind in facts.differences:
                self.differs[kind] += 1
        self._prices(cases)
        days: dict[str, int] = {}                # by line of the order: what the newest confirmation that compares the line says of its date
        for facts in cases:
            days.update(facts.dates)
        late = [number for number in days.values() if number > 0]
        self.late += late
        self.rests["late"] += bool(late)
        asked = [question for facts in cases for question in facts.questions]
        answers = [working_days_since(question.sent.date(), question.answered.date(), wait.off) for question in asked
                   if question.answered is not None]
        self.questions += len(asked)
        self.answered += len(answers)
        self.answer_days += answers
        self.rests["asked"] += bool(asked)
        self.rests["answers"] += bool(answers)

    def _prices(self, cases: list[history.Facts]) -> None:
        """The prices taken over in the confirmations of the order: for each line, the last price less the price before the first, per
        piece times the quantity, in the currency of the order."""
        lines: dict[str, list[history.Price]] = {}
        for price in sorted((price for facts in cases for price in facts.prices), key=lambda price: price.at):
            lines.setdefault(price.line, []).append(price)
        for chain in lines.values():
            last = chain[-1]
            if last.quantity is None:
                self.price_unvalued += 1
                continue
            self.sums[last.currency] = self.sums.get(last.currency, Decimal(0)) + (last.new - chain[0].old) / last.basis * last.quantity
            self.price_lines += 1
        self.rests["priced"] += bool(lines)

    def figures(self, supplier: str | None) -> SupplierFigures:
        """What was counted, as the figures of the supplier."""
        sums = tuple(sorted(self.sums.items(), key=lambda found: (found[0] is None, found[0] or "")))
        based_on = {"confirmed": self.orders, "confirm_days": self.confirmed, "differed": self.rests["compared"], "prices": self.rests["priced"],
                    "late": self.rests["late"], "asked": self.rests["asked"], "answers": self.rests["answers"]}
        return SupplierFigures(supplier, self.orders, self.confirmed, self.not_yet, self.left_out, middle(self.confirm_days), self.confirmations, self.compared,
                               self.differed, self.differs["price"], self.differs["date"], self.differs["quantity"], self.differs["lines"], sums,
                               self.price_lines, self.price_unvalued, len(self.late), middle(self.late), self.questions, self.answered,
                               middle(self.answer_days), based_on)


# --- the HTML ---

def note(strings: dict[str, str]) -> str:
    """The sentence about what the figures do not hold: whether the goods came on the confirmed day."""
    return strings["figures_not_held"]


def html(found: list[SupplierFigures], strings: dict[str, str], first: date | None = None, last: date | None = None) -> str:
    """The figures as a table with a row for each supplier, and under it what could not be read and is not counted, then the sentence
    about what they do not hold, in the language of `strings`; with `first` and `last` the table says the period it is about. A
    line saying that no order was sent for no figures."""
    if not found:
        return f'<p class="ia-fig-none">{escape(strings["figures_sup_none"])}</p>'
    sentence = history.skipped_sentence(found[0].skipped, strings)
    skipped = f'<p class="ia-fig-note tone-attention">{ICONS["attention"]}<span>{escape(sentence)}</span></p>' if sentence else ""
    head = "".join(f'<th scope="col">{escape(strings[f"figures_sup:{name}"])}</th>' for name in COLUMNS)
    rows = []
    for one in found:
        name = one.supplier if one.supplier is not None else strings["figures_supplier_none"]
        cells = "".join(f'<td>{"".join(lines)}</td>' for lines in _cells(one, strings))
        rows.append(f'<tr><th scope="row">{escape(name)}</th>{cells}</tr>')
    period = ""
    if first is not None and last is not None:
        days = {name: f'<span class="ia-fig-nowrap">{day:%d-%m-%Y}</span>' for name, day in (("first", first), ("last", last))}
        period = f'<p class="ia-state ia-fig-period"><span>{escape(strings["figures_period"]).format(**days)}</span></p>'
    return (f'<div class="ia-fig">{period}<div class="ia-fig-scroll" tabindex="0"><table class="ia-table ia-fig-table ia-fig-sup">'
            f'<thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div><div class="ia-ov-foot">{skipped}{_key(found, strings)}'
            f'<p class="ia-fig-note">{escape(note(strings))}</p></div></div>')


def _key(found: list[SupplierFigures], strings: dict[str, str]) -> str:
    """The line under the table that says what the word beside a number of orders means and that a number of days is the middle value,
    each only when the table shows one; "" for neither."""
    said = []
    if any(one.orders < FEW for one in found):
        said.append(strings["figures_few_note"].format(n=FEW))
    if any(days is not None for one in found for days in (one.confirm_days, one.late_days, one.answer_days)):
        said.append(strings["figures_middle_note"])
    return f'<p class="ia-fig-key">{escape(" ".join(said))}</p>' if said else ""


def _cells(one: SupplierFigures, strings: dict[str, str]) -> list[list[str]]:
    """The lines of the cell of each of the columns after the supplier's name, as HTML."""
    def line(text: str) -> str:
        """A line of a cell."""
        return f'<div class="ia-fig-line">{escape(text)}</div>'

    def counted(key: str, number: int | Decimal, field: str) -> str:
        """The line for a number that has its own words for one ("figures_<key>_one" and "_many", with {<field>})."""
        if number == 1:
            return line(strings[f"figures_{key}_one"])
        written = _plain(number, strings) if isinstance(number, Decimal) else number
        return line(strings[f"figures_{key}_many"].format(**{field: written}))

    nothing = [line(strings["figures_zero"])]
    word = f' <span class="ia-fig-few">({escape(strings["figures_few"])})</span>' if one.orders < FEW else ""
    orders = [f'<div class="ia-fig-line">{one.orders}{word}</div>']
    confirmed = [line(strings["figures_of"].format(n=one.confirmed, m=one.orders))]
    if one.confirm_days is not None:
        confirmed.append(counted("after", one.confirm_days, "days"))
    if one.not_yet:
        confirmed.append(line(strings["figures_not_yet"].format(n=one.not_yet)))
    if one.left_out:
        confirmed.append(line(strings["figures_left_out"].format(n=one.left_out)))
    if one.unconfirmed and (one.not_yet or one.left_out):          # else "x of y" says it already
        confirmed.append(line(strings["figures_unconfirmed"].format(n=one.unconfirmed)))
    differed = []
    if one.compared:
        differed = [line(strings["figures_of"].format(n=one.differed, m=one.compared))]
        kinds = (("price", one.in_price), ("date", one.in_date), ("quantity", one.in_quantity), ("lines", one.in_lines))
        named = ", ".join(strings[f"figures_differ:{kind}"].format(n=count) for kind, count in kinds if count)
        if named:
            differed.append(line(named[0].upper() + named[1:]))
    if one.confirmations > one.compared:
        differed.append(line(strings["figures_not_compared"].format(n=one.confirmations - one.compared)))
    prices = [line(f"{_money(amount, strings)} {currency}".strip()) for currency, amount in one.price_sums]
    if one.price_lines:
        prices.append(counted("price_lines", one.price_lines, "n"))
    if one.price_unvalued:
        prices.append(line(strings["figures_price_unvalued"].format(n=one.price_unvalued)))
    late = nothing
    if one.late_lines:
        late = [counted("lines", one.late_lines, "n"), counted("later", one.late_days, "days")]
    questions = nothing
    if one.questions:
        questions = [line(strings["figures_asked"].format(n=one.questions, m=one.answered))]
        if one.answer_days is not None:
            questions.append(counted("after", one.answer_days, "days"))
    return [orders, confirmed, differed or nothing, prices or nothing, late, questions]


def _plain(number: Decimal, strings: dict[str, str]) -> str:
    """A number as the language writes it, without a decimal part when it has none ("3", "2,5")."""
    return format(number.normalize(), "f").replace(".", strings["figures_decimal"])


def _money(amount: Decimal, strings: dict[str, str]) -> str:
    """An amount with its sign and two decimals ("+35,00", "-5,00", "0,00")."""
    rounded = amount.quantize(Decimal("0.01"), ROUND_HALF_UP)
    return f"{'+' if rounded > 0 else ''}{rounded}".replace(".", strings["figures_decimal"])


# --- the table for a file ---

def table(found: list[SupplierFigures], strings: dict[str, str]) -> tuple[list[str], list[list]]:
    """The titles of the columns and a row for each supplier, to write as a file for Excel: the counts, the middle values and the sums
    as numbers (a sum in the column of its currency, a cell empty where a supplier has none), and the figures that rest on fewer than
    FEW orders by name in the last column."""
    currencies = sorted({currency for one in found for currency, _ in one.price_sums}, key=lambda currency: (currency is None, currency or ""))
    head = [strings[f"figures_csv:{name}"] for name in ("supplier", "orders", "confirmed", "not_yet", "left_out", "confirm_days", "confirmations",
                                                         "compared", "differed", "in_price", "in_date", "in_quantity", "in_lines")]
    head += [strings["figures_csv:price_sum"].format(currency=currency) if currency is not None else strings["figures_csv:price_sum_bare"]
             for currency in currencies]
    head += [strings[f"figures_csv:{name}"] for name in ("price_lines", "price_unvalued", "late_lines", "late_days", "questions", "answered",
                                                          "answer_days", "few")]
    rows = []
    for one in found:
        sums = dict(one.price_sums)
        rows.append([one.supplier if one.supplier is not None else strings["figures_supplier_none"], one.orders, one.confirmed, one.not_yet,
                     one.left_out, one.confirm_days, one.confirmations, one.compared, one.differed, one.in_price, one.in_date, one.in_quantity, one.in_lines,
                     *(sums[currency].quantize(Decimal("0.01"), ROUND_HALF_UP) if currency in sums else None for currency in currencies),
                     one.price_lines, one.price_unvalued, one.late_lines, one.late_days, one.questions, one.answered, one.answer_days,
                     "; ".join(strings[f"figures_fig:{name}"] for name in one.few)])
    return head, rows


def save(cases_root: Path, found: list[SupplierFigures], strings: dict[str, str], first: date, last: date) -> Path:
    """The table of the figures as a file for Excel in the folder of the overviews under the cases root (aid/review/excel_file.py), with an
    empty line and under it how many cases could not be read, if any, and the sentence about what the figures do not hold, named by the
    language and the period,
    "leveranciers-2026-01-01-2026-12-31.csv"; a file of that name is replaced. Raises OSError (a PermissionError while Excel holds the
    file) when it cannot be written, and then there is no new file."""
    head, rows = table(found, strings)
    name = f"{strings['figures_file:suppliers']}-{first:%Y-%m-%d}-{last:%Y-%m-%d}.csv"
    sentence = history.skipped_sentence(found[0].skipped if found else 0, strings)
    return write_table(folder_of(cases_root), name, head, [*rows, [], *([[sentence]] if sentence else []), [note(strings)]])
