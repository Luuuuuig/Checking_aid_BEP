"""The tab "In Exact invoeren" with a row per order, while the switch hand_helpers is on (aid/settings.py): everything the buyer does in
Exact for an order stands together, in the order in which one works. This module gives the data of those orders, build; the table that shows
them is orders_table of aid/review/enter.py, and the page (aid/review/page.py) joins the two. It reads <cases_root>/prepared and writes
nothing but through attach_marks and attach_folder.

A block is an order: its number, its supplier and the day of its newest confirmation, then its steps, each one tick box: the open changes
of its lines (line, item code, kind, old and new value, the copy buttons of hand_list, the first and the last working day of a week or a
range), an article price that a case of the order asked, then the steps of its confirmation, "Bevestiging bijvoegen: <the copy's name>"
with the path of the copy in the folder of the ready PDFs (aid/execution/attach_folder.py) and "Status op Bevestigd zetten", and, while
the order has changes, that it is processed in Exact afterwards ("Verrichten"). An order with only a confirmation is a block as well. An
article price that a price list asked (no order) stands in a block of its own at the end, under the name of the list. The authorization
hint of an order stands in its block. The blocks come in this order: orders with open changes by order number (numbers as numbers), then
orders with only a confirmation, the oldest confirmation first, then the price lists, the newest first.

Values. A change's tick has its value as in hand_list (entry ids joined by "+"); the two steps have "attach:<entry id>" and "status:<entry
id>" (aid/execution/attach_marks.py), carried by the same hidden group of the page. A step stays on the list until it is ticked, for
STEP_DAYS (45) days at most from the newest row of its case; then it leaves, and for FADED_DAYS (14) more days one line says how many
left unticked. What was ticked is a handled row (done_rows) with the changes. Nothing here is read by the comparison.
"""
from datetime import datetime
from pathlib import Path, PureWindowsPath
from typing import NamedTuple

from aid.case import load_case
from aid.comparison import date_span
from aid.execution import attach_folder, attach_marks
from aid.execution.by_hand import ADD_KIND, ARTICLE_KIND, Change
from aid.review import hand_list, hand_missed
from aid.review.i18n import STRINGS

