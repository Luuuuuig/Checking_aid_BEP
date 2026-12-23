"""The replies of the suppliers that are filed with a case, as the review page shows them above its decisions (row 4.42 of the table
of P31, "the supplier answered"). It does not import the page library, so that it is tested on its own (aid/tests/test_review.py).

file_answer of aid/pipeline.py files an e-mail that answers a question of the aid under <case root>/messages/replies/ (file_reply of
aid/messaging), and the case comes back to the buyer with the item "supplier answered: read the reply". Until P31 the page showed
nothing of the reply itself, and the buyer read it in his mailbox. replies_of gives the replies of a case for the view of the page
(aid/review/app.py, CaseView.replies), and replies_html of aid/review/page.py draws them.

A reply (Reply) is what the buyer needs to read it: who sent it, when, what it says and what it carries. The e-mail is read with the
standard library's e-mail parser and its default policy. Its sender is its From as the parser decodes it ("Name <address>"). Its time
is its Date in the local time of this PC, and, for an e-mail with no Date that can be read, the time the aid filed it (the time the
audit record of the case notes for it, else the time its file was last changed, as aid/messaging tells when a reply came in). Its
text is the plain text part; an e-mail with none, or one whose plain text part holds nothing but blank space, gives the HTML part,
turned into plain text (plain_text) without any tag; the text is cut at REPLY_CHARS characters, the "…" of a cut text among them.
Its attachments are named as the parser names them (iter_attachments and get_filename, which decode a name in an RFC 2047 or
RFC 2231 form), without the pictures that the body shows from inside the e-mail (inline, with a Content-ID: a signature's logo) and
without a part that has no name. An e-mail that is nothing but one attachment names it.

A file that cannot be read gives a Reply that says so (readable is False), with nothing of the file but its name and, for its place
among the others, the time it was filed: a file with no header at all (it is no e-mail), a file that cannot be opened (another
program holds it at the moment) and an e-mail whose text cannot be got. Reading never raises into the page: an e-mail comes from
outside, and a fault of one never hides the others or the case. The same holds for what the parser cannot make of a single header
(the sender, the date) or of the names of the attachments: those fields stay empty and the reply is still read. A text in a
character set that Python does not know is read as UTF-8, with the replacement mark where that fails.

The replies are given newest first, by the time of each, then by the later file name first. Only the folder replies/ counts: an
automatic message, a bounce and a message of the aid's own side are filed in folders of their own and are no reply of the supplier.

Nothing of an e-mail is trusted: the page shows every text of a reply as text (html.escape, in a block that keeps its line breaks),
never as Markdown or as HTML. Besides that, each text that this module gives has its control characters taken out (but the tab and
the line break), the marks that turn the direction of a text, with which a name such as "fdp.exe" can be made to read "exe.pdf", and
any lone surrogate, which no page can send to a browser.
"""
import re
from datetime import datetime
from email import message_from_bytes, policy
from email.message import EmailMessage
from html.parser import HTMLParser
from pathlib import Path

from pydantic import BaseModel

from aid.case import Case
from aid.messaging import MESSAGES, REPLIES, _filed, _filing_times, kept_text, named_ids, sent_questions

