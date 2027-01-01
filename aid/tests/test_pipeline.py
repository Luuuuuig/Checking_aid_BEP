"""Tests of the pipeline (aid/pipeline.py), with its messages and the end of their wait (and the batch's call of it), and of the upload
source (aid/sources/upload.py), on the made-up set."""
import csv
import hashlib
import io
import json
import os
from datetime import datetime, timedelta
from decimal import Decimal
from email import message_from_bytes, policy
from pathlib import Path

import pytest

from aid import demo, pipeline, versioning
from aid.basis_practice.generate import load_specs as load_practice_specs
from aid.basis_practice.generate import perfect_reading
from aid.batch import main as batch_main
from aid.case import load_case, open_case, sha256_file
from aid.connections.microsoft import MicrosoftAccount
from aid.connections.secrets import SecretStore
from aid.decider import PROMPT as DECISION_PROMPT
from aid.decider import LlmDecider
from aid.execution.by_hand import MARKS_FILE, changes, mark, open_changes, reconcile, reopen
from aid.execution.ops import WriteOp
from aid.execution.writer import (PREPARED_FILE, PreparedWriter, RetryingWriter, UnknownWrite, UnverifiedWrite, WriteLog, WriteLogEntry, WriterError,
                                  outcome_not_known, undo_entry)
from aid.madeup.generate import BOLD, GAP, TABLE_NL_COLUMNS, MadeUpSpec, Row, Text, export_csv, generate, pdf_bytes, po_pages
from aid.messaging import FileMailer, HandOverUnconfirmed, MailerError, OwnOnly, SentRecord, file_reply, pending_asks, record_sent
from aid.pipeline import (DISPOSITION_COLUMNS, GUESSED_PO, UNREAD_LIST, CaseResult, ReviewItem, end_empty_waits, escalate_pending, file_answer,
                          supplier_address,
                          read_with_parser, record_dispositions, run_case)
from aid.po_store import PoStore, PoVersion
from aid.readers import exploration
from aid.readers.copilot_client import CopilotClient, CopilotError
from aid.readers.llm_client import LlmResponse, ReaderError, RecordedClient
from aid.readers.pdf_text import extract_lines
from aid.readers.supplier_llm import read_missing_lines, read_supplier_document, reading_request
from aid.readers.supplier_parser import load_templates
from aid.routing import Action, MessageSpec
from aid.runner import COULD_NOT_READ, llm_reader
from aid.schema import BasisDoubt, DocValue, SourceRef
from aid.settings import Settings
from aid.sources.upload import open_upload_case
from aid.tests import made_up_batch
from aid.tests.conftest import REPO_ROOT, SETTINGS, deps, one_question_each, read_csv
from aid.tests.fakes import CLIENT_ID, TENANT_ID, USERNAME, FakeApp, FakeDecider, FakeResponse, copilot_session
from aid.tests.helpers import ANDERS_LAYOUT, ANDERS_PO, EXPORT_COLUMNS, confirmation_again, filed_on, given_on, newer_po
from aid.tests.test_incomplete_reading import StandIn, outcome, whole
from aid.tests.test_proven_amounts import engine_said, replayed_ocr          # noqa: F401  (fixtures of the tests of Task 14)
from aid.tryout import cart_html
from aid.tryout import confirmation_pdf as tryout_pdf
from aid.tryout_mark import CART_HEADING


def test_no_difference_closes(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out); c = open_upload_case(d.settings.cases_root, [madeup_out / "MU01_conf.pdf"], "250101", "confirmation", d.clock())
    r = run_case(c, d)
    assert r.status == "closed" and {e.op.kind for e in r.write_entries} == {"attach_document", "set_status"}
    assert (c.root / "audit.json").exists() and (c.root / "steps" / "05_compare.json").exists()
    rows = read_csv(record_dispositions(c, r)); assert rows[0]["decision"].startswith("prepared (R01)")

def test_price_above_threshold_goes_to_review(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out); c = open_upload_case(d.settings.cases_root, [madeup_out / "MU07_conf.pdf"], "250107", "confirmation", d.clock())
    r = run_case(c, d); assert r.status == "review" and r.review_items[0].field == "price" and r.write_entries == []

def test_failure_is_recorded(tmp_path, madeup_out):
    def boom(p, k): raise ReaderError("boom")
    d = deps(tmp_path, madeup_out).model_copy(update={"reader": boom})
    c = open_upload_case(d.settings.cases_root, [madeup_out / "MU01_conf.pdf"], "250101", "confirmation", d.clock())
    r = run_case(c, d); assert r.status == "failed" and "boom" in r.error and json.loads((c.root / "audit.json").read_text())["errors"]


# The tests below cover what the rulings of the task and its review add to the three above.

NOW = datetime(2026, 11, 12, 9, 0)                   # the clock of deps()
LATER = NOW + timedelta(minutes=1)                   # for a second case of one PO, which needs a case id of its own
RECORDED = REPO_ROOT / "aid" / "tests" / "fixtures" / "recorded"
STEP_FILES = ["01_po_versions.json", "02_read_document.json", "03_version.json", "04_match.json", "05_compare.json", "06_route.json",
              "07_execute.json", "08_result.json"]


def run(d, madeup_out, case: str, po_number: str, kind="confirmation", document: str | None = None, now: datetime = NOW):
    """Open the made-up case `case` as an upload of its confirmation (or of `document`) and run it; returns the case and its result."""
    c = open_upload_case(d.settings.cases_root, [madeup_out / (document or f"{case}_conf.pdf")], po_number, kind, now)
    return c, run_case(c, d)


def audit(c) -> dict:
    return json.loads((c.root / "audit.json").read_text(encoding="utf-8"))


def recorded_reader(path, kind):
    """The LLM reader over the synthetic recorded answers: no model is called."""
    return read_supplier_document(path, RecordedClient(RECORDED), kind)


def with_settings(d, **changes):
    return d.model_copy(update={"settings": d.settings.model_copy(update=changes)})


def unquoted(path, kind):
    """The parser's reading without the version the document quotes and without the item codes of its lines: on MU03, whose date is
    that of neither version, nothing but the decider can then settle the version."""
    doc = read_with_parser(path, kind)
    return doc.model_copy(update={"version_hint": DocValue(), "lines": [line.model_copy(update={"item_code": DocValue()}) for line in doc.lines]})


class FailingAt:
    """Prepares each change as PreparedWriter does, and raises WriterError at the n-th change, which it does not resolve."""
    name = "failing"

    def __init__(self, out_dir, n: int):
        self.prepared, self.n, self.calls = PreparedWriter(out_dir), n, 0

    def apply(self, op, case_id, rule_id, evidence, now):
        self.calls += 1
        if self.calls == self.n:
            raise WriterError("the ERP refused the change")
        return self.prepared.apply(op, case_id, rule_id, evidence, now)


class Refusing:
    """A write route that refuses every change of one kind, however often it is tried, and makes every other change it is given."""
    name = "route"

    def __init__(self, kind: str):
        self.kind, self.given = kind, []

    def apply(self, op, case_id, rule_id, evidence, now):
        self.given.append(op.kind)
        if op.kind == self.kind:
            raise WriterError("503 service unavailable")
        return WriteLogEntry(entry_id=f"{rule_id}-{op.kind}", case_id=case_id, op=op, status="done", previous=op.old_value, new=op.new_value,
                             rule_id=rule_id, evidence=evidence, timestamp=now.isoformat())


class Unchecked:
    """A write route into a system that accepts every change and cannot check the changes of one kind, however often it is tried:
    for those it raises UnverifiedWrite with the entry of the attempt, made, whose previous is the value it read before the write
    (`read`); with answered False it gets no answer to the write of that kind at all, and raises UnknownWrite with the entry. It
    makes every other change it is given."""
    name = "route"

    def __init__(self, kind: str, read: str, answered: bool = True):
        self.kind, self.read, self.given, self.answered = kind, read, [], answered

    def apply(self, op, case_id, rule_id, evidence, now):
        self.given.append(op.kind)
        entry = WriteLogEntry(entry_id=f"{rule_id}-{op.kind}-{len(self.given)}", case_id=case_id, op=op, status="done", previous=op.old_value,
                              new=op.new_value, rule_id=rule_id, evidence=evidence, timestamp=now.isoformat())
        if op.kind != self.kind:
            return entry
        failed = "the check after the write failed" if self.answered else "no answer to the write"
        raise (UnverifiedWrite if self.answered else UnknownWrite)(failed, entry.model_copy(update={"previous": self.read, "error": failed}))


class Executing:
    """Makes each change (status "done"), as a writer to the ERP does; or returns the statuses given, one per change in turn, with
    `error` on an entry that is not done. It changes nothing anywhere."""
    name = "executing"

    def __init__(self, *statuses: str, error: str | None = None):
        self.statuses, self.error = list(statuses), error

    def apply(self, op, case_id, rule_id, evidence, now):
        status = self.statuses.pop(0) if self.statuses else "done"
        return WriteLogEntry(entry_id=f"{rule_id}-{op.kind}", case_id=case_id, op=op, status=status, previous=op.old_value, new=op.new_value,
                             rule_id=rule_id, evidence=evidence, timestamp=now.isoformat(), error=None if status == "done" else self.error)


class ScriptedClient:
    """A model client that answers every request with the same text; it calls no model."""
    name = "scripted"

    def __init__(self, text: str):
        self.text, self.requests = text, []

    def complete(self, req):
        self.requests.append(req)
        return LlmResponse(text=self.text, model="scripted-model", input_tokens=50, output_tokens=8, seconds=0.25, request_id="r1")


# --- the status of a case ---

def test_a_correction_within_the_threshold_is_written_and_the_case_closes(tmp_path, madeup_out):
    """MU08: the price of line 1, within 2 percent and 25 euro, is written to the PO line and to the article (R04); then the document
    is attached and the status set (R01), last. Each entry is in the write log, with the flag's values and its id as evidence. The
    prepared writer is the writer when the aid has no write route, so its changes are done with: no review item."""
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU08", "250108")
    assert r.status == "closed" and r.error is None and [(a.rule_id, a.route) for a in r.actions] == [("R04", "AUTO"), ("R01", "AUTO")]
    assert [(e.op.kind, e.rule_id, e.status, e.previous, e.new) for e in r.write_entries] == [
        ("po_line_price", "R04", "prepared", "12.50", "12.70"), ("article_price", "R04", "prepared", None, "12.70"),
        ("attach_document", "R01", "prepared", None, None), ("set_status", "R01", "prepared", "Besteld", "Bevestigd")]
    assert WriteLog(c.root).entries() == r.write_entries and len(read_csv(tmp_path / "prepared_changes.csv")) == 4
    evidence = r.write_entries[0].evidence
    assert evidence["finding_ids"] == ["F1"] and evidence["findings"] == [r.findings.flags[0].model_dump(mode="json")]
    assert (evidence["findings"][0]["po_value"]["value"], evidence["findings"][0]["doc_value"]["value"]) == ("12.50", "12.70")
    assert r.write_entries[2].op.document == str(c.input_files[0]) and r.write_entries[2].evidence["finding_ids"] == []
    assert r.version.version == 1 and r.findings.version == 1 and r.supplier == "S08" and r.messages == [] and r.review_items == []
    assert sorted(path.name for path in (c.root / "steps").iterdir()) == STEP_FILES and c.read_step("result") == r.model_dump(mode="json")


MISSING_LINE = {"po_line_ids": "3", "doc_line_ids": "", "field": "line_presence", "po_value": "KM-1703", "doc_value": "", "kind": "line_missing",
                "line_id": "3", "item_code": "KM-1703", "description": "Afdichtingsset pomp", "po_unit": "st", "po_qty": "2"}


def test_a_question_waits_for_the_supplier(tmp_path, madeup_out):
    """MU17: the missing line is a question to the supplier (R07). Without a mailer it is recorded as not sent, and the case waits. Its item
    holds the strings of the routing and the facts that its sentence needs."""
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU17", "250117")
    assert r.status == "waiting" and r.write_entries == [] and r.review_items == []
    assert r.messages == [{"rule_id": "R07", "template": "line_missing_extra", "items": [MISSING_LINE],
                           "finding_ids": ["F1"], "status": "not sent (no mailer)", "timestamp": NOW.isoformat()}]
    assert audit(c)["messages"] == r.messages


def test_a_case_with_review_items_and_a_question_is_in_review(tmp_path, madeup_out):
    """MU12: the unit is asked (R06), and the price and the quantity, which cannot be compared across units, go to the buyer (R09).
    The question is recorded, and the case waits for the buyer: review. Each uncompared item is a review item with its field."""
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU12", "250112")
    assert r.status == "review" and [(m["rule_id"], m["status"]) for m in r.messages] == [("R06", "not sent (no mailer)")]
    assert [(i.item_id, i.finding_id, i.field, i.reason, i.po_value, i.doc_value) for i in r.review_items] == [
        ("RI1", "U1", "price", "unknown unit conversion", None, None), ("RI2", "U2", "quantity", "unknown unit conversion", None, None)]


def test_a_review_item_carries_the_values_of_its_flag(tmp_path, madeup_out):
    """MU07: the price above the threshold is one review item, with the field and the values of the flag and the reason of its action."""
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU07", "250107")
    flag = r.findings.flags[0]
    assert r.review_items == [ReviewItem(item_id="RI1", finding_id="F1", reason="price above threshold", field="price", po_value=flag.po_value,
                                         doc_value=flag.doc_value)]
    assert (flag.po_value.value, flag.doc_value.value) == ("12.50", "14.00")


def test_without_a_version_nothing_is_compared_and_the_case_goes_to_review(tmp_path, madeup_out):
    """A PO the store does not hold: no version, nothing matched or compared (no findings, which is not "no difference"), and one
    review item for the whole case."""
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU01", "999999")
    assert r.status == "review" and r.version.version is None and r.version.reason == "no stored version" and r.findings is None
    assert [(a.rule_id, a.route, a.reason) for a in r.actions] == [("R09", "REVIEW", "no version selected")]
    assert [(i.item_id, i.finding_id, i.field, i.reason) for i in r.review_items] == [("RI1", None, None, "no version selected")]
    assert c.read_step("match") == c.read_step("compare") == {"skipped": "no version selected"} and r.write_entries == []
    assert r.supplier == "S01" and r.digest_line == "PO 999999 (S01): ter beoordeling, geen schrijfacties"   # the name the document prints


# --- the writes ---

def test_after_a_change_prepared_because_the_route_failed_no_write_is_applied(tmp_path, madeup_out):
    """MU08 through RetryingWriter(a route that refuses the first change and would make the others, PreparedWriter). The first change
    is prepared by the fallback with the route's error and is a review item "prepared change: apply by hand" naming its entry (a
    failed call becomes a prepared change and a review item). No later operation goes to the writer: each is a review item "not
    applied", in order, without an entry; so the PO is not confirmed (no set_status) and the case is in review."""
    route = Refusing("po_line_price")
    c, r = run(deps(tmp_path, madeup_out, writer=RetryingWriter(route, PreparedWriter(tmp_path))), madeup_out, "MU08", "250108")
    [entry] = r.write_entries
    assert (entry.op.kind, entry.status, entry.error) == ("po_line_price", "prepared", "503 service unavailable")
    assert route.given == ["po_line_price", "po_line_price"] and WriteLog(c.root).entries() == [entry]          # two tries, then nothing
    assert [(i.item_id, i.finding_id, i.field, i.reason, i.entry_id) for i in r.review_items] == [
        ("RI1", "F1", "price", "prepared change: apply by hand", entry.entry_id),
        ("RI2", "F1", "price", "not applied: an earlier write failed (rule R04, article_price, article KM-0801)", None),
        ("RI3", None, None, "not applied: an earlier write failed (rule R01, attach_document)", None),
        ("RI4", None, None, "not applied: an earlier write failed (rule R01, set_status)", None)]
    assert r.status == "review" and r.review_items[0].doc_value == r.findings.flags[0].doc_value
    assert r.digest_line == "PO 250108 (S08): ter beoordeling, 1 voorbereide wijziging"


def test_the_writes_before_a_failed_one_stay_normal_writes(tmp_path, madeup_out):
    """The mirror case: the route makes the first change and refuses the second. The first stays a normal write (no review item,
    "Exact update executed"), the second is prepared and waits for the buyer, and the operations after it are not applied."""
    route = Refusing("article_price")
    c, r = run(deps(tmp_path, madeup_out, writer=RetryingWriter(route, PreparedWriter(tmp_path))), madeup_out, "MU08", "250108")
    assert [(e.op.kind, e.status) for e in r.write_entries] == [("po_line_price", "done"), ("article_price", "prepared")]
    assert route.given == ["po_line_price", "article_price", "article_price"]
    assert [(i.reason, i.entry_id) for i in r.review_items] == [
        ("prepared change: apply by hand", r.write_entries[1].entry_id),
        ("not applied: an earlier write failed (rule R01, attach_document)", None), ("not applied: an earlier write failed (rule R01, set_status)", None)]
    assert [row["decision"] for row in read_csv(record_dispositions(c, r))] == ["Exact update executed (R04)", "prepared (R04)"]
    assert r.status == "review" and r.digest_line == "PO 250108 (S08): ter beoordeling, 1 schrijfactie, 1 voorbereide wijziging"


def test_the_pipeline_stops_at_a_write_made_and_not_verified(tmp_path, madeup_out):
    """MU08 through RetryingWriter(a route whose system accepts the article price and cannot check it, PreparedWriter). The change
    is logged as made, with the price the route read as its previous value and the failed check as its error, and is a review item
    of its own, "write made, not verified: check in Exact", naming its entry. Nothing is prepared, and it counts as a write made in
    the digest line and the disposition log. The operations after it are not applied, as after a failed write, so the PO is not
    confirmed over a correction nobody checked; their items say that an earlier change waits for a look in Exact, since no write
    failed."""
    route = Unchecked("article_price", read="12.40")
    c, r = run(deps(tmp_path, madeup_out, writer=RetryingWriter(route, PreparedWriter(tmp_path))), madeup_out, "MU08", "250108")
    assert route.given == ["po_line_price", "article_price", "article_price"]                           # two tries, then nothing
    assert [(e.op.kind, e.status, e.previous, e.new, e.error) for e in r.write_entries] == [
        ("po_line_price", "done", "12.50", "12.70", None), ("article_price", "done", "12.40", "12.70", "the check after the write failed")]
    assert r.write_entries[1].entry_id == "R04-article_price-2"                                         # the first attempt the system accepted
    assert WriteLog(c.root).entries() == r.write_entries and not (tmp_path / "prepared_changes.csv").exists()
    assert [(i.item_id, i.finding_id, i.field, i.reason, i.entry_id) for i in r.review_items] == [
        ("RI1", "F1", "price", "write made, not verified: check in Exact", "R04-article_price-2"),
        ("RI2", None, None, "not applied: an earlier change waits for a look in Exact (rule R01, attach_document)", None),
        ("RI3", None, None, "not applied: an earlier change waits for a look in Exact (rule R01, set_status)", None)]
    assert r.status == "review" and r.digest_line == "PO 250108 (S08): ter beoordeling, 2 schrijfacties"
    assert [row["decision"] for row in read_csv(record_dispositions(c, r))] == ["Exact update executed (R04)", "Exact update executed (R04)"]
    assert [entry["error"] for entry in audit(c)["writes"]] == [None, "the check after the write failed"]


def test_the_pipeline_stops_at_a_write_whose_outcome_is_not_known(tmp_path, madeup_out):
    """MU08 through a route that gets no answer to the write of the line's price, on either attempt. Nobody knows whether the system
    made the change, so nothing is prepared: the entry is logged as made, with the price the route read and the note that its
    outcome is not known, and its review item has a reason of its own, which does not say "made". Everything else is as for a
    write made and not verified: the operations after it wait for the buyer's look in Exact."""
    route = Unchecked("po_line_price", read="12.60", answered=False)
    c, r = run(deps(tmp_path, madeup_out, writer=RetryingWriter(route, PreparedWriter(tmp_path))), madeup_out, "MU08", "250108")
    [entry] = r.write_entries
    assert route.given == ["po_line_price", "po_line_price"] and not (tmp_path / "prepared_changes.csv").exists()
    assert (entry.op.kind, entry.status, entry.previous, entry.new, entry.error) == ("po_line_price", "done", "12.60", "12.70", "no answer to the write")
    assert outcome_not_known(entry) and WriteLog(c.root).entries() == [entry]
    assert [(i.item_id, i.finding_id, i.reason, i.entry_id) for i in r.review_items] == [
        ("RI1", "F1", "write outcome not known: check in Exact", entry.entry_id),
        ("RI2", "F1", "not applied: an earlier change waits for a look in Exact (rule R04, article_price, article KM-0801)", None),
        ("RI3", None, "not applied: an earlier change waits for a look in Exact (rule R01, attach_document)", None),
        ("RI4", None, "not applied: an earlier change waits for a look in Exact (rule R01, set_status)", None)]
    assert r.status == "review" and r.digest_line == "PO 250108 (S08): ter beoordeling, 1 schrijfactie"


def test_reapproval_is_not_requested_for_a_write_made_and_not_verified(tmp_path, madeup_out):
    """MU08 above the limit, its correction an R10 action: the request to the approver lists the changes made and checked before
    the one that was not, as before a failed write; when the first change is the one not checked, no request is recorded."""
    d = deps(tmp_path, madeup_out)
    limit = d.store.versions("250108")[0].total / 2
    limited = d.model_copy(update={"settings": d.settings.model_copy(update={"authorization_limit": limit}), "store": PoStore(d.store.root, limit)})
    article = RetryingWriter(Unchecked("article_price", read="12.40"), PreparedWriter(tmp_path))
    c, r = run(limited.model_copy(update={"writer": article}), madeup_out, "MU08", "250108")
    assert [(a.rule_id, a.route) for a in r.actions] == [("R10", "AUTO"), ("R01", "AUTO")] and r.status == "review"
    assert [(m["template"], [item["kind"] for item in m["items"]]) for m in r.messages] == [("reapproval", ["po_line_price"])]
    line = RetryingWriter(Unchecked("po_line_price", read="12.60"), PreparedWriter(tmp_path))
    c, r = run(limited.model_copy(update={"writer": line}), madeup_out, "MU08", "250108", now=LATER)
    assert r.status == "review" and r.messages == []
    assert [(e.op.kind, e.status, e.previous) for e in r.write_entries] == [("po_line_price", "done", "12.60")]


def test_a_write_that_failed_waits_for_the_buyer(tmp_path, madeup_out):
    """MU14 through a writer whose entry says it changed nothing: a review item "write failed: <why>", and the operations after it,
    R01's attachment and status, are not applied."""
    c, r = run(deps(tmp_path, madeup_out, writer=Executing("failed", error="the line is locked")), madeup_out, "MU14", "250114")
    [entry] = r.write_entries
    assert r.status == "review" and [(i.reason, i.entry_id) for i in r.review_items] == [
        ("write failed: the line is locked", entry.entry_id), ("not applied: an earlier write failed (rule R01, attach_document)", None),
        ("not applied: an earlier write failed (rule R01, set_status)", None)]
    assert r.digest_line == "PO 250114 (S14): ter beoordeling, 1 mislukte schrijfactie"


def test_reapproval_is_requested_only_for_the_changes_made_before_a_failure(tmp_path, madeup_out):
    """MU08 above a limit of half its PO's total, its correction an R10 action. When the route refuses the article price, the request
    to the approver lists the PO line's price alone, the change made; when it refuses the first change, nothing was made and no
    request is recorded."""
    d = deps(tmp_path, madeup_out)
    limit = d.store.versions("250108")[0].total / 2
    limited = d.model_copy(update={"settings": d.settings.model_copy(update={"authorization_limit": limit}), "store": PoStore(d.store.root, limit)})
    c, r = run(limited.model_copy(update={"writer": RetryingWriter(Refusing("article_price"), PreparedWriter(tmp_path))}), madeup_out, "MU08", "250108")
    assert [(a.rule_id, a.route) for a in r.actions] == [("R10", "AUTO"), ("R01", "AUTO")] and r.status == "review"
    assert [(m["template"], [item["kind"] for item in m["items"]]) for m in r.messages] == [("reapproval", ["po_line_price"])]
    c, r = run(limited.model_copy(update={"writer": RetryingWriter(Refusing("po_line_price"), PreparedWriter(tmp_path))}), madeup_out, "MU08", "250108",
               now=LATER)
    assert r.status == "review" and r.messages == [] and [e.op.kind for e in r.write_entries] == ["po_line_price"]


def test_deps_can_be_built_twice_on_one_tmp_path(tmp_path, madeup_out):
    assert deps(tmp_path, madeup_out).store.versions("250101") == deps(tmp_path, madeup_out).store.versions("250101")


def test_a_writer_failure_stops_the_case_with_the_writes_so_far_in_the_log(tmp_path, madeup_out):
    """MU08 with a writer that fails at the second change: the first change is in the write log, the result and the audit, the
    changes after it are not tried, and the case fails with the writer's error, which names the write it failed at."""
    c, r = run(deps(tmp_path, madeup_out, writer=FailingAt(tmp_path, 2)), madeup_out, "MU08", "250108")
    assert r.status == "failed" and r.error == "WriterError: the ERP refused the change (write: rule R04, article_price, article KM-0801)"
    assert [e.op.kind for e in r.write_entries] == ["po_line_price"] and WriteLog(c.root).entries() == r.write_entries
    record = audit(c)
    assert [w["op"]["kind"] for w in record["writes"]] == ["po_line_price"] and record["errors"] == [{"step": "execute", "message": r.error}]
    assert not (c.root / "steps" / "07_execute.json").exists() and c.read_step("result")["status"] == "failed"
    assert [a.rule_id for a in r.actions] == ["R04", "R01"] and r.digest_line == "PO 250108 (S08): mislukt, 1 voorbereide wijziging"


def test_a_change_the_write_log_cannot_hold_is_in_the_result_and_the_audit(tmp_path, madeup_out):
    """MU08 with a folder where the case's write log would be: the first change is made and cannot be logged, and it is in the result
    and in the audit all the same; the error names the write."""
    d = deps(tmp_path, madeup_out)
    c = open_upload_case(d.settings.cases_root, [madeup_out / "MU08_conf.pdf"], "250108", "confirmation", NOW)
    (c.root / "write_log.jsonl").mkdir()
    r = run_case(c, d)
    folder_error = "PermissionError" if os.name == "nt" else "IsADirectoryError"
    assert r.status == "failed" and r.error.startswith(f"{folder_error}: ") and r.error.endswith("(write: rule R04, po_line_price, line 1)")
    assert [e.op.kind for e in r.write_entries] == ["po_line_price"]
    assert [w["entry_id"] for w in audit(c)["writes"]] == [r.write_entries[0].entry_id] and "Traceback" in audit(c)["errors"][0]["message"]


# --- failures ---

def test_a_scan_fails_at_reading_with_the_parser(tmp_path, madeup_out):
    """MU05 has no text layer, so no template fits it: the case fails at reading, with the error in the result and in the audit, and its
    result is written all the same. The PO's supplier is known from the store."""
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU05", "250105")
    assert r.status == "failed" and r.error == "ReaderError: no template for MU05_conf.pdf"
    assert (r.version, r.findings, r.actions, r.write_entries) == (None, None, [], [])
    assert audit(c)["errors"] == [{"step": "read_document", "message": r.error}]
    assert sorted(path.name for path in (c.root / "steps").iterdir()) == ["01_po_versions.json", "08_result.json"]
    assert c.read_step("result")["status"] == "failed" and r.digest_line == "PO 250105 (S05): mislukt, geen schrijfacties"


def test_a_fault_behind_no_template_keeps_its_traceback(tmp_path, madeup_out, monkeypatch):
    """A pydantic ValidationError is a ValueError, so the parser reader turns it into "no template" like a layout that does not fit;
    the ReaderError keeps it as its cause, and the audit keeps the traceback of both."""
    def faulty(pdf, template):
        return SourceRef.model_validate({"page": 1})                    # a reading the schema refuses: a fault, not a layout

    monkeypatch.setattr("aid.pipeline.read_with_template", faulty)
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU01", "250101")
    assert r.status == "failed" and r.error.startswith("ReaderError: no template for MU01_conf.pdf: 2 validation errors for SourceRef")
    [error] = audit(c)["errors"]
    assert error["message"].startswith(r.error) and "Traceback" in error["message"] and "pydantic_core._pydantic_core.ValidationError" in error["message"]


def test_a_reader_error_records_what_its_call_took(tmp_path, madeup_out):
    """A ReaderError that carries the model's last answer: the call is recorded, so that the cost of a failed reading is not lost."""
    response = LlmResponse(text="", model="m", input_tokens=120, output_tokens=7, seconds=1.5, request_id="req-1", attempts=2)

    def cut_off(path, kind):
        raise ReaderError("the answer was cut off at max_tokens", response, attempts=2)

    c, r = run(deps(tmp_path, madeup_out).model_copy(update={"reader": cut_off}), madeup_out, "MU01", "250101")
    assert r.status == "failed" and r.error == "ReaderError: the answer was cut off at max_tokens"
    assert audit(c)["calls"] == [{"kind": "reader", "model": "m", "input_tokens": 120, "output_tokens": 7, "cost_eur": None, "seconds": 1.5,
                                  "request_id": "req-1", "attempts": 2}]


def test_an_unexpected_error_fails_the_case_with_its_traceback_in_the_audit(tmp_path, madeup_out):
    """An error that is not a reader's or a writer's is a fault of the aid: the audit keeps its traceback, the result its type and text."""
    def broken(path, kind):
        raise KeyError("lines")

    c, r = run(deps(tmp_path, madeup_out).model_copy(update={"reader": broken}), madeup_out, "MU01", "250101")
    assert r.status == "failed" and r.error == "KeyError: 'lines'"
    [error] = audit(c)["errors"]
    assert error["step"] == "read_document" and error["message"].startswith(r.error) and "Traceback" in error["message"]


def test_a_case_is_run_once_unless_it_is_asked_to_run_again(tmp_path, madeup_out):
    """A second run would apply the writes again: run_case refuses a case that holds its result, unless rerun is True."""
    d = deps(tmp_path, madeup_out)
    c, r = run(d, madeup_out, "MU01", "250101")
    with pytest.raises(ValueError, match="^case already run"):
        run_case(c, d)
    assert WriteLog(c.root).entries() == r.write_entries and c.read_step("result") == r.model_dump(mode="json")
    assert run_case(c, d, rerun=True).status == "closed" and len(WriteLog(c.root).entries()) == 4     # applied and logged again


def test_a_case_whose_run_was_cut_off_is_run_as_a_new_one(tmp_path, madeup_out):
    """A case folder with the steps of a run that stopped before its result (a session that ended) is run normally."""
    d = deps(tmp_path, madeup_out)
    c = open_upload_case(d.settings.cases_root, [madeup_out / "MU01_conf.pdf"], "250101", "confirmation", NOW)
    c.write_step(1, "po_versions", {"po_number": "250101", "versions": []})
    assert run_case(c, d).status == "closed" and len(c.read_step("po_versions")["versions"]) == 1



class Forbidden:
    """A writer and a mailer that fail the test when they are used: a run cut off after its writes must write and send nothing."""
    name = "forbidden"

    def apply(self, *args):
        raise AssertionError("a write was applied again")

    def send(self, msg):
        raise AssertionError("a message was sent again")


def cut_off_after_a_write(d, madeup_out):
    """MU01 as a run cut off after its first write leaves it: the steps up to 07 begun, one entry in the write log, no result."""
    c, r = run(d, madeup_out, "MU01", "250101")
    (c.root / "steps" / "08_result.json").unlink(); (c.root / "audit.json").unlink()
    (c.root / "write_log.jsonl").write_text(r.write_entries[0].model_dump_json() + "\n", encoding="utf-8")
    return c, r.write_entries[0]


def test_a_run_cut_off_after_a_write_is_finished_in_review_and_not_run_again(tmp_path, madeup_out):
    """Running such a case again would apply its writes again and send its messages again. run_case finishes it as review with one
    item, the entries of the write log in the result and the audit, and no new write or message."""
    d = deps(tmp_path, madeup_out)
    c, logged = cut_off_after_a_write(d, madeup_out)
    r = run_case(c, d.model_copy(update={"writer": Forbidden(), "mailer": Forbidden()}))
    assert r.status == "review" and r.write_entries == [logged] and r.messages == []
    assert [(item.item_id, item.reason, item.finding_id) for item in r.review_items] == [("RI1", "run cut off after writes: check the write log", None)]
    assert WriteLog(c.root).entries() == [logged] and c.read_step("result") == r.model_dump(mode="json")
    assert audit(c)["writes"] == [logged.model_dump(mode="json")] and r.digest_line.startswith("PO 250101") and "ter beoordeling" in r.digest_line
    with pytest.raises(ValueError, match="^case already run"):
        run_case(c, d)


def test_a_run_cut_off_after_a_message_is_not_run_again(tmp_path, madeup_out):
    """A case whose messages/sent.jsonl exists has sent a message: it is finished in review, and nothing is sent again."""
    d = deps(tmp_path, madeup_out)
    c = open_upload_case(d.settings.cases_root, [madeup_out / "MU17_conf.pdf"], "250117", "confirmation", NOW)
    record_sent(c, SentRecord(message_id="m1", to=["sales@s17.example.com"], subject="s", sent_at=NOW.isoformat(), template="line_missing_extra"))
    r = run_case(c, d.model_copy(update={"writer": Forbidden(), "mailer": Forbidden()}))
    assert r.status == "review" and r.write_entries == [] and [item.reason for item in r.review_items] == ["run cut off after writes: check the write log"]
    assert (c.root / "audit.json").exists()


# --- the answers of the suppliers ---

def a_reply(path, subject: str, sender: str, in_reply_to: str = "", references: str = ""):
    """A made-up e-mail to the aid's mailbox that names the messages it answers in In-Reply-To and References."""
    headers = "".join(f"{name}: {value}\n" for name, value in (("In-Reply-To", in_reply_to), ("References", references)) if value)
    path.write_bytes(f"From: {sender}\nTo: aid@example.com\nSubject: {subject}\n{headers}\nThe quantity stands.\n".encode())
    return path


def asked(d, madeup_out, tmp_path):
    """MU17 run with the file mailer: its question is sent and the case waits. Returns the case and the question's Message-ID."""
    c, r = run(mailing(d, tmp_path / "outbox"), madeup_out, "MU17", "250117")
    assert r.status == "waiting"
    return c, f"<{r.messages[0]['message_id']}@example.com>"


def test_a_reply_to_a_question_is_filed_and_puts_the_case_in_review(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, message_id = asked(d, madeup_out, tmp_path)
    reply = a_reply(tmp_path / "reply.eml", "Re: Vraag over orderbevestiging PO 250117", "sales@s17.example.com",
                    in_reply_to=message_id)
    assert file_answer(d.settings.cases_root, reply, NOW + timedelta(hours=2)) == c.case_id
    assert (c.root / "messages" / "replies" / "reply.eml").exists()
    result = c.read_step("result")
    assert result["status"] == "review" and [(i["item_id"], i["reason"]) for i in result["review_items"]] == [("RI1", "supplier answered: read the reply")]
    assert "ter beoordeling" in result["digest_line"]
    assert escalate_pending(d.settings.cases_root, NOW + timedelta(days=30), d.settings) == []


def test_a_reply_found_by_its_references_is_filed_too(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, message_id = asked(d, madeup_out, tmp_path)
    reply = a_reply(tmp_path / "reply.eml", "Antw: vraag", "sales@s17.example.com", references=f"<other@example.org> {message_id}")
    assert file_answer(d.settings.cases_root, reply, NOW) == c.case_id and c.read_step("result")["status"] == "review"


def test_a_bounce_of_a_question_is_filed_under_bounces_and_leaves_the_result(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, message_id = asked(d, madeup_out, tmp_path)
    before = c.read_step("result")
    bounce = a_reply(tmp_path / "bounce.eml", "Undeliverable: Vraag over orderbevestiging PO 250117", "postmaster@example.com",
                     in_reply_to=message_id)
    assert file_answer(d.settings.cases_root, bounce, NOW) == c.case_id
    assert (c.root / "messages" / "bounces" / "bounce.eml").exists() and c.read_step("result") == before
    assert escalate_pending(d.settings.cases_root, NOW, d.settings) == [(c.case_id, "message bounced")]


def test_an_e_mail_that_answers_no_message_of_the_aid_is_not_filed(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, _ = asked(d, madeup_out, tmp_path)
    other = a_reply(tmp_path / "other.eml", "Re: something else", "sales@s17.example.com", in_reply_to="<0123abcd@example.com>")
    plain = a_reply(tmp_path / "plain.eml", "Orderbevestiging", "sales@s17.example.com")
    assert file_answer(d.settings.cases_root, other, NOW) is None and file_answer(d.settings.cases_root, plain, NOW) is None
    assert not (c.root / "messages" / "replies").exists() and c.read_step("result")["status"] == "waiting"



def test_a_reply_to_a_re_approval_request_is_not_a_supplier_answer(tmp_path, madeup_out):
    """The approver's answer to a re-approval request names a message the aid sent, but no question: it is not filed, and the
    question's wait goes on."""
    d = deps(tmp_path, madeup_out)
    c, _ = asked(d, madeup_out, tmp_path)
    record_sent(c, SentRecord(message_id="feed" * 8, to=["approver@example.com"], subject="s", sent_at=NOW.isoformat(), template="reapproval"))
    reply = a_reply(tmp_path / "ok.eml", "Re: PO 250117 opnieuw ter fiattering", "approver@example.com", in_reply_to=f"<{'feed' * 8}@example.com>")
    assert file_answer(d.settings.cases_root, reply, NOW) is None
    assert not (c.root / "messages" / "replies").exists() and c.read_step("result")["status"] == "waiting"


def test_a_torn_line_in_sent_jsonl_does_not_hide_the_records_after_it(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, message_id = asked(d, madeup_out, tmp_path)
    sent = c.root / "messages" / "sent.jsonl"
    sent.write_bytes(b'{"message_id": "torn' + b"\n" + sent.read_bytes())
    reply = a_reply(tmp_path / "reply.eml", "Re: vraag", "sales@s17.example.com", in_reply_to=message_id)
    assert file_answer(d.settings.cases_root, reply, NOW) == c.case_id


def test_a_message_id_without_angle_brackets_matches_nothing(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, message_id = asked(d, madeup_out, tmp_path)
    reply = a_reply(tmp_path / "reply.eml", "Re: vraag", "sales@s17.example.com", in_reply_to=message_id.strip("<>"))
    assert file_answer(d.settings.cases_root, reply, NOW) is None and not (c.root / "messages" / "replies").exists()


def test_a_reply_after_an_escalation_and_a_second_reply_each_add_an_item(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, message_id = asked(d, madeup_out, tmp_path)
    assert escalate_pending(d.settings.cases_root, NOW + timedelta(days=30), d.settings) == [(c.case_id, "no answer in 3 working days")]
    for name in ("reply.eml", "again.eml"):
        reply = a_reply(tmp_path / name, "Re: vraag", "sales@s17.example.com", in_reply_to=message_id)
        assert file_answer(d.settings.cases_root, reply, NOW + timedelta(days=31)) == c.case_id
    result = c.read_step("result")
    assert result["status"] == "review" and [(i["item_id"], i["reason"]) for i in result["review_items"]] == [
        ("RI1", "no answer in 3 working days"), ("RI2", "supplier answered: read the reply"), ("RI3", "supplier answered: read the reply")]
    assert sorted(p.name for p in (c.root / "messages" / "replies").iterdir()) == ["again.eml", "reply.eml"]
    assert [a["file"] for a in audit(c)["answers"]] == ["reply.eml", "again.eml"]


def test_a_reply_to_a_case_without_a_result_is_filed_without_an_item(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c = open_upload_case(d.settings.cases_root, [madeup_out / "MU17_conf.pdf"], "250117", "confirmation", NOW)
    record_sent(c, SentRecord(message_id="ab" * 16, to=["sales@s17.example.com"], subject="s", sent_at=NOW.isoformat(), template="line_missing_extra"))
    reply = a_reply(tmp_path / "reply.eml", "Re: vraag", "sales@s17.example.com", in_reply_to=f"<{'ab' * 16}@example.com>")
    assert file_answer(d.settings.cases_root, reply, NOW) == c.case_id
    assert (c.root / "messages" / "replies" / "reply.eml").exists() and not (c.root / "steps" / "08_result.json").exists()
    assert [item.reason for item in run_case(c, d).review_items] == ["run cut off after writes: check the write log"]


def test_a_damaged_result_leaves_no_copy_of_the_reply(tmp_path, madeup_out):
    """The result is read and checked before the e-mail is copied: an e-mail that stays in the inbox as an error and is tried again
    leaves no copies behind, and once the result is readable it is filed once."""
    d = deps(tmp_path, madeup_out)
    c, message_id = asked(d, madeup_out, tmp_path)
    path = c.root / "steps" / "08_result.json"; good = path.read_bytes(); path.write_text("{", encoding="utf-8")
    reply = a_reply(tmp_path / "reply.eml", "Re: vraag", "sales@s17.example.com", in_reply_to=message_id)
    for _ in range(2):
        with pytest.raises(ValueError):
            file_answer(d.settings.cases_root, reply, NOW)
    assert not (c.root / "messages" / "replies").exists()
    path.write_bytes(good)
    assert file_answer(d.settings.cases_root, reply, NOW) == c.case_id
    assert [p.name for p in (c.root / "messages" / "replies").iterdir()] == ["reply.eml"]


def test_the_digest_line_of_an_answered_case_is_in_the_language_given(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out)
    c, message_id = asked(d, madeup_out, tmp_path)
    reply = a_reply(tmp_path / "reply.eml", "Re: question", "sales@s17.example.com", in_reply_to=message_id)
    file_answer(d.settings.cases_root, reply, NOW, language="en")
    assert c.read_step("result")["digest_line"] == "PO 250117 (S17): for review, no writes"


# --- the messages ---

SUPPLIER = "sales@s17.example.com"                   # made-up addresses of the made-up suppliers
ADDRESSES = {"S17": SUPPLIER, "S11": "sales@s11.example.com", "S12": "sales@s12.example.com", "S20": "sales@s20.example.com"}


def mailing(d, out, **changes):
    """The dependencies d with the file mailer into out, at the clock of deps(), and the made-up suppliers' addresses unless the
    changes to the settings say otherwise."""
    settings = {"supplier_emails": ADDRESSES} | changes
    return with_settings(d, **settings).model_copy(update={"mailer": FileMailer(out, sender="aid@example.com", clock=lambda: NOW)})


def read_eml(path):
    return message_from_bytes(path.read_bytes(), policy=policy.default)


def an_email(path, subject: str, sender: str):
    """A made-up e-mail to the aid's mailbox, saved at path."""
    path.write_bytes(f"From: {sender}\nTo: aid@example.com\nSubject: {subject}\n\nA made-up message.\n".encode())
    return path


def above_authorization(d):
    """d with an authorization limit of half the total of MU08's PO (as test_po_store.py derives its limits), and the limit."""
    limit = d.store.versions("250108")[0].total / 2
    return d.model_copy(update={"settings": d.settings.model_copy(update={"authorization_limit": limit}), "store": PoStore(d.store.root, limit)}), limit


def mailer_of_the_settings(d, environ: dict | None = None):
    """d with the mailer that the runner builds of d's settings (mailer_of, as build_deps calls it), at the clock of deps()."""
    from aid.messaging.microsoft_mailer import mailer_of
    return d.model_copy(update={"mailer": mailer_of(d.settings, environ or {}, lambda: None, clock=lambda: NOW)})


@pytest.mark.parametrize("values, cause, words", [
    ({}, "no_mailbox", "no mailbox connected"),
    ({"smtp_host": "smtp.example.com", "smtp_user": "aid@example.com"}, "no_password", "mail server password not set"),
    ({"send_via": "smtp"}, "no_mailbox", "no mailbox connected"),
], ids=["nothing connected", "no password", "smtp without a server"])
def test_a_question_of_the_run_that_nothing_can_send_is_not_asked(tmp_path, madeup_out, values, cause, words):
    """Ruling C12. The settings as a new installation has them (send_via "auto", nothing connected), a mail server without its
    password, or "smtp" without a server: the runner's mailer is the file mailer given for want of a route. The run writes no
    file and counts nothing as asked: its question is recorded "not sent", with the cause, and the case gets the review item
    "message not sent", as for a message a mailer could not send, and goes to the buyer, who connects the mailbox and chooses
    "Leverancier vragen" on that item. The digest lists the case under "Wacht op u" with the label, not under "Vraag gesteld"."""
    from datetime import date

    from aid.notify import build_digest
    d = mailer_of_the_settings(with_settings(deps(tmp_path, madeup_out), supplier_emails=ADDRESSES, **values))
    c, r = run(d, madeup_out, "MU17", "250117")
    assert r.status == "review" and [(m["status"], m["cause"]) for m in r.messages] == [(f"not sent ({words})", cause)]
    assert [(i.finding_id, i.reason) for i in r.review_items] == [("F1", "message not sent")]
    assert not (d.settings.cases_root / "outbox").exists() and not list(tmp_path.rglob("*.eml")) and not (c.root / "messages" / "sent.jsonl").exists()
    assert audit(c)["messages"][0]["cause"] == cause and "error" not in audit(c)["messages"][0]
    digest = [line.strip() for line in build_digest([r], [], d.settings, date(2026, 11, 12)).text.splitlines()]
    assert digest[digest.index("Wacht op u") + 2].startswith("- Bericht niet verzonden (ontbrekende of extra regel, regel 3)")
    assert not any(line.startswith("Vraag gesteld") for line in digest)


def test_a_question_of_the_run_is_written_as_a_file_by_choice_and_counts(tmp_path, madeup_out):
    """Ruling C12: with send_via "file" the run's question is written as a file into cases/outbox and counts as asked, as before:
    the case waits on it."""
    d = mailer_of_the_settings(with_settings(deps(tmp_path, madeup_out), supplier_emails=ADDRESSES, send_via="file"))
    c, r = run(d, madeup_out, "MU17", "250117")
    [eml] = (d.settings.cases_root / "outbox").glob("*.eml")
    assert r.status == "waiting" and [m["status"] for m in r.messages] == ["sent"] and r.review_items == []
    assert [json.loads(line)["message_id"] for line in (c.root / "messages" / "sent.jsonl").read_text(encoding="utf-8").splitlines()] == [eml.stem]


def test_with_send_via_auto_the_run_judges_the_route_once_per_message(tmp_path, madeup_out):
    """Ruling C8, the run's side. send_via "auto": the run looks once at who is signed in, and the mailer that look gives sends
    the message. When the store of the sign-in cannot be read at a second look, nothing goes through the file mailer that such a
    look would give for want of a route: the question goes out through the mailbox, and no file is written."""
    from types import SimpleNamespace

    from aid.messaging.microsoft_mailer import AutoMailer
    looks, taken = [], []

    def account():
        looks.append(1)
        if len(looks) > 1:
            raise OSError("made-up: the store of the sign-in is held by another process")
        return object()

    def send(msg):
        taken.append(msg)
        return SentRecord(message_id="1" * 32, to=msg.to, subject=msg.subject, sent_at=NOW.isoformat(), template=msg.template)
    mailbox = SimpleNamespace(account=SimpleNamespace(account=account), send=send)
    other = FileMailer(tmp_path / "cases" / "outbox", sender="aid@example.com", clock=lambda: NOW, unrouted="no_mailbox")
    d = with_settings(deps(tmp_path, madeup_out), supplier_emails=ADDRESSES).model_copy(update={"mailer": AutoMailer(mailbox, other)})
    c, r = run(d, madeup_out, "MU17", "250117")
    assert r.status == "waiting" and [m["status"] for m in r.messages] == ["sent"] and len(taken) == 1 and len(looks) == 1
    assert not list(tmp_path.rglob("*.eml"))


class CopyRefused:
    """A mailer that sends each message and reports the buyer's copy refused, as a server that refuses the Cc address does."""
    name = "copy-refused"

    def send(self, msg):
        return SentRecord(message_id="0" * 32, to=msg.to, subject=msg.subject, sent_at=NOW.isoformat(), template=msg.template, refused_cc=1)


class Unreachable:
    """A mailer whose every send fails with the error given, as a mailbox that cannot be reached; it counts its tries."""
    name = "unreachable"

    def __init__(self, error: Exception):
        self.error, self.tries = error, 0

    def send(self, msg):
        self.tries += 1
        raise self.error


def test_a_question_is_sent_to_the_supplier_with_the_buyer_in_copy(tmp_path, madeup_out):
    """MU17 with the file mailer: the question about the missing line goes to the address the settings give S17, the buyer in copy,
    as one e-mail that says the item code and the description of the PO line and asks for it. The message is recorded as sent, with its
    id, addressee, subject and time, in the result, the audit and messages/sent.jsonl, and the case waits for the supplier."""
    out = tmp_path / "outbox"
    c, r = run(mailing(deps(tmp_path, madeup_out), out), madeup_out, "MU17", "250117")
    [eml] = out.glob("*.eml")
    mail, subject = read_eml(eml), "PO 250117: 1 vraag over uw orderbevestiging"
    assert (mail["From"], mail["To"], mail["Cc"], mail["Subject"]) == ("aid@example.com", SUPPLIER, SETTINGS.buyer_email, subject)
    assert (mail["X-Aid-Template"], mail["X-Aid-Case"], mail["Message-ID"]) == ("line_missing_extra", c.case_id, f"<{eml.stem}@example.com>")
    assert ("1. Regel 3, KM-1703 (Afdichtingsset pomp): deze regel staat niet op uw bevestiging (wij bestelden 2 st).\n"
            "   Levert u deze regel ook?\n") in mail.get_content()                                    # the description is the PO line's
    sent = {"message_id": eml.stem, "to": [SUPPLIER], "subject": subject, "sent_at": "2026-11-12T09:00:00", "refused_cc": 0}
    assert r.messages == [{"rule_id": "R07", "template": "line_missing_extra", "items": [MISSING_LINE],
                           "finding_ids": ["F1"], "status": "sent", "timestamp": NOW.isoformat()} | sent]
    assert audit(c)["messages"] == r.messages and c.read_step("execute")["messages"] == r.messages
    lines = (c.root / "messages" / "sent.jsonl").read_text(encoding="utf-8").splitlines()
    announced, outcome = [json.loads(line) for line in (c.root / "messages" / "sending.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [json.loads(line) for line in lines] == [sent | {"template": "line_missing_extra", "announced": announced["id"]}]
    assert (outcome["id"], outcome["outcome"]) == (announced["id"], "sent")
    assert r.status == "waiting" and r.review_items == [] and r.digest_line == "PO 250117 (S17): wacht op de leverancier, geen schrijfacties"
    assert [row["decision"] for row in read_csv(record_dispositions(c, r))] == ["ask the supplier (R07)"]


def test_a_refused_copy_is_recorded_and_the_question_waits(tmp_path, madeup_out):
    """The server refused the buyer's copy and accepted the supplier's address: the question went, the record and the audit count the
    refused copy, and no review item is added."""
    c, r = run(mailing(deps(tmp_path, madeup_out), tmp_path / "outbox").model_copy(update={"mailer": CopyRefused()}), madeup_out, "MU17", "250117")
    assert [(m["status"], m["refused_cc"]) for m in r.messages] == [("sent", 1)] and audit(c)["messages"] == r.messages
    assert r.status == "waiting" and r.review_items == []


def test_a_question_over_two_po_lines_shows_both_lines(tmp_path, madeup_out, monkeypatch):
    """An item of the routing over PO lines "1, 2" (routed here by hand on MU11): its point names both lines, and the record keeps the
    routing's item with the facts of its finding."""
    item = {"po_line_ids": "1, 2", "doc_line_ids": "1", "field": "quantity", "po_value": "35", "doc_value": "37"}
    asked = Action(route="ASK", rule_id="R06", finding_ids=["F1"], message=MessageSpec(template="quantity_unit", items=[item]),
                   reason="ask the supplier about the quantity or unit")
    monkeypatch.setattr("aid.pipeline.route", lambda findings, ctx, settings: [asked])
    out = tmp_path / "outbox"
    c, r = run(mailing(deps(tmp_path, madeup_out), out), madeup_out, "MU11", "250111")
    [eml] = out.glob("*.eml")
    text = read_eml(eml).get_content()
    assert "1. Regels 1, 2: wij bestelden " in text and "Welk aantal klopt?" in text and "|" not in text
    assert [{key: asked[key] for key in item} for asked in r.messages[0]["items"]] == [item]


def test_the_reapproval_is_sent_to_the_approver_and_names_no_amount(tmp_path, madeup_out):
    """MU08 above a limit of half its PO's total: after the price correction (R10), the request to approve the PO again goes to the
    approver, the buyer in copy, and lists both changes. A request sent leaves the case as the rules route it, and it is no question
    that waits. Neither the limit nor the PO's total is in any e-mail the run wrote."""
    out = tmp_path / "outbox"
    limited, limit = above_authorization(mailing(deps(tmp_path, madeup_out), out))
    c, r = run(limited, madeup_out, "MU08", "250108")
    [eml] = out.glob("*.eml")
    mail = read_eml(eml)
    assert (mail["To"], mail["Cc"], mail["Subject"]) == (SETTINGS.approver_email, SETTINGS.buyer_email, "PO 250108 (S08): wijziging ter fiattering")
    assert (mail["X-Aid-Template"], mail["X-Aid-Case"]) == ("reapproval", c.case_id)
    assert "van EUR 12,50 naar EUR 12,70" in mail.get_content() and "De inkoopprijs van artikel KM-0801 wordt ook aangepast." in mail.get_content()
    assert [(m["rule_id"], m["template"], m["status"], m["to"], m["message_id"]) for m in r.messages] == [
        ("R10", "reapproval", "sent", [SETTINGS.approver_email], eml.stem)]
    assert r.status == "closed" and r.review_items == [] and [e.op.kind for e in r.write_entries] == [
        "po_line_price", "article_price", "attach_document", "set_status"]
    assert [json.loads(line)["template"] for line in (c.root / "messages" / "sent.jsonl").read_text(encoding="utf-8").splitlines()] == ["reapproval"]
    assert pending_asks(limited.settings.cases_root, NOW + timedelta(days=30), 3) == []
    total = limited.store.versions("250108")[0].total
    for path in out.glob("*.eml"):
        written = read_eml(path)
        text = written.get_content() + "".join(f"{name}: {value}" for name, value in written.items())
        assert not [amount for amount in (limit, total) if str(amount) in text or str(amount).encode() in path.read_bytes()]


def test_a_question_to_a_supplier_without_an_address_goes_to_the_buyer(tmp_path, madeup_out):
    """MU17 with a mailer but no address for S17: nothing is sent, the message is recorded as not sent for that reason, and its
    finding is a review item, so that the buyer asks the supplier."""
    out = tmp_path / "outbox"
    c, r = run(mailing(deps(tmp_path, madeup_out), out, supplier_emails={}), madeup_out, "MU17", "250117")
    assert not out.exists() and not (c.root / "messages" / "sent.jsonl").exists()
    assert [(m["template"], m["status"]) for m in r.messages] == [("line_missing_extra", "not sent (no address for the supplier)")]
    assert audit(c)["messages"] == r.messages
    assert [(i.item_id, i.finding_id, i.field, i.reason) for i in r.review_items] == [("RI1", "F1", "line_presence", "no address for the supplier")]
    assert r.status == "review" and r.error is None


SENDER = "verkoop@s17.example.com"                   # P26: the made-up address of the e-mail MU17's confirmation came in


def sender_case(d, madeup_out, case="MU17", po_number="250117", sender=SENDER):
    """A made-up confirmation opened as the scan opens one from an e-mail whose sender it kept (P26)."""
    return open_case(d.settings.cases_root, "confirmation", [madeup_out / f"{case}_conf.pdf"], po_number, NOW, sender=sender)


def test_with_the_switch_on_a_question_to_a_supplier_without_an_address_goes_to_the_sender(tmp_path, madeup_out):
    """P26, point 4: MU17 with no address for S17, the sender kept with the case and sender_as_supplier_address on: the question
    goes to the sender, with the buyer in copy, and its record says where the address came from; the case waits for the answer and
    has no review item. supplier_address gives the address and whether it is the sender."""
    out = tmp_path / "outbox"
    d = mailing(deps(tmp_path, madeup_out), out, supplier_emails={}, sender_as_supplier_address=True)
    c = sender_case(d, madeup_out)
    assert supplier_address(d.settings, "S17", c) == (SENDER, True)
    r = run_case(c, d)
    [message] = r.messages
    assert (message["template"], message["status"], message["to"], message["address_from"]) == ("line_missing_extra", "sent", [SENDER], "sender")
    assert audit(c)["messages"] == r.messages and r.review_items == [] and r.status == "waiting"
    [written] = out.glob("*.eml")
    assert read_eml(written)["To"] == SENDER and read_eml(written)["Cc"] == d.settings.buyer_email


def test_the_suppliers_own_address_comes_before_the_sender(tmp_path, madeup_out):
    out = tmp_path / "outbox"
    d = mailing(deps(tmp_path, madeup_out), out, sender_as_supplier_address=True)                  # S17's made-up address is set
    c = sender_case(d, madeup_out)
    assert supplier_address(d.settings, "S17", c) == (SUPPLIER, False)
    [message] = run_case(c, d).messages
    assert (message["status"], message["to"]) == ("sent", [SUPPLIER]) and "address_from" not in message


def test_with_the_switch_off_a_sender_kept_before_is_not_used(tmp_path, madeup_out):
    """The switch turned off after the scan kept a sender: the question is not sent, for want of an address, as today."""
    out = tmp_path / "outbox"
    d = mailing(deps(tmp_path, madeup_out), out, supplier_emails={})
    c = sender_case(d, madeup_out)
    assert supplier_address(d.settings, "S17", c) == (None, False)
    r = run_case(c, d)
    assert [(m["template"], m["status"]) for m in r.messages] == [("line_missing_extra", "not sent (no address for the supplier)")]
    assert [(i.finding_id, i.reason) for i in r.review_items] == [("F1", "no address for the supplier")] and not out.exists()


def test_a_message_the_mailer_cannot_send_goes_to_the_buyer_and_the_run_goes_on(tmp_path, madeup_out):
    """A mailer that fails: the message is recorded as not sent with the class of the error, the audit keeps the error's text, each
    finding of the message is a review item, and the run goes on: for MU08 above the limit, R01 still attaches and confirms."""
    failing = Unreachable(MailerError("ConnectionRefusedError: could not connect to smtp.example.com:587"))
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox")
    c, r = run(d.model_copy(update={"mailer": failing}), madeup_out, "MU17", "250117")
    assert failing.tries == 1 and r.status == "review" and r.error is None
    assert [(m["template"], m["status"]) for m in r.messages] == [("line_missing_extra", "not sent (MailerError)")]
    assert audit(c)["messages"] == [r.messages[0] | {"error": "MailerError: ConnectionRefusedError: could not connect to smtp.example.com:587"}]
    assert [(i.item_id, i.finding_id, i.reason) for i in r.review_items] == [("RI1", "F1", "message not sent")]
    assert not (c.root / "messages" / "sent.jsonl").exists()
    limited, _ = above_authorization(d.model_copy(update={"mailer": Unreachable(OSError("no space left on the device"))}))
    c, r = run(limited, madeup_out, "MU08", "250108")
    assert [(m["template"], m["status"]) for m in r.messages] == [("reapproval", "not sent (OSError)")]
    assert audit(c)["messages"][0]["error"] == "OSError: no space left on the device"
    assert [e.op.kind for e in r.write_entries] == ["po_line_price", "article_price", "attach_document", "set_status"]
    assert [(i.finding_id, i.field, i.reason) for i in r.review_items] == [("F1", "price", "message not sent")] and r.status == "review"


def test_a_question_without_an_answer_goes_to_review_once_its_wait_is_over(tmp_path, madeup_out):
    """MU17's question, sent on Thursday 12 November at 9:00, waits three working days, the weekend skipped: until Tuesday 17 November
    at 9:00. After that, escalate_pending adds a review item to the case's saved result, which is then in review, adds the escalation
    to the case's audit record and to messages/escalated.jsonl, with the question's message id, and returns it; a second call adds
    nothing."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox")
    c, r = run(d, madeup_out, "MU17", "250117")
    recorded = audit(c)
    deadline = datetime(2026, 11, 17, 9, 0)
    assert escalate_pending(d.settings.cases_root, deadline, d.settings) == [] and c.read_step("result") == r.model_dump(mode="json")
    later = deadline + timedelta(minutes=1)
    assert escalate_pending(d.settings.cases_root, later, d.settings) == [(c.case_id, "no answer in 3 working days")]
    result = CaseResult.model_validate(c.read_step("result"))
    assert result.review_items == [ReviewItem(item_id="RI1", finding_id=None, reason="no answer in 3 working days", field=None, po_value=None,
                                              doc_value=None, question=r.messages[0]["message_id"])]      # the item names its question
    assert result.status == "review" and result.digest_line == "PO 250117 (S17): ter beoordeling, geen schrijfacties"
    assert result.model_copy(update={"status": r.status, "review_items": r.review_items, "digest_line": r.digest_line}) == r
    question = r.messages[0]["message_id"]                    # the line names the question it covers (ruling C3) and the decisions' lines
    escalation = {"case_id": c.case_id, "message_id": question, "reason": "no answer in 3 working days", "at": later.isoformat(),
                  "covers": [question], "decisions": 0}
    escalated = (c.root / "messages" / "escalated.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in escalated] == [escalation] and audit(c) == recorded | {"escalations": [escalation]}
    assert escalate_pending(d.settings.cases_root, later + timedelta(days=7), d.settings) == []
    assert c.read_step("result") == result.model_dump(mode="json") and audit(c)["escalations"] == [escalation]


def test_a_wait_of_one_working_day_is_named_in_the_singular(tmp_path, madeup_out):
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox", ask_wait_working_days=1)
    c, _ = run(d, madeup_out, "MU17", "250117")
    assert escalate_pending(d.settings.cases_root, datetime(2026, 11, 13, 9, 1), d.settings) == [(c.case_id, "no answer in 1 working day")]


def test_a_bounce_goes_to_review_at_once_and_a_reply_ends_the_wait(tmp_path, madeup_out):
    """With a wait of five working days: MU17's question bounces (a Dutch notice) and goes to review at once; MU11's supplier answers,
    so its case is never escalated; MU20's supplier sends only an out-of-office notice, which ends no wait, and its case goes to review
    when the five days are over."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox", ask_wait_working_days=5)
    bounced, _ = run(d, madeup_out, "MU17", "250117")
    answered, _ = run(d, madeup_out, "MU11", "250111")
    silent, _ = run(d, madeup_out, "MU20", "250120")
    from aid.tests.test_messaging import at_time     # an e-mail that names no message answers the latest question sent before it was filed

    file_reply(bounced, at_time(an_email(tmp_path / "bounce.eml", "Onbestelbaar: Vraag over orderbevestiging PO 250117", "postmaster@example.com"),
                                NOW + timedelta(minutes=2)))
    file_reply(answered, at_time(an_email(tmp_path / "reply.eml", "Re: Vraag over orderbevestiging PO 250111", "sales@s11.example.com"),
                                 NOW + timedelta(minutes=2)))
    assert file_reply(silent, an_email(tmp_path / "ooo.eml", "Automatisch antwoord: Vraag over orderbevestiging PO 250120", "sales@s20.example.com")
                      ) == silent.root / "messages" / "auto" / "ooo.eml"
    assert escalate_pending(d.settings.cases_root, NOW + timedelta(minutes=5), d.settings) == [(bounced.case_id, "message bounced")]
    assert [(i["item_id"], i["reason"]) for i in bounced.read_step("result")["review_items"]] == [("RI1", "message bounced")]
    assert escalate_pending(d.settings.cases_root, NOW + timedelta(days=30), d.settings) == [(silent.case_id, "no answer in 5 working days")]
    assert answered.read_step("result")["status"] == "waiting" and silent.read_step("result")["status"] == "review"


def test_only_a_waiting_case_is_escalated(tmp_path, madeup_out):
    """When the waits of their questions end, a case in review (MU12: its question and two review items), a case the buyer closed
    and a failed case are left alone, and a case whose run was cut off before its result is left until it has one; the waiting case
    beside them is escalated."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox")
    in_review, _ = run(d, madeup_out, "MU12", "250112")
    closed, r = run(d, madeup_out, "MU11", "250111")
    closed.write_step(8, "result", r.model_copy(update={"status": "closed"}))
    failed, r = run(d, madeup_out, "MU20", "250120")
    failed.write_step(8, "result", r.model_copy(update={"status": "failed", "error": "WriterError: the ERP refused the change"}))
    cut = open_upload_case(d.settings.cases_root, [madeup_out / "MU18_conf.pdf"], "250118", "confirmation", NOW)
    record_sent(cut, SentRecord(message_id="m1", to=["sales@s18.example.com"], subject="s", sent_at=NOW.isoformat(), template="line_missing_extra"))
    waiting, _ = run(d, madeup_out, "MU17", "250117")
    left = (in_review, closed, failed)
    before = {case.case_id: case.read_step("result") for case in left}
    later = NOW + timedelta(days=30)
    assert pending_asks(d.settings.cases_root, later, 3) == sorted(case.case_id for case in (*left, cut, waiting))
    assert in_review.read_step("result")["status"] == "review"
    assert escalate_pending(d.settings.cases_root, later, d.settings) == [(waiting.case_id, "no answer in 3 working days")]
    assert {case.case_id: case.read_step("result") for case in left} == before
    assert not [case for case in (*left, cut) if (case.root / "messages" / "escalated.jsonl").exists()]


def test_a_question_sent_after_an_escalation_waits_on_its_own(tmp_path, madeup_out):
    """MU17's question is escalated when its wait ends. A rerun on Monday 30 November sends a new question, which waits its own three
    working days, until Thursday 3 December at 9:00, and is then escalated on its own."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox")
    c, first = run(d, madeup_out, "MU17", "250117")
    assert escalate_pending(d.settings.cases_root, datetime(2026, 11, 17, 9, 1), d.settings) == [(c.case_id, "no answer in 3 working days")]
    monday = datetime(2026, 11, 30, 9, 0)
    again = d.model_copy(update={"clock": lambda: monday, "mailer": FileMailer(tmp_path / "outbox", sender="aid@example.com", clock=lambda: monday)})
    second = run_case(c, again, rerun=True)
    assert second.status == "waiting" and second.messages[0]["message_id"] != first.messages[0]["message_id"]
    assert escalate_pending(d.settings.cases_root, datetime(2026, 12, 3, 9, 0), d.settings) == []
    assert escalate_pending(d.settings.cases_root, datetime(2026, 12, 3, 9, 1), d.settings) == [(c.case_id, "no answer in 3 working days")]
    lines = (c.root / "messages" / "escalated.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["message_id"] for line in lines] == [first.messages[0]["message_id"], second.messages[0]["message_id"]]


def test_a_case_whose_files_cannot_be_read_is_named_and_the_others_go_on(tmp_path, madeup_out):
    """A torn last line in one case's sent.jsonl and a damaged saved result in another: each is returned as unreadable, with the class
    of its error, and the waiting case after them is escalated."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox")
    torn, _ = run(d, madeup_out, "MU11", "250111")
    sent = torn.root / "messages" / "sent.jsonl"
    sent.write_bytes(sent.read_bytes() + b'{"message_id": "m2", "to"')
    damaged, _ = run(d, madeup_out, "MU17", "250117")
    (damaged.root / "steps" / "08_result.json").write_text("{not json", encoding="utf-8")
    waiting, _ = run(d, madeup_out, "MU20", "250120")
    assert escalate_pending(d.settings.cases_root, NOW + timedelta(days=30), d.settings) == [
        (torn.case_id, "unreadable: ValidationError"), (damaged.case_id, "unreadable: ValidationError"),
        (waiting.case_id, "no answer in 3 working days")]


def test_the_batch_escalates_the_questions_whose_wait_is_over(tmp_path, madeup_out, monkeypatch, capsys):
    """After its own cases the batch calls escalate_pending with its clock, on the cases under cases_root, and prints a line for each
    case it sent to review and for each case whose files it cannot read."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox")
    torn, _ = run(d, madeup_out, "MU11", "250111")
    sent = torn.root / "messages" / "sent.jsonl"
    sent.write_bytes(sent.read_bytes() + b'{"message_id": "m2", "to"')
    c, _ = run(d, madeup_out, "MU17", "250117")
    monkeypatch.setattr("aid.batch._now", lambda: datetime(2026, 11, 18, 9, 0))
    cases, settings = tmp_path / "cases.csv", tmp_path / "settings.json"
    cases.write_text(f"case_id,document,po_number,kind\nMU01,{madeup_out / 'MU01_conf.pdf'},250101,confirmation\n", encoding="utf-8")
    settings.write_text(d.settings.model_copy(update={"po_store_root": tmp_path / "store"}).model_dump_json(), encoding="utf-8")
    assert batch_main(["--cases", str(cases), "--po-dir", str(madeup_out), "--settings", str(settings), "--reader", "parser",
                       "--out", str(tmp_path / "summary.csv")]) == 0
    printed = capsys.readouterr().out.splitlines()
    assert printed[0].startswith("MU01 (250101_20261118T090000): ") and printed[3].startswith("1 cases, 1 closed")
    assert printed[1:3] == [f"{torn.case_id}: unreadable: ValidationError", f"{c.case_id}: escalated to review: no answer in 3 working days"]
    assert c.read_step("result")["status"] == "review"


# --- a reply belongs to its question (Task 44) ---

def test_a_question_asked_after_a_reply_to_another_comes_back_when_its_own_wait_ends(tmp_path, madeup_out):
    """MU12: the run asks S12 about the unit (R06) on Thursday 12 November at 9:00 and leaves two items to the buyer. The supplier
    answers that question, and the audit keeps which question the reply names. On Friday at 10:00 the buyer asks about the price on
    the review page and keeps the rest: the case waits for the second question, which has no reply of its own, and the reply to the
    first does not answer it. Three working days later, on Wednesday 18 November at 10:00, its wait ends: the case comes back with
    "no answer", and the escalation names the second question."""
    from aid.review.app import close_case, decide

    out = tmp_path / "outbox"
    d = mailing(deps(tmp_path, madeup_out), out)
    c, r = run(d, madeup_out, "MU12", "250112")
    [first] = [m["message_id"] for m in r.messages]
    assert r.status == "review" and [i.item_id for i in r.review_items] == ["RI1", "RI2"]
    reply = a_reply(tmp_path / "reply.eml", "Re: Vraag over orderbevestiging PO 250112", "sales@s12.example.com", in_reply_to=f"<{first}@example.com>")
    assert file_answer(d.settings.cases_root, reply, NOW + timedelta(hours=2)) == c.case_id
    assert audit(c)["answers"] == [{"file": "reply.eml", "filed_under": "replies", "at": (NOW + timedelta(hours=2)).isoformat(), "message_id": first,
                                    "decisions": 0}]          # no decision made yet when it came (ruling C1)
    friday = datetime(2026, 11, 13, 10, 0)
    decide(c, "RI1", "ask"); decide(c, "RI2", "keep"); decide(c, "RI3", "keep")
    closed = close_case(c, d.model_copy(update={"clock": lambda: friday, "mailer": FileMailer(out, sender="aid@example.com", clock=lambda: friday)}))
    second = closed.messages[-1]["message_id"]
    assert closed.status == "waiting" and [(m["template"], m["status"]) for m in closed.messages] == [("quantity_unit", "sent"), ("point_other", "sent")]
    assert pending_asks(d.settings.cases_root, datetime(2026, 11, 18, 10, 0), 3) == []
    assert escalate_pending(d.settings.cases_root, datetime(2026, 11, 18, 10, 0), d.settings) == []
    assert escalate_pending(d.settings.cases_root, datetime(2026, 11, 18, 10, 1), d.settings) == [(c.case_id, "no answer in 3 working days")]
    result = c.read_step("result")
    assert result["status"] == "review" and [i["reason"] for i in result["review_items"]][-2:] == [
        "supplier answered: read the reply", "no answer in 3 working days"]
    [escalated] = (c.root / "messages" / "escalated.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(escalated)["message_id"] == second and audit(c)["escalations"][0]["message_id"] == second
    assert escalate_pending(d.settings.cases_root, datetime(2026, 12, 14, 10, 0), d.settings) == []


def test_a_delivery_report_is_filed_as_the_bounce_of_the_question_it_returns(tmp_path, madeup_out):
    """A delivery report in the standard form names no message in its own headers: it is filed into the case whose question it
    returns, under bounces/, and that question comes back to the buyer as bounced at once. A report of a message the aid did not
    send is not filed."""
    from aid.tests.test_messaging import delivery_report

    d = deps(tmp_path, madeup_out)
    c, message_id = asked(d, madeup_out, tmp_path)
    before = c.read_step("result")
    assert file_answer(d.settings.cases_root, delivery_report(tmp_path / "other.eml", "<0123abcd@example.org>"), NOW) is None
    assert not (c.root / "messages" / "bounces").exists()
    assert file_answer(d.settings.cases_root, delivery_report(tmp_path / "dsn.eml", message_id), NOW + timedelta(minutes=5)) == c.case_id
    assert (c.root / "messages" / "bounces" / "dsn.eml").exists() and c.read_step("result") == before
    assert audit(c)["answers"][0]["filed_under"] == "bounces" and audit(c)["answers"][0]["message_id"] == message_id.strip("<>").partition("@")[0]
    assert escalate_pending(d.settings.cases_root, NOW + timedelta(minutes=6), d.settings) == [(c.case_id, "message bounced")]


# --- the review round of Task 44 (rulings S15, S17, S20, S21, S23, S24, S25) ---

def test_an_e_mail_that_names_questions_of_two_cases_belongs_to_the_case_named_first(tmp_path, madeup_out):
    """Ruling S15. Two cases of one order (a second confirmation while the first question is out), one question each. A reply whose
    In-Reply-To names the later case and whose References name both belongs to the later case, not to the one whose folder sorts
    first: that case gets the reply and its item, and the other keeps waiting. A delivery report with an In-Reply-To of one case
    that returns a message of the other belongs to the case its In-Reply-To names."""
    from aid.tests.test_messaging import delivery_report

    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox")
    a, first = run(d, madeup_out, "MU17", "250117")
    b, second = run(d, madeup_out, "MU17", "250117", now=LATER)
    assert a.case_id < b.case_id and (first.status, second.status) == ("waiting", "waiting")
    of_a, of_b = (r.messages[0]["message_id"] for r in (first, second))
    reply = a_reply(tmp_path / "reply.eml", "Re: Vraag over orderbevestiging PO 250117", "sales@s17.example.com",
                    in_reply_to=f"<{of_b}@example.com>", references=f"<{of_a}@example.com> <{of_b}@example.com>")
    assert file_answer(d.settings.cases_root, reply, NOW + timedelta(hours=2)) == b.case_id
    assert b.read_step("result")["status"] == "review" and [a["message_id"] for a in audit(b)["answers"]] == [of_b]
    assert a.read_step("result") == first.model_dump(mode="json") and "answers" not in audit(a) and not (a.root / "messages" / "replies").exists()
    report = delivery_report(tmp_path / "dsn.eml", f"<{of_b}@example.com>")
    report.write_bytes(report.read_bytes().replace(b"Subject:", f"In-Reply-To: <{of_a}@example.com>\nSubject:".encode(), 1))
    assert file_answer(d.settings.cases_root, report, NOW + timedelta(hours=3)) == a.case_id
    assert (a.root / "messages" / "bounces" / "dsn.eml").exists() and [a["message_id"] for a in audit(a)["answers"]] == [of_a]
    assert not (b.root / "messages" / "bounces").exists()


def two_asked(tmp_path, madeup_out):
    """The made-up confirmation MU21 (tests/fixtures/messages_specs) with its three differences, each of its own kind: the run sends
    three questions at once on Thursday at 9:00. Returns the Deps, the case and the ids of the last two, in the order sent."""
    made = tmp_path / "made"
    generate(Path(__file__).parent / "fixtures" / "messages_specs", made)
    base = one_question_each(mailing(deps(tmp_path, made), tmp_path / "outbox"))
    d = base.model_copy(update={"settings": base.settings.model_copy(update={"supplier_emails": {"S21": "sales@s21.example.com"}})})
    c, r = run(d, made, "MU21", "250121")
    assert r.status == "waiting" and [m["status"] for m in r.messages] == ["sent", "sent", "sent"]
    return d, c, [m["message_id"] for m in r.messages[1:]]


def test_two_questions_of_one_close_that_bounce_are_each_shown_once(tmp_path, madeup_out):
    """Ruling S20. Two questions sent at once to a wrong address both bounce: the next pass shows each bounce once, as an item
    of its own with its own line in the escalations, and no later pass shows either again."""
    d, c, (second, third) = two_asked(tmp_path, madeup_out)
    for number, question in enumerate((second, third)):
        bounce = a_reply(tmp_path / f"bounce{number}.eml", "Undeliverable: Vraag over orderbevestiging PO 250121", "postmaster@example.com",
                         in_reply_to=f"<{question}@example.com>")
        assert file_answer(d.settings.cases_root, bounce, datetime(2026, 11, 13, 10, 5)) == c.case_id
    at = datetime(2026, 11, 13, 10, 6)
    assert escalate_pending(d.settings.cases_root, at, d.settings) == [(c.case_id, "message bounced"), (c.case_id, "message bounced")]
    result = c.read_step("result")
    assert result["status"] == "review" and [(i["item_id"], i["reason"]) for i in result["review_items"]][-2:] == [
        ("RI1", "message bounced"), ("RI2", "message bounced")]
    escalated = [json.loads(line) for line in (c.root / "messages" / "escalated.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [line["message_id"] for line in escalated] == [second, third] and audit(c)["escalations"] == escalated
    assert escalate_pending(d.settings.cases_root, datetime(2026, 12, 14, 9, 0), d.settings) == [] and c.read_step("result") == result


def test_the_audit_names_the_question_an_e_mail_belongs_to_of_the_two_it_names(tmp_path, madeup_out):
    """Ruling S24. A reply that names two questions of one case belongs to the one its In-Reply-To names, whichever was sent first,
    and the audit's entry names that question."""
    d, c, (second, third) = two_asked(tmp_path, madeup_out)
    for name, named, other in (("a.eml", second, third), ("b.eml", third, second)):
        reply = a_reply(tmp_path / name, "Re: Vraag over orderbevestiging PO 250121", "sales@s21.example.com",
                        in_reply_to=f"<{named}@example.com>", references=f"<{other}@example.com> <{named}@example.com>")
        assert file_answer(d.settings.cases_root, reply, datetime(2026, 11, 13, 11, 0)) == c.case_id
    assert [(a["file"], a["message_id"]) for a in audit(c)["answers"]] == [("a.eml", second), ("b.eml", third)]


def test_a_message_of_the_aids_own_side_is_filed_as_such_and_ends_no_wait(tmp_path, madeup_out):
    """Ruling S21. The buyer is in copy of every question, so his own reply to all names it: an e-mail whose sender is one of the
    addresses of the aid's own side is filed with its case under own/, leaves the result as it is and ends no wait, so that the
    supplier's silence is still reported; the same e-mail from any other address is the supplier's answer."""
    d = deps(tmp_path, madeup_out)
    c, message_id = asked(d, madeup_out, tmp_path)
    before = c.read_step("result")
    own = [d.settings.buyer_email, d.settings.aid_email, None]
    mine = a_reply(tmp_path / "mine.eml", "RE: Vraag over orderbevestiging PO 250117", f"De inkoper <{d.settings.buyer_email.upper()}>",
                   in_reply_to=message_id)
    assert file_answer(d.settings.cases_root, mine, NOW + timedelta(hours=1), own=own) == c.case_id
    assert (c.root / "messages" / "own" / "mine.eml").exists() and not (c.root / "messages" / "replies").exists()
    assert c.read_step("result") == before and [(a["file"], a["filed_under"]) for a in audit(c)["answers"]] == [("mine.eml", "own")]
    assert escalate_pending(d.settings.cases_root, datetime(2026, 11, 17, 9, 1), d.settings) == [(c.case_id, "no answer in 3 working days")]
    other = deps(tmp_path / "other", madeup_out)
    c2, message_id = asked(other, madeup_out, tmp_path / "other")
    theirs = a_reply(tmp_path / "theirs.eml", "RE: Vraag over orderbevestiging PO 250117", "sales@s17.example.com", in_reply_to=message_id)
    assert file_answer(other.settings.cases_root, theirs, NOW + timedelta(hours=1), own=own) == c2.case_id
    assert c2.read_step("result")["status"] == "review" and (c2.root / "messages" / "replies" / "theirs.eml").exists()


def test_a_waiting_case_without_a_question_comes_back_to_the_buyer(tmp_path, madeup_out):
    """Ruling S23, the net under every path to a case that waits for nothing. A waiting case with no question outstanding comes back
    at the next pass: with the reply's item when a reply was filed that has none (a file put into replies/ by hand), else with
    the reason "no question is open" (a run without a mailer; a case whose reply was read and decided, left waiting by an earlier
    version). A case whose question is out, a closed case and a case in review are left as they are, and nothing is given twice."""
    from aid.tests.test_messaging import at_time

    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox")
    root = d.settings.cases_root
    out, _ = run(d, madeup_out, "MU17", "250117")                            # its question is out
    by_hand, _ = run(d, madeup_out, "MU11", "250111")                        # a reply put into its folder by hand
    folder = by_hand.root / "messages" / "replies"
    folder.mkdir()
    at_time(an_email(folder / "antwoord.eml", "Uw vraag over PO 250111", "sales@s11.example.com"), NOW + timedelta(hours=3))
    unasked, r = run(d.model_copy(update={"mailer": None}), madeup_out, "MU20", "250120")     # no mailer: nothing was asked
    assert r.status == "waiting" and not (unasked.root / "messages" / "sent.jsonl").exists()
    old, r = run(d, madeup_out, "MU17", "250117", now=LATER)                 # the reply was read and kept, and the case left waiting
    reply = a_reply(tmp_path / "reply.eml", "Re: Vraag", "sales@s17.example.com", in_reply_to=f"<{r.messages[0]['message_id']}@example.com>")
    assert file_answer(root, reply, NOW + timedelta(hours=1)) == old.case_id
    old.write_step(8, "result", CaseResult.model_validate(old.read_step("result")).model_copy(update={"status": "waiting"}))
    closed, r = run(d.model_copy(update={"mailer": None}), madeup_out, "MU13", "250113")
    closed.write_step(8, "result", r.model_copy(update={"status": "closed"}))
    in_review, _ = run(d, madeup_out, "MU12", "250112")
    left = {case.case_id: (case.read_step("result"), audit(case)) for case in (out, closed, in_review)}
    later = NOW + timedelta(hours=4)
    assert end_empty_waits(root, later, d.settings) == sorted([
        (by_hand.case_id, "supplier answered: read the reply"), (unasked.case_id, "no question is open"), (old.case_id, "no question is open")])
    for case, reasons in ((by_hand, ["supplier answered: read the reply"]), (unasked, ["no question is open"]),
                          (old, ["supplier answered: read the reply", "no question is open"])):
        result = CaseResult.model_validate(case.read_step("result"))
        assert result.status == "review" and "ter beoordeling" in result.digest_line
        assert [(i.item_id, i.reason, i.finding_id) for i in result.review_items] == [(f"RI{n}", reason, None) for n, reason in enumerate(reasons, 1)]
        assert audit(case)["escalations"] == [{"case_id": case.case_id, "message_id": None, "reason": reasons[-1], "at": later.isoformat()}]
        assert not (case.root / "messages" / "escalated.jsonl").exists()
    assert {case.case_id: (case.read_step("result"), audit(case)) for case in (out, closed, in_review)} == left
    assert end_empty_waits(root, later + timedelta(days=30), d.settings) == []
    assert escalate_pending(root, later + timedelta(days=30), d.settings) == [(out.case_id, "no answer in 3 working days")]


def test_a_pass_reads_the_replies_of_the_cases_that_wait_only(tmp_path, madeup_out, monkeypatch):
    """Ruling S25. escalate_pending reads the filed replies of the cases that wait, and of no other: not those of a closed case
    nor of a case in review, however many replies they hold."""
    import aid.messaging

    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox")
    cases = {}
    for name, po in (("MU11", "250111"), ("MU17", "250117"), ("MU20", "250120")):
        c, r = run(d, madeup_out, name, po)
        other = a_reply(tmp_path / "other.eml", "Re: iets anders", f"sales@s{po[-2:]}.example.com", in_reply_to="<0123abcd@example.org>")
        file_reply(c, other)                                                 # filed by hand: it names another message and answers nothing
        cases[name] = (c, r)
    closed, r = cases["MU11"]
    closed.write_step(8, "result", r.model_copy(update={"status": "closed"}))
    in_review, r = cases["MU17"]
    in_review.write_step(8, "result", r.model_copy(update={"status": "review"}))
    waiting, _ = cases["MU20"]
    read, seen = aid.messaging.named_ids, []
    monkeypatch.setattr(aid.messaging, "named_ids", lambda eml: (seen.append(Path(eml).parents[2].name), read(eml))[1])
    assert escalate_pending(d.settings.cases_root, NOW + timedelta(days=30), d.settings) == [(waiting.case_id, "no answer in 3 working days")]
    assert seen == [waiting.case_id]


def test_a_reply_that_cannot_be_read_at_a_pass_leaves_its_case_for_the_next(tmp_path, madeup_out, monkeypatch):
    """Ruling S17. The read of one filed reply fails at a pass: its case is named as unreadable and not escalated, the others go
    on, and at the next pass, when the file reads again, the reply is the answer it is."""
    import aid.messaging

    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox")
    held, r = run(d, madeup_out, "MU11", "250111")
    late = file_reply(held, a_reply(tmp_path / "late.eml", "Re: Vraag", "sales@s11.example.com", in_reply_to="<0123abcd@example.org>"))
    other, _ = run(d, madeup_out, "MU17", "250117")
    read = aid.messaging.named_ids

    def locked(eml):
        if Path(eml) == late:
            raise PermissionError(13, "made-up: the file is in use by another program")
        return read(eml)
    monkeypatch.setattr(aid.messaging, "named_ids", locked)
    later = NOW + timedelta(days=30)
    assert escalate_pending(d.settings.cases_root, later, d.settings) == [
        (held.case_id, "unreadable: PermissionError"), (other.case_id, "no answer in 3 working days")]
    assert held.read_step("result") == r.model_dump(mode="json")
    monkeypatch.setattr(aid.messaging, "named_ids", read)
    assert escalate_pending(d.settings.cases_root, later, d.settings) == [(held.case_id, "no answer in 3 working days")]


class Doubtful:
    """A mailer whose hand-over is never confirmed: the message may have left, under the id of its record."""
    name = "doubtful"

    def send(self, msg):
        record = SentRecord(message_id="ab" * 16, to=msg.to, subject=msg.subject, sent_at=NOW.isoformat(), template=msg.template, unconfirmed=True)
        raise HandOverUnconfirmed("TimeoutError: no confirmation that the draft was sent", record)


def test_a_question_of_the_run_whose_hand_over_was_not_confirmed_counts_as_asked(tmp_path, madeup_out):
    """Ruling S5. The mailer could not confirm the hand-over of the run's question: the run records the message as sent, with the
    note that it was not confirmed and under the id it would carry, and the case waits. So a reply that names it is filed with the
    case, and when none comes the case returns after the wait; nothing is sent a second time."""
    d = mailing(deps(tmp_path, madeup_out), tmp_path / "outbox").model_copy(update={"mailer": Doubtful()})
    c, r = run(d, madeup_out, "MU17", "250117")
    [message] = r.messages
    assert r.status == "waiting" and r.review_items == [] and (message["status"], message["unconfirmed"], message["message_id"]) == ("sent", True, "ab" * 16)
    assert audit(c)["messages"][0]["unconfirmed"] is True and "error" not in audit(c)["messages"][0]
    [line] = (c.root / "messages" / "sent.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(line)["unconfirmed"] is True and pending_asks(d.settings.cases_root, datetime(2026, 11, 17, 9, 1), 3) == [c.case_id]
    reply = a_reply(tmp_path / "reply.eml", "Re: Vraag over orderbevestiging PO 250117", "sales@s17.example.com", in_reply_to=f"<{'ab' * 16}@example.com>")
    assert file_answer(d.settings.cases_root, reply, NOW + timedelta(hours=2)) == c.case_id
    assert c.read_step("result")["status"] == "review" and escalate_pending(d.settings.cases_root, NOW + timedelta(days=30), d.settings) == []


# --- the audit record ---

def test_the_audit_record_of_a_closed_case(tmp_path, madeup_out):
    """MU08 with the parser: the input by its hash, each step with its seconds and output, each action as a decision with the
    settings its rule read and the findings and facts it was applied to, each write, and no message, error, model or call: the
    version and the lines are settled by rule, so the decider is never asked."""
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU08", "250108")
    record = audit(c)
    assert record["inputs"] == [{"name": "MU08_conf.pdf", "sha256": sha256_file(madeup_out / "MU08_conf.pdf")}]
    assert [s["name"] for s in record["steps"]] == ["po_versions", "read_document", "version", "match", "compare", "route", "execute", "result"]
    assert all(s["seconds"] >= 0 for s in record["steps"]) and record["steps"][-1]["payload"] == c.read_step("result")
    assert record["steps"][2]["payload"] == r.version.model_dump(mode="json") and record["steps"][4]["payload"] == r.findings.model_dump(mode="json")
    assert [(d["rule_id"], d["threshold"], d["result"]) for d in record["decisions"]] == [
        ("R04", {"price_pct": "2.0", "price_abs": "25.00"}, "AUTO"), ("R01", {}, "AUTO")]
    inputs = record["decisions"][0]["inputs"]
    assert inputs["finding_ids"] == ["F1"] and inputs["findings"] == [r.findings.flags[0].model_dump(mode="json")]
    assert inputs["context"] == {"supplier": "S08", "kind": "confirmation", "version": 1, "cases_seen_for_supplier": 0,
                                 "supplier_lead_time_days": 10, "po_above_authorization": False}
    assert record["writes"] == [e.model_dump(mode="json") for e in r.write_entries]
    assert (record["messages"], record["errors"], record["model"], record["calls"]) == ([], [], [], [])
    assert record["settings"]["authorization_limit"] == "set" and record["started_at"] == NOW.isoformat() == record["finished_at"]


def test_the_thresholds_of_each_rule(tmp_path, madeup_out):
    """Each rule that occurs on the made-up set cites the settings it read (RULE_SETTINGS of the routing): the price rules the two
    price thresholds, the lead time rules the tolerance and the supplier's own lead time (none when the settings give the supplier
    none), the questions the suppliers whose messages are off, the supplier rule the number of first cases and the marked
    suppliers, and the attachment and the uncompared items nothing."""
    d = deps(tmp_path, madeup_out)
    thresholds = {}
    for case in ("MU06", "MU07", "MU08", "MU11", "MU14", "MU15", "MU17", "MU20"):
        c, _ = run(d, madeup_out, case, f"2501{case[2:]}")
        thresholds |= {decision["rule_id"]: decision["threshold"] for decision in audit(c)["decisions"]}
    c, _ = run(with_settings(d, first_cases_review=1, review_suppliers=["S99"]), madeup_out, "MU01", "250101", now=LATER)
    thresholds |= {decision["rule_id"]: decision["threshold"] for decision in audit(c)["decisions"]}
    price, asked = {"price_pct": "2.0", "price_abs": "25.00"}, {"messages_off_suppliers": []}
    assert thresholds == {"R01": {}, "R02": {"lead_time_tolerance_days": 7, "supplier_lead_times": {"S14": 10}},
                          "R03": {"lead_time_tolerance_days": 7, "supplier_lead_times": {"S15": 10}}, "R04": price, "R05": price,
                          "R06": asked, "R07": asked, "R08": asked, "R09": {}, "R11": {"first_cases_review": 1, "review_suppliers": ["S99"]}}
    c, _ = run(with_settings(d, supplier_lead_times={}), madeup_out, "MU15", "250115", now=LATER)
    assert [(x["rule_id"], x["threshold"]) for x in audit(c)["decisions"]] == [("R03", {"lead_time_tolerance_days": 7, "supplier_lead_times": {}})]


def test_a_decision_cites_the_setting_of_p26_that_decided_it(tmp_path, madeup_out):
    """P26: an action that a rule of P26 decided cites that setting beside the settings its rule reads, and step 06 names it; at the
    default the same case cites what it cited before and its step 06 has no key "setting"."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU15", "250115")
    assert [(x["rule_id"], x["threshold"]) for x in audit(c)["decisions"]] == [
        ("R03", {"lead_time_tolerance_days": 7, "supplier_lead_times": {"S15": 10}})]
    assert all("setting" not in action for action in c.read_step("route")["actions"])
    c, _ = run(with_settings(d, always_take_delivery_date=True), madeup_out, "MU15", "250115", now=LATER)
    decisions = [(x["rule_id"], x["threshold"]) for x in audit(c)["decisions"]]
    assert decisions[0] == ("R02", {"lead_time_tolerance_days": 7, "supplier_lead_times": {"S15": 10}, "always_take_delivery_date": True})
    assert c.read_step("route")["actions"][0]["setting"] == "always_take_delivery_date"


def test_reapproval_is_recorded_with_the_limit_as_set_and_never_its_amount(tmp_path, madeup_out):
    """MU08 above a limit of half its PO's total: the price correction becomes R10, which names the rule it took its writes from, and
    its decision names the limit "set" beside the price thresholds of R04. Its request to the approver is a message recorded as not
    sent, which leaves the case as the rules route it and is no disposition. The amount is in no file of the case."""
    d = deps(tmp_path, madeup_out)
    limit = d.store.versions("250108")[0].total / 2                   # from the made-up PO's total, as test_po_store.py derives its limits
    limited = d.model_copy(update={"settings": d.settings.model_copy(update={"authorization_limit": limit}), "store": PoStore(d.store.root, limit)})
    c, r = run(limited, madeup_out, "MU08", "250108")
    assert [(a.rule_id, a.route, a.base_rule_id) for a in r.actions] == [("R10", "AUTO", "R04"), ("R01", "AUTO", None)] and r.status == "closed"
    [reapproval, _] = audit(c)["decisions"]
    assert reapproval["threshold"] == {"authorization_limit": "set", "price_pct": "2.0", "price_abs": "25.00"}
    assert reapproval["inputs"]["context"]["po_above_authorization"] is True
    assert r.messages == audit(c)["messages"] == [{"rule_id": "R10", "template": "reapproval", "items": [
        {"kind": "po_line_price", "line_id": "1", "article_code": "", "old_value": "12.50", "new_value": "12.70"},
        {"kind": "article_price", "line_id": "", "article_code": "KM-0801", "old_value": "", "new_value": "12.70"}],
        "finding_ids": ["F1"], "status": "not sent (no mailer)", "timestamp": NOW.isoformat()}]
    assert [row["decision"] for row in read_csv(record_dispositions(c, r))] == ["prepared (R10)"] * 2 + ["prepared (R01)"] * 2
    assert not [path for path in c.root.rglob("*") if path.is_file() and str(limit).encode() in path.read_bytes()]


def test_the_audit_records_the_reader_model_and_its_call(tmp_path, madeup_out):
    """MU08 read by the LLM reader over its recorded answer: the call with what it took, and the reader's model with the version and
    the hash of the reading prompt."""
    c, r = run(deps(tmp_path, madeup_out).model_copy(update={"reader": recorded_reader}), madeup_out, "MU08", "250108")
    assert r.status == "closed" and c.read_step("read_document")["reader"] == "llm:recorded:v2"
    record = audit(c)
    assert record["calls"] == [{"kind": "reader", "model": "synthetic", "input_tokens": 0, "output_tokens": 0, "cost_eur": None, "seconds": 0.0,
                                "request_id": None, "attempts": 1}]
    prompt = reading_request(c.input_files[0], "confirmation").system
    assert record["model"] == [{"role": "reader", "name": "synthetic", "prompt_version": "v2",
                                "system_prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest()}]


def test_the_audit_records_each_answer_of_the_decider_and_its_model(tmp_path, madeup_out):
    """MU03 read without its version quote and its item codes: neither the date nor the lines settle the version, so the decider is
    asked, once. Its answer is a call in the audit, and the model decider is the decider's model there."""
    client = ScriptedClient('{"choice": "1", "confidence": 0.9, "rationale": "the quantities are those of version 1"}')
    d = deps(tmp_path, madeup_out).model_copy(update={"reader": unquoted, "decider": LlmDecider(client)})
    c, r = run(d, madeup_out, "MU03", "250103")
    assert (r.version.version, r.version.method, r.status, len(client.requests)) == (1, "model", "closed", 1)
    record = audit(c)
    assert record["calls"] == [{"kind": "decider", "source": "model:scripted-model", "input_tokens": 50, "output_tokens": 8, "cost_eur": None,
                                "seconds": 0.25, "request_id": "r1"}]
    prompt = DECISION_PROMPT.read_text(encoding="utf-8").strip()
    assert record["model"] == [{"role": "decider", "name": "scripted", "prompt_version": "v1",
                                "system_prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest()}]


def test_a_line_match_decision_is_recorded_as_a_decider_call(tmp_path, madeup_out):
    """MU01 read with line 1's item code left out and a description that holds the PO code KM-1001: a code held in a text never
    makes a pair by itself, so the matching asks the decider which PO line the line answers. The answer pairs the line and is the
    one call of the audit."""
    def held_code(path, kind):
        doc = read_with_parser(path, kind)
        line = doc.lines[0].model_copy(update={"item_code": DocValue(), "description": DocValue(value="Vervangt KM-1001", text="Vervangt KM-1001")})
        return doc.model_copy(update={"lines": [line, *doc.lines[1:]]})

    client = ScriptedClient('{"choice": "1", "confidence": 0.9, "rationale": "the line names KM-1001"}')
    d = deps(tmp_path, madeup_out).model_copy(update={"reader": held_code, "decider": LlmDecider(client)})
    c, r = run(d, madeup_out, "MU01", "250101")
    assert r.status == "closed" and [request.user_text.splitlines()[0] for request in client.requests] == ["The question: line_match"]
    assert [(pair["po_line_ids"], pair["doc_line_ids"], pair["basis"]) for pair in c.read_step("match")["pairs"]][-1] == (["1"], ["1"], "model")
    assert [(call["kind"], call["source"]) for call in audit(c)["calls"]] == [("decider", "model:scripted-model")]


def test_the_answers_of_no_decider_are_recorded_too(tmp_path, madeup_out):
    """The same case with NoDecider: its answer chooses nothing, so the version cannot be selected; the answer is still a call."""
    c, r = run(deps(tmp_path, madeup_out).model_copy(update={"reader": unquoted}), madeup_out, "MU03", "250103")
    assert r.status == "review" and r.version.reason == "cannot select" and r.findings is None
    record = audit(c)
    assert [(call["kind"], call["source"]) for call in record["calls"]] == [("decider", "none")] and record["model"] == []


# --- dispositions ---

def test_dispositions_of_the_writes_and_of_the_questions(tmp_path, madeup_out):
    """The header of the protocol's template; one row per write, with the rule of its action, the field it wrote and the page and line
    of the document's value (else the rule); one row per item of a question; the note names the aid's folder, the rule and the
    finding. The case id is the evaluation's when the caller gives one, else the folder's. A second call appends."""
    d = deps(tmp_path, madeup_out)
    c, r = run(d, madeup_out, "MU08", "250108")
    path, folder = record_dispositions(c, r), c.case_id
    template = (REPO_ROOT / "evaluation" / "templates" / "dispositions.csv").read_text(encoding="utf-8").strip()
    assert path == c.root / "dispositions.csv" and path.read_text(encoding="utf-8").splitlines()[0] == template == ",".join(DISPOSITION_COLUMNS)
    rows = read_csv(path)
    assert [tuple(row.values()) for row in rows] == [
        (folder, "1", "1", "price", "prepared (R04)", "page 1, line 8", f"folder {folder}; rule R04; finding F1"),
        (folder, "1", "", "article_price", "prepared (R04)", "page 1, line 8", f"folder {folder}; rule R04; finding F1"),
        (folder, "1", "", "attach_document", "prepared (R01)", "R01", f"folder {folder}; rule R01"),
        (folder, "1", "", "set_status", "prepared (R01)", "R01", f"folder {folder}; rule R01")]
    record_dispositions(c, r)
    assert read_csv(path) == rows + rows and path.read_text(encoding="utf-8").count("case_id,") == 1
    c, r = run(d, madeup_out, "MU17", "250117")
    assert [tuple(row.values()) for row in read_csv(record_dispositions(c, r, case_id="C017"))] == [
        ("C017", "1", "3", "line_presence", "ask the supplier (R07)", "R07", f"folder {c.case_id}; rule R07; finding F1")]


def test_a_question_cites_the_value_on_the_document(tmp_path, madeup_out):
    """MU11: the quantity the confirmation prints stands on page 1, line 8; MU18: an extra line has no PO line, so its row names the
    document's line."""
    d = deps(tmp_path, madeup_out)
    c, r = run(d, madeup_out, "MU11", "250111")
    assert [(row["field"], row["line_id"], row["decision"], row["source"]) for row in read_csv(record_dispositions(c, r))] == [
        ("quantity", "1", "ask the supplier (R06)", "page 1, line 8")]
    c, r = run(d, madeup_out, "MU18", "250118")
    assert [(row["field"], row["line_id"], row["decision"]) for row in read_csv(record_dispositions(c, r))] == [
        ("line_presence", "3", "ask the supplier (R07)")]


def test_an_executed_write_is_an_exact_update_and_a_review_has_no_row(tmp_path, madeup_out):
    """MU14 through a writer that makes its changes: "Exact update executed". MU07 waits for the buyer, who records the disposition."""
    d = deps(tmp_path, madeup_out, writer=Executing())
    c, r = run(d, madeup_out, "MU14", "250114")
    assert [(row["field"], row["line_id"], row["decision"]) for row in read_csv(record_dispositions(c, r))] == [
        ("delivery_date", "1", "Exact update executed (R02)"), ("attach_document", "", "Exact update executed (R01)"),
        ("set_status", "", "Exact update executed (R01)")]
    c, r = run(d, madeup_out, "MU07", "250107")
    assert read_csv(record_dispositions(c, r)) == []


# --- the digest line, the context and the cart ---

def test_the_digest_line_in_dutch_and_in_english(tmp_path, madeup_out):
    """The PO, the supplier and the status, and the writes made, the changes prepared and the writes failed, each counted on its own."""
    d = deps(tmp_path, madeup_out)
    made, english = d.model_copy(update={"writer": Executing()}), with_settings(d, language="en")
    assert run(made, madeup_out, "MU01", "250101")[1].digest_line == "PO 250101 (S01): afgesloten, 2 schrijfacties"
    assert run(with_settings(made, language="en"), madeup_out, "MU01", "250101", now=LATER)[1].digest_line == "PO 250101 (S01): closed, 2 writes"
    assert run(d, madeup_out, "MU08", "250108")[1].digest_line == "PO 250108 (S08): afgesloten, 4 voorbereide wijzigingen"
    assert run(english, madeup_out, "MU08", "250108", now=LATER)[1].digest_line == "PO 250108 (S08): closed, 4 prepared changes"
    mixed = d.model_copy(update={"writer": Executing("done", "prepared", "prepared")})
    assert run(mixed, madeup_out, "MU14", "250114")[1].digest_line == "PO 250114 (S14): afgesloten, 1 schrijfactie, 2 voorbereide wijzigingen"
    assert run(d, madeup_out, "MU07", "250107")[1].digest_line == "PO 250107 (S07): ter beoordeling, geen schrijfacties"
    assert run(english, madeup_out, "MU07", "250107", now=LATER)[1].digest_line == "PO 250107 (S07): for review, no writes"
    assert run(d, madeup_out, "MU17", "250117")[1].digest_line == "PO 250117 (S17): wacht op de leverancier, geen schrijfacties"
    assert run(english, madeup_out, "MU17", "250117", now=LATER)[1].digest_line == "PO 250117 (S17): waiting for the supplier, no writes"
    assert run(english, madeup_out, "MU05", "250105")[1].digest_line == "PO 250105 (S05): failed, no writes"


def test_cases_seen_counts_the_closed_cases_of_the_same_supplier(tmp_path, madeup_out):
    """cases_seen_for_supplier counts the other cases that closed for the PO's supplier: a case in review does not count, nor does a
    case of another supplier. With first_cases_review at 1, a supplier without a closed case is new (R11) and goes to review."""
    d = deps(tmp_path, madeup_out)
    assert run(d, madeup_out, "MU02", "250102")[1].status == "closed"           # supplier S02
    assert run(d, madeup_out, "MU07", "250107")[1].status == "review"           # supplier S07
    strict = with_settings(d, first_cases_review=1)
    seen = {}
    for case, po_number in (("MU02", "250102"), ("MU07", "250107"), ("MU01", "250101")):
        c, r = run(strict, madeup_out, case, po_number, now=LATER)
        seen[case] = (c.read_step("route")["context"]["cases_seen_for_supplier"], r.status, [(a.rule_id, a.reason) for a in r.actions])
    assert seen == {"MU02": (1, "closed", [("R01", "attach and confirm")]), "MU07": (0, "review", [("R11", "new supplier")]),
                    "MU01": (0, "review", [("R11", "new supplier")])}


def test_the_context_of_the_routing(tmp_path, madeup_out):
    """The context comes from the selected version: its supplier, the supplier's lead time, the dates, price bases and item codes of
    its lines, whether it is above the authorization, and the case's document."""
    c, r = run(deps(tmp_path, madeup_out), madeup_out, "MU14", "250114")
    assert c.read_step("route")["context"] == {
        "supplier": "S14", "po_number": "250114", "version": 1, "po_date": {"1": "2026-11-16", "2": "2026-11-16"}, "po_basis": {"1": "1", "2": "1"},
        "po_item_code": {"1": "KM-1401", "2": "KM-1402"}, "po_above_authorization": False, "supplier_lead_time_days": 10,
        "cases_seen_for_supplier": 0, "document_path": str(c.input_files[0]), "kind": "confirmation"}


def test_a_cart_is_checked_against_the_po_of_its_export(tmp_path, madeup_out):
    """CART02, the screenshot read by the LLM reader over its recorded answer, against the PO filed from the ERP export. With a price
    threshold of 3 percent, the 2.5 percent difference on KM-2002 is corrected on the PO line and the article (R04); the PO line
    that is not in the cart goes to the buyer (R07). A cart gets no attachment and no status."""
    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"price_pct": Decimal("3.0")})).model_copy(update={"reader": recorded_reader})
    [version] = d.store.from_export(madeup_out / "CART02_export.csv", {})      # the empty map: each column is named after its field
    c, r = run(d, madeup_out, "CART02", "250202", kind="cart", document="CART02.png")
    assert r.status == "review" and (r.version.version, r.version.method) == (version.version, "reference") and r.supplier == "S22"
    assert [(a.rule_id, a.route, a.reason) for a in r.actions] == [("R07", "REVIEW", "could not be placed"), ("R04", "AUTO", "price within threshold")]
    assert [(e.op.kind, e.op.line_id, e.op.article_code, e.previous, e.new) for e in r.write_entries] == [
        ("po_line_price", "2", None, "40.00", "41.00"), ("article_price", None, "KM-2002", None, "41.00")]
    assert [(i.finding_id, i.field, i.reason) for i in r.review_items] == [("F1", "line_presence", "could not be placed")]
    assert r.digest_line == "voorcontrole PO 250202 (S22): ter beoordeling, 2 voorbereide wijzigingen"


# --- what a case is matched against: the PDF versions, or the PO as it stands (Task 40) ---

def export_of(path: Path, case_id: str, **first_line: str) -> Path:
    """The ERP export of the made-up PO of `case_id` (export_csv of the generator: the lines of its latest version), written to
    `path` with the cells of its first line given in `first_line` (column -> text) replaced."""
    spec = MadeUpSpec.model_validate_json((REPO_ROOT / "aid" / "madeup" / "spec" / f"{case_id}.json").read_text(encoding="utf-8"))
    rows = list(csv.reader(io.StringIO(export_csv(spec))))
    for column, text in first_line.items():
        rows[1][rows[0].index(column)] = text
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)
    return path


def filed_later(store: PoStore, po_number: str, look: str, seconds: int = 60) -> None:
    """Make `look` ("e1") of the PO filed `seconds` after the newest po.json of the PO's other folders, so that the order of filing
    the test needs does not rest on the clock."""
    folder = store.root / po_number
    newest = max(path.stat().st_mtime for path in folder.glob("*/po.json") if path.parent.name != look)
    os.utime(folder / look / "po.json", (newest + seconds, newest + seconds))


def test_select_version_gets_the_pdf_versions_for_a_store_of_pdfs(tmp_path, madeup_out, monkeypatch):
    """For a store that holds only PO PDFs a case is matched against the PDF versions, as before Task 40: select_version gets every
    version of the PO for a confirmation and the latest alone for a cart, here on PO 250103, which has two PDFs, and step 01 holds
    every version for both."""
    given = []

    def spy(doc, versions, decider):
        given.append(list(versions))
        return versioning.select_version(doc, versions, decider)
    monkeypatch.setattr("aid.pipeline.select_version", spy)
    d = deps(tmp_path, madeup_out)
    both = d.store.versions("250103")
    assert [v.version for v in both] == [1, 2] and d.store.snapshots("250103") == []
    confirmation, r = run(d, madeup_out, "MU03", "250103")
    cart, cart_result = run(d, madeup_out, "CART01", "250103", kind="cart", document="CART01.html", now=LATER)
    assert given == [both, both[-1:]] and (r.version.version, cart_result.version.version) == (1, 2)    # MU03 quotes version 1
    for case in (confirmation, cart):
        assert [PoVersion.model_validate(v) for v in case.read_step("po_versions")["versions"]] == both


def test_the_made_up_batch_writes_the_files_it_wrote(tmp_path, capsys, monkeypatch):
    """A golden comparison (rule 7 of Task 40): the made-up batch, run as python3 -B -m aid.demo runs it, writes the summary and, for
    each of its 22 cases, the step files, the disposition log and the write log that the code of e26bbb7, before Task 40, wrote. They
    are held against the record of that run (aid/tests/fixtures/made_up_batch.json, made by aid/tests/made_up_batch.py, whose
    docstring says how to make it again), by path and by the sha256 of the normalised content. Step 01 of the two carts is included:
    the look keeps the export's path and its sha256. Only the PO store differs, by design: e1 where it held v1. The record is that of the
    questions with the three tables, so this one run has the setting tables_in_messages on: the record stays as it is (1 January 2027)."""
    run, example = tmp_path / "run", tmp_path / "settings.example.json"
    settings = json.loads(demo.EXAMPLE_SETTINGS.read_text(encoding="utf-8"))
    example.write_text(json.dumps(settings | {"tables_in_messages": True}), encoding="utf-8")
    monkeypatch.setattr(demo, "EXAMPLE_SETTINGS", example)
    assert demo.main(["--out", str(run)]) == 0
    capsys.readouterr()
    recorded = json.loads(made_up_batch.FIXTURE.read_text(encoding="utf-8"))
    written = made_up_batch.record(run, REPO_ROOT)
    assert recorded["commit"] == "e26bbb7" and len(recorded["files"]) == 193
    assert [name for name in sorted(set(recorded["files"]) | set(written)) if recorded["files"].get(name) != written.get(name)] == []
    assert len([name for name in written if name.endswith("/steps/08_result.json")]) == 22
    for po_number in ("250201", "250202"):
        assert [p.name for p in (run / "po_store" / po_number).iterdir()] == ["e1"]


def drawn_po(path: Path, case_id: str, po_number: str) -> Path:
    """Version 1 of the made-up PO of `case_id` drawn by the generator into `path` under the PO number `po_number`, so that a PO
    can have a PDF with the lines of another."""
    spec = MadeUpSpec.model_validate_json((REPO_ROOT / "aid" / "madeup" / "spec" / f"{case_id}.json").read_text(encoding="utf-8"))
    pages = po_pages(spec, spec.po.versions[0])
    next(row for row in pages[0] if row.ref == "po_reference").texts[0].text = f"Inkooporder {po_number}"
    path.write_bytes(pdf_bytes(pages, path.name))
    return path


def test_a_cart_of_a_po_with_a_pdf_and_a_later_look_is_checked_against_the_look(tmp_path, madeup_out):
    """PO 250201 has a PDF (with MU03's lines) and, filed after it, the look of CART01's export: the look is the PO as it stands. A
    cart is matched against it alone, and CART01's page agrees with it line by line, while a confirmation of the same PO would get
    the PDF. Step 01 holds the look alone, read with the PDF's number and supplier, and the findings are taken against it."""
    d = deps(tmp_path, madeup_out)
    pdf = d.store.add(drawn_po(tmp_path / "250201.pdf", "MU03", "250201"))
    [look] = d.store.from_export(madeup_out / "CART01_export.csv", EXPORT_COLUMNS)
    filed_later(d.store, "250201", "e1")
    assert d.store.candidates("250201", "confirmation") == [pdf] and (look.version, look.supplier) == (1, "S03")
    c, r = run(d, madeup_out, "CART01", "250201", kind="cart", document="CART01.html")
    assert [PoVersion.model_validate(v) for v in c.read_step("po_versions")["versions"]] == [look]
    assert (r.status, r.version.version, r.findings.version, r.findings.flags, r.findings.uncompared) == ("closed", 1, 1, [], [])
    assert {line.item_code.value for line in look.document.lines} == {"KM-2101", "KM-2102", "KM-2103"}
    assert sorted({m.po_line_ids[0] for m in r.findings.matches if m.field == "line_presence"}) == ["1", "2", "3"]
    assert r.supplier == "S03"


def test_a_confirmation_of_a_po_with_an_export_and_one_pdf_selects_the_pdf(tmp_path, madeup_out):
    """PO 250101 has its PDF and, filed after it, a look from an export whose price of line 1 differs: the look is the PO as it
    stands, but a confirmation is never matched against an export while its PO has a PDF. MU01 is checked against the PDF version
    alone, as without the export, and closes."""
    d = deps(tmp_path, madeup_out)
    [look] = d.store.from_export(export_of(tmp_path / "MU01_export.csv", "MU01", unit_price="13.75"), EXPORT_COLUMNS)
    filed_later(d.store, "250101", "e1")
    [pdf] = d.store.versions("250101")
    assert d.store.as_it_stands("250101") == look and look.document.lines[0].unit_price.value == "13.75"
    c, r = run(d, madeup_out, "MU01", "250101")
    assert (r.status, r.version.version, r.version.reason, r.findings.flags) == ("closed", 1, "single version", [])
    assert [PoVersion.model_validate(v) for v in c.read_step("po_versions")["versions"]] == [pdf]
    assert c.read_step("route")["context"]["supplier"] == "S01"


def test_a_confirmation_of_a_po_known_from_an_export_only_is_compared_with_it(tmp_path, madeup_out):
    """A store that knows PO 250108 from an export only: a confirmation of it is matched against its look, the one candidate, which
    reads as version 1. MU08's price of line 1 (12.70 against the export's 12.50, within the thresholds) is found against it, and the
    look is what step 01 holds."""
    d = deps(tmp_path, madeup_out)
    store = PoStore(tmp_path / "exports_only", d.settings.authorization_limit)
    d = d.model_copy(update={"store": store})
    [look] = store.from_export(export_of(tmp_path / "MU08_export.csv", "MU08"), EXPORT_COLUMNS)
    assert store.versions("250108") == [] and store.candidates("250108", "confirmation") == [look]
    c, r = run(d, madeup_out, "MU08", "250108")
    assert (r.version.version, r.version.method, r.version.reason) == (1, "reference", "single version")
    assert [PoVersion.model_validate(v) for v in c.read_step("po_versions")["versions"]] == [look]
    assert [(f.field, f.po_line_ids, f.po_value.value, f.doc_value.value) for f in r.findings.flags] == [("price", ["1"], "12.50", "12.70")]
    assert r.findings.version == 1 and r.supplier == "S08"


# --- the readers and the upload ---

def test_the_parser_reader_refuses_what_it_cannot_read(tmp_path, madeup_out, monkeypatch):
    assert read_with_parser(madeup_out / "MU01_conf.pdf", "confirmation").reader == "parser:table_nl"
    with pytest.raises(ReaderError, match=r"^no template for MU05_conf\.pdf$"):
        read_with_parser(madeup_out / "MU05_conf.pdf", "confirmation")                     # a scan has no text
    for name, kind in (("CART01.html", "confirmation"), ("CART02.png", "cart"), ("MU01_conf.pdf", "cart"), ("CART02.png", "confirmation")):
        with pytest.raises(ReaderError, match=rf"^no template for {name}: the parser reads PDF confirmations and HTML cart pages only$"):
            read_with_parser(madeup_out / name, kind)

    def does_not_fit(pdf, template):
        raise ValueError("no row contains 'Pos'")

    monkeypatch.setattr("aid.pipeline.read_with_template", does_not_fit)
    with pytest.raises(ReaderError, match=r"^no template for MU01_conf\.pdf: no row contains 'Pos'$") as refused:
        read_with_parser(madeup_out / "MU01_conf.pdf", "confirmation")
    assert isinstance(refused.value.__cause__, ValueError)


def test_open_upload_case(tmp_path, madeup_out):
    c = open_upload_case(tmp_path / "cases", [madeup_out / "MU01_conf.pdf"], " 250101 ", "confirmation", NOW)
    assert (c.case_id, c.kind, c.po_number) == ("250101_20261112T090000", "confirmation", "250101")
    assert [p.name for p in c.input_files] == ["MU01_conf.pdf"] and c.input_files[0].read_bytes() == (madeup_out / "MU01_conf.pdf").read_bytes()
    unknown = open_upload_case(tmp_path / "cases", [madeup_out / "CART02.png"], "", "cart", NOW)
    assert (unknown.case_id, unknown.kind, unknown.po_number) == ("unknown_20261112T090000", "cart", None)
    with pytest.raises(ValueError, match="unknown case kind"):
        open_upload_case(tmp_path / "cases", [madeup_out / "MU01_conf.pdf"], "250101", "invoice", NOW)


# --- a PO read with a layout from the settings ---

ASSUMED = {"value": "1", "text": None, "source": None, "uncertain": False, "origin": "assumed"}     # a price basis per one as assumed, in step 02


def confirmation_of(po, path, prices: dict[str, str] | None = None):
    """A made-up supplier's confirmation of the stored PO version `po`, drawn at `path` in the layout the parser reads as table_nl:
    the PO's currency and Incoterm, and each of its lines with the texts the PO prints, the price of a line in `prices` (line id ->
    text) replaced. The Per column stays empty: this supplier prints no price basis."""
    doc = po.document
    rows = [Row([Text(0, po.supplier, BOLD, 14)]), Row([Text(0, "Orderbevestiging", BOLD, 12)]),
            Row([Text(0, f"Uw inkooporder {po.po_number}")]), Row([Text(0, "Datum: 05-11-2026")]),
            Row([Text(0, f"Valuta: {doc.currency.text}")]), Row([Text(0, f"Leveringsvoorwaarden: {doc.incoterm.text}")]),
            Row([Text(column.x, column.title, BOLD) for column in TABLE_NL_COLUMNS], gap=GAP, rule=True)]
    for line in doc.lines:
        texts = {"line_id": line.line_id, "item_code": line.item_code.text, "description": line.description.text,
                 "quantity": line.quantity.text, "unit": line.unit.text, "delivery_date": line.delivery_date.text,
                 "unit_price": (prices or {}).get(line.line_id, line.unit_price.text)}
        rows.append(Row([Text(column.x, texts[column.field]) for column in TABLE_NL_COLUMNS if column.field in texts]))
    path.write_bytes(pdf_bytes([rows], path.name))
    return path


def test_a_confirmation_without_a_basis_is_compared_with_a_po_whose_prices_are_per_piece(tmp_path, madeup_out):
    """The second made-up PO prints no price basis and is filed with its layout, which says that every price is per one unit. Its lines
    keep an empty price basis. The confirmation prints none either, so each of its lines is per one as assumed (aid/readers/
    price_basis.py), and the comparison reads each line of the PO without a basis as per one (fill_po_basis, recorded in step
    05_po_basis): the price that differs within the thresholds is taken over (R04, which counts a line without a basis as per one)
    and the case closes. The total is known, so the PO is known not to be above the authorization; the context keeps the PO as it is.
    A made-up PO shows the other side: its lines print their basis, and the prices of a confirmation without one are compared with
    it under the assumed per one, so that the case whose prices all agree closes by itself, the assumption kept in its step 02."""
    d = deps(tmp_path, madeup_out)
    po = d.store.add(ANDERS_PO, ANDERS_LAYOUT)
    assert (po.total, po.above_authorization) == (Decimal("4417.85"), False) and all(line.price_basis.missing for line in po.document.lines)
    document = confirmation_of(po, tmp_path / "anders_conf.pdf", prices={"1": "12,70"})     # 12,50 on the PO: 1.6 percent, 2,00 on the line
    c = open_upload_case(d.settings.cases_root, [document], po.po_number, "confirmation", NOW)
    r = run_case(c, d)
    assert r.status == "closed" and r.error is None
    assert (r.version.version, r.version.reason, r.supplier) == (1, "single version", "Proefleverancier S23")
    assert r.findings.uncompared == []
    assert [(f.field, f.po_line_ids, f.po_value.value, f.doc_value.value, f.detail) for f in r.findings.flags] == [
        ("price", ["1"], "12.50", "12.70", "different")]
    assert [m.po_line_ids for m in r.findings.matches if m.field == "price"] == [[str(n)] for n in range(2, 13)]     # eleven prices agree
    assert len(r.findings.matches) == 60                                         # five items a line but for one price, and the Incoterm
    assert [(a.rule_id, a.route) for a in r.actions] == [("R04", "AUTO"), ("R01", "AUTO")] and r.review_items == [] and r.messages == []
    assert [(e.op.kind, e.op.line_id, e.previous, e.new) for e in r.write_entries[:2]] == [
        ("po_line_price", "1", "12.50", "12.70"), ("article_price", None, None, "12.70")]
    context = c.read_step("route")["context"]
    assert (context["po_basis"], context["po_above_authorization"], context["po_item_code"]["1"]) == ({}, False, "KM-2301")
    assert c.read_step("po_versions")["versions"][0]["document"]["reader"] == "po_pdf:layout"
    assert [line["price_basis"] for line in c.read_step("read_document")["lines"]] == [ASSUMED] * 12
    filled = {"version": 1, "filled": [str(n) for n in range(1, 13)]}
    assert c.read_step("po_basis") == filled and [step["payload"] for step in audit(c)["steps"] if step["name"] == "po_basis"] == [filled]
    assert all(line.price_basis.missing for line in d.store.versions(po.po_number)[0].document.lines)          # the store keeps the PO

    made_up = d.store.versions("250108")[0]                                      # a made-up PO: every line prints its basis
    assert [line.price_basis.value for line in made_up.document.lines] == ["1", "1"]
    c2 = open_upload_case(d.settings.cases_root, [confirmation_of(made_up, tmp_path / "250108_conf.pdf")], "250108", "confirmation", NOW)
    r2 = run_case(c2, d)
    assert [line["price_basis"] for line in c2.read_step("read_document")["lines"]] == [ASSUMED] * 2
    assert (r2.findings.uncompared, r2.findings.flags) == ([], []) and [m.value for m in r2.findings.matches if m.field == "price"] == [
        "12.50", "0.42"]
    assert r2.status == "closed" and [e.op.kind for e in r2.write_entries] == ["attach_document", "set_status"]
    assert "05_po_basis.json" not in step_names(c2)                              # every line of the PO states its basis: none filled


def test_a_cart_without_a_basis_is_compared_with_a_po_whose_prices_are_per_piece_as_it_stands(tmp_path, madeup_out):
    """A cart's lines are not settled (aid/readers/price_basis.py settles a confirmation's), so the comparison reads the PO of a cart
    as it stands: a webshop's cart that prints no price basis is compared with the second made-up PO, whose lines state none either,
    price by price, and nothing is filled (no step 05_po_basis). Read as per one, the PO's lines would leave every price of such a
    cart "unknown price basis"."""
    d = deps(tmp_path, madeup_out)
    po = d.store.add(ANDERS_PO, ANDERS_LAYOUT)
    page = tmp_path / "anders_cart.html"
    page.write_text(cart_html(po, "none", NOW.date()).replace(CART_HEADING, po.supplier), encoding="utf-8")
    c = open_upload_case(d.settings.cases_root, [page], po.po_number, "cart", NOW)
    r = run_case(c, d)
    assert {line["price_basis"]["value"] for line in c.read_step("read_document")["lines"]} == {None}
    assert (r.findings.flags, r.findings.uncompared) == ([], []) and len([m for m in r.findings.matches if m.field == "price"]) == 12
    assert r.status == "closed" and "05_po_basis.json" not in step_names(c)


def test_the_fill_of_the_po_is_recorded_only_when_a_line_was_filled(tmp_path, madeup_out):
    """Step 05_po_basis is written, and recorded in the audit, only when the comparison read a line of the PO that states no basis as
    per one (the second made-up PO, above). A step file that an earlier attempt of the case left is removed when this run fills
    nothing: for a PO whose lines all state their basis, and when no version is selected."""
    d = deps(tmp_path, madeup_out)
    for po_number, now in (("250108", NOW), ("999999", LATER)):
        c = open_upload_case(d.settings.cases_root, [madeup_out / "MU08_conf.pdf"], po_number, "confirmation", now)
        (c.root / "steps").mkdir(exist_ok=True)
        (c.root / "steps" / "05_po_basis.json").write_text('{"version": 1, "filled": ["1"]}', encoding="utf-8")    # an earlier attempt's
        r = run_case(c, d)
        assert r.error is None and "05_po_basis.json" not in step_names(c), po_number
        assert "po_basis" not in [step["name"] for step in audit(c)["steps"]], po_number


# --- P29: a price basis in doubt goes to the buyer under the pipeline's own rule K01 ---

UNVERIFIED = "unreadable or unverified source"


def confirmation_with_amounts(po, path, amounts: dict[str, str], prices: dict[str, str] | None = None):
    """A made-up supplier's confirmation of the stored PO version `po`, drawn at `path` as confirmation_of draws one but for two
    columns: the price column is titled "Prijs per stuk", which states the basis per one for every line, and in the place of the Per
    column stands "Bedrag", with the amount of each line in `amounts` (line id -> text; none for a line not in it). The parser
    reads no column of either title word but "Prijs", and nothing of "Bedrag"."""
    doc = po.document
    titles = (("Pos", "line_id", 0), ("Artikel", "item_code", 25), ("Omschrijving", "description", 117), ("Aantal", "quantity", 262),
              ("Eenheid", "unit", 300), ("Prijs per stuk", "unit_price", 345), ("Bedrag", "amount", 415), ("Leverdatum", "delivery_date", 460))
    rows = [Row([Text(0, po.supplier, BOLD, 14)]), Row([Text(0, "Orderbevestiging", BOLD, 12)]),
            Row([Text(0, f"Uw inkooporder {po.po_number}")]), Row([Text(0, "Datum: 05-11-2026")]),
            Row([Text(0, f"Valuta: {doc.currency.text}")]), Row([Text(0, f"Leveringsvoorwaarden: {doc.incoterm.text}")]),
            Row([Text(x, title, BOLD) for title, _, x in titles], gap=GAP, rule=True)]
    for line in doc.lines:
        texts = {"line_id": line.line_id, "item_code": line.item_code.text, "description": line.description.text,
                 "quantity": line.quantity.text, "unit": line.unit.text, "delivery_date": line.delivery_date.text,
                 "unit_price": (prices or {}).get(line.line_id, line.unit_price.text), "amount": amounts.get(line.line_id)}
        rows.append(Row([Text(x, texts[field]) for _, field, x in titles if texts[field]]))
    path.write_bytes(pdf_bytes([rows], path.name))
    return path


def doubted(tmp_path, d, po_number: str = "250109", now: datetime = NOW):
    """A case of a confirmation of the made-up PO 250109 (200 pieces at 12,50, and 25 at 0,95, each per one) whose title states per
    one while the amount of line 1, 25,00, is what 200 pieces at 12,50 make per 100; line 2 confirms 0,96, within the thresholds, its
    amount 24,00 per one. Uploaded as a case of `po_number`; returns the case."""
    po = d.store.versions("250109")[0]
    document = confirmation_with_amounts(po, tmp_path / f"doubt_{po_number}_{now:%H%M}.pdf", {"1": "25,00", "2": "24,00"}, prices={"2": "0,96"})
    return open_upload_case(d.settings.cases_root, [document], po_number, "confirmation", now)


def test_a_price_basis_in_doubt_goes_to_the_buyer_under_its_own_rule(tmp_path, madeup_out):
    """The title of the price column states per one, and the amount of line 1 proves per 100: its basis is in doubt (aid/readers/
    price_basis.py), marked uncertain, and its price is left uncompared, "unreadable or unverified source". The routing gives that
    item to R09; the pipeline moves it into an action of its own rule K01, "price basis in doubt", at R09's place: R09, left
    without an item, is dropped, the change of line 2 within the thresholds is prepared (R04), and R01 stays last. The finding is one
    review item, under the new reason, and the case is in review. The audit's decision of K01 cites no setting and holds the price
    basis of the line in doubt as step 02 does."""
    d = deps(tmp_path, madeup_out)
    c = doubted(tmp_path, d)
    r = run_case(c, d)
    basis = c.read_step("read_document")["lines"][0]["price_basis"]
    assert (basis["value"], basis["origin"], basis["uncertain"], basis["doubt"]["basis"], basis["doubt"]["by"], basis["doubt"]["text"]) == (
        "1", "title", True, "100", "amount", "25,00")
    assert [(u.field, u.po_line_ids, u.reason) for u in r.findings.uncompared] == [("price", ["1"], UNVERIFIED)]
    assert price_flags(r) == [(["2"], "0.95", "0.96")]
    assert [(a.rule_id, a.route, a.finding_ids, a.reason) for a in r.actions] == [
        ("R04", "AUTO", ["F1"], "price within threshold"), ("K01", "REVIEW", ["U1"], "price basis in doubt"),
        ("R01", "AUTO", [], "attach and confirm")]
    assert [(i.item_id, i.finding_id, i.field, i.reason) for i in r.review_items] == [("RI1", "U1", "price", "price basis in doubt")]
    assert r.status == "review" and [e.op.kind for e in r.write_entries] == ["po_line_price", "article_price", "attach_document"]
    assert c.read_step("route")["actions"][1]["rule_id"] == "K01"
    [decision] = [x for x in audit(c)["decisions"] if x["rule_id"] == "K01"]
    assert (decision["threshold"], decision["result"], decision["inputs"]["finding_ids"]) == ({}, "REVIEW", ["U1"])
    assert decision["inputs"]["findings"] == [r.findings.uncompared[0].model_dump(mode="json")] and decision["inputs"]["price_basis"] == {"1": basis}
    assert all("price_basis" not in x["inputs"] for x in audit(c)["decisions"] if x["rule_id"] != "K01")


def test_a_price_basis_in_doubt_survives_the_fill_of_a_po_whose_prices_are_per_piece(tmp_path, madeup_out):
    """The doubt against the second made-up PO, whose lines state no basis: the comparison reads them as per one (step 05_po_basis),
    and the doubt of line 4 (1.000 pieces at 0,42 per one, and 4,20 as its amount, which they make per 100) still leaves its price
    uncompared, under K01. Line 2, whose price reads as no number ("n.t.b."), is left uncompared for that reason too: its item stays
    with R09, which keeps it, and K01 follows R09. Line 1 confirms 12,70 with the amount 127,00 that proves the title's per one,
    within the thresholds (R04); R01 stays last. Each finding is one review item."""
    d = deps(tmp_path, madeup_out)
    po = d.store.add(ANDERS_PO, ANDERS_LAYOUT)
    document = confirmation_with_amounts(po, tmp_path / "anders_doubt.pdf", {"1": "127,00", "4": "4,20"}, prices={"1": "12,70", "2": "n.t.b."})
    c = open_upload_case(d.settings.cases_root, [document], po.po_number, "confirmation", NOW)
    r = run_case(c, d)
    assert c.read_step("po_basis") == {"version": 1, "filled": [str(n) for n in range(1, 13)]}
    assert [(u.field, u.po_line_ids, u.reason) for u in r.findings.uncompared] == [("price", ["2"], UNVERIFIED), ("price", ["4"], UNVERIFIED)]
    assert price_flags(r) == [(["1"], "12.50", "12.70")] and len([m for m in r.findings.matches if m.field == "price"]) == 9
    assert [(a.rule_id, a.route, a.finding_ids, a.reason) for a in r.actions] == [
        ("R04", "AUTO", ["F1"], "price within threshold"), ("R09", "REVIEW", ["U1"], UNVERIFIED),
        ("K01", "REVIEW", ["U2"], "price basis in doubt"), ("R01", "AUTO", [], "attach and confirm")]
    assert [(i.finding_id, i.reason) for i in r.review_items] == [("U1", UNVERIFIED), ("U2", "price basis in doubt")]
    assert r.status == "review"


def test_a_price_basis_in_doubt_has_no_rule_of_its_own_where_the_case_goes_to_the_buyer_whole(tmp_path, madeup_out):
    """Where the whole case goes to the buyer, its one action keeps every finding and K01 makes none: for a new supplier (R11 of the
    routing, with "Eerste zaken van een leverancier" above 0) and for a PO the aid guessed (G01), the doubt is one review item under
    that action's reason, as every other finding, and is named by the review page. Without a version nothing is compared, and the
    routing's item "no version selected", which names no finding, stays."""
    d = deps(tmp_path, madeup_out)
    new = doubted(tmp_path, d)
    r = run_case(new, with_settings(d, first_cases_review=5))
    assert [(a.rule_id, a.finding_ids, a.reason) for a in r.actions] == [("R11", ["F1", "U1"], "new supplier")]
    assert [(i.finding_id, i.reason) for i in r.review_items] == [("F1", "new supplier"), ("U1", "new supplier")] and r.status == "review"

    guessed = doubted(tmp_path, d, now=LATER)
    meta = json.loads((guessed.root / "case.json").read_text(encoding="utf-8")) | {"po_found_by": "held number"}
    (guessed.root / "case.json").write_text(json.dumps(meta), encoding="utf-8")
    r = run_case(load_case(d.settings.cases_root, guessed.case_id), d)
    assert [(a.rule_id, a.finding_ids) for a in r.actions] == [("G01", ["F1", "U1"])]
    assert [(i.finding_id, i.reason) for i in r.review_items] == [("F1", GUESSED_PO), ("U1", GUESSED_PO)] and r.status == "review"

    unknown = doubted(tmp_path, d, po_number="259999", now=LATER + timedelta(minutes=1))
    r = run_case(unknown, d)
    assert r.findings is None and [(a.rule_id, a.route, a.finding_ids, a.reason) for a in r.actions] == [
        ("R09", "REVIEW", [], "no version selected")]
    assert [(i.finding_id, i.reason) for i in r.review_items] == [(None, "no version selected")] and r.status == "review"


PRACTICE = REPO_ROOT / "aid" / "basis_practice"


class PracticeAnswer:
    """A model that answers any document with the reading of a perfect reader, under prompt version 2, of one confirmation of the
    practice set of the price basis (aid/basis_practice): its spec's expected reading."""
    name = "practice"

    def __init__(self, case: str):
        spec = next(spec for spec in load_practice_specs(PRACTICE / "spec") if spec.case_id == case)
        self.answer = perfect_reading(spec).model_dump_json()

    def complete(self, request):
        return LlmResponse(text=self.answer, model=self.name, input_tokens=1, output_tokens=1, seconds=0.0)


def test_a_basis_on_the_line_that_its_amount_contradicts_goes_to_the_buyer_under_its_own_rule(tmp_path, madeup_out):
    """PB09 of the practice set against its PO, read by the LLM reader as a perfect reader reads it and settled: every line prints its
    basis, and line 5 prints 1 where its amount, 48,00 for 400 at 12,00, proves 100. That basis is in doubt, so its price is left
    uncompared and goes to the buyer under K01, one item; the prices of lines 1 to 4 are compared with the PO after conversion and
    agree, and the case is in review."""
    d = deps(tmp_path, madeup_out)
    d.store.add(PRACTICE / "out" / "PB09_po_v1.pdf")
    reader = lambda path, kind: read_supplier_document(path, PracticeAnswer("PB09"), kind)
    c = open_upload_case(d.settings.cases_root, [PRACTICE / "out" / "PB09_conf.pdf"], "250409", "confirmation", NOW)
    r = run_case(c, d.model_copy(update={"reader": reader}))
    basis = c.read_step("read_document")["lines"][4]["price_basis"]
    assert (basis["value"], basis["uncertain"], basis["doubt"]["basis"], basis["doubt"]["by"], basis["doubt"]["text"]) == (
        "1", True, "100", "amount", "48,00")
    assert [(u.field, u.po_line_ids, u.reason) for u in r.findings.uncompared] == [("price", ["5"], UNVERIFIED)]
    assert r.findings.flags == [] and [m.po_line_ids for m in r.findings.matches if m.field == "price"] == [["1"], ["2"], ["3"], ["4"]]
    assert [(a.rule_id, a.route, a.finding_ids, a.reason) for a in r.actions if a.rule_id != "R01"] == [
        ("K01", "REVIEW", ["U1"], "price basis in doubt")]
    assert [(i.finding_id, i.field, i.reason) for i in r.review_items] == [("U1", "price", "price basis in doubt")]
    assert r.status == "review" and r.error is None


# --- Task 43: the values entered in Exact count in the next comparison ---

FILED = datetime(2026, 11, 1, 9, 0)                  # when the store filed its POs in these tests: before every case and every tick
TICKED = NOW + timedelta(hours=1)                    # when the buyer ticked a change as entered in Exact
ENTERED_STEPS = sorted([*STEP_FILES, "03_entered.json"])
AUDIT_STEPS = ["po_versions", "read_document", "version", "match", "compare", "route", "execute", "result"]


def with_list(tmp_path, madeup_out, settings=None):
    """deps() as the runner builds its Deps: the prepared writer into <cases_root>/prepared, where the pipeline reads the list "In
    Exact invoeren" and its marks. Every version of the store is filed at FILED, before every case and every tick, so that no test
    rests on the day it runs."""
    d = deps(tmp_path, madeup_out, writer=PreparedWriter(tmp_path / "cases" / "prepared"), settings=settings)
    for stored in d.store.root.glob("*/*/po.json"):
        os.utime(stored, (FILED.timestamp(), FILED.timestamp()))
    return d


def ticked(d, case, kind: str = "po_line_price", at: datetime = TICKED, what: str = "entered") -> list[str]:
    """The open changes of this kind that the case asked, marked as the buyer marks them on the tab, at `at`: their entry ids."""
    prepared = d.settings.cases_root / "prepared"
    ids = [entry_id for change in open_changes(prepared) if change.kind == kind and case.case_id in change.case_ids for entry_id in change.ids]
    assert ids and mark(prepared, ids, what, at) == len(ids)
    return ids


def again(d, document: Path, po_number: str, now: datetime, kind: str = "confirmation"):
    """A case opened from this document and run: the case and its result."""
    c = open_upload_case(d.settings.cases_root, [document], po_number, kind, now)
    return c, run_case(c, d)


def price_flags(result) -> list[tuple]:
    return [(f.po_line_ids, f.po_value.value, f.doc_value.value) for f in result.findings.flags if f.field == "price"]


def step_names(c) -> list[str]:
    return sorted(path.name for path in (c.root / "steps").iterdir())


def test_a_second_confirmation_with_the_entered_price_has_no_price_flag(tmp_path, madeup_out):
    """MU08 confirms 12.70 where the order prints 12.50, within the thresholds: the rules prepare the change. While it is only
    asked, a second confirmation with that price is compared with the order as printed, as before this task. Once the buyer has
    entered the price and ticked it, the next confirmation is compared with 12.70: no price flag, no change prepared again, and
    step 03_entered of the case, which is a step of the audit record too, names the value that took the printed one's place. Step
    01 keeps the version as the store holds it."""
    d = with_list(tmp_path, madeup_out)
    prepared = d.settings.cases_root / "prepared"
    first, r1 = run(d, madeup_out, "MU08", "250108")
    assert (r1.status, price_flags(r1)) == ("closed", [(["1"], "12.50", "12.70")]) and step_names(first) == sorted(STEP_FILES)
    asked, r2 = again(d, confirmation_again(tmp_path / "MU08_asked.pdf", "MU08"), "250108", LATER)
    assert price_flags(r2) == [(["1"], "12.50", "12.70")] and step_names(asked) == sorted(STEP_FILES)       # not ticked: as printed
    assert [step["name"] for step in audit(asked)["steps"]] == AUDIT_STEPS and "entered" not in audit(asked)["timings"]
    assert len(ticked(d, first)) == 2                                            # one change, asked by both cases
    second, r3 = again(d, confirmation_again(tmp_path / "MU08_second.pdf", "MU08"), "250108", LATER + timedelta(minutes=1))
    assert (r3.status, r3.findings.flags, r3.findings.uncompared, r3.review_items) == ("closed", [], [], [])
    assert ("price", ["1"], "12.70") in [(m.field, m.po_line_ids, m.value) for m in r3.findings.matches]
    assert [(a.rule_id, a.route) for a in r3.actions] == [("R01", "AUTO")]
    assert [e.op.kind for e in r3.write_entries] == ["attach_document", "set_status"]
    record = {"version": 1, "replaced": [{"line_id": "1", "field": "price", "was": "12.50", "entered": "12.70",
                                          "marked_at": TICKED.isoformat(), "by": "buyer"}]}
    assert second.read_step("entered") == record and step_names(second) == ENTERED_STEPS
    recorded = audit(second)
    assert [step["name"] for step in recorded["steps"]] == [*AUDIT_STEPS[:3], "entered", *AUDIT_STEPS[3:]]
    assert recorded["steps"][3]["payload"] == record and "entered" in recorded["timings"]
    [stored] = d.store.versions("250108")
    assert [PoVersion.model_validate(v) for v in second.read_step("po_versions")["versions"]] == [stored]
    assert stored.document.lines[0].unit_price.value == "12.50" and second.read_step("route")["context"]["version"] == 1
    assert [(change.kind, change.state, len(change.ids)) for change in changes(prepared)[0]] == [
        ("po_line_price", "entered", 2), ("article_price", "open", 2)]            # nothing asked a third time


def test_one_that_returns_to_the_old_price_is_flagged_against_the_entered_price(tmp_path, madeup_out):
    """After the buyer entered 12.70, a confirmation that names the old 12.50 again differs from what Exact holds: the price flag
    has the entered price as the order's value, without a text or a source, and the rules, within the thresholds, prepare the
    change from the entered price back to the old one."""
    d = with_list(tmp_path, madeup_out)
    first, _ = run(d, madeup_out, "MU08", "250108")
    ticked(d, first)
    back, r = again(d, confirmation_again(tmp_path / "MU08_back.pdf", "MU08", prices={"1": "12.50"}), "250108", LATER)
    assert [(f.field, f.po_line_ids, f.detail) for f in r.findings.flags] == [("price", ["1"], "different")]
    assert (r.findings.flags[0].po_value, r.findings.flags[0].doc_value.value) == (DocValue(value="12.70"), "12.50")
    assert [(a.rule_id, a.route) for a in r.actions] == [("R04", "AUTO"), ("R01", "AUTO")] and r.status == "closed"
    assert [(e.op.kind, e.op.old_value, e.op.new_value) for e in r.write_entries[:2]] == [
        ("po_line_price", "12.70", "12.50"), ("article_price", None, "12.50")]
    [asked] = [change for change in open_changes(d.settings.cases_root / "prepared") if change.kind == "po_line_price"]
    assert (asked.old_value, asked.new_value, asked.case_ids) == ("12.70", "12.50", [back.case_id])
    assert back.read_step("entered")["replaced"][0]["entered"] == "12.70"


def test_a_newer_version_is_compared_as_it_is(tmp_path, madeup_out):
    """Rule 3: Exact printed the order again after the buyer entered and ticked the price, as version 2 with that price. A
    confirmation that quotes version 2 is compared with it as it is: nothing is laid over it, and the case has no step
    03_entered. A late confirmation that quotes version 1 is compared with version 1 and the entered price. Had version 2, with
    yet another price, come in before the tick, the tick would count for it too, and step 03_entered names that version."""
    d = with_list(tmp_path, madeup_out)
    first, _ = run(d, madeup_out, "MU08", "250108")
    ticked(d, first)
    d.store.add(newer_po(tmp_path / "MU08_po_v2.pdf", "MU08", 2, {"1": "12.70"}))
    filed_on(d.store, "250108", "v2", TICKED + timedelta(hours=1))
    newer, r = again(d, confirmation_again(tmp_path / "MU08_v2.pdf", "MU08", prices={"1": "12.70"}, quoted=2), "250108", LATER)
    assert (r.version.version, r.version.reason, r.findings.flags, r.status) == (2, "quotes version 2", [], "closed")
    assert step_names(newer) == sorted(STEP_FILES)
    late, r = again(d, confirmation_again(tmp_path / "MU08_v1.pdf", "MU08", quoted=1), "250108", LATER + timedelta(minutes=2))
    assert (r.version.version, r.findings.flags) == (1, []) and late.read_step("entered")["replaced"][0]["entered"] == "12.70"
    assert late.read_step("entered")["version"] == 1
    other = with_list(tmp_path / "before the tick", madeup_out)
    first, _ = run(other, madeup_out, "MU08", "250108")
    other.store.add(newer_po(tmp_path / "MU08_po_v2_other.pdf", "MU08", 2, {"1": "12.80"}))
    filed_on(other.store, "250108", "v2", TICKED - timedelta(minutes=30))         # version 2 came in before the tick
    ticked(other, first)
    before, r = again(other, confirmation_again(tmp_path / "MU08_before.pdf", "MU08", quoted=2), "250108", LATER + timedelta(minutes=3))
    assert r.findings.flags == [] and step_names(before) == ENTERED_STEPS
    assert before.read_step("entered") == {"version": 2, "replaced": [{"line_id": "1", "field": "price", "was": "12.80", "entered": "12.70",
                                                                         "marked_at": TICKED.isoformat(), "by": "buyer"}]}


def test_a_newer_print_that_contradicts_a_tick_ends_it(tmp_path, madeup_out):
    """The review round, W9 (findings 9 and 10): the buyer ticks 12.70 without entering it, and Exact prints the order again with
    the old 12.50, filed after the tick. The supplier's second confirmation at 12,70, which quotes the new print, is flagged against
    it and the rules prepare the change in the ordinary way; its row stands on the list as open, with the row of the first case,
    so that no case closes as confirmed on a tick that the newest print contradicts. A late confirmation that quotes version 1 is
    compared with version 1 as it was printed too: the value is laid over no version. Once the buyer has entered the price and
    ticks again, that tick counts."""
    d = with_list(tmp_path, madeup_out)
    prepared = d.settings.cases_root / "prepared"
    first, _ = run(d, madeup_out, "MU08", "250108")
    ids = ticked(d, first)
    d.store.add(newer_po(tmp_path / "MU08_po_v2.pdf", "MU08", 2, {"1": "12.50"}))
    filed_on(d.store, "250108", "v2", TICKED + timedelta(hours=1))
    second, r = again(d, confirmation_again(tmp_path / "MU08_v2.pdf", "MU08", quoted=2), "250108", LATER)
    assert (r.version.version, price_flags(r), r.status) == (2, [(["1"], "12.50", "12.70")], "closed")
    assert [(a.rule_id, a.route) for a in r.actions] == [("R04", "AUTO"), ("R01", "AUTO")] and step_names(second) == sorted(STEP_FILES)
    [asked] = [change for change in changes(prepared)[0] if change.kind == "po_line_price"]
    assert (asked.state, asked.case_ids, asked.ids[:1]) == ("open", [first.case_id, second.case_id], ids)       # on the list again
    late, r = again(d, confirmation_again(tmp_path / "MU08_v1.pdf", "MU08", quoted=1), "250108", LATER + timedelta(minutes=1))
    assert (r.version.version, price_flags(r)) == (1, [(["1"], "12.50", "12.70")]) and step_names(late) == sorted(STEP_FILES)
    [asked] = [change for change in changes(prepared)[0] if change.kind == "po_line_price"]
    assert mark(prepared, asked.ids, "entered", TICKED + timedelta(hours=2)) == 3   # entered now, and ticked again: three cases asked it
    after, r = again(d, confirmation_again(tmp_path / "MU08_after.pdf", "MU08", quoted=2), "250108", LATER + timedelta(minutes=2))
    assert r.findings.flags == [] and after.read_step("entered")["replaced"][0] | {"marked_at": ""} == {
        "line_id": "1", "field": "price", "was": "12.50", "entered": "12.70", "marked_at": "", "by": "buyer"}


def test_an_export_that_contradicts_a_tick_ends_it_for_a_confirmation_too(tmp_path, madeup_out):
    """W9 (finding 9): a confirmation is compared with the PDF, never with an export. An export filed after the tick that shows
    the old price still ends the tick: the second confirmation at 12,70 is flagged against version 1 as it was printed, and is not
    closed as confirmed on the tick."""
    d = with_list(tmp_path, madeup_out)
    prepared = d.settings.cases_root / "prepared"
    first, _ = run(d, madeup_out, "MU08", "250108")
    ticked(d, first)
    export = tmp_path / "export_after.csv"
    export.write_text("po_number,line_id,item_code,description,quantity,unit,unit_price,price_basis,delivery_date\n"
                      "250108,1,KM-0801,Manometer 0-10 bar,3,st,12.50,1,2026-11-16\n250108,2,KM-0802,Zeskantbout M10 x 40,50,st,0.42,1,2026-11-16\n",
                      encoding="utf-8")
    assert d.store.from_export(export, {name: name for name in export.read_text(encoding="utf-8").splitlines()[0].split(",")})
    filed_on(d.store, "250108", "e1", TICKED + timedelta(hours=1))
    second, r = again(d, confirmation_again(tmp_path / "MU08_again.pdf", "MU08"), "250108", LATER)
    assert (r.version.version, price_flags(r)) == (1, [(["1"], "12.50", "12.70")]) and step_names(second) == sorted(STEP_FILES)
    [asked] = [change for change in changes(prepared)[0] if change.kind == "po_line_price"]
    assert asked.state == "open" and len(asked.ids) == 2
    reopened = [json.loads(line) for line in (prepared / MARKS_FILE).read_text(encoding="utf-8").splitlines()][-1]
    assert (reopened["mark"], reopened["by"]) == ("reopened", "export")


def test_select_version_gets_the_same_versions(tmp_path, madeup_out, monkeypatch):
    """Rule 1: with entered values on the list, select_version is given what the store gives, as before this task: every PDF
    version for a confirmation and the PO as it stands alone for a cart, each as the store holds it, without an entered value."""
    given = []

    def spy(doc, versions, decider):
        given.append(list(versions))
        return versioning.select_version(doc, versions, decider)
    monkeypatch.setattr("aid.pipeline.select_version", spy)
    d = with_list(tmp_path, madeup_out)
    first, _ = run(d, madeup_out, "MU08", "250108")
    ticked(d, first)
    d.store.add(newer_po(tmp_path / "MU08_po_v2.pdf", "MU08", 2, {"1": "12.80"}))
    filed_on(d.store, "250108", "v2", FILED)
    both = d.store.versions("250108")
    second, r = again(d, confirmation_again(tmp_path / "MU08_v1.pdf", "MU08", quoted=1), "250108", LATER)
    assert given[-1] == both and [version.document.lines[0].unit_price.value for version in given[-1]] == ["12.50", "12.80"]
    assert r.findings.flags == [] and len(second.read_step("entered")["replaced"]) == 1                     # the entered value counted
    [look] = d.store.from_export(madeup_out / "CART01_export.csv", EXPORT_COLUMNS)
    filed_on(d.store, "250201", "e1", FILED)
    page = tmp_path / "CART01.html"
    page.write_text((madeup_out / "CART01.html").read_text(encoding="utf-8").replace("€ 4,10", "€ 4,15"), encoding="utf-8")
    cart, r = again(d, page, "250201", LATER + timedelta(minutes=1), kind="cart")
    assert price_flags(r) == [(["2"], "4.10", "4.15")]
    ticked(d, cart)
    shown = tmp_path / "shown again" / "CART01.html"
    shown.parent.mkdir()
    shown.write_text(page.read_text(encoding="utf-8") + "<!-- shown again -->", encoding="utf-8")
    cart2, r = again(d, shown, "250201", LATER + timedelta(minutes=2), kind="cart")
    assert given[-1] == given[-2] == d.store.candidates("250201", "cart") == [look]
    assert given[-1][0].document.lines[1].unit_price.value == "4.10"
    assert r.findings.flags == [] and cart2.read_step("entered")["replaced"][0]["entered"] == "4.15"


def test_a_cart_is_compared_through_the_same_step(tmp_path, madeup_out):
    """Rule 7: a cart is checked against its order as it stands, a look from an export, with the entered values laid over it. After
    the buyer entered the price that the rules prepared for a cart, the same cart shown again has no price flag; a look from an
    export filed after the tick is taken as it is."""
    d = with_list(tmp_path, madeup_out)
    d.store.from_export(madeup_out / "CART01_export.csv", EXPORT_COLUMNS)
    filed_on(d.store, "250201", "e1", FILED)
    page = tmp_path / "CART01.html"
    page.write_text((madeup_out / "CART01.html").read_text(encoding="utf-8").replace("€ 4,10", "€ 4,15"), encoding="utf-8")
    first, r = again(d, page, "250201", NOW, kind="cart")
    assert (r.status, price_flags(r), [(a.rule_id, a.route) for a in r.actions]) == ("closed", [(["2"], "4.10", "4.15")], [("R04", "AUTO")])
    ticked(d, first)
    second, r = again(d, page, "250201", LATER, kind="cart")
    assert (r.status, r.findings.flags, [(a.rule_id, a.reason) for a in r.actions], r.write_entries) == (
        "closed", [], [("R01", "no difference")], [])
    assert second.read_step("entered") == {"version": 1, "replaced": [{"line_id": "2", "field": "price", "was": "4.10", "entered": "4.15",
                                                                      "marked_at": TICKED.isoformat(), "by": "buyer"}]}
    export = tmp_path / "CART01_export.csv"                                       # a newer export, in which the line holds 4.20
    export.write_text((madeup_out / "CART01_export.csv").read_text(encoding="utf-8").replace("4.10", "4.20"), encoding="utf-8")
    d.store.from_export(export, EXPORT_COLUMNS)
    filed_on(d.store, "250201", "e2", TICKED + timedelta(hours=1))
    third, r = again(d, page, "250201", LATER + timedelta(minutes=1), kind="cart")
    assert price_flags(r) == [(["2"], "4.20", "4.15")] and step_names(third) == sorted(STEP_FILES)


def test_a_later_change_starts_from_the_entered_value(tmp_path, madeup_out):
    """Amendment 6: what the pipeline does after the comparison sees an entered value as the order's. A third confirmation with yet
    another price prepares the change from the entered price to the new one, and its undo puts the entered price back. The total and
    the authorization are worked out with the entered price: the limit lies between the printed total (58.50) and the total with
    the entered price (59.10), so the change of the third confirmation asks the approver, and the request names it from the
    entered price. Against the order as printed the same confirmation would be above the price threshold."""
    limited = SETTINGS.model_copy(update={"authorization_limit": Decimal("58.80")})
    d = with_list(tmp_path, madeup_out, settings=limited)
    [stored] = d.store.versions("250108")
    assert (stored.total, stored.above_authorization) == (Decimal("58.50"), False)
    first, r1 = run(d, madeup_out, "MU08", "250108")
    assert [(a.rule_id, a.route) for a in r1.actions] == [("R04", "AUTO"), ("R01", "AUTO")] and r1.messages == []
    ticked(d, first)
    third, r = again(d, confirmation_again(tmp_path / "MU08_third.pdf", "MU08", prices={"1": "12.90"}), "250108", LATER)
    assert price_flags(r) == [(["1"], "12.70", "12.90")]
    assert [(a.rule_id, a.route, a.base_rule_id) for a in r.actions] == [("R10", "AUTO", "R04"), ("R01", "AUTO", None)]
    price, item = r.write_entries[:2]
    assert (price.op.kind, price.op.old_value, price.op.new_value, price.previous) == ("po_line_price", "12.70", "12.90", "12.70")
    assert (item.op.kind, item.op.new_value) == ("article_price", "12.90")
    context = third.read_step("route")["context"]
    assert context["po_above_authorization"] is True and context["po_basis"] == {"1": "1", "2": "1"}
    [request] = r.messages
    assert (request["template"], request["rule_id"]) == ("reapproval", "R10")
    assert request["items"][0] == {"kind": "po_line_price", "line_id": "1", "article_code": "", "old_value": "12.70", "new_value": "12.90"}
    back = undo_entry(third.root, price.entry_id, d.writer, LATER)
    assert (back.op.old_value, back.op.new_value) == ("12.90", "12.70")           # the undo puts the entered price back
    printed = tmp_path / "as printed"                                              # the same documents with nothing entered
    plain = with_list(printed, madeup_out, settings=limited)
    run(plain, madeup_out, "MU08", "250108")
    _, r = again(plain, tmp_path / "MU08_third.pdf", "250108", LATER)
    assert price_flags(r) == [(["1"], "12.50", "12.90")] and [(a.rule_id, a.route) for a in r.actions] == [("R05", "REVIEW")]


def held_file(name: str, error: type[OSError] = PermissionError):
    """pathlib's read_bytes for a time in which the file of the list with this name cannot be read: a PermissionError, as Windows
    gives for a file that another program holds, or another OSError."""
    real = Path.read_bytes

    def read_bytes(self):
        if self.name == name:
            raise error(13, "The process cannot access the file because it is being used by another process", str(self))
        return real(self)
    return read_bytes


@pytest.mark.parametrize("name, error", [(PREPARED_FILE, PermissionError), (MARKS_FILE, PermissionError), (MARKS_FILE, OSError)])
def test_a_case_run_while_the_list_cannot_be_read_goes_to_the_buyer(tmp_path, madeup_out, monkeypatch, name, error):
    """Amendment 5 and the review round's W6: while prepared_changes.csv or marks.jsonl cannot be read (a PermissionError, or any
    other OSError), the case is compared with the version as it is, and step 03_entered says so: {"version": n, "replaced": [],
    "unread": true}, a step of the audit record too. The aid then does not know what Exact holds, so the rules prepare nothing,
    request nothing and send nothing: one REVIEW action of the pipeline's own rule L01 covers the whole case, and every difference is
    the buyer's to decide. Once the list can be read again, the next case counts the entered value."""
    d = with_list(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"authorization_limit": Decimal("50")}))
    prepared = d.settings.cases_root / "prepared"
    first, _ = run(d, madeup_out, "MU08", "250108")
    ticked(d, first)
    rows = (prepared / PREPARED_FILE).read_bytes()
    with monkeypatch.context() as held:
        held.setattr(Path, "read_bytes", held_file(name, error))
        blind, r = again(d, confirmation_again(tmp_path / "MU08_blind.pdf", "MU08"), "250108", LATER)
        back, old = again(d, confirmation_again(tmp_path / "MU08_back.pdf", "MU08", prices={"1": "12.50"}), "250108", LATER + timedelta(seconds=30))
    assert (r.status, price_flags(r)) == ("review", [(["1"], "12.50", "12.70")])
    assert [(a.rule_id, a.route, a.finding_ids, a.reason) for a in r.actions] == [("L01", "REVIEW", ["F1"], UNREAD_LIST)]
    assert (r.write_entries, r.messages) == ([], []) and (prepared / PREPARED_FILE).read_bytes() == rows
    assert [(item.finding_id, item.reason, item.field) for item in r.review_items] == [("F1", UNREAD_LIST, "price")]
    assert blind.read_step("entered") == {"version": 1, "replaced": [], "unread": True} and step_names(blind) == ENTERED_STEPS
    assert audit(blind)["steps"][3] == {"name": "entered", "seconds": audit(blind)["steps"][3]["seconds"],
                                         "payload": {"version": 1, "replaced": [], "unread": True}}
    assert [decision["rule_id"] for decision in audit(blind)["decisions"]] == ["L01"]
    # the confirmation that returns to the printed 12,50 has no difference against the order as filed: it still goes to the buyer
    assert (old.status, old.findings.flags, old.write_entries) == ("review", [], [])
    assert [(item.finding_id, item.reason) for item in old.review_items] == [(None, UNREAD_LIST)]
    seen, r = again(d, confirmation_again(tmp_path / "MU08_seen.pdf", "MU08"), "250108", LATER + timedelta(minutes=1))
    assert r.findings.flags == [] and seen.read_step("entered")["replaced"][0]["entered"] == "12.70"
    assert "unread" not in seen.read_step("entered") and r.status == "closed"


def test_a_list_that_cannot_be_understood_sends_the_case_to_the_buyer(tmp_path, madeup_out):
    """W5 (finding 5) with W6: prepared_changes.csv was saved from a spreadsheet with semicolons between its fields. No tick of it
    can be read, so the case is compared with the order as filed and goes to the buyer under L01, as while a program holds the
    file; before, the list counted as empty, the change was prepared again and the approver was asked a second time."""
    d = with_list(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"authorization_limit": Decimal("50")}))
    prepared = d.settings.cases_root / "prepared"
    first, r = run(d, madeup_out, "MU08", "250108")
    assert [a.rule_id for a in r.actions] == ["R10", "R01"]
    ticked(d, first)
    rows = (prepared / PREPARED_FILE).read_text(encoding="utf-8")
    (prepared / PREPARED_FILE).write_text(rows.replace(",", ";"), encoding="utf-8")
    saved = (prepared / PREPARED_FILE).read_bytes()
    second, r = again(d, confirmation_again(tmp_path / "MU08_again.pdf", "MU08"), "250108", LATER)
    assert (r.status, [a.rule_id for a in r.actions], r.write_entries, r.messages) == ("review", ["L01"], [], [])
    assert second.read_step("entered")["unread"] is True and (prepared / PREPARED_FILE).read_bytes() == saved


def test_a_guessed_order_and_an_unread_list_are_both_told(tmp_path, madeup_out, monkeypatch):
    """W6 beside the rule of a guessed order: a case whose PO the aid guessed, run while the list cannot be read, has the action
    of G01 for its findings and one of L01 for the whole case, so that the buyer reads both reasons."""
    d = with_list(tmp_path, madeup_out)
    first, _ = run(d, madeup_out, "MU08", "250108")
    ticked(d, first)
    c = open_upload_case(d.settings.cases_root, [confirmation_again(tmp_path / "MU08_guess.pdf", "MU08")], "250108", "confirmation", LATER)
    meta = json.loads((c.root / "case.json").read_text(encoding="utf-8")) | {"po_found_by": "held number"}
    (c.root / "case.json").write_text(json.dumps(meta), encoding="utf-8")
    with monkeypatch.context() as held:
        held.setattr(Path, "read_bytes", held_file(MARKS_FILE))
        r = run_case(load_case(d.settings.cases_root, c.case_id), d)
    assert [(a.rule_id, a.finding_ids) for a in r.actions] == [("G01", ["F1"]), ("L01", [])]
    assert [(item.finding_id, item.reason) for item in r.review_items] == [("F1", GUESSED_PO), (None, UNREAD_LIST)]


def test_a_step_file_of_an_earlier_attempt_is_removed(tmp_path, madeup_out, monkeypatch):
    """W8 (findings 8 and 11): the run of a second confirmation is cut off after step 03_entered; the buyer takes the tick back;
    the case is run again, as the runner resumes one without a result. It is compared with the order as filed, and the step file
    of the first attempt is gone, so that the review tab and the audit record say the same. An "unread" step goes the same way."""
    d = with_list(tmp_path, madeup_out)
    prepared = d.settings.cases_root / "prepared"
    first, _ = run(d, madeup_out, "MU08", "250108")
    ids = ticked(d, first)
    c = open_upload_case(d.settings.cases_root, [confirmation_again(tmp_path / "MU08_cut.pdf", "MU08")], "250108", "confirmation", LATER)

    def stopped(*args, **kwargs):
        raise KeyboardInterrupt("the runner is stopped while the case runs")
    with monkeypatch.context() as cut, pytest.raises(KeyboardInterrupt):
        cut.setattr(pipeline, "match_lines", stopped)
        run_case(c, d)
    assert step_names(c) == ["01_po_versions.json", "02_read_document.json", "03_entered.json", "03_version.json"]
    assert reopen(prepared, ids, LATER) == "open"
    r = run_case(load_case(d.settings.cases_root, c.case_id), d)
    assert price_flags(r) == [(["1"], "12.50", "12.70")] and step_names(c) == sorted(STEP_FILES)
    assert "entered" not in [step["name"] for step in audit(c)["steps"]]
    blind = open_upload_case(d.settings.cases_root, [confirmation_again(tmp_path / "MU08_held.pdf", "MU08")], "250108", "confirmation",
                             LATER + timedelta(minutes=1))
    with monkeypatch.context() as held, pytest.raises(KeyboardInterrupt):
        held.setattr(Path, "read_bytes", held_file(MARKS_FILE))
        held.setattr(pipeline, "match_lines", stopped)
        run_case(blind, d)
    assert blind.read_step("entered")["unread"] is True
    r = run_case(load_case(d.settings.cases_root, blind.case_id), d)
    assert "03_entered.json" not in step_names(blind) and [a.rule_id for a in r.actions] != ["L01"]


def test_a_change_the_supplier_withdrew_leaves_the_list(tmp_path, madeup_out):
    """W4 (finding 4): 12.60 is entered and ticked; a newer confirmation names 12.70, whose change stands open; the newest one
    names 12.60 again. Its case has no difference, and it takes the open change off the list as replaced: nothing is left to enter
    for the line. The change of a confirmation that the buyer still has to look at stays (a guessed order), and when the supplier
    names 12.70 once more, the change is asked again."""
    d = with_list(tmp_path, madeup_out)
    prepared = d.settings.cases_root / "prepared"

    def line_prices() -> list[tuple]:
        return [(change.old_value, change.new_value, change.state, len(change.ids)) for change in changes(prepared)[0] if change.kind == "po_line_price"]
    first, _ = again(d, confirmation_again(tmp_path / "MU08_1260.pdf", "MU08", prices={"1": "12.60"}), "250108", NOW)
    ticked(d, first)
    again(d, confirmation_again(tmp_path / "MU08_1270.pdf", "MU08"), "250108", LATER)
    assert line_prices() == [("12.50", "12.60", "entered", 1), ("12.60", "12.70", "open", 1)]
    guess = open_upload_case(d.settings.cases_root, [confirmation_again(tmp_path / "MU08_guess.pdf", "MU08", prices={"1": "12.60"})], "250108",
                             "confirmation", LATER + timedelta(minutes=1))
    meta = json.loads((guess.root / "case.json").read_text(encoding="utf-8")) | {"po_found_by": "held number"}
    (guess.root / "case.json").write_text(json.dumps(meta), encoding="utf-8")
    run_case(load_case(d.settings.cases_root, guess.case_id), d)
    assert line_prices()[1][2] == "open"                                           # the aid's guess takes nothing off the list
    back, r = again(d, confirmation_again(tmp_path / "MU08_back.pdf", "MU08", prices={"1": "12.60"}), "250108", LATER + timedelta(minutes=2))
    assert (r.status, r.findings.flags, r.write_entries[0].op.kind) == ("closed", [], "attach_document")
    assert line_prices() == [("12.50", "12.60", "entered", 1), ("12.60", "12.70", "replaced", 1)]
    assert [change for change in open_changes(prepared) if change.kind == "po_line_price"] == []
    last = [json.loads(line) for line in (prepared / MARKS_FILE).read_text(encoding="utf-8").splitlines()][-1]
    assert (last["mark"], last["by"]) == ("replaced", f"case {back.case_id}")
    again(d, confirmation_again(tmp_path / "MU08_1270_again.pdf", "MU08"), "250108", LATER + timedelta(minutes=3))
    assert line_prices() == [("12.50", "12.60", "entered", 1), ("12.60", "12.70", "open", 2)]


def never_counting(d, tmp_path) -> None:
    """Rows and marks on the list of d that count in no supplier's case of PO 250108 (rule 4, amendment 4): an open change of its
    line 1 and one that it replaced, a dropped one, one undone before it was entered, an entered article price, an entered change
    of another PO, and the entered change of a case made from a try-out."""
    prepared = d.settings.cases_root / "prepared"
    writer, other = PreparedWriter(prepared), "250108_20261109T090000"

    def asked(case_id: str, op: WriteOp) -> str:
        return writer.apply(op, case_id, "R04", {}, NOW - timedelta(days=1)).entry_id
    asked(other, WriteOp(kind="po_line_price", po_number="250108", version=1, line_id="1", old_value="12.50", new_value="12.60"))
    asked(other, WriteOp(kind="po_line_price", po_number="250108", version=1, line_id="1", old_value="12.50", new_value="12.65"))
    dropped = asked(other, WriteOp(kind="po_line_quantity", po_number="250108", version=1, line_id="2", old_value="50", new_value="60"))
    article = asked(other, WriteOp(kind="article_price", po_number="250108", version=1, article_code="KM-0802", new_value="0.45"))
    elsewhere = asked("250107_20261110T090000", WriteOp(kind="po_line_price", po_number="250107", version=1, line_id="1",
                                                        old_value="12.50", new_value="12.70"))
    cancelled = tmp_path / "cancelled case"
    cancelled.mkdir()
    entry = writer.apply(WriteOp(kind="po_line_date", po_number="250108", version=1, line_id="2", old_value="2026-11-16",
                                 new_value="2026-11-20"), other, "R02", {}, NOW - timedelta(days=1))
    WriteLog(cancelled).append(entry)
    undo_entry(cancelled, entry.entry_id, writer, NOW - timedelta(days=1))
    [stored] = d.store.versions("250108")
    document = tmp_path / "PROEF orderbevestiging.pdf"
    document.write_bytes(tryout_pdf(stored, "none", NOW))
    tried = open_upload_case(d.settings.cases_root, [document], "250108", "confirmation", NOW - timedelta(days=2))
    made_up = asked(tried.case_id, WriteOp(kind="po_line_price", po_number="250108", version=1, line_id="2", old_value="0.42",
                                           new_value="0.43"))
    assert mark(prepared, [dropped], "dropped", TICKED - timedelta(days=1)) == 1
    assert mark(prepared, [article, elsewhere, made_up], "entered", TICKED - timedelta(days=1)) == 3
    assert sorted((change.state, change.tryout) for change in changes(prepared)[0]) == [
        ("dropped", False), ("entered", False), ("entered", False), ("entered", True), ("open", False), ("replaced", False),
        ("undone", False), ("undone", False)]


def test_without_marks_every_step_file_is_as_before(tmp_path, madeup_out):
    """Rule 2, on a case of its own beside the golden comparison of the whole made-up batch above: with nothing on the list that
    counts for its order, a case writes the step files, the result and the audit record that it writes with an empty list: no
    step 03_entered and no new key. Here the list of the second world holds rows and marks that never count for a supplier's
    case of PO 250108 (rule 4): open, replaced, dropped and undone changes, an article price, the change of another PO and the
    entered change of a try-out."""
    worlds = {}
    for name in ("empty list", "marks that never count"):
        d = with_list(tmp_path / name, madeup_out)
        if name != "empty list":
            never_counting(d, tmp_path / name)
        c, r = run(d, madeup_out, "MU08", "250108")
        assert r.status == "closed" and step_names(c) == sorted(STEP_FILES)
        places = [(tmp_path / name, "<RUN>"), (REPO_ROOT, "<REPO>")]
        steps = {path.name: made_up_batch._json(json.loads(path.read_text(encoding="utf-8")), places) for path in (c.root / "steps").iterdir()}
        recorded = audit(c)
        assert [step["name"] for step in recorded["steps"]] == AUDIT_STEPS and list(recorded["timings"]) == [*AUDIT_STEPS, "total", "wall_seconds"]
        recorded["timings"] = dict.fromkeys(recorded["timings"])
        worlds[name] = steps | {"audit.json": made_up_batch._json(recorded, places)}
    assert worlds["empty list"] == worlds["marks that never count"]


def test_a_try_outs_entered_value_reaches_no_suppliers_case(tmp_path, madeup_out):
    """Amendment 4 in the pipeline: a value entered for a change that a try-out asked is laid over the order in a case made from a
    try-out, and never in a supplier's own case, which is compared with the order as printed."""
    d = with_list(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"authorization_limit": None, "test_mode": True}))
    [stored] = d.store.versions("250108")
    document = tmp_path / "PROEF orderbevestiging 1.pdf"
    document.write_bytes(tryout_pdf(stored, "price_small", NOW))
    tried, r = again(d, document, "250108", NOW)
    assert price_flags(r) == [(["1"], "12.50", "12.63")]
    assert [change.tryout for change in open_changes(d.settings.cases_root / "prepared")] == [True, True]
    ticked(d, tried)
    own, r = run(d, madeup_out, "MU08", "250108", now=LATER)                      # the supplier's own confirmation, at 12.70
    assert price_flags(r) == [(["1"], "12.50", "12.70")] and step_names(own) == sorted(STEP_FILES)
    laid = stored.document.lines[0].model_copy(update={"unit_price": DocValue(value="12.63")})
    entered = stored.model_copy(update={"document": stored.document.model_copy(update={"lines": [laid, *stored.document.lines[1:]]})})
    second = tmp_path / "PROEF orderbevestiging 2.pdf"
    second.write_bytes(tryout_pdf(entered, "none", LATER))                        # a second try-out, of the order with the entered price
    next_tried, r = again(d, second, "250108", LATER + timedelta(minutes=1))
    assert r.findings.flags == [] and next_tried.read_step("entered")["replaced"] == [
        {"line_id": "1", "field": "price", "was": "12.50", "entered": "12.63", "marked_at": TICKED.isoformat(), "by": "buyer"}]


# --- the review round of Task 43, W1: an entered value belongs to a line of the order, not to a line id ---

ORDER = "250155"                                     # a made-up order of its own, drawn by the made-up generator
ORDER_LINES = {"a": ("KM-5501", "Manometer 0-10 bar", "3", "12.50", "1"), "b": ("KM-5502", "Zeskantbout M10 x 40", "500", "4.20", "100"),
               "c": ("KM-5503", "Kogelkraan DN20", "4", "38.75", "1"),
               "d": ("KM-5504", "Pakking eerste levering", "2", "7.00", "1"),       # two deliveries of one article: d and e
               "e": ("KM-5504", "Pakking tweede levering", "6", "7.00", "1")}
ORDER_DATES = {"e": "2026-11-23"}                    # the delivery date of a line; every other line has 16 November


def order_values(key: str, prices: dict[str, str], dates: dict[str, str] | None = None, codes: dict[str, str] | None = None) -> dict:
    """The values of the line `key` of the made-up order, at its own price, delivery date and item code or the ones given."""
    code, description, quantity, price, basis = ORDER_LINES[key]
    return {"item_code": (codes or {}).get(key, code), "description": description, "quantity": quantity, "unit": "pc",
            "unit_price": prices.get(key, price), "price_basis": basis, "delivery_date": (dates or {}).get(key, ORDER_DATES.get(key, "2026-11-16"))}


def order_spec(keys: str, prices: dict[str, str], version: int = 1, quoted: int | None = None, document: bool = False,
               dates: dict[str, str] | None = None, codes: dict[str, str] | None = None):
    """The made-up order with the lines named by `keys` ("abc"), numbered by their place, each at its own price, delivery date and
    item code or the ones given; with document, a confirmation of those lines that quotes version `quoted`."""
    from datetime import date as day

    from aid.madeup.generate import Confirmation, DocumentLine, MadeUpSpec, Po, PoLine
    from aid.madeup.generate import PoVersion as SpecVersion

    def values(key: str) -> dict:
        return order_values(key, prices, dates, codes)
    po = Po(po_number=ORDER, supplier="S08", currency="EUR", incoterm="DAP Rotterdam", buyer_authorization_exceeded=False,
            versions=[SpecVersion(version=version, version_date=day(2026, 10, 19),
                                  lines=[PoLine(line_id=str(number), **values(key)) for number, key in enumerate(keys, 1)])])
    confirmation = Confirmation(layout="table_nl", language="nl", document_date=day(2026, 10, 21), version_quoted=quoted, incoterm="DAP Rotterdam",
                                lines=[DocumentLine(line_id=str(number), **values(key)) for number, key in enumerate(keys, 1)]) if document else None
    return MadeUpSpec.model_construct(case_id="MU55", po=po, confirmation=confirmation, cart=None)


def order_pdf(path: Path, keys: str, version: int, prices: dict[str, str] | None = None, dates: dict[str, str] | None = None,
              codes: dict[str, str] | None = None) -> Path:
    from aid.madeup import generate
    spec = order_spec(keys, prices or {}, version, dates=dates, codes=codes)
    path.write_bytes(generate.pdf_bytes(generate.po_pages(spec, spec.po.versions[0]), path.name))
    return path


def order_confirmation(path: Path, keys: str, prices: dict[str, str], quoted: int, dates: dict[str, str] | None = None) -> Path:
    from aid.madeup import generate
    path.write_bytes(generate.pdf_bytes(generate.confirmation_pages(order_spec(keys, prices, quoted, quoted, document=True, dates=dates)), path.name))
    return path


def order_export(path: Path, keys: str, prices: dict[str, str] | None = None, dates: dict[str, str] | None = None) -> Path:
    """An export of the made-up order with the lines named by `keys` in that order and no line column, so that the lines are
    numbered by their place, as the export of an overview numbers them."""
    names = ["po_number", "item_code", "description", "quantity", "unit", "unit_price", "price_basis", "delivery_date"]
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=names)
        writer.writeheader()
        writer.writerows({"po_number": ORDER} | order_values(key, prices or {}, dates) | {"unit": "st"} for key in keys)
    return path


def order_columns(path: Path) -> dict[str, str]:
    """The column map of an export of order_export: each of its titles is the field's own name."""
    return {name: name for name in path.read_text(encoding="utf-8").splitlines()[0].split(",")}


def test_two_prints_numbered_by_place_keep_each_lines_entered_price(tmp_path, madeup_out):
    """W1 (finding 1, the reviewers' sequence "renumbered", the order above the authorization limit): Exact numbers the lines of a
    print by their place. Version 1 holds KM-5501, KM-5502, KM-5503 as 1, 2, 3; after KM-5501 left the order, version 2 holds
    KM-5502 as 1 and KM-5503 as 2. The price of KM-5502 is entered for a confirmation of version 1 (its line 2) and that of
    KM-5503 for one of version 2 (its line 2 too). A confirmation of version 2 with both entered prices has no difference: both
    values are laid over, nothing is prepared again, and the approver is asked nothing more. Before, the tick made last pushed the
    other value out, the change of KM-5502 was prepared again and requested a second time with an old value Exact no longer held."""
    d = with_list(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"authorization_limit": Decimal("100"),
                                                                             "supplier_lead_times": {"S08": 10}}))
    prepared = d.settings.cases_root / "prepared"
    d.store.add(order_pdf(tmp_path / "order_v1.pdf", "abc", 1))
    filed_on(d.store, ORDER, "v1", FILED)
    first, r = again(d, order_confirmation(tmp_path / "x.pdf", "abc", {"b": "4.25"}, 1), ORDER, NOW)
    assert [(a.rule_id, a.route) for a in r.actions] == [("R10", "AUTO"), ("R01", "AUTO")] and len(r.messages) == 1
    d.store.add(order_pdf(tmp_path / "order_v2.pdf", "bc", 2))                      # KM-5501 left the order: Exact prints it again
    filed_on(d.store, ORDER, "v2", NOW + timedelta(minutes=30))
    ticked(d, first)
    second, r = again(d, order_confirmation(tmp_path / "y.pdf", "bc", {"b": "4.25", "c": "39.14"}, 2), ORDER, TICKED + timedelta(minutes=5))
    assert price_flags(r) == [(["2"], "38.75", "39.14")] and len(r.messages) == 1  # KM-5502's 4.25 is known: no flag for it
    assert second.read_step("entered")["replaced"] == [{"line_id": "1", "field": "price", "was": "4.20", "entered": "4.25",
                                                         "marked_at": TICKED.isoformat(), "by": "buyer"}]
    ticked(d, second, at=TICKED + timedelta(minutes=10))
    third, r = again(d, order_confirmation(tmp_path / "z.pdf", "bc", {"b": "4.25", "c": "39.14"}, 2), ORDER, TICKED + timedelta(minutes=15))
    assert (r.status, r.findings.flags, r.messages) == ("closed", [], [])
    assert [e.op.kind for e in r.write_entries if e.op.kind in ("po_line_price", "article_price")] == []       # nothing prepared again
    assert [(one["line_id"], one["entered"]) for one in third.read_step("entered")["replaced"]] == [("1", "4.25"), ("2", "39.14")]
    assert [change.state for change in changes(prepared)[0] if change.kind == "po_line_price"] == ["entered", "entered"]
    assert [change for change in open_changes(prepared) if change.kind == "po_line_price"] == []


# --- the second review round of Task 43: a print that shows nothing new is a look at the order (W16), two deliveries of one
# article are told by their values (W17), a print that cannot be matched ends the tick (W18) ---

MU08_EXPORT = ("po_number,line_id,item_code,description,quantity,unit,unit_price,price_basis,delivery_date\n"
               "250108,1,KM-0801,Manometer 0-10 bar,3,st,12.50,1,2026-11-16\n250108,2,KM-0802,Zeskantbout M10 x 40,50,st,0.42,1,2026-11-16\n")
AFTER_TICK = TICKED + timedelta(hours=1)             # when a print is given after the buyer's tick


def last_mark(prepared: Path) -> dict:
    return [json.loads(line) for line in (prepared / MARKS_FILE).read_text(encoding="utf-8").splitlines()][-1]


def line_changes(prepared: Path, kind: str = "po_line_price") -> list[tuple]:
    """The changes of that kind on the list: (line id, old value, new value, state, number of rows)."""
    return [(change.line_id, change.old_value, change.new_value, change.state, len(change.ids)) for change in changes(prepared)[0] if change.kind == kind]


def order_deps(tmp_path, madeup_out, limit: str | None = None):
    """with_list() for the made-up order: S08 with a lead time, and the authorization limit given."""
    return with_list(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={
        "authorization_limit": Decimal(limit) if limit is not None else None, "supplier_lead_times": {"S08": 10}}))


@pytest.mark.parametrize("how", ["the same file", "another file", "the pdf"])
def test_a_print_that_shows_nothing_new_ends_a_tick_given_without_the_entry(tmp_path, madeup_out, how):
    """W16 (the check's findings 1 and 6, its probe same_rows): the order has a PDF and a look from an export, both at 12.50. The
    rules prepare 12.70 and the buyer ticks it without entering it. Exact is unchanged, so the next export has the rows of the look
    before: the store files nothing, and still it is a look at the order at the time it was given. The supplier's second
    confirmation at 12,70 is flagged against the printed 12.50 and prepared again; it is not closed as confirmed on the tick.
    The same when that export is the very file of the look, and when the PDF that the store holds is given again."""
    d = with_list(tmp_path, madeup_out)
    prepared = d.settings.cases_root / "prepared"
    export = tmp_path / "export.csv"
    export.write_text(MU08_EXPORT, encoding="utf-8")
    columns = {name: name for name in MU08_EXPORT.splitlines()[0].split(",")}
    if how != "the pdf":
        assert d.store.from_export(export, columns)                                   # the daily export, before the tick
        filed_on(d.store, "250108", "e1", FILED + timedelta(hours=1))
    first, _ = run(d, madeup_out, "MU08", "250108")
    ticked(d, first)
    if how == "the pdf":
        assert d.store.add(madeup_out / "MU08_po_v1.pdf").version == 1 and len(d.store.versions("250108")) == 1
    else:
        again_path = export if how == "the same file" else tmp_path / "next morning.csv"
        again_path.write_text(MU08_EXPORT.replace("12.50", "12.5") if how == "another file" else MU08_EXPORT, encoding="utf-8")
        filed: list[str] = []
        assert d.store.from_export(again_path, columns, filed=filed) and filed == [] and len(d.store.snapshots("250108")) == 1
    name, by = ("v1", "version 1") if how == "the pdf" else ("e1", "export")
    given_on(d.store, "250108", name, AFTER_TICK)
    second, r = again(d, confirmation_again(tmp_path / "MU08_again.pdf", "MU08"), "250108", AFTER_TICK + timedelta(minutes=5))
    assert (r.version.version, price_flags(r), r.status) == (1, [(["1"], "12.50", "12.70")], "closed")
    assert [(a.rule_id, a.route) for a in r.actions] == [("R04", "AUTO"), ("R01", "AUTO")] and step_names(second) == sorted(STEP_FILES)
    assert line_changes(prepared) == [("1", "12.50", "12.70", "open", 2)]            # on the list again, asked by both cases
    assert last_mark(prepared) | {"at": ""} == {"entry_id": last_mark(prepared)["entry_id"], "mark": "reopened", "at": "", "by": by, "shown": "12.50"}


def test_an_unchanged_export_ends_the_tick_of_a_delivery_date(tmp_path, madeup_out):
    """W16, the check's minimised seed 30009: a later delivery date is prepared and ticked without the entry; the next export has
    the rows of the look before. The next confirmation, which names the order as Exact holds it, has no difference: it is compared
    with the printed date, and no change back to it is prepared. Before, the ticked date was laid over the order, the supplier's
    own date was flagged as a difference and a change back was prepared, which Exact held already."""
    d = order_deps(tmp_path, madeup_out)
    prepared = d.settings.cases_root / "prepared"
    d.store.add(order_pdf(tmp_path / "order_v1.pdf", "abc", 1))
    filed_on(d.store, ORDER, "v1", FILED)
    export = order_export(tmp_path / "export.csv", "abc")
    assert d.store.from_export(export, order_columns(export))
    filed_on(d.store, ORDER, "e1", FILED + timedelta(hours=1))
    first, r = again(d, order_confirmation(tmp_path / "x.pdf", "abc", {}, 1, dates={"b": "2026-11-19"}), ORDER, NOW)
    assert [(f.field, f.po_line_ids) for f in r.findings.flags] == [("delivery_date", ["2"])] and r.status == "closed"
    ticked(d, first, kind="po_line_date")
    assert d.store.from_export(export, order_columns(export)) and len(d.store.snapshots(ORDER)) == 1      # the same export again
    given_on(d.store, ORDER, "e1", AFTER_TICK)
    second, r = again(d, order_confirmation(tmp_path / "y.pdf", "abc", {}, 1), ORDER, AFTER_TICK + timedelta(minutes=5))
    assert (r.status, r.findings.flags, step_names(second)) == ("closed", [], sorted(STEP_FILES))
    assert [e.op.kind for e in r.write_entries if e.op.kind == "po_line_date"] == []
    assert line_changes(prepared, "po_line_date") == [("2", "2026-11-16", "2026-11-19", "open", 1)] and last_mark(prepared)["by"] == "export"


def test_an_unchanged_export_ends_a_second_tick_after_exact_was_changed_by_hand(tmp_path, madeup_out):
    """W16, the check's minimised seed 30014, the order above the authorization limit: 4.25 is prepared, requested, entered and
    ticked. The buyer then changes the price in Exact to 4.30 by hand: a PDF and an export show it, and the tick is ended. He ticks
    4.25 once more without entering it, and the next export has the rows of the look before. The confirmation that follows, which
    quotes the new print and names 4.30, has no difference and asks the approver nothing. Before, the second tick stood: 4.25 was
    laid over the print, a change to 4.30 was prepared, and the approver was sent a request with an old value Exact did not hold."""
    d = order_deps(tmp_path, madeup_out, limit="100")
    prepared = d.settings.cases_root / "prepared"
    d.store.add(order_pdf(tmp_path / "order_v1.pdf", "abc", 1))
    filed_on(d.store, ORDER, "v1", FILED)
    first, r = again(d, order_confirmation(tmp_path / "x.pdf", "abc", {"b": "4.25"}, 1), ORDER, NOW)
    assert [(a.rule_id, a.route) for a in r.actions] == [("R10", "AUTO"), ("R01", "AUTO")] and len(r.messages) == 1
    ticked(d, first)
    d.store.add(order_pdf(tmp_path / "order_v2.pdf", "abc", 2, prices={"b": "4.30"}))        # changed in Exact by hand: both prints
    export = order_export(tmp_path / "export.csv", "abc", prices={"b": "4.30"})
    assert d.store.from_export(export, order_columns(export))
    for name in ("v2", "e1"):
        filed_on(d.store, ORDER, name, AFTER_TICK)
    assert reconcile(prepared, d.store, d.settings.cases_root, AFTER_TICK + timedelta(minutes=1)) == 0
    assert line_changes(prepared) == [("2", "4.20", "4.25", "open", 1)] and last_mark(prepared)["by"] == "version 2"
    again_at = AFTER_TICK + timedelta(hours=1)
    ticked(d, first, at=again_at)                                                   # once more, without the entry
    assert d.store.from_export(export, order_columns(export)) and len(d.store.snapshots(ORDER)) == 1
    given_on(d.store, ORDER, "e1", again_at + timedelta(hours=1))
    second, r = again(d, order_confirmation(tmp_path / "y.pdf", "abc", {"b": "4.30"}, 2), ORDER, again_at + timedelta(hours=2))
    assert (r.version.version, r.status, r.findings.flags, r.messages, step_names(second)) == (2, "closed", [], [], sorted(STEP_FILES))
    assert line_changes(prepared) == [("2", "4.20", "4.25", "open", 1)] and last_mark(prepared) | {"at": "", "entry_id": ""} == {
        "entry_id": "", "mark": "reopened", "at": "", "by": "export", "shown": "4.30"}


@pytest.mark.parametrize("second,flags,states", [
    ("7.00", [], [("4", "7.00", "7.10", "entered", 1)]),
    ("7.10", [(["4"], "7.00", "7.10")], [("4", "7.00", "7.10", "entered", 1), ("4", "7.00", "7.10", "open", 1)])])
def test_a_tick_is_never_laid_over_the_other_delivery_of_its_article(tmp_path, madeup_out, second, flags, states):
    """W17 (the check's finding 2, its probe renumbered_dup, both halves): two deliveries of one article are lines 4 and 5 of
    version 1. The supplier raises the first delivery to 7,10, quoting version 1. A line above them leaves the order and Exact
    prints version 2, numbered by place: the first delivery is line 3, the second line 4. The buyer enters 7.10 on the first
    delivery and ticks. The next confirmation quotes version 2. With the second delivery at 7,00 it has no difference; with the
    second delivery raised to 7,10 too, that line is flagged and prepared as a row of its own, never confirmed silently. Before,
    the tick was laid over line 4 of version 2, the other delivery, which carries the number the change was asked under."""
    d = order_deps(tmp_path, madeup_out)
    prepared = d.settings.cases_root / "prepared"
    d.store.add(order_pdf(tmp_path / "order_v1.pdf", "abcde", 1))
    filed_on(d.store, ORDER, "v1", FILED)
    first, r = again(d, order_confirmation(tmp_path / "x.pdf", "abcde", {"d": "7.10"}, 1), ORDER, NOW)
    assert price_flags(r) == [(["4"], "7.00", "7.10")] and r.status == "closed"
    d.store.add(order_pdf(tmp_path / "order_v2.pdf", "abde", 2))                     # KM-5503 left the order: 3 and 4 are the deliveries
    filed_on(d.store, ORDER, "v2", NOW + timedelta(minutes=30))
    ticked(d, first)
    case, r = again(d, order_confirmation(tmp_path / "y.pdf", "abde", {"d": "7.10", "e": second}, 2), ORDER, AFTER_TICK)
    assert (r.version.version, price_flags(r), r.status) == (2, flags, "closed")
    assert case.read_step("entered")["replaced"] == [{"line_id": "3", "field": "price", "was": "7.00", "entered": "7.10",
                                                      "marked_at": TICKED.isoformat(), "by": "buyer"}]
    assert line_changes(prepared) == states and len({change.place for change in changes(prepared)[0] if change.kind == "po_line_price"}) == len(states)


def test_a_tick_of_a_delivery_that_left_the_order_is_laid_over_no_line(tmp_path, madeup_out):
    """W17, the check's minimised seed 30103: the later date of the first delivery is prepared against version 1 (its line 4). That
    delivery leaves the order, and in version 2 line 4 is the second delivery. The buyer ticks the change all the same. The next
    confirmation, which quotes version 2, has no difference: the ticked date belongs to no line of version 2. Before, it was laid
    over line 4, and the second delivery's own date was flagged and a change back was prepared."""
    d = order_deps(tmp_path, madeup_out)
    prepared = d.settings.cases_root / "prepared"
    d.store.add(order_pdf(tmp_path / "order_v1.pdf", "abcde", 1))
    filed_on(d.store, ORDER, "v1", FILED)
    first, r = again(d, order_confirmation(tmp_path / "x.pdf", "abcde", {}, 1, dates={"d": "2026-11-19"}), ORDER, NOW)
    assert [(f.field, f.po_line_ids) for f in r.findings.flags] == [("delivery_date", ["4"])]
    d.store.add(order_pdf(tmp_path / "order_v2.pdf", "abce", 2))                     # the first delivery left the order
    filed_on(d.store, ORDER, "v2", NOW + timedelta(minutes=30))
    ticked(d, first, kind="po_line_date")
    second, r = again(d, order_confirmation(tmp_path / "y.pdf", "abce", {}, 2), ORDER, AFTER_TICK)
    assert (r.version.version, r.status, r.findings.flags, step_names(second)) == (2, "closed", [], sorted(STEP_FILES))
    assert [e.op.kind for e in r.write_entries if e.op.kind == "po_line_date"] == []


def test_a_print_numbered_by_place_that_shows_the_entered_date_ends_no_tick(tmp_path, madeup_out):
    """W17, the check's minimised seed 30859: the later date of the first delivery (line 4 of version 1) is entered and ticked. A
    line above leaves the order; version 2, numbered by place, shows the entered date on line 3, the first delivery. The tick
    stands: the print shows its value on its own line. The next confirmation, which quotes version 2, has no difference. Before,
    the tick was held against line 4, the second delivery, and ended; ticked again, it was laid over that line."""
    d = order_deps(tmp_path, madeup_out)
    prepared = d.settings.cases_root / "prepared"
    d.store.add(order_pdf(tmp_path / "order_v1.pdf", "abcde", 1))
    filed_on(d.store, ORDER, "v1", FILED)
    first, _ = again(d, order_confirmation(tmp_path / "x.pdf", "abcde", {}, 1, dates={"d": "2026-11-19"}), ORDER, NOW)
    ticked(d, first, kind="po_line_date")
    d.store.add(order_pdf(tmp_path / "order_v2.pdf", "acde", 2, dates={"d": "2026-11-19"}))
    filed_on(d.store, ORDER, "v2", AFTER_TICK)
    second, r = again(d, order_confirmation(tmp_path / "y.pdf", "acde", {}, 2, dates={"d": "2026-11-19"}), ORDER, AFTER_TICK + timedelta(minutes=5))
    assert (r.version.version, r.status, r.findings.flags, step_names(second)) == (2, "closed", [], sorted(STEP_FILES))
    assert line_changes(prepared, "po_line_date") == [("4", "2026-11-16", "2026-11-19", "entered", 1)]
    assert last_mark(prepared)["mark"] == "entered"                                 # no print ended it


def test_the_changes_of_two_deliveries_are_two_rows(tmp_path, madeup_out):
    """W17, the check's minimised seed 30425: 7,08 is prepared for the first delivery against version 1, where it is line 4. A line
    above leaves the order; in version 2, numbered by place, line 4 is the second delivery, and the supplier asks 7,08 for that
    one too. The list holds two rows, each a place of its own, so that one tick never covers both deliveries. Before, the two
    were one change with the rows of two lines of the order."""
    d = order_deps(tmp_path, madeup_out)
    prepared = d.settings.cases_root / "prepared"
    d.store.add(order_pdf(tmp_path / "order_v1.pdf", "abcde", 1))
    filed_on(d.store, ORDER, "v1", FILED)
    first, _ = again(d, order_confirmation(tmp_path / "x.pdf", "abcde", {"d": "7.08"}, 1), ORDER, NOW)
    d.store.add(order_pdf(tmp_path / "order_v2.pdf", "bcde", 2))                     # KM-5501 left the order
    filed_on(d.store, ORDER, "v2", NOW + timedelta(minutes=30))
    second, r = again(d, order_confirmation(tmp_path / "y.pdf", "bcde", {"e": "7.08"}, 2), ORDER, LATER + timedelta(hours=1))
    assert price_flags(r) == [(["4"], "7.00", "7.08")]
    assert line_changes(prepared) == [("4", "7.00", "7.08", "open", 1), ("4", "7.00", "7.08", "open", 1)]
    one, other = [change for change in changes(prepared)[0] if change.kind == "po_line_price"]
    assert one.place != other.place and (one.case_ids, other.case_ids) == ([first.case_id], [second.case_id])
    assert mark(prepared, one.ids, "entered", TICKED + timedelta(hours=2)) == 1
    assert [state for *_, state, _ in line_changes(prepared)] == ["entered", "open"]


@pytest.mark.parametrize("print_", ["an export of both deliveries", "another article on the line"])
def test_a_tick_whose_line_a_newer_print_does_not_show_so_is_ended(tmp_path, madeup_out, print_):
    """W18 (the check's finding 3, its probes dup_export and code_changed): the buyer ticks a price without entering it. A newer
    print is filed after the tick. An export that lists the two deliveries of the article the other way round than the PDF, both
    at the old 7.00: the tick of the first delivery is held against that delivery, wherever it stands, and ended. A PDF in which
    the buyer has put another article on the line: the tick's line cannot be found, and the tick is ended. Either way the
    supplier's next confirmation of the raised price is flagged against the printed price again, never closed as confirmed."""
    d = order_deps(tmp_path, madeup_out)
    prepared = d.settings.cases_root / "prepared"
    d.store.add(order_pdf(tmp_path / "order_v1.pdf", "abcde", 1))
    filed_on(d.store, ORDER, "v1", FILED)
    key, line_id, price = ("d", "4", "7.10") if print_.startswith("an export") else ("a", "1", "12.70")
    first, r = again(d, order_confirmation(tmp_path / "x.pdf", "abcde", {key: price}, 1), ORDER, NOW)
    assert [ids for ids, _, _ in price_flags(r)] == [[line_id]]
    ticked(d, first)
    if print_.startswith("an export"):
        export = order_export(tmp_path / "export.csv", "abced")                      # the second delivery first: 4 and 5 change places
        assert d.store.from_export(export, order_columns(export))
        filed_on(d.store, ORDER, "e1", AFTER_TICK)
        by, shown = "export", "7.00"
    else:
        d.store.add(order_pdf(tmp_path / "order_v2.pdf", "abcde", 2, codes={"a": "KM-5599"}))
        filed_on(d.store, ORDER, "v2", AFTER_TICK)
        by, shown = "version 2", None
    second, r = again(d, order_confirmation(tmp_path / "y.pdf", "abcde", {key: price}, 1), ORDER, AFTER_TICK + timedelta(minutes=5))
    assert (r.version.version, [ids for ids, _, _ in price_flags(r)], step_names(second)) == (1, [[line_id]], sorted(STEP_FILES))
    assert last_mark(prepared) | {"at": "", "entry_id": ""} == {"entry_id": "", "mark": "reopened", "at": "", "by": by, "shown": shown}
    assert [state for *_, state, _ in line_changes(prepared)] == ["open"]


# --- the guard of the test mode: the run's questions and requests go to the owner's own addresses only ---

TEST_MODE_WORDS = "not sent (test mode: not your own address)"
OWNER = "owner@example.org"                          # a made-up own address of the owner


@pytest.mark.parametrize("own", [[SETTINGS.buyer_email], [SUPPLIER], []], ids=["supplier not own", "copy not own", "neither"])
def test_in_the_test_mode_a_question_of_the_run_to_an_address_not_ones_own_is_not_asked(tmp_path, madeup_out, own):
    """While the test mode is on, the run's question goes only when the supplier's address and the buyer's copy are both own
    addresses. Otherwise it is not asked, by the way of a message that nothing can send: no file is written (send_via "file" would
    write one), nothing counts as asked, the question is recorded "not sent" with the cause "test_mode" and no error, and the case
    comes to the buyer with the item "message not sent", under "Wacht op u" in the digest and not under "Vraag gesteld"."""
    from datetime import date

    from aid.notify import build_digest
    d = mailer_of_the_settings(with_settings(deps(tmp_path, madeup_out), supplier_emails=ADDRESSES, send_via="file", test_mode=True,
                                             own_addresses=own))
    c, r = run(d, madeup_out, "MU17", "250117")
    assert r.status == "review" and [(m["status"], m["cause"]) for m in r.messages] == [(TEST_MODE_WORDS, "test_mode")]
    assert [(i.finding_id, i.reason) for i in r.review_items] == [("F1", "message not sent")]
    assert not (d.settings.cases_root / "outbox").exists() and not list(tmp_path.rglob("*.eml")) and not (c.root / "messages" / "sent.jsonl").exists()
    assert audit(c)["messages"][0]["cause"] == "test_mode" and "error" not in audit(c)["messages"][0]
    digest = [line.strip() for line in build_digest([r], [], d.settings, date(2026, 11, 12)).text.splitlines()]
    assert digest[digest.index("Wacht op u") + 2].startswith("- Bericht niet verzonden (ontbrekende of extra regel, regel 3)")
    assert not any(line.startswith("Vraag gesteld") for line in digest)


def test_in_the_test_mode_a_question_of_the_run_to_ones_own_addresses_is_asked_as_before(tmp_path, madeup_out):
    """The supplier's address and the copy own addresses, compared trimmed and without regard to capitals: the question is written as
    a file by the choice of send_via "file", counts as asked and the case waits, as without the test mode."""
    d = mailer_of_the_settings(with_settings(deps(tmp_path, madeup_out), supplier_emails={"S17": " Sales@S17.example.com "}, send_via="file",
                                             test_mode=True, own_addresses=["sales@s17.example.com", " BUYER@example.com "]))
    c, r = run(d, madeup_out, "MU17", "250117")
    [eml] = (d.settings.cases_root / "outbox").glob("*.eml")
    assert r.status == "waiting" and [m["status"] for m in r.messages] == ["sent"] and r.review_items == []
    assert [json.loads(line)["message_id"] for line in (c.root / "messages" / "sent.jsonl").read_text(encoding="utf-8").splitlines()] == [eml.stem]


def test_in_the_test_mode_the_request_to_the_approver_goes_to_an_own_address_only(tmp_path, madeup_out):
    """MU08 above the authorization limit: R10's request goes to the approver with the buyer in copy, so it goes only when both are
    own addresses. Stopped, it is recorded "not sent" with the cause "test_mode", R10's finding is the item "message not sent" and
    no file is written; R01 still prepares the confirmation and the status."""
    base = with_settings(deps(tmp_path, madeup_out), supplier_emails=ADDRESSES, send_via="file", test_mode=True)
    for minute, own in enumerate(([SETTINGS.buyer_email], [SETTINGS.approver_email])):
        limited, _ = above_authorization(mailer_of_the_settings(with_settings(base, own_addresses=own)))
        c, r = run(limited, madeup_out, "MU08", "250108", now=NOW + timedelta(minutes=minute))
        assert [(m["template"], m["status"], m["cause"]) for m in r.messages] == [("reapproval", TEST_MODE_WORDS, "test_mode")], own
        assert [(i.finding_id, i.field, i.reason) for i in r.review_items] == [("F1", "price", "message not sent")] and r.status == "review"
        assert [e.op.kind for e in r.write_entries] == ["po_line_price", "article_price", "attach_document", "set_status"]
        assert not list(tmp_path.rglob("*.eml"))
    limited, _ = above_authorization(mailer_of_the_settings(with_settings(base, own_addresses=[SETTINGS.approver_email, SETTINGS.buyer_email])))
    c, r = run(limited, madeup_out, "MU08", "250108", now=NOW + timedelta(minutes=5))
    [eml] = (limited.settings.cases_root / "outbox").glob("*.eml")
    assert (read_eml(eml)["To"], read_eml(eml)["Cc"]) == (SETTINGS.approver_email, SETTINGS.buyer_email)
    assert [(m["template"], m["status"]) for m in r.messages] == [("reapproval", "sent")] and r.status == "closed"


def test_with_the_test_mode_off_the_run_sends_as_before_whatever_the_own_addresses_hold(tmp_path, madeup_out):
    seen = []
    for name, own in (("none", []), ("one", [OWNER])):
        d = mailer_of_the_settings(with_settings(deps(tmp_path / name, madeup_out), supplier_emails=ADDRESSES, send_via="file", test_mode=False,
                                                 own_addresses=own))
        c, r = run(d, madeup_out, "MU17", "250117")
        [eml] = (d.settings.cases_root / "outbox").glob("*.eml")
        seen.append(((read_eml(eml)["To"], read_eml(eml)["Cc"]), r.status, [(m["status"], m["to"]) for m in r.messages]))
    assert seen[0] == seen[1] == ((SUPPLIER, SETTINGS.buyer_email), "waiting", [("sent", [SUPPLIER])])


@pytest.mark.parametrize("values, cause, words", [
    ({}, "no_mailbox", "no mailbox connected"),
    ({"smtp_host": "smtp.example.com", "smtp_user": "aid@example.com"}, "no_password", "mail server password not set"),
    ({"send_via": "smtp"}, "no_mailbox", "no mailbox connected"),
], ids=["nothing connected", "no password", "smtp without a server"])
def test_the_unrouted_mark_stays_readable_through_the_guard_in_the_run(tmp_path, madeup_out, values, cause, words):
    """In the test mode with no own address, the route of a mailer that has no way to send still carries what is missing, and the
    run reads it before the guard: the question is not sent for that cause, with its own words."""
    d = mailer_of_the_settings(with_settings(deps(tmp_path, madeup_out), supplier_emails=ADDRESSES, test_mode=True, own_addresses=[], **values))
    route = d.mailer.current() if hasattr(d.mailer, "current") else d.mailer
    assert route.unrouted == cause and route.guard is not None
    c, r = run(d, madeup_out, "MU17", "250117")
    assert [(m["status"], m["cause"]) for m in r.messages] == [(f"not sent ({words})", cause)]


def test_a_case_the_buyer_placed_is_compared_as_any_case(tmp_path, madeup_out):
    """P31: a document that the buyer placed on an order on the review page (case.json's po_found_by "buyer", placing.BUYER) is no
    order the aid guessed. The buyer chose the order, so the case is compared and routed as the same document without po_found_by,
    and G01 never sends it whole to the buyer. A number the intake found otherwise ("held number") still does."""
    from aid.review.placing import BUYER
    d = deps(tmp_path, madeup_out)

    def opened(minute: int, found_by: str | None):
        case = open_upload_case(d.settings.cases_root, [madeup_out / "MU08_conf.pdf"], "250108", "confirmation", datetime(2026, 11, 12, 9, minute))
        if found_by is not None:
            meta = json.loads((case.root / "case.json").read_text(encoding="utf-8")) | {"po_found_by": found_by}
            (case.root / "case.json").write_text(json.dumps(meta), encoding="utf-8")
        return run_case(load_case(d.settings.cases_root, case.case_id), d)

    plain, placed, guessed = opened(0, None), opened(1, BUYER), opened(2, "held number")
    assert [(a.rule_id, a.route) for a in placed.actions] == [(a.rule_id, a.route) for a in plain.actions]
    assert "G01" not in [a.rule_id for a in placed.actions] and placed.status == plain.status
    assert [a.rule_id for a in guessed.actions] == ["G01"]
# --- follow_up_messages: a message sent again, a bounce sent once more, one reminder (Task 12d of P31, rows 4.39 to 4.41 of its table) ---

class Flaky:
    """A mailer that fails its first `failures` sends with `error` (a mailbox that cannot be reached, unless another is given) and
    writes every other message as a file through the file mailer, at the time `clock` gives, behind `guard` when one is given. It
    counts its tries and keeps the messages it was given."""
    name = "flaky"

    def __init__(self, out, failures: int = 1, error: Exception | None = None, clock=lambda: NOW, guard=None):
        self.files = FileMailer(out, sender="aid@example.com", clock=clock, guard=guard)
        self.failures, self.tries, self.given = failures, 0, []
        self.error = error or MailerError("made-up: the mailbox cannot be reached", "unreachable")

    def send(self, msg):
        self.tries += 1
        self.given.append(msg)
        if self.tries <= self.failures:
            raise self.error
        return self.files.send(msg)


class Counting:
    """A mailer that passes each message to another mailer and counts the tries; it carries the other's mark of a missing way to send."""
    name = "counting"

    def __init__(self, mailer):
        self.mailer, self.tries = mailer, 0

    @property
    def unrouted(self):
        return getattr(self.mailer, "unrouted", None)

    def send(self, msg):
        self.tries += 1
        return self.mailer.send(msg)


def following(d, mailer, **changes):
    """d as the runner runs a case with follow_up_messages on: the setting on, the host following up (Deps.follows_up), the made-up
    suppliers' addresses unless the changes say otherwise, and the mailer given."""
    settings = {"supplier_emails": ADDRESSES, "follow_up_messages": True} | changes
    return with_settings(d, **settings).model_copy(update={"mailer": mailer, "follows_up": True})


def sent_records(c) -> list[dict]:
    """The lines of the case's messages/sent.jsonl."""
    return [json.loads(line) for line in (c.root / "messages" / "sent.jsonl").read_text(encoding="utf-8").splitlines()]


def follow_up_lines(c) -> list[dict]:
    """The lines of the case's messages/follow_up.jsonl."""
    return [json.loads(line) for line in (c.root / "messages" / "follow_up.jsonl").read_text(encoding="utf-8").splitlines()]


def saved_result(c) -> CaseResult:
    return CaseResult.model_validate(c.read_step("result"))


def stable(record: dict) -> dict:
    """An audit record without the seconds that the steps took, which differ from one run to the next, and without the settings."""
    return {key: value for key, value in record.items() if key not in ("timings", "steps", "settings")}


def test_a_question_the_mailer_could_not_send_is_sent_again_at_the_next_pass(tmp_path, madeup_out):
    """MU17 with follow_up_messages on and a mailbox that cannot be reached at the first try. The question does not come to the buyer:
    the case waits, with no review item, the message is recorded as not sent (as it is without the setting), and it is kept in the
    result for the next pass, with the message as it was made. The pass that ran the case does not try again; the next pass sends
    it, the record of the result becomes the record of a message sent, the question is in messages/sent.jsonl at the time it was
    sent (its wait runs from then), and the attempt stands in the audit record and in messages/follow_up.jsonl. A runner that brings
    back a case that waits with no question out leaves this one alone while its message waits."""
    now = [NOW]
    out = tmp_path / "outbox"
    mailer = Flaky(out, failures=1, clock=lambda: now[0])
    d = following(deps(tmp_path, madeup_out), mailer)
    root = d.settings.cases_root
    c, r = run(d, madeup_out, "MU17", "250117")
    assert mailer.tries == 1 and r.status == "waiting" and r.review_items == [] and r.error is None
    assert [(m["template"], m["status"]) for m in r.messages] == [("line_missing_extra", "not sent (MailerError)")]
    assert [(u.rule_id, u.template, u.finding_ids, u.attempts) for u in r.unsent] == [("R07", "line_missing_extra", ["F1"], 0)]
    assert (r.unsent[0].message.to, r.unsent[0].message.cc) == ([SUPPLIER], [SETTINGS.buyer_email])
    assert r.digest_line == "PO 250117 (S17): wacht op de leverancier, geen schrijfacties"
    assert not (c.root / "messages" / "sent.jsonl").exists() and not out.exists() and c.read_step("result") == r.model_dump(mode="json")
    assert audit(c)["messages"][0]["error"].startswith("MailerError: made-up") and "follow_ups" not in audit(c)
    assert end_empty_waits(root, NOW + timedelta(minutes=1), d.settings) == [] and c.read_step("result")["status"] == "waiting"
    assert pipeline.follow_up(root, d, NOW) == [] and mailer.tries == 1                    # the pass that ran the case does not try again
    now[0] = NOW + timedelta(minutes=1)
    assert pipeline.follow_up(root, d, now[0]) == [] and mailer.tries == 2
    [eml] = out.glob("*.eml")
    sent = {"message_id": eml.stem, "to": [SUPPLIER], "subject": "PO 250117: 1 vraag over uw orderbevestiging",
            "sent_at": now[0].isoformat(timespec="seconds"), "refused_cc": 0}
    saved = saved_result(c)
    assert saved.status == "waiting" and saved.review_items == [] and saved.unsent == []
    assert saved.messages == [r.messages[0] | {"status": "sent", "timestamp": now[0].isoformat()} | sent]
    assert sent_records(c) == [sent | {"template": "line_missing_extra", "announced": "retry-0-1"}]        # the token of this try
    assert (read_eml(eml)["To"], read_eml(eml)["Cc"]) == (SUPPLIER, SETTINGS.buyer_email)
    line = {"kind": "retry", "attempt": 1, "at": now[0].isoformat(), "rule_id": "R07", "template": "line_missing_extra", "finding_ids": ["F1"],
            "status": "sent"} | sent
    assert audit(c)["follow_ups"] == [line] == follow_up_lines(c)
    assert pipeline.follow_up(root, d, now[0] + timedelta(minutes=1)) == [] and mailer.tries == 2        # sent once only
    assert escalate_pending(root, datetime(2026, 11, 17, 9, 1), d.settings) == []                         # its wait runs from 9:01
    assert escalate_pending(root, datetime(2026, 11, 17, 9, 2), d.settings) == [(c.case_id, "no answer in 3 working days")]


def test_a_question_that_cannot_be_sent_comes_to_the_buyer_after_three_tries_again(tmp_path, madeup_out):
    """The limit: a mailbox that stays out of reach. The question is tried again at each of the next three passes and no more, so the
    mailer is asked four times in all. The first two tries again leave the case waiting, with the number of tries in the result; the
    third that fails brings the case to the buyer with the item "message not sent" on the finding of the question, as the run would
    have without the setting, and the result's message record keeps the failure. Each try again is a line of the audit record, the
    last one marked as the end of the follow-up. No pass after that asks the mailer again."""
    now = [NOW]
    mailer = Flaky(tmp_path / "outbox", failures=99, clock=lambda: now[0])
    d = following(deps(tmp_path, madeup_out), mailer)
    root = d.settings.cases_root
    c, r = run(d, madeup_out, "MU17", "250117")
    assert (mailer.tries, r.status) == (1, "waiting")
    for again in (1, 2):
        now[0] = NOW + timedelta(minutes=again)
        assert pipeline.follow_up(root, d, now[0]) == [] and mailer.tries == 1 + again
        saved = saved_result(c)
        assert saved.status == "waiting" and saved.review_items == [] and [u.attempts for u in saved.unsent] == [again]
    now[0] = NOW + timedelta(minutes=3)
    assert pipeline.follow_up(root, d, now[0]) == [(c.case_id, "message not sent")] and mailer.tries == 4
    saved = saved_result(c)
    assert saved.status == "review" and saved.unsent == [] and saved.error is None
    assert [(i.item_id, i.finding_id, i.field, i.reason) for i in saved.review_items] == [("RI1", "F1", "line_presence", "message not sent")]
    assert saved.digest_line == "PO 250117 (S17): ter beoordeling, geen schrijfacties" and [m["status"] for m in saved.messages] == ["not sent (MailerError)"]
    lines = audit(c)["follow_ups"]
    assert [(line["kind"], line["attempt"], line["status"], line.get("gave_up")) for line in lines] == [
        ("retry", 1, "not sent (MailerError)", None), ("retry", 2, "not sent (MailerError)", None), ("retry", 3, "not sent (MailerError)", True)]
    assert all(line["error"].startswith("MailerError: made-up") and line["cause"] == "unreachable" for line in lines)
    for later in (4, 5):
        now[0] = NOW + timedelta(minutes=later)
        assert pipeline.follow_up(root, d, now[0]) == [] and mailer.tries == 4
    assert not (c.root / "messages" / "sent.jsonl").exists() and saved_result(c) == saved


def test_the_request_to_the_approver_is_sent_again_and_the_case_closes_once_it_is_sent(tmp_path, madeup_out):
    """A request counts as a message too. MU08 above the authorization limit makes its changes and asks the approver, whose mailbox
    cannot be reached at the first try: the case waits (it is no closed case while its request is not sent), the changes stay made,
    and the next pass sends the request, after which the case is closed as it would have been without the failure."""
    now = [NOW]
    out = tmp_path / "outbox"
    mailer = Flaky(out, failures=1, clock=lambda: now[0])
    limited, _ = above_authorization(following(deps(tmp_path, madeup_out), mailer))
    root = limited.settings.cases_root
    c, r = run(limited, madeup_out, "MU08", "250108")
    assert r.status == "waiting" and r.review_items == [] and [e.op.kind for e in r.write_entries] == [
        "po_line_price", "article_price", "attach_document", "set_status"]
    assert [(m["template"], m["status"]) for m in r.messages] == [("reapproval", "not sent (MailerError)")]
    assert [(u.template, u.message.to, u.message.cc) for u in r.unsent] == [("reapproval", [SETTINGS.approver_email], [SETTINGS.buyer_email])]
    assert end_empty_waits(root, NOW + timedelta(minutes=1), limited.settings) == [] and c.read_step("result")["status"] == "waiting"
    now[0] = NOW + timedelta(minutes=1)
    assert pipeline.follow_up(root, limited, now[0]) == []
    [eml] = out.glob("*.eml")
    saved = saved_result(c)
    assert (read_eml(eml)["To"], read_eml(eml)["Cc"], read_eml(eml)["X-Aid-Template"]) == (SETTINGS.approver_email, SETTINGS.buyer_email, "reapproval")
    assert saved.status == "closed" and saved.unsent == [] and [(m["template"], m["status"]) for m in saved.messages] == [("reapproval", "sent")]
    assert "afgesloten" in saved.digest_line and [e.op.kind for e in saved.write_entries] == [e.op.kind for e in r.write_entries]
    assert [record["template"] for record in sent_records(c)] == ["reapproval"] and [line["kind"] for line in audit(c)["follow_ups"]] == ["retry"]


def test_a_message_nothing_can_send_is_sent_again_once_a_way_to_send_is_there(tmp_path, madeup_out):
    """No mailbox is connected: nothing counts as asked and no file is written, as without the setting, but the case waits instead of
    coming to the buyer. A pass that still finds no way to send counts as a try; a pass that finds one (the settings were changed and
    the runner made its mailer again) sends the question."""
    now = [NOW]
    out = tmp_path / "outbox"
    nothing = FileMailer(out, sender="aid@example.com", clock=lambda: now[0], unrouted="no_mailbox")
    d = following(deps(tmp_path, madeup_out), nothing)
    root = d.settings.cases_root
    c, r = run(d, madeup_out, "MU17", "250117")
    assert r.status == "waiting" and [(m["status"], m["cause"]) for m in r.messages] == [("not sent (no mailbox connected)", "no_mailbox")]
    assert len(r.unsent) == 1 and not out.exists()
    now[0] = NOW + timedelta(minutes=1)
    assert pipeline.follow_up(root, d, now[0]) == [] and not out.exists()
    [line] = audit(c)["follow_ups"]
    assert (line["attempt"], line["status"], line["cause"]) == (1, "not sent (no mailbox connected)", "no_mailbox") and "error" not in line
    assert [u.attempts for u in saved_result(c).unsent] == [1]
    now[0] = NOW + timedelta(minutes=2)
    routed = d.model_copy(update={"mailer": FileMailer(out, sender="aid@example.com", clock=lambda: now[0])})
    assert pipeline.follow_up(root, routed, now[0]) == []
    [eml] = out.glob("*.eml")
    saved = saved_result(c)
    assert saved.status == "waiting" and saved.unsent == [] and [(m["status"], m["message_id"]) for m in saved.messages] == [("sent", eml.stem)]
    assert [(line["attempt"], line["status"]) for line in audit(c)["follow_ups"]] == [(1, "not sent (no mailbox connected)"), (2, "sent")]


def test_a_message_whose_hand_over_is_not_confirmed_at_a_try_again_counts_as_sent(tmp_path, madeup_out):
    """The first try fails; at the try again the mailer cannot confirm the hand-over: as in the run, the message counts as sent, with
    the note that it was not confirmed and under the id it would carry, so that a reply or a bounce that names it finds its case, and
    it is not sent a second time."""
    class FailsThenDoubts:
        name = "fails-then-doubts"

        def __init__(self):
            self.tries = 0

        def send(self, msg):
            self.tries += 1
            if self.tries == 1:
                raise MailerError("made-up: the mailbox cannot be reached", "unreachable")
            record = SentRecord(message_id="ab" * 16, to=msg.to, subject=msg.subject, sent_at=NOW.isoformat(), template=msg.template, unconfirmed=True)
            raise HandOverUnconfirmed("TimeoutError: no confirmation that the draft was sent", record)
    mailer = FailsThenDoubts()
    d = following(deps(tmp_path, madeup_out), mailer)
    c, r = run(d, madeup_out, "MU17", "250117")
    assert r.status == "waiting" and len(r.unsent) == 1
    assert pipeline.follow_up(d.settings.cases_root, d, NOW + timedelta(minutes=1)) == [] and mailer.tries == 2
    saved = saved_result(c)
    assert saved.status == "waiting" and saved.unsent == []
    assert [(m["status"], m["unconfirmed"], m["message_id"]) for m in saved.messages] == [("sent", True, "ab" * 16)]
    [record] = sent_records(c)
    [line] = audit(c)["follow_ups"]
    assert record["unconfirmed"] is True and (line["status"], line["unconfirmed"], line["message_id"]) == ("sent", True, "ab" * 16) and "error" not in line
    assert pipeline.follow_up(d.settings.cases_root, d, NOW + timedelta(minutes=2)) == [] and mailer.tries == 2
    reply = a_reply(tmp_path / "reply.eml", "Re: Vraag over orderbevestiging PO 250117", SUPPLIER, in_reply_to=f"<{'ab' * 16}@example.com>")
    assert file_answer(d.settings.cases_root, reply, NOW + timedelta(hours=1)) == c.case_id and saved_result(c).status == "review"


def test_two_messages_kept_for_the_next_pass_are_each_tried_again_and_recorded_in_their_place(tmp_path, madeup_out, monkeypatch):
    """A run that makes two questions (two templates, one_question_each) whose mailbox cannot be reached keeps both. The first try again sends the
    second only (the mailer fails once more first), and leaves the first waiting with one try counted; the next pass sends the first.
    Each message record of the result becomes the record of its own message, in its place, and the case waits for the answers."""
    items = {"quantity_unit": {"po_line_ids": "1", "doc_line_ids": "1", "field": "quantity", "po_value": "5", "doc_value": "6"},
             "line_missing_extra": {"po_line_ids": "3", "doc_line_ids": "", "field": "line_presence", "po_value": "KM-1703", "doc_value": ""}}
    actions = [Action(route="ASK", rule_id=rule, finding_ids=[finding], reason="ask the supplier", message=MessageSpec(template=template, items=[items[template]]))
               for rule, finding, template in (("R07", "F1", "line_missing_extra"), ("R06", "F2", "quantity_unit"))]
    monkeypatch.setattr("aid.pipeline.route", lambda findings, ctx, settings: actions)
    now = [NOW]
    mailer = Flaky(tmp_path / "outbox", failures=3, clock=lambda: now[0])           # the run's two tries fail, and the first of the next pass
    d = one_question_each(following(deps(tmp_path, madeup_out), mailer))
    c, r = run(d, madeup_out, "MU17", "250117")
    assert r.status == "waiting" and [(u.template, u.index, u.attempts) for u in r.unsent] == [("line_missing_extra", 0, 0), ("quantity_unit", 1, 0)]
    now[0] = NOW + timedelta(minutes=1)
    assert pipeline.follow_up(d.settings.cases_root, d, now[0]) == [] and mailer.tries == 4
    saved = saved_result(c)
    assert [(m["template"], m["status"]) for m in saved.messages] == [("line_missing_extra", "not sent (MailerError)"), ("quantity_unit", "sent")]
    assert [(u.template, u.attempts) for u in saved.unsent] == [("line_missing_extra", 1)] and saved.status == "waiting"
    now[0] = NOW + timedelta(minutes=2)
    assert pipeline.follow_up(d.settings.cases_root, d, now[0]) == [] and mailer.tries == 5
    saved = saved_result(c)
    assert [(m["template"], m["status"]) for m in saved.messages] == [("line_missing_extra", "sent"), ("quantity_unit", "sent")]
    assert saved.unsent == [] and saved.status == "waiting" and [record["template"] for record in sent_records(c)] == ["quantity_unit", "line_missing_extra"]
    assert [(line["template"], line["attempt"], line["status"]) for line in audit(c)["follow_ups"]] == [
        ("line_missing_extra", 1, "not sent (MailerError)"), ("quantity_unit", 1, "sent"), ("line_missing_extra", 2, "sent")]


def test_a_case_that_comes_to_the_buyer_anyway_keeps_no_message_back(tmp_path, madeup_out):
    """MU12 asks about the unit and leaves two items to the buyer, so it is in review whatever happens to its question. When the
    question cannot be sent its item "message not sent" stands at once, as without the setting, in the same place among the items,
    and nothing is kept for the next pass: the mailer is not asked again."""
    mailer = Flaky(tmp_path / "outbox", failures=99)
    d = following(deps(tmp_path, madeup_out), mailer)
    c, r = run(d, madeup_out, "MU12", "250112")
    plain = mailing(deps(tmp_path / "plain", madeup_out), tmp_path / "plain" / "outbox").model_copy(
        update={"mailer": Flaky(tmp_path / "plain" / "outbox", failures=99)})
    c2, r2 = run(plain, madeup_out, "MU12", "250112")
    assert r.status == "review" and r.unsent == [] and mailer.tries == 1 and "message not sent" in [item.reason for item in r.review_items]
    assert r.model_dump(mode="json") == r2.model_dump(mode="json")
    assert pipeline.follow_up(d.settings.cases_root, d, NOW + timedelta(minutes=1)) == [] and mailer.tries == 1


def test_a_message_kept_for_the_next_pass_comes_to_the_buyer_when_a_write_after_it_fails(tmp_path, madeup_out, monkeypatch):
    """The question of MU17 is kept for the next pass, and then a change of the same case is refused by the write route and waits for
    the buyer: the case comes to the buyer all the same, so the question is not held back any longer. Its item "message not sent"
    follows the item of the write, and no pass is left to try it."""
    asked = Action(route="ASK", rule_id="R07", finding_ids=["F1"], reason="ask the supplier about the missing or extra line",
                   message=MessageSpec(template="line_missing_extra", items=[{"po_line_ids": "3", "doc_line_ids": "", "field": "line_presence",
                                                                              "po_value": "KM-1703", "doc_value": ""}]))
    change = Action(route="AUTO", rule_id="R04", finding_ids=[], reason="price within threshold",
                    ops=[WriteOp(kind="po_line_price", po_number="250117", version=1, line_id="1", old_value="12.50", new_value="12.70")])
    monkeypatch.setattr("aid.pipeline.route", lambda findings, ctx, settings: [asked, change])
    mailer = Flaky(tmp_path / "outbox", failures=99)
    d = following(deps(tmp_path, madeup_out, writer=Executing("failed", error="the ERP refused the change")), mailer)
    c, r = run(d, madeup_out, "MU17", "250117")
    assert r.status == "review" and r.unsent == [] and [(i.item_id, i.finding_id, i.reason) for i in r.review_items] == [
        ("RI1", None, "write failed: the ERP refused the change"), ("RI2", "F1", "message not sent")]
    assert pipeline.follow_up(d.settings.cases_root, d, NOW + timedelta(minutes=1)) == [] and mailer.tries == 1


MESSAGES_OFF_WORDS = "not sent (messages off for this supplier)"


def test_a_supplier_on_the_list_of_messages_off_gets_nothing_by_the_follow_up(tmp_path, madeup_out):
    """messages_off_suppliers says that the aid sends a supplier nothing by itself: that holds for what the follow-up would send. The
    supplier is put on the list after its question went out. At half the wait no reminder goes, the question that bounced is not
    sent once more to the sender, and a question that waited for a pass is not sent at it; each is recorded with its cause, the
    reminder and the bounce once, the message that waited coming to the buyer as "message not sent". A request to the approver is no
    message to the supplier: for the same supplier it is sent at its next try."""
    now = [NOW]
    mailer = Flaky(tmp_path / "reminder" / "outbox", failures=0, clock=lambda: now[0])
    d = following(deps(tmp_path / "reminder", madeup_out), mailer)
    c, r = run(d, madeup_out, "MU17", "250117")
    off = with_settings(d, messages_off_suppliers=["S17"])
    for moment in (datetime(2026, 11, 13, 21, 1), datetime(2026, 11, 13, 22, 0)):
        assert pipeline.follow_up(d.settings.cases_root, off, moment) == [] and mailer.tries == 1
    [line] = audit(c)["follow_ups"]
    assert (line["kind"], line["status"], line["cause"]) == ("reminder", MESSAGES_OFF_WORDS, "messages_off") and len(sent_records(c)) == 1
    # a bounce
    mailer = Flaky(tmp_path / "bounce" / "outbox", failures=0, clock=lambda: now[0])
    d, c, first = asked_with_a_sender(tmp_path / "bounce", madeup_out, mailer)
    now[0] = NOW + timedelta(minutes=5)
    bounce_of(d, c, first, tmp_path / "bounce", now[0])
    off = with_settings(d, messages_off_suppliers=["S17"])
    assert pipeline.follow_up(d.settings.cases_root, off, now[0]) == [] and mailer.tries == 1 and len(sent_records(c)) == 1
    [line] = audit(c)["follow_ups"]
    assert (line["kind"], line["question"], line["status"], line["cause"]) == ("bounce", first, MESSAGES_OFF_WORDS, "messages_off")
    assert escalate_pending(d.settings.cases_root, now[0], off.settings) == [(c.case_id, "message bounced")]
    # a message that waits for a pass
    now[0] = NOW
    mailer = Flaky(tmp_path / "retry" / "outbox", failures=1, clock=lambda: now[0])
    d = following(deps(tmp_path / "retry", madeup_out), mailer)
    c, r = run(d, madeup_out, "MU17", "250117")
    assert r.status == "waiting" and len(r.unsent) == 1
    off = with_settings(d, messages_off_suppliers=["S17"])
    now[0] = NOW + timedelta(minutes=1)
    assert pipeline.follow_up(d.settings.cases_root, off, now[0]) == [(c.case_id, "message not sent")] and mailer.tries == 1
    [line] = audit(c)["follow_ups"]
    assert (line["attempt"], line["status"], line["cause"], line["gave_up"]) == (1, MESSAGES_OFF_WORDS, "messages_off", True)
    assert saved_result(c).status == "review" and not list((tmp_path / "retry").rglob("*.eml"))
    # the request to the approver is no message to the supplier
    mailer = Flaky(tmp_path / "request" / "outbox", failures=1, clock=lambda: now[0])
    limited, _ = above_authorization(following(deps(tmp_path / "request", madeup_out), mailer))
    c, r = run(limited, madeup_out, "MU08", "250108")
    assert r.status == "waiting" and [u.template for u in r.unsent] == ["reapproval"]
    off = with_settings(limited, messages_off_suppliers=["S08"])
    assert pipeline.follow_up(limited.settings.cases_root, off, now[0] + timedelta(minutes=1)) == [] and saved_result(c).status == "closed"


def test_the_guard_of_the_test_mode_is_never_tried_around(tmp_path, madeup_out):
    """A message the guard of the test mode refuses is not kept for another try, whatever the setting: it comes to the buyer at once
    with the cause "test_mode", no file is written and no pass asks the mailer again. One that failed for another reason and meets
    the guard at its next try (the test mode was switched on meanwhile) comes to the buyer at that try, and is not tried a third
    time."""
    now = [NOW]
    counting = Counting(FileMailer(tmp_path / "outbox", sender="aid@example.com", clock=lambda: now[0], guard=OwnOnly([OWNER])))
    d = following(deps(tmp_path, madeup_out), counting, test_mode=True, own_addresses=[OWNER])
    root = d.settings.cases_root
    c, r = run(d, madeup_out, "MU17", "250117")
    assert r.status == "review" and r.unsent == [] and [(m["status"], m["cause"]) for m in r.messages] == [(TEST_MODE_WORDS, "test_mode")]
    assert [(i.finding_id, i.reason) for i in r.review_items] == [("F1", "message not sent")] and counting.tries == 1
    for minute in (1, 2, 3, 4):
        now[0] = NOW + timedelta(minutes=minute)
        assert pipeline.follow_up(root, d, now[0]) == [] and counting.tries == 1
    assert not (tmp_path / "outbox").exists() and "follow_ups" not in audit(c) and saved_result(c) == r
    # the second way: a transient failure first, the guard at the next try
    other = tmp_path / "second"
    flaky = Flaky(other / "outbox", failures=1, clock=lambda: now[0])
    d2 = following(deps(other, madeup_out), flaky)
    c2, r2 = run(d2, madeup_out, "MU17", "250117")
    assert r2.status == "waiting" and len(r2.unsent) == 1
    guarded = mailer_of_the_settings(with_settings(d2, send_via="file", test_mode=True, own_addresses=[OWNER]))
    now[0] = NOW + timedelta(minutes=1)
    assert pipeline.follow_up(d2.settings.cases_root, guarded, now[0]) == [(c2.case_id, "message not sent")]
    saved = saved_result(c2)
    assert saved.status == "review" and saved.unsent == [] and [(i.finding_id, i.reason) for i in saved.review_items] == [("F1", "message not sent")]
    [line] = audit(c2)["follow_ups"]
    assert (line["attempt"], line["status"], line["cause"], line["gave_up"]) == (1, TEST_MODE_WORDS, "test_mode", True) and "error" not in line
    assert not list(other.rglob("*.eml")) and flaky.tries == 1


@pytest.mark.parametrize("on, follows", [(False, False), (False, True), (True, False)], ids=["off", "off, host follows up", "on, host does not"])
def test_a_message_that_cannot_be_sent_goes_to_the_buyer_as_before_unless_the_setting_is_on_and_the_host_follows_up(tmp_path, madeup_out, on, follows):
    """With follow_up_messages off, also when the host says that it follows up, and with it on in a host that does not (the batch, the
    capture server), a message the mailer cannot send comes to the buyer at once with "message not sent", as before: the same
    result, the same step files and the same audit record, byte for byte but for the seconds the steps took and the settings, as a
    run that never heard of the setting; no file of the follow-up is written and follow_up sends and writes nothing."""
    plain = Flaky(tmp_path / "plain" / "outbox", failures=99)
    c1, r1 = run(mailing(deps(tmp_path / "plain", madeup_out), tmp_path / "plain" / "outbox").model_copy(update={"mailer": plain}), madeup_out, "MU17", "250117")
    mailer = Flaky(tmp_path / "other" / "outbox", failures=99)
    d = with_settings(deps(tmp_path / "other", madeup_out), supplier_emails=ADDRESSES, follow_up_messages=on).model_copy(
        update={"mailer": mailer, "follows_up": follows})
    c2, r2 = run(d, madeup_out, "MU17", "250117")
    assert (plain.tries, mailer.tries) == (1, 1) and r1.status == r2.status == "review" and r2.unsent == []
    assert [item.reason for item in r2.review_items] == ["message not sent"]
    assert pipeline.follow_up(d.settings.cases_root, d, NOW + timedelta(minutes=5)) == [] and mailer.tries == 1
    assert (c1.root / "steps" / "08_result.json").read_bytes() == (c2.root / "steps" / "08_result.json").read_bytes()
    assert [path.name for path in sorted(c1.root.rglob("*"))] == [path.name for path in sorted(c2.root.rglob("*"))]
    assert stable(audit(c1)) == stable(audit(c2)) and "follow_ups" not in audit(c2) and not (c2.root / "messages" / "follow_up.jsonl").exists()


def test_a_message_kept_for_the_next_pass_goes_to_the_buyer_with_the_case_when_the_case_comes_to_the_buyer_otherwise(tmp_path, madeup_out):
    """The case waits for another question (a quantity question that went out) while a message of it waits for the next pass. A reply
    to the question that went out, and a bounce of it, each bring the case to the buyer as before; the message that waited comes to
    him with it, as the item "message not sent", so that nothing waits for a pass that no longer follows up a case in review."""
    for name, subject, sender, reason in (("reply", "Re: Vraag over orderbevestiging PO 250117", "sales@s17.example.com", "supplier answered: read the reply"),
                                          ("bounce", "Undeliverable: Vraag over orderbevestiging PO 250117", "postmaster@example.com", "message bounced")):
        base = tmp_path / name
        mailer = Flaky(base / "outbox", failures=99)
        d = following(deps(base, madeup_out), mailer)
        root = d.settings.cases_root
        c, r = run(d, madeup_out, "MU17", "250117")
        assert r.status == "waiting" and len(r.unsent) == 1
        record_sent(c, SentRecord(message_id="ab" * 16, to=[SUPPLIER], subject="s", sent_at=NOW.isoformat(), template="quantity_unit"))
        e_mail = a_reply(base / "answer.eml", subject, sender, in_reply_to=f"<{'ab' * 16}@example.com>")
        assert file_answer(root, e_mail, NOW + timedelta(minutes=1)) == c.case_id
        if name == "bounce":
            assert escalate_pending(root, NOW + timedelta(minutes=1), d.settings) == [(c.case_id, "message bounced")]
        saved = saved_result(c)
        assert saved.status == "review" and saved.unsent == []
        assert [(i.finding_id, i.reason) for i in saved.review_items] == [(None, reason), ("F1", "message not sent")]
        assert pipeline.follow_up(root, d, NOW + timedelta(minutes=2)) == [] and mailer.tries == 1


def test_a_message_kept_for_the_next_pass_is_handed_over_when_the_setting_is_turned_off(tmp_path, madeup_out):
    """The setting is switched off while a message waits for the next pass. Nothing follows it up any more, and a waiting case with no
    question out is brought back by the runner, as ever; the message comes to the buyer with it, as "message not sent"."""
    mailer = Flaky(tmp_path / "outbox", failures=99)
    d = following(deps(tmp_path, madeup_out), mailer)
    c, r = run(d, madeup_out, "MU17", "250117")
    assert r.status == "waiting" and len(r.unsent) == 1
    off = with_settings(d, follow_up_messages=False)
    assert pipeline.follow_up(d.settings.cases_root, off, NOW + timedelta(minutes=1)) == [] and mailer.tries == 1
    assert end_empty_waits(d.settings.cases_root, NOW + timedelta(minutes=1), off.settings) == [(c.case_id, "no question is open")]
    saved = saved_result(c)
    assert saved.status == "review" and saved.unsent == [] and [(i.finding_id, i.reason) for i in saved.review_items] == [
        (None, "no question is open"), ("F1", "message not sent")]


# --- a bounce sent once more ---

def asked_with_a_sender(base, madeup_out, mailer, sender=SENDER, **changes):
    """MU17 asked as the runner asks it, follow_up_messages on, with the sender of its confirmation's e-mail kept with the case
    (SENDER, an address other than the supplier's), and sender_as_supplier_address on, as the scan keeps a sender only with it on, unless
    the changes say otherwise. Returns the dependencies, the case and the id of its question."""
    d = following(deps(base, madeup_out), mailer, **({"sender_as_supplier_address": True} | changes))
    c = sender_case(d, madeup_out, sender=sender)
    return d, c, run_case(c, d).messages[0]["message_id"]


def bounce_of(d, c, question: str, folder, now: datetime, name: str = "bounce.eml") -> None:
    """The non-delivery notice of the question, filed with its case as the scan of the watched folder files it."""
    notice = a_reply(folder / name, "Undeliverable: Vraag over orderbevestiging PO 250117", "postmaster@example.com", in_reply_to=f"<{question}@example.com>")
    assert file_answer(d.settings.cases_root, notice, now) == c.case_id


def test_a_bounced_question_is_sent_once_more_to_the_sender_the_case_keeps(tmp_path, madeup_out):
    """MU17 asked at the address the settings give S17, the sender of its confirmation's e-mail kept with the case (SENDER, another
    address). The question bounces. Before the case comes to the buyer the same question is sent to the sender, the buyer in copy: a
    new question in messages/sent.jsonl that names the question it asks again, which it settles, so that the pass that ends waits
    (escalate_pending) brings nothing back and the case still waits. The result keeps the new question's record, marked as sent to
    the sender, and the audit record and messages/follow_up.jsonl keep the line of the bounce. A pass after that sends nothing more.
    When the question sent once more bounces too, there is no third: the case comes to the buyer with "message bounced", naming it."""
    now = [NOW]
    out = tmp_path / "outbox"
    mailer = Flaky(out, failures=0, clock=lambda: now[0])
    d, c, first = asked_with_a_sender(tmp_path, madeup_out, mailer)
    root = d.settings.cases_root
    now[0] = NOW + timedelta(minutes=5)
    bounce_of(d, c, first, tmp_path, now[0])
    assert pipeline.follow_up(root, d, now[0]) == [] and mailer.tries == 2
    again = sent_records(c)[1]
    assert sent_records(c)[0]["message_id"] == first and "resends" not in sent_records(c)[0]
    assert (again["to"], again["template"], again["resends"], again["subject"], again["sent_at"]) == (
        [SENDER], "line_missing_extra", first, "PO 250117: 1 vraag over uw orderbevestiging", now[0].isoformat(timespec="seconds"))
    [mail] = [read_eml(path) for path in out.glob("*.eml") if path.stem == again["message_id"]]
    assert (mail["To"], mail["Cc"], mail["X-Aid-Template"]) == (SENDER, SETTINGS.buyer_email, "line_missing_extra") and "KM-1703" in mail.get_content()
    assert escalate_pending(root, now[0], d.settings) == [] and end_empty_waits(root, now[0], d.settings) == []
    saved = saved_result(c)
    assert saved.status == "waiting" and saved.review_items == []
    assert [(m["status"], m["to"], m.get("address_from"), m.get("after_bounce_of")) for m in saved.messages] == [
        ("sent", [SUPPLIER], None, None), ("sent", [SENDER], "sender", first)]
    assert saved.messages[1]["message_id"] == again["message_id"] and saved.messages[1]["finding_ids"] == saved.messages[0]["finding_ids"]
    [line] = audit(c)["follow_ups"]
    assert (line["kind"], line["question"], line["status"], line["to"], line["message_id"], line["at"]) == (
        "bounce", first, "sent", [SENDER], again["message_id"], now[0].isoformat())
    assert follow_up_lines(c) == [line]
    assert pipeline.follow_up(root, d, now[0] + timedelta(minutes=1)) == [] and mailer.tries == 2
    now[0] += timedelta(minutes=5)
    bounce_of(d, c, again["message_id"], tmp_path, now[0], name="again.eml")
    assert pipeline.follow_up(root, d, now[0]) == [] and mailer.tries == 2
    assert escalate_pending(root, now[0], d.settings) == [(c.case_id, "message bounced")]
    saved = saved_result(c)
    assert saved.status == "review" and [(i.reason, i.question) for i in saved.review_items] == [("message bounced", again["message_id"])]


def test_a_reply_to_the_question_sent_once_more_answers_it(tmp_path, madeup_out):
    """The question sent to the sender is a question of the case like any: a reply that names it is filed and brings the case to the
    buyer, and nothing of the question that bounced is asked about again."""
    now = [NOW]
    mailer = Flaky(tmp_path / "outbox", failures=0, clock=lambda: now[0])
    d, c, first = asked_with_a_sender(tmp_path, madeup_out, mailer)
    now[0] = NOW + timedelta(minutes=5)
    bounce_of(d, c, first, tmp_path, now[0])
    assert pipeline.follow_up(d.settings.cases_root, d, now[0]) == []
    again = sent_records(c)[1]["message_id"]
    reply = a_reply(tmp_path / "reply.eml", "Re: Vraag over orderbevestiging PO 250117", SENDER, in_reply_to=f"<{again}@example.com>")
    assert file_answer(d.settings.cases_root, reply, now[0] + timedelta(hours=1)) == c.case_id
    saved = saved_result(c)
    assert saved.status == "review" and [i.reason for i in saved.review_items] == ["supplier answered: read the reply"]
    assert escalate_pending(d.settings.cases_root, NOW + timedelta(days=30), d.settings) == []


def test_the_question_sent_once_more_keeps_the_review_items_the_first_was_about(tmp_path, madeup_out):
    """A question the buyer asked on the review page is about review items (item_ids in sent.jsonl and in the result's record), by
    which the page knows which question about an item is out. When it bounces and is sent once more to the sender, the new question
    names the same items, so that it is the question out about them."""
    now = [NOW]
    mailer = Flaky(tmp_path / "outbox", failures=0, clock=lambda: now[0])
    d, c, first = asked_with_a_sender(tmp_path, madeup_out, mailer)
    path, result = c.root / "messages" / "sent.jsonl", saved_result(c)
    path.write_text(json.dumps(sent_records(c)[0] | {"item_ids": ["RI1"]}) + "\n", encoding="utf-8")
    c.write_step(8, "result", result.model_copy(update={"messages": [result.messages[0] | {"rule_id": "B01", "item_ids": ["RI1"]}]}))
    now[0] = NOW + timedelta(minutes=5)
    bounce_of(d, c, first, tmp_path, now[0])
    assert pipeline.follow_up(d.settings.cases_root, d, now[0]) == []
    assert [record.get("item_ids") for record in sent_records(c)] == [["RI1"], ["RI1"]] and sent_records(c)[1]["resends"] == first
    assert [(m["rule_id"], m.get("item_ids")) for m in saved_result(c).messages] == [("B01", ["RI1"]), ("B01", ["RI1"])]


def test_the_buyer_can_ask_again_on_the_item_of_a_question_that_was_sent_once_more(tmp_path, madeup_out):
    """The question sent to the sender bounces too and comes to the buyer as "message bounced", naming it. It is a question the run
    asked itself, so the page offers "Leverancier vragen" on the item: the close sends that question again, its template and items,
    as a new question to the address of the settings, and the case waits for it."""
    from aid.review.app import close_case, decide
    now = [NOW]
    mailer = Flaky(tmp_path / "outbox", failures=0, clock=lambda: now[0])
    d, c, first = asked_with_a_sender(tmp_path, madeup_out, mailer)
    root = d.settings.cases_root
    now[0] = NOW + timedelta(minutes=5)
    bounce_of(d, c, first, tmp_path, now[0])
    assert pipeline.follow_up(root, d, now[0]) == []
    again = sent_records(c)[1]["message_id"]
    bounce_of(d, c, again, tmp_path, now[0], name="again.eml")
    assert escalate_pending(root, now[0], d.settings) == [(c.case_id, "message bounced")]
    result = saved_result(c)
    assert pipeline.asked_by_the_run(result, result.review_items[0]) == result.messages[1]
    decide(c, "RI1", "ask")
    now[0] += timedelta(minutes=5)
    closed = close_case(c, d)
    assert closed.status == "waiting" and [(m["rule_id"], m["template"], m["status"], m["to"]) for m in closed.messages][-1] == (
        "B01", "line_missing_extra", "sent", [SUPPLIER])
    assert [(record["to"], record.get("resends")) for record in sent_records(c)] == [([SUPPLIER], None), ([SENDER], first), ([SUPPLIER], None)]


@pytest.mark.parametrize("name, changes, sender", [
    ("sender first", {"supplier_emails": {}, "sender_as_supplier_address": True}, SENDER),
    ("same address", {"supplier_emails": {"S17": "verkoop@s17.example.com"}}, "Verkoop@S17.Example.com"),
    ("capitals in the supplier's address", {"supplier_emails": {"S17": "Verkoop@S17.Example.com"}}, "verkoop@s17.example.com"),
    ("a name around the address", {"supplier_emails": {"S17": "Verkoop S17 <verkoop@s17.example.com>"}}, "verkoop@s17.example.com")],
    ids=["the question went to the sender", "the same address in other capitals", "capitals in the supplier's address", "a name around the address"])
def test_a_bounce_is_not_sent_again_to_the_address_that_bounced(tmp_path, madeup_out, name, changes, sender):
    """The question went to the sender in the first place (S17 has no address of its own and sender_as_supplier_address is on), or to
    the supplier's address that is the sender's own in other capitals: there is no other address to try, and the case comes to the
    buyer with "message bounced" as before."""
    now = [NOW]
    mailer = Flaky(tmp_path / "outbox", failures=0, clock=lambda: now[0])
    d, c, first = asked_with_a_sender(tmp_path, madeup_out, mailer, sender=sender, **changes)
    now[0] = NOW + timedelta(minutes=5)
    bounce_of(d, c, first, tmp_path, now[0])
    assert pipeline.follow_up(d.settings.cases_root, d, now[0]) == [] and mailer.tries == 1
    assert escalate_pending(d.settings.cases_root, now[0], d.settings) == [(c.case_id, "message bounced")]
    assert len(sent_records(c)) == 1 and "follow_ups" not in audit(c)


def test_a_question_that_bounces_later_is_not_sent_to_a_sender_that_was_asked_already(tmp_path, madeup_out):
    """The question went to the sender once, after a bounce, and bounced again; the case came to the buyer, who asked again at the
    supplier's address, and that question bounces too. The sender was asked already: there is no other address, and the case comes
    to the buyer with "message bounced" instead of a third question to the same address."""
    now = [NOW]
    mailer = Flaky(tmp_path / "outbox", failures=0, clock=lambda: now[0])
    d, c, first = asked_with_a_sender(tmp_path, madeup_out, mailer)
    root = d.settings.cases_root
    now[0] = NOW + timedelta(minutes=5)
    bounce_of(d, c, first, tmp_path, now[0])
    assert pipeline.follow_up(root, d, now[0]) == [] and mailer.tries == 2
    again = sent_records(c)[1]["message_id"]
    bounce_of(d, c, again, tmp_path, now[0], name="again.eml")
    assert escalate_pending(root, now[0], d.settings) == [(c.case_id, "message bounced")]
    third = "cd" * 16                                              # the buyer asked again, as a close does: a new question of the case
    result = saved_result(c)
    record_sent(c, SentRecord(message_id=third, to=[SUPPLIER], subject=QUESTION_SUBJECT, sent_at=now[0].isoformat(timespec="seconds"),
                              template="line_missing_extra"))
    c.write_step(8, "result", result.model_copy(update={"status": "waiting", "messages": [*result.messages, result.messages[0] | {"message_id": third}]}))
    now[0] += timedelta(minutes=5)
    bounce_of(d, c, third, tmp_path, now[0], name="third.eml")
    assert pipeline.follow_up(root, d, now[0]) == [] and mailer.tries == 2
    assert escalate_pending(root, now[0], d.settings)[-1:] == [(c.case_id, "message bounced")] and len(sent_records(c)) == 3


def test_a_bounce_of_a_case_that_keeps_no_sender_comes_to_the_buyer_as_before(tmp_path, madeup_out):
    now = [NOW]
    mailer = Flaky(tmp_path / "outbox", failures=0, clock=lambda: now[0])
    d = following(deps(tmp_path, madeup_out), mailer)
    c, r = run(d, madeup_out, "MU17", "250117")                      # the case of an upload keeps no sender
    now[0] = NOW + timedelta(minutes=5)
    bounce_of(d, c, r.messages[0]["message_id"], tmp_path, now[0])
    assert pipeline.follow_up(d.settings.cases_root, d, now[0]) == [] and mailer.tries == 1
    assert escalate_pending(d.settings.cases_root, now[0], d.settings) == [(c.case_id, "message bounced")] and "follow_ups" not in audit(c)


def test_a_bounce_is_sent_to_the_sender_only_while_sender_as_supplier_address_is_on(tmp_path, madeup_out):
    """Second reading of P31, finding 7: the question that bounced was sent once more to the sender the case kept without looking at
    sender_as_supplier_address again, so that a company that had turned the setting off after the case was opened, a setting that
    says the aid never writes to the sender of an e-mail, still had its question go to the sender. With the setting off at the pass
    that follows the bounce nothing is sent: the case comes to the buyer with "message bounced" as it does without the follow-up;
    the same case with the setting on is sent once more."""
    now = [NOW]
    mailer = Flaky(tmp_path / "off" / "outbox", failures=0, clock=lambda: now[0])
    d, c, first = asked_with_a_sender(tmp_path / "off", madeup_out, mailer)
    now[0] = NOW + timedelta(minutes=5)
    bounce_of(d, c, first, tmp_path / "off", now[0])
    off = with_settings(d, sender_as_supplier_address=False)
    assert pipeline.follow_up(d.settings.cases_root, off, now[0]) == [] and mailer.tries == 1 and len(sent_records(c)) == 1
    assert escalate_pending(d.settings.cases_root, now[0], off.settings) == [(c.case_id, "message bounced")]
    mailer = Flaky(tmp_path / "on" / "outbox", failures=0, clock=lambda: now[0])
    d, c, first = asked_with_a_sender(tmp_path / "on", madeup_out, mailer)
    bounce_of(d, c, first, tmp_path / "on", now[0])
    assert pipeline.follow_up(d.settings.cases_root, d, now[0]) == [] and mailer.tries == 2 and len(sent_records(c)) == 2


def test_a_bounce_is_not_sent_again_around_the_guard_of_the_test_mode(tmp_path, madeup_out):
    """In the test mode the question to the supplier's address passes the guard because that address and the copy are own addresses.
    The sender the case kept is not one: the guard refuses the question sent once more, the refusal is recorded in the audit record
    with its cause, nothing is written, and the case comes to the buyer with "message bounced" as before. The guard is asked once."""
    now = [NOW]
    ours = [SUPPLIER, SETTINGS.buyer_email]
    counting = Counting(FileMailer(tmp_path / "outbox", sender="aid@example.com", clock=lambda: now[0], guard=OwnOnly(ours)))
    d, c, first = asked_with_a_sender(tmp_path, madeup_out, counting, test_mode=True, own_addresses=ours)
    root = d.settings.cases_root
    now[0] = NOW + timedelta(minutes=5)
    bounce_of(d, c, first, tmp_path, now[0])
    assert counting.tries == 1 and pipeline.follow_up(root, d, now[0]) == [] and counting.tries == 2
    assert len(list((tmp_path / "outbox").glob("*.eml"))) == 1 and len(sent_records(c)) == 1
    [line] = audit(c)["follow_ups"]
    assert (line["kind"], line["question"], line["status"], line["cause"]) == ("bounce", first, TEST_MODE_WORDS, "test_mode") and "message_id" not in line
    assert escalate_pending(root, now[0], d.settings) == [(c.case_id, "message bounced")]
    assert pipeline.follow_up(root, d, now[0] + timedelta(minutes=1)) == [] and counting.tries == 2


def test_with_the_setting_off_a_bounce_comes_to_the_buyer_as_before(tmp_path, madeup_out):
    now = [NOW]
    mailer = Flaky(tmp_path / "outbox", failures=0, clock=lambda: now[0])
    d, c, first = asked_with_a_sender(tmp_path, madeup_out, mailer)
    now[0] = NOW + timedelta(minutes=5)
    bounce_of(d, c, first, tmp_path, now[0])
    off = with_settings(d, follow_up_messages=False)
    assert pipeline.follow_up(d.settings.cases_root, off, now[0]) == [] and mailer.tries == 1 and len(sent_records(c)) == 1
    assert escalate_pending(d.settings.cases_root, now[0], off.settings) == [(c.case_id, "message bounced")] and "follow_ups" not in audit(c)


# --- one reminder at half the wait ---

QUESTION_SUBJECT = "PO 250117: 1 vraag over uw orderbevestiging"


def asked_and_waiting(base, madeup_out, at: datetime = NOW, **changes):
    """MU17 asked at `at` (by default Thursday 12 November, 9:00) as the runner asks it, with follow_up_messages on and a file mailer
    into base/outbox whose clock is the first item returned. Returns the clock, the mailer, the dependencies, the case and the id of
    the question."""
    now = [at]
    mailer = Flaky(base / "outbox", failures=0, clock=lambda: now[0])
    d = following(deps(base, madeup_out), mailer, **changes)
    c, r = run(d, madeup_out, "MU17", "250117", now=at)
    assert r.status == "waiting"
    return now, mailer, d, c, r.messages[0]["message_id"]


def test_one_reminder_goes_to_the_supplier_when_half_the_wait_has_passed(tmp_path, madeup_out):
    """The wait is three working days, so half of it is a working day and a half: for a question sent on Thursday at 9:00, Friday at
    21:00. Before that nothing goes. After it one reminder goes to the address the question went to, the buyer in copy, with its own
    Dutch text that asks the open point again, in an e-mail of the template "reminder"; it is recorded in messages/sent.jsonl as a message
    that reminds of the question, in the audit record and in messages/follow_up.jsonl, and changes nothing else: the result is as it
    was and the wait still ends at its deadline, with "no answer in 3 working days", as without the setting. No second reminder goes."""
    now, mailer, d, c, question = asked_and_waiting(tmp_path, madeup_out)
    root, before = d.settings.cases_root, c.read_step("result")
    now[0] = datetime(2026, 11, 13, 20, 59)
    assert pipeline.follow_up(root, d, now[0]) == [] and mailer.tries == 1
    now[0] = datetime(2026, 11, 13, 21, 1)
    assert pipeline.follow_up(root, d, now[0]) == [] and mailer.tries == 2
    reminder = sent_records(c)[1]
    assert reminder == {"message_id": reminder["message_id"], "to": [SUPPLIER], "subject": "Herinnering PO 250117: 1 open vraag over uw orderbevestiging",
                        "sent_at": "2026-11-13T21:01:00", "template": "reminder", "refused_cc": 0, "reminds": [question],
                        "announced": reminder["announced"]}
    [mail] = [read_eml(path) for path in (tmp_path / "outbox").glob("*.eml") if path.stem == reminder["message_id"]]
    body = mail.get_content()
    assert (mail["To"], mail["Cc"], mail["Subject"], mail["X-Aid-Template"]) == (SUPPLIER, SETTINGS.buyer_email, reminder["subject"], "reminder")
    assert body.startswith("Geachte heer, mevrouw,") and "Op 12-11-2026 stuurden wij u een vraag over" in body and "onze inkooporder PO 250117" in body
    assert "1. Regel 3, KM-1703 (Afdichtingsset pomp): deze regel staat niet op uw bevestiging" in body and "Hebt u al geantwoord, dan kunt u deze herinnering negeren." in body
    assert body.rstrip().endswith("Met vriendelijke groet,\n\nInkoop")
    assert c.read_step("result") == before and sent_records(c)[0]["message_id"] == question
    [line] = audit(c)["follow_ups"]
    assert (line["kind"], line["questions"], line["status"], line["message_id"], line["at"]) == (
        "reminder", [question], "sent", reminder["message_id"], now[0].isoformat())
    assert follow_up_lines(c) == [line]
    for hours in (1, 24):                                       # no second reminder, whatever the passes after it
        assert pipeline.follow_up(root, d, now[0] + timedelta(hours=hours)) == [] and mailer.tries == 2
    assert escalate_pending(root, datetime(2026, 11, 17, 9, 0), d.settings) == []
    assert escalate_pending(root, datetime(2026, 11, 17, 9, 1), d.settings) == [(c.case_id, "no answer in 3 working days")]
    saved = saved_result(c)
    assert [(i.reason, i.question) for i in saved.review_items] == [("no answer in 3 working days", question)] and saved.status == "review"
    escalation = json.loads((c.root / "messages" / "escalated.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert escalation["covers"] == [question]                   # the reminder is no question and covers none


def test_the_reminder_is_in_english_when_the_settings_say_so(tmp_path, madeup_out):
    now, mailer, d, c, question = asked_and_waiting(tmp_path, madeup_out, language="en", buyer_name="J. Jansen")
    now[0] = datetime(2026, 11, 13, 21, 1)
    assert pipeline.follow_up(d.settings.cases_root, d, now[0]) == []
    reminder = sent_records(c)[1]
    assert reminder["subject"] == "Reminder PO 250117: 1 open question about your order confirmation"
    [mail] = [read_eml(path) for path in (tmp_path / "outbox").glob("*.eml") if path.stem == reminder["message_id"]]
    body = mail.get_content()
    assert body.startswith("Dear Sir or Madam,") and "On 12 November 2026 we sent you a question about" in body
    assert "1. Line 3, KM-1703 (Afdichtingsset pomp): this line is not on your confirmation" in body
    assert "If you have already answered, please ignore this reminder." in body and body.rstrip().endswith("Kind regards,\n\nPurchasing\nJ. Jansen")


def test_half_the_wait_counts_working_days():
    """Half the wait is counted as the wait is: the whole working days of half of it, Saturday and Sunday skipped, and half a working
    day (twelve hours) more for an odd number of days; a moment that falls on a weekend counts from Monday, at the same time of
    day. The reminder is due after that moment and before the deadline of the wait."""
    from aid.messaging import halfway
    thursday, friday, saturday = datetime(2026, 11, 12, 9, 0), datetime(2026, 11, 13, 15, 0), datetime(2026, 11, 14, 10, 0)
    assert halfway(thursday, 3) == datetime(2026, 11, 13, 21, 0)
    assert halfway(thursday, 1) == datetime(2026, 11, 12, 21, 0)
    assert halfway(thursday, 2) == datetime(2026, 11, 13, 9, 0)
    assert halfway(thursday, 5) == datetime(2026, 11, 16, 21, 0)
    assert halfway(friday, 1) == datetime(2026, 11, 16, 3, 0)
    assert halfway(friday, 3) == datetime(2026, 11, 17, 3, 0)
    assert halfway(saturday, 3) == datetime(2026, 11, 16, 22, 0)
    assert halfway(thursday, 0) == thursday


def test_a_reminder_goes_after_the_weekend_when_half_the_wait_falls_in_it(tmp_path, madeup_out):
    """A wait of one working day for a question sent on Friday at 15:00 ends on Monday at 15:00, and half of it, twelve hours, is
    Saturday 3:00, which counts from Monday: the reminder goes on Monday after 3:00, not on the Saturday."""
    now, mailer, d, c, question = asked_and_waiting(tmp_path, madeup_out, at=datetime(2026, 11, 13, 15, 0), ask_wait_working_days=1)
    for moment, tries in ((datetime(2026, 11, 14, 12, 0), 1), (datetime(2026, 11, 15, 12, 0), 1), (datetime(2026, 11, 16, 2, 59), 1),
                          (datetime(2026, 11, 16, 3, 1), 2)):
        now[0] = moment
        assert pipeline.follow_up(d.settings.cases_root, d, moment) == [] and mailer.tries == tries, moment


def test_the_reminder_moment_is_before_the_deadline_for_every_start_and_every_wait_of_one_to_five_days():
    """Second reading of P31, finding 3 (the reviewer's probe_half.py): with a wait of one working day and a question sent on a Saturday or
    a Sunday, half the wait counted from Monday fell after the deadline, so that no reminder could ever be due. The moment of the
    reminder (halfway) is never before the sending, never on a Saturday or a Sunday, and before the deadline of the wait for every
    day of the week and every hour of it and for waits of one to five working days, but for one start, a question sent on a Saturday
    or a Sunday at 00:00 with a wait of one working day, whose deadline is Monday at 00:00 and leaves no working time before it: there
    halfway is the deadline itself, so that no reminder is due (the reminder is sent only when the moment has passed and the deadline has
    not)."""
    from aid.messaging import _deadline, halfway
    monday = datetime(2026, 11, 9)
    seen_none = []
    for days in range(1, 6):
        for day in range(7):
            for hour in range(24):
                sent = monday + timedelta(days=day, hours=hour)
                moment, deadline = halfway(sent, days), _deadline(sent, days)
                if moment == deadline:
                    seen_none.append((days, sent))
                else:
                    assert sent <= moment < deadline and moment.weekday() < 5, (days, sent, moment, deadline)
    assert seen_none == [(1, datetime(2026, 11, 14, 0)), (1, datetime(2026, 11, 15, 0))]
    saturday, sunday = datetime(2026, 11, 14, 9, 0), datetime(2026, 11, 15, 9, 0)
    assert halfway(saturday, 1) == halfway(sunday, 1) == datetime(2026, 11, 16, 0, 0) and _deadline(saturday, 1) == datetime(2026, 11, 16, 9, 0)


def test_a_question_sent_on_a_saturday_with_a_wait_of_one_working_day_gets_its_reminder_on_monday_morning(tmp_path, madeup_out):
    """A question sent on Saturday at 9:00 with a wait of one working day ends on Monday at 9:00 (the Sunday is skipped). Half of it falls
    on the weekend, which counts from Monday, after the deadline, where it was never due: now the reminder is due from the start of
    the first working day, Monday at 0:00, and goes at the first pass after it and before the deadline, once; none goes on the
    Saturday or the Sunday, and none after the deadline."""
    now, mailer, d, c, question = asked_and_waiting(tmp_path, madeup_out, at=datetime(2026, 11, 14, 9, 0), ask_wait_working_days=1)
    for moment, tries in ((datetime(2026, 11, 14, 20, 0), 1), (datetime(2026, 11, 15, 20, 0), 1), (datetime(2026, 11, 16, 0, 0), 1),
                          (datetime(2026, 11, 16, 0, 1), 2), (datetime(2026, 11, 16, 8, 0), 2)):
        now[0] = moment
        assert pipeline.follow_up(d.settings.cases_root, d, moment) == [] and mailer.tries == tries, moment


def test_a_reply_to_the_reminder_answers_the_question_and_its_bounce_changes_nothing(tmp_path, madeup_out):
    """A supplier may answer the reminder instead of the question: the reply names the reminder, belongs to the question it reminds
    of, and brings the case to the buyer as the reply to the question would, with the question answered. The bounce of a reminder
    (the reminder did not arrive; the question did) is filed and ends no wait."""
    from aid.messaging import open_questions, question_ends
    now, mailer, d, c, question = asked_and_waiting(tmp_path, madeup_out)
    root = d.settings.cases_root
    now[0] = datetime(2026, 11, 13, 21, 1)
    assert pipeline.follow_up(root, d, now[0]) == []
    reminder = sent_records(c)[1]["message_id"]
    bounce = a_reply(tmp_path / "bounce.eml", "Undeliverable: Herinnering: vraag over orderbevestiging PO 250117", "postmaster@example.com",
                     in_reply_to=f"<{reminder}@example.com>")
    assert file_answer(root, bounce, now[0] + timedelta(minutes=1)) == c.case_id
    assert [q.message_id for q in open_questions(c.root / "messages", 3)] == [question]
    assert escalate_pending(root, now[0] + timedelta(minutes=2), d.settings) == [] and saved_result(c).status == "waiting"
    reply = a_reply(tmp_path / "reply.eml", "Re: Herinnering: vraag over orderbevestiging PO 250117", SUPPLIER, in_reply_to=f"<{reminder}@example.com>")
    assert question_ends(c.root / "messages") == {}
    assert file_answer(root, reply, now[0] + timedelta(hours=1)) == c.case_id
    saved = saved_result(c)
    assert saved.status == "review" and [i.reason for i in saved.review_items] == ["supplier answered: read the reply"]
    assert open_questions(c.root / "messages", 3) == [] and escalate_pending(root, NOW + timedelta(days=30), d.settings) == []
    assert audit(c)["answers"][-1]["message_id"] == reminder and question_ends(c.root / "messages") == {question: 0}   # the question ended with it


def test_no_reminder_goes_unless_the_question_waits_within_its_wait_and_the_setting_is_on(tmp_path, madeup_out):
    """No reminder goes when the setting is off, when the wait is over (the pass that ends it brings the case to the buyer), when the
    question is answered, when it bounced, or when the case is no longer waiting."""
    half = datetime(2026, 11, 13, 21, 1)
    now, mailer, d, c, question = asked_and_waiting(tmp_path / "off", madeup_out)
    off = with_settings(d, follow_up_messages=False)
    assert pipeline.follow_up(d.settings.cases_root, off, half) == [] and mailer.tries == 1 and "follow_ups" not in audit(c)
    now, mailer, d, c, question = asked_and_waiting(tmp_path / "late", madeup_out)
    assert pipeline.follow_up(d.settings.cases_root, d, datetime(2026, 11, 17, 9, 1)) == [] and mailer.tries == 1       # past the deadline
    assert escalate_pending(d.settings.cases_root, datetime(2026, 11, 17, 9, 1), d.settings) == [(c.case_id, "no answer in 3 working days")]
    now, mailer, d, c, question = asked_and_waiting(tmp_path / "answered", madeup_out)
    reply = a_reply(tmp_path / "answered" / "reply.eml", "Re: vraag", SUPPLIER, in_reply_to=f"<{question}@example.com>")
    assert file_answer(d.settings.cases_root, reply, NOW + timedelta(hours=1)) == c.case_id
    assert pipeline.follow_up(d.settings.cases_root, d, half) == [] and mailer.tries == 1
    now, mailer, d, c, question = asked_and_waiting(tmp_path / "bounced", madeup_out)
    bounce = a_reply(tmp_path / "bounced" / "bounce.eml", "Undeliverable: vraag", "postmaster@example.com", in_reply_to=f"<{question}@example.com>")
    assert file_answer(d.settings.cases_root, bounce, NOW + timedelta(hours=1)) == c.case_id
    assert pipeline.follow_up(d.settings.cases_root, d, half) == [] and mailer.tries == 1               # a bounce is no silence
    assert escalate_pending(d.settings.cases_root, half, d.settings) == [(c.case_id, "message bounced")]
    now, mailer, d, c, question = asked_and_waiting(tmp_path / "reviewed", madeup_out)
    c.write_step(8, "result", saved_result(c).model_copy(update={"status": "review"}))
    assert pipeline.follow_up(d.settings.cases_root, d, half) == [] and mailer.tries == 1


def test_a_reminder_the_guard_keeps_back_is_recorded_and_not_tried_again(tmp_path, madeup_out):
    """The question went to own addresses in the test mode. By half the wait the own addresses are others (the settings changed): the
    guard refuses the reminder, which is recorded in the audit record with its cause and written nowhere, and it is not tried again
    at the passes after it, so that the guard is asked once and the audit record does not fill up. The case still comes to the buyer
    at the end of the wait."""
    ours = [SUPPLIER, SETTINGS.buyer_email]
    first = mailer_of_the_settings(with_settings(deps(tmp_path, madeup_out), supplier_emails=ADDRESSES, send_via="file", test_mode=True, own_addresses=ours,
                                                 follow_up_messages=True)).model_copy(update={"follows_up": True})
    c, r = run(first, madeup_out, "MU17", "250117")
    outbox = tmp_path / "cases" / "outbox"
    assert r.status == "waiting" and len(list(outbox.glob("*.eml"))) == 1
    counting = Counting(FileMailer(outbox, sender="aid@example.com", guard=OwnOnly([OWNER])))
    changed = with_settings(first, own_addresses=[OWNER]).model_copy(update={"mailer": counting})
    for moment in (datetime(2026, 11, 13, 21, 1), datetime(2026, 11, 13, 22, 0), datetime(2026, 11, 14, 22, 0)):
        assert pipeline.follow_up(first.settings.cases_root, changed, moment) == [] and counting.tries == 1
    [line] = audit(c)["follow_ups"]
    assert (line["kind"], line["status"], line["cause"], line["questions"]) == ("reminder", TEST_MODE_WORDS, "test_mode", [r.messages[0]["message_id"]])
    assert "message_id" not in line and len(sent_records(c)) == 1 and len(list(outbox.glob("*.eml"))) == 1
    assert escalate_pending(first.settings.cases_root, datetime(2026, 11, 17, 9, 1), first.settings) == [(c.case_id, "no answer in 3 working days")]


# --- P31, Task 13: two order lines confirmed as one line (the setting combined_lines; Yijie's decision of 7 December 2026) ---

COMBINED_DIR = REPO_ROOT / "aid" / "practice" / "combined"
COMBINED_STEP_FILES = sorted([*STEP_FILES, "04_combined.json"])
COMBINED_AUDIT_STEPS = [*AUDIT_STEPS[:3], "combined", *AUDIT_STEPS[3:]]


def combined_run(tmp_path, madeup_out, name: str, on: bool = True, decider=None, **settings):
    """The practice confirmation `name` of aid/practice/combined run as a case against its own practice order, read by the template
    parser, with combined_lines on unless `on` is False and the other settings as given: the dependencies, the case and its result."""
    from aid.practice.make import COMBINED_CASES

    practice = next(case for case in COMBINED_CASES if case.name == name)
    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"combined_lines": on, **settings}))
    if decider is not None:
        d = d.model_copy(update={"decider": decider})
    d.store.add(COMBINED_DIR / f"po_{practice.po_number}.pdf")
    c = open_upload_case(d.settings.cases_root, [COMBINED_DIR / f"{name}.pdf"], practice.po_number, "confirmation", NOW)
    return d, c, run_case(c, d)


def combined_pairs(c) -> list[tuple]:
    """The pairs of step 04 of the case: the order lines, the document lines, the basis and the kind of each."""
    return [(pair["po_line_ids"], pair["doc_line_ids"], pair["basis"], pair["kind"]) for pair in c.read_step("match")["pairs"]]


def test_two_order_lines_confirmed_as_one_line_are_a_match_with_combined_lines_on(tmp_path, madeup_out):
    """c01 of the practice set: the supplier confirms order lines 1 and 2 (10 and 20 of KM-3110, at 12,50, on the same day) as one line of
    30. With combined_lines on the line is split before the matching, each part is paired with its order line and compared with it, and
    the price, the quantity, the unit and the day are matches for both: no difference, no review item, the case closes as any case that
    agrees. Step 04_combined holds the split, and the audit record has it before the match, with the settings that show combined_lines;
    step 02 holds the reading as it was read, one line."""
    decider = FakeDecider(None, 0.0)
    d, c, r = combined_run(tmp_path, madeup_out, "c01_matches", decider=decider)
    assert (r.status, r.error, r.review_items) == ("closed", None, []) and r.findings.flags == [] and r.findings.uncompared == []
    assert [(m.field, m.po_line_ids, m.doc_line_ids) for m in r.findings.matches if m.field == "line_presence"] == [
        ("line_presence", ["1"], ["1.1"]), ("line_presence", ["2"], ["1.2"])]
    assert [(a.rule_id, a.route) for a in r.actions] == [("R01", "AUTO")]
    assert [e.op.kind for e in r.write_entries] == ["attach_document", "set_status"] and decider.decisions == []
    assert c.read_step("combined") == {"combined": [{"line_id": "1", "item_code": "KM-3110", "quantity": "30", "unit": "pc", "parts": [
        {"line_id": "1.1", "po_line_id": "1", "quantity": "10"}, {"line_id": "1.2", "po_line_id": "2", "quantity": "20"}]}]}
    assert combined_pairs(c) == [(["1"], ["1.1"], "code", "matched"), (["2"], ["1.2"], "code", "matched")]
    assert [line["line_id"] for line in c.read_step("read_document")["lines"]] == ["1"] and step_names(c) == COMBINED_STEP_FILES
    recorded = audit(c)
    assert [step["name"] for step in recorded["steps"]] == COMBINED_AUDIT_STEPS and "combined" in recorded["timings"]
    assert recorded["steps"][3]["payload"] == c.read_step("combined") and recorded["settings"]["combined_lines"] is True


def test_the_same_confirmation_goes_to_the_buyer_with_the_setting_off(tmp_path, madeup_out):
    """With combined_lines off, as it is by default, c01 is what it was: the line of 30 is one uncertain pair with both order lines, the
    comparison leaves its five fields uncompared, "match uncertain", and the case is in review with an item for each. There is no step
    04_combined, the audit record has none and its settings do not name combined_lines."""
    d, c, r = combined_run(tmp_path, madeup_out, "c01_matches", on=False)
    assert r.status == "review" and r.findings.flags == [] and {u.reason for u in r.findings.uncompared} == {"match uncertain"}
    assert [(i.field, i.reason) for i in r.review_items] == [(field, "match uncertain") for field in (
        "price", "quantity", "unit", "delivery_date", "line_presence")]
    assert [(pair["po_line_ids"], pair["doc_line_ids"]) for pair in c.read_step("match")["uncertain"]] == [(["1", "2"], ["1"])]
    assert step_names(c) == sorted(STEP_FILES) and [step["name"] for step in audit(c)["steps"]] == AUDIT_STEPS
    assert "combined_lines" not in audit(c)["settings"] and "combined" not in audit(c)["timings"]


def test_a_date_that_is_too_late_for_the_second_order_line_only_is_a_difference_on_that_line(tmp_path, madeup_out):
    """c02: the supplier delivers all 30 on 21-12-2026, the day of order line 1 and five weeks after that of order line 2. Order line 1
    agrees, and the flag is on order line 2 alone, with the supplier's day and its source on the confirmation. The supplier has no known
    lead time, so the rules give the item to the buyer, with the reason as for any date."""
    d, c, r = combined_run(tmp_path, madeup_out, "c02_late_for_line_2")
    [flag] = r.findings.flags
    assert (flag.field, flag.po_line_ids, flag.doc_line_ids, flag.detail, flag.po_value.value, flag.doc_value.value) == (
        "delivery_date", ["2"], ["1.2"], "later", "2026-11-16", "2026-12-21")
    assert flag.doc_value.source is not None and "1 KM-3111" in flag.doc_value.source.text and r.findings.uncompared == []
    assert ("delivery_date", ["1"]) in [(m.field, m.po_line_ids) for m in r.findings.matches]
    assert r.status == "review" and [(i.finding_id, i.field, i.reason) for i in r.review_items] == [
        ("F1", "delivery_date", "no lead time known for the supplier")]


def test_the_change_the_rules_prepare_for_a_late_date_is_that_of_its_own_order_line(tmp_path, madeup_out):
    """With a lead time of 30 days (and the tolerance of 7) the day, 35 days after that of order line 2, is within it: the rule takes the
    date over for order line 2, and only for it: one prepared change, of line 2, from 16-11-2026 to 21-12-2026, and none for line 1,
    whose day is the supplier's. Exact gets each order line with its own quantity, and the case closes."""
    d, c, r = combined_run(tmp_path, madeup_out, "c02_late_for_line_2", supplier_lead_times={**SETTINGS.supplier_lead_times, "S41": 30})
    assert [(a.rule_id, a.route, a.reason) for a in r.actions] == [
        ("R02", "AUTO", "delivery date within the lead time plus the tolerance"), ("R01", "AUTO", r.actions[1].reason)]
    assert [(e.op.kind, e.op.line_id, e.op.old_value, e.op.new_value) for e in r.write_entries if e.op.kind == "po_line_date"] == [
        ("po_line_date", "2", "2026-11-16", "2026-12-21")]
    assert r.status == "closed" and r.review_items == [] and c.read_step("combined")["combined"][0]["parts"][1]["quantity"] == "20"


def test_a_price_that_differs_from_both_order_lines_is_one_item_for_each_of_them(tmp_path, madeup_out):
    """c03: 13,50 against 12,50 on both order lines, which the supplier confirmed together. The comparison flags the price of each
    order line (the part that answers it), 8 percent above the order's, which is beyond the threshold: two review items, one for each,
    and the quantities, units and days of both are matches."""
    d, c, r = combined_run(tmp_path, madeup_out, "c03_price_differs")
    assert [(f.field, f.po_line_ids, f.doc_line_ids, f.po_value.value, f.doc_value.value) for f in r.findings.flags] == [
        ("price", ["1"], ["1.1"], "12.50", "13.50"), ("price", ["2"], ["1.2"], "12.50", "13.50")]
    assert [(a.rule_id, a.route, a.finding_ids, a.reason) for a in r.actions] == [
        ("R05", "REVIEW", ["F1"], "price above threshold"), ("R05", "REVIEW", ["F2"], "price above threshold")]
    assert r.status == "review" and [(i.finding_id, i.reason) for i in r.review_items] == [
        ("F1", "price above threshold"), ("F2", "price above threshold")] and r.write_entries == []
    assert r.findings.uncompared == [] and len([m for m in r.findings.matches if m.field != "price" and m.po_line_ids]) == 8


@pytest.mark.parametrize("name, why", [
    ("c04_partial_quantity", "25 is not the sum of 10 and 20: the step does not guess which order line is short"),
    ("c05_prices_differ_on_the_order", "the order lines are at 12,50 and 11,90"),
    ("c06_second_line_same_article", "a second line of the confirmation carries the code")])
def test_a_line_the_step_does_not_split_goes_to_the_buyer_as_it_did(tmp_path, madeup_out, name, why):
    """c04, c05 and c06 with combined_lines on: nothing is split, so no step 04_combined is written, the audit record has none, and the
    frozen matching and comparison see the lines as they always saw them: uncertain pairs, left uncompared, "match uncertain", for the
    buyer."""
    d, c, r = combined_run(tmp_path, madeup_out, name)
    assert r.status == "review" and r.findings.flags == [] and {u.reason for u in r.findings.uncompared} == {"match uncertain"}, why
    assert {i.reason for i in r.review_items} == {"match uncertain"} and r.write_entries == []
    assert step_names(c) == sorted(STEP_FILES) and [step["name"] for step in audit(c)["steps"]] == AUDIT_STEPS
    assert audit(c)["settings"]["combined_lines"] is True
    again = run_case(open_upload_case(d.settings.cases_root, [COMBINED_DIR / f"{name}.pdf"], c.po_number, "confirmation", LATER), with_settings(
        d, combined_lines=False))
    assert again.findings == r.findings                              # with the setting off the findings are the same, to the letter


def test_two_order_lines_of_the_same_quantity_are_a_match_and_the_decider_is_asked_nothing(tmp_path, madeup_out):
    """c07: 15 and 15 against 30. The frozen matching alone cannot tell the two parts apart, so the step pairs them by their place, and
    nothing is asked of the decider: the case closes."""
    decider = FakeDecider(None, 0.0)
    d, c, r = combined_run(tmp_path, madeup_out, "c07_equal_quantities", decider=decider)
    assert (r.status, r.review_items, r.findings.flags, r.findings.uncompared) == ("closed", [], [], []) and decider.decisions == []
    assert combined_pairs(c) == [(["1"], ["1.1"], "code", "matched"), (["2"], ["1.2"], "code", "matched")]


def test_three_order_lines_confirmed_as_one_line_are_a_match(tmp_path, madeup_out):
    d, c, r = combined_run(tmp_path, madeup_out, "c08_three_order_lines")
    assert (r.status, r.review_items, r.findings.flags, r.findings.uncompared) == ("closed", [], [], [])
    assert [(part["line_id"], part["po_line_id"], part["quantity"]) for part in c.read_step("combined")["combined"][0]["parts"]] == [
        ("1.1", "1", "10"), ("1.2", "2", "20"), ("1.3", "3", "30")]


def test_a_combined_line_beside_a_plain_line_leaves_the_plain_line_to_the_frozen_matching(tmp_path, madeup_out):
    """c09: the first two order lines are confirmed on line 1, the third on line 2. The parts are paired by the step, the plain line by
    its code and quantity as the frozen matching pairs it, and all pairs stand in the order of their order lines."""
    d, c, r = combined_run(tmp_path, madeup_out, "c09_beside_a_plain_line")
    assert (r.status, r.review_items, r.findings.flags, r.findings.uncompared) == ("closed", [], [], [])
    assert combined_pairs(c) == [(["1"], ["1.1"], "code", "matched"), (["2"], ["1.2"], "code", "matched"), (["3"], ["2"], "code", "matched")]
    assert [record["line_id"] for record in c.read_step("combined")["combined"]] == ["1"]


def test_a_step_file_of_an_earlier_attempt_is_removed_when_a_run_splits_nothing(tmp_path, madeup_out):
    """The case of c01 is run again with the setting off: the step file 04_combined of the first run is gone, so that the case
    folder and the audit record say the same."""
    d, c, r = combined_run(tmp_path, madeup_out, "c01_matches")
    assert "04_combined.json" in step_names(c) and r.status == "closed"
    again = run_case(c, with_settings(d, combined_lines=False), rerun=True)
    assert again.status == "review" and step_names(c) == sorted(STEP_FILES)
    assert [step["name"] for step in audit(c)["steps"]] == AUDIT_STEPS


def test_a_cart_is_never_split_by_the_pipeline(tmp_path, madeup_out):
    """combined_lines concerns confirmations: the case of a cart is run as it is, with the setting on, and no step 04_combined is written."""
    d = with_settings(deps(tmp_path, madeup_out), combined_lines=True)
    c, r = run(d, madeup_out, "CART01", "250421", kind="cart", document="CART01.html")
    assert "04_combined.json" not in step_names(c) and r.error is None


def test_without_a_selected_version_nothing_is_split(tmp_path, madeup_out):
    """With combined_lines on, a case whose order the store does not hold is run as it is: nothing is matched or compared, there is no
    step 04_combined, and the case goes to the buyer for it, as without the setting."""
    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"combined_lines": True}))
    c = open_upload_case(d.settings.cases_root, [COMBINED_DIR / "c01_matches.pdf"], "259999", "confirmation", NOW)
    r = run_case(c, d)
    assert r.findings is None and r.error is None and [(a.rule_id, a.reason) for a in r.actions] == [("R09", "no version selected")]
    assert "04_combined.json" not in step_names(c) and [step["name"] for step in audit(c)["steps"]] == AUDIT_STEPS


def test_a_price_basis_in_doubt_on_a_combined_line_goes_to_the_buyer_under_its_own_rule(tmp_path, madeup_out):
    """The line that was split has its price basis in doubt (the title of the price column says per 100): every part keeps that doubt,
    so the price of each is left uncompared, and K01 takes both items, which it finds by the id of the part: the lines of the document
    by id are those of the split document, and the audit record of K01 holds the basis of each part."""
    def doubted_basis(path, kind):
        doc = read_with_parser(path, kind)
        [line] = doc.lines
        doubt = DocValue(value="1", text="1", source=line.price_basis.source, uncertain=True,
                         doubt=BasisDoubt(basis="100", by="title", text="Prijs per 100 st"))
        return doc.model_copy(update={"reader": "llm:test:v2", "lines": [line.model_copy(update={"price_basis": doubt})]})

    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"combined_lines": True})).model_copy(update={"reader": doubted_basis})
    d.store.add(COMBINED_DIR / "po_253110.pdf")
    c = open_upload_case(d.settings.cases_root, [COMBINED_DIR / "c01_matches.pdf"], "253110", "confirmation", NOW)
    r = run_case(c, d)
    assert r.error is None and r.status == "review" and r.findings.flags == []
    assert [(u.field, u.po_line_ids, u.doc_line_ids, u.reason) for u in r.findings.uncompared] == [
        ("price", ["1"], ["1.1"], "unreadable or unverified source"), ("price", ["2"], ["1.2"], "unreadable or unverified source")]
    assert [(a.rule_id, a.route, a.finding_ids, a.reason) for a in r.actions] == [("K01", "REVIEW", ["U1", "U2"], "price basis in doubt")]
    [decision] = [one for one in audit(c)["decisions"] if one["rule_id"] == "K01"]
    assert sorted(decision["inputs"]["price_basis"]) == ["1.1", "1.2"]


# --- templates_after_service_failure: the layout templates before a case fails because the AI service could not read its document (Task 12b of P31, row 2.3 of its table) ---

AFTER_FAILURE_STEP = "02_template_after_failure.json"
RUNNER_GAVE_UP = "Copilot could not read this document: Copilot refused: 500 no code"      # the error of a case the runner gave up
GUARD_REFUSED = exploration.NOT_MADE_UP.format(service="Azure OpenAI")                       # the error of a document the guard refused
FAILED_BY = [("the runner gave the case up", RUNNER_GAVE_UP), ("the guard refused the document", GUARD_REFUSED)]


class NothingSent:
    """A client of an exploration service that fails the test when it is asked for a reading: the guard of the reader must refuse the
    document before anything is sent."""
    name = "nothing-sent"

    def complete(self, req):
        raise AssertionError("the guard let a request through")


def copilot_failure(tmp_path, madeup_out) -> CopilotError:
    """The failure of the AI service as the Copilot client raises it: the fake Graph of aid/tests/fakes.py answers 500 to the call that
    opens the conversation, and the client raises its CopilotError "Copilot refused: 500 no code". Nothing leaves the PC."""
    account = MicrosoftAccount(TENANT_ID, CLIENT_ID, SecretStore(tmp_path / "secrets"), app=FakeApp(accounts=[USERNAME]))
    client = CopilotClient(account, session=copilot_session(created=FakeResponse(500)))
    with pytest.raises(CopilotError) as raised:
        client.complete(reading_request(madeup_out / "MU01_conf.pdf"))
    return raised.value


def gives_up(failure: Exception):
    """The reader of a case that the runner gives up after the failures of the AI service: the runner finishes such a case with a
    reader that raises the ReaderError of a document the service could not read (_finish of aid/runner.py), with the failure's text."""
    error = COULD_NOT_READ.format(error=" ".join(str(failure).split()))

    def read(path, kind):
        raise ReaderError(error)
    return read


def failing_reader(source: str, tmp_path, madeup_out):
    """The reader of a case the AI service could not read and its document, in one of the two ways of FAILED_BY: the runner's give-up
    after Copilot answered 500, or the guard of an exploration reader, which refuses a document that is no file of the made-up set (MU01
    with one byte more) before anything is sent. Both fail with an error that begins "Copilot could not read this document"."""
    if source == FAILED_BY[0][0]:
        return gives_up(copilot_failure(tmp_path, madeup_out)), madeup_out / "MU01_conf.pdf"
    copy = tmp_path / "copy" / "MU01_conf.pdf"
    copy.parent.mkdir()
    copy.write_bytes((madeup_out / "MU01_conf.pdf").read_bytes() + b"\n")
    return llm_reader(exploration.guarded("azure_openai", NothingSent())), copy


def with_templates(d, reader, **changes):
    """d with templates_after_service_failure on, the changes laid over its settings, and the reader given. The setting is one the
    settings know: model_copy would take any name."""
    assert "templates_after_service_failure" in Settings.model_fields
    return with_settings(d, templates_after_service_failure=True, **changes).model_copy(update={"reader": reader})


def step_files(c) -> list[str]:
    return sorted(path.name for path in (c.root / "steps").glob("*.json"))


@pytest.fixture
def looked_for(monkeypatch):
    """The calls of detect_template from the pipeline, counted: a list that gets one entry per call."""
    calls, real = [], pipeline.detect_template

    def counted(path, templates):
        calls.append(path)
        return real(path, templates)
    monkeypatch.setattr(pipeline, "detect_template", counted)
    return calls


def test_the_error_of_a_document_the_service_could_not_read_begins_the_same_in_every_place_that_makes_or_reads_it():
    """The pipeline tells a document the AI service could not read by the start of the reader's error, SERVICE_COULD_NOT_READ. The
    runner's COULD_NOT_READ and the refusals of the stand-in and of the exploration readers begin with it, and it is the start the
    review page reads as "fail:copilot" (status._COPILOT_REFUSED), so that the three never part."""
    from aid.readers import stand_in
    from aid.review import status
    start = pipeline.SERVICE_COULD_NOT_READ
    assert start == "Copilot could not read this document"
    assert COULD_NOT_READ.startswith(f"{start}: ") and exploration.NOT_MADE_UP.startswith(f"{start}: ") and stand_in.NOT_MADE_UP.startswith(f"{start}: ")
    assert status._COPILOT_REFUSED == f"ReaderError: {start}"


def test_with_the_setting_off_a_case_the_service_could_not_read_fails_as_it_did(tmp_path, madeup_out, looked_for):
    """templates_after_service_failure is off by default. MU01, which the layout template table_nl fits, with the reader of a case the
    runner gave up after the failures of the AI service (Copilot answered 500): the case fails with the service's words, as it did, no
    layout template is looked for, no step of the setting is written, and the audit record names the step that failed and does not
    name the setting among its settings."""
    assert Settings.model_fields["templates_after_service_failure"].default is False and SETTINGS.templates_after_service_failure is False
    failure = copilot_failure(tmp_path, madeup_out)
    assert str(failure) == "Copilot refused: 500 no code"
    d = deps(tmp_path, madeup_out).model_copy(update={"reader": gives_up(failure)})
    c, r = run(d, madeup_out, "MU01", "250101")
    assert (r.status, r.error) == ("failed", f"ReaderError: {RUNNER_GAVE_UP}")
    assert looked_for == [] and step_files(c) == ["01_po_versions.json", "08_result.json"]
    record = audit(c)
    assert [step["name"] for step in record["steps"]] == ["po_versions", "result"]
    assert [error["step"] for error in record["errors"]] == ["read_document"] and "templates_after_service_failure" not in record["settings"]


@pytest.mark.parametrize("source, words", FAILED_BY)
def test_with_the_setting_on_a_case_a_template_fits_is_read_and_compared_after_the_service_failed(tmp_path, madeup_out, source, words):
    """MU01 with the setting on, after the AI service could not read it (the runner gave the case up after the failures of the service,
    or the guard of the exploration reader refused the document): the layout template table_nl reads it, whole, and the case is
    compared and ends as it ends with the parser on the same document, closed with its attachment and its status prepared. Step
    02_template_after_failure and the audit say that the service failed, what it said and which template read the document; the reading
    is the parser's, the audit holds no call and no model of a reader, and the settings it records name the setting."""
    reader, document = failing_reader(source, tmp_path, madeup_out)
    d = with_templates(deps(tmp_path / "on", madeup_out), reader)
    c = open_upload_case(d.settings.cases_root, [document], "250101", "confirmation", d.clock())
    r = run_case(c, d)
    parser = deps(tmp_path / "parser", madeup_out)
    parsed = run_case(open_upload_case(parser.settings.cases_root, [madeup_out / "MU01_conf.pdf"], "250101", "confirmation", parser.clock()), parser)
    assert r.status == parsed.status == "closed" and r.error is None and outcome(r) == outcome(parsed)
    assert {e.op.kind for e in r.write_entries} == {"attach_document", "set_status"}
    assert c.read_step("read_document")["reader"] == "parser:table_nl"
    record = {"service_failure": words, "read_by": "template", "template": "table_nl", "reason": None}
    assert c.read_step("template_after_failure") == record
    kept = audit(c)
    assert [step["payload"] for step in kept["steps"] if step["name"] == "template_after_failure"] == [record]
    assert [step["name"] for step in kept["steps"]][:3] == ["po_versions", "template_after_failure", "read_document"]
    assert kept["calls"] == [] and kept["model"] == [] and kept["errors"] == []
    assert kept["settings"]["templates_after_service_failure"] is True
    assert step_files(c) == sorted([*STEP_FILES, AFTER_FAILURE_STEP])


def test_a_case_read_by_a_template_after_the_failure_goes_through_the_comparison_as_any_case(tmp_path, madeup_out):
    """MU07, whose price is above the threshold: read by its template after the service failed, the case is compared, and the price
    difference is a review item for the buyer, with nothing written, as it is with the parser."""
    d = with_templates(deps(tmp_path / "on", madeup_out), gives_up(copilot_failure(tmp_path, madeup_out)))
    c, r = run(d, madeup_out, "MU07", "250107")
    _, parsed = run(deps(tmp_path / "parser", madeup_out), madeup_out, "MU07", "250107")
    assert c.read_step("read_document")["reader"].startswith("parser:") and r.error is None
    assert r.status == parsed.status == "review" and r.review_items[0].field == "price" and r.write_entries == []
    assert outcome(r) == outcome(parsed)


def test_with_the_setting_on_and_no_template_that_fits_the_case_fails_as_it_did(tmp_path, madeup_out, monkeypatch):
    """MU01 while the templates hold no table_nl, with the setting on and the AI service unable to read the document: no template fits,
    so the case fails as it does with the setting off, with the same error, the same outcome, the same digest line and the same
    step that failed. The one record that differs says that the templates were tried and that none fits."""
    monkeypatch.setattr(pipeline, "load_templates", lambda: [t for t in load_templates() if t.name != "table_nl"])
    reader = gives_up(copilot_failure(tmp_path, madeup_out))
    c_off, r_off = run(deps(tmp_path / "off", madeup_out).model_copy(update={"reader": reader}), madeup_out, "MU01", "250101")
    c_on, r_on = run(with_templates(deps(tmp_path / "on", madeup_out), reader), madeup_out, "MU01", "250101")
    assert r_on.status == r_off.status == "failed" and r_on.error == r_off.error == f"ReaderError: {RUNNER_GAVE_UP}"
    assert outcome(r_on) == outcome(r_off) and r_on.digest_line == r_off.digest_line
    assert c_on.read_step("template_after_failure") == {"service_failure": RUNNER_GAVE_UP, "read_by": "none", "template": None,
                                                        "reason": "no template fits the document"}
    assert step_files(c_on) == sorted([*step_files(c_off), AFTER_FAILURE_STEP])
    assert [error["step"] for error in audit(c_on)["errors"]] == [error["step"] for error in audit(c_off)["errors"]] == ["read_document"]
    assert [error["message"] for error in audit(c_on)["errors"]] == [error["message"] for error in audit(c_off)["errors"]]


def test_a_template_reading_that_leaves_out_lines_is_not_used_after_the_failure(tmp_path, madeup_out, monkeypatch):
    """MU04, whose template reading is cut to 5 of its 32 lines: 27 item codes of the order stand in the text and in no read line, so
    the reading is not whole. It is not used, the case fails as it did, and the step says why."""
    real = pipeline.read_with_template
    monkeypatch.setattr(pipeline, "read_with_template", lambda path, template: real(path, template).model_copy(
        update={"lines": real(path, template).lines[:5]}))
    c, r = run(with_templates(deps(tmp_path, madeup_out), gives_up(copilot_failure(tmp_path, madeup_out))), madeup_out, "MU04", "250104")
    assert (r.status, r.error) == ("failed", f"ReaderError: {RUNNER_GAVE_UP}") and not (c.root / "steps" / "02_read_document.json").exists()
    record = c.read_step("template_after_failure")
    assert (record["read_by"], record["template"], record["service_failure"]) == ("none", "table_de", RUNNER_GAVE_UP)
    assert record["reason"].startswith("27 item codes of the order stand in the document but in no line of the template reading: KM-0406, ")


def test_a_template_reader_that_raises_is_no_reading_after_the_failure_either(tmp_path, madeup_out, monkeypatch):
    def raises(path, template):
        raise ValueError("no row contains 'Pos', so the template does not fit this PDF")
    monkeypatch.setattr(pipeline, "read_with_template", raises)
    c, r = run(with_templates(deps(tmp_path, madeup_out), gives_up(copilot_failure(tmp_path, madeup_out))), madeup_out, "MU01", "250101")
    assert (r.status, r.error) == ("failed", f"ReaderError: {RUNNER_GAVE_UP}")
    assert c.read_step("template_after_failure") == {
        "service_failure": RUNNER_GAVE_UP, "read_by": "none", "template": "table_nl",
        "reason": "the template reader failed: ValueError: no row contains 'Pos', so the template does not fit this PDF"}


def test_the_templates_are_not_tried_while_the_service_reads(tmp_path, madeup_out, looked_for):
    """With the setting on and the AI service reading, nothing changes: no template is looked for, the service reads, and the records
    are those of a run without the setting but for the setting among the settings the audit records."""
    client = StandIn((whole(madeup_out, "MU01"), 900))
    looked_for.clear()                                           # the parser's own look, for the answer of the stand-in
    c, r = run(with_templates(deps(tmp_path, madeup_out), llm_reader(client)), madeup_out, "MU01", "250101")
    assert len(client.requests) == 1 and looked_for == [] and r.status == "closed"
    assert c.read_step("read_document")["reader"].startswith("llm:") and step_files(c) == STEP_FILES
    assert [call["kind"] for call in audit(c)["calls"]] == ["reader"] and audit(c)["settings"]["templates_after_service_failure"] is True


@pytest.mark.parametrize("words", ["MU01_conf.pdf: no usable answer in two attempts: lines: Field required",
                                   "MU01_conf.pdf: the LLM reader takes a PDF or a PNG image",
                                   "Copilot reads the text layer only: this document has no text layer"])
def test_a_failure_that_is_no_failure_of_the_service_is_not_followed_by_the_templates(tmp_path, madeup_out, looked_for, words):
    """The templates follow a document the AI service could not read, no other failure: a reader that fails because its answer was
    unusable twice, because it takes no such file, or because the document is a scan that Copilot does not read fails the case as it
    did, with no template looked for, though the setting is on."""
    def read(path, kind):
        raise ReaderError(words)
    c, r = run(with_templates(deps(tmp_path, madeup_out), read), madeup_out, "MU01", "250101")
    assert (r.status, r.error) == ("failed", f"ReaderError: {words}") and looked_for == []
    assert step_files(c) == ["01_po_versions.json", "08_result.json"] and [e["step"] for e in audit(c)["errors"]] == ["read_document"]


def test_a_failure_the_runner_carries_past_the_case_is_not_the_pipelines_to_answer(tmp_path, madeup_out, looked_for):
    """A CopilotError that the reader raises is the failure of the service itself, which the runner carries past the case so that a
    later pass reads it again (_carrying of aid/runner.py); the pipeline of a host that carries nothing fails the case with it, as it
    did, and looks for no template. The templates come in only where the runner gives the case up, with the ReaderError it makes."""
    failure = copilot_failure(tmp_path, madeup_out)

    def read(path, kind):
        raise failure
    c, r = run(with_templates(deps(tmp_path / "case", madeup_out), read), madeup_out, "MU01", "250101")
    assert (r.status, r.error) == ("failed", "CopilotError: Copilot refused: 500 no code") and looked_for == []
    assert step_files(c) == ["01_po_versions.json", "08_result.json"]


@pytest.mark.parametrize("case, po_number, kind, document", [("CART01", "250201", "cart", "CART01.html"), ("CART02", "250202", "cart", "CART02.png"),
                                                             ("MU05", "250105", "confirmation", "MU05_conf.pdf")])
def test_a_cart_a_file_that_is_no_pdf_and_a_scan_are_not_offered_to_the_templates_after_the_failure(tmp_path, madeup_out, looked_for, case,
                                                                                                    po_number, kind, document):
    """A cart page saved as HTML, a cart screenshot (no PDF) and a scan (a PDF without a text layer) fail as they fail without the
    setting, whatever it says: no template is looked for, and no step of the setting is written."""
    d = with_templates(deps(tmp_path, madeup_out), gives_up(copilot_failure(tmp_path, madeup_out)))
    if kind == "cart":
        d.store.from_export(madeup_out / f"{case}_export.csv", {})
    c, r = run(d, madeup_out, case, po_number, kind=kind, document=document)
    assert (r.status, r.error) == ("failed", f"ReaderError: {RUNNER_GAVE_UP}") and looked_for == []
    assert not (c.root / "steps" / AFTER_FAILURE_STEP).exists()


@pytest.mark.parametrize("name, po_number", [("s10_text_and_scan_MU04.pdf", "250104"), ("s07_head_text_MU01.pdf", "250101")])
def test_a_pdf_with_a_page_that_is_a_picture_is_not_offered_to_the_templates_after_the_failure(tmp_path, madeup_out, looked_for, name,
                                                                                                po_number):
    """The practice PDFs of P31 with a page that is a picture (a page of text and a scanned page; a head of text over the picture of the
    table): a template reads the text and leaves the picture out, and a line that stands on the picture would read as a line the
    confirmation leaves out, which no check of the text can tell. So the templates are not offered to such a PDF, though it has a text
    layer: the case fails as it did, and no step of the setting is written."""
    d = with_templates(deps(tmp_path, madeup_out), gives_up(copilot_failure(tmp_path, madeup_out)))
    c = open_upload_case(d.settings.cases_root, [REPO_ROOT / "aid" / "practice" / "scans" / name], po_number, "confirmation", d.clock())
    r = run_case(c, d)
    assert (r.status, r.error) == ("failed", f"ReaderError: {RUNNER_GAVE_UP}") and looked_for == []
    assert not (c.root / "steps" / AFTER_FAILURE_STEP).exists()


def test_a_pdf_whose_pages_cannot_be_judged_is_not_offered_to_the_templates_either(tmp_path, madeup_out, looked_for, monkeypatch):
    """If the look at the pages of the PDF itself fails, the document goes as it goes without the setting: the case fails with the
    reader's error, never with the error of the look, and no template is looked for."""
    from aid.readers import ocr_text

    def broken(path):
        raise RuntimeError("made-up: PDFium fails")
    monkeypatch.setattr(ocr_text, "picture_pages", broken)
    c, r = run(with_templates(deps(tmp_path, madeup_out), gives_up(copilot_failure(tmp_path, madeup_out))), madeup_out, "MU01", "250101")
    assert (r.status, r.error) == ("failed", f"ReaderError: {RUNNER_GAVE_UP}") and looked_for == []
    assert not (c.root / "steps" / AFTER_FAILURE_STEP).exists()


def test_the_templates_are_looked_for_once_when_template_first_looked_for_them_already(tmp_path, madeup_out, monkeypatch, looked_for):
    """With template_first on as well, the templates are offered before the service reads. None fits here, the service fails, and the
    setting does not offer them a second time: the same look would find the same: one look in all, the reason in the step of
    template_first, no step of this setting, and the case fails as it did."""
    monkeypatch.setattr(pipeline, "load_templates", lambda: [t for t in load_templates() if t.name != "table_nl"])
    d = with_templates(deps(tmp_path, madeup_out), gives_up(copilot_failure(tmp_path, madeup_out)), template_first=True)
    c, r = run(d, madeup_out, "MU01", "250101")
    assert (r.status, r.error) == ("failed", f"ReaderError: {RUNNER_GAVE_UP}") and len(looked_for) == 1
    assert c.read_step("template_first") == {"read_by": "service", "template": None, "reason": "no template fits the document"}
    assert not (c.root / "steps" / AFTER_FAILURE_STEP).exists()


def test_a_step_file_of_the_setting_that_an_earlier_attempt_left_is_removed(tmp_path, madeup_out):
    """MU01 read by its template after a failure writes step 02_template_after_failure. Run again (rerun) with the setting off and the
    service reading, that step file is gone, so that the records are those of a run without the setting."""
    d = with_templates(deps(tmp_path, madeup_out), gives_up(copilot_failure(tmp_path, madeup_out)))
    c, r = run(d, madeup_out, "MU01", "250101")
    assert r.status == "closed" and (c.root / "steps" / AFTER_FAILURE_STEP).exists()
    client = StandIn((whole(madeup_out, "MU01"), 900))
    again = run_case(c, with_settings(d, templates_after_service_failure=False).model_copy(update={"reader": llm_reader(client)}), rerun=True)
    assert len(client.requests) == 1 and again.status == "closed" and step_files(c) == STEP_FILES
    assert "templates_after_service_failure" not in audit(c)["settings"]


# --- reread_missing_lines: the lines a reading left out, asked once more (Task 12e of P31, row 4.2 of its table) ---
#
# MU04 as the service read it on 2 December: 5 of its 32 lines. With the setting on, a reading that still leaves out lines whose item codes
# stand on the document after the second reading of the whole document is followed by one request for those lines only, and what it gives is
# added to the reading before the case comes to the buyer. The services here answer in turn and call no model.

class AnswersInTurn:
    """A model client that answers its requests with the given (text, output tokens) pairs in turn, 9000 input tokens and the request ids r1, r2, ...,
    and calls no model; an answer that is an exception is raised. takes_images=False says that its route takes no pictures, as the Copilot client's does."""
    name = "in-turn"

    def __init__(self, *answers, takes_images: bool = True):
        self.answers, self.requests, self.takes_images = list(answers), [], takes_images

    def complete(self, req):
        self.requests.append(req)
        answer, tokens = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return LlmResponse(text=answer, model="in-turn-model", input_tokens=9000, output_tokens=tokens, seconds=1.0, request_id=f"r{len(self.requests)}")


def reread_answer(madeup_out, case: str, first: int = 0, last: int | None = None) -> str:
    """The template parser's reading of the made-up confirmation as the answer of a service, with its lines `first` up to `last` only."""
    doc = read_with_parser(madeup_out / f"{case}_conf.pdf", "confirmation")
    return doc.model_copy(update={"lines": doc.lines[first:last]}).model_dump_json()


def reread_reader(client):
    """The reader of a run over a client, as the runner builds it (llm_reader of aid/runner.py)."""
    return lambda path, kind: read_supplier_document(path, client, kind)


def reread_lines_reader(client):
    """The reader of lines of a run over a client, as the runner builds it (llm_lines_reader of aid/runner.py): read_missing_lines over the client."""
    return lambda path, kind, reading, codes: read_missing_lines(path, client, reading.text, codes, kind)


def reread_deps(d, client, **settings):
    """d reading through the client, with the reader of lines over the same client and reread_missing_lines on, or as `settings` say."""
    return d.model_copy(update={"settings": d.settings.model_copy(update={"reread_missing_lines": True} | settings), "reader": reread_reader(client),
                                "lines_reader": reread_lines_reader(client)})


def reread_outcome(r) -> tuple:
    """What a result says of its case: the status, the actions, the messages, the writes and the review items."""
    return (r.status, [(a.rule_id, a.route, a.finding_ids) for a in r.actions], [(m["rule_id"], m["template"]) for m in r.messages],
            [(e.rule_id, e.op.kind, e.status) for e in r.write_entries], [(i.finding_id, i.reason) for i in r.review_items])


def reread_steps(c, base) -> dict[str, bytes]:
    """The bytes of every step file of a case, by name, with the folder `base` that the run was made in written as ROOT, so that the steps of two runs in two folders compare.
    The folder is replaced as a step file writes it, which on Windows is with each backslash doubled, and then as it is."""
    forms = [form.encode() for form in dict.fromkeys((json.dumps(str(base))[1:-1], str(base)))]

    def rooted(data: bytes) -> bytes:
        for form in forms:
            data = data.replace(form, b"ROOT")
        return data
    return {path.name: rooted(path.read_bytes()) for path in sorted((c.root / "steps").iterdir())}


def reread_run(tmp_path, madeup_out, *answers, **settings):
    """MU04 run with the setting on (or as `settings` say) through a client that gives `answers` in turn; returns the client, the case and its result."""
    client = AnswersInTurn(*answers)
    c, r = run(reread_deps(deps(tmp_path, madeup_out), client, **settings), madeup_out, "MU04", "250104")
    return client, c, r


def reread_whole(tmp_path, madeup_out):
    """MU04 read as a whole the first time, the case as it is when nothing was left out: the outcome the lines that were added must give."""
    return run(deps(tmp_path / "whole", madeup_out).model_copy(update={"reader": reread_reader(AnswersInTurn((reread_answer(madeup_out, "MU04"), 16400)))}),
               madeup_out, "MU04", "250104")


def test_the_lines_a_reading_left_out_are_asked_once_and_added_before_the_case_comes_to_the_buyer(tmp_path, madeup_out):
    """The first reading and the second leave out the same 27 of the 32 lines of MU04. The service is then asked a third time, for the 27 codes only (the same instructions,
    PDF and schema, and the codes named in the user text), and gives them: the reading used is the first with the 27 lines added, the very reading a whole answer gives, so that
    the case goes on as one whose reading was whole: closed, with no rule I01. The step of the completeness and the audit record keep the request, its tokens and what came
    of it, and the audit's calls count all three."""
    first, last = reread_answer(madeup_out, "MU04", 0, 5), reread_answer(madeup_out, "MU04", 5)
    client, c, r = reread_run(tmp_path, madeup_out, (first, 3300), (first, 3310), (last, 14000))
    whole_c, whole = reread_whole(tmp_path, madeup_out)
    codes = [line.item_code.value for line in read_with_parser(madeup_out / "MU04_conf.pdf", "confirmation").lines[5:]]
    asked = client.requests[2]
    assert len(client.requests) == 3 and (asked.system, asked.pdf, asked.schema) == (client.requests[0].system, client.requests[0].pdf, client.requests[0].schema)
    assert [line for line in asked.user_text.splitlines() if line.startswith("- ")] == [f"- {code}" for code in codes] and len(codes) == 27
    assert asked == reading_request(madeup_out / "MU04_conf.pdf", codes=codes) and client.requests[0] == client.requests[1] == reading_request(madeup_out / "MU04_conf.pdf")
    assert r.status == "closed" and "I01" not in [a.rule_id for a in r.actions] and reread_outcome(r) == reread_outcome(whole)
    assert c.read_step("read_document") == whole_c.read_step("read_document") and len(c.read_step("read_document")["lines"]) == 32
    completeness = c.read_step("completeness")
    assert list(completeness) == ["used", "complete", "readings", "lines_asked"] and (completeness["used"], completeness["complete"]) == (1, True)
    assert completeness["lines_asked"] == {"codes": codes, "merged": True, "added": 27, "input_tokens": 9000, "output_tokens": 14000, "request_id": "r3"}
    record = audit(c)
    assert [(call["kind"], call["output_tokens"], call["request_id"]) for call in record["calls"]] == [("reader", 3300, "r1"), ("reader", 3310, "r2"), ("reader", 14000, "r3")]
    assert [step["name"] for step in record["steps"]][:3] == ["po_versions", "completeness", "read_document"] and record["settings"]["reread_missing_lines"] is True
    assert [step["payload"] for step in record["steps"] if step["name"] == "completeness"] == [completeness]


def test_the_lines_asked_for_are_those_the_reading_used_left_out(tmp_path, madeup_out):
    """The second reading leaves out fewer lines than the first (12 against 27), so it is the reading used, and it is the one the lines are added to: the request names the 12
    codes it left out, and the first reading's 27 are not asked."""
    client, c, r = reread_run(tmp_path, madeup_out, (reread_answer(madeup_out, "MU04", 0, 5), 3300), (reread_answer(madeup_out, "MU04", 0, 20), 9000),
                            (reread_answer(madeup_out, "MU04", 20), 5000))
    completeness = c.read_step("completeness")
    assert completeness["used"] == 2 and len(completeness["lines_asked"]["codes"]) == 12 and completeness["lines_asked"]["merged"] is True
    assert [line for line in client.requests[2].user_text.splitlines() if line.startswith("- ")] == [f"- {code}" for code in completeness["lines_asked"]["codes"]]
    assert completeness["lines_asked"]["codes"][0] == "KM-0421" and r.status == "closed" and c.read_step("read_document") == reread_whole(tmp_path, madeup_out)[0].read_step("read_document")


def test_the_lines_are_asked_for_also_when_the_second_reading_failed(tmp_path, madeup_out):
    """The second request is refused, so the first reading stays the one used, and the lines it left out are asked for all the same: the third request is the one for the lines."""
    refused = ReaderError("refused", LlmResponse(text="", model="in-turn-model", input_tokens=9000, output_tokens=0, seconds=1.0, request_id="r2"))
    client, c, r = reread_run(tmp_path, madeup_out, (reread_answer(madeup_out, "MU04", 0, 5), 3300), (refused, 0), (reread_answer(madeup_out, "MU04", 5), 14000))
    completeness = c.read_step("completeness")
    assert completeness["used"] == 1 and completeness["readings"][1]["error"].startswith("ReaderError") and completeness["lines_asked"]["merged"] is True
    assert len(client.requests) == 3 and r.status == "closed" and len(c.read_step("read_document")["lines"]) == 32


def test_lines_still_left_out_after_the_request_go_to_the_buyer_as_they_do_today(tmp_path, madeup_out):
    """The service gives 26 of the 27 lines (KM-0432 is not among them): a merged reading that still leaves a code out changes nothing. The reading used is the first reading as
    it was, with its 5 lines, and the case goes to the buyer by rule I01 with the count of lines that reading left out, as it does without the setting; no question is asked and
    nothing is prepared. The step keeps what the service gave, with why it was not used, and the request is in the audit's calls."""
    client, c, r = reread_run(tmp_path, madeup_out, (reread_answer(madeup_out, "MU04", 0, 5), 3300), (reread_answer(madeup_out, "MU04", 0, 5), 3310),
                            (reread_answer(madeup_out, "MU04", 5, 31), 13000))
    _, _, today = reread_run(tmp_path / "today", madeup_out, (reread_answer(madeup_out, "MU04", 0, 5), 3300), (reread_answer(madeup_out, "MU04", 0, 5), 3310),
                        reread_missing_lines=False)
    assert [(a.rule_id, a.route, a.reason) for a in r.actions] == [("I01", "REVIEW", pipeline.incomplete_reason(27))] and (r.status, r.messages, r.write_entries) == ("review", [], [])
    assert reread_outcome(r) == reread_outcome(today) and len(c.read_step("read_document")["lines"]) == 5
    completeness = c.read_step("completeness")
    asked = completeness["lines_asked"]
    assert completeness["complete"] is False and asked["merged"] is False and len(asked["codes"]) == 27 and "added" not in asked
    assert "KM-0432" in asked["refused"] and "still" in asked["refused"] and [line["item_code"]["value"] for line in asked["lines"]][-1] == "KM-0431" and len(asked["lines"]) == 26
    assert len(client.requests) == 3 and [call["request_id"] for call in audit(c)["calls"]] == ["r1", "r2", "r3"]


@pytest.mark.parametrize("extra, named", [(0, "KM-0401"), (None, "no item code")])
def test_an_answer_with_a_line_of_another_code_changes_nothing(tmp_path, madeup_out, extra, named):
    """The answer holds the 27 lines asked for and one line more: a line the reading holds already (KM-0401), or a line with no item code at all. A line that carries none of the
    codes asked for means the service did not do what it was asked, so nothing of the answer is used: the reading stays as it was and the case goes to the buyer by I01, with
    the count of the first reading."""
    doc = read_with_parser(madeup_out / "MU04_conf.pdf", "confirmation")
    more = doc.lines[extra] if extra is not None else doc.lines[0].model_copy(update={"item_code": DocValue(), "description": DocValue()})
    answer = doc.model_copy(update={"lines": [*doc.lines[5:], more.model_copy(update={"line_id": "99"})]}).model_dump_json()
    client, c, r = reread_run(tmp_path, madeup_out, (reread_answer(madeup_out, "MU04", 0, 5), 3300), (reread_answer(madeup_out, "MU04", 0, 5), 3310), (answer, 14000))
    assert [(a.rule_id, a.reason) for a in r.actions] == [("I01", pipeline.incomplete_reason(27))] and len(c.read_step("read_document")["lines"]) == 5
    asked = c.read_step("completeness")["lines_asked"]
    assert asked["merged"] is False and named in asked["refused"] and "none of the codes asked for" in asked["refused"] and len(asked["lines"]) == 28


def test_a_request_for_the_lines_that_fails_leaves_the_reading_and_the_case_to_the_buyer(tmp_path, madeup_out):
    """The third request is refused (a ReaderError of the client): nothing is added, the case goes to the buyer by I01 as when the lines are still left out, the step names the
    error and what the request cost, and the audit counts the call of the refused request."""
    refused = ReaderError("refused", LlmResponse(text="", model="in-turn-model", input_tokens=9000, output_tokens=0, seconds=1.0, request_id="r3"))
    client, c, r = reread_run(tmp_path, madeup_out, (reread_answer(madeup_out, "MU04", 0, 5), 3300), (reread_answer(madeup_out, "MU04", 0, 5), 3310), (refused, 0))
    codes = [line.item_code.value for line in read_with_parser(madeup_out / "MU04_conf.pdf", "confirmation").lines[5:]]
    assert [(a.rule_id, a.reason) for a in r.actions] == [("I01", pipeline.incomplete_reason(27))] and len(c.read_step("read_document")["lines"]) == 5
    assert c.read_step("completeness")["lines_asked"] == {"codes": codes, "merged": False, "error": "ReaderError: refused", "input_tokens": 9000, "output_tokens": 0,
                                                          "request_id": "r3"}
    assert [call["request_id"] for call in audit(c)["calls"]] == ["r1", "r2", "r3"]


def test_a_failure_of_the_service_that_is_no_reader_error_is_the_failure_of_the_case_as_at_the_second_reading(tmp_path, madeup_out):
    """Only a ReaderError (an answer that cannot be used) leaves the reading as it was. Any other failure of the request for the lines, a lapsed sign-in or a service that cannot
    be reached, is raised as it is at the second reading: the case fails with its text, and the runner, which carries such a failure past the run, leaves the case for a later pass."""
    client, c, r = reread_run(tmp_path, madeup_out, (reread_answer(madeup_out, "MU04", 0, 5), 3300), (reread_answer(madeup_out, "MU04", 0, 5), 3310),
                            (ConnectionError("no connection"), 0))
    assert r.status == "failed" and r.error == "ConnectionError: no connection" and not (c.root / "steps" / "02_completeness.json").exists()


def test_with_the_setting_off_nothing_is_asked_and_every_record_is_what_it_was(tmp_path, madeup_out):
    """The same readings with the setting off, though the run has a reader of lines: two requests, the third answer never asked for, and the case goes to the buyer by I01. Every
    step file is byte for byte the one of a run that has no reader of lines at all, the completeness step has the three keys it had, the audit record counts two calls and does not
    show the setting. With the setting on and no reader of lines in the run (the parser, a recorded reader) the case is the same. Only with the setting on and a reader of lines
    is the third request made."""
    answers = ((reread_answer(madeup_out, "MU04", 0, 5), 3300), (reread_answer(madeup_out, "MU04", 0, 5), 3310), (reread_answer(madeup_out, "MU04", 5), 14000))
    client, c, r = reread_run(tmp_path / "off", madeup_out, *answers, reread_missing_lines=False)
    assert len(client.requests) == 2 and len(client.answers) == 1 and [(a.rule_id, a.reason) for a in r.actions] == [("I01", pipeline.incomplete_reason(27))]
    assert list(c.read_step("completeness")) == ["used", "complete", "readings"] and "reread_missing_lines" not in audit(c)["settings"]
    assert [call["request_id"] for call in audit(c)["calls"]] == ["r1", "r2"]
    plain = AnswersInTurn(*answers[:2])
    today_c, today = run(deps(tmp_path / "today", madeup_out).model_copy(update={"reader": reread_reader(plain)}), madeup_out, "MU04", "250104")
    assert reread_steps(c, tmp_path / "off") == reread_steps(today_c, tmp_path / "today") and reread_outcome(r) == reread_outcome(today)
    client = AnswersInTurn(*answers)
    c, r = run(reread_deps(deps(tmp_path / "none", madeup_out), client).model_copy(update={"lines_reader": None}), madeup_out, "MU04", "250104")
    assert len(client.requests) == 2 and reread_steps(c, tmp_path / "none") == reread_steps(today_c, tmp_path / "today") and reread_outcome(r) == reread_outcome(today)
    client, c, r = reread_run(tmp_path / "on", madeup_out, *answers)
    assert len(client.requests) == 3 and r.status == "closed"


def test_the_lines_are_asked_for_only_when_the_second_reading_still_leaves_some_out(tmp_path, madeup_out):
    """With the setting on, a first reading that leaves nothing out is read once and writes no completeness step; a second reading that leaves nothing out is the reading used and
    the lines are not asked for; only a reading used that still leaves lines out is followed by the request for them."""
    client, c, r = reread_run(tmp_path / "whole", madeup_out, (reread_answer(madeup_out, "MU04"), 16400), (reread_answer(madeup_out, "MU04", 5), 1))
    assert len(client.requests) == 1 and r.status == "closed" and not (c.root / "steps" / "02_completeness.json").exists()
    client, c, r = reread_run(tmp_path / "second", madeup_out, (reread_answer(madeup_out, "MU04", 0, 5), 3300), (reread_answer(madeup_out, "MU04"), 16400),
                            (reread_answer(madeup_out, "MU04", 5), 1))
    assert len(client.requests) == 2 and r.status == "closed" and "lines_asked" not in c.read_step("completeness") and c.read_step("completeness")["used"] == 2
    client, c, r = reread_run(tmp_path / "left", madeup_out, (reread_answer(madeup_out, "MU04", 0, 5), 3300), (reread_answer(madeup_out, "MU04", 0, 5), 3310),
                            (reread_answer(madeup_out, "MU04", 5), 14000))
    assert len(client.requests) == 3 and r.status == "closed" and c.read_step("completeness")["lines_asked"]["merged"] is True


# --- the same, for a scan read through its searchable copy, and the prompt the audit names ---

@pytest.fixture(scope="session")
def reread_scan(tmp_path_factory, madeup_out):
    """The made-up scan MU05 and its searchable copy, made once per test session with the real engine (aid/readers/ocr_text.py), in one folder."""
    import shutil

    from aid.readers.ocr_text import searchable_copy
    folder = tmp_path_factory.mktemp("reread_scan")
    shutil.copy(madeup_out / "MU05_conf.pdf", folder / "MU05_conf.pdf")
    searchable_copy(folder / "MU05_conf.pdf", folder / "MU05_copy.pdf")
    return folder


def reread_scan_case(d, folder, now: datetime = NOW):
    """The case of the made-up scan MU05 as the intake opens one for a scan with scan_reading on: its searchable copy first, the original after it, and the record of the
    text recognition beside the copy. `folder` is the folder of the reread_scan fixture."""
    import shutil
    case = open_case(d.settings.cases_root, "confirmation", [folder / "MU05_copy.pdf", folder / "MU05_conf.pdf"], "250105", now)
    shutil.copy(folder / "MU05_copy.ocr.json", case.root / "input" / "MU05_copy.ocr.json")
    return case


def reread_scan_answer(first: int = 0, last: int | None = None) -> str:
    """The answer a perfect model gives for the scan MU05, with its lines `first` up to `last` only."""
    from aid.tests.helpers import answer_from_spec
    answer = json.loads(answer_from_spec("MU05"))
    answer["lines"] = answer["lines"][first:last]
    return json.dumps(answer)


def test_the_lines_a_scan_left_out_are_asked_through_its_pictures_and_proven_on_its_copy(tmp_path, madeup_out, reread_scan):
    """MU05 read through its copy leaves KM-0502 and KM-0503 out twice. The third request holds the original of the scan byte for byte, the instructions for a scan and the two
    codes, and what comes back is added to the reading and proven on the OCR lines of the copy as any value of a scan is: the reading is the one a whole answer gives, nothing is
    uncertain, and the case goes on as one whose reading was whole."""
    client = AnswersInTurn((reread_scan_answer(0, 1), 400), (reread_scan_answer(0, 1), 410), (reread_scan_answer(1), 800))
    d = reread_deps(deps(tmp_path, madeup_out), client)
    c = reread_scan_case(d, reread_scan)
    r = run_case(c, d)
    whole_client = AnswersInTurn((reread_scan_answer(), 900))
    whole_d = deps(tmp_path / "whole", madeup_out).model_copy(update={"reader": reread_reader(whole_client)})
    whole_c = reread_scan_case(whole_d, reread_scan)
    whole = run_case(whole_c, whole_d)
    asked = client.requests[2]
    assert len(client.requests) == 3 and asked.pdf == (reread_scan / "MU05_conf.pdf").read_bytes() and "This document is a scan" in asked.system
    assert [line for line in asked.user_text.splitlines() if line.startswith("- ")] == ["- KM-0502", "- KM-0503"]
    completeness = c.read_step("completeness")
    assert completeness["lines_asked"] == {"codes": ["KM-0502", "KM-0503"], "merged": True, "added": 2, "input_tokens": 9000, "output_tokens": 800, "request_id": "r3"}
    assert "I01" not in [a.rule_id for a in r.actions] and reread_outcome(r) == reread_outcome(whole)
    assert c.read_step("read_document") == whole_c.read_step("read_document") and len(c.read_step("read_document")["lines"]) == 3
    assert not [name for line in c.read_step("read_document")["lines"] for name, value in line.items() if isinstance(value, dict) and value.get("uncertain")]


def test_the_audit_names_the_hash_of_the_prompt_a_copy_was_read_with_whichever_route_read_it(tmp_path, madeup_out, reread_scan):
    """A searchable copy is read through its pictures, with the instructions for a scan, by a route that takes pictures, and through its text, with the instructions of a PDF with
    text, by a route that takes none (the Copilot client): the audit's record of the reader's model names the hash of the prompt the request carried, not that of the request a
    route with pictures would have sent. Both routes are read here: a client with the attribute takes_images False, and the Copilot client over the fake sign-in and session. A
    PDF with text keeps the hash it had."""
    import hashlib

    from aid.connections.microsoft import MicrosoftAccount
    from aid.connections.secrets import SecretStore
    from aid.readers.copilot_client import CopilotClient
    from aid.tests.fakes import CLIENT_ID, TENANT_ID, USERNAME, FakeApp, copilot_session

    def sha(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def named(case) -> list[dict]:
        return audit(case)["model"]
    copy = reread_scan / "MU05_copy.pdf"
    plain, for_a_scan = reading_request(madeup_out / "MU01_conf.pdf").system, reading_request(copy).system
    assert plain != for_a_scan and "This document is a scan" in for_a_scan and "This document is a scan" not in plain
    d = deps(tmp_path / "pictures", madeup_out).model_copy(update={"reader": reread_reader(AnswersInTurn((reread_scan_answer(), 900)))})
    c = reread_scan_case(d, reread_scan)
    run_case(c, d)
    assert named(c) == [{"role": "reader", "name": "in-turn-model", "prompt_version": "v2", "system_prompt_sha256": sha(for_a_scan)}]
    d = deps(tmp_path / "no-pictures", madeup_out).model_copy(update={"reader": reread_reader(AnswersInTurn((reread_scan_answer(), 900), takes_images=False))})
    c = reread_scan_case(d, reread_scan)
    run_case(c, d)
    assert named(c) == [{"role": "reader", "name": "in-turn-model", "prompt_version": "v2", "system_prompt_sha256": sha(plain)}]
    account = MicrosoftAccount(TENANT_ID, CLIENT_ID, SecretStore(tmp_path / "secrets"), app=FakeApp(accounts=[USERNAME]))
    session = copilot_session(reread_scan_answer())
    d = deps(tmp_path / "copilot", madeup_out).model_copy(update={"reader": reread_reader(CopilotClient(account, session=session, sleep=lambda seconds: None))})
    c = reread_scan_case(d, reread_scan)
    r = run_case(c, d)
    assert r.status != "failed" and len(session.calls) == 2
    assert named(c) == [{"role": "reader", "name": "microsoft-365-copilot", "prompt_version": "v2", "system_prompt_sha256": sha(plain)}]
    d = deps(tmp_path / "text", madeup_out).model_copy(update={"reader": reread_reader(AnswersInTurn((reread_answer(madeup_out, "MU01"), 900)))})
    c, _ = run(d, madeup_out, "MU01", "250101")
    assert named(c)[0]["system_prompt_sha256"] == sha(plain)


# --- P31, Task 14: a price proven by its line total, and a transport charge (the setting proven_by_amounts; the reviewer's sweep of 7 December 2026) ---

AMOUNTS_DIR = REPO_ROOT / "aid" / "practice" / "amounts"
AMOUNTS_STEP_FILES = sorted([*STEP_FILES, "05_amounts.json"])
AMOUNTS_AUDIT_STEPS = [*AUDIT_STEPS[:4], "amounts", *AUDIT_STEPS[4:]]


def amounts_deps(tmp_path, madeup_out, case, on: bool = True, **settings):
    """The dependencies of a run on the practice confirmation `case` of aid/practice/amounts, read by the LLM reader as a perfect reader
    reads it (PerfectReader), against its own practice order, which the store holds; proven_by_amounts on unless `on` is False."""
    from aid.tests.test_proven_amounts import PerfectReader

    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update={"proven_by_amounts": on, **settings}))
    d.store.add(AMOUNTS_DIR / f"po_{case.po_number}.pdf")
    return d.model_copy(update={"reader": lambda path, kind: read_supplier_document(path, PerfectReader(case, extract_lines(path)), kind)})


def amounts_run(tmp_path, madeup_out, name: str, on: bool = True, **settings):
    """The practice confirmation `name` run as a case against its own practice order: the dependencies, the case and its result."""
    from aid.practice.make import AMOUNTS_CASES

    practice = next(case for case in AMOUNTS_CASES if case.name == name)
    d = amounts_deps(tmp_path, madeup_out, practice, on, **settings)
    c = open_upload_case(d.settings.cases_root, [AMOUNTS_DIR / f"{name}.pdf"], practice.po_number, "confirmation", NOW)
    return d, c, run_case(c, d)


def test_a_line_total_that_is_the_order_price_times_the_quantity_is_a_match_with_proven_by_amounts_on(tmp_path, madeup_out):
    """a01 of the practice set: two lines print a total and no price, 6 pieces at 27,90 and 500 pieces at 4,50 per 100, each total that
    sum to the cent and standing on the line's own row. The comparison, run as it is on the document the step gives, finds both prices
    the same: no difference, no item, the case closes as any case that agrees. Step 02 holds the reading as it was read, with no price;
    step 05_amounts holds each total as it was looked at, and the audit record has it between the match and the comparison, with the
    settings that show proven_by_amounts."""
    d, c, r = amounts_run(tmp_path, madeup_out, "a01_total_equals")
    assert (r.status, r.error, r.review_items) == ("closed", None, []) and r.findings.flags == [] and r.findings.uncompared == []
    assert [(m.po_line_ids, m.doc_line_ids, m.value) for m in r.findings.matches if m.field == "price"] == [
        (["1"], ["1"], "27.90"), (["2"], ["2"], "4.50")]
    assert [(a.rule_id, a.route) for a in r.actions] == [("R01", "AUTO")] and [e.op.kind for e in r.write_entries] == ["attach_document", "set_status"]
    step = c.read_step("amounts")
    assert step["version"] == 1 and step["charges"] == []
    assert [(t["line_id"], t["po_line_id"], t["quantity"], t["price"], t["basis"], t["expected"], t["printed"], t["given"], t["text"], t["why"])
            for t in step["totals"]] == [("1", "1", "6", "27.90", "1", "167.40", ["167,40"], True, "167,40", None),
                                         ("2", "2", "500", "4.50", "100", "22.50", ["22,50"], True, "22,50", None)]
    assert [(t["source"]["page"], t["source"]["line"]) for t in step["totals"]] == [(1, 8), (1, 9)]
    assert [one["unit_price"]["value"] for one in c.read_step("read_document")["lines"]] == [None, None]
    assert step_names(c) == AMOUNTS_STEP_FILES and [one["name"] for one in audit(c)["steps"]] == AMOUNTS_AUDIT_STEPS
    recorded = audit(c)
    assert recorded["steps"][4]["payload"] == step and "amounts" in recorded["timings"] and recorded["settings"]["proven_by_amounts"] is True


def test_the_same_confirmation_goes_to_the_buyer_for_each_total_with_the_setting_off(tmp_path, madeup_out):
    """With proven_by_amounts off, as it is by default, a01 is what it was: each line that prints a total and no price is "total only" and
    an item of the buyer, whose values are none. There is no step 05_amounts, the audit record has none, and its settings do not name
    proven_by_amounts."""
    d, c, r = amounts_run(tmp_path, madeup_out, "a01_total_equals", on=False)
    assert r.status == "review" and r.findings.flags == [] and [(u.field, u.po_line_ids, u.reason) for u in r.findings.uncompared] == [
        ("price", ["1"], "total only"), ("price", ["2"], "total only")]
    assert [(i.finding_id, i.reason, i.po_value, i.doc_value) for i in r.review_items] == [("U1", "total only", None, None),
                                                                                           ("U2", "total only", None, None)]
    assert step_names(c) == sorted(STEP_FILES) and [one["name"] for one in audit(c)["steps"]] == AUDIT_STEPS
    assert "proven_by_amounts" not in audit(c)["settings"] and "amounts" not in audit(c)["timings"]


def test_a_total_one_cent_off_is_never_made_the_same_and_the_buyer_sees_it_beside_the_sum(tmp_path, madeup_out):
    """a02: the total of line 1 is 167,41 where 6 pieces at 27,90 make 167,40. The step gives that line no price, so the comparison, run
    as it is, leaves it "total only", and the case goes to the buyer; line 2, whose total is right, is a match. The review item shows
    the sum and the amount printed (6 x 27.90 = 167.40 against 167,41) with the row it stands on, and the review page shows them in the
    row of the item without a line of page code for them. The step's record says why in words."""
    from aid.review.app import load_case_view

    d, c, r = amounts_run(tmp_path, madeup_out, "a02_one_cent_off")
    assert [(u.field, u.po_line_ids, u.reason) for u in r.findings.uncompared] == [("price", ["1"], "total only")] and r.findings.flags == []
    assert [(m.po_line_ids, m.value) for m in r.findings.matches if m.field == "price"] == [(["2"], "12.50")]
    assert r.status == "review" and [(i.finding_id, i.field, i.reason) for i in r.review_items] == [("U1", "price", "total only")]
    [item] = r.review_items
    assert (item.po_value.text, item.doc_value.text) == ("6 x 27.90 = 167.40", "167,41")
    assert item.doc_value.source == SourceRef(page=1, line=8, text="1 KM-3122 Terugslagklep DN20 6 st 167,41 16-11-2026")
    [first, second] = c.read_step("amounts")["totals"]
    assert (first["given"], first["printed"], first["expected"], first["text"]) == (False, ["167,41"], "167.40", None)
    assert first["why"] == "the amount printed on the row of the line, 167,41, is not 6 x 27.90 = 167.40" and second["given"] is True
    view = load_case_view(c, d.store)
    [row] = [one for one in (*view.flags, *view.uncompared) if one.field == "price"]
    assert (row.po_value, row.doc_value, row.doc_source) == ("6 x 27.90 = 167.40", "167,41", "p1 r8: 1 KM-3122 Terugslagklep DN20 6 st 167,41 16-11-2026")
    from aid.review.page import page_rows
    assert page_rows([row], "nl")[0][:5] == [row.item_id, "Prijs", "1", "6 x 27.90 = 167.40", "167,41"], page_rows([row], "nl")
    assert page_rows([row], "en")[0][:5] == [row.item_id, "Price", "1", "6 x 27.90 = 167.40", "167,41"], page_rows([row], "en")
    off = run_case(open_upload_case(d.settings.cases_root, [AMOUNTS_DIR / "a02_one_cent_off.pdf"], c.po_number, "confirmation", LATER),
                   with_settings(d, proven_by_amounts=False))
    assert [(u.po_line_ids, u.reason) for u in off.findings.uncompared] == [(["1"], "total only"), (["2"], "total only")]
    assert off.findings.uncompared[0] == r.findings.uncompared[0]     # the line the step left is what it was, to the letter
    assert [(i.po_value, i.doc_value) for i in off.review_items] == [(None, None)] * 2


def test_a_total_on_a_scan_is_proven_when_text_recognition_read_its_row(tmp_path, madeup_out, replayed_ocr):
    """a03 is a scan of a confirmation with totals that are right. With scan_reading on the aid reads it through its searchable copy,
    every value proven on a row read at 0.90 or more (Task 5), and with proven_by_amounts on each total is proven on the row of its
    line, whose page and line number are those of the copy: both prices are the same and the case closes. With proven_by_amounts off
    the same reading leaves "total only"."""
    from aid.practice.make import AMOUNTS_CASES
    from aid.readers.ocr_text import searchable_copy
    from aid.tests.test_proven_amounts import PerfectReader

    case = next(case for case in AMOUNTS_CASES if case.name == "a03_scan")
    copy = tmp_path / "work" / "a03_scan.searchable.pdf"
    copy.parent.mkdir()
    searchable_copy(AMOUNTS_DIR / "a03_scan.pdf", copy)
    reader = lambda path, kind: read_supplier_document(path, PerfectReader(case, extract_lines(path)), kind)
    results = {}
    for on in (True, False):
        d = amounts_deps(tmp_path / str(on), madeup_out, case, on, scan_reading=True).model_copy(update={"reader": reader})
        c = open_case(d.settings.cases_root, "confirmation", [copy, AMOUNTS_DIR / "a03_scan.pdf"], case.po_number, NOW)
        results[on] = (c, run_case(c, d))
    c, r = results[True]
    assert (r.status, r.error, r.review_items, r.findings.flags, r.findings.uncompared) == ("closed", None, [], [], [])
    assert [(m.po_line_ids, m.value) for m in r.findings.matches if m.field == "price"] == [(["1"], "84.20"), (["2"], "3.15")]
    totals = c.read_step("amounts")["totals"]
    assert [(t["line_id"], t["given"], t["text"], t["expected"]) for t in totals] == [("1", True, "421,00", "421.00"), ("2", True, "25,20", "25.20")]
    assert all(t["source"]["text"].startswith(f"{t['line_id']} KM-312") for t in totals)
    c, r = results[False]
    assert [(u.po_line_ids, u.reason) for u in r.findings.uncompared] == [(["1"], "total only"), (["2"], "total only")] and r.status == "review"


def test_a_total_that_stands_on_a_row_of_its_own_is_not_the_total_of_the_line(tmp_path, madeup_out):
    """a04 prints the total of its line, 73,20, on a row of its own under the line. No value of the line cites that row, so the
    comparison does not call the line "total only" but finds no price on the document, a difference as today: the step looks at nothing,
    writes no step file, and the case goes to the buyer for it."""
    d, c, r = amounts_run(tmp_path, madeup_out, "a04_total_below")
    assert [(f.field, f.po_line_ids, f.detail) for f in r.findings.flags] == [("price", ["1"], "missing on the document")] and r.findings.uncompared == []
    assert [(a.rule_id, a.reason) for a in r.actions] == [("R05", "no price on the document")] and r.status == "review"
    assert step_names(c) == sorted(STEP_FILES) and [one["name"] for one in audit(c)["steps"]] == AUDIT_STEPS


def test_a_made_up_confirmation_with_line_totals_only_is_a_match_with_the_setting_on(tmp_path, madeup_out):
    """MU06 of the made-up set prints a line total on each of its three lines and no price, each the order's price times the quantity.
    Today the three prices are "total only" and the case goes to the buyer; with proven_by_amounts on they are the same and the case
    closes, with nothing else changed."""
    off = deps(tmp_path / "off", madeup_out).model_copy(update={"reader": recorded_reader})
    c, r = run(off, madeup_out, "MU06", "250106")
    assert r.status == "review" and [(u.po_line_ids, u.reason) for u in r.findings.uncompared] == [(["1"], "total only"), (["2"], "total only"), (["3"], "total only")]
    on = with_settings(deps(tmp_path / "on", madeup_out), proven_by_amounts=True).model_copy(update={"reader": recorded_reader})
    c, r = run(on, madeup_out, "MU06", "250106")
    assert (r.status, r.review_items, r.findings.flags, r.findings.uncompared) == ("closed", [], [], [])
    assert [(m.po_line_ids, m.value) for m in r.findings.matches if m.field == "price"] == [(["1"], "64.00"), (["2"], "38.75"), (["3"], "6.20")]
    assert [(t["line_id"], t["given"], t["printed"]) for t in c.read_step("amounts")["totals"]] == [
        ("1", True, ["192,00"]), ("2", True, ["77,50"]), ("3", True, ["74,40"])]


def test_a_transport_charge_of_an_order_line_of_one_is_compared_as_any_price_with_proven_by_amounts_on(tmp_path, madeup_out):
    """t01: the order has a free-text line for transport, "Transportkosten" at 45,00 for 1 piece (item code INK), and the confirmation
    prints the charge as a row of its own, its words and 45,00, with no quantity and no unit. The frozen matching pairs the two by their
    description; the step gives the charge the quantity 1 and the unit of the order line, and the comparison finds its price, quantity,
    unit and day the same: the case closes. Without the step the charge is a quantity and a unit missing on the document, which the aid
    asks the supplier, and its price is "unknown unit conversion"."""
    d, c, r = amounts_run(tmp_path, madeup_out, "t01_transport_of_one")
    assert (r.status, r.error, r.review_items, r.findings.flags, r.findings.uncompared) == ("closed", None, [], [], [])
    assert [(m.po_line_ids, m.value) for m in r.findings.matches if m.field == "price"] == [(["1"], "12.50"), (["2"], "45.00")]
    assert [(pair["po_line_ids"], pair["doc_line_ids"], pair["basis"]) for pair in c.read_step("match")["pairs"]] == [
        (["1"], ["1"], "code"), (["2"], ["90"], "description")]
    assert c.read_step("amounts") == {"version": 1, "totals": [], "charges": [
        {"line_id": "90", "po_line_id": "2", "item_code": "INK", "quantity": "1", "unit": "pc", "given": True, "why": None}]}
    assert step_names(c) == AMOUNTS_STEP_FILES and [one["name"] for one in audit(c)["steps"]] == AMOUNTS_AUDIT_STEPS
    d, c, r = amounts_run(tmp_path / "off", madeup_out, "t01_transport_of_one", on=False)
    assert [(f.field, f.po_line_ids, f.detail) for f in r.findings.flags] == [("quantity", ["2"], "missing on the document"), ("unit", ["2"], "missing on the document")]
    assert [(u.field, u.reason) for u in r.findings.uncompared] == [("price", "unknown unit conversion")]
    assert [(a.rule_id, a.route) for a in r.actions] == [("R06", "ASK"), ("R09", "REVIEW")]


def test_a_transport_charge_of_an_order_line_of_two_goes_to_the_buyer_as_it_did(tmp_path, madeup_out):
    """t02: the order's free-text line is of 2 pieces at 22,50, and the charge prints 45,00 and no quantity: the step does not guess that
    it is for both. The record says so, and the findings are those of the setting off, to the letter."""
    d, c, r = amounts_run(tmp_path, madeup_out, "t02_transport_of_two")
    assert [(f.field, f.po_line_ids, f.detail) for f in r.findings.flags] == [("quantity", ["2"], "missing on the document"), ("unit", ["2"], "missing on the document")]
    assert [(u.field, u.reason) for u in r.findings.uncompared] == [("price", "unknown unit conversion")] and r.status == "review"
    [charge] = c.read_step("amounts")["charges"]
    assert (charge["line_id"], charge["po_line_id"], charge["given"], charge["quantity"], charge["unit"]) == ("90", "2", False, None, None)
    assert "quantity of 2" in charge["why"]
    again = run_case(open_upload_case(d.settings.cases_root, [AMOUNTS_DIR / "t02_transport_of_two.pdf"], c.po_number, "confirmation", LATER),
                     with_settings(d, proven_by_amounts=False))
    assert again.findings == r.findings and step_names(c) == AMOUNTS_STEP_FILES


def test_a_transport_charge_at_another_price_is_a_difference_with_both_prices(tmp_path, madeup_out):
    """t03: 52,00 against the order's 45,00 for 1 piece: given its quantity and its unit the charge is compared as any price, and the
    difference is a flag with both prices, which the rules send to the buyer as any price above the threshold. The step accepted nothing."""
    d, c, r = amounts_run(tmp_path, madeup_out, "t03_transport_price_differs")
    [flag] = r.findings.flags
    assert (flag.field, flag.po_line_ids, flag.doc_line_ids, flag.detail, flag.po_value.value, flag.doc_value.value) == (
        "price", ["2"], ["90"], "different", "45.00", "52.00")
    assert flag.doc_value.source.text == "90 Transportkosten 52,00 16-11-2026" and r.findings.uncompared == []
    assert [(a.rule_id, a.route, a.reason) for a in r.actions if a.rule_id != "R01"] == [("R05", "REVIEW", "price above threshold")]
    assert r.status == "review" and [m.field for m in r.findings.matches if m.po_line_ids == ["2"]] == ["quantity", "unit", "delivery_date", "line_presence"]


def test_a_step_file_of_an_earlier_attempt_is_removed_when_a_run_looks_at_nothing(tmp_path, madeup_out):
    """The case of a01 is run again with the setting off: the step file 05_amounts of the first run is gone, so that the case folder and
    the audit record say the same."""
    d, c, r = amounts_run(tmp_path, madeup_out, "a01_total_equals")
    assert "05_amounts.json" in step_names(c) and r.status == "closed"
    again = run_case(c, with_settings(d, proven_by_amounts=False), rerun=True)
    assert again.status == "review" and step_names(c) == sorted(STEP_FILES) and [one["name"] for one in audit(c)["steps"]] == AUDIT_STEPS


def test_a_cart_and_a_case_without_a_selected_version_are_never_looked_at(tmp_path, madeup_out):
    """proven_by_amounts concerns confirmations with an order: the case of a cart, and one whose order the store does not hold, are run
    as they are with the setting on, and write no step 05_amounts."""
    d = with_settings(deps(tmp_path, madeup_out), proven_by_amounts=True)
    c, r = run(d, madeup_out, "CART01", "250421", kind="cart", document="CART01.html")
    assert "05_amounts.json" not in step_names(c) and r.error is None
    c = open_upload_case(d.settings.cases_root, [AMOUNTS_DIR / "a01_total_equals.pdf"], "259999", "confirmation", NOW)
    r = run_case(c, d)
    assert r.findings is None and "05_amounts.json" not in step_names(c) and [one["name"] for one in audit(c)["steps"]] == AUDIT_STEPS


def test_with_proven_by_amounts_on_the_made_up_set_is_what_it_was_but_for_the_confirmation_with_line_totals_only(tmp_path, madeup_out):
    """Every confirmation of the made-up set, read as the recorded answers read it, is run with the setting off and with it on: the status,
    the findings and the reasons of the review items are the same for all of them but MU06, the one that prints line totals and no price.
    The step looks at no line the comparison would not call "total only", and at no charge: the made-up set has none."""
    from aid.madeup.generate import load_specs

    differing = []
    for spec in (one for one in load_specs(REPO_ROOT / "aid" / "madeup" / "spec") if one.confirmation):
        seen = {}
        for on in (False, True):
            d = with_settings(deps(tmp_path / f"{spec.case_id}{on}", madeup_out), proven_by_amounts=on).model_copy(update={"reader": recorded_reader})
            c, r = run(d, madeup_out, spec.case_id, spec.po.po_number)
            seen[on] = (r.status, r.findings, [item.reason for item in r.review_items], [action.reason for action in r.actions])
        if seen[False] != seen[True]:
            differing.append(spec.case_id)
    assert differing == ["MU06"]

# --- Task 14 beside the pairing of lines in the supplier's own words (aid/own_words.py) and the pack size (Task 6b) ---

def own_amounts_run(tmp_path, madeup_out, case, decider=None, **settings):
    """The confirmation of the AmountsCase `case`, made in the test as aid/practice/make.py makes the practice ones, run as a case against its own order,
    which the store holds, read by a perfect reader of it, with the settings as given on top of the test's own (the deciders stay those of deps() unless
    one is given): the dependencies, the case and its result."""
    from aid.practice.make import _amounts_confirmation_pdf, _amounts_po_pdf
    from aid.tests.test_proven_amounts import PerfectReader

    folder = tmp_path / "files"
    folder.mkdir(parents=True)
    confirmation, order = folder / f"{case.name}.pdf", folder / f"po_{case.po_number}.pdf"
    confirmation.write_bytes(_amounts_confirmation_pdf(case))
    order.write_bytes(_amounts_po_pdf(case))
    d = deps(tmp_path, madeup_out, settings=SETTINGS.model_copy(update=settings))
    d.store.add(order)
    d = d.model_copy(update={"reader": lambda path, kind: read_supplier_document(path, PerfectReader(case, extract_lines(path)), kind)})
    if decider is not None:
        d = d.model_copy(update={"decider": decider})
    c = open_upload_case(d.settings.cases_root, [confirmation], case.po_number, "confirmation", NOW)
    return d, c, run_case(c, d)


def test_a_transport_charge_that_the_decider_paired_in_its_own_words_is_given_its_quantity_and_unit(tmp_path, madeup_out):
    """The order's free-text line is "Transportkosten" (item code INK, 1 piece at 45,00; the order line itself must name transport, so that a free-text
    line "Diversen" is left alone, as the second reading of P31 has it) and the supplier prints its freight as "Vracht en verpakking" at 45,00,
    with no quantity and no unit. The words are not alike, so the frozen matching leaves the two unpaired, and the pairing in the supplier's own words
    (pair_own_words of aid/own_words.py, which asks the decider) pairs them: a pair of basis "model". The step of proven_by_amounts reads that pair as it
    reads any matched pair, whatever its basis: the charge is given the quantity 1 and the unit of its order line, its price is compared, and the case
    closes. With the setting off the same pair is a quantity and a unit missing on the document, as before; and the decider that pairs nothing leaves the
    charge unpaired, which the step does not pair either."""
    from aid.practice.make import DAY, AmountsCase, Ordered, Shown

    case = AmountsCase("o01_freight_in_its_own_words", "253127", "S57",
                       (Ordered("1", "KM-3130", "Koppeling 3/8", "10", "12.50"), Ordered("2", "INK", "Transportkosten", "1", "45.00")),
                       (Shown("1", "KM-3130", "Koppeling 3/8", "10", "st", "12,50", "", DAY), Shown("90", "", "Vracht en verpakking", "", "", "45,00", "", DAY)),
                       (("no", "", "10", "pc", "12.50"), ("no", "", "1", "pc", "45.00")))
    d, c, r = own_amounts_run(tmp_path / "on", madeup_out, case, FakeDecider("2", 0.95), proven_by_amounts=True)
    assert [(pair["po_line_ids"], pair["doc_line_ids"], pair["basis"]) for pair in c.read_step("match")["pairs"]] == [(["1"], ["1"], "code"), (["2"], ["90"], "model")]
    assert c.read_step("amounts") == {"version": 1, "totals": [], "charges": [
        {"line_id": "90", "po_line_id": "2", "item_code": "INK", "quantity": "1", "unit": "pc", "given": True, "why": None}]}
    assert (r.status, r.error, r.review_items, r.findings.flags, r.findings.uncompared) == ("closed", None, [], [], [])
    assert [(m.po_line_ids, m.value) for m in r.findings.matches if m.field == "price"] == [(["1"], "12.50"), (["2"], "45.00")]
    d, c, r = own_amounts_run(tmp_path / "off", madeup_out, case, FakeDecider("2", 0.95))
    assert [pair["basis"] for pair in c.read_step("match")["pairs"]] == ["code", "model"] and "05_amounts.json" not in step_names(c)
    assert [(f.field, f.po_line_ids, f.detail) for f in r.findings.flags] == [("quantity", ["2"], "missing on the document"), ("unit", ["2"], "missing on the document")]
    d, c, r = own_amounts_run(tmp_path / "none", madeup_out, case, FakeDecider(None, 0.0), proven_by_amounts=True)
    assert [pair["po_line_ids"] for pair in c.read_step("match")["pairs"]] == [["1"]] and "05_amounts.json" not in step_names(c)
    assert (r.status, [(a.rule_id, a.route) for a in r.actions], [(f.field, f.po_line_ids, f.doc_line_ids, f.detail) for f in r.findings.flags]) == (
        "waiting", [("R07", "ASK")], [("line_presence", ["2"], [], "missing line"), ("line_presence", [], ["90"], "extra line")])


def test_a_total_in_boxes_is_proven_after_the_pack_size_converted_the_line_and_the_two_steps_stand_in_order(tmp_path, madeup_out):
    """A line in boxes that prints a total and no price (4 boxes, 25 pieces to a box in its description, 200,00) against an order of 100 pieces at
    2,00, and a transport charge of the kind of t01. With both settings on the step of the pack size converts the line first, and the step of the
    amounts reads what it gives: 100 pieces times 2.00 is the printed total, so the line is given its price and the charge its quantity and unit, and
    the case closes. Step 02 holds the reading as it was read, and both step files stand, 05_pack_size.json and 05_amounts.json, with the steps
    pack_size, amounts and compare in that order in the audit. With proven_by_amounts alone the unit of the line is not the order's, so its price stays a
    total only; with pack_size_conversion alone the line is converted but still has no price, and the charge has no quantity and no unit."""
    from aid.practice.make import DAY, AmountsCase, Ordered, Shown

    case = AmountsCase("o02_total_in_boxes", "253128", "S58",
                       (Ordered("1", "KM-3131", "Moer M8", "100", "2.00"), Ordered("2", "INK", "Transportkosten", "1", "45.00")),
                       (Shown("1", "KM-3131", "Moer M8, doos à 25 st", "4", "doos", "", "200,00", DAY), Shown("90", "", "Transportkosten", "", "", "45,00", "", DAY)),
                       (("no", "", "100", "pc", "2.00"), ("no", "", "1", "pc", "45.00")))
    d, c, r = own_amounts_run(tmp_path / "both", madeup_out, case, proven_by_amounts=True, pack_size_conversion=True)
    assert (r.status, r.error, r.review_items, r.findings.flags, r.findings.uncompared) == ("closed", None, [], [], [])
    assert [(m.po_line_ids, m.value) for m in r.findings.matches if m.field == "price"] == [(["1"], "2.00"), (["2"], "45.00")]
    assert [(one["quantity"]["value"], one["unit"]["value"], one["unit_price"]["value"]) for one in c.read_step("read_document")["lines"]] == [
        ("4", "doos", None), (None, None, "45.00")]
    assert [(item["line_id"], item["converted"]["quantity"]["value"], item["converted"]["unit"]["value"]) for item in c.read_step("pack_size")["converted"]] == [
        ("1", "100", "pc")]
    assert [(t["line_id"], t["quantity"], t["given"], t["text"]) for t in c.read_step("amounts")["totals"]] == [("1", "100", True, "200,00")]
    assert [(charge["line_id"], charge["given"]) for charge in c.read_step("amounts")["charges"]] == [("90", True)]
    assert step_names(c) == sorted([*STEP_FILES, "05_pack_size.json", "05_amounts.json"])
    names = [one["name"] for one in audit(c)["steps"]]
    assert names[names.index("match"):names.index("route")] == ["match", "pack_size", "amounts", "compare"]
    d, c, r = own_amounts_run(tmp_path / "amounts", madeup_out, case, proven_by_amounts=True)
    assert r.status == "review" and "05_pack_size.json" not in step_names(c) and "05_amounts.json" in step_names(c)
    assert [(t["line_id"], t["given"], t["why"]) for t in c.read_step("amounts")["totals"]] == [("1", False, "the unit of the line, doos, is not the order's, pc")]
    assert [(u.field, u.po_line_ids, u.reason) for u in r.findings.uncompared] == [("price", ["1"], "total only"), ("quantity", ["1"], "unknown unit conversion")]
    d, c, r = own_amounts_run(tmp_path / "pack", madeup_out, case, pack_size_conversion=True)
    assert r.status == "review" and "05_pack_size.json" in step_names(c) and "05_amounts.json" not in step_names(c)
    assert [(f.field, f.po_line_ids, f.detail) for f in r.findings.flags] == [("quantity", ["2"], "missing on the document"), ("unit", ["2"], "missing on the document")]
    assert [(u.field, u.po_line_ids, u.reason) for u in r.findings.uncompared] == [("price", ["1"], "total only"), ("price", ["2"], "unknown unit conversion")]
