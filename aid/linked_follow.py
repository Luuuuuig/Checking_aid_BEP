"""What a case takes over from, and answers for, the earlier cases of its order (the setting linked_confirmations; called by follow of
aid/linked.py). Three things, each made so that a pass that stopped in between can be taken up again by doing it once more.

Questions move with a replacement (move_questions). Each question of the replaced case that is out without an answer, and each that
could not be sent yet, whose points the newer case still has (the same line, field and values), becomes a question of the newer case:
the same message id and day in its records (result.messages and messages/sent.jsonl, or result.unsent), with only those points. The
newer case's point "already asked in case ..." is settled, a choice "Vragen" of the buyer is taken over, and the case waits when
nothing else is open. Everything is read before anything is written: a case whose files cannot be read is left as it is.

A part delivery answers the question about the missing line (answer_missing): when a newer whole case confirms every line that an
earlier open case asks for as missing, that point of the question is taken out; an earlier case with nothing else open closes as a
case without differences does (the close's own operations, with the rule R01), and its file, its row in the list of all cases and its
digest line say on which case the other line stands.

A line that was held back for a later document that then failed or goes to the buyer whole is named on that case (name_unconfirmed)."""
import json
from datetime import datetime
from pathlib import Path

from aid.case import Case, _write_json
from aid.audit import AUDIT_FILE
from aid.durable import write_bytes
from aid.patient_replace import patient_replace

ELSEWHERE_NOTE = "elsewhere"                      # step 06_linked.json: the case whose document holds the lines this case asked as missing
CONFIRMED_ELSEWHERE = "lines confirmed in case "         # the reason in messages/escalated.jsonl of a question that another document answered
UNCONFIRMED = "order lines nobody has confirmed yet: "
_DAY_FIELDS = ("sent_at", "timestamp")


def _result(case: Case):
    from aid.review.app import _saved_result
    return _saved_result(case)


def _restated(case: Case, result, status: str, language: str) -> str:
    """The digest line of the case with the status `status`, keeping what stands behind the line made of its state now."""
    from aid.pipeline import _digest_line
    old = _digest_line(case.po_number, result.supplier, result.status, result.write_entries, language, case.kind)
    new = _digest_line(case.po_number, result.supplier, status, result.write_entries, language, case.kind)
    return new + result.digest_line[len(old):] if result.digest_line.startswith(old) else new


def _keys(case: Case, result) -> dict[tuple, str]:
    """For each finding of the case, what a question about it asks (linked._item_key), with its finding id."""
    from aid.linked import _item_key
    from aid.pipeline import _uncompared_ids
    from aid.review.close import _question_item
    if result.findings is None:
        return {}
    pairs = [*((flag.flag_id, flag) for flag in result.findings.flags), *zip(_uncompared_ids(result.findings), result.findings.uncompared)]
    return {_item_key(_question_item(finding)): finding_id for finding_id, finding in pairs}


def _rendered(case: Case, settings, entry, items: list[dict]):
    """The message of an unsent question made again with only `items`, to the address it was made for."""
    from aid.messaging import render_ask
    from aid.review.app import _selected_version
    from aid.routing import CaseContext, _shown
    ctx = CaseContext.model_validate(case.read_step("route")["context"])
    version = _selected_version(case, _result(case))
    lines = {line.line_id: line for line in version.document.lines} if version is not None else {}

    def lined(item: dict) -> dict:
        line = lines.get(item["po_line_ids"].partition(", ")[0])
        if line is None:
            return item
        return item | {"line_id": item["po_line_ids"], "item_code": _shown(line.item_code), "description": _shown(line.description)}
    return render_ask(entry.template, [lined(item) for item in items], case, ctx, settings, entry.message.to[0])


