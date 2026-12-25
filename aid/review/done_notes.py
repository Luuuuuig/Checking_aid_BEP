"""What the aid already did in a case, in quiet lines above the points (point 5 of the facts round).

They are there only when there is something to say: the changes the run already prepared (a price within the threshold, a date within the
lead time, a new line of freight or packing), the questions it already sent, each with its day, address and lines and, while no reply came,
the working days the supplier has; a reminder, and the request to the approver, each with its day and address. A message that came back, with
the address and the cause the delivery report gives, and a silence, with its question, are the reason of a point of their own and stand in
that point (point_reason); the question that a reply answers stands with the reply (aid/review/page.py). A point whose line has a question
that is still open says so when the buyer chooses "Vragen" (open_since). The records are read as they are: the result of the run, the write
log, messages/sent.jsonl, the delivery reports in messages/bounces and the replies in messages/replies. A record, or a line of
messages/sent.jsonl, that cannot be read leaves its own line out and no other. Everything is plain text; the page escapes it. Nothing here
changes a close, a wait, the digest or what is sent."""
import json
import re
from email import policy
from email.parser import BytesParser

from aid.execution.by_hand import FOLDER, changes
from aid.execution.writer import WriteLog
from aid.linked_follow import CONFIRMED_ELSEWHERE
from aid.messaging import BOUNCES, ESCALATED_FILE, MESSAGES, REAPPROVAL, REMINDER, REPLIES, SENT_FILE, outstanding_questions
from aid.messaging.sentences import asked_templates
from aid.pipeline import UNADDRESSED
from aid.review.effects import WRITES, Situation, _value
from aid.review.facts_data import CaseData
from aid.review.size_facts import day_words

_STATUS = re.compile(r"^Status:\s*(\d\.\d+\.\d+)", re.MULTILINE)
_VALUE_KINDS = (*WRITES.values(), "article_price", "po_line_add")


def _sent(data: CaseData) -> list[dict]:
    """The messages of messages/sent.jsonl, as records, in the order sent; a line that cannot be read is left out, and a file that is missing
    or cannot be opened gives none."""
    try:
        lines = (data.case.root / MESSAGES / SENT_FILE).read_bytes().splitlines()
    except OSError:
        return []
    found = []
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict) and isinstance(record.get("message_id"), str):
            found.append(record)
    return found


def _day(stamp: str) -> str:
    return "-".join(reversed(stamp[:10].split("-")))


def _lines_of(data: CaseData, message_id: str, strings: dict[str, str]) -> str:
    """The lines a question is about, "regel 2" or "regel 1, 3", from the message records of the result; "" when they name none."""
    ids = []
    for record in data.result.messages:
        if record.get("message_id") == message_id:
            for item in record.get("items", []):
                ids += [one for one in str(item.get("po_line_ids") or item.get("doc_line_ids") or "").split(", ") if one]
    return f"{strings['line_word']} {', '.join(dict.fromkeys(ids))}" if ids else ""


def _what(data: CaseData, record: dict, strings: dict[str, str]) -> str:
    """What a question is about: its kind in words, each of them for a message about points of several kinds, and the lines."""
    message = next((one for one in data.result.messages if one.get("message_id") == record["message_id"]), record)
    kind = strings["done_and"].join(dict.fromkeys(strings.get(f"done_q:{name}", strings["done_q:other"]) for name in asked_templates(message)))
    lines = _lines_of(data, record["message_id"], strings)
    return f"{kind}, {lines}" if lines else kind


