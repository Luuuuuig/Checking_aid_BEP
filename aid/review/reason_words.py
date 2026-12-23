"""The plain words of a reason (point 7 of the facts round): one or two sentences under "Uitleg" that say what the reason means and, where
the manual says so, what to do, from the column "In plain words" of the manual's section 2.4. The sentences stand in aid/review/i18n.py as
"reason_help:<reason>", with the same " *" form as "reason:<text>" for a reason that carries a number or a write. A reason without a sentence
shows nothing, never an English text in the Dutch page. A test holds that every reason of the manual's table has its sentence in both
languages. Nothing here changes a reason, a label, the digest or the audit record."""
from html import escape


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
