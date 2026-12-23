"""Tests of the marks of the two steps of a confirmation (aid/execution/attach_marks.py): attached and status set, done and taken back,
in a file of their own beside marks.jsonl, which never gets a line of them."""
import json
import threading
from datetime import datetime
from pathlib import Path

from aid.execution import attach_marks
from aid.execution.by_hand import MARKS_FILE, changes
from aid.execution.ops import WriteOp
from aid.execution.writer import PreparedWriter

NOW = datetime(2026, 12, 22, 9, 0)


def prepare(tmp_path: Path) -> tuple[Path, str, str, str]:
    """A prepared folder with an attach row, a status row and a price change: (the folder, the attach id, the status id, the price id)."""
    prepared = tmp_path / "cases" / "prepared"
    writer = PreparedWriter(prepared)
    attach = writer.apply(WriteOp(kind="attach_document", po_number="250108", version=1, document="x/input/c.pdf"), "250108_c", "R01", {}, NOW)
    status = writer.apply(WriteOp(kind="set_status", po_number="250108", version=1, old_value="Besteld", new_value="Bevestigd"), "250108_c",
                          "R01", {}, NOW)
    price = writer.apply(WriteOp(kind="po_line_price", po_number="250108", version=1, line_id="1", old_value="12.50", new_value="12.70"),
                         "250108_c", "R04", {}, NOW)
    return prepared, attach.entry_id, status.entry_id, price.entry_id


def test_a_step_is_marked_done_and_taken_back_in_a_file_of_its_own(tmp_path):
    prepared, attach, status, price = prepare(tmp_path)
    assert attach_marks.mark_done(prepared, [attach, status], NOW) == 2
    lines = [json.loads(line) for line in (prepared / attach_marks.FILE).read_text(encoding="utf-8").splitlines()]
    assert lines == [{"entry_id": attach, "mark": "done", "at": NOW.isoformat(), "by": "buyer"},
                     {"entry_id": status, "mark": "done", "at": NOW.isoformat(), "by": "buyer"}]
    assert attach_marks.done(prepared) == {attach: NOW.isoformat(), status: NOW.isoformat()}
    assert attach_marks.mark_done(prepared, [attach], NOW) == 0                       # done already: no second line
    assert attach_marks.reopen(prepared, [status, status], datetime(2026, 12, 22, 10, 0)) == 1
    assert attach_marks.done(prepared) == {attach: NOW.isoformat()}
    assert attach_marks.reopen(prepared, [status], NOW) == 0                          # not done: nothing to take back
    assert not (prepared / MARKS_FILE).exists()                                       # marks.jsonl never gets a new kind of mark
    assert [change.state for change in changes(prepared)[0]] == ["open"]


def test_only_entries_of_an_attach_or_a_status_row_can_be_marked(tmp_path):
    prepared, attach, status, price = prepare(tmp_path)
    assert attach_marks.mark_done(prepared, [price, "nonsense", ""], NOW) == 0        # a change has its own marks; a made-up id is none
    assert not (prepared / attach_marks.FILE).exists()


def test_a_line_that_cannot_be_read_is_passed_over(tmp_path):
    prepared, attach, status, _ = prepare(tmp_path)
    good = json.dumps({"entry_id": attach, "mark": "done", "at": NOW.isoformat(), "by": "buyer"})
    (prepared / attach_marks.FILE).write_bytes(("not json\n" + good + '\n{"entry_id": "' + status + '", "mark": "bogus", "at": "x"}\n'
                                                '{"entry_id": "a", "mark": "done"').encode())
    assert attach_marks.done(prepared) == {attach: NOW.isoformat()}
    assert attach_marks.read(prepared)[1] == 3
    assert attach_marks.mark_done(prepared, [status], NOW) == 1                       # appended on a line of its own after a cut line
    assert set(attach_marks.done(prepared)) == {attach, status}


def test_two_presses_at_once_mark_a_step_once(tmp_path):
    prepared, attach, status, _ = prepare(tmp_path)
    results = []
    threads = [threading.Thread(target=lambda: results.append(attach_marks.mark_done(prepared, [attach, status], NOW))) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(results) == [0, 0, 0, 0, 0, 2]
    assert len((prepared / attach_marks.FILE).read_text(encoding="utf-8").splitlines()) == 2


def test_values_of_the_group_name_the_kind_of_step(tmp_path):
    assert attach_marks.value("attach", "abc") == "attach:abc" and attach_marks.value("status", "abc") == "status:abc"
    assert attach_marks.parse("status:abc") == ("status", "abc")
    assert attach_marks.parse("abc+def") is None and attach_marks.parse("attach:") is None and attach_marks.parse("") is None