def wait_days(case) -> int | None:
    """The working days a supplier has to answer, as the run was made with (the audit record), else None."""
    try:
        value = json.loads((case.root / "audit.json").read_text(encoding="utf-8"))["settings"]["ask_wait_working_days"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _bounce_cause(data: CaseData, message_id: str) -> tuple[str, str]:
    """The code and the words of the delivery report that names the question, ("", "") when none is found."""
    folder = data.case.root / MESSAGES / BOUNCES
    for path in sorted(folder.glob("*.eml")) if folder.is_dir() else []:
        try:
            raw = path.read_bytes()
            if message_id.encode() not in raw:
                continue
            mail = BytesParser(policy=policy.default).parsebytes(raw)
            code = next(iter(_STATUS.findall(mail.as_string())), "")
            body = mail.get_body(preferencelist=("plain",))
            first = next((line.strip() for line in (body.get_content() if body is not None else "").splitlines() if line.strip()), "")
            return code, re.sub(r"^<[^>]*>:\s*", "", first)[:120]
        except (OSError, ValueError, LookupError):
            continue
    return "", ""


def _answered(data: CaseData, sent: dict[str, dict]) -> list[str]:
    """The ids of the questions that the replies filed with the case answer, by the In-Reply-To and References headers of each; a reply to a
    reminder answers the questions the reminder is about."""
    folder = data.case.root / MESSAGES / REPLIES
    found = []
    for path in sorted(folder.glob("*.eml")) if folder.is_dir() else []:
        try:
            mail = BytesParser(policy=policy.default).parsebytes(path.read_bytes(), headersonly=True)
        except (OSError, ValueError):
            continue
        for ref in re.findall(r"<([^<>@\s]+)@", " ".join(str(mail.get(name) or "") for name in ("In-Reply-To", "References"))):
            if ref in sent:
                found += [one for one in sent[ref].get("reminds") or [] if one in sent] if sent[ref].get("template") == REMINDER else [ref]
    return list(dict.fromkeys(found))


def _answered_elsewhere(data: CaseData) -> set[str]:
    """The ids of the questions that another document of the order answered (messages/escalated.jsonl, aid/linked_follow.py)."""
    try:
        records = [json.loads(line) for line in (data.case.root / MESSAGES / ESCALATED_FILE).read_bytes().splitlines() if line.strip()]
        return {record["message_id"] for record in records if record["reason"].startswith(CONFIRMED_ELSEWHERE)}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return set()


def done_lines(data: CaseData, strings: dict[str, str], language: str) -> list[str]:
    """The lines of the block of what the aid already did, in the language; none when there is nothing."""
    lines: list[str] = []
    undone = set()
    try:
        undone = {entry.undo_of for entry in WriteLog(data.case.root).entries() if entry.undo_of}
    except (OSError, ValueError):
        pass
    for entry in data.result.write_entries:
        if entry.op.kind in _VALUE_KINDS and entry.status in ("prepared", "done") and entry.entry_id not in undone and entry.rule_id != "B01":
            if entry.op.kind == "po_line_add":
                lines.append(strings["done_added"].format(description=entry.op.description or strings["other_field:po_line_add"],
                                                          amount=_value(entry.new, "po_line_add", language)))
                continue
            kind = strings[f"other_field:{entry.op.kind}"].lower()
            where = f"{strings['line_word']} {entry.op.line_id}" if entry.op.line_id else strings["article_word"] + f" {entry.op.article_code}"
            old, new = (day_words(v, language) if entry.op.kind == "po_line_date" else v.replace(".", "," if language == "nl" else ".")
                        for v in (entry.previous or "-", entry.new or "-"))
            lines.append(strings["done_change"].format(kind=kind, where=where, old=old, new=new))
    sent = {record["message_id"]: record for record in _sent(data)}
    days = wait_days(data.case)
    own = {item.question for item, _ in data.items.values() if item.question and _says_itself(item.reason)}
    over = _answered_elsewhere(data).union(_answered(data, sent))
    for message_id, record in sent.items():
        address, day = (record.get("to") or ["?"])[0], _day(str(record.get("sent_at", "")))
        if record.get("template") in (REAPPROVAL, REMINDER):
            lines.append(strings["done_reapproval" if record["template"] == REAPPROVAL else "done_reminded"].format(address=address, day=day))
            continue
        if message_id not in own:
            tail = strings["done_wait"].format(n=days) if days is not None and message_id not in over else ""
            lines.append(strings["done_asked"].format(day=day, address=address, what=_what(data, record, strings), wait=tail))
    for record in data.result.messages:
        status = str(record.get("status", ""))
        if status == f"not sent ({UNADDRESSED})" and any(item.reason == UNADDRESSED for item, _ in data.items.values()):
            continue                                                       # a point says it, with the field for the address
        if status.startswith("not sent (") and f"not_sent:{record.get('cause')}" in strings:      # a cause the page has words for
            cause = strings[f"not_sent:{record.get('cause')}"].rstrip(".")
            lines.append(strings["done_not_sent"].format(cause=cause[:1].lower() + cause[1:]))
    return list(dict.fromkeys(lines))


def _says_itself(reason: str) -> bool:
    """Whether a point is about a question that came back or got no answer, so that the point says it and no line above the points."""
    return reason == "message bounced" or reason.startswith("no answer in")


def point_reason(data: CaseData, item_id: str, strings: dict[str, str]) -> str:
    """What the point of a question that came back says, with the address and the cause of the delivery report, and that of a question
    without an answer, with its day, its address and what it was about; "" for any other point and for a question that no record holds."""
    item = data.items[item_id][0]
    record = next((one for one in _sent(data) if one["message_id"] == item.question), None) if _says_itself(item.reason) else None
    if record is None:
        return ""
    address = (record.get("to") or ["?"])[0]
    if item.reason != "message bounced":
        return strings["done_silent"].format(day=_day(str(record.get("sent_at", ""))), address=address, what=_what(data, record, strings))
    cause = " ".join(part for part in _bounce_cause(data, item.question) if part)
    return strings["done_bounced"].format(address=address, cause=cause.rstrip(" .") or strings["done_no_cause"])


def open_since(data: CaseData, item_id: str) -> str | None:
    """The day (dd-mm-yyyy) of the oldest question still out that is about a line of this item's finding; None when there is none."""
    found = data.items.get(item_id)
    finding = found[1] if found else None
    if finding is None:
        return None
    days = wait_days(data.case)
    try:
        out = {record.message_id for record in outstanding_questions(data.case.root / MESSAGES, days if days is not None else 3)}
    except (OSError, ValueError):
        return None
    mine = {*finding.po_line_ids, *finding.doc_line_ids}
    for record in data.result.messages:
        if record.get("message_id") in out and mine.intersection(
                one for item in record.get("items", []) for one in str(item.get("po_line_ids") or "").split(", ") + str(item.get("doc_line_ids") or "").split(", ")):
            return _day(str(record.get("sent_at", "")))
    return None


def _rows_on_list(data: CaseData, item_id: str) -> tuple[frozenset[str], frozenset[str]]:
    """The kinds of the changes on the list "In Exact invoeren" that a close made for this point (the write log's entries of the rule
    B01 whose evidence names the item), still to enter and ticked as entered; none when the records cannot be read."""
    try:
        mine = {entry.entry_id for entry in WriteLog(data.case.root).entries()
                if entry.rule_id == "B01" and entry.evidence.get("item_id") == item_id and entry.undo_of is None}
        listed = changes(data.case.root.parent / FOLDER)[0] if mine else []
    except (OSError, ValueError):
        return frozenset(), frozenset()
    ours = [change for change in listed if mine.intersection(change.ids)]
    return (frozenset(change.kind for change in ours if change.state == "open"),
            frozenset(change.kind for change in ours if change.state in ("entered", "seen")))


def _resend(data: CaseData, item_id: str) -> str | None:
    """"approval" or "question" for the point of a message that an earlier close could not send and that the next close sends
    again, by the latest record of a close; None otherwise."""
    try:
        record = [one for one in data.case.read_step("close")["records"] if one.get("action") == "close"][-1]
        if (record.get("reapproval_pending") or {}).get("review_item") == item_id:
            return "approval"
        return "question" if item_id in (record.get("unsent_questions") or {}).values() else None
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        return None


def situation_of(data: CaseData, item_id: str, own_out: str | None = None) -> Situation:
    """What holds of a point besides its finding (effects.Situation); `own_out` is the day of its own question while that is out, as
    the close judges it (ask_now of aid/review/close.py)."""
    opened, entered = _rows_on_list(data, item_id)
    return Situation(opened, entered, own_out or open_since(data, item_id), own_out, _resend(data, item_id))
