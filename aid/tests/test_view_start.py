"""Tests of the list of the tab "Beoordelen" and of its start page (aid/review/start_page.py, aid/review/start_facts.py and
aid/review/view_start.py): the questions that did not go out, the words and the groups of a row of the list, the head, the notices and
the table of the start page, the check of a case once more, and the rules and the script of the view. The page library builds the page
here and no browser draws it; the data is made up."""
import json
import os
import re
import shutil
import subprocess
from collections.abc import Sequence
from datetime import datetime, timedelta
from html import escape, unescape
from pathlib import Path
from types import SimpleNamespace
from typing import get_args

import pytest

from aid.case import load_case, open_case
from aid.comparison import Field
from aid.execution.ops import WriteOp
from aid.execution.writer import WriteLog, WriteLogEntry
from aid.messaging import MESSAGES, SENT_FILE, SentRecord, record_sent
from aid.messaging.microsoft_mailer import OUTBOX
from aid.pipeline import ReviewItem
from aid.review import layout, look, start_facts, start_page, status, view_case, view_start
from aid.review.close import replaced
from aid.review.i18n import STRINGS
from aid.review.page import _LIST_GROUPS, _list_item_label, review_label
from aid.review.status import CaseLine, LookItem, Unsent, unsent_questions
from aid.sources.mailbox import REVIEW_ITEMS_FILE, STUCK
from aid.tests.conftest import deps
from aid.tests.css_rules import blocks, rule, selectors
from aid.tests.fakes import case_result
from aid.tests.test_microsoft_mail import eml_name
from aid.tests.test_review import mailing, name_of, run, sending_page
from aid.tests.test_review_layout_b import called
from aid.tests.test_status import NOW, UNTEMPLATED, WAITS, WEEK, digest, folder, handled, records
from aid.tryout_mark import TRYOUT_NOT_SENT

HOUR = timedelta(hours=1)


def item(field: str = "quantity", line: str = "1", old: str = "10", new: str = "12") -> dict:
    """What a question asks about one line, as the routing writes it."""
    return {"po_line_ids": line, "doc_line_ids": line, "field": field, "po_value": old, "doc_value": new}


def question(status_text: str, *items: dict, at: datetime = NOW, template: str = "quantity_unit", **more) -> dict:
    """The record of a message in the result of a case, as the run and a close write it."""
    return {"rule_id": "R06", "template": template, "items": list(items or (item(),)), "finding_ids": ["F1"], "status": status_text,
            "timestamp": at.isoformat()} | more


def asked(root: Path, case_id: str, message_id: str, as_file: bool = True, template: str = "quantity_unit") -> None:
    """A question of the case in its record of sent messages, with its file in the folder of the messages written as files."""
    record_sent(load_case(root, case_id), SentRecord(message_id=message_id, to=["supplier@example.com"], subject="Vraag", sent_at=NOW.isoformat(),
                                                     template=template))
    if as_file:
        (root / OUTBOX).mkdir(exist_ok=True)
        (root / OUTBOX / f"{message_id}.eml").write_text("Subject: Vraag\n\nmade up\n", encoding="utf-8")


def counted(root: Path) -> Unsent:
    return unsent_questions(root, status.case_lines(root, NOW))


def documents(root: Path, *files: tuple[str, str], handled: Sequence[str] = ()) -> dict[str, str]:
    """Documents that the intake left to the buyer, each (its file, the scan's reason), the first the oldest, with a mark on those in
    `handled`; gives their ids."""
    root.mkdir(parents=True, exist_ok=True)
    lines = [{"time": (NOW - timedelta(hours=40 - at)).isoformat(), "file": file, "reason": reason} for at, (file, reason) in enumerate(files)]
    (root / REVIEW_ITEMS_FILE).write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    ids = {line["file"]: status.item_id(line["time"], line["file"]) for line in lines}
    (root / status.HANDLED_ITEMS_FILE).write_text("".join(json.dumps({"id": ids[file], "file": file, "at": NOW.isoformat()}) + "\n"
                                                          for file in handled), encoding="utf-8")
    return ids


def every_kind(root: Path) -> dict[str, str]:
    """A case, or a document without one, of every kind that the tab can show, each by a name of its own: two in review, a cart in
    review, one in review without a number, one that waits for its order, one closed whose write can be undone, one closed so long
    ago that only its write keeps it in the list, one that waits for its supplier with such a write, two failed, one of them with
    such a write, one failed and handled, and one in each state without a view of its own. Gives their ids."""
    made = {
        "oldest": folder(root, "250106", NOW - 30 * HOUR, "review", review_items=[point(1, "price"), point(2, "price"), point(3, "price")]),
        "review": folder(root, "250107", NOW - HOUR, "review", review_items=[point(1, "price"), point(2, "quantity")]),
        "numberless": folder(root, None, NOW - 5 * HOUR, "review", review_items=[point(1, None, "PO number not found in the document")]),
        "waiting_po": folder(root, "250101", NOW - 2 * HOUR, "review", version=WAITS),
        "undo": folder(root, "250102", NOW - 3 * HOUR, "closed"),
        "undo_old": folder(root, "250103", NOW - 20 * WEEK, "closed"),
        "undo_waiting": folder(root, "250104", NOW - 4 * HOUR, "waiting", messages=[question("sent")]),
        "failed": folder(root, "250105", NOW - 7 * HOUR, "failed", error=UNTEMPLATED),
        "failed_undo": folder(root, "250115", NOW - 6 * HOUR, "failed", error=UNTEMPLATED),
        "handled": folder(root, "250116", NOW - 8 * HOUR, "failed", error=UNTEMPLATED),
        "copilot_wait": folder(root, "250108", NOW - 9 * HOUR),
        "reading": folder(root, "250109", NOW - 10 * HOUR),
        "waiting": folder(root, "250110", NOW - 11 * HOUR, "waiting", messages=[question("sent")]),
        "closed": folder(root, "250111", NOW - 12 * HOUR, "closed"),
        "closed_by_you": folder(root, "250112", NOW - 13 * HOUR, "closed"),
    }
    cart = open_case(root, "cart", [root.parent / "document.pdf"], "250113", NOW - 14 * HOUR)
    cart.write_step(8, "result", case_result(cart.case_id, "review", supplier="S13").model_copy(update={"review_items": [point(1, "unit")]}))
    for name in ("undo", "undo_old", "undo_waiting", "failed_undo"):
        written(made[name], ("po_line_price", "1", "12.50", "12.70"), status="done")
    handled(made["handled"])
    records(made["closed_by_you"], "close")
    digest(root, copilot_cases={made["copilot_wait"].name: {"refused": 1, "failed": 0, "read_after": False}})
    return {name: path.name for name, path in made.items()} | {"cart": cart.case_id} | documents(
        root, ("scan.pdf", "no text layer; class unknown"), ("vast.pdf", STUCK), ("klaar.pdf", "more than one PO number"),
        handled=["klaar.pdf"])


def buyer_page(tmp_path: Path, madeup_out: Path, **values) -> tuple[Path, object]:
    """The cases root and the page of the buyer's own PC, on a made-up settings file with these values."""
    _, d, page, _ = sending_page(tmp_path, madeup_out, **values)
    return Path(d.settings.cases_root), page


# --- the questions that did not go out ---

def test_a_question_written_as_a_file_counts_while_its_case_waits(tmp_path):
    root = tmp_path / "cases"
    assert unsent_questions(root, []) == Unsent(0, 0, None)
    first = folder(root, "250111", NOW - HOUR, "waiting", messages=[question("sent", message_id="a1")])
    asked(root, first.name, "a1")
    asked(root, first.name, "a2", template="reapproval")                  # a request to the approver is no question to a supplier
    second = folder(root, "250117", NOW - 2 * HOUR, "waiting", messages=[question("sent", message_id="b1")])
    asked(root, second.name, "b1", as_file=False)                         # this one left through the mailbox
    ended = folder(root, "250118", NOW - 3 * HOUR, "closed", messages=[question("sent", message_id="c1")])
    asked(root, ended.name, "c1")
    assert counted(root) == Unsent(1, 0, None)
    # An answer filed with the case ends its question; the file in the folder stays.
    (first / MESSAGES / "replies").mkdir()
    answer = "Subject: Re: Vraag\nFrom: supplier@example.com\nIn-Reply-To: <a1@example.com>\n\nGoed.\n"
    (first / MESSAGES / "replies" / "answer.eml").write_text(answer, encoding="utf-8")
    assert counted(root) == Unsent(0, 0, None)


def test_a_question_that_could_not_be_sent_counts_by_its_last_record_while_its_case_is_open(tmp_path):
    root = tmp_path / "cases"
    failed = "not sent (ConnectionError)"
    folder(root, "250111", NOW - HOUR, "waiting", messages=[question("not sent (no mailbox connected)", cause="no_mailbox")])
    folder(root, "250112", NOW - 2 * HOUR, "review", messages=[question(failed, at=NOW + HOUR, cause="unreachable")])
    folder(root, "250113", NOW - 3 * HOUR, "failed", error=UNTEMPLATED, messages=[question("not sent (MailerError)")])
    assert counted(root) == Unsent(0, 3, "unreachable")                   # the cause of the last one that failed
    # A close sent it after all, or the case ended, or the message was no question: none of these counts.
    folder(root, "250114", NOW - 4 * HOUR, "waiting", messages=[question(failed), question("sent", at=NOW + HOUR)])
    folder(root, "250115", NOW - 5 * HOUR, "closed", messages=[question(failed)])
    folder(root, "250116", NOW - 6 * HOUR, "review", messages=[question(failed, template="reapproval")])
    folder(root, "250117", NOW - 7 * HOUR, "review", messages=[question(TRYOUT_NOT_SENT)])
    assert counted(root) == Unsent(0, 3, "unreachable")


def test_the_questions_of_one_case_count_by_what_they_ask(tmp_path):
    root = tmp_path / "cases"
    failed, one, two = "not sent (MailerError)", item(line="1"), item(line="2")
    # The run asked about two lines in two messages and a close asked both again in one, which could not be sent either: one message.
    folder(root, "250111", NOW, "review", messages=[question(failed, one), question(failed, two), question(failed, one, two, cause="refused")])
    # The close sent the question of the first line, and that of the second still waits.
    folder(root, "250112", NOW, "review", messages=[question(failed, one, two), question("sent", one)])
    assert counted(root) == Unsent(0, 2, "refused")


@pytest.mark.parametrize("recorded, cause", [("not sent (no address for the supplier)", "no_address"), ("not sent (no mailer)", "no_mailer")])
def test_a_question_names_its_cause_also_when_the_run_recorded_none(tmp_path, recorded, cause):
    root = tmp_path / "cases"
    folder(root, "250111", NOW, "review", messages=[question(recorded)])
    assert counted(root) == Unsent(0, 1, cause)
    for strings in STRINGS.values():
        assert strings[f"not_sent:{cause}"]


def test_a_case_is_read_again_only_when_one_of_its_files_changed(tmp_path, monkeypatch):
    root = tmp_path / "cases"
    waiting = folder(root, "250111", NOW, "waiting", messages=[question("sent", message_id="a1")])
    asked(root, waiting.name, "a1")
    other = folder(root, "250112", NOW, "review", messages=[question("not sent (MailerError)")])
    read = []
    asks = status._asked
    monkeypatch.setattr(status, "_asked", lambda path, state: read.append(path.name) or asks(path, state))
    lines = status.case_lines(root, NOW)
    assert unsent_questions(root, lines) == unsent_questions(root, lines) == Unsent(1, 1, None)
    assert sorted(read) == sorted([waiting.name, other.name])
    result = other / "steps" / status.RESULT_FILE
    saved = json.loads(result.read_text(encoding="utf-8"))
    result.write_text(json.dumps(saved | {"messages": []}), encoding="utf-8")
    os.utime(result, (NOW.timestamp(), NOW.timestamp()))
    assert unsent_questions(root, lines) == Unsent(1, 0, None) and read[2:] == [other.name]
    # The file of the question is looked at each time: the buyer may have sent it himself and put it away.
    (root / OUTBOX / "a1.eml").unlink()
    assert unsent_questions(root, lines) == Unsent(0, 0, None) and len(read) == 3


def test_a_case_that_cannot_be_read_counts_nothing_and_is_read_again(tmp_path):
    root = tmp_path / "cases"
    path = folder(root, "250112", NOW, "review", messages=[question("not sent (MailerError)")])
    lines, result = status.case_lines(root, NOW), path / "steps" / status.RESULT_FILE
    good = result.read_text(encoding="utf-8")
    result.write_text("{", encoding="utf-8")
    assert unsent_questions(root, lines) == Unsent(0, 0, None)
    result.write_text(good, encoding="utf-8")
    assert unsent_questions(root, lines) == Unsent(0, 1, None)
    # A message id is the name of a file and never a way out of the folder.
    waiting = folder(root, "250111", NOW, "waiting", messages=[question("sent", message_id="../secret")])
    (root / OUTBOX).mkdir()
    (root / "secret.eml").write_text("made up", encoding="utf-8")
    asked(root, waiting.name, "../secret", as_file=False)
    assert counted(root).filed == 0
    assert (waiting / MESSAGES / SENT_FILE).exists()


# --- what is read of a case ---

def result_of(path: Path, **update) -> None:
    """The saved result of a case folder with these fields laid over it."""
    file = path / "steps" / status.RESULT_FILE
    file.write_text(json.dumps(json.loads(file.read_text(encoding="utf-8")) | update), encoding="utf-8")


def point(number: int, field: str | None, reason: str = "different", finding: str | None = None, **more) -> ReviewItem:
    """A review item of a result."""
    return ReviewItem(item_id=f"RI{number}", finding_id=finding, reason=reason, field=field, po_value=None, doc_value=None, **more)


def written(path: Path, *changes: tuple[str, str, str | None, str | None], status: str = "prepared", **more) -> list[str]:
    """Entries of the case's write log, each (kind, line or article, old, new), prepared for the buyer or made (`status` "done"); gives
    their ids."""
    log = WriteLog(path)
    ids = []
    for kind, where, old, new in changes:
        named = {"article_code": where} if kind == "article_price" else {"line_id": where} if kind.startswith("po_line") else {}
        op = WriteOp(kind=kind, po_number="250108", version=1, old_value=old, new_value=new, **named)
        entry = WriteLogEntry(entry_id=f"e{len(log.entries())}", case_id=path.name, status=status, previous=old, new=new, rule_id="R05",
                              evidence={}, timestamp=NOW.isoformat(), op=op, **more)
        log.append(entry)
        ids.append(entry.entry_id)
    return ids


def test_the_facts_of_a_case_are_its_open_points_its_changes_and_its_questions(tmp_path):
    root = tmp_path / "cases"
    path = folder(root, "250108", NOW, "review", review_items=[
        point(1, "price"), point(2, None, "supplier answered: read the reply"), point(3, None, "no answer in 3 working days"),
        point(4, None, "message not sent"), point(5, None, "message not sent", settled=True), point(6, None, "reading incomplete: page 2"),
        point(7, None, "PO chosen by the items in the cart"), point(8, None, "new supplier"), point(9, "quantity", "match uncertain", "U1")],
        messages=[question("sent", sent_at="2026-11-10T08:00:00"), question("sent", item("unit", new="pc"), sent_at="2026-11-11T08:00:00"),
                  question("sent", template="reapproval", sent_at="2026-11-12T08:00:00")])
    undone, *_ = written(path, ("po_line_date", "1", "2026-11-16", "2026-W48"), ("po_line_price", "1", "12.50", "12.70"),
                         ("article_price", "KM-0801", None, "12.70"), ("set_status", "", "Besteld", "Bevestigd"))
    written(path, ("po_line_date", "1", "2026-W48", "2026-11-16"), undo_of=undone)
    facts = start_facts.facts_of(root, path.name)
    assert facts.points == ("price", "answer", "no_answer", "message", "reading", "order", "other", "line_presence")
    assert facts.changes == (("po_line_price", "1", "12.50", "12.70"), ("article_price", "KM-0801", None, "12.70"))
    assert facts.asked == (("quantity", "1", "1", "10", "12"), ("unit", "1", "1", "10", "pc"))
    assert facts.sent_at == datetime(2026, 11, 11, 8) and facts.kind == "confirmation" and facts.differs is False
    # Kept until a file of the case changes; a folder without a result, and one that cannot be read, tell nothing.
    assert start_facts.facts_of(root, path.name) is facts
    result_of(path, review_items=[])
    assert start_facts.facts_of(root, path.name).points == ()
    assert start_facts.facts_of(root, folder(root, "250109", NOW).name) is None and start_facts.facts_of(root, "nothing") is None


# --- the words of the list ---

