"""The HTML of the tab "In Exact invoeren" (design of 22 December 2026, section 8). The tab is a list of views beside the work: the
changes still to enter in Exact, the confirmations to attach there, while a price list has them the tasks of the articles and prices that
Exact misses, and last the changes that were handled.

views gives the list at the left, titles the head of each view, and changes_table, attach_table, done_table and tasks_table what stands
under them. With the switch hand_helpers ("Alles per inkooporder") orders_table takes the place of changes_table: a row per order with
everything to do for it under it, so that the confirmations have no view of their own, and find gives the field that searches them. The
facts come from aid/review/hand_list.py, aid/review/order_blocks.py and aid/review/price_review.py; the handlers of aid/review/page.py put the HTML in the
page, and the script of aid/review/view_enter.py shows one view at a time and hands every press and tick to the page's own controls, which
stay in the page out of sight. All of it stands in both languages, so that the language switch asks the server for nothing. A table
takes its rows once per language, as {language: rows}, in one order. This module does not import the page library.
"""
import html
import itertools
import re

from aid.review import layout
from aid.review.i18n import STRINGS
from aid.review.rows import ICONS

VIEWS = ("open", "attach", "tasks", "done")                          # the views, in the order of the list at the left: finished work last
_TITLES = {"open": "enter_view:open", "attach": "hand_confirmations", "done": "enter_view:done", "tasks": "enter_tasks_title"}
_READS = itertools.count(1)                                          # each drawing of a table gets a number, by which the script sees a new one
_DAY = re.compile(r"\d\d-\d\d-\d{4}")
_LISTED = re.compile(r"(.*) \(([^()]*)\)")                           # the name of a price list: its supplier, and when it was put on the list
_LONG = 12                                                           # a code or a name of more characters may go on on a next line


# --- the list at the left and the heads ---

def views(counts: dict[str, int | str], waiting: tuple[int, int] | None = None) -> str:
    """The list at the left: the name of the tab, the button that reads the list again, and a row per view with its count and one line
    about it. counts gives the count of each view, "?" for what could not be read and "" for what was not read yet; the tasks have a
    row only while there is something to count, and a view without a count has none (the confirmations with the switch hand_helpers, which
    stand with their orders). waiting is how many orders and price lists the open changes and steps stand for, with that switch: the line
    of the open changes then says so. Which view is on screen is marked by the page's script, so that a drawing never changes it."""
    about = {view: layout.both(f"enter_about:{view}") for view in VIEWS}
    if waiting and any(waiting):
        about["open"] = _said({language: ", ".join(strings[f"blk_total_{kind}_{'one' if n == 1 else 'many'}"].format(n=n)
                                                   for kind, n in zip(("orders", "lists"), waiting, strict=True) if n) for language, strings in STRINGS.items()})
    rows = "".join(layout.item((layout.both(f"enter_view:{view}"), html.escape(str(counts[view]))), (about[view], ""), value=view)
                   for view in VIEWS if view in counts and (view != "tasks" or counts[view]))
    return (f'<nav class="ia-both ia-enter-nav" aria-labelledby="hand-views-title"><div class="ia-list-head"><h2 id="hand-views-title">'
            f'{layout.both("hand_tab")}</h2><button type="button" class="ia-icon-btn" data-enter-act="refresh">{ICONS["refresh"]}'
            f'<span class="ia-sr">{layout.both("refresh")}</span></button></div><div class="ia-enter-views">{rows}</div></nav>')


