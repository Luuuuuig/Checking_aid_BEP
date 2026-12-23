"""The tab "In Exact invoeren" as one list of blocks, one per order, while the switch hand_helpers is on (aid/settings.py): everything the
buyer does in Exact for an order stands together, in the order in which one works. The page (aid/review/page.py) calls build for the
data and blocks_html for the HTML; this module reads <cases_root>/prepared and writes nothing but through attach_marks and attach_folder.

A block is an order: its heading (the order number as a copy button, the supplier, "bevestigd op <day>"), then its steps, each one tick
box: the open changes of its lines (line, item code, kind, old and new value, the copy buttons of hand_list, two small buttons with the
first and the last working day after a week or a range), an article price that a case of the order asked ("Artikelprijs"), then the
steps of its confirmation, "Bevestiging bijvoegen: <the copy's name>" with a button that copies the path of the copy in the folder of
the ready PDFs (aid/execution/attach_folder.py) and "Status op Bevestigd zetten", and, while the order has changes, "Daarna in Exact:
Verrichten." The tick of the order ticks every step under it. An order with only a confirmation has a block as well. An article price
that a price list asked (no order) stands in a block of its own at the end, under the name of the list, with its own tick for all. The
authorization hint of an order stands in its block. The blocks come in this order: orders with open changes by order number (numbers as
numbers), then orders with only a confirmation, the oldest confirmation first, then the price lists, the newest first.

Values. A change's tick has its value as in hand_list (entry ids joined by "+"); the two steps have "attach:<entry id>" and "status:<entry
id>" (aid/execution/attach_marks.py), carried by the same hidden group of the page. A step stays on the list until it is ticked, for
STEP_DAYS (45) days at most from the newest row of its case; then it leaves, and for FADED_DAYS (14) more days one line says how many
left unticked. What was ticked is a handled row (done_rows) with the changes. Nothing here is read by the comparison.

Every text that comes from a document, a file name or a supplier is escaped before it is HTML.
"""
import itertools
import re
from datetime import datetime
from html import escape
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
_DATE = re.compile(r"\d{2}-\d{2}-\d{4}")
_READS = itertools.count(1)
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
    for case_id, entry in price_lists.items():
        title = strings["blk_pricelist"].format(label=entry["label"])
        blocks.append(Block(f"list:{case_id}", "", title, entry["supplier"], "", "", _search("", f"{entry['supplier']} {entry['label']}", entry["steps"]),
                            entry["steps"]))
    return blocks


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
    """A change of the list as a step: what its row of the table holds (hand_list.table_rows) and the buttons for a week or a range. A new
    line (a standard charge, aid/charges.py) has its description as well, which the buyer copies into Exact."""
    return {"kind": "article" if article else "change", "value": row["value"], "label": row["label"], "line": row["line"], "item": row["item"],
            "field": row["field"], "old": row["old"], "new": row["new"], "back": row["back"], "tryout": row["tryout"], "note": row["note"],
            "copies": row["copies"], "chips": day_chips(change, language), "added": change.kind == ADD_KIND}


