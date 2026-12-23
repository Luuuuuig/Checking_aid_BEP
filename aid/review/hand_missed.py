"""What a press of the tab "In Exact invoeren" did not note, row by row, and which open rows changed their value today. The buyer may
have the page open while a newer document closes a case or another window handles a row: the press then writes nothing for that row,
and he must know, since he may have typed the old value into Exact already. The page (aid/review/page.py) calls missed_changes and
missed_steps with the list as it was at the press, and changed_today when it draws the list. Nothing here writes.

A sentence names the row ("Order 270002, regel 1", "Artikel KM-0801", "Order 270002, bevestiging bijvoegen"), that it was not ticked
off (or not taken off the list), and why: the value was replaced meanwhile, with what stands now and what the buyer saw; another
window or a print handled it; or nothing asks it any more. Every value from a document is escaped for Markdown.
"""
from datetime import datetime

from aid.execution import attach_marks
from aid.execution.by_hand import ADD_KIND, ARTICLE_KIND, Change, place_of, same_value
from aid.review import hand_list
from aid.review.i18n import STRINGS


def changed_today(found: list[Change], now: datetime) -> dict[str, str]:
    """The open changes whose value replaced another one on the list today: {the value of the row (the entry ids joined by "+"): the
    value that stood there before, in normal form, "" for none}. Only a change that was never ticked or dropped before it was replaced
    counts, and only the newest of those of its place."""
    before: dict[tuple, str] = {}
    changed = {}
    today = hand_list._aware(now).astimezone().date()
    for change in found:                         # in the order first asked: what a change replaced stands before it
        place = place_of(change)
        if change.state == "replaced" and not change.withdrawn:
            before[place] = change.new_value or ""
        elif change.state == "open" and place in before and not same_value(change.kind, before[place], change.new_value):
            try:
                asked = hand_list._aware(datetime.fromisoformat(change.prepared_at)).astimezone().date()
            except ValueError:
                continue
            if asked == today:
                changed["+".join(change.ids)] = before[place]
    return changed


def missed_changes(values: list[str], before: list[Change], what: str, language: str) -> list[str]:
    """A sentence for each row value of `values` (changes the press wrote nothing for), judged by the changes as they were at the press
    (`before`); `what` is the press: "entered" or "dropped"."""
    strings = STRINGS[language]
    owner = {entry_id: change for change in before for entry_id in change.ids}
    sentences = []
    for value in values:
        ids = hand_list.ids_of(value)
        change = next((owner[entry_id] for entry_id in ids if entry_id in owner), None)
        if change is None:
            sentences.append(f"{strings['hand_missed_unknown']}: {strings[f'hand_missed_{what}']}. {strings['hand_missed_gone']}")
            continue
        head = f"{_row_name(change, strings)}: {strings[f'hand_missed_{what}']}."
        sentences.append(f"{head} {_why(change, before, what, language)}")
    return sentences


def _row_name(change: Change, strings: dict[str, str]) -> str:
    """The row as a sentence names it: its order and line, its article, or its order and the description of a new line."""
    if change.kind == ARTICLE_KIND:
        return strings["hand_missed_article"].format(code=hand_list._markdown(change.article_code or ""))
    if change.kind == ADD_KIND:
        return strings["hand_missed_charge"].format(number=hand_list._markdown(change.po_number), text=hand_list._markdown(change.description or ""))
    return strings["hand_missed_line"].format(number=hand_list._markdown(change.po_number), line=hand_list._markdown(change.line_id or ""))


def _why(change: Change, before: list[Change], what: str, language: str) -> str:
    """Why nothing was written for this change."""
    strings = STRINGS[language]
    if change.state in ("entered", "seen", "dropped"):
        return strings["hand_missed_seen" if (change.marked_by or "") not in ("buyer", "exact") else "hand_missed_elsewhere"]

    def said(value: str | None) -> str:
        return hand_list._markdown(hand_list._value(value, change.kind, language))

    place = place_of(change)
    later = [other for other in before if place_of(other) == place and other.ids != change.ids
             and before.index(other) > before.index(change) and not same_value(change.kind, other.new_value, change.new_value)]
    if not later:
        return strings["hand_missed_withdrawn"].format(seen=said(change.new_value))
    newest = next((other for other in later if other.state == "open"), later[-1])
    key = "hand_missed_replaced" if newest.state == "open" else "hand_missed_replaced_handled"
    text = strings[key].format(field=strings[f"hand_missed_field:{change.kind}"], now=said(newest.new_value), seen=said(change.new_value))
    return f"{text} {strings['hand_missed_do']}" if newest.state == "open" and what == "entered" else text


def missed_steps(steps: list[tuple[str, list[str]]], state, ticked: dict[str, str], rows: list, language: str) -> list[str]:
    """A sentence for each step (its kind and entry ids) that the press did not tick: `state` is order_blocks.confirmation_state at the
    press, `ticked` the ticks before it (attach_marks.done) and `rows` the prepared rows of attaching and status (by_hand.prepared_rows),
    which name the order of an entry."""
    strings = STRINGS[language]
    orders = {row.entry_id: row.po_number for row in rows}
    sentences = []
    for kind, ids in steps:
        number = next((orders[entry_id] for entry_id in ids if entry_id in orders), "")
        head = f"{strings[f'hand_missed_step:{kind}'].format(number=hand_list._markdown(number))}: {strings['hand_missed_entered']}."
        if ids and all(entry_id in ticked for entry_id in ids):
            why = strings["hand_missed_step_elsewhere"]
        elif any(item["po_number"] == number and any(step == kind for step, _ in item["steps"]) for item in state.open):
            why = strings["hand_missed_step_newer"]
        else:
            why = strings["hand_missed_gone"]
        sentences.append(f"{head} {why}")
    return sentences


def open_steps(state) -> set[str]:
    """The entry ids of the steps that are open in `state` (order_blocks.confirmation_state), as step values: a merged row counts with
    every entry id it holds."""
    found = set()
    for item in state.open:
        for kind, _ in item["steps"]:
            found.update(attach_marks.value(kind, entry_id) for entry_id in item["entry_ids" if kind == "attach" else "status_entry_ids"])
    return found