def titles(counts: dict[str, int | str], lines: list[tuple[str, dict[str, int]]], tryouts: bool = False,
           failed: dict[str, str] | None = None, unchecked: int = 0, faded: int = 0, folder: str = "") -> str:
    """The head of each view, of which the style shows the one on screen: its title, the one line under it and its notices. lines are
    those of hand_list.intro_lines: the first tells whether the page has a route into Exact, unread lines of the list are a notice, and
    that there is nothing to enter, or that only confirmations wait, stands in the place of the line and of the table. In the test mode the line of the three views whose work
    is done in Exact names the test Exact itself, behind the icon of a warning, so that no bar above the table says it. tryouts says
    that only confirmations of try-out documents are listed, which are attached nowhere, and failed gives, per language, why the
    confirmations could not be read. unchecked counts the handled changes that the buyer ticked and no print has shown yet.
    With the switch hand_helpers, for which counts has no confirmations, folder is the path of the folder with the confirmations to attach
    while there is one to attach ("" for none), which the line of the open changes then opens and copies; faded counts the confirmations that left the list unticked, which the
    handled changes say; and those have the button that takes the last press back, which the script shows while there is one."""
    (first, _), *others = lines
    told, orders = {key for key, _ in others}, "attach" not in counts
    attach, done = counts.get("attach", ""), counts["done"]
    open_folder = (f' <span class="ia-enter-folder">{_link("folder", layout.both("enter_folder"))}{_press("path", folder, file=folder)}</span>' if folder else "")
    handled = [layout.both(f"enter_unchecked_{'one' if unchecked == 1 else 'many'}", n=unchecked) if unchecked
               else layout.both("enter_done_state" if done else "hand_done_empty"),
               *([layout.both(f"blk_expired_{'one' if faded == 1 else 'many'}", n=faded)] if faded else [])]
    states = {"open": _work_line("enter_route" if first == "hand_intro_route" else "enter_open", told, open_folder),
              "attach": ("" if failed is not None or attach == "" else _line(layout.both("hand_confirmations_tryouts_only")) if tryouts and not attach
                         else _work_line("enter_attach_one" if attach == 1 else "enter_attach_many", told) if attach else _line(layout.both("enter_attach_none"))),
              "done": "" if done in ("", "?") else _line(" ".join(handled)),
              "tasks": _work_line("enter_tasks_state", told)}
    notices = {view: [] for view in VIEWS}
    notices["open"] = [_plain_notice("attention", layout.both(key, **more)) for key, more in others if key.startswith("hand_unreadable")]
    if failed is not None:
        notices["attach"].append(_plain_notice("problem", _said(failed)))
    waits = next((more["n"] for key, more in others if key.startswith("hand_nothing_attach")), 0)
    empty = ""
    if waits:
        empty = f'{layout.both("enter_nothing")} {_link("view", layout.both("enter_wait_one") if waits == 1 else layout.both("enter_wait_many", n=waits), "attach")}'
    elif "hand_nothing" in told:
        empty = layout.both("hand_nothing")
    elif orders and counts["open"] == 0 and not notices["open"]:
        empty = layout.both("blk_empty")
    heads = []
    for view in VIEWS:
        nothing = f'<p class="ia-text ia-enter-nothing">{empty}</p>' if view == "open" and empty else ""
        back = _button("undo", layout.both("blk_undo_last")) if view == "done" and orders else ""
        heads.append(f'<div class="ia-enter-head" data-view="{view}">{layout.head(layout.both(_TITLES[view]), states[view], back)}'
                     f'<div class="ia-enter-notices">{"".join(notices[view])}</div>{nothing}</div>')
    return f'<div class="ia-both ia-enter-heads{" is-orders" if orders else ""}">{"".join(heads)}</div>'


def find() -> str:
    """The field that searches the orders, which the style shows with the switch hand_helpers, and what its script needs beside it: the line
    of the ticks that the search hides, with the press that clears every tick, the one of those that such a press cleared, and the link
    that takes the last press back, which the script puts behind its answer. The field stands in a part of its own that no handler draws again, so
    that it keeps what was typed. Its words stand on it while it is empty and are its name, once in each language."""
    counted = {key: layout.both(key, n="\0").replace("\0", "<span data-enter-n></span>") for key in ("blk_hidden_ticked", "blk_cleared_hidden")}
    return (f'<div class="ia-both ia-enter-find"><label class="ia-enter-search">{ICONS["search"]}<input type="search" id="hand-search" placeholder=" "'
            f' autocomplete="off" spellcheck="false"><span>{layout.both("blk_search")}</span></label>'
            f'<p class="ia-enter-hidden" id="hand-hidden" role="status"><span data-said="hidden" hidden>{counted["blk_hidden_ticked"]} '
            f'{_link("wipe", layout.both("hand_tick_none"))}</span><span data-said="cleared" hidden>{counted["blk_cleared_hidden"]}</span></p>'
            f'<span id="hand-undo-link" hidden>{_link("undo", layout.both("blk_undo"))}</span></div>')


