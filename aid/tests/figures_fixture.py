"""Made-up files for the tests of the figures (aid/review/history.py, activity.py, supplier_figures.py, habits.py and excel_file.py):
orders in a PO store, case folders as the pipeline and the review page leave them (case.json, the result of step 08, step 01 with the
order as it was compared, the close records of step 09, messages/sent.jsonl, audit.json with its answers), and the lines of
prepared_changes.csv and marks.jsonl. Every file is made up under the folder the test gives, with the same models the aid writes them
with, so that a reader of the aid reads what the aid wrote. Nothing here is real data: the suppliers are S01 to S22, the addresses
stand at example.com."""
import json
import os
from datetime import datetime
from pathlib import Path

from aid.case import open_case
from aid.comparison import Findings, Flag, Match
from aid.execution.ops import WriteOp
from aid.execution.writer import PreparedWriter, WriteLogEntry
from aid.messaging import SentRecord
from aid.pipeline import NO_STORED_VERSION, ReviewItem
from aid.po_store import PoVersion
from aid.schema import DocLine, DocValue, Document
from aid.tests.fakes import case_result
from aid.versioning import VersionChoice

FILED = datetime(2026, 10, 1, 10, 0)             # the time every made-up po.json is given
PDF = b"%PDF-1.4\n% made up\n"                   # a document that is no try-out's
SINGLE = VersionChoice(version=1, method="reference", reason="single version", confidence=1.0)
WAITS = VersionChoice(version=None, method="none", reason=NO_STORED_VERSION, confidence=0.0)      # no version of the PO is stored


def value(text: str | None) -> DocValue:
    """A document value with this text in its normal form; none for None."""
    return DocValue(value=text, text=text) if text is not None else DocValue()


def order_version(po: str, supplier: str | None = "S01", printed: str | None = "2026-11-02", *, currency: str | None = "EUR",
                  lines: tuple[tuple, ...] = (("1", "KM-1", "10", "12.50", None, "2026-11-16"),)) -> PoVersion:
    """Version 1 of an order: each line is (line id, item code, quantity, unit price, price basis, delivery date)."""
    doc = Document(kind="po", po_reference=value(po), supplier=value(supplier), currency=value(currency), lines=[
        DocLine(line_id=line, item_code=value(code), quantity=value(qty), unit_price=value(price), price_basis=value(basis),
                delivery_date=value(day)) for line, code, qty, price, basis, day in lines])
    return PoVersion(po_number=po, version=1, version_date=printed, pdf_path=Path(f"{po}.pdf"), document=doc, supplier=supplier, total=None,
                     above_authorization=None)


def put_order(store: Path, po: str, supplier: str | None = "S01", printed: str | None = "2026-11-02", **more) -> PoVersion:
    """The order in the PO store (<store>/<po>/v1/po.json), filed at FILED; returns the version, which put_case gives as step 01."""
    version = order_version(po, supplier, printed, **more)
    path = store / po / "v1" / "po.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(version.model_dump_json(indent=1) + "\n", encoding="utf-8")
    os.utime(path, (FILED.timestamp(), FILED.timestamp()))
    return version


def flag(number: int, field: str, detail: str, line: str | None = "1", po: str | None = None, doc: str | None = None) -> Flag:
    """A flag of the comparison on the line (none for a line that only one document has) with the two values in normal form."""
    return Flag(flag_id=f"F{number}", field=field, po_line_ids=[line] if line else [], doc_line_ids=[line] if line else [],
                po_value=value(po) if po is not None else None, doc_value=value(doc) if doc is not None else None, detail=detail)


def match(field: str, line: str = "1", text: str = "x") -> Match:
    """A value on which the two documents agree on the line."""
    return Match(field=field, po_line_ids=[line], doc_line_ids=[line], value=text)


def price_write(case_id: str, po: str, line: str, old: str, new: str, entry_id: str, at: datetime, *, rule: str = "R04",
                status: str = "prepared", kind: str = "po_line_price") -> WriteLogEntry:
    """A write of a price, made by the rule: the PO line's price from old to new (an article_price names no line)."""
    where = {"article_code": "KM-1"} if kind == "article_price" else {"line_id": line}
    op = WriteOp(kind=kind, po_number=po, version=1, old_value=old, new_value=new, **where)
    return WriteLogEntry(entry_id=entry_id, case_id=case_id, op=op, status=status, previous=old, new=new, rule_id=rule, evidence={},
                         timestamp=at.isoformat())


def item(number: int, reason: str, field: str | None, po: str | None = None, doc: str | None = None, **more) -> ReviewItem:
    """The review item RI<number> about a field, with the two values of its finding."""
    return ReviewItem(item_id=f"RI{number}", finding_id=f"F{number}", reason=reason, field=field, po_value=value(po) if po is not None else None,
                      doc_value=value(doc) if doc is not None else None, **more)


