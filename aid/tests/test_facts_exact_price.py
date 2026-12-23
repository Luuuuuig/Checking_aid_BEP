"""Tests of the price that is written (point 8 of the facts round): "Overnemen" of a price the supplier states per 100 puts the exact price
(0,125) on the list "In Exact invoeren" and not the rounded 0,13, and everything that reads that value afterwards agrees: the list, the
seen-in-Exact check, the article price, the undo and the digest. The comparison is called and not changed."""
from decimal import Decimal

from aid.execution.by_hand import open_changes, shown_now
from aid.execution.writer import WriteLog
from aid.pipeline import _change
from aid.review.app import close_case, decide, undo
from aid.review.hand_list import row_text
from aid.tests.conftest import deps
from aid.tests.test_review import run


def test_the_exact_price_goes_the_whole_way_round(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU09", "250109")
    [flag] = [f for f in c.read_step("compare")["flags"]]
    assert flag["doc_value"]["value"] == "0.13"                         # the comparison is as it was
    decide(c, "RI1", "confirm", article_update=True)
    close_case(c, d)
    prices = {entry.op.kind: entry for entry in WriteLog(c.root).entries() if entry.op.kind in ("po_line_price", "article_price")}
    assert prices["po_line_price"].op.new_value == "0.125" and prices["po_line_price"].op.old_value == "12.50"
    assert prices["article_price"].op.new_value == "0.125"
    root = d.settings.cases_root
    rows = open_changes(tmp_path)               # the prepared writer of deps() files its list in the test's folder
    texts = {change.kind: row_text(change, root, language) for change in rows for language in ("nl",)}
    assert texts["po_line_price"].endswith("12,50 → 0,125")
    price = next(change for change in rows if change.kind == "po_line_price")
    assert price.new_value == "0.125"
    assert Decimal(shown_now(price, d.store, root)) == Decimal("12.50")      # the order still shows 12.50: not seen as entered (read at three decimals)
    assert _change(prices["po_line_price"].op)["new_value"] == "0.125"              # the line the digest and the request for approval use
    made = undo(c, prices["po_line_price"].entry_id, d)
    assert (made.op.new_value, made.op.old_value) == ("12.50", "0.125")
    assert Decimal(prices["po_line_price"].op.new_value) == Decimal("12.50") / 100


def test_a_price_that_the_comparison_did_not_round_is_written_as_before(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    decide(c, "RI1", "confirm")
    close_case(c, d)
    [entry] = [e for e in WriteLog(c.root).entries() if e.op.kind == "po_line_price"]
    assert entry.op.new_value == "14.00"
    c10, _ = run(d, madeup_out, "MU10", "250110")                       # 20,00 less 5 %: 19.00 is exact
    decide(c10, "RI1", "confirm")
    close_case(c10, d)
    assert [e.op.new_value for e in WriteLog(c10.root).entries() if e.op.kind == "po_line_price"] == ["19.00"]
