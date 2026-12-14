"""The help that stands beside a point of the review page (package P31, part 12c of its plan, rows 4.14, 4.28 and 4.38 of the table of
its design; the page draws it, aid/review/page.py). It does not import the page library, nor the view or the page, so that it is tested
on its own (aid/tests/test_point_help.py). The help only adds to what the page shows: no setting turns it on or off, and a fault of its
reading means no help, never a fault of the page. Three kinds of point have it, by the reason of the point (kind_of):

"history", a point "price above threshold" (R05 of aid/routing.py, row 4.14): the other prices that the aid knows of the point's
article, so that the buyer decides faster whether the supplier's price is a change or the price it has always been. help_of gives
them, as a History for each such point, each price as an Earlier with its day and where it comes from, oldest first:
- "order": a version of the purchase order that the PO store holds, other than the one the case was compared with (whose price is the
  value the point shows already), by the date the PO prints (version_date), else the day the store filed it; "look" is the same for a
  look from an export (a look prints no date), with the name of the export as its detail. The price is the line's net price per the
  price basis of the point's PO line (price_per), found by the article's item code, which the routing context of the case holds for
  the point's line; a print that holds the article on several lines is read only when one of them has the point's line number, and a
  print that has no such line gives nothing;
- "ticked", "seen", "seen_export" and "written": an article price that the list "In Exact invoeren" holds as entered or seen
  (aid/execution/by_hand.py), by the day of the mark and how the aid knows it (entered_source: ticked by the buyer, seen in version n
  of the order, seen in an export from Exact, put into Exact by the aid through a route). Only a change that counts for the supplier
  of the case does, as current_prices of aid/pricelist.py counts it: one of the cases that were marked names the supplier, or names
  none and the supplier's stored prices hold the article; a change that was only prepared, one the buyer dropped, one a try-out asked
  and one another supplier's case entered do not;
- "list": the supplier's purchase price of the tab "Prijslijst", the price in the stored export of articles (stored_prices) with the
  day it was stored and the name of its file; and "list_now" when the entered prices make the price that the aid knows now
  (current_prices) another one, without a day.
At most MOST of the versions, looks and entered prices are given, the newest, with how many older ones are left out (History.left_out);
the lines of the price list always stand. A point that has no other price has no history.

"lead_time" and "address", a point "no lead time known for the supplier" (R03, row 4.28) and one "no address for the supplier" (the
pipeline, row 4.38): the supplier's lead time or e-mail address, which the settings do not hold, saved from the case with one press.
save_lead_time and save_address save it as the supplier form of the settings tab saves a supplier (aid/review/buyer_settings.py):
the six supplier settings are built with supplier_update from the settings the file holds inside the lock of update_settings_file
(aid/settings.py), the supplier named as the case names it (the name the order gave, which is the key the aid looks it up by) and
only the setting that changed handed to the file, so that every other key of the file keeps its bytes and a save that changes
nothing writes nothing ("unchanged"). The number of days is a whole number from 0 to 365 and the address one by the rule of the
settings (is_address); a text that is neither is "refused" with the problem of the supplier form in the language, and nothing typed
is "empty": the supplier form takes a value away when its field is empty, and this press never does. A file that cannot be read or
written is "failed", with the class of its error and never a value. offered says whether the settings still lack the value.

earlier_html and help_html give the HTML of the fold of the other prices and of the line above a field, each escaped, so that a name,
a file's name or an address stays text."""
from datetime import date, datetime
from decimal import Decimal
from html import escape
from pathlib import Path
from typing import NamedTuple

from aid.case import Case
from aid.comparison import net_unit_price
from aid.execution.by_hand import ARTICLE_KIND, EXPORT, FOLDER, changes, prepared_rows
from aid.execution.exact_route import WRITTEN
from aid.pipeline import UNADDRESSED
from aid.po_store import PoStore, PoVersion
from aid.pricelist import StoredPrices, _counts_for, current_prices, stored_prices, supplier_named
from aid.review.buyer_settings import supplier_changes, supplier_shown, supplier_update
from aid.review.i18n import STRINGS
from aid.routing import CaseContext
from aid.schema import DocLine
from aid.settings import Settings, update_settings_file

