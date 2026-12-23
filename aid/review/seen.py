"""What is shown is what is sent (finding 5 of the second reader of the messages round): the review page keeps, for each browser window, a
digest of the subjects and texts of the messages that its preview shows, and a close that would now send another text sends nothing,
draws the preview again and says so; a second press sends.

Rules. The messages are made by the code that sends them (outgoing_messages of aid/review/close.py and, with the text of the AI service,
ai_message.chosen). Only subjects and texts count: not the time of day, a Message-ID or a token, which stand in neither. A case whose
preview was never drawn in this window is not held up, and neither is a close that would send no message. The page keeps the digests in
its memory, a dict for each browser window (Windows, by the session of the request), so that no handler gets another input for it."""
import hashlib
import json

from aid.case import Case
from aid.messaging import Message
from aid.pipeline import Deps
from aid.review import ai_message
from aid.review.close import Outgoing, outgoing_messages


WINDOWS_KEPT = 200          # browser windows; beyond it the oldest is forgotten (its next close is then not held up)


class Windows:
    """For each browser window its store: case id to the digest of the preview drawn last."""

    def __init__(self):
        self.stores: dict[str, dict] = {}

    def here(self) -> dict | None:
        """The store of the window whose request is being answered; None outside a request."""
        from gradio.context import LocalContext     # late: the page command names gradio's temporary folder before it is imported
        session = getattr(LocalContext.request.get(None), "session_hash", None)
        if not session:
            return None
        if session not in self.stores and len(self.stores) >= WINDOWS_KEPT:
            self.stores.pop(next(iter(self.stores)), None)
        return self.stores.setdefault(session, {})


def messages(case: Case, deps: Deps, outgoing: list[Outgoing] | None = None) -> list[Message]:
    """The messages that closing the case would send now, as the preview shows them."""
    outgoing = outgoing_messages(case, deps) if outgoing is None else outgoing
    if not ai_message.on(deps.settings):
        return [one.message for one in outgoing]
    return [chosen.message for _, chosen in ai_message.chosen(case, deps, outgoing)]


def digest(sent: list[Message]) -> str:
    """The sha256 of the subjects and texts of the messages, in their order."""
    data = json.dumps([[message.subject, message.body] for message in sent], ensure_ascii=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def drawn(held: dict, case_id: str, sent: list[Message]) -> None:
    """The preview of the case was drawn with these messages."""
    held[case_id] = digest(sent)


def differs(held: dict, case_id: str, sent: list[Message]) -> bool:
    """Whether the preview drawn for the case shows other messages than these; False when none was drawn."""
    return case_id in held and held[case_id] != digest(sent)
