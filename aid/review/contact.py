"""Who helps the buyer: the one function that puts the contact of the settings (help_contact) in place of "de onderzoeker" and "the
researcher" in the page's sentences. It does not import the page library.

named(text, contact) is that function: it changes the two phrases wherever a sentence holds them and returns every other text as it is,
and every text as it is while there is no contact, so that while help_contact is empty each sentence is what the printed books quote.
The sentences of the page are looked up in STRINGS (aid/review/i18n.py), whose table of each language is a Named dict: a lookup of a
key whose text holds one of the phrases goes through named() with the contact in use, which the page and the runner set when they read
the settings (use). The contact in use is one value of the process; a table that is copied (dict(strings)) gives the plain texts.
"""
import re
import threading

_LOCK = threading.Lock()
_CONTACT: str | None = None
# "de onderzoeker" (any capital) and "the researcher", and the "uw beheerder" and "your administrator" of the newer texts: the contact
# stands in place of the whole phrase.
_PHRASE = re.compile(r"\b(?:de onderzoeker|the researcher|uw beheerder|your administrator)\b", re.IGNORECASE)


def use(contact: str | None) -> None:
    """Set the contact the sentences name from now on: the trimmed text, or None for an empty one (the sentences then stay as they were)."""
    global _CONTACT
    text = contact.strip() if isinstance(contact, str) else ""
    with _LOCK:
        _CONTACT = text or None


def current() -> str | None:
    """The contact in use, or None."""
    return _CONTACT


def named(text: str, contact: str | None) -> str:
    """The text with "de onderzoeker" or "the researcher" replaced by the contact; the text as it is when there is no contact or no such
    phrase."""
    return _PHRASE.sub(lambda _: contact, text) if contact else text


class Named(dict):
    """The strings of one language: a dict whose lookups give the text through named() with the contact in use. Only the keys whose text
    holds one of the two phrases are looked at (found once, when the table is made); every other lookup is a plain lookup."""

    def __init__(self, strings: dict[str, str]):
        super().__init__(strings)
        self._held = frozenset(key for key, text in strings.items() if isinstance(text, str) and _PHRASE.search(text))

    def __getitem__(self, key):
        text = super().__getitem__(key)
        return named(text, _CONTACT) if key in self._held and _CONTACT else text

    def get(self, key, default=None):
        return self[key] if key in self else default