def close_record(at: datetime, decisions: dict[str, tuple[str, bool]], writes: tuple[WriteLogEntry, ...] = ()) -> dict:
    """The record of a close of the review page: item id -> (decision, article_update), each carried out at the close's time."""
    carried = {name: {"item_id": name, "decision": choice, "article_update": article, "at": at.isoformat(timespec="seconds")}
               for name, (choice, article) in decisions.items()}
    return {"action": "close", "at": at.isoformat(), "decisions": carried, "carried_out": carried,
            "write_entries": [write.model_dump(mode="json") for write in writes], "messages": [], "status": "closed"}


def undo_record(at: datetime, entry_id: str) -> dict:
    """The record of an undo of the entry on the review page (the undo entry itself is left out: nothing here reads it)."""
    return {"action": "undo", "at": at.isoformat(), "entry_id": entry_id, "undo": {}}


def put_case(cases: Path, po: str | None, at: datetime, *, status: str | None = "closed", supplier: str | None = "S01",
             flags: tuple[Flag, ...] = (), matches: tuple[Match, ...] = (), writes: tuple[WriteLogEntry, ...] = (), items: tuple[ReviewItem, ...] = (),
             compared: bool = True, version: PoVersion | None = None, records: list[dict] | None = None, sent: tuple[SentRecord, ...] = (),
             answers: list[dict] | None = None, error: str | None = None, kind: str = "confirmation", name: str = "conf.pdf",
             content: bytes = PDF, found_by: str | None = None, choice: VersionChoice | None = SINGLE) -> Path:
    """A case folder opened at `at` as open_case opens it, with what the pipeline and the review page leave in it: the result of
    step 08 (when a status is given; with findings when `compared`), step 01 with the order as it was compared (when a version is
    given), the close records of step 09 (when given), the questions of messages/sent.jsonl and an audit.json with the answers
    filed (when given). `choice` is the version the result selected (WAITS: none, since no version of the PO is stored). Returns the
    folder."""
    source = cases.parent / "docs" / f"{po}_{at:%Y%m%dT%H%M%S}" / name
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(content)
    case = open_case(cases, kind, [source], po, at, found_by=found_by)
    if version is not None:
        case.write_step(1, "po_versions", {"po_number": version.po_number, "versions": [version.model_dump(mode="json")]})
    if status is not None:
        findings = Findings(version=1, flags=list(flags), matches=list(matches), uncompared=[]) if compared else None
        result = case_result(case.case_id, status, writes, supplier=supplier).model_copy(update={
            "version": choice, "findings": findings,
            "review_items": list(items), "error": error})
        case.write_step(8, "result", result)
    if records is not None:
        case.write_step(9, "close", {"records": records})
    if sent:
        (case.root / "messages").mkdir(exist_ok=True)
        (case.root / "messages" / "sent.jsonl").write_text("".join(record.model_dump_json() + "\n" for record in sent), encoding="utf-8")
    if answers is not None:
        (case.root / "audit.json").write_text(json.dumps({"case_id": case.case_id, "settings": {"language": "nl"}, "answers": answers}), encoding="utf-8")
    return case.root


def question(message_id: str, sent_at: datetime, template: str = "quantity_unit", **more) -> SentRecord:
    """A line of messages/sent.jsonl: a question (or, with the template "reminder", a reminder) sent at that time."""
    return SentRecord(message_id=message_id, to=["supplier@example.com"], subject="Vraag", sent_at=sent_at.isoformat(timespec="seconds"),
                      template=template, **more)


def answer(message_id: str, at: datetime, filed_under: str = "replies") -> dict:
    """An entry of the list "answers" of audit.json: the e-mail filed under replies/ (or bounces/) at that time, naming the message."""
    return {"file": f"{message_id}.eml", "filed_under": filed_under, "at": at.isoformat(), "message_id": message_id}


def prepare(cases: Path, case_id: str, po: str, line: str, old: str, new: str, at: datetime) -> str:
    """One row in <cases>/prepared/prepared_changes.csv for the case, as the prepared writer writes it: a change of the price of a
    line; returns its entry id."""
    op = WriteOp(kind="po_line_price", po_number=po, version=1, line_id=line, old_value=old, new_value=new)
    return PreparedWriter(cases / "prepared").apply(op, case_id, "B01", {}, at).entry_id


def mark(cases: Path, entry_id: str, what: str, at: datetime, by: str | None = "buyer", **more) -> None:
    """One line in <cases>/prepared/marks.jsonl, as the list "In Exact invoeren" appends it."""
    path = cases / "prepared" / "marks.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps({"entry_id": entry_id, "mark": what, "at": at.isoformat(), "by": by} | more) + "\n")
