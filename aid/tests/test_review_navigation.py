import re
from html import unescape
from json import loads

from PIL import Image

from aid.review.app import LineMark, load_case_view
from aid.review.page import _evidence_targets
from aid.tests.test_review import decision_rows, run, sending_page, shown_state


def test_evidence_uses_the_marked_page_and_its_own_dimensions():
    pages = [Image.new("RGB", (200, 400)), Image.new("RGB", (400, 200))]
    marks = [
        LineMark(page=2, box=(40, 100, 360, 120), item_id="RI7", number=4),
        LineMark(page=1, box=(10, 30, 180, 40), item_id="RI8", number=None),
        LineMark(page=1, box=(20, 200, 180, 240), item_id="RI9", number=5),
        LineMark(page=1, box=(10, 20, 50, 25), item_id="RI7", number=4),
    ]

    assert _evidence_targets("supplier", pages, marks) == {
        4: ("supplier", 2, (0.1, 0.5, 0.9, 0.6)),
        5: ("supplier", 1, (0.1, 0.5, 0.9, 0.6)),
    }


def test_point_can_open_each_marked_document_and_uses_the_saved_review_rule(tmp_path, madeup_out):
    _, deps, page, _ = sending_page(tmp_path, madeup_out)
    case, _ = run(deps, madeup_out, "MU07", "250107")
    current = shown_state(page, case)
    point = decision_rows(page, current)["RI1"].what.value
    data = re.search(r'data-evidence="([^"]+)"', point)
    targets = loads(unescape(data[1]))

    assert [(side, page) for side, page, _ in targets] == [("order", 1), ("supplier", 1)]
    assert "Toon op documenten" in point
    assert load_case_view(case, deps.store).required_items == {"RI1"}
