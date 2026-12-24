"""Tests of the readings made side by side (aid/readings.py, the setting parallel_readings): the records of a pass are the same as one by
one, a service that refuses keeps the rules of today, the check with the order in hand is read ahead too, and the parts the threads share
(the Microsoft application, the work folder) are safe."""
import json
import re
import threading
import time

import pytest
from pydantic import ValidationError

from aid.case import work_copy_folder
from aid.connections.microsoft import MicrosoftAccount
from aid.pipeline import planned_reading
from aid.readers.copilot_client import CopilotError
from aid.readings import Readings
from aid.runner import _Loop, _pass
from aid.settings import Settings
from aid.tests.conftest import SETTINGS
from aid.tests.test_runner import loop_deps, opened
from aid.tests.test_pipeline import NOW

CASES = [(f"MU{number:02d}", f"2501{number:02d}") for number in range(1, 11)]


class Slow:
    """The reader of the parser made slow, which counts how many readings are at the same time and keeps the order they began in."""

    def __init__(self, reader, delay=0.15, fail=None):
        self.reader, self.delay, self.fail = reader, delay, fail
        self.now = self.most = 0
        self.began, self.lock = [], threading.Lock()

    def __call__(self, path, kind):
        with self.lock:
            self.now += 1
            self.most = max(self.most, self.now)
            self.began.append(path.name)
        try:
            time.sleep(self.delay)
            if self.fail is not None and self.fail in path.name:
                raise CopilotError("made-up: the service is down")
            return self.reader(path, kind)
        finally:
            with self.lock:
                self.now -= 1


def one_pass(tmp_path, madeup_out, workers, **slow):
    d = loop_deps(tmp_path, madeup_out, clock=NOW)
    d = d.model_copy(update={"settings": d.settings.model_copy(update={"parallel_readings": workers})})
    for name, po in CASES:
        opened(d, madeup_out, name, po)
    reader = Slow(d.reader, **slow)
    d = d.model_copy(update={"reader": reader})
    _pass(_Loop(d))
    return d, reader


