"""Tests of a case that cannot be read and whose document is given to the assistant again (aid/runner.py, aid/sources/mailbox.py,
aid/linked.py): the page asks for that, so the intake takes the document, and the note of the damaged case goes."""
import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

import aid.runner as runner
from aid import notify
from aid.review.i18n import STRINGS
from aid.case import load_case
from aid.review.close import finish_replaced
from aid.runner import _Loop, _pass
from aid.sources.mailbox import open_free
from aid.tests.conftest import deps
from aid.tests.test_pipeline import mailing

DAY = datetime(2026, 11, 12, 9, 0)
FILES = ["case.json", "steps/08_result.json", "audit.json", "messages/sent.jsonl", "decisions.jsonl"]


class Aid:
    """The runner's loop on a root of its own, with a clock the test moves; MU17 asks the supplier and then waits."""

    def __init__(self, tmp_path, madeup_out, **settings):
        self.inbox, self.madeup, self.now = tmp_path / "inbox", madeup_out, [DAY]
        self.inbox.mkdir()
        d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox")
        d = d.model_copy(update={"clock": lambda: self.now[0], "settings": d.settings.model_copy(update={"watched_folder": self.inbox} | settings)})
        self.root, self.loop = d.settings.cases_root, _Loop(d)

    def give(self, source: Path | None = None, minutes: int = 5) -> None:
        """Put the document (by default the made-up confirmation again) into the inbox and make a pass."""
        shutil.copy(source or self.madeup / "MU17_conf.pdf", self.inbox / "confirmation.pdf")
        self.pass_after(minutes)

    def pass_after(self, minutes: int = 0, days: int = 0) -> None:
        self.now[0] += timedelta(minutes=minutes, days=days)
        _pass(self.loop)

    def cases(self) -> list[Path]:
        return sorted(self.root.glob("250117_*"))

    def state(self, key: str = "damaged_cases"):
        return json.loads((self.root / "digest_state.json").read_text(encoding="utf-8")).get(key, {})

    def damaged(self, name: str) -> Path:
        """A first case of the document, one file of it cut off, and the pass of the next day that notes it."""
        self.give()
        [case] = self.cases()
        (case / name).write_bytes(b"{")
        self.pass_after(days=1)
        assert list(self.state()) == [case.name], self.state()
        return case


def contents(folder: Path) -> dict:
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


@pytest.mark.parametrize("name", FILES)
def test_the_document_of_a_damaged_case_is_taken_again_and_the_note_goes_in_the_same_pass(tmp_path, madeup_out, name):
    aid = Aid(tmp_path, madeup_out)
    old = aid.damaged(name)
    before = contents(old)
    aid.give()
    assert len(aid.cases()) == 2
    new = aid.cases()[1]
    assert json.loads((new / "steps" / "08_result.json").read_text(encoding="utf-8"))["status"] == "waiting"
    assert aid.state() == {}
    assert contents(old) == before                              # nothing of the damaged case is changed
    aid.give()                                                  # the new case holds the document now
    aid.pass_after(days=1)
    assert len(aid.cases()) == 2 and aid.state() == {}


def test_a_damaged_case_that_is_not_noted_holds_its_document(tmp_path, madeup_out):
    aid = Aid(tmp_path, madeup_out)
    aid.give()
    (aid.cases()[0] / "steps" / "08_result.json").write_bytes(b"{")       # after the look of this day
    aid.give()
    assert len(aid.cases()) == 1


def test_a_noted_case_that_reads_at_that_moment_holds_its_document(tmp_path, madeup_out):
    aid = Aid(tmp_path, madeup_out)
    aid.give()
    [case] = aid.cases()
    path = case / "audit.json"
    whole = path.read_bytes()
    path.write_bytes(b"{")
    aid.pass_after(days=1)
    path.write_bytes(whole)
    aid.give()
    assert len(aid.cases()) == 1


def test_a_case_replaced_by_a_damaged_one_does_not_hold_the_document(tmp_path, madeup_out):
    """A case that was checked again stands closed beside its successor, with the same document."""
    aid = Aid(tmp_path, madeup_out)
    aid.give()
    first = load_case(aid.root, aid.cases()[0].name)
    second = open_free(aid.root, first.kind, first.input_files, first.po_number, aid.now[0] + timedelta(minutes=1))
    finish_replaced(first, second.case_id, aid.now[0], "nl")
    aid.pass_after(minutes=2)
    old, new = aid.cases()
    (new / "steps" / "08_result.json").write_bytes(b"{")
    aid.pass_after(days=1)
    aid.give()
    assert len(aid.cases()) == 3 and aid.state() == {}


def test_the_document_is_taken_a_third_time_when_the_second_case_is_damaged_too(tmp_path, madeup_out):
    aid = Aid(tmp_path, madeup_out)
    aid.damaged("audit.json")
    aid.give()
    (aid.cases()[1] / "audit.json").write_bytes(b"{")
    aid.pass_after(days=1)
    assert list(aid.state()) == [case.name for case in aid.cases()]     # no readable case holds the document: both are named
    aid.give()
    assert len(aid.cases()) == 3 and aid.state() == {}


@pytest.mark.parametrize("name", FILES)
def test_with_linked_confirmations_the_damaged_case_is_left_as_it_is(tmp_path, madeup_out, name):
    """The new case asks its own question: nothing counts as asked by the case that cannot be read, and nothing replaces that case."""
    aid = Aid(tmp_path, madeup_out, linked_confirmations=True)
    old = aid.damaged(name)
    before = contents(old)
    aid.give()
    aid.pass_after(days=1)
    new = aid.cases()[1]
    result = json.loads((new / "steps" / "08_result.json").read_text(encoding="utf-8"))
    assert result["status"] == "waiting" and [message["status"] for message in result["messages"]] == ["sent"]
    assert contents(old) == before and aid.state() == {}


def test_with_nothing_damaged_a_document_given_again_costs_no_file_more(tmp_path, madeup_out):
    """The scan reads each case.json once to find that it holds the document, and no other file of a case."""
    aid = Aid(tmp_path, madeup_out)
    aid.give()
    seen, watching = [], [False]

    def hook(event, args):
        if watching[0] and event == "open" and isinstance(args[0], str) and args[0].startswith(str(aid.root / "250117_")):
            seen.append(Path(args[0]).relative_to(aid.cases()[0]).as_posix())
    sys.addaudithook(hook)
    original = runner.scan_folder

    def scan(*args, **kwargs):
        watching[0] = True
        try:
            return original(*args, **kwargs)
        finally:
            watching[0] = False
    runner.scan_folder = scan
    try:
        aid.give()
    finally:
        runner.scan_folder = original
    assert len(aid.cases()) == 1 and seen == ["case.json"]


def test_the_words_tell_what_happens(tmp_path, madeup_out):
    """The case of a damaged audit record or messages file is still in the list, so no text says that it is not; each says that the
    document is checked again from the start."""
    for language, again, never in (("nl", "vanaf het begin", "niet in de lijst"), ("en", "from the start", "not in the list")):
        texts = [STRINGS[language][key] for key in ("problem:damaged_one", "problem:damaged_many", "assistant_damaged")]
        for text in [*texts, notify._WORDS[language]["damaged"]]:
            assert again in text and never not in text and "inbox/processed" in text, text