@pytest.mark.parametrize("points, dutch, english", [
    (("price",), "prijs", "price"), (("price",) * 3, "3× prijs", "3× price"), (("price", "quantity"), "prijs, aantal", "price, quantity"),
    (("price", "required_info"), "2 punten", "2 points"),                          # two words that are too long for the row
    (("price", "price", "quantity"), "3 punten", "3 points"), (("other",), "1 punt", "1 point"), (("price", "other"), "2 punten", "2 points"),
    ((), "0 punten", "0 points")])
def test_what_is_open_in_a_case_stands_in_a_word_or_a_number(points, dutch, english):
    assert (start_page.open_words(points, STRINGS["nl"]), start_page.open_words(points, STRINGS["en"])) == (dutch, english)


def test_every_kind_of_point_and_document_has_its_word():
    for language, strings in STRINGS.items():
        for field in get_args(Field):
            assert start_page.open_words((field,), strings) == strings[f"start_open:{field}"], language
        for reason in {*status.LOOK_REASONS.values(), "other"}:
            assert strings[f"start_look:{reason}"], (language, reason)


def test_a_row_of_the_list_is_four_lines():
    assert start_page.list_label("Inkooporder 250106", "3× prijs", "S06", NOW) == "Inkooporder 250106\n3× prijs\nS06\n12-11"


def test_each_kind_of_case_stands_in_its_own_group_of_the_list(tmp_path, madeup_out):
    """Design section 7.1: the cases to decide, the failed ones and the documents without an order, and a group of its own for a case
    that waits for its order and for one whose write to Exact can still be undone, which stood among the cases for review before. In
    each group the oldest stands first. The first three groups together are the number in the bar, and nothing else is."""
    root, page = buyer_page(tmp_path, madeup_out)
    ids = every_kind(root)
    listed = called(page, "case_list_followed", None, "nl")["review-case-list"]
    letters = listed["elem_classes"][1].removeprefix("ia-groups-")
    groups = {letter: [value for (_, value), at in zip(listed["choices"], letters, strict=True) if at == letter] for letter in letters}
    assert groups == {"r": [ids[name] for name in ("oldest", "cart", "numberless", "review")], "f": [ids["failed"], ids["failed_undo"]],
                      "l": [ids["scan.pdf"], ids["vast.pdf"]], "w": [ids["waiting_po"]],
                      "u": [ids[name] for name in ("undo_old", "undo_waiting", "undo")]}
    assert letters == "rrrrffllwuuu"
    # The same cases as in the dropdown that today's listeners read, whatever the order.
    dropdown = called(page, "queue_ticked", "nl", None, None)["Zaak"]["choices"]
    assert sorted(value for _, value in dropdown) == sorted(value for _, value in listed["choices"])
    # The script of the page names each group by its letter.
    for group, letter in _LIST_GROUPS.items():
        assert f"{letter}: '{group}'" in look._REVIEW_JS.split("const named = ")[1].split("}")[0], group
    assert [(words["groups"]["look"], words["groups"]["waiting"], words["groups"]["undo"]) for words in look._REVIEW_WORDS.values()] == [
        ("Zonder inkooporder", "Wacht op de inkooporder", "Ongedaan te maken"),
        ("Without a purchase order", "Waits for its purchase order", "Can be undone")]
    waiting = letters.count("r") + letters.count("f") + letters.count("l")
    assert review_label(status.case_lines(root, NOW), "nl", status.review_items(root, NOW)) == STRINGS["nl"]["review_tab_count"].format(n=waiting)


def test_a_case_that_got_its_result_while_the_list_was_read_is_told_by_its_result(tmp_path, madeup_out, monkeypatch):
    """The page reads the states first and the results after them, and the assistant works on at the same time."""
    root, page = buyer_page(tmp_path, madeup_out)
    made = folder(root, "250107", NOW - HOUR)
    before = status.case_lines(root, NOW)
    assert [line.state for line in before] == ["reading"]
    load_case(root, made.name).write_step(8, "result", case_result(made.name, "review", supplier="S07"))
    monkeypatch.setattr(status, "case_lines", lambda *_: before)
    listed = called(page, "case_list_followed", None, "nl")["review-case-list"]
    assert listed["choices"] == [("Inkooporder 250107\n0 punten\nS07\n12-11", made.name)] and listed["elem_classes"][1] == "ia-groups-r"


def test_a_row_of_the_list_says_what_is_open_in_a_word(tmp_path, madeup_out):
    root, page = buyer_page(tmp_path, madeup_out)
    ids = every_kind(root)
    named = {value: label for label, value in called(page, "case_list_followed", None, "nl")["review-case-list"]["choices"]}
    assert {name: named[ids[name]].split("\n") for name in ids if ids[name] in named} == {
        "oldest": ["Inkooporder 250106", "3× prijs", "S07", "11-11"], "review": ["Inkooporder 250107", "prijs, aantal", "S07", "12-11"],
        "numberless": ["Inkooporder onbekend", "inkooporder", "S07", "12-11"], "cart": ["Inkooporder 250113", "eenheid", "S13", "11-11"],
        "failed": ["Inkooporder 250105", "zelf bekijken", "S07", "12-11"], "failed_undo": ["Inkooporder 250115", "zelf bekijken", "S07", "12-11"],
        # The heading of the group says that the case waits for its order, so its row does not say it again.
        "waiting_po": ["Inkooporder 250101", "", "S07", "12-11"], "undo": ["Inkooporder 250102", "afgesloten", "S07", "12-11"],
        "undo_old": ["Inkooporder 250103", "afgesloten", "S07", (NOW - 20 * WEEK).strftime("%d-%m")],
        "undo_waiting": ["Inkooporder 250104", "wacht nog", "S07", "12-11"],
        "scan.pdf": ["Document scan.pdf", "zelf plaatsen", "scan", "10-11"],
        "vast.pdf": ["Document vast.pdf", "zelf bekijken", "onleesbaar bestand", "10-11"]}
    english = {value: label for label, value in called(page, "case_list_followed", ids["handled"], "en")["review-case-list"]["choices"]}
    assert english[ids["review"]] == "Purchase order 250107\nprice, quantity\nS07\n12-11"
    assert english[ids["handled"]] == "Purchase order 250116\nhandled\nS07\n12-11"         # on screen, noted as handled meanwhile
    assert english[ids["scan.pdf"]] == "Document scan.pdf\nplace yourself\nscan\n10-11"
    kept = called(page, "case_list_followed", ids["klaar.pdf"], "nl")["review-case-list"]
    assert kept["choices"][-1] == ("Document klaar.pdf\nafgehandeld\nmeer inkooporders\n10-11", ids["klaar.pdf"])
    assert kept["elem_classes"][1].endswith("g")


# --- what the assistant did ---

def line(state: str, po: str | None = "250106", supplier: str | None = "S06", at: datetime = NOW, reason: str = "other") -> CaseLine:
    return CaseLine(f"{po or 'unknown'}_{state}", po, supplier, at, state, reason if state in ("failed", "handled") else None)


def change(kind: str, where: str = "1", old: str | None = "12.50", new: str = "12.70") -> start_facts.Change:
    return start_facts.Change(kind, where, old, new)


@pytest.mark.parametrize("state, facts, dutch, english", [
    ("closed_itself", {}, "Alles gelijk aan de inkooporder", "Everything equal to the purchase order"),
    ("closed_itself", {"kind": "cart"}, "Controle voor het bestellen: alles gelijk", "Check before ordering: everything equal"),
    ("closed_itself", {"differs": True}, "Verschillen binnen uw regels, niets te wijzigen", "Differences within your rules, nothing to change"),
    ("closed_by_you", {"differs": True}, "Door u besloten, niets te wijzigen", "Decided by you, nothing to change"),
    ("closed_itself", {"changes": (change("po_line_price"),)}, "Prijs, regel 1: 12,50 wordt 12,70", "Price, line 1: 12.50 becomes 12.70"),
    ("closed_itself", {"changes": (change("po_line_date", old="2026-11-16", new="2026-W48"),)},
     "Leverdatum, regel 1: 16-11-2026 wordt week 48 (2026)", "Delivery date, line 1: 16-11-2026 becomes week 48 (2026)"),
    ("closed_by_you", {"changes": (change("article_price", "KM-1", None),)}, "Artikelprijs KM-1: 12,70", "Article price KM-1: 12.70"),
    ("waiting", {"asked": (start_facts.Asked("quantity", "1", "1", "10", "12"),)}, "Vraag over aantal, regel 1: 10 of 12",
     "Question about quantity, line 1: 10 or 12"),
    ("waiting", {"asked": (start_facts.Asked("unit", "1", "1", "pc", ""),)}, "Vraag over eenheid, regel 1: ontbreekt",
     "Question about unit, line 1: missing"),
    ("waiting", {"asked": (start_facts.Asked("line_presence", "3", "", "KM-1703", ""),)}, "Vraag over regel 3, KM-1703: ontbreekt",
     "Question about line 3, KM-1703: missing"),
    ("waiting", {"asked": (start_facts.Asked("line_presence", "", "3", "", "KM-1803"),)}, "Vraag over KM-1803: staat niet op de order",
     "Question about KM-1803: not on the order"),
    ("waiting", {"asked": (start_facts.Asked("required_info", "", "", "DAP Rotterdam", ""),)}, "Vraag over de leveringsconditie: ontbreekt",
     "Question about the delivery terms: missing"),
    ("waiting", {}, "Vraag aan de leverancier", "Question to the supplier"),
    ("review", {}, "Vergeleken, komt naar u", "Compared, comes to you"),
])
def test_what_the_assistant_did_stands_in_one_sentence(state, facts, dutch, english):
    said, whole = start_page.did_words(line(state), start_facts.Facts(**{"kind": "confirmation"} | facts), "parser")
    assert said == {"nl": dutch, "en": english} and whole is None


def test_more_than_one_change_or_question_is_counted_and_named_in_full_beside_it():
    changes = (change("po_line_price"), change("po_line_quantity", "2", "10", "12"), change("article_price", "KM-1", None))
    said, whole = start_page.did_words(line("closed_itself"), start_facts.Facts("confirmation", changes=changes), "parser")
    assert said["nl"] == "Prijs, regel 1: 12,50 wordt 12,70 en nog 2" and said["en"].endswith(" and 2 more")
    assert whole["nl"] == "Prijs, regel 1: 12,50 wordt 12,70; Aantal, regel 2: 10 wordt 12; Artikelprijs KM-1: 12,70"


def test_a_case_without_a_result_or_that_failed_says_so():
    assert start_page.did_words(line("failed", reason="unread"), None, "llm")[0]["nl"] == "Het document is een scan zonder leesbare tekst"
    assert start_page.did_words(line("handled", reason="copilot"), None, "llm")[0]["en"] == "Copilot could not read the document"
    assert start_page.did_words(line("copilot_wait"), None, "llm")[0]["nl"] == "Wacht tot Copilot het document leest"
    assert start_page.did_words(line("copilot_wait"), None, "foundry")[0]["nl"] == "Wacht tot Foundry (verzonnen documenten) het document leest"
    assert start_page.did_words(line("reading"), None, "llm")[0]["nl"] == "Leest het document nu"
    assert start_page.did_words(line("waiting_po"), None, "llm")[0]["en"] == "Waits for the purchase order from Exact"
    assert start_page.did_words(line("closed_itself"), None, "llm")[0] == {"nl": "", "en": ""}        # it cannot be read at this moment


# --- the HTML of the start page ---

def said(html: str, language: str = "nl") -> str:
    """The words of a piece of the page's HTML in one language, without its drawings."""
    html = re.sub(r"<svg.*?</svg>", "", html, flags=re.S)
    html = re.sub(rf'<span lang="{"en" if language == "nl" else "nl"}">.*?</span>', "", html, flags=re.S)
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def document(file: str = "scan.pdf", state: str = "look", reason: str = "scan", at: datetime = NOW) -> LookItem:
    return LookItem(status.item_id(at.isoformat(), file), at, at.isoformat(), file, reason, NOW if state == "looked" else None, None)


def test_the_head_counts_the_cases_to_decide_and_names_the_oldest():
    """Design section 7.2, with the one filled button of the page, which opens the oldest case; and the three states beside it."""
    waiting = [line("review", "250107", "S07"), line("review", at=NOW - HOUR), line("waiting", "250111"), line("closed_itself")]
    head = start_page.head_html(waiting, [document("al.pdf", "looked")], waiting[1])
    assert said(head) == "2 zaken wachten op uw besluit De oudste is inkooporder 250106 van S06. Oudste zaak openen"
    assert said(head, "en") == "2 cases wait for your decision The oldest is purchase order 250106 of S06. Open the oldest case"
    assert head.count("<button") == 1 and 'class="ia-btn is-primary" data-act="oldest"' in head and head.count("<h2>") == 1
    one = line("review", None, None)
    assert said(start_page.head_html([one], [], one)) == "1 zaak wacht op uw besluit De oudste is inkooporder onbekend. Oudste zaak openen"
    assert said(start_page.head_html([one], [], one), "en").startswith("1 case waits for your decision The oldest is purchase order unknown.")
    # Nothing to decide, but a failed case and a document to look at: the button opens those too, as it always did.
    failed = line("failed", "250105", "S05")
    look = start_page.head_html([failed], [document(), document("al.pdf", "looked")], failed)
    assert said(look) == "2 zaken om zelf te bekijken De oudste is inkooporder 250105 van S05. Oudste zaak openen"
    assert said(start_page.head_html([], [document()], document()), "en") == "1 case to look at yourself The oldest is document scan.pdf. Open the oldest case"
    none = start_page.head_html([line("closed_itself")], [], None)
    assert said(none) == "Er wacht niets op uw besluit. Een nieuwe zaak verschijnt hier vanzelf." and "<button" not in none
    assert said(none, "en") == "Nothing waits for your decision. A new case appears here by itself."


def test_the_head_counts_both_kinds_that_wait_as_the_bar_does():
    """The bar counts the failed cases and the documents without an order as well, and a title that says another number than the bar makes
    the buyer look for the difference. Where both kinds wait the title is the number of the bar and the line under it names the two;
    a document without an order did not fail, so with one of those the second is what there is to look at himself."""
    both = [line("review", "250107", "S07"), line("review", at=NOW - HOUR), line("failed", "250105"), line("handled"), line("closed_itself")]
    head = start_page.head_html(both, [document("al.pdf", "looked")], both[1])
    assert said(head) == "3 zaken wachten op u 2 om te besluiten, 1 mislukt. De oudste is inkooporder 250106 van S06. Oudste zaak openen"
    assert said(head, "en") == "3 cases wait for you 2 to decide, 1 failed. The oldest is purchase order 250106 of S06. Open the oldest case"
    head = start_page.head_html(both, [document()], both[1])
    assert said(head) == "4 zaken wachten op u 2 om te besluiten, 2 om zelf te bekijken. De oudste is inkooporder 250106 van S06. Oudste zaak openen"
    assert said(head, "en").startswith("4 cases wait for you 2 to decide, 2 to look at yourself. The oldest is")


def test_the_sentence_about_the_oldest_case_ends_with_one_full_stop():
    """The name of many a supplier ends with one of its own."""
    case = line("review", supplier="Van Dijk B.V.")
    assert "De oudste is inkooporder 250106 van Van Dijk B.V. Oudste zaak openen" in said(start_page.head_html([case], [], case))
    assert "The oldest is purchase order 250106 of Van Dijk B.V. Open the oldest case" in said(start_page.head_html([case], [], case), "en")


@pytest.mark.parametrize("kind, today, title, text, place, tone", [
    ("stopped", "De assistent staat stil: er staat een STOP-bestand", "De assistent staat stil.",
     "Er staat een STOP-bestand. Er komen geen nieuwe zaken binnen.", ("assistent", "Stand openen"), "problem"),
    ("no_pass", "Geen ronde van de assistent sinds 12-11-2026 09:00", "De assistent staat stil.",
     "Geen ronde van de assistent sinds 12-11-2026 09:00. Er komen geen nieuwe zaken binnen.", ("assistent", "Stand openen"), "problem"),
    ("lapsed", "Postvak niet verbonden: de aanmelding is verlopen", "Postvak niet verbonden: de aanmelding is verlopen.", "",
     ("koppelingen", "Postvak openen"), "problem"),
    ("copilot_refused", "Copilot weigerde het document van 1 zaak", "Copilot weigerde het document van 1 zaak.", "",
     ("lezen", "Documenten lezen openen"), "attention"),
    ("service_wait", "1 document wacht op Foundry: het lezen lukt nu niet. Controleer de sleutel. Lukt het niet, bel dan.",
     "1 document wacht op Foundry: het lezen lukt nu niet.", "Controleer de sleutel. Lukt het niet, bel dan.",
     ("lezen", "Documenten lezen openen"), "problem")])