def _line(text: str) -> str:
    """The line under the title of a view that asks for no work in Exact."""
    return f'<p class="ia-state"><span>{text}</span></p>'


def _work_line(key: str, told: set[str], more: str = "") -> str:
    """The line under the title of a view whose work is done in Exact: in Exact, or, in the test mode, in the test Exact with the icon of
    a warning before it. more stands behind it."""
    test_mode = "hand_test_mode" in told
    where = "enter_exact_test" if test_mode else "enter_exact"
    text = layout.both(key, exact={language: strings[where] for language, strings in STRINGS.items()}) + more
    return layout.state_line("attention", text) if test_mode else _line(text)


def _link(act: str, text: str, value: str = "") -> str:
    """A press of the view's own script (data-enter-act) in the colour of a link."""
    return f'<button type="button" class="ia-go" data-enter-act="{act}"{f" data-value={chr(34)}{html.escape(value)}{chr(34)}" if value else ""}><span>{text}</span></button>'


def _button(act: str, text: str) -> str:
    """A press of the view's own script as a button at the right of the title."""
    return f'<button type="button" class="ia-btn" data-enter-act="{act}">{text}</button>'


def _plain_notice(tone: str, text: str) -> str:
    """A notice of one sentence, without words in bold."""
    return f'<div class="ia-notice tone-{tone}">{ICONS[tone]}<p>{text}</p></div>'


# --- the tables ---

def changes_table(drawn: dict[str, list[dict]], ticked: list[str]) -> str:
    """The open changes, as hand_list.table_rows gives them, as one table. An order with one change is one row, which begins with the
    order and whose tick box is that of its change, so that there is one tick for the one thing. An order with more, and the article
    prices of a price list or a supplier, have a row above their changes with a tick box for all of them (_group_row), and their
    changes leave the cell of the order empty; each group is a tbody of its own, in which that row stays in view while its changes
    scroll under it. Each change has its own tick box, named as its box in the page's own group is and ticked while its value is among
    ticked. A note stands on a line under its change, and there too the hint of an order above the authorization that has one change.
    "" for no row."""
    groups: dict[str, list[dict[str, dict]]] = {}
    for row in _pairs(drawn):
        groups.setdefault(row["nl"]["group"], []).append(row)
    bodies = []
    for group, rows in groups.items():
        alone = len(rows) == 1 and rows[0]["nl"]["order"] is not None
        body = [] if alone else [_group_row(group, rows[0])]
        for row in rows:
            one, kind = row["nl"], " is-alone" if alone else ""
            order = f'{_copied(row, "order", "order")}{_small(_cell(row, "supplier"))}' if alone else ""
            line = _small(layout.both("enter_line", line=one["line"])) if one["line"] else ""
            body.append(f'<tr class="ia-enter-row{kind}">{_tick(_cell(row, "label"), value=one["value"], group=group, on=one["value"] in ticked)}'
                        f'<td class="ia-enter-order">{order}</td><td>{_copied(row, "item", "article")}{line}</td><td>{_field(row)}</td>'
                        f'{_old(row)}<td class="ia-enter-new">{_copied(row, "new", "value")}{_tryout(row)}{_told(row)}</td></tr>')
            body.append(_notes(one["value"], [_cell(row, key) for key in ("hint", "note") if one[key] and (alone or key == "note")], kind))
        bodies.append(("", body))
    return _table("changes", [_tick(layout.both("other_tick_all"), tag="th", box_id="hand-tick-all-box"), *_change_heads()], bodies)