def move_questions(root: Path, settings, old: Case, new: Case, now: datetime) -> None:
    """Hand the open questions of `old` to `new`, which replaces it (see the module docstring); OSError, ValueError or KeyError, with
    nothing written, when a case cannot be read."""
    from aid import linked
    from aid.messaging import (BOUNCES, FOLLOW_UP_FILE, MESSAGES, QUESTIONS, REMINDER, SENT_FILE, TEXT_FOLDER, SentRecord, _safe,
                               named_ids, unrecorded_sends)
    from aid.messaging.working_days import wait_days
    from aid.pipeline import CaseResult
    from aid.review.app import decide
    from aid.review.close import _add_record, _questions, _records, standing_decisions

    before, after = _result(old), _result(new)
    asked_about = {item.finding_id for item in after.review_items}
    keys = {key: finding_id for key, finding_id in _keys(new, after).items() if finding_id in asked_about}      # a point the case still has
    days = wait_days(settings)
    if unrecorded_sends(old):
        raise ValueError(f"case {old.case_id} holds a question that is not recorded yet")
    sent_path = old.root / MESSAGES / SENT_FILE
    raw = [line for line in sent_path.read_bytes().split(b"\n") if line.strip()] if sent_path.is_file() else []
    records = [(SentRecord.model_validate_json(line), line) for line in raw]
    _, out, _ = _questions(old, days)

    def kept(items: list[dict]) -> list[dict]:
        return [item for item in items if linked._item_key(item) in keys]

    moved: dict[str, tuple[dict, list[dict]]] = {}                  # message id -> (its record in the old result, the points kept)
    for message_id in out:
        record = next((one for one in before.messages if one.get("message_id") == message_id), None)
        if record is None or record.get("template") not in QUESTIONS:
            raise ValueError(f"case {old.case_id} holds no record of the question {message_id}")
        if items := kept(record.get("items", [])):
            moved[message_id] = (record, items)
    unsent = [(entry, items) for entry in before.unsent if entry.template in QUESTIONS and (items := kept(entry.items))]
    if not moved and not unsent:
        return

    asked_of = {finding_id: key for key, finding_id in keys.items()}
    moved_keys = {linked._item_key(item) for _, items in moved.values() for item in items} | {
        linked._item_key(item) for _, items in unsent for item in items}
    mine = [item for item in after.review_items if item.finding_id is not None and asked_of.get(item.finding_id) in moved_keys]
    of_item = {item.item_id: asked_of[item.finding_id] for item in mine}
    old_keys = _keys(old, before)
    old_asked = {finding_id: key for key, finding_id in old_keys.items()}
    renamed = {item.item_id: new_id.item_id for item in before.review_items if item.finding_id is not None
               for new_id in mine if of_item[new_id.item_id] == old_asked.get(item.finding_id)}

    lines, texts = [], {}
    wanted = set(moved)
    reminders = {record.message_id for record, _ in records if record.template == REMINDER and set(record.reminds) & wanted}
    for record, line in records:
        if record.message_id in wanted | reminders:
            if record.item_ids:                                      # the buyer's question: its items are those of the new case
                line = record.model_copy(update={"item_ids": [renamed[one] for one in record.item_ids if one in renamed]}
                                          ).model_dump_json().encode()
            lines.append((record.message_id, line))
            text = old.root / MESSAGES / TEXT_FOLDER / f"{_safe(record.message_id)}.txt"
            if text.is_file():
                texts[text.name] = text.read_bytes()
    follow_up = old.root / MESSAGES / FOLLOW_UP_FILE
    tried = []
    for line in follow_up.read_bytes().split(b"\n") if follow_up.is_file() else []:
        try:
            entry = json.loads(line) if line.strip() else None
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("kind") == "reminder" and set(entry.get("questions") or []) & wanted:
            tried.append(line)
    bounces = {}
    folder = old.root / MESSAGES / BOUNCES
    for path in sorted(folder.iterdir()) if folder.is_dir() else []:
        if set(named_ids(path)) & wanted:
            bounces[path.name] = path.read_bytes()

    records_new = []
    for message_id, (record, items) in moved.items():
        findings = list(dict.fromkeys(keys[linked._item_key(item)] for item in items))
        record = record | {"items": items, "finding_ids": findings}
        if "item_ids" in record:
            record["item_ids"] = [renamed[one] for one in record["item_ids"] if one in renamed]
        records_new.append(record)
    have = {message.get("message_id") for message in after.messages}
    records_new = [record for record in records_new if record["message_id"] not in have]
    waiting_new = []
    for entry, items in unsent:
        findings = list(dict.fromkeys(keys[linked._item_key(item)] for item in items))
        message = entry.message if len(items) == len(entry.items) else _rendered(new, settings, entry, items)
        message = message.model_copy(update={"case_id": new.case_id})
        if any(one.items == items for one in after.unsent):
            continue
        record = dict(before.messages[entry.index]) | {"items": items, "finding_ids": findings}
        waiting_new.append((entry.model_copy(update={"items": items, "finding_ids": findings, "message": message,
                                                     "index": len(after.messages) + len(records_new) + len(waiting_new)}), record))
    decided = standing_decisions(old, days)
    asks = {renamed[item_id] for item_id, decision in decided.items() if decision.get("decision") == "ask" and item_id in renamed}

    # everything is read: now write
    target = new.root / MESSAGES
    if lines or bounces or tried:
        target.mkdir(parents=True, exist_ok=True)
    sent_new = target / SENT_FILE
    held = sent_new.read_bytes() if sent_new.is_file() else b""
    there = [line for line in held.split(b"\n") if line.strip()]
    ids = {SentRecord.model_validate_json(line).message_id for line in there}
    add = [line for message_id, line in lines if message_id not in ids]
    if add:                                       # in the order sent: the latest question of the file is the one whose wait counts
        merged = sorted([*there, *add], key=lambda line: datetime.fromisoformat(SentRecord.model_validate_json(line).sent_at))
        write_bytes(target / f"{SENT_FILE}.tmp", b"".join(line + b"\n" for line in merged))
        patient_replace(target / f"{SENT_FILE}.tmp", sent_new)
    for name, data in texts.items():
        (target / TEXT_FOLDER).mkdir(exist_ok=True)
        (target / TEXT_FOLDER / name).write_bytes(data)
    for name, data in bounces.items():
        (target / BOUNCES).mkdir(exist_ok=True)
        (target / BOUNCES / name).write_bytes(data)
    if tried:
        held = (target / FOLLOW_UP_FILE).read_bytes() if (target / FOLLOW_UP_FILE).is_file() else b""
        with open(target / FOLLOW_UP_FILE, "ab") as f:
            f.write(b"".join(line + b"\n" for line in tried if line not in held))

    buyers = [item for item in mine if item.item_id in asks and not item.settled and not item.reason.startswith(
        (linked.ASKED_BEFORE, linked.ANSWERED_BEFORE))]
    if buyers:
        carried = {}
        standing = standing_decisions(new, days)
        for item in buyers:
            if standing.get(item.item_id, {}).get("decision") != "ask":
                decide(new, item.item_id, "ask")
        done = {item_id for record in _records(new) if record.get("action") == "close" for item_id in record["carried_out"]}
        from aid.review.app import _decision_log
        decisions, _, read = _decision_log(new)
        carried = {item.item_id: decisions[item.item_id] for item in buyers if item.item_id not in done}
        if carried:
            _add_record(new, {"action": "close", "at": now.isoformat(), "decisions": decisions, "carried_out": carried, "write_entries": [],
                              "messages": [], "status": "waiting", "error": None, "stop": None, "reapproval_pending": None, "settled": [],
                              "question_open": True, "decisions_read": read, "unsent_questions": {}, "unread_reply": False,
                              "moved_from": old.case_id})

    after = _result(new)
    settled = {item.item_id for item in mine if item.reason.startswith((linked.ASKED_BEFORE, linked.ANSWERED_BEFORE))}
    items = [item.model_copy(update={"settled": True}) if item.item_id in settled else item for item in after.review_items]
    messages = [*after.messages, *records_new, *(record for _, record in waiting_new)]
    waiting = [*after.unsent, *(entry for entry, _ in waiting_new)]
    asking = {item.item_id for item in buyers}
    status = after.status
    if status == "review" and all(item.settled or item.item_id in asking for item in items):
        status = "waiting"
    updated = after.model_copy(update={"review_items": items, "messages": messages, "unsent": waiting, "status": status,
                                       "digest_line": _restated(new, after, status, settings.language)})
    new.write_step(8, "result", CaseResult.model_validate(updated.model_dump()))
    _note_audit(new, "questions_moved", {"from": old.case_id, "messages": sorted(moved), "unsent": len(unsent), "at": now.isoformat()})