def records(d) -> dict[str, str]:
    """Everything a pass writes to the cases root, as text with the random ids and the folder of the pass made equal. The folder is replaced
    as a record holds it, which on Windows is with each backslash doubled, and then as it is."""
    root, found = d.settings.cases_root, {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name not in ("audit.json", "runner.log") and "tmp" not in path.relative_to(root).parts[:1]:
            text = path.read_text(encoding="utf-8", errors="replace").replace(json.dumps(str(root.parent))[1:-1], "ROOT").replace(str(root.parent), "ROOT")
            found[str(path.relative_to(root))] = re.sub(r"[0-9a-f]{32}", "ID", text)
    return found


def test_the_setting_is_a_whole_number_from_one_to_four_and_one_by_default():
    assert SETTINGS.parallel_readings == 1 and "parallel_readings" not in SETTINGS.model_dump(mode="json")
    for value in (2, 4):
        assert Settings.model_validate(SETTINGS.model_dump() | {"parallel_readings": value}).model_dump(mode="json")["parallel_readings"] == value
    for value in (0, 5, -1):
        with pytest.raises(ValidationError):
            Settings.model_validate(SETTINGS.model_dump() | {"parallel_readings": value})


def test_a_pass_of_ten_cases_writes_the_same_records_with_one_reading_and_with_three(tmp_path, madeup_out):
    """The readings overlap with three, and every file of the pass is the same as with one, apart from the random ids."""
    one, reading_one = one_pass(tmp_path / "one", madeup_out, 1)
    three, reading_three = one_pass(tmp_path / "three", madeup_out, 3)
    assert reading_one.most == 1 and 2 <= reading_three.most <= 3
    first, second = records(one), records(three)
    assert first.keys() == second.keys() and len(first) > 60
    assert [name for name in first if first[name] != second[name]] == []
    assert len(list(one.settings.cases_root.glob("*/steps/08_result.json"))) == 10


def test_a_service_that_refuses_keeps_the_rules_of_today(tmp_path, madeup_out):
    """The third document is refused: the cases before it ran, the others wait for the next pass, the readings that had not started
    were taken back, and the state and the results are those of the pass that read one by one."""
    serial, _ = one_pass(tmp_path / "one", madeup_out, 1, fail="MU03")
    parallel, reading = one_pass(tmp_path / "three", madeup_out, 3, fail="MU03")
    assert sorted(reading.began) == ["MU01_conf.pdf", "MU02_conf.pdf", "MU03_conf.pdf"]
    assert records(serial) == records(parallel)
    assert len(list(parallel.settings.cases_root.glob("*/steps/08_result.json"))) == 2


def test_the_check_with_the_order_in_hand_is_read_ahead_too(tmp_path, madeup_out):
    """planned_reading names the check when it applies, and the reader otherwise; the reading is made in a thread of its own and given
    to the run that asks for the same call, once."""
    d = loop_deps(tmp_path, madeup_out, clock=NOW)
    case = opened(d, madeup_out, "MU01", "250101")
    seen = []

    def checker(path, ordered):
        seen.append(threading.current_thread().name)
        return ("document", "match", [], {"free_answer": ""})
    with_checker = d.model_copy(update={"checker": checker})
    kind, path, ordered = planned_reading(case, with_checker)
    assert kind == "check" and path == case.input_files[0] and ordered == d.store.candidates("250101", "confirmation")[0].document
    assert planned_reading(case, d) == ("read", case.input_files[0], "confirmation")
    readings = Readings(with_checker, [(kind, path, ordered)], 2)
    taken = readings.with_readings()
    assert taken.checker(path, ordered)[0] == "document" and seen[0].startswith("aid-reading")
    assert taken.checker(path, ordered)[0] == "document" and len(seen) == 2 and seen[1] == threading.current_thread().name   # once only
    readings.close()


def test_no_reading_is_planned_for_a_case_that_is_run_already_or_cut_off(tmp_path, madeup_out):
    d = loop_deps(tmp_path, madeup_out, clock=NOW)
    case = opened(d, madeup_out, "MU01", "250101")
    (case.root / "write_log.jsonl").write_text('{"x": 1}\n')
    assert planned_reading(case, d) is None


# --- what the threads share ---

def test_the_microsoft_application_is_made_once_whatever_the_number_of_threads(tmp_path, monkeypatch):
    made, gate = [], threading.Barrier(6)

    def application(*args, **kwargs):
        time.sleep(0.05)
        made.append(object())
        return made[-1]
    monkeypatch.setattr("aid.connections.microsoft.msal.PublicClientApplication", application)

    class Store:
        def token_cache(self):
            return None
    account, got = MicrosoftAccount("t", "c", Store()), []

    def ask():
        gate.wait()
        got.append(account.application())
    threads = [threading.Thread(target=ask) for _ in range(6)]
    [thread.start() for thread in threads]
    [thread.join() for thread in threads]
    assert len(made) == 1 and len(set(map(id, got))) == 1


def test_the_work_folder_stays_while_a_copy_is_in_use_and_goes_after_the_last(tmp_path):
    """Threads enter and leave the work folder at all moments: none finds it gone, and it is removed with its parents when the last is done."""
    work, errors, gate = tmp_path / "cases" / "tmp" / "work", [], threading.Barrier(8)

    def copy():
        gate.wait()
        try:
            for number in range(60):
                with work_copy_folder(work, "aid_") as folder:
                    (folder / "x.pdf").write_bytes(b"x")
        except Exception as error:
            errors.append(error)
    threads = [threading.Thread(target=copy) for _ in range(8)]
    [thread.start() for thread in threads]
    [thread.join() for thread in threads]
    assert errors == [] and not (tmp_path / "cases").exists() or not work.exists()
    assert not work.exists()
