"""The set texts of the messages to a supplier: which ones the buyer may change, what each may hold, and how a text is filled in (round of
1 January 2027). On the page "Teksten van de vragen" of the settings tab the buyer reads and changes them for each language; the settings
keep what he changed (message_texts: language -> key -> text) and nothing else, so an empty setting means the standard texts of
aid/messaging/sentences.py.

Which. The opening and the closing of a question, the question behind a point about a price, a delivery date, a quantity, a unit, a line
that is missing, a line too many and a delivery term, and the opening and the closing of a reminder. What a point says of the order and the
confirmation (numbers, dates, articles) is no set text: the aid writes it, so that a text of the buyer cannot make it wrong.

Placeholders. A word between braces that the aid fills in. {order}: the order number. {aantal}: "een vraag" or "3 vragen". {termijn}: "3
werkdagen". {naam}: the name of the buyer; a line that holds nothing else goes when no name is set. {datum}: the day or days a question was
sent. An opening without the order number is taken: the subject holds it. A word between braces that a text does not know, and a brace on its
own, are refused when they are saved and when the settings are read.

This module holds no text of a message and imports nothing of the aid, so that aid/settings.py can use it."""
import re

LANGUAGES = ("nl", "en", "de")
# Each key with its placeholders, in the order of the page.
QUESTION = ("opening", "closing")
ASKS = ("ask_price", "ask_delivery_date", "ask_quantity", "ask_unit", "ask_line_missing", "ask_line_extra", "ask_terms")
REMINDER = ("reminder_opening", "reminder_closing")
KEYS = (*QUESTION, *ASKS, *REMINDER)
PLACEHOLDERS = {"opening": ("order", "aantal"), "closing": ("termijn", "naam"), "reminder_opening": ("order", "aantal", "datum"),
                "reminder_closing": ("naam",)}
LIMITS = {"opening": 1500, "closing": 1500, "reminder_opening": 1500, "reminder_closing": 1500}       # letters
ASK_LIMIT = 300
_BRACED = re.compile(r"\{([^{}\n]*)\}")


def cleaned(text: str) -> str:
    """A text as it is kept: the line ends of the browser made one kind, no space at the end of a line, no empty line at its start or end
    and at most one empty line in a row."""
    lines = [line.rstrip() for line in str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def fault(key: str, text: str) -> tuple[str, str] | None:
    """What is wrong with a text for the key, as the name of the fault and the piece it is about; None for a text that can be used. "key": no
    set text has this name; "empty"; "long": longer than its limit, which is the piece; "lines": a question behind a point is one line;
    "word": a word between braces that this text does not know; "brace": a brace on its own."""
    if key not in KEYS:
        return "key", key
    if not text.strip():
        return "empty", ""
    limit = LIMITS.get(key, ASK_LIMIT)
    if len(text) > limit:
        return "long", str(limit)
    if key in ASKS and "\n" in text:
        return "lines", ""
    for word in _BRACED.findall(text):
        if word not in PLACEHOLDERS.get(key, ()):
            return "word", "{" + word + "}"
    left = _BRACED.sub("", text)
    return ("brace", "{" if "{" in left else "}") if "{" in left or "}" in left else None


def checked(value: dict) -> dict:
    """The setting message_texts as it is used: every text cleaned, an empty language left out. ValueError, which names the language and the
    key and never the text, for one that cannot be used."""
    found = {}
    for language, texts in value.items():
        if language not in LANGUAGES:
            raise ValueError(f"{language!r} is no language of the messages ({', '.join(LANGUAGES)})")
        for key, text in texts.items():
            wrong = fault(key, cleaned(text))
            if wrong is not None:
                raise ValueError(f"{language}, {key}: {wrong[0]}" + (f" ({wrong[1]})" if wrong[1] and wrong[0] != "key" else ""))
        if texts:
            found[language] = {key: cleaned(texts[key]) for key in KEYS if key in texts}
    return found


def filled(text: str, **values: str) -> str:
    """The text with its placeholders filled in. A line that holds only placeholders without a value goes."""
    lines = []
    for line in text.split("\n"):
        put = _BRACED.sub(lambda found: values.get(found[1], found[0]), line)
        if put.strip() or not line.strip():
            lines.append(put.rstrip())
    return "\n".join(lines).strip()