def test_a_problem_of_the_assistant_is_one_notice_with_the_place_that_handles_it(kind, today, title, text, place, tone):
    notice = start_page.notices_html([(kind, {"nl": today, "en": today})], Unsent(0, 0, None))
    assert said(notice) == f"{title} {text} {place[1]}".replace("  ", " ") and f'data-ia-go="{place[0]}"' in notice and f"tone-{tone}" in notice
    assert said(notice.split("<b>")[1].split("</b>")[0]) == title


def test_the_row_that_leads_to_the_start_page_has_no_name_of_a_tab():
    """The first row of the list of "Beoordelen" was called "Overzicht", which is now the name of a tab of the bar."""
    for strings in STRINGS.values():
        assert strings["start_overview"] not in {strings[key] for key in layout.TAB_WORDS.values()}


def test_every_problem_has_its_place_and_its_tone():
    assert set(start_page.PLACES) == set(status.PROBLEMS) == set(layout.BAR_STATES)
    assert {start_page.PLACES[kind] for kind in start_page.STANDSTILL} == {"assistent"}
    for place in start_page.PLACES.values():
        for strings in STRINGS.values():
            assert strings[f"start_go:{place}"]


def test_the_questions_that_did_not_go_out_are_one_notice_with_what_to_do():
    """Those written as a file and those that could not be sent need the same of the buyer, so they are one notice with one way out; which
    of the two a question is, and where its file lies, stands in the row of its case. No notice for none."""
    for unsent in (Unsent(4, 3, "no_mailbox"), Unsent(7, 0, None), Unsent(0, 7, "no_mailer"), Unsent(0, 7, "nobody_knows")):
        many = start_page.notices_html([], unsent)
        assert said(many) == "7 vragen zijn niet verstuurd. Stel ze zelf of koppel een postvak. Postvak openen", unsent
        assert said(many, "en") == "7 questions were not sent. Ask them yourself or connect a mailbox. Open Mailbox"
        assert many.count('class="ia-notice tone-attention"') == 1 == many.count("<button") and many.count('data-ia-go="koppelingen"') == 1
    one = start_page.notices_html([], Unsent(1, 0, None))
    assert said(one) == "1 vraag is niet verstuurd. Stel de vraag zelf of koppel een postvak. Postvak openen"
    assert said(one, "en") == "1 question was not sent. Ask it yourself or connect a mailbox. Open Mailbox"
    assert start_page.notices_html([], Unsent(0, 0, None)) == ""


def test_a_cause_that_a_mailbox_does_not_take_away_keeps_its_own_words():
    """A question whose supplier has no address waits for that address, whatever mailbox there is. Beside questions that lie ready as a
    file, which that address does not send either, the notice says what to do with those too."""
    cause = STRINGS["nl"]["not_sent:no_address"]
    assert said(start_page.notices_html([], Unsent(0, 2, "no_address"))) == f"2 vragen zijn niet verstuurd. {cause} Leveranciers openen"
    assert said(start_page.notices_html([], Unsent(1, 1, "no_address"))) == (
        f"2 vragen zijn niet verstuurd. Stel ze zelf of koppel een postvak. {cause} Leveranciers openen")


def test_a_service_that_cannot_read_is_a_notice_before_the_assistant_notes_it(tmp_path, madeup_out):
    """Copilot in use with nobody signed in: "Documenten lezen" says so at once and the assistant only once it tried a document. The start
    page, which the buyer sees first, says it too, once, with the way to the section; without a service it says nothing."""
    for reader in ("llm", "parser"):
        (tmp_path / reader).mkdir()
    _, page = buyer_page(tmp_path / "llm", madeup_out, reader="llm", ms_client_id=None)
    for language, strings in STRINGS.items():
        assert said(started(page)["review-start-notices"], language).endswith(f"{strings['readview:not_signed']} {strings['start_go:lezen']}")
    _, plain = buyer_page(tmp_path / "parser", madeup_out, reader="parser")
    assert STRINGS["nl"]["start_go:lezen"] not in said(started(plain)["review-start-notices"])
    # a problem that the assistant noted about the reading keeps its own words, and nothing says it twice
    down = [("copilot_down", {"nl": "Copilot werkt niet", "en": "Copilot does not work"})]
    assert start_page.notices_html(down, Unsent(0, 0, None), "niet aangemeld") == start_page.notices_html(down, Unsent(0, 0, None))
    lapsed = start_page.notices_html([("lapsed", {"nl": "Verlopen", "en": "Lapsed"})], Unsent(0, 0, None), "niet aangemeld")
    assert said(lapsed) == "Verlopen. Postvak openen niet aangemeld Documenten lezen openen" and lapsed.count("tone-problem") == 2