PRICE_POINT = "price above threshold"            # the reason of a point that gets the other prices of its article (R05 of aid/routing.py)
NO_LEAD_TIME = "no lead time known for the supplier"     # the reason of a point that gets a field for the lead time (R03)
NO_ADDRESS = UNADDRESSED                         # the reason of a point that gets a field for the address (aid/pipeline.py)
KINDS = {PRICE_POINT: "history", NO_LEAD_TIME: "lead_time", NO_ADDRESS: "address"}
MOST = 10                                        # the most versions, looks and entered prices a history gives
_ENTERED = ("entered", "seen")                   # the states of a change of the list that Exact holds


class Earlier(NamedTuple):
    """One price of an article that the aid knows from elsewhere (see the module docstring)."""
    price: str                                   # in normal form, "12.50"
    day: date | None                             # the day it dates from; None for the price the aid knows now
    source: str                                  # "order", "look", "ticked", "seen", "seen_export", "written", "list" or "list_now"
    detail: str                                  # the version ("order", "seen"), the name of the export ("look", "list"), else ""


class History(NamedTuple):
    """The other prices of the article of one point, oldest first, and how many older versions, looks and entered prices were left
    out because there are more than MOST."""
    entries: tuple[Earlier, ...]
    left_out: int


class PointHelp(NamedTuple):
    """What the page keeps of the help of a case: its supplier as the order names it (None when it names none), the address of the
    e-mail its confirmation came in (Case.sender, kept with the setting sender_as_supplier_address of package P26; None when it kept
    none) and the history of each point "price above threshold", by item id, left out when there is none."""
    supplier: str | None
    sender: str | None
    earlier: dict[str, History]


class Saved(NamedTuple):
    """What a save did: "saved" (written; `settings` are the settings the file then holds), "unchanged" (the settings hold the value
    already; nothing written, `settings` as the file holds them), "empty" (nothing typed), "refused" (`problems`: the problem of each
    refused value, keyed "supplier_lead_time" or "supplier_email", in the language), "conflict" (the settings hold another value
    than the one the press was offered with, `held` as the supplier form shows it; nothing written) or "failed" (`error`: the class
    of the error of a file that could not be read or written)."""
    status: str
    settings: Settings | None = None
    problems: dict[str, str] = {}
    error: str | None = None
    held: str = ""


class _Print(NamedTuple):
    """A print of the purchase order in the store with the name of its folder: "v2", the second version, or "e1", the first look."""
    version: PoVersion
    folder: str


class _Problems(Exception):
    """A value of a save that the supplier form's rules refuse, raised inside the lock of the settings file so that nothing is written."""

    def __init__(self, problems: dict[str, str]):
        super().__init__(problems)
        self.problems = problems


def kind_of(reason: str) -> str | None:
    """The kind of help a point of that reason has: "history", "lead_time" or "address"; None for any other reason."""
    return KINDS.get(reason)


# --- row 4.14: the other prices of the article ---

def help_of(case: Case, rows, supplier: str | None, store: PoStore, cases_root: Path) -> PointHelp:
    """The help of the case (see the module docstring): `rows` are the rows of the case's points (the page's FlagRow: item_id,
    reason, line), `supplier` the case's supplier as its result names it, `store` the PO store as it is now and `cases_root` the
    folder of the cases, under which the list "In Exact invoeren" and the stored article prices are kept. Reading what a history is
    made of never raises: what cannot be read is left out."""
    earlier: dict[str, History] = {}
    points = [row for row in rows if kind_of(row.reason) == "history"]
    if points:
        context = _context(case)
        prints = _prints(case, context, store)
        cases_root, held = Path(cases_root), _stored(cases_root)
        name = supplier_named(supplier, held)
        stored, asked, now, known = held.get(name), _asked(cases_root), _now(cases_root, supplier or "", name in held), {}
        for row in points:
            code = context.po_item_code.get(row.line) if context is not None else None
            if not code:
                continue
            basis = context.po_basis.get(row.line, "1")
            older = [entry for entry in (_order(one, code, row.line, basis, store, case.po_number) for one in prints) if entry is not None]
            older += _entered(asked, code, name or supplier or "", stored, cases_root, known)
            older.sort(key=_when)
            left = max(len(older) - MOST, 0)
            entries = older[len(older) - min(MOST, len(older)):] + _listed(stored, now, code)
            entries.sort(key=_when)
            if entries:
                earlier[row.item_id] = History(tuple(entries), left)
    return PointHelp(supplier or None, case.sender, earlier)