REPLY_CHARS = 4000                               # the most characters of a reply's text that the page shows, the "…" of a cut text among them
ELLIPSIS = "…"
# What is taken out of every text of an e-mail: the control characters but the tab and the line break, the marks that turn the
# direction of a text (the Arabic letter mark, the left-to-right and right-to-left marks, the embeddings and overrides, the isolates)
# and the lone surrogates that a byte of a name or a header that is no text leaves behind, which the page could not send to a browser.
_UNSAFE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\ud800-\udfff]")
# The tags of an HTML part by what they do to its text (plain_text): the content of a tag of _LEFT_OUT is no text of the page; a
# tag of _PARAGRAPHS has a blank line around it, a tag of _LINES a line break, and a cell of _CELLS ends with two spaces before the next.
_LEFT_OUT = frozenset({"script", "style", "title", "template", "noscript"})
_PARAGRAPHS = frozenset({"p", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre", "table", "ul", "ol", "dl"})
_LINES = frozenset({"div", "li", "tr", "dt", "dd", "caption", "hr", "section", "article", "header", "footer", "nav", "aside", "main",
                    "form", "fieldset", "figure", "figcaption", "address"})
_CELLS = frozenset({"td", "th"})


class Reply(BaseModel):
    """One reply of a supplier as the page shows it (see the module docstring)."""
    file: str                                    # the name of the filed e-mail in messages/replies/
    readable: bool = True                        # False when the e-mail cannot be read: its sender, text and attachments are then empty
    sender: str = ""                             # its From as the parser decodes it, on one line; "" when it has none that can be read
    at: datetime | None = None                   # when it was sent, else when it was filed, in local time without a zone; None when unknown
    text: str = ""                               # its plain text, cut at REPLY_CHARS characters; "" when it holds none
    attachments: list[str] = []                  # the names of its attachments, in the order they stand in the e-mail
    question: str = ""                           # the text of the question it answers, as it was sent (messages/text/), cut like a reply; "" when none
    question_at: datetime | None = None          # when that question was sent, in local time without a zone


def replies_of(case: Case) -> list[Reply]:
    """The replies filed with the case, newest first (see the module docstring); none for a case that has no folder of replies or
    whose folder cannot be listed."""
    folder = case.root / MESSAGES / REPLIES
    try:
        paths = [path for path in folder.iterdir() if path.is_file()]
    except OSError:
        return []
    filed = _filing_times(case.root / MESSAGES)
    replies = [_with_question(case, path, read_reply(path, filed.get((REPLIES, path.name)))) for path in paths]
    return sorted(replies, key=lambda reply: (reply.at or datetime.min, reply.file), reverse=True)


def _with_question(case: Case, path: Path, reply: Reply) -> Reply:
    """The reply with the question it answers: the first message id it names that is a question of the case, and the text kept for
    that question (aid/messaging, keep_text). Never raises: a case without a kept text (an older case) shows nothing of it."""
    try:
        asked = {question.message_id: question for question in sent_questions(case.root / MESSAGES)}
        found = next((asked[name] for name in named_ids(path) if name in asked), None)
        kept = kept_text(case, found.message_id) if found is not None else None
        if found is None or kept is None:
            return reply
        text = _tidy(f"{kept[0]}\n\n{kept[1]}")
        text = text if len(text) <= REPLY_CHARS else text[:REPLY_CHARS - len(ELLIPSIS)] + ELLIPSIS
        return reply.model_copy(update={"question": text, "question_at": _local(datetime.fromisoformat(found.sent_at))})
    except Exception:
        return reply


def read_reply(path: Path, noted: str | None = None) -> Reply:
    """The reply that the e-mail file at `path` holds (see the module docstring). `noted` is the time the audit record of the case
    notes for the file, as the audit holds it (an ISO time), which the time of the reply falls back on when the e-mail has no Date,
    and, when it has none either, the time the file was last changed. Never raises."""
    filed = _time_filed(path, noted)
    try:
        mail = message_from_bytes(path.read_bytes(), policy=policy.default)
        if not mail.keys():                      # not a line of a header: the file is no e-mail, whatever it holds
            return Reply(file=_line(path.name), readable=False, at=filed)
        text = _text(mail)
    except Exception:                            # a file held by another program, or an e-mail that the parser cannot take apart
        return Reply(file=_line(path.name), readable=False, at=filed)
    return Reply(file=_line(path.name), sender=_sender(mail), at=_time_sent(mail) or filed, text=text, attachments=_attachments(mail))


def plain_text(markup: str) -> str:
    """The text of an HTML part as plain text, without any tag: what stands between the tags, a line break where a page would break
    its line (a line break, a block such as a division, a list item or a table row) and a blank line around a paragraph, a heading, a
    list or a table, a cell of a table ended by two spaces, the layout of a pre block as it stands, everything else with its white
    space folded as a page folds it. Nothing of a script, a style, a title or a template is text, and a link or a picture gives
    only its text. A character reference stands for the character it names, so that "&lt;b&gt;" is the text "<b>", which stays
    text. Runs of blank lines become one, and blank lines at either end go."""
    flattener = _Flattener()
    flattener.feed(markup)
    flattener.close()
    return _tidy(flattener.text)


class _Flattener(HTMLParser):
    """Collects the text of an HTML part for plain_text. A break that a tag asks for is kept until the next text comes, so that
    breaks that follow one another (the end of a list item and the start of the next) are one, and none stands at either end."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.text = ""                           # what is collected
        self.breaks = 0                          # the line breaks the next text starts with: 1 a new line, 2 a blank line
        self.gap = False                         # a cell has ended: the next text on its line stands two spaces after it
        self.left_out: str | None = None         # the tag whose content is left out until its end tag
        self.verbatim = 0                        # how many pre blocks are open

    def handle_starttag(self, tag, attrs):
        if self.left_out is not None:
            return
        if tag in _LEFT_OUT:
            self.left_out = tag
        elif tag == "br":
            self.breaks += 1
        elif tag in _PARAGRAPHS:
            self.breaks = max(self.breaks, 2)
        elif tag in _LINES:
            self.breaks = max(self.breaks, 1)
        if tag == "pre":
            self.verbatim += 1

    def handle_endtag(self, tag):
        if self.left_out is not None:
            if tag == self.left_out:
                self.left_out = None
            return
        if tag in _PARAGRAPHS:
            self.breaks = max(self.breaks, 2)
        elif tag in _LINES:
            self.breaks = max(self.breaks, 1)
        elif tag in _CELLS:
            self.gap = True
        if tag == "pre":
            self.verbatim = max(0, self.verbatim - 1)

    def handle_data(self, data):
        if self.left_out is not None:
            return
        text = data if self.verbatim else re.sub(r"\s+", " ", data)
        if not self.verbatim and (self.breaks or self.gap or not self.text or self.text[-1] in " \n"):
            text = text.lstrip(" ")              # no space at the start of a line or after a space
        if not text:
            return
        if self.text and self.breaks:
            self.text += "\n" * min(self.breaks, 2)
        elif self.text and self.gap:
            self.text += "  "
        self.breaks, self.gap = 0, False
        self.text += text


def _text(mail: EmailMessage) -> str:
    """The text of the e-mail, cut: its plain part, else its HTML part as plain text (the plain part counts as none while it holds
    nothing but blank space). A fault of the e-mail's structure raises, which read_reply takes for a reply that cannot be read."""
    part = mail.get_body(preferencelist=("plain",))
    text = _decoded(part) if part is not None else ""
    if not text.strip():
        part = mail.get_body(preferencelist=("html",))
        text = plain_text(_decoded(part)) if part is not None else ""
    text = _tidy(text)
    return text if len(text) <= REPLY_CHARS else text[:REPLY_CHARS - len(ELLIPSIS)] + ELLIPSIS


def _decoded(part: EmailMessage) -> str:
    """The text of a text part in the character set it names; in UTF-8, with the replacement mark where that fails, when Python does
    not know that character set."""
    try:
        return part.get_content()
    except LookupError:
        return (part.get_payload(decode=True) or b"").decode("utf-8", errors="replace")


def _tidy(text: str) -> str:
    """A text with its line ends as line breaks, its unsafe characters out, no space at the end of a line, one blank line for any
    run of them and none at either end."""
    text = _UNSAFE.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(line.rstrip() for line in text.split("\n"))).strip("\n")


def _line(text: str) -> str:
    """A name or an address on one line: its unsafe characters out, and its white space, line breaks included, as single spaces."""
    return " ".join(_UNSAFE.sub("", text).split())


def _sender(mail: EmailMessage) -> str:
    """The From of the e-mail on one line; "" when it has none or the parser cannot make sense of it."""
    try:
        return _line(str(mail["From"] or ""))
    except Exception:                            # a header that the parser cannot take apart
        return ""


def _time_sent(mail: EmailMessage) -> datetime | None:
    """The Date of the e-mail in the local time of this PC; None when it has none, when it is no date, or when this PC cannot give it
    in its local time (a year before 1970 on Windows)."""
    try:
        moment = getattr(mail["Date"], "datetime", None)
        return _local(moment) if moment is not None else None
    except Exception:                            # a header that the parser cannot take apart, or a date that has no local time
        return None


def _time_filed(path: Path, noted: str | None) -> datetime | None:
    """When the aid filed the e-mail (aid/messaging, _filed) in the local time of this PC; None when that cannot be told."""
    try:
        return _local(_filed(path, noted))
    except (OSError, ValueError, OverflowError):
        return None


def _local(moment: datetime) -> datetime:
    """The time in the local time of this PC, without a zone; a time without a zone is local time already."""
    return moment.astimezone().replace(tzinfo=None) if moment.utcoffset() is not None else moment


def _attachments(mail: EmailMessage) -> list[str]:
    """The names of the attachments of the e-mail (see the module docstring); none when the parser cannot take its parts apart."""
    try:
        parts = [mail] if not mail.is_multipart() and mail.is_attachment() else list(mail.iter_attachments())
        names = [_line(part.get_filename() or "") for part in parts if not _embedded(part)]
    except Exception:                            # a part that the parser cannot take apart
        return []
    return [name for name in names if name]


def _embedded(part: EmailMessage) -> bool:
    """Whether the part is a picture of the body that stands inside the e-mail (inline, with a Content-ID), which is no attachment."""
    return part.get_content_disposition() == "inline" and part["Content-ID"] is not None