def day_chips(change: Change, language: str) -> list[dict]:
    """The two buttons after a delivery week or a range of days: the first and the last working day as the comparison counts them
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


# --- the HTML ---

def blocks_html(blocks: list[Block], ticked: list[str], language: str, folder: dict | None = None) -> str:
    """The list of blocks as HTML for the tab (see the module docstring): the tools line with the tick-all, the count and the search
    field, the line of the folder of the ready PDFs (`folder`: {"path", "failed", "faded"} or None), and a section per block. Every
    value from a document or a file is escaped. It carries a number of its own (data-read) by which the page's script knows the list was
    read again, and the words the script needs (data-ticked, data-all, data-hidden, data-nothing)."""
    strings = STRINGS[language]
    sections = "".join(_block_html(block, set(ticked), strings, language) for block in blocks)
    words = {"read": str(next(_READS)), "ticked": strings["other_ticked"], "all": strings["other_tick_all"], "hidden": strings["blk_hidden_ticked"],
             "nothing": strings["blk_none_found"],
             "undo": strings["blk_undo_last"], "cleared": strings["blk_cleared_hidden"], "more": strings["blk_more_below"], "more-some": strings["blk_more_some"], "and": strings["blk_more_and"],
             **{f"{kind}-{many}": strings[f"blk_total_{kind}_{many}"] for kind in ("orders", "lists", "steps") for many in ("one", "many")}}
    attributes = " ".join(f'data-{name}="{escape(text, quote=True)}"' for name, text in words.items())
    tools = ('<div class="ia-hand-tools"><label class="ia-tick-all"><input type="checkbox" id="hand-tick-all-box">'
             '<span id="hand-ticked-count" aria-hidden="true"></span></label><span id="hand-ticked-hidden" class="ia-muted"></span>'
             f'<input type="search" id="hand-search" class="ia-hand-search" placeholder="{escape(strings["blk_search"], quote=True)}" '
             f'aria-label="{escape(strings["blk_search"], quote=True)}" autocomplete="off"></div>')
    empty = "" if blocks else f'<p class="ia-blocks-empty">{escape(strings["blk_empty"])}</p>'
    total = f'<p class="ia-hand-total">{escape(_total(blocks, strings))}</p>' if blocks else ""
    return (f'<div class="ia-hand-frame ia-blocks" {attributes}>{tools}{_folder_html(folder, strings)}{total}'
            f'<div class="ia-scroll-wrap"><div class="ia-hand-scroll" tabindex="0" role="region" aria-label="{escape(strings["blk_list_name"], quote=True)}">'
            f'{sections}{empty}<p class="ia-blocks-none" hidden>{escape(strings["blk_none_found"])}</p></div><p class="ia-more-below" hidden></p></div></div>')


def _total(blocks: list[Block], strings: dict[str, str]) -> str:
    """"7 inkooporders, 17 stappen": how many orders and price lists the list holds, and how many steps."""
    lists = sum(1 for block in blocks if block.id.startswith("list:"))
    counts = [("orders", len(blocks) - lists), ("lists", lists), ("steps", sum(1 for block in blocks for step in block.steps if "value" in step))]
    return ", ".join(strings[f"blk_total_{kind}_{'one' if n == 1 else 'many'}"].format(n=n) for kind, n in counts
                     if n or kind == "steps" or (kind == "orders" and not lists))


def _folder_html(folder: dict | None, strings: dict[str, str]) -> str:
    """The line above the blocks: the folder of the ready PDFs, a button that copies its path, "Map openen", and in a second line what
    went wrong with a copy and how many steps left unticked; "" without a folder (a public link)."""
    if not folder:
        return ""
    path = escape(folder["path"], quote=True)
    name = escape(strings["blk_copy_path_of"].format(file=folder["path"]), quote=True)
    line = (f'<div class="ia-folder"><span>{escape(strings["blk_folder"])}</span> <code>{escape(folder["path"])}</code> '
            f'<button type="button" class="ia-copy" data-copy="{path}" aria-label="{name}"><span>{escape(strings["blk_copy_path"])}</span></button> '
            f'<button type="button" class="ia-open-folder">{escape(strings["blk_open_folder"])}</button></div>')
    said = []
    if folder.get("failed"):
        said.append(strings["blk_folder_failed_one" if folder["failed"] == 1 else "blk_folder_failed_many"].format(n=folder["failed"]))
    if folder.get("held"):
        said.append(strings["blk_folder_held_one" if folder["held"] == 1 else "blk_folder_held_many"].format(n=folder["held"]))
    if folder.get("faded"):
        said.append(strings["blk_expired_one" if folder["faded"] == 1 else "blk_expired_many"].format(n=folder["faded"]))
    return line + "".join(f'<p class="ia-folder-note">{escape(text)}</p>' for text in said)


def _copy(text: str, shown: str, name: str) -> str:
    """A copy button: the shown text with the small icon, the text to copy in data-copy, a name for a screen reader."""
    from aid.review.rows import ICONS

    return (f'<button type="button" class="ia-copy" data-copy="{escape(text, quote=True)}" aria-label="{escape(name, quote=True)}">'
            f'<span>{escape(shown)}</span>{ICONS["copy"]}</button>')


def _block_html(block: Block, ticked: set[str], strings: dict[str, str], language: str) -> str:
    """One block as a section."""
    values = [step["value"] for step in block.steps if "value" in step]
    head_title = escape(block.title)
    if block.number:
        order = strings["blk_order"] + " " + _copy(block.number, block.number, strings["hand_copy:order"].format(text=block.number))
        supplier = f' <span class="ia-supplier">{escape(block.supplier)}</span>' if block.supplier else ""
        if block.tryout:
            supplier += f' <span class="ia-tryout-head">{escape(strings["hand_tryout"])}</span>'
        confirmed = (f'<span class="ia-confirmed">{escape(strings["blk_confirmed_on"].format(date=hand_list._day_or_week(block.date, language)))}</span>'
                     if block.date else "")
    else:
        order, supplier, confirmed = f"<strong>{head_title}</strong>", "", ""
    hint = f'<p class="ia-order-hint"><span aria-hidden="true">!</span> {escape(block.hint)}</p>' if block.hint else ""
    all_on = bool(values) and all(value in ticked for value in values)
    name = escape(strings["blk_all_of"].format(title=block.title), quote=True)
    head = (f'<div class="ia-order-head"><input type="checkbox" class="ia-order-tick" aria-label="{name}"{" checked" if all_on else ""}>'
            f'<span class="ia-order-title">{order}{supplier}</span>{confirmed}</div>')
    body = "".join(_step_html(step, ticked, strings) for step in block.steps)
    return (f'<section class="ia-order" data-block="{escape(block.id, quote=True)}" data-search="{escape(block.search, quote=True)}">'
            f'{head}{hint}<div class="ia-steps">{body}</div></section>')


def _whole_dates(text: str) -> str:
    """Escaped text with each day dd-mm-yyyy kept on one line: a browser would break it after a hyphen when the value wraps."""
    return _DATE.sub(r'<span class="ia-date">\g<0></span>', text)


def _step_html(step: dict, ticked: set[str], strings: dict[str, str]) -> str:
    """One step of a block: a row with its tick box and what is to be done."""
    if step["kind"] == "then":
        return f'<p class="ia-then">{escape(strings["blk_then"])}</p>'
    on = step["value"] in ticked
    value, label = escape(step["value"], quote=True), escape(step["label"], quote=True)
    tick = f'<input type="checkbox" class="ia-hand-tick" data-value="{value}" aria-label="{label}"{" checked" if on else ""}>'
    cls = f'ia-step ia-hand-row{" ia-ticked" if on else ""}'
    if step["kind"] == "status":
        return f'<div class="{cls}" data-value="{value}">{tick}<span class="ia-what">{escape(strings["blk_status"])}</span></div>'
    if step["kind"] == "attach":
        path = _copy(step["path"], strings["blk_copy_path"], strings["blk_copy_path_of"].format(file=step["name"]))
        return (f'<div class="{cls}" data-value="{value}">{tick}<span class="ia-what">{escape(strings["blk_attach"])} '
                f'<span class="ia-file">{escape(step["name"])}</span> {path}</span></div>')
    copies = step["copies"]

    def part(which: str, text: str) -> str:
        if which not in copies:
            return _whole_dates(escape(text))
        return _copy(copies[which], text, strings[f"hand_copy:{which}"].format(text=copies[which]))

    line = strings["blk_article"] if step["kind"] == "article" else step["field"] if step["added"] else strings["blk_line"].format(n=step["line"])
    back = f'<span class="ia-hand-back">{escape(strings["other_back"])}</span> ' if step["back"] else ""
    chips = "".join(_copy(chip["copy"], chip["text"], chip["name"]).replace('class="ia-copy"', 'class="ia-copy ia-daychip"') for chip in step["chips"])
    tryout = f' <span class="ia-muted">{escape(strings["hand_tryout"])}</span>' if step["tryout"] else ""
    note = (f'<span class="ia-step-note"><span aria-hidden="true">!</span> {escape(step["note"])}</span>' if step["note"] else "")
    field = part("description", copies.get("description", "")) if step["added"] else escape(step["field"])
    before = (f'<span class="ia-field">{back}{field}</span><span class="ia-old">{_whole_dates(escape(step["old"]))}</span><span class="ia-arrow" aria-hidden="true">→</span>'
              if step["old"] or not step["added"] else f'<span class="ia-field ia-wide">{field}</span>')        # a new line has no value before it
    return (f'<div class="{cls}" data-value="{value}">{tick}<span class="ia-line">{escape(line)}</span>'
            f'<span class="ia-item">{part("article", step["item"])}</span>{before}'
            f'<span class="ia-new">{part("value", step["new"])}{chips}{tryout}</span>{note}</div>')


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
        days = {kind: hand_list._day_or_week(datetime.fromisoformat(at).date().isoformat(), language) for kind, _, at in item["ticked"]}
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
    merged.sort(key=lambda row: hand_list._aware(datetime.fromisoformat(row[2])) if row[2] else datetime.min.replace(tzinfo=None).astimezone(),
                reverse=True)
    return [(text, value) for text, value, _ in merged]