def test_a_question_that_could_not_be_sent_leads_to_the_section_that_its_cause_names():
    """The words of a cause say where it is mended, and the link beside them opens that section and no other."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    sections = {"leveranciers": "suppliers", "regels": "rules"}
    led = {}
    for cause in (key.partition(":")[2] for key in nl if key.startswith("not_sent:")):
        notice = start_page.notices_html([], Unsent(0, 1, cause))
        named = [place for place, section in sections.items() if f"Instellingen, {nl[f'settings_section:{section}']}" in nl[f"not_sent:{cause}"]]
        assert re.findall('data-ia-go="([a-z]*)"', notice) == (named or ["koppelingen"]), cause
        if named:
            led[cause] = (said(notice).rpartition(". ")[2], said(notice, "en").rpartition(". ")[2])
    assert led == {"no_address": ("Leveranciers openen", "Open Suppliers"), "test_mode": ("Uw regels openen", "Open Your rules")}
    assert en["settings_section:suppliers"] in led["no_address"][1] and en["settings_section:rules"] in led["test_mode"][1]


def test_the_switch_over_the_table_has_the_counts_and_nog_bezig_only_while_a_case_is_in_it():
    lines = [line("closed_itself"), line("closed_itself", "250102"), line("closed_by_you"), line("waiting"), line("review"), line("failed")]
    views = start_page.views_html(lines, [document("al.pdf", "looked")])
    assert said(views) == "Laatste 7 dagen Vanzelf afgesloten 2 Wacht op leverancier 1 Alle zaken 7"
    assert said(views, "en") == "Last 7 days Closed by itself 2 Waits for supplier 1 All cases 7"
    assert re.findall(r'data-ia-view="(\w+)" aria-pressed="(\w+)"', views) == [("closed", "true"), ("supplier", "false"), ("all", "false")]
    # the heading of the table is the name of the switch, for a screen reader too, and its buttons stand in the box of a one-row choice
    assert '<h3 class="ia-sub" id="review-week">' in views and 'class="ia-seg" role="group" aria-labelledby="review-week"><div class="wrap">' in views
    busy = start_page.views_html([line("waiting_po"), line("copilot_wait"), line("reading")], [])
    assert said(busy) == "Laatste 7 dagen Vanzelf afgesloten 0 Wacht op leverancier 0 Nog bezig 3 Alle zaken 3"
    assert re.findall(r'data-ia-view="(\w+)"', busy) == ["closed", "supplier", "busy", "all"]


def rows_of(table: str) -> list[dict[str, str]]:
    """The rows of the table of the start page: their attributes, and the HTML of each cell by its class."""
    rows = []
    for attributes, body in re.findall(r"<tr ([^>]*)>(.*?)</tr>", table.split("<tbody>")[1], re.S):
        cells = re.findall(r'<(t[dh])[^>]*class="(c-\w+)[^"]*"[^>]*>(.*?)</\1>', body, re.S)
        rows.append(dict(re.findall(r'(data-[\w-]+)="([^"]*)"', attributes)) | {name: cell for _, name, cell in cells})
    return rows


def test_the_table_holds_every_case_once_those_of_the_buyer_first():
    """One table for the four views: a row names its view, and the style rules show the rows of the view that is chosen."""
    older, newer = NOW - 3 * HOUR, NOW - HOUR
    rows = [start_page.Row(line("closed_itself", "250101", "S01", newer), start_facts.Facts("confirmation")),
            start_page.Row(line("review", "250106", "S06", older), start_facts.Facts("confirmation"), again=True),
            start_page.Row(line("waiting", "250111", "S11", NOW), start_facts.Facts("confirmation")),
            start_page.Row(line("review", "250107", "S07", newer), start_facts.Facts("confirmation")),
            start_page.Row(line("failed", "250105", "S05", NOW, "unread")), start_page.Row(line("reading", "250109", None, older)),
            start_page.Row(document(at=older)), start_page.Row(document("al.pdf", "looked", at=NOW))]
    table = start_page.table_html(rows, "parser")
    found = rows_of(table)
    assert [(said(row["c-order"]), row["data-view"]) for row in found] == [
        ("250105", ""), ("250107", ""), ("250106", ""), ("scan.pdf", ""), ("250111", "supplier"), ("al.pdf", ""), ("250101", "closed"),
        ("250109", "busy")]
    assert table.count("<table") == 1 and [row["data-case"] for row in found if row["data-view"] == "supplier"] == [rows[2].of.case_id]
    assert said(table.split("<tbody>")[0]).split("Inkooporder Leverancier ")[1] == (
        "Datum Stand Wat de assistent deed Wat u doet Opnieuw controleren")
    # The day is enough to know a case by; the time, which the row had no room for, is the title of the cell.
    assert [said(row["c-time"]) for row in found[:3]] == ["12-11"] * 3
    assert re.findall(r'class="c-time"><span data-title-nl="([^"]*)" data-title-en="([^"]*)"', table)[1:3] == [
        (f"Binnengekomen: 12-11-2026 {hour}", f"Came in: 12-11-2026 {hour}") for hour in ("08:00", "06:00")]
    # The switch over the table is its heading, and names it; a view without a case has a sentence.
    assert "<h3" not in table and 'aria-labelledby="review-week"' in table and 'data-has="all busy closed supplier"' in table
    empty = start_page.table_html([], "parser")
    assert 'data-has=""' in empty and "De assistent heeft de laatste 7 dagen geen zaak zelf afgesloten." in said(empty)
    assert STRINGS["nl"]["review_all_none"] in said(empty) and "Er wacht geen zaak op een leverancier." in said(empty)


@pytest.mark.parametrize("state, more, shown, todo, press", [
    ("review", {}, "Ter beoordeling", "Besluiten 250106", 'data-act="open"'), ("failed", {}, "Mislukt", "Bekijken 250106", 'data-act="open"'),
    ("handled", {}, "Mislukt, door u afgehandeld", "Niets te doen", ""), ("waiting_po", {}, "Wacht op de inkooporder", "Niets te doen", ""),
    ("closed_itself", {"enter": True}, "Vanzelf afgesloten", "In Exact invoeren 250106", 'data-ia-go="invoeren"'),
    ("closed_by_you", {}, "Door u afgesloten", "Niets te doen", ""), ("waiting", {}, "Wacht op leverancier", "Niets te doen", ""),
    ("waiting", {"unsent": Unsent(0, 1, None)}, "Vraag niet verstuurd", "Zelf vragen", ""),
    ("waiting", {"unsent": Unsent(1, 0, None)}, "Vraag niet verstuurd", "Zelf versturen", ""),
    ("copilot_wait", {}, "Wacht op Copilot", "Niets te doen", ""), ("reading", {}, "Wordt gelezen", "Niets te doen", "")])
def test_the_table_says_how_a_case_stands_and_what_the_buyer_does(state, more, shown, todo, press):
    [row] = rows_of(start_page.table_html([start_page.Row(line(state), start_facts.Facts("confirmation"), **more)], "llm"))
    assert (said(row["c-state"]), said(row["c-todo"])) == (shown, todo)
    assert (press in row["c-todo"]) if press else ("<button" not in row["c-todo"])


@pytest.mark.parametrize("state, opens", [
    ("closed_itself", True), ("closed_by_you", True), ("handled", True), ("waiting", True), ("waiting_po", True), ("copilot_wait", True), ("reading", True),
    ("review", False), ("failed", False)])
def test_a_press_on_a_closed_or_waiting_case_opens_its_file_and_a_case_of_the_buyer_keeps_its_own_press(state, opens):
    """The row takes the press, as the rows of the other tables do, and the number of the order is its button, with a title in the language of
    the page. A case that the buyer decides or looks at opens on this tab, by the press at its end; and where there is no tab "Overzicht" to
    open a case on, no row takes one."""
    case = start_page.Row(line(state), start_facts.Facts("confirmation"), file=True)
    [row] = rows_of(start_page.table_html([case], "parser"))
    assert ("ia-ov-open" in row["c-order"]) is ('<tr class="is-press" data-case=' in start_page.table_html([case], "parser")) is opens
    assert said(row["c-order"]) == "250106" and ('data-act="open"' in row["c-todo"]) is not opens
    if opens:
        assert re.fullmatch(r'<button type="button" class="ia-ov-open" data-act="file" data-title-nl="Openen in Overzicht" data-title-en="Open in Overview">250106</button>', row["c-order"])
    nowhere = start_page.table_html([case._replace(file=False)], "parser")
    assert "is-press" not in nowhere and 'data-act="file"' not in nowhere


def test_a_document_without_an_order_opens_no_file_and_an_unknown_number_does():
    [item, unknown] = rows_of(start_page.table_html([start_page.Row(document("al.pdf", "looked"), file=True),
                                                     start_page.Row(line("closed_itself", None, at=NOW - HOUR), file=True)], "parser"))
    assert "<button" not in item["c-order"] and said(unknown["c-order"]) == "onbekend" and "ia-ov-open" in unknown["c-order"]


def test_the_files_of_the_cases_open_from_the_buyers_own_page_only(tmp_path, madeup_out):
    """On a public link the tab "Overzicht" shows no case."""
    cases_root, page = buyer_page(tmp_path, madeup_out)
    (tmp_path / "link").mkdir()
    link, _, shared, _ = sending_page(tmp_path / "link", madeup_out, share=True)
    own, other = [], []
    for root, one, found in ((cases_root, page, own), (tmp_path / "link" / "cases", shared, other)):
        folder(root, "250101", datetime.now() - HOUR, "closed")
        found.append(called(one, "start_shown")["review-start-table"])
    assert "250101" in own[0] and own[0].count('class="is-press"') == own[0].count('data-act="file"') == 1 and "250101" in other[0] and "is-press" not in other[0]


def test_the_whole_row_shows_that_it_takes_a_press():
    """The head of the row has the ground of its cells under the pointer, which the shared rule gives to cells alone; and its number may use the
    space before the supplier, as the number of a case to decide does: with a hyphen in it, it would take a second line."""
    assert {name: rule(view_start.CSS, f".start-table tbody th{name}")["margin-right"] for name in (":not([colspan]) > span", " .ia-ov-open")} == {
        ":not([colspan]) > span": "-14px", " .ia-ov-open": "-14px"}
    assert rule(view_start.CSS, ".start-table tr.is-press:hover th") == rule(layout.LAYOUT_CSS, ".ia-table tr.is-press:hover td") == {"background": "var(--ia-soft)"}


def test_a_document_without_an_order_and_a_case_that_waits_for_a_service_say_so():
    [scan, stuck, looked, waits] = rows_of(start_page.table_html([
        start_page.Row(document("a.pdf")), start_page.Row(document("b.pdf", reason="stuck", at=NOW - HOUR)),
        start_page.Row(document("c.pdf", "looked")), start_page.Row(line("copilot_wait"))], "foundry"))
    assert [said(row["c-state"]) for row in (scan, stuck, looked)] == ["Zelf bekijken", "Zelf bekijken", "Door u afgehandeld"]
    assert [said(row["c-did"]) for row in (scan, stuck, looked)] == ["Kon het document niet plaatsen", "Kon het bestand niet lezen",
                                                                    "Kon het document niet plaatsen"]
    assert [said(row["c-todo"]) for row in (scan, stuck, looked)] == ["Plaatsen a.pdf", "Bekijken b.pdf", "Niets te doen"]
    # the name of a file takes the column of the supplier as well, as a document has none
    assert "c-supplier" not in scan and "c-supplier" in waits
    service = STRINGS["nl"]["settings_reader:foundry"]
    assert (said(waits["c-state"]), said(waits["c-todo"])) == (f"Wacht op {service}", "Sleutel controleren 250106")
    assert 'data-ia-go="lezen"' in waits["c-todo"] and said(waits["c-did"]) == f"Wacht tot {service} het document leest"


def test_a_case_that_waits_for_its_supplier_names_the_day_its_question_left_or_that_it_did_not():
    facts = start_facts.Facts("confirmation", asked=(start_facts.Asked("quantity", "1", "1", "10", "12"),), sent_at=datetime(2026, 11, 10, 8))
    [sent, unsent] = rows_of(start_page.table_html([start_page.Row(line("waiting"), facts),
                                                    start_page.Row(line("waiting", at=NOW - HOUR), facts, unsent=Unsent(1, 0, None))], "parser"))
    assert said(sent["c-did"]) == "Vraag over aantal, regel 1: 10 of 12 verstuurd op 10-11"
    assert said(unsent["c-did"]) == "Vraag over aantal, regel 1: 10 of 12 niet verstuurd" and "ia-tag tone-attention" in unsent["c-did"]


def test_a_question_that_lies_ready_as_a_file_says_in_its_row_where_that_file_is():
    """The notice over the table names the folder no more, so that the row of the case does: beside the question, and in the title of what
    the buyer does. A question that could not be sent has no file, and its row names no folder."""
    facts = start_facts.Facts("confirmation", asked=(start_facts.Asked("quantity", "1", "1", "10", "12"),))
    rows = [start_page.Row(line("waiting"), facts, unsent=Unsent(1, 0, None)), start_page.Row(line("waiting", at=NOW - HOUR), facts, unsent=Unsent(0, 1, None))]
    [filed, failed] = rows_of(start_page.table_html(rows, "parser", folder="cases/outbox"))
    assert said(filed["c-did"]) == "Vraag over aantal, regel 1: 10 of 12 in cases/outbox" and said(filed["c-did"], "en").endswith(" in cases/outbox")
    assert said(filed["c-todo"]) == "Zelf versturen" and 'data-title-nl="De vraag is niet verstuurd. Verstuur het bestand uit cases/outbox zelf' in filed["c-todo"]
    assert said(failed["c-did"]).endswith(" niet verstuurd") and said(failed["c-todo"]) == "Zelf vragen" and "cases/outbox" not in failed["c-did"] + failed["c-todo"]


def test_a_layout_that_was_not_recognised_takes_two_words_in_the_table():
    """The whole sentence stands over the panel of the case; in the table it took three lines, in a view with a line for each case."""
    [row] = rows_of(start_page.table_html([start_page.Row(line("failed", reason="parser"))], "parser"))
    assert (said(row["c-did"]), said(row["c-did"], "en")) == ("Opmaak niet herkend", "Layout not recognised")


def test_a_code_and_a_day_are_not_broken_at_their_hyphens():
    """A browser goes on to the next line after a hyphen, which left "KM-" at the end of a line and "1703" on the next."""
    facts = start_facts.Facts("confirmation", asked=(start_facts.Asked("line_presence", "3", "", "KM-1703", ""),))
    [row] = rows_of(start_page.table_html([start_page.Row(line("waiting"), facts)], "parser"))
    assert re.findall("<bdi>(.*?)</bdi>", row["c-did"]) == ["KM-1703:"] * 2
    assert rule(view_start.CSS, ".start-table .c-did bdi")["display"] == "inline-block"


def test_the_mark_of_a_question_keeps_its_distance_and_begins_a_line_without_one():
    """A wide space stands before it: it goes away at the end of a line, where a margin would stay at the start of the next. The day a
    question left stays on the line of its words."""
    assert rule(view_start.CSS, ".start-table .start-out") == {"white-space": "nowrap"}
    facts = start_facts.Facts("confirmation", asked=(start_facts.Asked("quantity", "1", "1", "10", "12"),), sent_at=NOW)
    for unsent in (Unsent(0, 1, None), Unsent(0, 0, None)):
        [row] = rows_of(start_page.table_html([start_page.Row(line("waiting"), facts, unsent=unsent)], "parser"))
        assert re.search(r'</span>\u2002<span class="[^"]*start-out"', row["c-did"]), row["c-did"]


def test_a_sentence_that_names_the_first_of_several_holds_them_all_for_a_screen_reader():
    facts = start_facts.Facts("confirmation", changes=(change("po_line_price"), change("po_line_quantity", "2", "10", "12")))
    [row] = rows_of(start_page.table_html([start_page.Row(line("closed_itself"), facts)], "parser"))
    seen, whole = row["c-did"].split('<span class="ia-sr">')
    assert said(seen) == "Prijs, regel 1: 12,50 wordt 12,70 en nog 1" and 'aria-hidden="true"' in seen
    assert said('<span class="ia-sr">' + whole) == "Prijs, regel 1: 12,50 wordt 12,70; Aantal, regel 2: 10 wordt 12"
    assert 'data-title-nl="Prijs, regel 1: 12,50 wordt 12,70; Aantal, regel 2: 10 wordt 12"' in seen


def test_a_row_that_can_be_checked_again_has_a_button_with_a_name():
    [can, cannot] = rows_of(start_page.table_html([start_page.Row(line("closed_itself"), start_facts.Facts("confirmation"), again=True),
                                                   start_page.Row(line("closed_by_you", at=NOW - HOUR), start_facts.Facts("cart"))], "parser"))
    assert said(can["c-again"]) == "Inkooporder 250106 opnieuw controleren" and 'class="ia-icon-btn" data-act="again"' in can["c-again"]
    assert 'data-title-nl="Opnieuw controleren" data-title-en="Check again"' in can["c-again"] and cannot["c-again"] == ""


def test_a_name_with_marks_stands_in_the_start_page_as_text():
    """Review Focus 4 of the plan: a supplier, an order or a file named with the marks of HTML shows as it is, in every block."""
    bad = "<img src=x onerror='alert(1)'>&'" + '"'
    case = CaseLine(f"{bad}_1", bad, bad, NOW, "review", None)
    facts = start_facts.Facts("confirmation", asked=(start_facts.Asked("line_presence", bad, "", bad, ""),))
    parts = [start_page.head_html([case], [], case), start_page.head_html([], [document(bad)], document(bad)),
             start_page.notices_html([("lapsed", {"nl": bad, "en": bad})], Unsent(1, 1, None)),
             start_page.table_html([start_page.Row(case, facts, again=True), start_page.Row(case._replace(state="waiting"), facts, unsent=Unsent(1, 0, None)),
                                    start_page.Row(document(bad))], "parser", folder=bad)]
    for part in parts:
        assert "<img" not in part and "&lt;img src=x" in part and '&"' not in part
    [row] = [row for row in rows_of(parts[-1]) if row["data-view"] == "supplier"]
    assert unescape(row["data-case"]) == f"{bad}_1"


def test_a_document_that_came_through_the_mailbox_has_the_name_of_its_attachment():
    """The mailbox saves an e-mail under the time it came in and a mark, which say nothing to the buyer: before the name of the attachment
    they would leave a cell of the table no room for it, and each such document would begin alike. The whole name is the title of the
    row. An e-mail that lay in the watched folder keeps its own name, and so does an e-mail that is the document itself."""
    mail = eml_name("AAMk0001", "2026-12-22T06:12:00Z")
    assert start_page.document_name(f"{mail}/Order 250105.pdf") == "Order 250105.pdf"
    for kept in (mail, f"{mail}/", "twee.eml/PO.pdf", "scan.pdf", f"x{mail}/PO.pdf"):
        assert start_page.document_name(kept) == kept
    sent = document(f"{mail}/Order 250105.pdf")
    assert "Het oudste is document Order 250105.pdf. Oudste zaak openen" in said(start_page.head_html([], [sent], sent))
    [row] = rows_of(start_page.table_html([start_page.Row(sent)], "parser"))
    assert said(row["c-order"]) == "Order 250105.pdf" and f'data-title-nl="{mail}/Order 250105.pdf"' in row["c-order"]


def test_the_title_of_the_panel_names_an_attachment_as_the_list_does(tmp_path, madeup_out, monkeypatch):
    """The list and the start page name a document from the mailbox by the name of the attachment. The title of the panel beside them says
    the same name, and not the name under which the e-mail was saved."""
    _, _, page, _ = sending_page(tmp_path, madeup_out)
    sent = document(f"{eml_name('AAMk0001', '2026-12-22T06:12:00Z')}/Order 250105.pdf")
    monkeypatch.setattr(status, "look_item", lambda root, item_id: sent)
    title = called(page, "case_titled", sent.item_id, None, "nl")["review-case-title"]
    assert title.startswith("## Document Order 250105") and "_AAMk" not in title and ".eml" not in title
    assert _list_item_label(sent, STRINGS["nl"]).splitlines()[0] == "Document Order 250105.pdf"


def test_a_long_name_is_cut_only_where_its_title_holds_all_of_it():
    """The number of an order is what the buyer knows a case by, and two numbers often differ in their last digits: it goes on on the next
    line and is never cut. The name of a document and that of a supplier take one line, so that a row is as high as any other; each has its
    title from the length that its cell can cut."""
    css, number, file = view_start.CSS, ".start-table tbody th:not([colspan]) > span", ".start-table tbody th[colspan] > span"
    cut = {selector for rules in blocks(css).values() for head, values in rules for selector in selectors(head)
           if ("text-overflow" in values or "-webkit-line-clamp" in values) and ".start-table" in selector}
    assert cut == {file, ".start-table tbody .c-supplier > span"} and "white-space" not in rule(css, number)
    assert rule(css, ".start-table tbody .c-supplier > span")["white-space"] == "nowrap" == rule(css, file)["white-space"]
    long = "Hydraulische Systemen & Pneumatiek B.V."
    case, short, scan = rows_of(start_page.table_html([start_page.Row(line("review", "4500123456", long)), start_page.Row(line("closed_itself")),
                                                       start_page.Row(document())], "parser"))[0:3]
    by = {said(row["c-order"]): row for row in (case, short, scan)}
    assert f'data-title-nl="{escape(long)}"' in by["4500123456"]["c-supplier"] and said(by["4500123456"]["c-supplier"]) == long
    assert by["250106"]["c-supplier"] == "<span>S06</span>" and 'data-title-nl="scan.pdf"' in by["scan.pdf"]["c-order"]
    table = start_page.table_html([start_page.Row(line("review")), start_page.Row(document())], "parser")
    assert re.findall(r'<th scope="row" class="c-order"( colspan="2")?>', table) == ["", ' colspan="2"']


def test_a_note_on_a_closed_case_is_a_tag_behind_what_the_assistant_did():
    """The map of P32, 1.3: what stands on a confirmation outside its lines is a short tag in "Wat de assistent deed", the gravest one, with
    all of them as its title and in words for a screen reader; "Wat u doet" keeps its own word."""
    noted = {"nl": "Let op: bankgegevens op de bevestiging, prijzen onder voorbehoud", "en": "Note: bank details on the confirmation, prices not binding"}
    facts = start_facts.Facts("confirmation")
    [row] = rows_of(start_page.table_html([start_page.Row(line("closed_itself"), facts, noted=noted, note="bank")], "parser"))[:1]
    assert "Alles gelijk aan de inkooporder" in said(row["c-did"]) and "let op: bankgegevens" in said(row["c-did"])
    assert 'class="ia-tag tone-attention start-note"' in row["c-did"] and f'data-title-nl="{noted["nl"]}"' in row["c-did"]
    assert said(row["c-todo"]) == "Niets te doen"
    [quiet] = rows_of(start_page.table_html([start_page.Row(line("closed_itself"), facts, noted=noted, note="freight")], "parser"))[:1]
    assert "tone-attention" not in quiet["c-did"]                      # freight and packing are standard: named, no warning
    [left] = rows_of(start_page.table_html([start_page.Row(line("closed_itself"), facts, noted=noted, note="bank", attach="attach")], "parser"))[:1]
    assert "In Exact invoeren" in said(left["c-todo"]) and 'data-title-nl="Voeg de bevestiging in Exact bij en zet de status op Bevestigd."' in left["c-todo"]


@pytest.mark.parametrize(("work", "view"), [({"enter": True}, "open"), ({"enter": True, "attach": "attach"}, "open"),
                                            ({"attach": "attach"}, "attach"), ({"attach": "status"}, "attach")])
def test_the_press_of_a_case_names_the_list_where_its_work_stands(work, view):
    """With the switch hand_helpers off a confirmation to attach stands on "Bijvoegen", not among the changes: the press says which."""
    case = line("closed_itself")
    [row] = rows_of(start_page.table_html([start_page.Row(case, start_facts.Facts("confirmation"), **work)], "parser"))[:1]
    assert f'<span data-enter-view="{view}" data-order="{case.po_number}"' in row["c-todo"]


def test_every_kind_of_note_has_a_tag_and_the_gravest_is_the_one(tmp_path, monkeypatch):
    from aid.readers.notes import SHORT
    from aid.review import notes_view
    assert all(f"start_note:{kind}" in strings for strings in STRINGS.values() for kind in (*SHORT, "linked"))
    note = lambda kind: notes_view.NoteView(kind, "", "", False)               # noqa: E731
    held = {"c1": [note("freight"), note("bank")], "c2": [note("elsewhere")]}
    monkeypatch.setattr(notes_view, "case_notes", lambda root, language: held[root.name])
    assert notes_view.first_kinds(tmp_path, held) == {"c1": "bank", "c2": "linked"}


def test_a_line_for_costs_is_told_as_added():
    """The write that adds a line for costs has no field of the order: its description and its amount stand in the row."""
    changes = (start_facts.Change("po_line_add", "Transportkosten", None, "45.00"),)
    words, whole = start_page.did_words(line("closed_itself"), start_facts.Facts("confirmation", True, changes), "parser")
    assert (words, whole) == ({"nl": "Transportkosten 45,00 toegevoegd", "en": "Transportkosten 45.00 added"}, None)


@pytest.mark.parametrize(("reason", "word"), [
    ("standard charge to check: quantity", "charge"), ("older than a confirmation handled already: C1", "older"), ("sentence addressed to a program: x", "sentence"),
    ("message may have left: look in Sent items", "message"), ("document names more than one order: 1|2", "order"), ("scan cut off: x", "reading"),
    ("value read other than printed: 1", "reading"), ("no version of the order", "order"), ("new supplier", "other")])
def test_a_reason_about_the_whole_case_has_a_word_in_the_list(reason, word):
    from aid.pipeline import ReviewItem
    assert start_facts.point_word(ReviewItem(item_id="RI1", finding_id=None, reason=reason, field=None, po_value=None, doc_value=None)) == word
    assert word == "other" or all(f"start_open:{word}" in strings for strings in STRINGS.values())


def test_a_try_out_is_marked_in_its_row(tmp_path, madeup_out, monkeypatch):
    """A try-out document has the order and the supplier of a real one, and its row says what the assistant did with it: the mark that the
    list and today's field for a check once more gave it stands behind that."""
    facts = start_facts.Facts("confirmation")
    marked, plain = rows_of(start_page.table_html([start_page.Row(line("closed_itself"), facts, tryout=True), start_page.Row(line("closed_itself"), facts)], "parser"))
    for language, same in (("nl", "Alles gelijk aan de inkooporder"), ("en", "Everything equal to the purchase order")):
        assert (said(marked["c-did"], language), said(plain["c-did"], language)) == (f"{same} {STRINGS[language]['hand_tryout']}", same)
    root, page = buyer_page(tmp_path, madeup_out)
    ids = every_kind(root)
    monkeypatch.setattr("aid.review.page.case_is_tryout", lambda cases_root, case_id: case_id == ids["closed"])
    found = [row for row in rows_of(started(page)["review-start-table"]) if STRINGS["nl"]["hand_tryout"] in said(row["c-did"])]
    assert [said(row["c-order"]) for row in found] == ["250111"]


# --- the start page on the page ---

START = ["review-start-head", "review-start-notices", "review-start-table", "review-views"]


def started(page) -> dict[str, str]:
    """What the page reads for the start page now, by the elem_id of each block."""
    return called(page, "start_shown")


def test_the_start_page_is_read_with_the_list_and_not_at_the_language_switch(tmp_path, madeup_out):
    """It is read at the load, by the timer, by "Lijst vernieuwen", when the tab is opened and when the buyer leaves a case, as the list is
    read then too, after each press that changes the cases, and after "Oudste zaak openen", which opens nothing when the last case was
    closed meanwhile: the page then says so at once and not at the next tick. The language switch asks for nothing, as each block holds
    both languages. It skips the queue, and a file that cannot be read at that moment leaves on the screen what stood there."""
    root, page = buyer_page(tmp_path, madeup_out)
    [bound_one] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "start_shown" and f.trigger_after is None]
    assert sorted((name_of(page.blocks[block]) if block != page._id else "page", event) for block, event in bound_one.targets) == sorted(
        [("page", "load"), ("Timer", "tick"), (STRINGS["nl"]["refresh"], "click"), ("Beoordelen", "select"), ("review-all-open", "click")])
    assert [name_of(block) for block in bound_one.inputs] == [] and [name_of(block) for block in bound_one.outputs] == START
    after = {getattr(page.fns[f.trigger_after].fn, "__name__", "") for f in page.fns.values()
             if getattr(f.fn, "__name__", "") == "start_shown" and f.trigger_after is not None}
    assert after == {"close", "handled_marked", "item_placed", "oldest_opened", "case_rechecked", "all_case_rechecked"}
    assert all(f.queue is False and f.show_progress == "hidden" for f in page.fns.values() if getattr(f.fn, "__name__", "") == "start_shown")
    every_kind(root)
    parts = started(page)
    assert parts.pop("review-start-notices") == ""                                          # the assistant works, and every question left
    for part in parts.values():
        assert part.count('<span lang="nl">') == part.count('<span lang="en">') > 0
    unread = pytest.MonkeyPatch()
    unread.setattr(status, "case_lines", lambda *_: (_ for _ in ()).throw(PermissionError("held")))
    try:
        assert started(page) == dict.fromkeys(START, {"__type__": "update"})
    finally:
        unread.undo()


