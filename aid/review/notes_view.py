"""What the review page shows of the notes of a case (aid/readers/notes.py), without the page library, so that it is tested without a page.

The page calls these functions and shows what they give; it changes no route, no status and no message by them. A note is a sentence of the
confirmation outside its lines that a buyer wants to know (bank details, a surcharge, a minimum order value, prices that are not binding, prepayment,
a delivery address, a reservation on delivery, a sentence to a program) or, as a milder kind without a warning, freight and packing words.
- case_notes(case_root, language): the notes of one case as NoteView, from its step 02_notes.json; none for a case without the file, with a file
  that cannot be read, and for an entry that is no note of a kind the module knows.
- notes_markdown(notes, language): the block above the points of a case and at a closed case, in Markdown, its text escaped; "" for none.
- row_text(case_root, language) and row_texts(cases_root, case_ids, language): the short text for a row of a list ("Let op: bankgegevens op de
  bevestiging"), for one case and for the cases named, by case id; "" and no entry for a case without notes.
Only news is shown: a note whose sentence an earlier confirmation of the supplier had ("seen_in" in the record) is shown nowhere. A sentence longer than
SHOWN characters is cut with an ellipsis, its whole text in a title (tooltip) of the line; the block does not grow with a long sentence. The column
"Opmerking" of the list   "In Exact invoeren" calls row_text with the root of the case.
A fault of the reading means no note: these only add something to the page, never a fault of it.
"""
import json
import re
from html import escape
from pathlib import Path
from typing import NamedTuple

from aid.readers.notes import NOTES_STEP, SHORT, short_text
from aid.review.i18n import STRINGS


LINKED_STEP, ELSEWHERE_NOTE = "06_linked.json", "elsewhere"
_LINKED = ("elsewhere", "held_for")              # the notes of aid/linked.py: whole sentences of their own, no quote and no warning
SHOWN = 140                                      # the characters of a sentence shown on the page; the whole text stands in a title


class NoteView(NamedTuple):
    """A note as the page shows it: its kind, the label of the kind in the language, the sentence as printed and whether it is a warning."""
    kind: str
    label: str
    text: str
    warn: bool


def case_notes(case_root: Path, language: str) -> list[NoteView]:
    """The notes of the case in the folder `case_root` (see the module docstring), with what other documents of the order hold for it
    first."""
    return [*_linked_notes(case_root, language), *_confirmation_notes(case_root, language)]


def _linked_notes(case_root: Path, language: str) -> list[NoteView]:
    """What step 06_linked.json says of lines that stand on another case (aid/linked.py): answered by it, or held back for it."""
    try:
        step = json.loads((Path(case_root) / "steps" / LINKED_STEP).read_text(encoding="utf-8"))
        texts = [elsewhere_text(step, language), held_text(step, language)]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []
    return [NoteView(kind, text, "", False) for kind, text in zip(("elsewhere", "held_for"), texts) if text]


def elsewhere_text(step: dict, language: str) -> str:
    """"De andere regel staat op de bevestiging van zaak X." for a case whose missing lines another document holds; "" else."""
    held = step.get(ELSEWHERE_NOTE)
    if not held:
        return ""
    strings = STRINGS[language]
    return strings["linked_elsewhere_one" if len(held["lines"]) == 1 else "linked_elsewhere_many"].format(case=", ".join(held["cases"]))


def held_text(step: dict, language: str) -> str:
    """"Regel 2 staat op het document van zaak X." for a case that held a line back for a later document of the pass; "" else."""
    held = step.get("held_for")
    if not held:
        return ""
    cases = ", ".join(dict.fromkeys(entry["case"] for entry in held))
    lines = ", ".join(dict.fromkeys(entry["line"] for entry in held))
    strings = STRINGS[language]
    return strings["linked_held_one" if "," not in lines else "linked_held_many"].format(line=lines, case=cases)


def _confirmation_notes(case_root: Path, language: str) -> list[NoteView]:
    """The notes of step 02_notes.json."""
    try:
        records = json.loads((Path(case_root) / "steps" / NOTES_STEP).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(records, list):
        return []
    strings, found = STRINGS[language], []
    for record in records:
        if isinstance(record, dict) and record.get("kind") in SHORT and isinstance(record.get("text"), str) and not record.get("seen_in"):
            found.append(NoteView(record["kind"], strings[f"note_kind:{record['kind']}"], record["text"], record.get("warn") is not False))
    return found


def notes_markdown(notes: list[NoteView], language: str) -> str:
    """The block of notes above the points of a case, "**Let op: ...**" and a line for each note, its label (a whole sentence needs no
    colon) and its sentence escaped; "" for none."""
    said = [_escaped(note.label) for note in notes if note.kind in _LINKED]
    lines = [f"- {note.label}{' ' if note.label.endswith('.') else ': '}{_cut(note.text)}" for note in notes if note.kind not in _LINKED]
    if lines:
        lines = [f"**{STRINGS[language]['note_header']}**", "", *lines]
    return "\n\n".join(part for part in ("\n\n".join(said), "\n".join(lines)) if part)


def row_text(case_root: Path, language: str) -> str:
    """The short text for a row of a list for the case in `case_root`; "" for a case without notes."""
    notes = case_notes(case_root, language)
    said = " ".join(note.label for note in notes if note.kind in _LINKED)
    short = short_text([note.kind for note in notes if note.kind not in _LINKED], language)
    return " ".join(part for part in (said, short) if part)


def row_texts(cases_root: Path, case_ids: list[str], language: str) -> dict[str, str]:
    """The short text of each case among `case_ids` (folders under `cases_root`) that has notes, by case id; a name that is no folder name is passed over."""
    found = {}
    for case_id in dict.fromkeys(case_ids):
        if isinstance(case_id, str) and case_id and Path(case_id).name == case_id and case_id not in (".", "..") and (
                text := row_text(Path(cases_root) / case_id, language)):
            found[case_id] = text
    return found


def _cut(text: str) -> str:
    """A sentence for the block: escaped, and when it is longer than SHOWN characters cut with an ellipsis in a span whose title holds the whole text."""
    whole = " ".join(text.split())
    if len(whole) <= SHOWN:
        return _escaped(whole)
    return f'<span title="{escape(whole, quote=True)}">{_escaped(whole[:SHOWN - 1].rstrip())}…</span>'


def _escaped(text: str) -> str:
    """A sentence of a document as Markdown that shows it as it is: no markup, no HTML."""
    return re.sub(r"([\\`*_{}\[\]<>()#+!|~])", r"\\\1", " ".join(text.split()))
