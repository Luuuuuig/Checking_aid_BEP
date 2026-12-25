"""The plain words of a reason (point 7 of the facts round): one or two sentences under "Uitleg" that say what the reason means and, where
the manual says so, what to do, from the column "In plain words" of the manual's section 2.4. The sentences stand in aid/review/i18n.py as
"reason_help:<reason>", with the same " *" form as "reason:<text>" for a reason that carries a number or a write. A reason without a sentence
shows nothing, never an English text in the Dutch page. A test holds that every reason of the manual's table has its sentence in both
languages. A point of the whole case, which has no field and no line to be named by, has a name of a few words ("point_title:<reason>") over
its reason, and where the label of the reason is longer than the panel needs, a shorter line ("point_line:<reason>"). Nothing here changes a
reason, a label, the digest or the audit record."""
import re
from html import escape

from aid.review.i18n import reason_label

_ID = r"[^\s(),]+_\d{8}T\d{6}(?:_\w+)?"
_CASE = re.compile(rf"\b(?P<word>zaak|case) (?P<ids>{_ID}(?:, {_ID})*)")
_DAY = re.compile(r"_(\d{4})(\d\d)(\d\d)T\d{6}")


def reason_help(reason: str, strings: dict[str, str]) -> str | None:
    """The sentence of a reason in the language of `strings`: that of "reason_help:<reason>", else that of the first key ending in " *"
    whose text the reason begins with; None for a reason without one."""
    if (found := strings.get(f"reason_help:{reason}")) is not None:
        return found
    for key, text in strings.items():
        if key.startswith("reason_help:") and key.endswith(" *") and reason.startswith(key[len("reason_help:"):-1]):
            return text
    return None


def help_html(reason: str, strings: dict[str, str]) -> str:
    """The sentence as a paragraph for the fold of a point; "" without one."""
    found = reason_help(reason, strings)
    return f'<p class="ia-point-help">{escape(found)}</p>' if found else ""


def point_name(reason: str, strings: dict[str, str]) -> str:
    """The name of a point of the whole case in a few words; "" for a reason whose own label is short enough to be it."""
    return reason_label(reason, strings, "point_title") or ""


def point_line(reason: str, strings: dict[str, str]) -> str:
    """What a point says of its reason: the short line where there is one, else its label, and the word of another reason."""
    return reason_label(reason, strings, "point_line") or reason_label(reason, strings) or strings["reason:other"]


def other_case(text: str) -> str | None:
    """The id of the other case that a text names, the first of several; None for a text without one."""
    found = _CASE.search(text)
    return found["ids"].split(", ")[0] if found else None


def by_day(text: str) -> str:
    """The text with the cases that it names called by the day each came in, "de zaak van 23-12-2026", and never by their ids."""
    def named(at: re.Match) -> str:
        days = list(dict.fromkeys("-".join(reversed(one)) for one in _DAY.findall(at["ids"])))
        words = ("de zaak van", "de zaken van") if at["word"] == "zaak" else ("the case of", "the cases of")
        return f"{words[len(at['ids'].split(', ')) > 1]} {', '.join(days)}"
    return _CASE.sub(named, text)