def orders_table(drawn: dict[str, list], ticked: list[str], wrong: list[tuple[str, int]] | None = None) -> str:
    """Everything to do in Exact with the switch hand_helpers, as order_blocks.build gives it: a tbody per order and, last, per price list.
    Above it stands a row with the tick box for all of it, the order with its copy button, the supplier, the day of its newest
    confirmation, the hint of the authorization, and at its right end that the order is processed in Exact afterwards, or the file with the
    prices of a price list. Under it stand its changes, whose first cell says which line of the order they change, and the two steps of
    its confirmation, whose words take the whole width. Each tbody carries the text in which the search looks (data-search). wrong says
    above the table what went wrong with the folder of the confirmations, as (key, count), all in one notice."""
    bodies = []
    for block in _pairs(drawn):
        one = block["nl"]
        body = [_order_row(block)]
        for step in ({language: part.steps[place] for language, part in block.items()} for place in range(len(one.steps))):
            kind = step["nl"]["kind"]
            if kind == "then":                   # said at the right end of the row of the order
                continue
            value, tick = step["nl"]["value"], _tick(_cell(step, "label"), value=step["nl"]["value"], group=one.id, on=step["nl"]["value"] in ticked)
            body.append(f'<tr class="ia-enter-row">{tick}{_step_cells(step) if kind in ("attach", "status") else _change_cells(step, one.tryout)}</tr>')
            note = layout.both("blk_not_in_folder") if kind == "attach" and not step["nl"]["copied"] else _cell(step, "note") if step["nl"].get("note") else ""
            body.append(_notes(value, [note] if note else []))
        bodies.append((f' data-search="{html.escape(one.search)}"', body))
    said = " ".join(layout.both(f"{key}_{'one' if count == 1 else 'many'}", n=count) for key, count in wrong or [] if count)
    notice = f'<div class="ia-both ia-enter-told">{_plain_notice("attention", said)}</div>' if said else ""
    none = f'<p class="ia-text ia-enter-none" hidden>{layout.both("blk_none_found")} {_link("unfind", layout.both("blk_search_clear"))}</p>'
    return notice + _table("changes is-orders", [_tick(layout.both("other_tick_all"), tag="th", box_id="hand-tick-all-box"), *_change_heads()], bodies, none)


def _order_row(block: dict) -> str:
    """The row above everything of one order or price list (orders_table)."""
    one = block["nl"]
    if one.number:
        title = f'{layout.both("hand_block_po_alone", number=one.number)}{_press("order", one.number)}'
        day = "-".join(reversed(one.date.split("-")))
        about = " · ".join([*([html.escape(one.supplier)] if one.supplier else []), *([layout.both("blk_confirmed_on", date=day)] if day else [])])
        name = {language: part.title for language, part in block.items()}
        end = f'<span class="ia-enter-end">{layout.both("blk_then")}</span>' if any(step["kind"] == "then" for step in one.steps) else ""
    else:
        listed = one.id.removeprefix("list:")
        title, about, name, end = _list_parts("" if listed == "articles" else listed, {language: part.title for language, part in block.items()}, one.supplier)
    tryout = f' <span class="ia-enter-muted">{layout.both("hand_tryout")}</span>' if one.tryout else ""
    hint = f'<div class="ia-enter-hint">{_attention(_said({language: part.hint for language, part in block.items()}))}</div>' if one.hint else ""
    return _above(one.id, layout.both("blk_all_of", title=name), title, about + tryout, end, hint)


def _change_cells(step: dict[str, dict], tryout: bool) -> str:
    """The cells of a change under the row of its order: the line it changes, "artikelprijs", or "nieuwe regel"; the item; the field, or
    for a new line its description, over the place of the old value that it does not have; the old value and the new one. tryout says that
    the row of the order says it already."""
    one = step["nl"]
    where = (layout.both("enter_article") if one["kind"] == "article" else layout.both("enter_added") if one["added"]
             else layout.both("enter_line", line=one["line"]) if one["line"] else "")
    before = f'<td>{_field(step)}</td>{_old(step)}'
    if one["added"]:
        text = _described(one)
        before = f'<td class="ia-enter-gone">{_back(step)}<div>{text}</div></td>{_old(step)}' if one["back"] else f'<td class="ia-enter-text" colspan="3">{text}</td>'
    new = _chips(step) if one["chips"] else _copied(step, "new", "value")
    return (f'<td class="ia-enter-order">{where}</td><td>{_copied(step, "item", "article")}</td>{before}'
            f'<td class="ia-enter-new">{new}{"" if tryout else _tryout(step)}{_told(step)}</td>')


