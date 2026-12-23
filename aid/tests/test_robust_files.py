"""Tests of the files of a case that cannot be read (aid/runner.py, aid/review/status.py, aid/notify.py), of a case that another program holds
for a moment, and of the stop file that ends a batch at the edge of a case."""
import json
from datetime import datetime, timedelta

import pytest

import aid.runner
from aid import pipeline
from aid.case import Case
from aid.notify import build_digest
from aid.pipeline import CaseResult, run_case
from aid.review import status
from aid.review.i18n import STRINGS
from aid.runner import _Loop, _pass, run_loop
from aid.tests.conftest import deps
from aid.tests.test_runner import loop_deps, opened

DAY = datetime(2026, 11, 12, 9, 0)


def state_of(d) -> dict:
    return json.loads((d.settings.cases_root / "digest_state.json").read_text(encoding="utf-8"))


def damaged_cases(tmp_path, madeup_out):
    """Three cases run, one with a case.json, one with a result and one with an audit record that a power cut left empty."""
    d = loop_deps(tmp_path, madeup_out, clock=DAY)
    cases = [opened(d, madeup_out, name, po) for name, po in (("MU01", "250101"), ("MU02", "250102"), ("MU03", "250103"))]
    for case in cases:
        run_case(case, d)
    (cases[0].root / "case.json").write_bytes(b"")
    (cases[1].root / "steps" / "08_result.json").write_bytes(b"")
    (cases[2].root / "audit.json").write_bytes(b"")
    return d, cases


def test_the_runner_notes_the_case_folders_it_cannot_read_at_its_start_and_once_a_day(tmp_path, madeup_out):
    """At the start of the loop, also when STOP keeps it from making a pass, and then once a day at a pass: the unreadable files are
    kept in the state file by case, with the file and the time it was first seen; a case that reads again is taken out."""
    d, cases = damaged_cases(tmp_path, madeup_out)
    stop = tmp_path / "STOP"
    stop.write_text("")
    assert run_loop(d, stop, poll_seconds=0) == 0
    noted = state_of(d)["damaged_cases"]
    assert {case_id: record["file"] for case_id, record in noted.items()} == {
        cases[0].case_id: "case.json", cases[1].case_id: "08_result.json", cases[2].case_id: "audit.json"}
    assert all(record["since"] == DAY.isoformat() for record in noted.values())
    # the buyer gave the first document again: its case.json reads, the others stay; not looked at again within the day
    stop.unlink()
    clock = [DAY]
    loop = _Loop(d.model_copy(update={"clock": lambda: clock[0]}))
    _pass(loop)                                                                 # this run's first look
    (cases[2].root / "audit.json").write_text("{}")                             # mended: not looked at again within the day
    clock[0] = DAY + timedelta(hours=2)
    _pass(loop)
    assert set(state_of(d)["damaged_cases"]) == set(noted)
    clock[0] = DAY + timedelta(days=1, minutes=1)
    _pass(loop)
    assert set(state_of(d)["damaged_cases"]) == {cases[0].case_id, cases[1].case_id}


def test_a_case_that_reads_again_is_taken_out_of_the_note(tmp_path, madeup_out):
    d, cases = damaged_cases(tmp_path, madeup_out)
    root = d.settings.cases_root
    state = aid.runner._load_state(root, DAY)
    aid.runner._look_through(root, state, DAY, set())
    assert len(state["damaged_cases"]) == 3
    (cases[2].root / "audit.json").write_text('{"a": 1}')
    aid.runner._look_through(root, state, DAY + timedelta(hours=1), set())
    assert set(state["damaged_cases"]) == {cases[0].case_id, cases[1].case_id}
    assert state["damaged_cases"][cases[0].case_id]["since"] == DAY.isoformat()         # the time it was first seen stays


def test_the_status_of_the_page_names_the_damaged_cases(tmp_path, madeup_out):
    """One entry in the problems of the status, with the case ids, and its words in both languages tell what the buyer does."""
    d, cases = damaged_cases(tmp_path, madeup_out)
    root = d.settings.cases_root
    state = aid.runner._load_state(root, DAY)
    aid.runner._look_through(root, state, DAY, set())
    aid.runner._save_state(root, state)
    seen = status.assistant(None, root, d.settings, DAY)
    problem = next(problem for problem in status.problems(seen, []) if problem.kind == "damaged")
    assert problem.n == 3 and set(problem.ids) == {case.case_id for case in cases}
    from aid.review.page import _problem_text
    for language, hint in (("nl", "inbox/processed"), ("en", "inbox/processed")):
        text = _problem_text(problem, STRINGS[language])
        assert cases[0].case_id in text and hint in text