def test_the_counts_of_the_page_agree_for_a_case_of_every_kind(tmp_path, madeup_out):
    """The number in the bar, the number in the head, the groups of the list, the four views and the rows of their table count the
    same cases, whatever they are: a cart, a document without an order, a case that waits for its order, one whose write can be undone,
    a failed one and one noted as handled."""
    root, page = buyer_page(tmp_path, madeup_out)
    ids = every_kind(root)
    letters = called(page, "case_list_followed", None, "nl")["review-case-list"]["elem_classes"][1].removeprefix("ia-groups-")
    parts = started(page)
    assert said(parts["review-start-head"]).startswith(
        f"8 zaken wachten op u {letters.count('r')} om te besluiten, {letters.count('f') + letters.count('l')} om zelf te bekijken. De oudste is inkooporder 250106 van S07.")
    bar = called(page, "queue_ticked", "nl", None, None)["Beoordelen"]["label"]
    assert bar == f"Beoordelen ({letters.count('r') + letters.count('f') + letters.count('l')})" == "Beoordelen (8)"
    views = dict(re.findall(r'data-ia-view="(\w+)"[^>]*>.*?<span class="start-count">(\d+)</span></button>', parts["review-views"]))
    rows = rows_of(parts["review-start-table"])
    in_view = {view: [row["data-case"] for row in rows if view in ("all", row["data-view"])] for view in start_page.VIEWS}
    assert {view: int(n) for view, n in views.items()} == {view: len(cases) for view, cases in in_view.items()} == {
        "closed": 2, "supplier": 2, "busy": 3, "all": 18}
    assert in_view["busy"] == [ids["waiting_po"], ids["copilot_wait"], ids["reading"]] and in_view["closed"] == [ids["undo"], ids["closed"]]
    assert letters.count("w") == 1 and ids["undo_old"] not in in_view["all"]      # closed twenty weeks ago: only its group holds it
    # What waits for the buyer in the table is what the bar counts.
    waiting = [row for row in rows if 'data-act="open"' in row["c-todo"]]
    assert len(waiting) == 8 and rows[:8] == waiting
    fold = called(page, "cases_foot_shown", "nl", "")["review-all-open"]["value"]
    assert fold == STRINGS["nl"]["review_all"].format(n=18)


def test_the_made_up_batch_stands_on_the_start_page_as_the_batch_left_it(tmp_path, madeup_out):
    root, page = buyer_page(tmp_path, madeup_out)
    d = mailing(deps(tmp_path, madeup_out), root / OUTBOX)
    d = d.model_copy(update={"settings": d.settings.model_copy(update={"supplier_emails": {"S11": "supplier@example.com"}})})
    for number, document_name in (("250101", "MU01"), ("250105", "MU05"), ("250106", "MU06"), ("250111", "MU11")):
        run(d, madeup_out, document_name, number)
    rows = {said(row["c-order"]): row for row in rows_of(started(page)["review-start-table"])}
    assert {number: (row["data-view"], said(row["c-state"])) for number, row in rows.items()} == {
        "250106": ("", "Ter beoordeling"), "250105": ("", "Mislukt"), "250101": ("closed", "Vanzelf afgesloten"),
        "250111": ("supplier", "Vraag niet verstuurd")}
    # The question was written as a file: its row names the folder of those, as today's page names it, and the notice says what to do.
    assert said(rows["250111"]["c-did"]) == f"Vraag over aantal, regel 1: 10 of 12 in {root.name}{os.sep}outbox" and said(rows["250111"]["c-todo"]) == "Zelf versturen"
    assert said(started(page)["review-start-notices"]).endswith("1 vraag is niet verstuurd. Stel de vraag zelf of koppel een postvak. Postvak openen")


def test_the_assistant_and_the_questions_are_told_on_the_buyers_own_page_only(tmp_path, madeup_out):
    """Without a settings file, and on a public link, the page knows nothing of the assistant and offers no check of a case once more,
    as today."""
    root, page = buyer_page(tmp_path, madeup_out)
    folder(root, "250111", NOW - HOUR, "waiting", messages=[question("not sent (ConnectionError)")])
    parts = started(page)
    assert said(parts["review-start-notices"]).startswith("De assistent staat stil. De assistent heeft nog geen ronde gemaakt. Er komen geen nieuwe zaken binnen. "
                                                         "Stand openen 1 vraag is niet verstuurd.")
    assert 'data-act="again"' in parts["review-start-table"] and "Bijgewerkt om 09:00" in said(parts["review-start-table"])
    (tmp_path / "link").mkdir()
    _, _, shared, _ = sending_page(tmp_path / "link", madeup_out, share=True)
    folder(tmp_path / "link" / "cases", "250111", NOW - HOUR, "waiting", messages=[question("not sent (ConnectionError)")])
    parts = started(shared)
    assert parts["review-start-notices"] == "" and 'data-act="again"' not in parts["review-start-table"]
    assert "Vraag niet verstuurd" in said(parts["review-start-table"]) and "Bijgewerkt" not in said(parts["review-start-table"])


# --- the layout ---

def test_the_tab_is_a_view_of_the_skeleton_and_what_the_start_page_took_the_place_of_is_a_carrier(tmp_path, madeup_out):
    """The list of the cases at the left and the start page beside it stand in the classes of aid/review/layout.py. The way back to the
    start page is the first row of the list, and the switch of the table stands directly over it. The strip, the title "Zaken", the
    dropdown "Zaak", the foot of the list with its button and its line, the line with "Oudste zaak openen" and the fold of all cases,
    with its check of a case once more, stay on the page for the listeners of today, hidden."""
    parts = {name_of(block): block for block in buyer_page(tmp_path, madeup_out)[1].blocks.values()}
    for name, wanted in {"review-work": "ia-view", "review-cases": "ia-list", "review-none": "ia-work", "review-cases-head": "ia-list-head",
                         "review-cases-foot": "ia-hidden-carrier"}.items():
        assert wanted in parts[name].elem_classes, name
    assert "ia-icon-btn" in parts["review-cases-head"].children[-1].elem_classes
    assert [name_of(child) for child in parts["review-cases"].children] == ["review-cases-head", "review-overview", "review-case-list", "Form", "review-cases-foot"]
    assert [name_of(child) for child in parts["review-cases-head"].children] == ["review-cases-title", "review-list-title", STRINGS["nl"]["refresh"]]
    assert [name_of(child) for child in parts["review-none"].children] == [
        "review-start-head", "review-start-answer", "review-start-notices", "review-views", "review-start-table", "review-pick-row", "review-all"]
    for name in ("review-strip-row", "review-cases-title", "Zaak", "review-all-open", "review-cases-meta", "review-pick-row", "review-all"):
        assert "ia-hidden-carrier" in parts[name].elem_classes and parts[name].visible is not False, name
    assert said(parts["review-list-title"].value) == "Beoordelen" and said(parts["review-list-title"].value, "en") == "Review"
    home = parts["review-overview"].value
    assert (said(home), said(home, "en")) == ("Startpagina", "Start page") and home.count("<button") == 1 and 'data-ia-home="1"' in home
    # What stands there before the load has read the files again, so that the page does not open empty.
    assert said(parts["review-start-head"].value).startswith("Er wacht niets op uw besluit.") and "data-ia-view" in parts["review-views"].value


def test_each_view_shows_its_own_rows_and_the_sentence_of_an_empty_one():
    css = view_start.CSS
    hidden = {"closed": "#review-work:not([data-ia-overview])", **{view: f'#review-work[data-ia-overview="{view}"]' for view in start_page.VIEWS[1:]}}
    for view, chosen in hidden.items():
        others = ".start-table > [data-view]" if view == "all" else ".start-table [data-view]"
        assert rule(css, f'{chosen} {others}:not([data-view="{view}"])')["display"] == "none", view
        assert rule(css, f'{chosen} .start-table:not([data-has~="{view}"]) > .start-scroll')["display"] == "none", view
        if view != "busy":                               # its button goes with its last case, and the page goes back to the first view
            assert rule(css, f'.start-table[data-has~="{view}"] > p[data-view="{view}"]')["display"] == "none", view
    assert rule(css, '#review-work:not([data-ia-overview="all"]) .start-table .c-state')["display"] == "none"
    assert rule(css, '#review-work:not([data-ia-overview="supplier"]) .start-out')["display"] == "none"


def test_the_rules_of_this_view_reach_only_the_list_and_the_start_page():
    """The documents and the panel of a case stand in the same row of the tab, with rules and names of their own: a rule of this view
    is on the row itself or names a part of the list or of the start page, so that it never reaches those (a rule on every
    [data-view] of the row once took the documents of a case away)."""
    inside = re.compile(r":(?:has|not|is)\((?:[^()]|\([^()]*\))*\)")
    own = re.compile(r"#review-(cases|case-list|list-title|overview|views|none|start-\w+)\b|\.start-")
    for head, _ in (each for rules in blocks(view_start.CSS).values() for each in rules):
        for selector in selectors(head):
            bare = inside.sub("", selector)
            assert own.search(bare) or bare == "#review-work", selector


def test_only_the_list_and_the_table_scroll_and_the_way_back_and_the_views_stay_in_view():
    """The column of the list and the start page are as high as the window: the cases scroll under the title and "Startpagina", the rows of
    the table under the switch and its head. On a page of less than 1100 pixels the page scrolls and the cases stand side by side in one row; nothing
    around the table then takes its height from the window, which would leave it none. A wide window leaves the table the width of the tables of each day."""
    css = view_start.CSS
    cases, table = rule(css, "#review-case-list"), rule(css, "#review-start-table .start-scroll")
    assert cases["flex"].startswith("1 1") and "min-height" in cases and "overflow" not in cases             # ia-scroll scrolls it
    assert table["overflow"] == "auto" and table["min-height"] == "0" and rule(css, "#review-none")["flex-direction"] == "column"
    assert table["position"] == "relative"        # else the words for a screen reader, which stand loose, make the page around it as high as all rows
    narrow = "(max-width: 1099.98px)"
    assert rule(css, "#review-case-list > .wrap:not(.hide)", narrow)["flex-direction"] == "row"
    assert rule(css, "#review-start-table .start-scroll", narrow)["max-height"].endswith("vh")
    for around in ("#review-none > #review-start-table", "#review-start-table > .html-container", "#review-start-table > .html-container > div",
                   "#review-start-table .start-table"):
        assert rule(css, around)["flex"].startswith("1 1") and rule(css, around, narrow)["flex"] == "none", around
    assert rule(css, "#review-none > .block")["max-width"] == "var(--ia-day-w)"
    assert rule(css, "#review-overview")["flex"] == "none" == rule(css, "#review-none > .block")["flex"]


def test_every_row_of_the_list_and_of_the_table_has_the_same_height():
    """A name that took a second line made the rows of one list 46 and 64 pixels high, and those of the table 43 to 61: the eye then finds
    no line to go down along, and fewer cases stand on the screen. The two lines of a row of the list are cut at the end, with a title;
    in the table a sentence that is too long for its column takes a second line in the height of the same row: two lines of 16 pixels,
    two of padding on each side and the line under the row are 37. The mark of a question that was not sent is as high as its line, as
    the tag of the skeleton made such a row 41."""
    css = view_start.CSS
    for part in ("a", "b"):
        name = rule(css, f"#review-case-list .start-face .ia-item-{part} > span:first-child")
        assert (name["white-space"], name["text-overflow"], name["overflow"]) == ("nowrap", "ellipsis", "clip")
        assert rule(css, f"#review-case-list .start-face .ia-item-{part} > span:last-child")["flex"] == "none"              # the word at the right stays whole
    assert rule(css, ".start-table tbody td") == {"height": "37px", "box-sizing": "border-box"}
    for cell in (".start-table tbody .c-did", ".start-table tbody .c-state"):
        two = rule(css, cell)
        assert 2 * int(two["line-height"].removesuffix("px")) + int(two["padding-top"].removesuffix("px")) + int(two["padding-bottom"].removesuffix("px")) + 1 == 37
    mark = rule(css, ".start-table .start-out.ia-tag")
    assert (mark["padding-top"], mark["padding-bottom"], mark["vertical-align"]) == ("0", "0", "top")
    line_of = rule(css, ".start-table tbody .c-did")["line-height"]
    assert sum(int(mark[part].removesuffix("px")) for part in ("line-height", "margin-bottom")) == int(line_of.removesuffix("px"))


def test_the_way_back_and_the_switch_look_as_what_the_buyer_knows():
    """"Startpagina" is a row of a list of the skeleton with one line, as those of "In Exact invoeren", 34 pixels high; the switch is the
    one-row choice of the page, as "Documenten" and "Vergelijking" over a case. Its choices are buttons here, so that they take the
    rules of the chosen and the other choices, and in forced colours the ground and the ink of what is chosen."""
    css, frame = view_start.CSS, layout.LAYOUT_CSS
    row = rule(css, "#review-overview .ia-item")
    assert 20 + sum(int(row[side].removesuffix("px")) for side in ("padding-top", "padding-bottom")) == 34
    pressed, chosen = '.start-views .ia-seg button[aria-pressed="true"]', ".ia-seg > .wrap > label.selected"
    assert rule(css, pressed) == rule(frame, chosen)
    assert rule(css, ".start-views .ia-seg button:hover") == rule(frame, ".ia-seg > .wrap > label:hover:not(.selected)")
    assert rule(css, ".start-views .ia-seg button:focus-visible") == rule(frame, ".ia-seg > .wrap > label:has(input:focus-visible)")
    for same in ("min-height", "padding", "font-size", "line-height", "font-weight", "color", "border-radius"):
        assert rule(css, ".start-views .ia-seg button")[same] == rule(frame, ".ia-seg > .wrap > label")[same], same
    forced = "(forced-colors: active)"
    assert rule(css, pressed, forced) == rule(frame, chosen, forced) and rule(css, f"{pressed} .start-count", forced) == {"color": "HighlightText"}


def test_one_row_of_the_list_is_marked_while_a_case_closes():
    """A press on "Startpagina" marks it at once, and the page library takes the mark off the case only when the server answered, about a
    second later: two rows were marked in between. The case gives its mark up as soon as "Startpagina" has it, in forced colours too."""
    css, on_the_way = view_start.CSS, '#review-overview:has([aria-current="true"]) ~ #review-case-list .wrap > label.selected'
    assert rule(css, on_the_way) == {"background": "none"}
    assert rule(css, f"{on_the_way} span", "(forced-colors: active)") == {"color": "CanvasText"}


def test_every_case_of_the_list_reaches_the_paper():
    """On paper nothing scrolls. The frame opens each div of the tab that is printed, and the list of the page library is none; a narrow
    sheet takes the form of a narrow window, where the cases stand in one row that would go on beside the sheet."""
    css = view_start.CSS
    assert rule(css, "#review-case-list", "print") == {"flex": "none", "overflow": "visible"}
    assert rule(css, "#review-case-list > .wrap:not(.hide)", "print and (max-width: 1099.98px)") == {"flex-wrap": "wrap", "width": "auto"}
    order = list(blocks(css))                     # of two rules for the same part the later one counts
    assert order.index("print") > order.index("(max-width: 1099.98px)") and order[-1].startswith("print")


def test_the_start_page_has_the_whole_height_again_once_the_answer_above_it_is_read():
    """The answer of a document that was placed or noted stands in a row of its own above the start page. A press on a view takes it
    away, and the start page then goes over both rows, which are one where no answer stood. A narrow page has its parts under each other."""
    css, read = view_start.CSS, '#review-work[data-ia-read="1"] > #review-none'
    assert rule(css, read, "(min-width: 1100px)") == {"grid-row": "1 / -1"}
    assert not any(head == read for media, rules in blocks(css).items() if media != "(min-width: 1100px)" for head, _ in rules)


