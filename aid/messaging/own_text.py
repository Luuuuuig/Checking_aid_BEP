"""The text that the buyer wrote himself for the question of a case, on the review page before the close ("Bericht aanpassen"; round of
1 January 2027).

What is kept. One file in the case's folder, messages/edited/text.json: the subject and the text of the buyer, the time, and the standard
message it was written from, with its digest. While the close would make that same standard message, the text of the buyer goes in its
place (chosen). When the standard message became another one (a point was decided otherwise, a set text or the wait changed), the text of
the buyer no longer fits the points: the standard message goes, the page says so and still shows the text for copying ("stale"), and the
close is held once, so that the buyer reads what leaves (aid/review/page.py). Once a question went out the text is over (finish): a later
question of the case starts from its own standard message. log.jsonl holds a line for each save and each press on "Standaardtekst".

Order. The text of the buyer goes before the accepted text of the AI service, and that before the standard text.

What may be written. Anything, but the subject keeps the words of the standard one with the order number (kept_words): by these an Outlook
rule finds the reply (section 3.14 of aid/MANUAL.md), and a reply that it does not find is filed nowhere, without a sign. Neither field is
empty (fault). The text leaves the record of the points alone: what was asked is kept as the close made it, beside the text that
went (SentRecord.changed_by_buyer says that the two may differ). A fault in reading the file means that there is no text of the buyer."""
import hashlib
import json
import re
from datetime import datetime
from typing import NamedTuple

from aid.case import Case, _write_json
from aid.messaging import MESSAGES, Message, _append_line, ai_text
from aid.message_texts import cleaned

FOLDER, FILE, LOG = "edited", "text.json", "log.jsonl"
SUBJECT_LIMIT, BODY_LIMIT = 200, 10000


class Own(NamedTuple):
    """What goes out with regard to the text of the buyer: the message, its state ("none": he wrote none; "own": his text goes; "stale": he
    wrote one for other points, so it does not go) and, for the last two, his subject and text."""
    message: Message
    state: str
    subject: str = ""
    body: str = ""


def digest_of(standard: Message) -> str:
    """The sha256 of the subject and the text of a standard message."""
    return hashlib.sha256(json.dumps([standard.subject, standard.body], ensure_ascii=False).encode("utf-8")).hexdigest()


def kept_words(standard: Message) -> str:
    """The words that the subject keeps: those of the standard message without the number of questions behind them."""
    return re.sub(r" \(\d+ [^()]+\)$", "", standard.subject)


def fault(subject: str, body: str, standard: Message) -> str | None:
    """Why a subject and a text cannot be kept in place of the standard message: "subject" or "body" for an empty one, "words" for a subject
    without the words that it keeps (kept_words; in any letter case), "long" for one over its limit; None when they can."""
    if not subject.strip():
        return "subject"
    if not body.strip():
        return "body"
    if len(subject) > SUBJECT_LIMIT or len(body) > BODY_LIMIT:
        return "long"
    return None if re.search(re.escape(kept_words(standard)) + r"(?!\d)", " ".join(subject.split()), re.IGNORECASE) else "words"


def same(message: Message, subject: str, body: str) -> bool:
    """Whether a subject and a text, as they are kept, are those of the message."""
    return (" ".join(subject.split()), cleaned(body)) == (message.subject, cleaned(message.body))


def read(case: Case) -> dict | None:
    """The text of the buyer as it is kept, None when there is none that can still go; while the close runs the one of its start
    (ai_text.as_it_is), which is the one that the page showed."""
    if ai_text.held_as_it_is(case):
        return ai_text.held_own(case)
    try:
        kept = json.loads((case.root / MESSAGES / FOLDER / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    whole = isinstance(kept, dict) and all(isinstance(kept.get(key), str) for key in ("of", "subject", "body"))
    return kept if whole and not kept.get("over") and not kept.get("declined") else None


def save(case: Case, standard: Message, subject: str, body: str, now: datetime) -> None:
    """Keep the subject and the text of the buyer for this standard message. The caller has asked fault, and whether it says something else
    than what goes already (same). OSError when the folder cannot be written."""
    subject, body = " ".join(subject.split()), cleaned(body)
    folder = case.root / MESSAGES / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    _write_json(folder / FILE, {"of": digest_of(standard), "subject": subject, "body": body, "at": now.isoformat(),
                                "standard": {"subject": standard.subject, "body": standard.body}})
    _append_line(folder / LOG, json.dumps({"at": now.isoformat(), "did": "changed", "subject": subject, "body": body}, ensure_ascii=False))


def decline(case: Case, now: datetime) -> None:
    """The buyer chose the standard text: his own goes no more, and the file keeps it. Nothing happens when there is none."""
    kept = read(case)
    if kept is None:
        return
    folder = case.root / MESSAGES / FOLDER
    _write_json(folder / FILE, kept | {"declined": True})
    _append_line(folder / LOG, json.dumps({"at": now.isoformat(), "did": "standard"}))


def finish(case: Case, message_id: str, went: bool) -> None:
    """The question went out as the message with this id, with the text of the buyer (`went`) or, when that no longer fitted, without it: the
    text is over. A fault stops nothing: the message has left."""
    try:
        path = case.root / MESSAGES / FOLDER / FILE
        _write_json(path, json.loads(path.read_text(encoding="utf-8")) | {"over": message_id, "went": went})
    except (OSError, ValueError):
        return


def chosen(case: Case, standard: Message, going: Message) -> Own:
    """What goes out for the question whose standard message is `standard` and that would go as `going` (the standard text, or that of the AI
    service) without a text of the buyer. Never raises."""
    kept = read(case)
    if kept is None:
        return Own(going, "none")
    if kept["of"] != digest_of(standard):
        return Own(going, "stale", kept["subject"], kept["body"])
    return Own(going.model_copy(update={"subject": kept["subject"], "body": kept["body"]}), "own", kept["subject"], kept["body"])