def _step_cells(step: dict[str, dict]) -> str:
    """The cell of a step of a confirmation, as wide as the table: the file to attach with the copy button of its path, or the status."""
    one = step["nl"]
    if one["kind"] == "status":
        return f'<td class="ia-enter-wide" colspan="6">{layout.both("blk_status")}</td>'
    return (f'<td class="ia-enter-wide" colspan="6">{layout.both("blk_attach")} <b>{html.escape(one["name"])}</b>'
            f'{_press("path", one["path"], file=one["name"])}</td>')


def _chips(step: dict[str, dict]) -> str:
    """The new value of a delivery week or a range of days, of which the buyer takes one day: the name of the week and under it its first and
    its last working day, or the two days of the range, each with its copy button."""
    said = []
    for language, one in step.items():
        days = [f'<span class="ia-enter-whole">{_days(chip["text"])}{_copy_button(chip["copy"], html.escape(chip["name"]))}</span>' for chip in one["chips"]]
        apart = "" if one["week"] else f'<span class="ia-enter-muted">{html.escape(STRINGS[language]["enter_to"])}</span>'
        week = f'<span>{html.escape(one["week"])}:</span>' if one["week"] else ""
        said.append(f'<span lang="{language}">{week}<span class="ia-enter-days">{apart.join(days)}</span></span>')
    return "".join(said)


def _group_row(group: str, row: dict[str, dict]) -> str:
    """The row above the changes of one order or price list: the tick box for all of them, the order with its copy button, or the words
    "Artikelprijzen" and the supplier, or the price list with its file, and the hint of the authorization."""
    one = row["nl"]
    names = {language: part["group_name"] for language, part in row.items()}
    if one["order"] is None:
        listed = {language: strings["blk_pricelist"].format(label=names[language]) if one["list"] else strings["hand_block_articles"]
                  for language, strings in STRINGS.items()}
        title, about, name, end = _list_parts(one["list"], listed, names["nl"])
        name = name if one["list"] or not names["nl"] else {language: f"{text} {names['nl']}" for language, text in name.items()}
    else:
        title = f'{layout.both("hand_block_po_alone", number=one["order"])}{_press("order", one["copies"].get("order"))}'
        about, end = _cell(row, "group_name"), ""
        name = {language: strings["hand_block_po_alone"].format(number=one["order"]) for language, strings in STRINGS.items()}
    hint = f'<div class="ia-enter-hint">{_attention(_cell(row, "hint"))}</div>' if one["hint"] else ""
    return _above(group, layout.both("enter_group", group=name), title, about, end, hint)


def _above(group: str, name: str, title: str, about: str, end: str, hint: str) -> str:
    """The row above a group: its tick box, its title, what is told about it, what stands at its right end, and a hint under them."""
    return (f'<tr class="is-group">{_tick(name, group=group)}<td colspan="6"><div class="ia-enter-above"><span class="ia-enter-whole">{title}</span>'
            f'<span class="ia-enter-muted">{about}</span>{end}</div>{hint}</td></tr>')


def _list_parts(listed: str, names: dict[str, str], supplier: str = "") -> tuple[str, str, dict[str, str], str]:
    """The row above article prices as (title, what is told about it, its name per language, its right end). A price list (listed, its case
    id; names, "Prijslijst S01 (20-11-2026 09:30)") says when it was put on the list, and has the press that downloads its prices as a file to
    type from; prices that no price list asks ("Artikelprijzen") say their supplier."""
    title, moment = names, ""
    if listed and (found := {language: _LISTED.fullmatch(name) for language, name in names.items()})["nl"]:
        title, moment = {language: one[1] for language, one in found.items()}, found["nl"][2]
    file = (f'<button type="button" class="ia-go ia-enter-end" data-enter-act="download" data-value="{html.escape(listed)}"><span>'
            f'{layout.both("pricelist_download")}</span><span class="ia-sr">: {_said(names)}</span></button>') if listed else ""
    return _said(title), html.escape(moment or supplier), names, file