def _note_audit(case: Case, key: str, value: dict) -> None:
    """Add `value` to the list `key` of the case's audit record, when it has one that can be read."""
    path = case.root / AUDIT_FILE
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    _write_json(path, record | {key: [*record.get(key, []), value]})


def linked_step(case: Case) -> dict:
    """Step 06_linked.json of the case, an empty one when it has none or it cannot be read."""
    try:
        return case.read_step("linked")
    except (OSError, ValueError):
        return {"dropped": [], "asked_before": [], "covered": False, "note": None}


def _missing_lines(result, finding_id: str | None, lines: set[str]) -> bool:
    """Whether the finding is a missing line, and every order line of it is among `lines`."""
    if result.findings is None or finding_id is None:
        return False
    flag = next((flag for flag in result.findings.flags if flag.flag_id == finding_id), None)
    return bool(flag is not None and flag.field == "line_presence" and flag.detail == "missing line" and flag.po_line_ids
                and set(flag.po_line_ids) <= lines)


def answer_missing(deps, root: Path, old: Case, new_id: str, confirmed: set[str], now: datetime) -> bool:
    """Take out of the earlier case `old` what the case `new_id`, which confirms the order lines `confirmed`, answers (see the module
    docstring); whether anything was taken out. Doing it again takes nothing more."""
    from aid.messaging import QUESTIONS, record_escalation
    from aid.messaging.working_days import wait_days
    from aid.review.close import _Close, _questions
    result = _result(old)
    if result.status not in ("waiting", "review") or result.findings is None:
        return False
    gone = {flag.flag_id for flag in result.findings.flags if _missing_lines(result, flag.flag_id, confirmed)}
    if not gone:
        return False
    days = wait_days(deps.settings)
    _, out, _ = _questions(old, days)
    messages, unsent, lines, changed = [], [], set(), False
    emptied = []
    for message in result.messages:
        answered = [finding_id for finding_id in message.get("finding_ids", []) if finding_id in gone]
        if not answered or message.get("template") not in QUESTIONS:
            messages.append(message)
            continue
        pairs = list(zip(message.get("finding_ids", []), message.get("items", []))) if len(message.get("finding_ids", [])) == len(
            message.get("items", [])) else []
        items = [item for item in message.get("items", []) if not (item.get("field") == "line_presence"
                                                                  and set(item.get("po_line_ids", "").split(", ")) <= confirmed)]
        if len(items) == len(message.get("items", [])) and not pairs:
            messages.append(message)
            continue
        changed = True
        lines |= {line for item in message.get("items", []) if item not in items for line in item["po_line_ids"].split(", ")}
        if not items:
            emptied.append(message.get("message_id"))
            messages.append(message | {"confirmed_in": new_id})
            continue
        messages.append(message | {"items": items, "finding_ids": [one for one in message["finding_ids"] if one not in gone],
                                   "confirmed_in": new_id})
    for entry in result.unsent:
        items = [item for item in entry.items if not (item.get("field") == "line_presence"
                                                      and set(item.get("po_line_ids", "").split(", ")) <= confirmed)]
        if len(items) == len(entry.items):
            unsent.append(entry)
            continue
        changed = True
        lines |= {line for item in entry.items if item not in items for line in item["po_line_ids"].split(", ")}
        if items:
            unsent.append(entry.model_copy(update={"items": items, "finding_ids": [one for one in entry.finding_ids if one not in gone],
                                                   "message": _rendered(old, deps.settings, entry, items)}))
    items = []
    for item in result.review_items:
        if not item.settled and item.finding_id in gone:
            item, changed = item.model_copy(update={"settled": True}), True
            lines |= {line for flag in result.findings.flags if flag.flag_id == item.finding_id for line in flag.po_line_ids}
        items.append(item)
    if not changed and not (ELSEWHERE_NOTE in linked_step(old) and all(item.settled for item in items)):      # a close cut off is finished
        return False
    for message_id in emptied:
        if message_id in out:
            record_escalation(old, f"{CONFIRMED_ELSEWHERE}{new_id}", now, message_id, days)
    step = linked_step(old)
    if changed:
        held = step.get(ELSEWHERE_NOTE, {"cases": [], "lines": []})
        step[ELSEWHERE_NOTE] = {"cases": list(dict.fromkeys([*held["cases"], new_id])), "lines": sorted({*held["lines"], *lines})}
        old.write_step(6, "linked", step)
        _note_audit(old, "answered_elsewhere", {"case": new_id, "lines": sorted(lines), "at": now.isoformat()})
    result = result.model_copy(update={"review_items": items, "messages": messages, "unsent": unsent})
    old.write_step(8, "result", result)
    still = _questions(old, days)[1]
    open_items = [item for item in items if not item.settled]
    if open_items:
        return True
    if still or unsent:
        old.write_step(8, "result", result.model_copy(update={"status": "waiting",
                                                              "digest_line": _restated(old, result, "waiting", deps.settings.language)}))
        return True
    result = result.model_copy(update={"status": "review"})
    old.write_step(8, "result", result)
    close = _Close(old, deps, result, rule="R01")
    close.run()
    closed = _result(old)
    old.write_step(8, "result", closed.model_copy(update={"digest_line": closed.digest_line + _said(new_id, step, deps.settings.language)}))
    return True