def test_the_chosen_case_is_marked_in_the_list_in_forced_colours_too():
    """The ground and the mark of the chosen case are a background, which a browser with forced colours leaves out. There the row has the
    ground and the ink of what is selected, as the shared rows have (ia-item), of which "Startpagina" over the cases is one: two signs
    for the same thing in one column would be two things. The red word of a failed case goes along, and the edge of
    the focus stands inside that ground, as on its rim it would be lost against the list."""
    css, forced, chosen = view_start.CSS, "(forced-colors: active)", "#review-case-list .wrap > label.selected"
    assert "var(--ia-list-mark)" in rule(css, chosen)["background"] and "var(--ia-list-active)" in rule(css, chosen)["background"]
    shared = '.ia-item[aria-current="true"]'
    assert rule(css, chosen, forced) == rule(layout.LAYOUT_CSS, shared, forced)
    assert rule(css, f"{chosen} span", forced) == rule(layout.LAYOUT_CSS, f"{shared} span", forced) == {"color": "HighlightText"}
    assert rule(css, f"{chosen} .start-face .ia-item-a > span:last-child", forced) == {"color": "HighlightText"}      # over tone-problem
    assert rule(css, f"{chosen}:has(input:focus-visible)", forced) == {"outline-color": "HighlightText", "outline-offset": "-4px"}


def test_the_columns_leave_the_sentences_of_the_table_their_room():
    """The columns are as wide as what stands in them and leave the rest to the sentence of what the assistant did: "Vraag niet verstuurd"
    needs 175 pixels and "In Exact invoeren" 146, in English "To look at yourself" and the state of a failed case that was handled 163. In
    "Alle zaken", where the state stands beside it, and in "Wacht op leverancier", where a mark stands behind the question, the name of
    the supplier gives way first in a narrow window, as it is cut with a title: at 1366 pixels it has the width of the other views, and
    in a look with room round its panes a little less. A wide window gives the name more."""
    css, name = view_start.CSS, ".start-table .c-supplier"
    widths = {cell: int(rule(css, f".start-table .c-{cell}")["width"].removesuffix("px")) for cell in ("order", "supplier", "time", "state", "todo", "again")}
    assert widths == {"order": 98, "supplier": 184, "time": 62, "state": 176, "todo": 147, "again": 40}
    english = {cell: rule(css, f".start-table:lang(en) .c-{cell}")["width"] for cell in ("order", "state", "todo")}
    assert english == {"order": "118px", "state": "164px", "todo": "130px"}
    beside = f'#review-work[data-ia-overview="all"] {name}'
    assert rule(css, beside)["width"] == "clamp(140px, calc(100vw - 1182px - 2 * var(--ia-float, 0px)), 184px)" and 1366 - 1182 == widths["supplier"]
    waits = f'#review-work[data-ia-overview="supplier"] {name}'
    assert rule(css, waits)["width"] == "clamp(160px, calc(100vw - 1147px - 4 * var(--ia-float, 0px)), 184px)" and 1366 - 1147 > widths["supplier"]
    glass = 1366 - 396 - 4 * 12                                # the table in a look with 12 pixels round its panes, where the longest question with its mark needs 402
    assert glass - (sum(widths.values()) - widths["supplier"] - widths["state"]) - (1366 - 1147 - 4 * 12) >= 402
    wide = "(min-width: 1536px)"
    assert rule(css, name, wide) == {"width": "220px"} == rule(css, beside, wide) == rule(css, waits, wide)
    table = 1366 - 84 - 252 - 2 * 40 + 2 * 10                  # the bar, the list and the padding of the work, over which the table goes 10 pixels
    assert table - sum(widths.values()) >= 250 and rule(css, ".start-table .ia-table")["table-layout"] == "fixed"


def test_a_narrow_window_puts_the_way_back_in_the_row_of_the_cases():
    """On a page of less than 1100 pixels the cases stand side by side in one row. "Startpagina" is the first tile of that row there, as a
    row of its own over the whole width would push the start page down."""
    css, narrow = view_start.CSS, "(max-width: 1099.98px)"
    assert rule(css, "#review-cases", narrow) == {"flex-direction": "row", "flex-wrap": "wrap"}
    assert rule(css, "#review-cases-head", narrow)["flex"].endswith("100%") and rule(css, "#review-overview", narrow)["width"] == "auto"
    assert rule(css, "#review-case-list", narrow)["flex"].startswith("1 1") and rule(css, "#review-case-list", narrow)["min-width"] == "0"


def test_the_older_rules_of_the_list_the_strip_and_the_view_without_a_case_are_gone():
    """The style rules of the parts of this view stand once, in aid/review/view_start.py; those of a case (aid/review/view_case.py) only
    say where the list stands while the answer of a close is on the screen."""
    own = view_start.CSS
    older = look.PAGE_CSS.replace(own, "").replace(view_case.CSS, "").replace(look.FIND_CSS, "")      # a case found again has a state of its own
    assert own and own in look.PAGE_CSS
    for part in ("#review-strip", "#review-cases", "#review-case-list", "#review-all", "#review-pick", "#review-recheck", "#review-oldest",
                 "#review-views", "#review-start", ".ia-case-group", ".chip"):
        assert part not in older, part


# --- a press on a case that the list on the screen does not hold ---

def sought(page, case_id: object, language: str = "nl", beside: bool = False) -> dict:
    """What the page gives for a press on such a case, `beside` a case that is open or not: the answer above the start page and the case
    it opens."""
    return called(page, "start_opened", SimpleNamespace(_data={"case": case_id, "open": beside}), language)


def test_a_case_that_the_list_on_the_screen_lacks_is_opened_or_said_to_be_gone(tmp_path, madeup_out):
    """The list and the table are read one after the other, and the server knows the new list before the screen shows it. A case that came
    in between opens, with the list as it is now; one that left the list, or a document that was noted as handled, has its sentence
    above the start page, with the reason that the line above the panel gives, and the page's script then reads the page again."""
    root, page = buyer_page(tmp_path, madeup_out)
    ids, still = every_kind(root), {"__type__": "update"}
    for name in ("review", "failed", "scan.pdf"):
        opened = sought(page, ids[name])
        assert opened["Zaak"]["value"] == ids[name] in [value for _, value in opened["Zaak"]["choices"]] and opened["review-start-answer"] == still, name
    for name, key, named in (("closed", "review_gone", {"po": "250111"}), ("handled", "review_gone_handled", {"po": "250116"}),
                             ("klaar.pdf", "item_gone", {"file": "klaar.pdf"})):
        gone = sought(page, ids[name])
        answer = gone["review-start-answer"]
        assert gone["Zaak"] == still and "tone-attention" in answer and re.findall(r'data-done="([^"]*)"', answer) == [escape(ids[name])], name
        for language in STRINGS:
            assert said(answer, language) == STRINGS[language][key].format(**named), (name, language)
    lost = sought(page, "250199_20261112T000000")                                            # its folder went, and its number with it
    assert said(lost["review-start-answer"]) == STRINGS["nl"]["review_gone"].format(po=STRINGS["nl"]["unknown_po"])
    for wrong in ("../store", "", None, 7):
        assert sought(page, wrong) == {"review-start-answer": still, "Zaak": still}, wrong
        assert sought(page, wrong, beside=True) == {"review-start-answer": still, "Zaak": still}, wrong
    assert called(page, "start_opened", SimpleNamespace(_data=None), "nl") == {"review-start-answer": still, "Zaak": still}


def test_a_case_that_left_the_list_opens_in_place_of_the_one_that_is_open(tmp_path, madeup_out):
    """While a case is open the start page, and an answer above it, is not in view. The case that was pressed then opens as a case that
    leaves the list while it is on screen stays: last in the list, under its own heading, with the sentence above its panel."""
    root, page = buyer_page(tmp_path, madeup_out)
    ids, still = every_kind(root), {"__type__": "update"}
    for name, key, named in (("closed", "review_gone", {"po": "250111"}), ("handled", "review_gone_handled", {"po": "250116"}),
                             ("klaar.pdf", "item_gone", {"file": "klaar.pdf"})):
        opened = sought(page, ids[name], beside=True)
        assert opened["review-start-answer"] == still and opened["Zaak"]["value"] == ids[name] == opened["Zaak"]["choices"][-1][1], name
        followed = called(page, "case_list_followed", ids[name], "nl")["review-case-list"]
        assert followed["value"] == ids[name] and any(re.fullmatch("ia-groups-[a-z]*g", one) for one in followed["elem_classes"]), name
        ticked = called(page, "queue_ticked", "nl", ids[name], None)["review-gone"]
        assert ticked["visible"] and ticked["value"].replace("\\", "") == STRINGS["nl"][key].format(**named), name
    for name in ("review", "failed", "scan.pdf"):
        assert sought(page, ids[name], beside=True)["Zaak"]["value"] == ids[name], name


def test_a_gone_attachment_has_its_own_name_and_marks_in_a_name_stay_text(tmp_path, madeup_out):
    root, page = buyer_page(tmp_path, madeup_out)
    file = f"{eml_name('AAMk1', NOW.isoformat())}/<b>1</b> & co.pdf"
    ids = documents(root, (file, "no text layer; class unknown"), handled=[file])
    answer = sought(page, ids[file])["review-start-answer"]
    assert said(answer) == STRINGS["nl"]["item_gone"].format(file="<b>1</b> & co.pdf") and "<b>1</b>" not in answer


def test_the_press_on_a_case_that_the_list_lacks_is_bound_on_every_page(tmp_path, madeup_out):
    """On a public link too, where a case can be closed by another as well."""
    _, page = buyer_page(tmp_path, madeup_out)
    (tmp_path / "link").mkdir()
    for one in (page, sending_page(tmp_path / "link", madeup_out, share=True)[2]):
        [press] = [f for f in one.fns.values() if getattr(f.fn, "__name__", "") == "start_opened"]
        assert [(name_of(one.blocks[block]), event) for block, event in press.targets] == [("review-start-table", "select")]
        assert [name_of(block) for block in press.outputs] == ["review-start-answer", "Zaak"]
        assert press.queue is False and press.show_progress == "hidden"


# --- the check of a case once more, from its row ---

def pressed(page, act: str, case_id: str | None = None, language: str = "nl") -> str:
    """What a press on "Opnieuw controleren" of a row, or on a button of its question, gives on the start page."""
    return called(page, "start_rechecked", SimpleNamespace(_data={"act": act, "case": case_id}), language)["review-start-answer"]


def test_a_case_that_the_check_replaces_is_checked_again_at_once_and_another_after_a_question(tmp_path, madeup_out):
    """Design section 7.2: a check of a case that is closed or that waits opens a second case, so the page asks first; an open case nothing
    was done in is replaced by the new one, as today, and needs no question. The answer stands in both languages and carries the new
    case, after which the page's script reads the page again."""
    root, page = buyer_page(tmp_path, madeup_out)
    d = deps(tmp_path, madeup_out)
    failed, _ = run(d, madeup_out, "MU05", "250105", NOW - 3 * HOUR)
    closed, _ = run(d, madeup_out, "MU01", "250101", NOW - 2 * HOUR)
    answer = pressed(page, "again", failed.case_id)
    [new] = [case for case in root.glob("250105_*") if case.name != failed.case_id]
    assert replaced(failed) and re.findall(r'data-done="([^"]*)"', answer) == [new.name] and "tone-done" in answer
    assert said(answer) == STRINGS["nl"]["review_recheck_started"].format(number="250105")
    assert said(answer, "en") == STRINGS["en"]["review_recheck_started"].format(number="250105")
    asked = pressed(page, "again", closed.case_id)
    assert said(asked) == ("Inkooporder 250101 opnieuw controleren? Dat opent een tweede zaak. De eerste blijft staan. "
                           "Annuleren Opnieuw controleren")
    assert f'data-case="{closed.case_id}"' in asked and re.findall(r'data-act="([\w-]+)"', asked) == ["again-no", "again-yes"]
    assert "is-primary" not in asked and len(list(root.glob("250101_*"))) == 1               # nothing is opened yet
    assert pressed(page, "again", closed.case_id) != asked                                   # each answer is a new one to the browser
    assert "data-done" in pressed(page, "again-yes", closed.case_id) and len(list(root.glob("250101_*"))) == 2 and not replaced(closed)


def test_a_case_that_cannot_be_checked_again_says_so_and_opens_nothing(tmp_path, madeup_out):
    """What the row offers is checked again at the press: the case replaced meanwhile, a cart, a document without an order, a case that is
    gone, an id that leads out of the cases folder, and a press without a case."""
    root, page = buyer_page(tmp_path, madeup_out)
    ids = every_kind(root)
    before = sorted(path.name for path in root.iterdir())
    wrongs = [{"act": act, "case": case_id} for case_id in (ids["cart"], ids["scan.pdf"], "250199_20261112T000000", "../store", "", None, 7)
              for act in ("again", "again-yes")]
    for wrong in (*wrongs, {"act": "again-no", "case": ids["closed"]}, {}, None, "again"):
        answer = called(page, "start_rechecked", SimpleNamespace(_data=wrong), "nl")["review-start-answer"]
        assert said(answer) == STRINGS["nl"]["review_recheck_failed"] and "tone-problem" in answer, wrong
        # the page then reads its rows again, as today's field read its cases: one that is gone would offer the same press once more
        assert ("data-done" in answer) == (isinstance(wrong, dict) and wrong.get("case") not in (None, "", 7, "../store")), wrong
    assert sorted(path.name for path in root.iterdir()) == before


def test_a_check_that_the_disk_refuses_names_the_error(tmp_path, madeup_out, monkeypatch):
    root, page = buyer_page(tmp_path, madeup_out)
    failed, _ = run(deps(tmp_path, madeup_out), madeup_out, "MU05", "250105", NOW - 3 * HOUR)
    monkeypatch.setattr("aid.review.recheck.open_free", lambda *_, **__: (_ for _ in ()).throw(PermissionError("held")))
    answer = pressed(page, "again", failed.case_id)
    assert said(answer) == STRINGS["nl"]["settings_failed"].format(code="PermissionError") and "tone-problem" in answer
    assert not replaced(failed)


def test_the_check_of_a_row_is_bound_on_the_buyers_own_page(tmp_path, madeup_out):
    _, page = buyer_page(tmp_path, madeup_out)
    [press] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "start_rechecked"]
    assert sorted((name_of(page.blocks[block]), event) for block, event in press.targets) == [("review-start-answer", "click"),
                                                                                             ("review-start-table", "click")]
    assert [name_of(block) for block in press.outputs] == ["review-start-answer"] and press.show_progress == "hidden"
    answer = {name_of(block): block for block in page.blocks.values()}["review-start-answer"]
    assert "answer" in answer.elem_classes and answer.value == ""                 # a live region: the page's script names it one
    (tmp_path / "link").mkdir()
    shared = sending_page(tmp_path / "link", madeup_out, share=True)[2]
    assert not [f for f in shared.fns.values() if getattr(f.fn, "__name__", "") == "start_rechecked"]

# --- the script ---

