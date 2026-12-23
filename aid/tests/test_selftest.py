"""Tests of the self-test (aid/selftest.py): made-up cases through the chain in a temporary folder, with nothing of the assistant's own
folders, lists or settings touched, within the minute, and in words."""
import hashlib
import socket
import tempfile
import time
from pathlib import Path

import pytest

from aid import selftest
from aid.review.i18n import STRINGS


def snapshot(folder: Path) -> dict:
    return {str(path.relative_to(folder)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(folder.rglob("*")) if path.is_file()}


@pytest.fixture
def own(tmp_path, monkeypatch):
    """The assistant's own folders and settings, made up, that the test must leave alone."""
    for name in ("cases", "po_store", "inbox", "prepared"):
        (tmp_path / name).mkdir()
    (tmp_path / "settings.json").write_text('{"made": "up"}', encoding="utf-8")
    (tmp_path / "cases" / "250101_x.txt").write_text("a case", encoding="utf-8")
    (tmp_path / "inbox" / "doc.pdf").write_bytes(b"%PDF")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_five_made_up_cases_go_through_the_chain_and_the_sentence_says_five_of_five(own):
    result = selftest.run(ocr=False)
    cases = [check for check in result.checks if check.key == "case"]
    assert len(cases) == 5 and all(check.ok for check in cases), result
    assert [check.key for check in result.checks if check.ok is None] == ["ocr"]
    assert result.good == len(result.done) == 8 and result.seconds < 60
    assert selftest.sentence(result, STRINGS["nl"]) == "8 van 8 goed" and selftest.sentence(result, STRINGS["en"]) == "8 of 8 good"


def test_nothing_of_the_assistant_is_touched_and_the_temporary_folder_is_gone(own):
    before = snapshot(own)
    temporary = Path(tempfile.gettempdir())
    left = {path.name for path in temporary.glob("inkoop-zelftest-*")}
    selftest.run(ocr=False, cases=("MU01", "MU02"))
    assert snapshot(own) == before
    assert {path.name for path in temporary.glob("inkoop-zelftest-*")} == left


def test_the_test_makes_no_web_call_and_sends_nothing(own, monkeypatch):
    def refuse(*args, **kwargs):
        raise OSError("no network in the tests")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    result = selftest.run(ocr=False, cases=("MU01", "MU04"))
    assert result.good == len(result.done)


def test_a_step_that_fails_is_named_with_what_to_do_and_the_others_still_run(own, monkeypatch):
    monkeypatch.setattr(selftest, "_pictures", lambda: (_ for _ in ()).throw(RuntimeError("no font")))
    result = selftest.run(ocr=False, cases=("MU01",))
    assert [(check.key, check.ok) for check in result.checks if check.ok is not True and check.ok is not None] == [("pictures", False)]
    assert result.good == len(result.done) - 1
    text = selftest.sentence(result, STRINGS["nl"])
    assert text.startswith("3 van 4 goed.") and "Lettertypen en de afbeelding van een pagina" in text and "opnieuw worden geïnstalleerd" in text
    assert "RuntimeError" not in text and "no font" not in text


def test_a_failed_case_names_the_step_it_failed_at(own, monkeypatch):
    monkeypatch.setattr(selftest, "_cases", lambda folder, cases: [selftest.Check("case", False, "read_document")])
    text = selftest.sentence(selftest.run(ocr=False), STRINGS["nl"])
    assert "(stap: het lezen van het document)" in text and "Maak een hulpbestand" in text


def test_a_run_that_takes_too_long_does_not_start_its_later_steps(own):
    clock = iter([0.0, 0.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0])
    result = selftest.run(ocr=False, now=lambda: next(clock))
    assert result.checks[0].ok is True and all(check.ok is False and check.detail == "too slow" for check in result.checks[1:4])


def test_the_text_recognition_is_part_of_the_test_only_when_it_is_here(own, monkeypatch):
    monkeypatch.setattr(selftest, "_ocr", lambda: selftest.Check("ocr", True))
    result = selftest.run(ocr=True, cases=("MU01",))
    assert [check.ok for check in result.checks if check.key == "ocr"] == [True] and len(result.done) == 5
    assert selftest.run(ocr=False, cases=("MU01",)).checks[-1] == selftest.Check("ocr", None)


def test_the_text_recognition_step_reads_a_small_picture_when_the_package_is_here(own):
    from aid.review import extras
    if not extras.ocr_found():
        pytest.skip("text recognition is not installed here")
    started = time.monotonic()
    assert selftest._ocr().ok is True and time.monotonic() - started < 60


def test_the_texts_of_every_step_are_in_both_languages():
    for language in ("nl", "en"):
        strings = STRINGS[language]
        for key in ("parts", "pictures", "writing", "case", "ocr"):
            assert strings[f"selftest:{key}"].strip() and strings[f"selftest_fix:{key}"].strip()
        for key in ("selftest_title", "selftest_intro", "selftest_button", "selftest_running", "selftest_result", "selftest_failed"):
            assert strings[key].strip()