STEP_DAYS = 45                                   # how long an unticked step stays on the list, in place of the 7 days of the table
FADED_DAYS = 14                                  # how long the line of the steps that left unticked stays
HANDLED_DAYS = hand_list.DONE_DAYS               # how long a ticked step shows among the handled rows
_WEEKDAYS = {"nl": ("ma", "di", "wo", "do", "vr", "za", "zo"), "en": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")}


class Confirmations(NamedTuple):
    """The confirmations to attach as the blocks see them: the rows with a step still open (each a hand_list.confirmation_rows dict with
    "steps", the open steps as (kind, entry id)), the rows with a step ticked in the last 14 days (with "ticked", as (kind, entry id,
    the time of the tick)), and how many left the list unticked in the last 14 days."""
    open: list[dict]
    handled: list[dict]
    faded: int


def confirmation_state(prepared: Path, now: datetime) -> Confirmations:
    """Read the confirmations (hand_list.confirmation_rows, without the try-outs) and the ticks of their steps (attach_marks): a row is
    open while its newest row is at most STEP_DAYS old and a step is unticked, "alleen bijvoegen" rows having the attach step alone, and
    a status that is prepared later bringing the row back with the status alone. A step counts as ticked when the entry id of any of
    the merged rows of the confirmation is ticked."""
    ticks = attach_marks.done(prepared)
    open_, handled, faded = [], [], 0
    for item in hand_list.confirmation_rows(prepared, now, STEP_DAYS + FADED_DAYS):
        if item.get("tryout"):
            continue
        wanted = [("attach", item["entry_ids"]), *([("status", item["status_entry_ids"])] if item["set_status"] else [])]
        steps = [(kind, ids[0]) for kind, ids in wanted if not any(entry in ticks for entry in ids)]
        ticked = [(kind, next(entry for entry in ids if entry in ticks), ticks[next(entry for entry in ids if entry in ticks)])
                  for kind, ids in wanted if any(entry in ticks for entry in ids)]
        # steps that were ticked on an entry of an older row, as every merged row of the status counts
        if ticked and any(hand_list._within(at, now, HANDLED_DAYS) for _, _, at in ticked):
            handled.append({**item, "ticked": ticked})
        if not steps:
            continue
        if hand_list._within(item["at"], now, STEP_DAYS):
            open_.append({**item, "steps": steps})
        else:
            faded += 1
    return Confirmations(open_, handled, faded)


def open_step_count(prepared: Path, now: datetime) -> int:
    """The number of open steps, read from the files, for the number in the tab's label (steps_in)."""
    return steps_in(confirmation_state(prepared, now))


def steps_in(state: Confirmations) -> int:
    """The number of open steps as the list shows them; the status of an order counts once for all its confirmations."""
    return sum(kind != "status" for item in state.open for kind, _ in item["steps"]) + len(status_values(state))


def status_values(state: Confirmations) -> dict[str, str]:
    """The one value of the status step of each order: the status of every open confirmation of that order, joined by "+"."""
    found: dict[str, list[str]] = {}
    for item in state.open:
        found.setdefault(item["po_number"], []).extend(attach_marks.value(kind, entry_id) for kind, entry_id in item["steps"] if kind == "status")
    return {number: "+".join(values) for number, values in found.items() if values}


def step_choices(state: Confirmations, cases_root: Path, language: str) -> list[tuple[str, str]]:
    """The tick boxes of the open steps for the hidden group of the page: (label, value), as the blocks name them."""
    strings = STRINGS[language]
    found = []
    statuses = status_values(state)
    for item in state.open:
        title = _order_title(item["po_number"], _supplier_of(item, cases_root), strings)
        for kind, entry_id in item["steps"]:
            value = attach_marks.value(kind, entry_id) if kind == "attach" else statuses.pop(item["po_number"], None)
            if value is not None:
                found.append((f"{title}, {_step_label(kind, item, strings)}", value))
    return found


def _step_label(kind: str, item: dict, strings: dict[str, str]) -> str:
    """The words of a step: "bevestiging bijvoegen: <file>" or "status op Bevestigd zetten"."""
    return f"{strings['blk_attach']} {item['file']}" if kind == "attach" else strings["blk_status"]


def _supplier_of(item: dict, cases_root: Path) -> str:
    """The supplier of a confirmation row as its case's result names it; "" for none."""
    return hand_list._case_supplier(item["case_id"], cases_root) or ""


def _order_title(number: str, supplier: str, strings: dict[str, str]) -> str:
    """"Inkooporder 250108 (S08)", as the tick boxes of the list name an order."""
    return strings["hand_block_po"].format(number=number, supplier=supplier) if supplier else strings["hand_block_po_alone"].format(number=number)


def wanted_copies(state: Confirmations, cases_root: Path) -> list[attach_folder.Want]:
    """The files to have in the folder of the ready PDFs: one for each open attach step."""
    wants = []
    for item in state.open:
        if any(kind == "attach" for kind, _ in item["steps"]):
            wants.append(attach_folder.Want(item["entry_id"], _source_of(item, cases_root), item["po_number"], _supplier_of(item, cases_root),
                                            item["file"]))
    return wants


def _order_of(change: Change, cases_root: Path) -> str:
    """The order a change stands in: the PO number of its newest row; for an article price a price list asked last, the order of the
    newest case among those that asked it that is a case folder (a confirmation asked it too), else "" (the price list's block)."""
    if change.po_number or change.kind != ARTICLE_KIND:
        return change.po_number
    for case_id in reversed(change.case_ids):
        if hand_list.list_of(case_id) is None and hand_list._is_case(Path(cases_root), case_id):
            try:
                return load_case(Path(cases_root), case_id).po_number or ""
            except (OSError, ValueError):
                continue
    return ""


def _source_of(item: dict, cases_root: Path) -> Path:
    """The file of a confirmation to copy: its copy in the input folder of its case under the cases folder as it is now (so that a data
    folder that was moved still finds it), else the path the row holds."""
    own = Path(cases_root) / item["case_id"] / "input" / item["file"]
    return own if own.is_file() else Path(item["path"]) if item["path"] else own


# --- the data of the blocks ---

class Block(NamedTuple):
    """One block: its id ("po:<number>" or "list:<case id>"), its title (the order's heading as the tick boxes name it, or the price list's
    name), the supplier, the hint of the authorization ("" for none), the day of its newest confirmation (yyyy-mm-dd, "" for none), the
    search text, and its steps: dicts of kind "change", "article", "attach" or "status"."""
    id: str
    number: str
    title: str
    supplier: str
    hint: str
    date: str
    search: str
    steps: list[dict]
    tryout: bool = False


def build(open_: list[Change], found: list[Change], store, cases_root: Path, prepared: Path, language: str, now: datetime,
          doubted=None, state: Confirmations | None = None) -> list[Block]:
    """The blocks of the open changes and open steps (see the module docstring), in the order in which one works."""
    strings = STRINGS[language]
    state = state or confirmation_state(prepared, now)
    earlier = hand_list.last_prices(found)
    listed = hand_list.blocks(open_, store, cases_root, language, doubted, earlier, hand_missed.changed_today(found, now))
    rows = {row["value"]: row for row in hand_list.table_rows(listed, open_, store, cases_root, language, earlier)}
    by_value = {"+".join(change.ids): change for change in open_}
    lists = {value: (case_id, label) for label, case_id, values in hand_list.price_lists(open_, cases_root, language) for value in values}
    hints = {block_id: heading.partition("\n")[2] for block_id, heading, _ in listed}
    copies = attach_folder.copies(cases_root)
    orders: dict[str, dict] = {}
    price_lists: dict[str, dict] = {}
    for _, _, block_rows in listed:
        for _, value in block_rows:
            row, change = rows.get(value), by_value.get(value)
            if row is None or change is None:
                continue
            order = _order_of(change, cases_root)
            if change.kind == ARTICLE_KIND and not order:
                case_id, label = lists.get(value, ("", strings["hand_block_articles"]))
                entry = price_lists.setdefault(case_id or "articles", {"label": label, "supplier": row["supplier"], "steps": [], "case": case_id})
                entry["steps"].append(_change_step(row, change, language, strings, article=True))
                continue
            entry = orders.setdefault(order, {"supplier": row["supplier"], "steps": [], "changes": 0, "confirmed": ""})
            entry["supplier"] = entry["supplier"] or row["supplier"]
            entry["steps"].append(_change_step(row, change, language, strings, article=change.kind == ARTICLE_KIND))
            entry["changes"] += change.kind != ARTICLE_KIND
    statuses = status_values(state)
    for item in state.open:
        entry = orders.setdefault(item["po_number"], {"supplier": "", "steps": [], "changes": 0, "confirmed": ""})
        entry["supplier"] = entry["supplier"] or _supplier_of(item, cases_root)
        entry["confirmed"] = max(entry["confirmed"], item["date"])
        for kind, entry_id in item["steps"]:
            value = attach_marks.value(kind, entry_id) if kind == "attach" else statuses.pop(item["po_number"], None)
            if value is None:                    # the status of this order stands already: one step for all its confirmations
                continue
            step = {"kind": kind, "value": value, "file": item["file"]}
            if kind == "attach":
                made = copies.get(item["entry_id"])
                step |= {"name": made.name if made else item["file"],
                         "path": str(made) if made else str(PureWindowsPath(item["path"])), "copied": made is not None}
            entry["steps"].append(step)
    blocks = []
    for number, entry in orders.items():
        title = _order_title(number, entry["supplier"], strings)
        for step in entry["steps"]:
            if step["kind"] in ("attach", "status"):
                step["label"] = f"{title}, {_step_label(step['kind'], step, strings)}"
        steps = _sorted(entry["steps"])
        tryout = all(step.get("tryout") for step in steps)              # try-out documents only: nothing of it goes into Exact
        blocks.append(Block(f"{hand_list.PO_BLOCK}{number}", number, title, entry["supplier"], hints.get(f"{hand_list.PO_BLOCK}{number}", ""),
                            entry["confirmed"], _search(number, entry["supplier"], steps),
                            steps + ([{"kind": "then"}] if entry["changes"] and not tryout else []), tryout))
    blocks.sort(key=lambda block: (_waits_only(block), block.date if _waits_only(block) else "", hand_list._natural(block.number)))
    newest = list(dict.fromkeys(case_id for _, case_id, _ in hand_list.price_lists(open_, cases_root, language)))      # the newest list first, then the prices of none
    for case_id, entry in sorted(price_lists.items(), key=lambda one: newest.index(one[0]) if one[0] in newest else len(newest)):
        title = strings["blk_pricelist"].format(label=entry["label"]) if entry["case"] else entry["label"]
        blocks.append(Block(f"list:{case_id}", "", title, entry["supplier"], "", "", _search("", f"{entry['supplier']} {entry['label']}", entry["steps"]),
                            entry["steps"]))
    return blocks


def counted(open_: list[Change], state: Confirmations, cases_root: Path) -> tuple[int, int]:
    """How many orders and how many price lists the blocks of build stand for, without building them."""
    lists = {value: case_id for _, case_id, values in hand_list.price_lists(open_, cases_root, "nl") for value in values}
    orders, asked = {item["po_number"] for item in state.open}, set()
    for change in open_:
        order = _order_of(change, cases_root)
        if change.kind == ARTICLE_KIND and not order:
            asked.add(lists.get("+".join(change.ids), ""))
        else:
            orders.add(order)
    return len(orders), len(asked)


def _waits_only(block: Block) -> bool:
    """Whether a block has no open change, only steps of a confirmation."""
    return not any(step["kind"] in ("change", "article") for step in block.steps)


def _sorted(steps: list[dict]) -> list[dict]:
    """The steps of an order in the order of the work: the changes of its lines (as hand_list orders them), its article prices, then
    the attach step and the status step of each confirmation."""
    order = {"change": 0, "article": 1, "attach": 2, "status": 3}
    return sorted(steps, key=lambda step: order[step["kind"]])           # stable: a change keeps its place among the changes


def _search(number: str, supplier: str, steps: list[dict]) -> str:
    """The text the search field looks in: the order number, the supplier and the item codes, in lower case."""
    words = [number, supplier, *(step.get("item", "") for step in steps), *(step.get("file", "") for step in steps)]
    return " ".join(word for word in words if word).lower()


def _change_step(row: dict, change: Change, language: str, strings: dict[str, str], article: bool) -> dict:
    """A change of the list as a step: what its row of the table holds (hand_list.table_rows), the first and the last working day of a
    week or a range with the name of the week ("" for a range), and whether it is a new line (a standard charge, aid/charges.py), of
    which the buyer copies the description into Exact."""
    week = hand_list._WEEK.fullmatch(change.new_value or "")
    return {**row, "kind": "article" if article else "change", "chips": day_chips(change, language), "added": change.kind == ADD_KIND,
            "week": strings["hand_week_name"].format(week=int(week[2]), year=week[1]) if week else ""}


def day_chips(change: Change, language: str) -> list[dict]:
    """The two days of a delivery week or a range of days, each to copy: the first and the last working day as the comparison counts them
    (date_span), each {"text": "ma 23-11-2026", "copy": "23-11-2026", "name": its name for a screen reader}; none for any other
    change, a single day included, and none for a value date_span refuses."""
    if change.kind != "po_line_date" or change.new_value is None or hand_list.one_value(change):
        return []
    try:
        first, last = date_span(change.new_value)
    except ValueError:
        return []
    strings = STRINGS[language]
    week = hand_list._WEEK.fullmatch(change.new_value)
    chips = []
    for which, day in (("first", first), ("last", last)):
        copy = f"{day:%d-%m-%Y}"
        key = f"blk_chip_{which}_week" if week else f"blk_chip_{which}"
        chips.append({"text": f"{_WEEKDAYS[language][day.weekday()]} {copy}", "copy": copy,
                      "name": strings[key].format(date=copy, week=int(week[2]) if week else "")})
    return chips


# --- the handled steps ---

def handled_rows(state: Confirmations, cases_root: Path, language: str) -> list[tuple[str, str, str]]:
    """The steps that were ticked in the last 14 days as rows of the handled list: (text, value, the time of the newest tick), the value
    the ticked entry ids as step values joined by "+". "Bevestiging inkooporder 250108 (S08), bestand MU08_conf.pdf (bijgevoegd en status
    gezet door u op 22-12-2026)"."""
    strings = STRINGS[language]
    found = []
    for item in state.handled:
        supplier = _supplier_of(item, cases_root)
        head = (strings["blk_done_head"] if supplier else strings["blk_done_head_alone"]).format(number=item["po_number"], supplier=supplier,
                                                                                               file=item["file"])
        days = {kind: _day_of(at, language) for kind, _, at in item["ticked"]}
        if set(days) == {"attach", "status"} and days["attach"] == days["status"]:
            how = strings["blk_done_both"].format(date=days["attach"])
        elif set(days) == {"attach", "status"}:
            how = strings["blk_done_both_days"].format(attach=days["attach"], status=days["status"])
        else:
            kind = next(iter(days))
            how = strings[f"blk_done_{kind}"].format(date=days[kind])
        newest = max(at for _, _, at in item["ticked"])
        found.append((f"{head} {how}", "+".join(attach_marks.value(kind, entry_id) for kind, entry_id, _ in item["ticked"]), newest))
    return found


def done_rows(all_: list[Change], state: Confirmations, now: datetime, language: str, store, cases_root: Path) -> list[tuple[str, str]]:
    """The handled rows of the tab with the switch on: the changes of hand_list.done_rows and the steps ticked in the last 14 days
    (handled_rows) together, the newest mark first, as (text, value)."""
    marked = {"+".join(change.ids): change.marked_at or "" for change in all_}
    merged = [(text, value, marked.get(value, "")) for text, value in hand_list.done_rows(all_, now, language, store=store, cases_root=cases_root)]
    merged += handled_rows(state, cases_root, language)
    merged.sort(key=lambda row: _time_of(row[2]), reverse=True)
    return [(text, value) for text, value, _ in merged]


def done_table_rows(all_: list[Change], state: Confirmations, now: datetime, language: str, store, cases_root: Path) -> list[dict]:
    """The rows of done_rows as the table of the handled changes shows them (done_table of aid/review/enter.py), in the same order: the
    changes as hand_list.done_table_rows gives them, and a row per confirmation whose steps were ticked ("step"), with its order, its file,
    what was done with it, and the button that puts those steps back on the list. Its day is "" when the words name two."""
    strings = STRINGS[language]
    marked = {"+".join(change.ids): change.marked_at or "" for change in all_}
    merged = [(marked.get(row["value"], ""), row) for row in hand_list.done_table_rows(all_, now, language, store, cases_root)]
    for item, (label, value, newest) in zip(state.handled, handled_rows(state, cases_root, language), strict=True):
        days = {kind: _day_of(at, language) for kind, _, at in item["ticked"]}
        what = "both_days" if len(set(days.values())) > 1 else "both" if len(days) > 1 else next(iter(days))
        merged.append((newest, {"order": item["po_number"], "supplier": _supplier_of(item, cases_root), "line": "", "item": item["file"],
                                "field": strings["blk_done_field"], "description": "", "old": "", "new": "", "back": False, "tryout": False,
                                "value": value, "label": label, "how": strings[f"blk_done_how:{what}"].format(**days),
                                "day": "" if what == "both_days" else _day_of(newest, language), "reopen": True, "put_back": False, "step": True}))
    merged.sort(key=lambda row: _time_of(row[0]), reverse=True)
    return [row for _, row in merged]


def _day_of(at: str, language: str) -> str:
    """The day of a tick, as the handled list writes it."""
    return hand_list._day_or_week(datetime.fromisoformat(at).date().isoformat(), language)


def _time_of(at: str) -> datetime:
    """The time of a mark to sort by; a mark without a time comes last."""
    return hand_list._aware(datetime.fromisoformat(at)) if at else datetime.min.replace(tzinfo=None).astimezone()
