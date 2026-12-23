"""Tests that the files of a case are flushed and synced before they count as written (aid/durable.py): a file renamed over another is
synced before the rename, and an appended line is synced before the call returns."""
import json
import os
from datetime import datetime

import aid.case
import aid.messaging
import aid.patient_replace
from aid.case import _write_json
from aid.execution.ops import WriteOp
from aid.tests.conftest import read_csv
from aid.execution.writer import PreparedWriter, WriteLog


def watch(monkeypatch):
    """Record the order of the fsyncs of files and the renames: ("fsync", the size of the file at that moment) and ("replace", name)."""
    events, real_fsync, real_replace = [], os.fsync, os.replace

    def fsync(fd):
        events.append(("fsync", os.fstat(fd).st_size))
        return real_fsync(fd)

    def replace(source, target):
        events.append(("replace", os.path.basename(str(target))))
        return real_replace(source, target)
    monkeypatch.setattr(os, "fsync", fsync)
    monkeypatch.setattr(os, "replace", replace)
    return events


def test_a_json_file_is_synced_before_it_is_renamed_over_the_old_one(tmp_path, monkeypatch):
    events = watch(monkeypatch)
    _write_json(tmp_path / "record.json", {"a": 1})
    kinds = [event[0] for event in events]
    assert kinds.index("fsync") < kinds.index("replace") and ("replace", "record.json") in events
    assert events[kinds.index("fsync")][1] > 0                 # the data was in the file when it was synced
    assert json.loads((tmp_path / "record.json").read_text()) == {"a": 1}


def test_an_appended_line_of_the_messages_is_synced(tmp_path, monkeypatch):
    events = watch(monkeypatch)
    aid.messaging._append_line(tmp_path / "messages" / "sent.jsonl", "{}")
    assert [event[0] for event in events] == ["fsync"] and events[0][1] == 3


def test_a_write_log_entry_and_a_prepared_row_are_synced(tmp_path, monkeypatch):
    op = WriteOp(kind="po_line_price", po_number="250101", version=1, line_id="1", old_value="1", new_value="2")
    entry = PreparedWriter(tmp_path / "prepared").apply(op, "250101_x", "R04", {}, datetime(2026, 11, 12, 9, 0))
    events = watch(monkeypatch)
    PreparedWriter(tmp_path / "prepared").apply(op, "250101_x", "R04", {}, datetime(2026, 11, 12, 9, 0))
    assert [event[0] for event in events] == ["fsync"]
    log = WriteLog(tmp_path)
    events.clear()
    log.append(entry)
    assert [event[0] for event in events] == ["fsync"] and log.entries() == [entry]
    assert len(read_csv(tmp_path / "prepared" / "prepared_changes.csv")) == 2


def test_the_decisions_the_dispositions_and_the_extra_lists_are_synced(tmp_path, monkeypatch):
    from aid.execution.by_hand import _append
    events = watch(monkeypatch)
    _append(tmp_path / "list.jsonl", ["{}"])
    assert [event[0] for event in events] == ["fsync"]