def attach_table(drawn: dict[str, list[dict]]) -> str:
    """The confirmations to attach in Exact, as hand_list.confirmation_table_rows gives them: the order and the name of the file, each with its
    copy button, the supplier, the day and the remark. "" for none."""
    body = [f'<tr><td class="ia-enter-order">{_copied(row, "order", "order")}</td><td>{html.escape(row["nl"]["supplier"])}</td>'
            f'<td>{_copied(row, "file", "file")}</td><td class="ia-enter-muted">{_cell(row, "day")}</td>'
            f'<td class="ia-enter-muted">{_attention(_cell(row, "note")) if row["nl"]["waits"] else _cell(row, "note")}</td></tr>'
            for row in _pairs(drawn)]
    return _table("attach", _heads("order", "supplier", "file", "date", "note"), [("", body)])


def done_table(drawn: dict[str, list[dict]]) -> str:
    """The handled changes, as hand_list.done_table_rows gives them, in the columns of the open changes, so that a change stands in the
    same place in both: in the place of its tick box the mark of how it ended (a check once Exact holds it, a cross when it was not
    entered; the words beside it say it), then the order with its supplier, the item with its line, the field, the old and the new
    value, and on a line under the values what happened with its day, and the buttons that the change has. A confirmation whose steps were ticked
    ("step", with the switch hand_helpers) has its file over the places of the item and the field, and no values. Each button carries the value
    of its change, by which the script presses the page's own button for it, and its name says which change it is about. "" for none."""
    body = []
    for row in _pairs(drawn):
        one = row["nl"]
        step = one.get("step", False)
        order = html.escape(one["order"]) if one["order"] is not None else layout.both("other_article")
        line = _small(layout.both("enter_line", line=one["line"])) if one["line"] else ""
        mark = "done" if one["put_back"] or step else "problem"
        presses = "".join(
            f'<button type="button" class="ia-go" data-enter-act="{act}" data-value="{html.escape(one["value"])}"><span>{layout.both(words)}</span>'
            f'<span class="ia-sr">: {_cell(row, "label")}</span></button>'
            for act, words in (("reopen", "enter_reopen"), ("put_back", "enter_put_back")) if one[act])
        what = (f'<td class="ia-enter-text" colspan="2">{_cell(row, "field")} {_cell(row, "item")}</td><td class="ia-enter-old"></td><td></td>' if step
                else f'<td>{_whole(one["item"], _cell(row, "item"))}{line}</td><td>{_field(row)}</td>{_old(row)}')
        how = " · ".join(_cell(row, key) for key in ("day", "how") if one[key])
        body.append(f'<tr class="ia-enter-row{" is-step" if step else ""}"><td class="ia-enter-mark is-{mark}">{ICONS[mark]}</td>'
                    f'<td class="ia-enter-order"><span class="ia-enter-whole">{order}</span>{_small(html.escape(one["supplier"]))}</td>{what}'
                    f'<td class="ia-enter-new">{_cell(row, "new")}{_tryout(row)}</td><td class="ia-enter-how">{how}</td>'
                    f'<td class="ia-enter-presses">{presses}</td></tr>')
    unseen = [f'<th><span class="ia-sr">{layout.both(key)}</span></th>' for key in ("enter_how", "enter_actions")]
    return _table("done", ["<th></th>", *_change_heads(), *unseen], [("", body)])