def _said(new_id: str, step: dict, language: str) -> str:
    """What the digest line of a case says behind it once the other lines stand on another case."""
    from aid.review.notes_view import elsewhere_text
    text = elsewhere_text(step, language)
    return f". {text}" if text else ""


def name_unconfirmed(root: Path, case: Case, others: list, whole: bool, confirmed_elsewhere: set[str], language: str) -> None:
    """When an earlier case held a line back for the document of `case` (step 06_linked.json of that case, held_for) and `case` failed or
    is not whole (`whole` False), give `case` a review item that names the lines nobody has confirmed. `others` are the case folders of
    the order, `confirmed_elsewhere` the lines a whole reading of another case holds."""
    from aid.pipeline import ReviewItem
    if whole:
        return
    lines: set[str] = set()
    for other in others:
        for entry in linked_step(other).get("held_for", []):
            if entry.get("case") == case.case_id:
                lines.add(entry["line"])
    lines -= confirmed_elsewhere
    if not lines:
        return
    result = _result(case)
    reason = UNCONFIRMED + ", ".join(sorted(lines, key=lambda line: (len(line), line)))
    if any(item.reason == reason for item in result.review_items):
        return
    item = ReviewItem(item_id=f"RI{len(result.review_items) + 1}", finding_id=None, reason=reason, field=None, po_value=None, doc_value=None)
    status = result.status if result.status in ("failed", "review") else "review"
    case.write_step(8, "result", result.model_copy(update={"review_items": [*result.review_items, item], "status": status,
                                                           "digest_line": _restated(case, result, status, language)}))
