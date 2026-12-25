"""The points of a case, as the review page counts them (P25): a review item is a point, but the items "match uncertain" of one line of
the supplier are one point together. The decision panel numbers them, the marks on the documents carry those numbers, and the case
list, the start page and the title count them, so that every place gives the same number. It does not import the page library."""
import re
from typing import NamedTuple

from aid.pipeline import CaseResult
from aid.review.app import FlagRow, _unpaired

REVIEW_ITEM = re.compile(r"RI\d+")              # the ids of the review items (aid/pipeline.py)


class PointGroup(NamedTuple):
    """A point of the case on the page (P25, point_groups): one review item, or the items "match uncertain" of one supplier's line."""
    number: int                                  # 1, 2, ... in the order of the items, a group at its first item
    item_ids: tuple[str, ...]
    line: int | None                             # the supplier's line that could not be paired (Unpaired.line); None for one item
    cause: str | None                            # "unsure", "missing" or "other" for such a line (Unpaired.cause); None for one item


def point_groups(rows: list, case: dict) -> list[PointGroup]:
    """The points of a case (P25 points 2 and 3): the rows of the review items among `rows` (as decision_rows shows them, by the
    number of their item), each a point of its own, but the items "match uncertain" of one line of the supplier, which are one point
    together: the items in case["unpaired"] (the view's Unpaired, by item id, which show keeps in the state of the case) with the same
    supplier's lines. A point carries its line and the cause of the pairing that failed. The points are numbered 1, 2, ... in the
    order of the items, a group at its first item; the marks on the documents carry these numbers (numbered_marks). A case without
    "unpaired" has one point per item."""
    unpaired = (case or {}).get("unpaired") or {}
    points: list[tuple[list[str], int | None, str | None]] = []
    lines: dict[tuple[str, ...], list[str]] = {}
    for row in sorted((row for row in rows if REVIEW_ITEM.fullmatch(row.item_id)), key=lambda row: int(row.item_id[2:])):
        one = unpaired.get(row.item_id)
        if one is None:
            points.append(([row.item_id], None, None))
        elif tuple(one.doc_lines) in lines:
            lines[tuple(one.doc_lines)].append(row.item_id)
        else:
            lines[tuple(one.doc_lines)] = [row.item_id]
            points.append((lines[tuple(one.doc_lines)], one.line, one.cause))
    return [PointGroup(number, tuple(item_ids), line, cause) for number, (item_ids, line, cause) in enumerate(points, 1)]


def points_of(result: CaseResult) -> list[PointGroup]:
    """The points of a case as its saved result gives them, as point_groups counts them on the page: each review item that is not
    settled a point, but the items "match uncertain" of one supplier's line, which are one (the Unpaired of aid/review/app.py, whose
    line and cause the count does not need, so that the reading is not read)."""
    unpaired, _, _ = _unpaired(result, None)
    items = [FlagRow(item_id=item.item_id, field="", line="", po_value="", doc_value="", po_source="", doc_source="", thumbnail=None)
             for item in result.review_items if not item.settled]
    return point_groups(items, {"unpaired": unpaired})