def price_per(line: DocLine, basis: str) -> str | None:
    """The line's net price per `basis` units, in normal form: its net price if it states one, else its unit price less its discount,
    converted from the line's own price basis (per one when it states none) to `basis` and rounded half up to the places the line
    prints, at least two (net_unit_price of aid/comparison.py). None for a line that states no price, or one that is no number."""
    if line.price_basis.value is None:
        line = line.model_copy(update={"price_basis": line.price_basis.model_copy(update={"value": "1"})})
    printed = line.net_price.value if line.net_price.value is not None else line.unit_price.value
    if printed is None:
        return None
    try:
        price = net_unit_price(line, basis, max(2, -Decimal(printed).as_tuple().exponent))
    except (ArithmeticError, ValueError, TypeError):
        return None
    return None if price is None else format(price, "f")


def entered_source(state: str, marked_by: str | None) -> tuple[str, str]:
    """How the aid knows an article price of the list "In Exact invoeren" that is entered or seen, as (source, detail): "seen" in
    version n of the order (detail n), "seen_export" in an export from Exact, "written" for a change the aid put into Exact through a
    route, else "ticked", by the buyer."""
    if state == "seen":
        return ("seen_export", "") if marked_by == EXPORT else ("seen", (marked_by or "").removeprefix("version "))
    return ("written", "") if marked_by == WRITTEN else ("ticked", "")