START_HARNESS = r"""
// The script of the view on a small document of its own: the HTML of the page is read into elements, which change in place as the page
// library changes them (draw), and a press lands on what stands under the pointer when the button goes down and when it comes up.
const vm = require('node:vm');
const { script, own, pages, asked } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
globalThis.getSelection = () => marked;                         // the words that the buyer marked with the mouse
let marked = '';
const said = [], sent = [], answers = [], heard = { capture: {}, bubble: {} }, watched = [];
let clock = 1000, active = null;
const plain = (text) => text.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&amp;/g, '&');
const PART = /:scope|:checked|:not\(([^)]*)\)|#([\w-]+)|\.([\w-]+)|\[([\w-]+)(?:="([^"]*)")?\]|^[a-z][\w-]*/g;
const fits = (el, one, scope) => Array.from(one.matchAll(PART)).every(([part, not, id, name, attr, value]) =>
  part === ':scope' ? el === scope : part === ':checked' ? 'checked' in el.attrs : not ? !fits(el, not, scope) : id ? el.attrs.id === id :
    name ? el.classList.contains(name) : attr ? attr in el.attrs && (value === undefined || el.attrs[attr] === value) : el.tag === part);
const climbs = (el, steps, at, scope) => {
  if (!el || !fits(el, steps[at], scope)) return false;
  if (at === 0) return true;
  if (steps[at - 1] === '>') return climbs(el.parent, steps, at - 2, scope);
  for (let up = el.parent; up; up = up.parent) if (climbs(up, steps, at - 1, scope)) return true;
  return false;
};
class Text { constructor(text) { this.text = text; } get textContent() { return this.text; } }
class Element {
  constructor(tag, attrs = {}) {
    Object.assign(this, { tag, attrs, nodes: [], parent: null, scrollTop: 0, scrollLeft: 0 });
    this.dataset = new Proxy({}, { get: (_, name) => this.attrs['data-' + name.replace(/[A-Z]/g, (big) => '-' + big.toLowerCase())] });
    const names = () => (this.attrs.class || '').split(/\s+/).filter(Boolean);
    this.classList = { contains: (name) => names().includes(name), toggle: (name, on) => { this.attrs.class = names().filter((one) => one !== name).concat(on ? name : []).join(' '); } };
  }
  put(node) { if (node instanceof Element) node.parent = this; this.nodes.push(node); }
  get inner() { return this.nodes.filter((node) => node instanceof Element); }
  get every() { return this.inner.flatMap((el) => [el, ...el.every]); }
  get textContent() { return this.nodes.map((node) => node.textContent).join(''); }
  set textContent(text) { this.nodes = [new Text(text)]; }
  append(...nodes) { nodes.forEach((node) => this.put(node)); }
  cloneNode() { const made = new Element(this.tag, { ...this.attrs }); this.nodes.forEach((node) => made.put(node instanceof Element ? node.cloneNode() : new Text(node.text))); return made; }
  get className() { return this.attrs.class || ''; }
  set className(name) { this.attrs.class = name; }
  get value() { return this.attrs.value; }
  getAttribute(name) { return this.attrs[name] ?? null; }
  hasAttribute(name) { return name in this.attrs; }
  setAttribute(name, value) { this.attrs[name] = value; }
  removeAttribute(name) { delete this.attrs[name]; }
  matches(selector, scope = this) { return selector.split(', ').some((one) => { const steps = one.split(' '); return climbs(this, steps, steps.length - 1, scope); }); }
  closest(selector) { return this.matches(selector) ? this : this.parent && this.parent.closest(selector); }
  querySelectorAll(selector) { return this.every.filter((el) => el.matches(selector, this)); }
  querySelector(selector) { return this.querySelectorAll(selector)[0] ?? null; }
  contains(el) { return el === this || this.every.includes(el); }
  get offsetParent() { return shown(this) ? body : null; }
  getBoundingClientRect() { return box(this); }
  focus() { if (shown(this)) { active = this; fire('focusin', { target: this }); } }
  blur() { active = null; }
  addEventListener(type, listener) { (this.listens = this.listens || {})[type] = listener; }
  dispatchEvent(event) { fire(event.type, Object.assign(event, { target: this })); }
  click() { if (fire('click', { target: this, detail: 0 })) presses(this); }
}
const EMPTY = ['input', 'br', 'path', 'circle', 'rect', 'line'];
const read = (html) => {
  const root = new Element('root'); let at = root;
  for (const [, close, tag, attrs, text] of html.matchAll(/<(\/?)([\w]+)((?:\s+[\w-]+(?:="[^"]*")?)*)\s*\/?>|([^<]+)/g)) {
    if (text !== undefined) at.put(new Text(plain(text)));
    else if (close) at = at.parent;
    else {
      const el = new Element(tag, Object.fromEntries(Array.from(attrs.matchAll(/([\w-]+)(?:="([^"]*)")?/g)).map(([, name, value]) => [name, plain(value || '')])));
      at.put(el);
      if (!EMPTY.includes(tag)) at = el;
    }
  }
  return root;
};
const morph = (old, now) => {
  old.attrs = { ...now.attrs };
  now.nodes.forEach((node, n) => {
    const was = old.nodes[n];
    if (was instanceof Element && node instanceof Element && was.tag === node.tag) morph(was, node);
    else if (was instanceof Text && node instanceof Text) was.text = node.text;
    else { if (node instanceof Element) node.parent = old; old.nodes[n] = node; }
  });
  old.nodes.length = Math.max(now.nodes.length, old.nodes.findLastIndex((node) => node instanceof Element && /start-face|ia-icon-refresh/.test(node.className)) + 1);
};
const html = new Element('html', { lang: 'nl' }), body = new Element('body');
html.put(body);
const work = () => body.querySelector('#review-work');
// what is seen: not the start page while a case is open or a closed one stands in its place until its answer is read, not the rows of
// another view, not an answer that was put away
const away = () => Boolean(body.querySelector('#review-case')) || (Boolean(body.querySelector('#review-none[hidden]')) && work().dataset.iaRead !== '1');
const shown = (el) => {
  if (!html.contains(el) || el === body || el.closest('[data-put]')) return false;
  if (el.closest('#review-none') && away()) return false;
  const row = el.closest('[data-view]'), view = work().dataset.iaOverview || 'closed';
  return !row || view === 'all' || row.dataset.view === view;
};
const box = (el) => {
  for (const [rows, top, high, left, right] of [['label', 126, 46, 84, 336], ['tbody tr', 260, 37, 366, 1336]]) {
    const n = body.querySelectorAll(rows).filter(shown).indexOf(el);
    if (n >= 0) return { top: top + n * high, bottom: top + (n + 1) * high, left, right };
  }
  const view = body.querySelectorAll('[data-ia-view]').filter(shown).indexOf(el);            // the views stand beside each other
  if (view >= 0) return { top: 198, bottom: 228, left: 510 + view * 150, right: 510 + (view + 1) * 150 };
  return { top: 0, bottom: 0, left: 0, right: 0 };
};
const fire = (type, event) => {
  let stopped = false;
  Object.assign(event, { preventDefault() {}, stopImmediatePropagation() { stopped = true; } });
  const within = [];
  for (let up = event.target; up; up = up.parent) if (up.listens && up.listens[type]) within.push(up.listens[type]);
  for (const heardBy of [heard.capture[type], within, heard.bubble[type]]) for (const listener of heardBy || []) { listener(event); if (stopped) return false; }
  return true;
};
const presses = (el) => {                                      // what an unstopped press does: a row of the list is chosen, a button is named
  const row = el.closest('label'), press = row ? row.querySelector('input') : el;
  if (row) { body.querySelectorAll('input').forEach((one) => one.removeAttribute('checked')); press.setAttribute('checked', ''); fire('change', { target: press }); }
  said.push(press.attrs.value || press.attrs.id || [press.dataset.act, press.closest('[data-case]')?.dataset.case].filter(Boolean).join(' ') || press.dataset.iaView || press.textContent);
};
const document = { documentElement: html, createElement: (tag) => new Element(tag), querySelectorAll: (selector) => html.querySelectorAll(selector),
  querySelector: (selector) => html.querySelector(selector), getElementById: (id) => html.querySelector('#' + id),
  addEventListener: (type, listener, capture) => { const by = heard[capture ? 'capture' : 'bubble']; (by[type] = by[type] || []).push(listener); },
  get activeElement() { return active && shown(active) ? active : body; } };
const at = (name) => {                                         // the middle of a row, by the case or the view it stands for
  const row = body.querySelectorAll('label, tbody tr, [data-ia-view]').filter(shown).find((el) => (el.matches('label') ? 'list ' + el.querySelector('input').value : el.dataset.case || el.dataset.iaView) === name);
  const { top, bottom, left, right } = box(row);
  return { clientX: (left + right) / 2, clientY: (top + bottom) / 2 };
};
const under = ({ clientX, clientY }, act) => {
  const row = body.querySelectorAll('label, tbody tr, [data-ia-view]').filter(shown).find((el) => { const one = box(el); return clientX >= one.left && clientX < one.right && clientY >= one.top && clientY < one.bottom; });
  return (act && row && row.querySelector('[data-act="' + act + '"]')) || row || body;
};
const settle = () => {                                         // what the page watches
  const seen = [work(), body.querySelector('#review-none')].filter(Boolean).map((target) => ({ target }));
  watched.forEach(({ call }) => call(seen));
};
const context = { CustomEvent: class { constructor(type, more) { Object.assign(this, { type, ...more }); } }, document, answers, performance: { now: () => clock }, setTimeout: () => 0, Element, Node: { TEXT_NODE: 3 }, HTMLInputElement: Element,
  MutationObserver: class { constructor(call) { this.call = call; } takeRecords() { return []; } observe(target, { attributeFilter = [] }) { if (target !== html) watched.push({ call: this.call, names: attributeFilter }); } },
  getComputedStyle: (el) => ({ display: el.attrs.id === 'review-none' && away() ? 'none' : 'flex' }),
  at, wait: (time) => { clock += time; }, say: (value) => answers.push(value), find: (selector) => html.querySelector(selector), all: (selector) => html.querySelectorAll(selector),
  down: (spot, act) => fire('pointerdown', { target: under(spot, act), ...spot }),
  up: (spot, act) => { const target = under(spot, act); if (fire('click', { target, detail: 1, ...spot })) presses(target); settle(); },
  press: (selector, detail = 1) => { const target = html.querySelector(selector); fire('pointerdown', { target }); if (fire('click', { target, detail, clientX: 0, clientY: 0 })) presses(target); settle(); },
  enter: (selector, repeat = false) => { const target = html.querySelector(selector); fire('keydown', { target, repeat }); if (fire('click', { target, detail: 0 })) presses(target); settle(); },
  draw: (n) => { morph(body, read(pages[n])); settle(); },
  fireKey: (selector, key) => { fire('keydown', { target: html.querySelector(selector), key, repeat: false }); settle(); },
  dropped: (selector, name) => { const target = html.querySelector(selector); target.removeAttribute(name); watched.filter(({ names }) => names.includes(name)).forEach(({ call }) => call([{ target }])); },
  on: () => { const el = document.activeElement, row = el.closest('tr, label, [data-case]'); return el === body ? '' : [el.dataset.act || el.dataset.iaGo || el.tag, el.attrs.value || row?.dataset.case || el.dataset.iaView].filter(Boolean).join(' '); },
  took: () => said.splice(0), sent: () => sent.splice(0), mark: (words) => { marked = words; } };
morph(body, read(pages[0]));
// the table and the question run a script of their own (START_JS), which sends a press to the server
html.querySelectorAll('#review-start-table, #review-start-answer').forEach((element) => new Function('element', 'trigger', own)(element, (event, data) => sent.push([event, data])));
vm.createContext(context);
vm.runInContext('(() => {' + script + ';' + asked + '})()', context);
process.stdout.write(JSON.stringify(answers));
"""


def page_html(rows: Sequence[tuple[str, str]] = (), lines: Sequence[start_page.Row] = (), *, answer: str = "", chosen: str = "", opened: bool = False,
              closed: str = "", groups: str = "", away: bool = False, tab: bool = True) -> str:
    """The tab as the browser holds it, with its name in the bar, which says whether the tab is open: the list with a label of each row,
    the start page of `lines` with the answer of a check, the case that is chosen or open, and the answer of a close in the panel; `away`
    when the closed case stands in the place of the start page until its answer is read."""
    labels = "".join(f'<label class="{"selected" if case_id == chosen else ""}"><input type="radio" value="{case_id}"{" checked" if case_id == chosen else ""}>'
                     f'<span>{escape(label)}</span></label>' for case_id, label in rows)
    cases, case = [row.of for row in lines], '<div id="review-case"></div>' if opened else ""
    return (f'<div class="page-tabs"><div class="tab-wrapper"><button data-tab-id="beoordelen" aria-selected="{"true" if tab else "false"}">Beoordelen</button></div></div>'
            f'<div id="review-work" class="ia-view"><div id="review-cases"><div id="review-cases-head">'
            f'<div id="review-list-title">{start_page.title_html()}</div><button>Lijst vernieuwen</button></div>'
            f'<div id="review-overview">{start_page.overview_html()}</div>'
            f'<fieldset id="review-case-list" class="ia-scroll ia-groups-{groups or "r" * len(rows)} ia-lang-nl"><div class="wrap">{labels}</div></fieldset></div>'
            f'<div id="review-none"{" hidden" if away else ""}>'
            f'<div id="review-start-answer">{answer}</div>'
            f'<div id="review-start-head">{start_page.head_html(cases, [], cases[0] if cases else None)}</div>'
            f'<div id="review-views">{start_page.views_html(cases, [])}</div>'
            f'<div id="review-start-table">{start_page.table_html(lines, "auto")}</div></div>{case}'
            f'<div id="review-panel"><div id="review-answer-text"><div class="prose">{closed and f"<p>{closed}</p>"}</div></div><button id="review-close"></button></div>'
            f'<button id="review-oldest"></button><button id="review-all-open"></button></div>')


