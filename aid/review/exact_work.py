"""What is left to do in Exact, for the words of the review page, the answer after a close and the digest: the open changes and the
confirmations to attach, counted by order and by case. It reads <cases_root>/prepared (aid/execution/by_hand.py for the changes,
hand_list.confirmation_rows for the confirmations) and writes nothing.

With the switch hand_helpers (aid/settings.py) a confirmation is waiting while one of its steps is unticked and for 45 days
(order_blocks.confirmation_state) instead of for the 7 days of the list without the switch.

Rules: a change of try-out documents and a confirmation of one are never counted, since they are made up and entered nowhere; a list
that cannot be read counts as nothing left (the words then say nothing extra, they never break the page); and the words are those of
aid/review/i18n.py, in the language asked for.
"""
from datetime import datetime
from pathlib import Path
from typing import NamedTuple
from urllib.parse import quote

from aid.execution.by_hand import changes
from aid.review import hand_list, order_blocks
from aid.review.i18n import STRINGS


class Work(NamedTuple):
    """What is left in Exact for one order or one case: how many changes to enter, whether its confirmation is to be attached and
    whether its status is to be set to Bevestigd."""
    changes: int
    attach: bool
    status: bool


def confirmations_waiting(prepared: Path, now: datetime, helpers: bool = False) -> list[dict]:
    """The confirmations that wait in Exact, without those of try-out documents, each with "attach" (to be attached) and "set_status"
    (the status to be set): those of the last 7 days as hand_list.confirmations gives them, and with `helpers` (the switch
    hand_helpers) those with a step of order_blocks.confirmation_state still open."""
    if not helpers:
        return [{**item, "attach": True} for item in hand_list.confirmations(prepared, now) if not item.get("tryout")]
    found = []
    for item in order_blocks.confirmation_state(prepared, now).open:
        open_steps = {kind for kind, _ in item["steps"]}
        found.append({**item, "attach": "attach" in open_steps, "set_status": "status" in open_steps})
    return found


def work_of_case(prepared: Path, now: datetime, case_id: str, helpers: bool = False) -> Work:
    """What is left in Exact for the case: its open changes (a change counts for each case that asked it), and its confirmation and
    status while they wait (confirmations_waiting). Nothing is left when the list cannot be read."""
    try:
        open_ = [change for change in changes(prepared)[0] if change.state == "open" and not change.tryout and case_id in change.case_ids]
        rows = [item for item in confirmations_waiting(prepared, now, helpers) if item["case_id"] == case_id]
    except (OSError, ValueError):
        return Work(0, False, False)
    return Work(len(open_), any(item["attach"] for item in rows), any(item["set_status"] for item in rows))


def left_text(work: Work, language: str) -> str:
    """The sentence that says what is left in Exact for an order: "In Exact nog te doen voor deze order: 1 wijziging invoeren, de
    bevestiging bijvoegen en de status op Bevestigd zetten."; "" when nothing is."""
    strings = STRINGS[language]
    parts = [strings["hand_left_changes_one" if work.changes == 1 else "hand_left_changes_many"].format(n=work.changes)] if work.changes else []
    parts += [strings[key] for key, wanted in (("hand_left_attach", work.attach), ("hand_left_status", work.status)) if wanted]
    if not parts:
        return ""
    joined = parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} {strings['hand_left_and']} {parts[-1]}"
    return strings["hand_left"].format(todo=joined)


def cases_attaching(prepared: Path, now: datetime, helpers: bool = False) -> set[str]:
    """The ids of the cases whose confirmation waits to be attached (confirmations_waiting); none when the list cannot be read."""
    try:
        return {item["case_id"] for item in confirmations_waiting(prepared, now, helpers) if item["attach"]}
    except (OSError, ValueError):
        return set()


def cases_status_only(prepared: Path, now: datetime, helpers: bool = False) -> set[str]:
    """The ids of the cases of which only the status waits to be set, the confirmation being attached (the steps of the switch
    hand_helpers; without it there are none)."""
    try:
        rows = confirmations_waiting(prepared, now, helpers)
    except (OSError, ValueError):
        return set()
    return {item["case_id"] for item in rows if item["set_status"]} - {item["case_id"] for item in rows if item["attach"]}


def go_link(po_number: str | None, language: str) -> str:
    """The end of the answer after a close: a link "Naar In Exact invoeren" to the tab, with the order in the address so that its
    search field is filled (?tab=invoeren&order=250107). The page's script opens the tab without loading the page again; without it the
    link opens the page on the tab. Markdown."""
    order = f"&order={quote(po_number)}" if po_number else ""
    return f"[{STRINGS[language]['hand_left_go']}](?tab=invoeren{order})"