def tasks_table(drawn: dict[str, list[dict]]) -> str:
    """The open tasks of the price lists (aid/review/price_review.py): the article with its copy button, its supplier, what is missing, the
    price on the list and its place there. Each row carries the value that its task has in the page's own tick boxes. "" for none."""
    body = [f'<tr class="ia-enter-row">{_tick(layout.both("enter_tasks_one", code=row["nl"]["code"]), value=row["nl"]["value"])}'
            f'<td class="ia-enter-new">{_copied(row, "code", "article")}</td><td>{html.escape(row["nl"]["supplier"])}</td><td>{_cell(row, "missing")}</td>'
            f'<td class="ia-num ia-end-num">{_cell(row, "price")}</td><td class="ia-enter-muted">{_cell(row, "place")}</td></tr>'
            for row in _pairs(drawn)]
    heads = [_tick(layout.both("enter_tasks_all"), tag="th"), *_heads("item", "supplier"), f'<th>{layout.both("enter_tasks_missing")}</th>',
             f'<th class="ia-num ia-end-num">{layout.both("enter_tasks_price")}</th>', f'<th>{layout.both("enter_tasks_place")}</th>']
    return _table("tasks", heads, [("", body)])


# --- the parts of a table ---

def _table(name: str, heads: list[str], groups: list[tuple[str, list[str]]], under: str = "") -> str:
    """A table of the view with its head and its rows, given in the groups they stand in, each a tbody of its own with its attributes, in
    a frame with the number of this drawing and what may stand under it; "" without a row."""
    body = "".join(f'<tbody{facts}>{"".join(rows)}</tbody>' for facts, rows in groups if rows)
    if not body:
        return ""
    return (f'<div class="ia-both ia-enter-frame" data-read="{next(_READS)}"><table class="ia-table ia-enter-table is-{name}"><thead><tr>{"".join(heads)}</tr></thead>'
            f'{body}</table>{under}</div>')


def _heads(*columns: str, kind: str = "") -> list[str]:
    start = f'<th class="{kind}">' if kind else "<th>"
    return [f'{start}{layout.both(f"other_column:{column}")}</th>' for column in columns]


def _change_heads() -> list[str]:
    """The heads of the columns that the open and the handled changes share, after the cell of the tick box."""
    return [*_heads("order", "item", "field"), *_heads("old", kind="ia-enter-old"), "<th></th>", *_heads("new")]


def _pairs(drawn: dict[str, list[dict]]) -> list[dict[str, dict]]:
    """The rows of a table as {language: row}, one for each row on the page."""
    return [dict(zip(drawn, rows)) for rows in zip(*drawn.values(), strict=True)]


def _said(texts: dict[str, str]) -> str:
    """A text given per language, escaped: once where the languages say the same, else once in each. A day is kept on one line."""
    shown = {language: _days(text) for language, text in texts.items()}
    if len(set(shown.values())) == 1:
        return shown["nl"]
    return "".join(f'<span lang="{language}">{text}</span>' for language, text in shown.items())


def _days(text: str) -> str:
    """A text, escaped, in which each day is marked: it stays on one line, and its strokes keep their width among figures of one width."""
    return _DAY.sub(r'<span class="ia-enter-day">\g<0></span>', html.escape(text))


def _cell(row: dict[str, dict], key: str) -> str:
    return _said({language: one[key] for language, one in row.items()})


def _small(text: str) -> str:
    """The second line of a cell, small: the supplier under its order, the line under its article; "" without a text."""
    return f"<small>{text}</small>" if text else ""


def _old(row: dict[str, dict]) -> str:
    """The cell of the old value, and under it the day on which the buyer entered it, when the assistant never read it in Exact; and the
    cell of the arrow from it to the new value, which a new line, without an old value, does not have."""
    return (f'<td class="ia-enter-old">{_cell(row, "old")}{_small(_days(row["nl"].get("old_day", "")))}</td>'
            f'<td class="ia-enter-arrow">{ICONS["arrow"] if row["nl"]["old"] else ""}</td>')


def _told(row: dict[str, dict]) -> str:
    """What an article price says under its new value: the day from which it holds, and that Exact may round it, a small line each."""
    return "".join(_small(_said({language: one["told"][place] for language, one in row.items()})) for place in range(len(row["nl"]["told"])))


