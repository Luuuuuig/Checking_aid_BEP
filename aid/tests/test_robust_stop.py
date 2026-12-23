"""Tests of the stop file that ends a batch at the edge of a case (aid/runner.py, _run_cases)."""
from datetime import datetime

from aid.runner import _Loop, _pass, run_loop
from aid.tests.test_runner import loop_deps, opened

DAY = datetime(2026, 11, 12, 9, 0)


def result_file(case):
    return case.root / "steps" / "08_result.json"


def test_a_stop_during_a_batch_ends_at_the_edge_of_a_case(tmp_path, madeup_out):
    """The stop file appears while the first of three cases is read: the others are not run in this pass, and are run after the next
    start."""
    d = loop_deps(tmp_path, madeup_out, clock=DAY)
    cases = [opened(d, madeup_out, name, po) for name, po in (("MU01", "250101"), ("MU02", "250102"), ("MU03", "250103"))]
    stop = tmp_path / "STOP"
    reader = d.reader

    def reading(path, kind):
        stop.write_text("")
        return reader(path, kind)
    d = d.model_copy(update={"reader": reading})
    loop = _Loop(d)
    loop.stop_file = stop
    _pass(loop)
    assert [result_file(case).exists() for case in cases] == [True, False, False]
    stop.unlink()
    d = d.model_copy(update={"reader": reader})
    _pass(_Loop(d))
    assert all(result_file(case).exists() for case in cases)


def test_run_loop_gives_the_stop_file_to_the_pass(tmp_path, madeup_out):
    d = loop_deps(tmp_path, madeup_out, clock=DAY)
    cases = [opened(d, madeup_out, name, po) for name, po in (("MU01", "250101"), ("MU02", "250102"))]
    stop = tmp_path / "STOP"
    reader = d.reader

    def reading(path, kind):
        stop.write_text("")
        return reader(path, kind)
    assert run_loop(d.model_copy(update={"reader": reading}), stop, poll_seconds=0, max_passes=3) == 1
    assert [result_file(case).exists() for case in cases] == [True, False]