def _context(case: Case) -> CaseContext | None:
    """The routing context of the case as its step 06 holds it; None for a case without it or whose step cannot be read."""
    try:
        return CaseContext.model_validate(case.read_step("route")["context"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _prints(case: Case, context: CaseContext | None, store: PoStore) -> list[_Print]:
    """The versions and the looks of the case's order that the store holds, but the one the case was compared with: that one by the
    sha256 of its file as step 01 holds it, else by its number when it is a version; [] for a case without an order and for a store
    that cannot say."""
    if context is None or not case.po_number:
        return []
    try:
        versions = case.read_step("po_versions")["versions"]
        selected = next((one.get("sha256") for one in versions if one.get("version") == context.version), None)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        selected = None
    try:
        found = [_Print(one, f"v{one.version}") for one in store.versions(case.po_number)]
        found += [_Print(look, f"e{n}") for n, look in enumerate(store.snapshots(case.po_number), 1)]
    except (OSError, ValueError):
        return []
    return [one for one in found if not (one.version.sha256 == selected if selected is not None else one.folder == f"v{context.version}")]


def _order(one: _Print, code: str, line_id: str, basis: str, store: PoStore, po_number: str) -> Earlier | None:
    """The price of the article in a print of the order, with its day and its source; None when the print does not hold the article
    on one line it can tell (see the module docstring) or the line states no price."""
    lines = [line for line in one.version.document.lines if line.item_code.value == code]
    if len(lines) > 1:
        lines = [line for line in lines if line.line_id == line_id]
    if len(lines) != 1 or (price := price_per(lines[0], basis)) is None:
        return None
    day = _day(one.version.version_date)
    if day is None:
        try:
            day = store.filed_at(po_number, one.folder).date()
        except (OSError, ValueError):
            day = None
    if one.folder.startswith("v"):
        return Earlier(price, day, "order", str(one.version.version))
    return Earlier(price, day, "look", Path(one.version.pdf_path).name)


def _asked(cases_root: Path) -> tuple[list, dict[str, str]]:
    """The changes of the list "In Exact invoeren" and the case that asked each row of an article price, by its entry id; ([], {}) for
    a list that cannot be read."""
    prepared = Path(cases_root) / FOLDER
    try:
        return changes(prepared)[0], {row.entry_id: row.case_id for row in prepared_rows(prepared, (ARTICLE_KIND,))}
    except (OSError, ValueError):
        return [], {}


def _entered(asked: tuple[list, dict[str, str]], code: str, supplier: str, stored: StoredPrices | None, cases_root: Path,
             known: dict[str, str | None]) -> list[Earlier]:
    """The article prices of `code` on the list that are entered or seen and count for the supplier (see the module docstring).
    `known` keeps the supplier of each case looked up, for the next call."""
    found, by_entry = asked
    entries = []
    for change in found:
        if (change.kind != ARTICLE_KIND or change.tryout or change.article_code != code or change.state not in _ENTERED
                or change.new_value is None or not change.marked_at):
            continue
        cases = dict.fromkeys(by_entry[entry_id] for entry_id in change.marked_ids if entry_id in by_entry)
        if not _counts_for(cases, code, supplier, stored.prices if stored is not None else {}, cases_root, known):
            continue
        source, detail = entered_source(change.state, change.marked_by)
        entries.append(Earlier(change.new_value, _stamp(change.marked_at), source, detail))
    return entries


def _listed(one: StoredPrices | None, now: dict[str, str], code: str) -> list[Earlier]:
    """The supplier's purchase price of the article on the tab "Prijslijst": the stored price of the supplier's export (`one`), and
    the price now (`now`, current_prices) when the entered prices make it another one; none for a supplier without stored prices or
    whose export lacks the article."""
    if one is None or code not in one.prices:
        return []
    entries = [Earlier(one.prices[code], _stamp(one.stored_at), "list", one.file)]
    if code in now and not _same(now[code], one.prices[code]):
        entries.append(Earlier(now[code], None, "list_now", ""))
    return entries


def _now(cases_root: Path, supplier: str, stored: bool) -> dict[str, str]:
    """The supplier's purchase prices as the aid knows them now (current_prices); {} for a supplier without stored prices and for a
    list that cannot be read."""
    try:
        return current_prices(cases_root, supplier)[0] if stored else {}
    except (OSError, ValueError):
        return {}


def _stored(cases_root: Path) -> dict[str, StoredPrices]:
    """The stored article prices, supplier by supplier; {} for a file that cannot be read."""
    try:
        return stored_prices(Path(cases_root))
    except (OSError, ValueError):
        return {}


def _when(entry: Earlier) -> tuple[bool, date]:
    """The order of the other prices: by day, oldest first, a price without a day (the price now) last; stable, so that two prices
    of one day keep the order they were found in."""
    return entry.day is None, entry.day or date.min


def _day(text: str | None) -> date | None:
    """The day of a date in normal form (the date a PO prints); None for none, or for a date that is no day."""
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


def _stamp(text: str) -> date | None:
    """The day of a time as the aid's files write it ("2026-11-04T10:00:00"); None when it is no time."""
    try:
        return datetime.fromisoformat(text).date()
    except ValueError:
        return None


def _same(one: str, other: str) -> bool:
    """Whether two prices are one number ("12.5" and "12.50")."""
    try:
        return Decimal(one) == Decimal(other)
    except ArithmeticError:
        return one == other


def earlier_html(history: History | None, language: str) -> str:
    """The closed fold under a point's values that lists the other prices of its article, as HTML in the language, or "" for a point
    without any: the summary names how many there are, and each price is a line "12,50 · inkooporder, versie 1, 19-10-2026" with the
    price in the form of the language (a decimal comma in Dutch, a point in English), where it comes from and its day as dd-mm-yyyy
    in both. A sentence at the end says how many older prices are left out. Every text is escaped."""
    if history is None or not history.entries:
        return ""
    strings = STRINGS[language]
    lines = [f"<li>{escape(_line(entry, strings, language))}</li>" for entry in history.entries]
    if history.left_out:
        lines.append(f'<li class="ia-earlier-more">{escape(strings["earlier_more"].format(n=history.left_out))}</li>')
    title = strings["earlier_title"].format(n=len(history.entries))
    return f'<details class="ia-point-earlier"><summary>{escape(title)}</summary><ul>{"".join(lines)}</ul></details>'


def _line(entry: Earlier, strings: dict[str, str], language: str) -> str:
    """One of the other prices in words in the language."""
    price = entry.price.replace(".", ",") if language == "nl" else entry.price
    day = f", {entry.day:%d-%m-%Y}" if entry.day is not None else ""
    return strings[f"earlier:{entry.source}"].format(price=price, version=entry.detail, file=entry.detail, day=day,
                                                      tab=strings["hand_tab"], list_tab=strings["pricelist_tab"])


# --- rows 4.28 and 4.38: the supplier's lead time and address ---

def offered(kind: str, supplier: str | None, settings: Settings) -> bool:
    """Whether the field of that kind ("lead_time" or "address") is still offered for the supplier: the settings hold no lead time
    (a lead time of 0 days is one), or no address, for the supplier as the case names it."""
    if not supplier:
        return False
    return supplier not in settings.supplier_lead_times if kind == "lead_time" else not settings.supplier_emails.get(supplier)


def help_html(kind: str, supplier: str, sender: str | None, language: str) -> str:
    """The line above the field of a point "no lead time known for the supplier" ("lead_time") or "no address for the supplier"
    ("address"), as HTML in the language: it names the supplier and what to do, and for an address, when the case kept the sender of
    the e-mail its confirmation came in, says that the field holds it. Escaped."""
    key = "help_lead_text" if kind == "lead_time" else "help_address_text_sender" if sender else "help_address_text"
    return f'<p class="ia-help-text">{escape(STRINGS[language][key].format(supplier=supplier))}</p>'


def save_lead_time(settings_file: Path, supplier: str, text: str | None, language: str, expected: str = "") -> Saved:
    """Save the lead time in days that `text` gives into supplier_lead_times for the supplier, while the settings hold `expected`
    ("" for none) as its lead time (see the module docstring)."""
    return _save(settings_file, supplier, "lead_time", text, language, expected)


def save_address(settings_file: Path, supplier: str, text: str | None, language: str, expected: str = "") -> Saved:
    """Save the e-mail address that `text` gives into supplier_emails for the supplier, while the settings hold `expected` ("" for
    none) as its address (see the module docstring)."""
    return _save(settings_file, supplier, "email", text, language, expected)


def _save(settings_file: Path, supplier: str, part: str, text: str | None, language: str, expected: str = "") -> Saved:
    """The save of one part of the supplier form ("lead_time" or "email") of one supplier, as the settings tab saves a supplier
    (supplier_update and supplier_changes of aid/review/buyer_settings.py), built from the settings the file holds inside the lock
    of update_settings_file; only the setting that changes goes to the file. The value the settings hold for the part must be
    `expected` (the value the row was offered with), else nothing is written and the answer is "conflict": a value saved meanwhile
    by the buyer elsewhere is never overwritten without his seeing it. A typed text that equals the value held is "unchanged"."""
    typed = text.strip() if isinstance(text, str) else ""
    if not typed:
        return Saved("empty")
    if not isinstance(supplier, str) or not supplier.strip():
        return Saved("failed", error="ValueError")
    unchanged: list[bool] = []
    conflict: list[str] = []

    def build(held: Settings) -> dict:
        shown = supplier_shown(held, supplier)
        changed = supplier_changes({**shown, part: typed}, shown)      # the form as it was filled, with the one part typed
        if not changed:
            unchanged.append(True)
            return {}
        values, problems = supplier_update(held, supplier, changed, language, chosen=True)      # the name as the case names it
        if problems:
            raise _Problems(problems)
        written = {field: value for field, value in values.items() if value != getattr(held, field)}
        if not written:                                       # the same value written otherwise ("09" for 9)
            unchanged.append(True)
        elif str(shown[part]).strip() != (expected or "").strip():
            conflict.append(str(shown[part]))                 # another value than the one the row was offered with: not overwritten
            return {}
        return written

    try:
        settings = update_settings_file(settings_file, build)
    except _Problems as refused:
        return Saved("refused", problems=refused.problems)
    except (OSError, ValueError) as error:
        return Saved("failed", error=type(error).__name__)
    if conflict:
        return Saved("conflict", settings, held=conflict[0])
    return Saved("unchanged" if unchanged else "saved", settings)