def script_run(asked: str, *pages: str) -> list:
    """What the script of the view answers to `asked`, on the first of the pages; draw(n) brings the page of that number."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    done = subprocess.run([node, "-e", START_HARNESS], capture_output=True, encoding="utf-8", timeout=60,
                          input=json.dumps({"script": layout.LAYOUT_JS + view_start.JS, "own": view_start.START_JS, "pages": pages, "asked": asked}))
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def label(order: str, right: str = "prijs", supplier: str = "S06", name: str = "Inkooporder") -> tuple[str, str]:
    """A row of the list: the case of the order, "a" and its number, and its label."""
    return f"a{order}", start_page.list_label(f"{name} {order}", right, supplier, NOW)


# which case the start page or the list has in view: the row "Startpagina" is marked with an h, and the chosen view named
MARKED = "(find('[data-ia-home]').getAttribute('aria-current') ? 'h ' : '') + all('[data-ia-view]').filter((view) => view.getAttribute('aria-pressed') === 'true').map((view) => view.dataset.iaView).join()"


def cases(*orders: str, state: str = "review", **more) -> list[start_page.Row]:
    """Rows of the table for these orders, whose cases are "a" and the number."""
    return [start_page.Row(line(state, order)._replace(case_id=f"a{order}"), **more) for order in orders]


def test_the_script_draws_a_row_of_the_list_as_two_lines_of_two_parts():
    """The name of a row stands without its kind, as the heading over it says that; a kind with "onbekend" after it stays, and a name with
    marks stands as text. A failed case has its word in the colour of a problem."""
    rows = [label("250106", "3× prijs"), ("b", start_page.list_label("Inkooporder onbekend", "zelf bekijken", "S05", "?")),
            ("c", start_page.list_label("Document <b>1</b>.pdf", "koppelen", "Een foto of scan", NOW)), ("d", start_page.list_label("Purchase order 7", "price", "", NOW))]
    faces = ("say(all('.start-face').map((face) => face.querySelectorAll('.ia-item-a > span, .ia-item-b > span').map((part) => part.textContent)));"
             "say(all('.start-face').map((face) => face.className)); say(all('.start-face b').length);"
             "draw(1); say(all('.start-face').length); say(find('.start-face').textContent);")
    parts, classes, marks, number, first = script_run(faces, page_html(rows, groups="rflr"), page_html([label("250107"), *rows[1:]], groups="rflr"))
    assert parts == [["250106", "3× prijs", "S06", "12-11"], ["Inkooporder onbekend", "zelf bekijken", "S05", "?"],
                     ["<b>1</b>.pdf", "koppelen", "Een foto of scan", "12-11"], ["7", "price", "", "12-11"]]
    assert classes == ["start-face", "start-face tone-problem", "start-face", "start-face"] and marks == 0
    assert number == 4 and first == "250107prijsS0612-11"                         # drawn again in place, with one face for each row


def test_the_view_that_the_buyer_chose_stays_until_he_chooses_another_or_its_last_case_goes():
    """The timer never changes the view. "Nog bezig" goes with its last case, and the page then shows the first view."""
    busy = page_html(lines=[*cases("250101", state="closed_itself"), *cases("250120", state="waiting_po")])
    idle = page_html(lines=cases("250101", "250120", state="closed_itself"))
    state = f"say([find('#review-work').dataset.iaOverview || 'closed', {MARKED}]);"
    assert script_run(f"{state} press('[data-ia-view=\"busy\"]'); {state} draw(1); {state} draw(2); {state}", busy, busy, idle) == [
        ["closed", "h closed"], ["busy", "h busy"], ["busy", "h busy"], ["closed", "h closed"]]
    # the rows of a view that he chose himself take a press at once, also where another row stood
    rows = page_html([label("250106")], [*cases("250106"), *cases("250101", state="closed_itself", again=True)])
    assert script_run("press('[data-ia-view=\"all\"]'); took(); down(at('a250106'), 'open'); up(at('a250106'), 'open'); say(took());", rows) == [
        ["a250106", "open a250106"]]


TO_START = {"home": ("press('[data-ia-home]');", "Startpagina"), "bar": ("press('[data-tab-id=\"beoordelen\"]');", "Beoordelen"),
            "key": ("enter('[data-tab-id=\"beoordelen\"]');", "Beoordelen")}


@pytest.mark.parametrize("way", TO_START)
def test_the_start_page_row_and_beoordelen_in_the_bar_leave_the_open_case_and_read_away_the_answer_of_a_close(way):
    """While a case is open or chosen the press goes to today's way back; an answer that stands is marked as read, which the panel
    follows. "Startpagina" is marked at once, and not while a case is open or a closed one stands in the place of the start page: only
    what is on the screen has a mark. The view that the buyer chose before stays."""
    (press, name), lines, rows = TO_START[way], cases("250106", "250107"), [label("250106"), label("250107")]
    state = f"say([took().map((one) => one.replace(/(Startpagina|Beoordelen).*/, '$1')), find('#review-work').dataset.iaRead || '', {MARKED}]);"
    opened, left = page_html(rows, lines, chosen="a250106", opened=True), page_html(rows, lines)
    assert script_run(f"press('[data-ia-view=\"all\"]'); took(); {state} draw(1); {state} {press} {state} draw(0); {state}", left, opened) == [
        [[], "", "h all"], [[], "", "all"], [["review-all-open", name], "", "h all"], [[], "", "h all"]]
    assert script_run(f"{press} took(); find('input[value=\"a250107\"]').click(); {state}", opened) == [[["a250107"], "", "closed"]]
    stands = page_html(rows, lines, closed="De zaak is afgesloten.", away=True)
    assert script_run(f"{state} {press} {state} dropped('#review-work', 'data-ia-read'); {state} {press} draw(0); {state}", stands) == [
        [[], "", "closed"], [[name], "1", "h closed"], [[], "", "closed"], [[name], "", "closed"]]       # the mark of "read" goes with the next answer


def test_a_press_on_a_view_reads_away_the_answer_above_the_start_page():
    """The answer of a document that was placed or noted stands above the start page until the buyer goes on."""
    lines, rows = cases("250106"), [label("250106")]
    state = f"say([find('#review-work').dataset.iaRead || '', {MARKED}]);"
    assert script_run(f"{state} press('[data-ia-view=\"all\"]'); {state} draw(1); {state}", page_html(rows, lines, closed="Genoteerd."), page_html(rows, lines)) == [
        ["", "h closed"], ["1", "h all"], ["", "h all"]]


def test_the_bar_leaves_a_case_only_by_a_press_on_the_tab_that_is_open():
    """The press that opens the tab again leads to the case that was open in it, as today; so do the second click of a double click on it and
    a key that is held down, which both come when the tab is open already. The arrow keys only move the focus in the bar, and with the
    start page in view the press changes nothing: not the row of the table that the buyer had come to either."""
    lines, rows, tab = cases("250106"), [label("250106")], '[data-tab-id="beoordelen"]'
    opened, elsewhere = (page_html(rows, lines, chosen="a250106", opened=True, tab=there) for there in (True, False))
    back = "say(took().includes('review-all-open'));"
    assert script_run(f"press('{tab}'); {back} draw(1); press('{tab}', 2); {back} enter('{tab}', true); {back} press('{tab}'); {back}", elsewhere, opened) == [
        False, False, False, True]
    assert script_run(f"find('{tab}').focus(); fireKey('{tab}', 'ArrowDown'); fireKey('{tab}', 'ArrowUp'); {back}", opened) == [False]
    assert script_run(f"find('.start-scroll').scrollTop = 90; press('{tab}'); {back} say(find('.start-scroll').scrollTop);", page_html(rows, lines)) == [False, 90]


def test_a_name_that_a_row_of_the_list_can_cut_has_a_title():
    """The name of the supplier, or of a document in the first line, takes one line. A short one needs no title, which a screen would
    show over the rows for nothing."""
    long = "Hydraulische Systemen & Pneumatiek B.V."
    rows = [label("250106", supplier=long), label("250107", supplier="Kramp Groep"), ("d", start_page.list_label(f"Document {long}.pdf", "koppelen", "Een foto", NOW))]
    titles = "say(all('.start-face').map((face) => face.querySelectorAll('span').map((part) => part.getAttribute('title')).filter(Boolean)));"
    assert script_run(f"{titles} draw(1); {titles}", page_html(rows), page_html(rows[1:])) == [[[long], [], [f"{long}.pdf"]], [[], [f"{long}.pdf"]]]


def test_the_script_begins_on_a_page_that_is_still_being_built():
    """The page library puts the parts of the tab into the page one after the other: the script draws what is there and goes on when the
    rest follows, as a script that stops at its first drawing would leave the list without its faces and the start page without a view."""
    whole = page_html([label("250106")], cases("250106"))
    bare, listed = '<div id="review-work" class="ia-view"></div>', re.sub(r'<div id="review-none">.*?(?=<div id="review-panel">)', "", whole)
    assert 'id="review-none"' not in listed and "data-ia-home" in listed
    asked = "const state = () => say([all('.start-face').length, find('[data-ia-home][aria-current]') !== null, find('[data-ia-view]') !== null]); state(); draw(1); state(); draw(2); state();"
    assert script_run(asked, bare, listed, whole) == [[0, False, False], [1, False, False], [1, True, True]]


def test_the_buttons_of_the_start_page_press_the_controls_of_today():
    """The oldest case is opened as today, a row of the table through its row in the list, and a case that the list on the screen does not
    hold by asking the page for it. The focus follows the case into the list, where the button it stood on is gone."""
    rows, lines = [label("250106"), label("250107")], cases("250106", "250107", "250109")
    opened = page_html(rows, lines, chosen="a250107", opened=True)
    asked = ("press('[data-act=\"oldest\"]'); say(took()); press('[data-ia-view=\"all\"]'); took();"
             "down(at('a250109'), 'open'); up(at('a250109'), 'open'); say(took().concat(sent()));"
             "find('[data-case=\"a250107\"]').querySelector('[data-act=\"open\"]').focus(); say(on());"
             "find('[data-case=\"a250107\"]').querySelector('[data-act=\"open\"]').click(); say(took()); draw(1); say(on());")
    oldest, gone, before, listed, after = script_run(asked, page_html(rows, lines), opened)
    assert oldest == ["review-oldest", "oldest"] and gone == ["open a250109", ["select", {"case": "a250109", "open": False}]]
    assert before == "open a250107" and listed == ["a250107", "open a250107"] and after == "input a250107"


def test_a_press_that_opens_nothing_asks_the_page_for_its_case():
    """The page refuses a row of the list that its own, newer list does not hold any more, without a word: the list then comes again
    without that row, sometimes after an answer from before that still has it, and the script asks the page what became of the case,
    once, and says whether another case is open. A case that opened, one that leaves the list long after the press, and one that leaves it
    after the buyer pressed something else, such as "Zaak afsluiten" on that very case, ask nothing."""
    rows, lines = [label("250106"), label("250107")], cases("250106", "250107")
    whole, shorter = page_html(rows, lines), page_html(rows[:1], lines)
    opened = page_html(rows, lines, chosen="a250107", opened=True)
    for press in ("find('input[value=\"a250107\"]').click();", "find('[data-case=\"a250107\"]').querySelector('[data-act=\"open\"]').click();"):
        for between, asks in (("", 1), ("draw(0); wait(3000);", 1), ("draw(0); wait(10001);", 0), ("draw(2); draw(0);", 0)):
            first, more = script_run(f"press('[data-ia-view=\"all\"]'); {press} {between} draw(1); say(sent()); draw(0); draw(1); say(sent());",
                                     whole, shorter, opened)
            assert (first, more) == ([["select", {"case": "a250107", "open": False}]] * asks, []), (press, between)
    beside, alone = (page_html(kept, lines, chosen="a250106", opened=True) for kept in (rows, rows[:1]))
    for between, asks in (("", 1), ("press('#review-cases-head > button');", 1), ("press('#review-close');", 0),
                          ("press('[data-ia-view=\"supplier\"]');", 0), ("wait(10001);", 0)):
        first, more = script_run(f"find('input[value=\"a250107\"]').click(); {between} draw(1); say(sent()); draw(0); draw(1); say(sent());", beside, alone)
        assert (first, more) == ([["select", {"case": "a250107", "open": True}]] * asks, []), between


def test_a_check_once_more_goes_to_the_server_with_the_case_of_its_row_or_of_its_question():
    """The script of the table and of the question (START_JS) sends the button that was pressed and the case it stands for; "Annuleren",
    another button of a row and a press on the row itself send nothing."""
    rows, lines = [label("250106")], cases("250107", "250108", state="closed_itself", again=True)
    question = start_page.again_html(5, "a250108", "250108")
    presses = ("find('[data-case=\"a250107\"]').querySelector('[data-act=\"again\"]').click(); say(sent());"
               "down(at('a250107')); up(at('a250107')); say(sent()); draw(1);"
               "for (const act of ['again-yes', 'again-no']) { find('#review-start-answer [data-act=\"' + act + '\"]').click(); say(sent()); }")
    assert script_run(presses, page_html(rows, lines), page_html(rows, lines, answer=question)) == [
        [["click", {"act": "again", "case": "a250107"}]], [], [["click", {"act": "again-yes", "case": "a250108"}]], []]


def test_a_press_on_a_row_that_opens_its_file_goes_to_the_server_once():
    """The number and every other place of the row send the case; the presses at its end do their own work alone, and a row of a case that
    the buyer decides sends nothing."""
    lines = [*cases("250107", state="closed_itself", again=True, enter=True, file=True), *cases("250106", file=True)]
    asked = ("press('[data-ia-view=\"all\"]'); down(at('a250107')); up(at('a250107')); say(sent()); enter('[data-case=\"a250107\"] [data-act=\"file\"]'); say(sent());"
             "for (const one of ['[data-act=\"again\"]', '[data-ia-go=\"invoeren\"]']) { find('[data-case=\"a250107\"]').querySelector(one).click(); say(sent()); }"
             "down(at('a250106')); up(at('a250106')); say(sent());")
    file = ["submit", {"case": "a250107"}]
    assert script_run(asked, page_html([label("250106")], lines)) == [[file], [file], [["click", {"act": "again", "case": "a250107"}]], [], []]
    # words that the buyer marks in the row to copy them open nothing; with the keyboard the number opens its file all the same
    marking = "mark('Prijs, regel 1'); down(at('a250107')); up(at('a250107')); say(sent()); enter('[data-case=\"a250107\"] [data-act=\"file\"]'); say(sent());"
    assert script_run(marking, page_html([], lines)) == [[], [file]]


def test_the_way_back_from_a_case_file_leads_to_the_start_page_also_when_a_case_was_opened_meanwhile():
    """The case that is open is left as with the row "Startpagina" of the list; with the start page in view nothing is pressed."""
    rows, lines = [label("250106")], cases("250107", state="closed_itself", file=True)
    back = '<button class="ia-back" data-ia-go="beoordelen">Startpagina</button>'
    asked = "press('.ia-back'); say(took());"
    assert script_run(asked, page_html(rows, lines, chosen="a250106", opened=True) + back) == [["review-all-open", "Startpagina"]]
    assert script_run(asked, page_html(rows, lines) + back) == [["Startpagina"]]


def test_the_way_back_from_a_case_file_gives_the_keyboard_to_its_case():
    """The way back on "Overzicht" opens this tab (data-ia-go); the case it came from has the focus then, and another way back leaves it."""
    lines = cases("250107", "250108", state="closed_itself", file=True)
    whole = page_html([], lines) + '<button class="ia-back" data-ia-go="beoordelen">Startpagina</button><button class="ia-back" data-act="overview-back"></button>'
    asked = ("press('[data-case=\"a250108\"] [data-act=\"file\"]'); find('#review-close').focus(); press('.ia-back[data-act]'); say(on());"
             "press('.ia-back[data-ia-go]'); say(on());")
    assert script_run(asked, whole)[1] == "file a250108" and "file" not in script_run(asked, whole)[0]


@pytest.mark.parametrize("place, act", [("list a{}", ""), ("a{}", "open")])
def test_a_press_lands_on_the_row_the_buyer_saw_or_on_none(place, act):
    """The timer draws the list and the table again in place, so a row can become another case between the look and the press. A press
    whose row changed while the button was down, or a moment before it, opens nothing; the next one opens the row that stands there.
    The first drawing of the page, and a press by the keyboard, are never refused."""
    before = page_html([label("250106"), label("250107")], cases("250106", "250107"))
    after = page_html([label("250107"), label("250109")], cases("250107", "250109"))
    second = f"at('{place.format('250107')}')"
    asked = (f"press('[data-ia-view=\"all\"]'); took(); const one = {second}; down(one, '{act}'); up(one, '{act}'); say(took());"
             f"down(one, '{act}'); draw(1); wait(5000); up(one, '{act}'); say(took());"           # it became 250109 while the button was down
             f"draw(0); wait(5000); draw(1); down(one, '{act}'); up(one, '{act}'); say(took());"           # and just before the press
             f"wait(399); down(one, '{act}'); up(one, '{act}'); say(took()); wait(1); down(one, '{act}'); up(one, '{act}'); say(took());"
             f"say({second}.clientY === one.clientY);")
    first_press, *refused, later, same_place = script_run(asked, before, after)
    assert first_press[0] == "a250107" and refused == [[], [], []] and later[0] == "a250109" and same_place is False


def test_the_focus_goes_along_with_its_case_and_leaves_one_that_is_gone():
    """A list drawn again in place puts another case under the focus: Enter would then open or check the wrong one."""
    before = page_html([label("250106"), label("250107"), label("250109")], cases("250106", "250107", "250109", again=True))
    after = page_html([label("250107"), label("250109")], cases("250107", "250109", again=True))
    last = page_html([label("250109")], cases("250109", again=True))
    for row, name in (("find('input[value=\"a250107\"]')", "input a250107"),
                      ("find('[data-case=\"a250107\"]').querySelector('[data-act=\"again\"]')", "again a250107")):
        asked = f"press('[data-ia-view=\"all\"]'); {row}.focus(); say(on()); draw(1); say(on()); draw(2); say(on());"
        assert script_run(asked, before, after, last) == [name, name, ""], name
    for moved, name in (("find('[data-act=\"oldest\"]').focus();", "oldest"), ("document.activeElement.blur();", "")):       # by the buyer himself
        assert script_run(f"find('input[value=\"a250107\"]').focus(); {moved} draw(1); say(on());", before, after) == [name]


def test_the_question_before_a_check_takes_the_focus_and_gives_it_back():
    """A new question stands with the focus on "Annuleren"; that button puts it away in the browser and gives the focus back to the row.
    The next answer shows again, also the same one, and a new case makes the page read the list again. Opening a case puts it away."""
    lines, rows = cases("250101", state="closed_itself", again=True), [label("250106")]
    shown = "say([on(), find('#review-start-answer').hasAttribute('data-put'), took()]);"
    question = start_page.again_html(1, "a250101", "250101")
    done = start_page.answer_html(3, "done", "review_recheck_started", "a9", number="250101")
    asked = (f"find('[data-act=\"again\"]').focus(); draw(1); {shown} press('[data-act=\"again-no\"]'); {shown}"
             f"draw(1); {shown} draw(2); {shown} draw(3); {shown} draw(3); {shown} draw(4); {shown}")
    assert script_run(asked, page_html(rows, lines), page_html(rows, lines, answer=question),
                      page_html(rows, lines, answer=start_page.again_html(2, "a250101", "250101")), page_html(rows, lines, answer=done),
                      page_html(rows, lines, answer=done, chosen="a250106", opened=True)) == [
        ["again-no a250101", False, []], ["again a250101", True, ["again-no a250101"]], ["again a250101", True, []],
        ["again-no a250101", False, []], ["again a250101", False, ["Lijst vernieuwen"]], ["again a250101", False, []], ["", True, []]]


def test_the_titles_are_in_the_language_of_the_page():
    lines = cases("250101", state="closed_itself", again=True)
    asked = ("const titles = () => say([find('#review-cases-head > button').getAttribute('title'), find('[data-act=\"again\"]').getAttribute('title')]);"
             "titles(); document.documentElement.setAttribute('lang', 'en'); document.documentElement.lang = 'en'; draw(1); titles(); say(all('#review-cases-head > button .ia-icon').length);")
    page = page_html([label("250106")], lines)
    assert script_run(asked, page, page.replace("Lijst vernieuwen", "Refresh the list")) == [
        ["Lijst vernieuwen", "Opnieuw controleren"], ["Refresh the list", "Check again"], 1]


def test_an_assistant_that_makes_no_passes_has_one_word_in_each_language():
    """The foot of the bar, the list of the settings, the notice of the start page and the verdict of "Stand van de assistent" say the
    same of it: "Staat stil", and "Stopped", where the last two said "stands still"."""
    keys = ("bar_state:stopped", "start_stopped", "assistant_verdict:no_pass", "assistant_verdict:no_pass_ever")
    assert all("staat stil" in STRINGS["nl"][key].lower() and "stopped" in STRINGS["en"][key].lower() for key in keys)