def test_a_damaged_note_that_cannot_be_read_shows_nothing_extra(tmp_path, madeup_out):
    d = loop_deps(tmp_path, madeup_out, clock=DAY)
    (d.settings.cases_root).mkdir(exist_ok=True)
    (d.settings.cases_root / "digest_state.json").write_text(json.dumps({"damaged_cases": ["x", 3]}))
    seen = status.assistant(None, d.settings.cases_root, d.settings, DAY)
    assert seen.damaged == () and all(problem.kind != "damaged" for problem in status.problems(seen, []))


def test_the_digest_has_one_line_on_the_damaged_cases(tmp_path, madeup_out):
    d, cases = damaged_cases(tmp_path, madeup_out)
    for language, words in (("nl", "inbox/processed"), ("en", "inbox/processed")):
        settings = d.settings.model_copy(update={"language": language})
        digest = build_digest([], [], settings, DAY.date(), damaged=[cases[0].case_id, cases[1].case_id])
        assert digest.text.count(cases[0].case_id) == 1 and cases[1].case_id in digest.text and words in digest.text
    assert "inbox/processed" not in build_digest([], [], d.settings, DAY.date()).text


def test_a_waiting_case_whose_audit_record_is_damaged_still_comes_back_to_the_buyer(tmp_path, madeup_out):
    """escalate_pending ends the wait whatever the state of audit.json; the damaged file is left as it is for the look through."""
    d = loop_deps(tmp_path, madeup_out, clock=DAY)
    from aid.tests.test_pipeline import mailing
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox")
    case = opened(d, madeup_out, "MU17", "250117")
    assert run_case(case, d).status == "waiting"
    (case.root / "audit.json").write_bytes(b"")
    end = DAY + timedelta(days=6)
    assert pipeline.escalate_pending(d.settings.cases_root, end, d.settings) == [(case.case_id, "no answer in 3 working days")]
    assert CaseResult.model_validate(case.read_step("result")).status == "review" and (case.root / "audit.json").read_bytes() == b""
    assert pipeline.escalate_pending(d.settings.cases_root, end, d.settings) == []


# --- a file that another program holds ---

def held(monkeypatch, times: int, name: str = "03_version.json"):
    """The first `times` writes of the step file `name` fail as a file held by another program does."""
    real, state = Case.write_step, {"n": 0}

    def write_step(self, n, step, payload):
        if step == "version" and state["n"] < times:
            state["n"] += 1
            raise PermissionError(13, "Access is denied", name)
        return real(self, n, step, payload)
    monkeypatch.setattr(Case, "write_step", write_step)
    return state


def result_file(case):
    return case.root / "steps" / "08_result.json"


def test_a_case_held_by_another_program_is_run_again_three_times_and_then_fails_as_before(tmp_path, madeup_out, monkeypatch):
    """Nothing was written or sent yet: the case keeps no result, the runner counts the tries in its state file, and the third
    refusal fails the case as it did before."""
    d = loop_deps(tmp_path, madeup_out, clock=DAY)
    case = opened(d, madeup_out, "MU01", "250101")
    held(monkeypatch, 99)
    loop = _Loop(d)
    _pass(loop)
    assert not result_file(case).exists() and state_of(d)["held_cases"] == {case.case_id: 1}
    _pass(loop)
    assert not result_file(case).exists() and state_of(d)["held_cases"] == {case.case_id: 2}
    _pass(loop)
    monkeypatch.undo()
    result = CaseResult.model_validate(case.read_step("result"))
    assert result.status == "failed" and "PermissionError" in result.error and "held_cases" not in state_of(d)


def test_a_case_held_for_a_moment_runs_at_the_next_pass(tmp_path, madeup_out, monkeypatch):
    d = loop_deps(tmp_path, madeup_out, clock=DAY)
    case = opened(d, madeup_out, "MU01", "250101")
    held(monkeypatch, 1)
    loop = _Loop(d)
    _pass(loop)
    assert not result_file(case).exists()
    _pass(loop)
    assert CaseResult.model_validate(case.read_step("result")).status == "closed" and "held_cases" not in state_of(d)


def test_a_case_that_wrote_something_is_not_run_again_when_it_is_held(tmp_path, madeup_out, monkeypatch):
    """A write log that holds a line: the case fails as before, at once."""
    d = loop_deps(tmp_path, madeup_out, clock=DAY)
    case = opened(d, madeup_out, "MU01", "250101")
    r = run_case(case, d)
    result_file(case).unlink()
    (case.root / "write_log.jsonl").write_text(r.write_entries[0].model_dump_json() + "\n", encoding="utf-8")
    d = d.model_copy(update={"retry_held": True})
    real = Case.write_step

    def refused(self, n, step, payload):
        if step == "result":
            raise PermissionError(13, "Access is denied", "08_result.json")
        return real(self, n, step, payload)
    monkeypatch.setattr(Case, "write_step", refused)
    with pytest.raises(PermissionError):
        run_case(case, d)