def _notes(value: str, texts: list[str], kind: str = "") -> str:
    """The row under a change with what the buyer must know of it, each text behind the icon of a warning; "" for no text."""
    told = "".join(f"<div>{_attention(text)}</div>" for text in texts)
    return f'<tr class="ia-enter-note{kind}" data-for="{html.escape(value)}"><td></td><td colspan="6">{told}</td></tr>' if told else ""


def _back(row: dict[str, dict]) -> str:
    """The mark of a put-back, before its field."""
    return f'<span class="ia-tag tone-attention">{layout.both("other_back")}</span> ' if row["nl"]["back"] else ""


def _described(one: dict) -> str:
    """The description of a new line (a standard charge), with its copy button while the line is still to add in Exact."""
    text = one.get("description") or ""
    return _whole(text, html.escape(text) + _press("description", one.get("copies", {}).get("description"))) if text else ""


def _field(row: dict[str, dict]) -> str:
    """The field that a change changes, after the mark of a put-back. A new line names its description after it."""
    return f'{_back(row)}{_cell(row, "field")}{_small(_described(row["nl"]))}'


def _tryout(row: dict[str, dict]) -> str:
    """The mark of a change of a try-out document, behind its new value."""
    return f' <span class="ia-enter-muted">{layout.both("hand_tryout")}</span>' if row["nl"]["tryout"] else ""


def _whole(text: str, shown: str) -> str:
    """A code, an order number or the name of a file as it is shown, which stays on one line unless its text is long."""
    return f'<span class="ia-enter-whole{" is-long" if len(text) > _LONG else ""}">{shown}</span>'


def _attention(text: str) -> str:
    """A warning in a table: its icon and its text, whose next line stands under the first."""
    return f'<span class="ia-enter-warned">{ICONS["attention"]}<span>{text}</span></span>'


def _tick(name: str, *, tag: str = "td", value: str = "", group: str = "", on: bool = False, box_id: str = "") -> str:
    """The cell of a tick box: for a row with the value of its change or task, for a group with the group alone, for the head with
    neither. Its name is there for a screen reader."""
    facts = "".join(f' {key}="{html.escape(text)}"' for key, text in (("id", box_id), ("data-value", value), ("data-group", group)) if text)
    return (f'<{tag} class="ia-enter-box"><label><input type="checkbox"{facts}{" checked" if on else ""}><span class="ia-sr">{name}</span></label></{tag}>')


def _press(part: str, text: str | None, language: str = "", **named: str) -> str:
    """The copy button of one value: it copies exactly this text, and its name says what it copies, in the language or in both, with the
    values of named when the text alone would not do (the path of a file). "" where there is nothing to copy."""
    if not text:
        return ""
    values = {"text": text, **named}
    return _copy_button(text, html.escape(STRINGS[language][f"hand_copy:{part}"].format(**values)) if language else layout.both(f"hand_copy:{part}", **values))


def _copy_button(text: str, name: str) -> str:
    """A copy button with its name. The check takes the place of the icon while the page says that it was copied."""
    return f'<button type="button" class="ia-enter-copy" data-copy="{html.escape(text)}">{ICONS["copy"]}{ICONS["check"]}<span class="ia-sr">{name}</span></button>'


def _copied(row: dict[str, dict], key: str, part: str) -> str:
    """A value with its copy button behind it, kept on one line with it unless it is long; the value alone where the row says that there is
    nothing of this part to copy ("copies" of hand_list.table_rows; a row without it copies the value as it stands). A price reads "12,70"
    in Dutch and "12.70" in English and is copied so, so it then stands once in each language."""
    texts = {language: (_days(one[key]), one["copies"].get(part) if "copies" in one else one[key]) for language, one in row.items()}
    if len(set(texts.values())) == 1:
        shown, text = texts["nl"]
        return _whole(text, f"{shown}{_press(part, text)}") if text else _cell(row, key)
    return "".join(f'<span lang="{language}">{_whole(text, f"{shown}{_press(part, text, language)}")}</span>' if text
                   else f'<span lang="{language}">{_said({"nl": row[language][key]})}</span>' for language, (shown, text) in texts.items())
