"""Tests of the slip of a settings file (aid/settings.py: slip, keep_last_working, restore_last_working): where the first wrong character
stands, a copy of the last working file beside it, and putting it back, also while a save of the page lands between."""
import json
import os
import stat
import threading
from pathlib import Path

import pytest

from aid.settings import (LAST_WORKING, WITH_SLIP, Slip, SettingsInvalid, keep_last_working, load_settings, restore_last_working, slip,
                          update_settings_file)
from aid.tests.test_settings_tab import settings_file


def broken(path: Path) -> None:
    path.write_text(path.read_text(encoding="utf-8").replace('"price_pct": "2.0"', '"price_pct": 2.0,\n    "scan_reading": True'), encoding="utf-8")


def test_a_file_that_reads_has_no_slip(tmp_path):
    assert slip(settings_file(tmp_path)) is None


def test_a_missing_file_a_file_of_no_text_and_a_file_that_is_no_json_object_are_told(tmp_path):
    assert slip(tmp_path / "none.json") == Slip("missing")
    path = tmp_path / "settings.json"
    path.write_bytes(b"\xff\xfe\x00bad")
    assert slip(path) == Slip("unreadable")
    path.write_text("[1, 2]", encoding="utf-8")
    assert slip(path).kind == "fields"


def test_a_slip_is_told_by_its_line_and_character_and_never_by_a_value(tmp_path):
    path = settings_file(tmp_path)
    broken(path)
    found = slip(path)
    text = path.read_text(encoding="utf-8").splitlines()
    assert found.kind == "json" and text[found.line - 1].lstrip().startswith('"scan_reading": True') or found.line > 0
    assert text[found.line - 1][found.char - 1:].startswith("True")
    assert not hasattr(found, "value") and "True" not in repr(found)


def test_a_value_the_settings_refuse_is_told_by_its_field(tmp_path):
    path = settings_file(tmp_path, scan_reading="maybe")
    found = slip(path)
    assert found == Slip("fields", fields=("scan_reading",)) and "maybe" not in repr(found)


def test_the_copy_is_made_when_the_file_validates_and_not_when_it_does_not(tmp_path):
    path = settings_file(tmp_path)
    assert keep_last_working(path) is True
    copy = tmp_path / LAST_WORKING
    assert copy.read_bytes() == path.read_bytes()
    assert keep_last_working(path) is False                                      # nothing changed: nothing written
    before = copy.read_bytes()
    broken(path)
    assert keep_last_working(path) is False and copy.read_bytes() == before     # a file with a slip is never the copy


def test_the_copy_follows_a_save_and_has_the_access_of_the_file(tmp_path):
    path = settings_file(tmp_path)
    path.chmod(0o600)
    keep_last_working(path)
    update_settings_file(path, {"scan_reading": True})
    keep_last_working(path)
    assert json.loads((tmp_path / LAST_WORKING).read_text(encoding="utf-8"))["scan_reading"] is True
    if os.name != "nt":
        assert stat.S_IMODE((tmp_path / LAST_WORKING).stat().st_mode) == 0o600
    assert sorted(p.name for p in tmp_path.iterdir()) == ["settings.json", LAST_WORKING]


def test_restoring_puts_the_copy_back_and_keeps_the_file_with_the_slip(tmp_path):
    path = settings_file(tmp_path, scan_reading=False)
    keep_last_working(path)
    good = path.read_bytes()
    broken(path)
    bad = path.read_bytes()
    restore_last_working(path)
    assert path.read_bytes() == good and (tmp_path / WITH_SLIP).read_bytes() == bad
    assert slip(path) is None and load_settings(path).scan_reading is False


def test_restoring_without_a_copy_or_with_a_copy_that_does_not_validate_changes_nothing(tmp_path):
    path = settings_file(tmp_path)
    broken(path)
    before = path.read_bytes()
    with pytest.raises(FileNotFoundError):
        restore_last_working(path)
    (tmp_path / LAST_WORKING).write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError):
        restore_last_working(path)
    assert path.read_bytes() == before and sorted(p.name for p in tmp_path.iterdir()) == ["settings.json", LAST_WORKING]
    (tmp_path / LAST_WORKING).write_text(json.dumps({"scan_reading": "maybe"}), encoding="utf-8")
    with pytest.raises(SettingsInvalid):
        restore_last_working(path)


def test_a_save_and_a_restore_at_the_same_moment_both_end_with_a_file_that_reads(tmp_path):
    """The page's save and the press of the restore take the same lock: whichever comes second finds a file it can work with."""
    path = settings_file(tmp_path)
    keep_last_working(path)
    broken(path)
    results = []

    def save():
        try:
            update_settings_file(path, {"price_pct": "3.0"})
            results.append("saved")
        except ValueError:                       # a file that is no JSON (SettingsInvalid is one too)
            results.append("refused")

    threads = [threading.Thread(target=save), threading.Thread(target=lambda: restore_last_working(path))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert slip(path) is None and sorted(results) in (["refused"], ["saved"])
    assert not [p for p in tmp_path.iterdir() if p.name.endswith(".tmp")]
