"""What the review page shows of the notes of a case (aid/readers/notes.py), without the page library, so that it is tested without a page.

The page calls these functions and shows what they give; it changes no route, no status and no message by them. A note is a sentence of the
confirmation outside its lines that a buyer wants to know (bank details, a surcharge, a minimum order value, prices that are not binding, prepayment,
a delivery address, a reservation on delivery, a sentence to a program) or, as a milder kind without a warning, freight and packing words.
- case_notes(case_root, language): the notes of one case as NoteView, from its step 02_notes.json; none for a case without the file, with a file
  that cannot be read, and for an entry that is no note of a kind the module knows.
- notes_html(notes, language, cases_root): what stands above the points of a case: one notice with the gravest note open and the others behind a
  press, and in a quiet line what another document of the order holds; "" for none.
- row_text(case_root, language) and row_texts(cases_root, case_ids, language): the short text for a row of a list ("Let op: bankgegevens op de
  bevestiging"), for one case and for the cases named, by case id; "" and no entry for a case without notes.
Only news is shown: a note whose sentence an earlier confirmation of the supplier had ("seen_in" in the record) is shown nowhere. A sentence longer than
SHOWN characters is cut with an ellipsis, its whole text in a title (tooltip) of the line; the notice does not grow with a long sentence. The column
"Opmerking" of the list "In Exact invoeren" calls row_text with the root of the case.
A fault of the reading means no note: these only add something to the page, never a fault of it.
"""
import json
from collections.abc import Iterable
from html import escape
from pathlib import Path
from typing import NamedTuple

from aid.readers.notes import NOTES_STEP, SHORT, short_text
from aid.review.i18n import STRINGS
from aid.review.point_facts import case_link
from aid.review.reason_words import by_day, other_case
from aid.review.rows import ICONS


LINKED_STEP, ELSEWHERE_NOTE = "06_linked.json", "elsewhere"
_LINKED = ("elsewhere", "held_for")              # the notes of aid/linked.py: whole sentences of their own, no quote and no warning
SHOWN = 100                                      # the characters of a sentence shown on the page; the whole text stands in a title
ORDER = ("bank_other", "bank", "instruction", "payment", "address", "price_not_binding", "partial", "minimum", "surcharge", "freight")   # the gravest first
OPEN = ("bank_other", "bank")                    # never behind a press: another account number is money, or fraud
GRAVE = (*OPEN, "instruction", "payment")        # a notice with one of these asks for attention; any other only says so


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


def notes_html(notes: list[NoteView], language: str, cases_root: Path) -> str:
    """The notes above the points of a case, in the language: one notice that says them in the order of ORDER, the first open and the others,
    except those on a bank account, behind "Nog 2 op de bevestiging"; its name for a screen reader says that they stand outside the lines.
    Under it a quiet line for lines that stand on another document of the order, with the way to that case. "" for none."""
    strings = STRINGS[language]
    said = sorted((note for note in notes if note.kind not in _LINKED), key=lambda note: ORDER.index(note.kind) if note.kind in ORDER else len(ORDER))
    shown = [note for at, note in enumerate(said) if at == 0 or note.kind in OPEN]
    rest = [note for note in said if note not in shown]
    more = (f'<details class="ia-more-notes"><summary>{escape(strings["note_more"].format(n=len(rest)))}</summary>'
            f'{"".join(_note(note, strings) for note in rest)}</details>') if rest else ""
    tone = "attention" if any(note.kind in GRAVE for note in said) else "info"
    box = (f'<section class="ia-notes tone-{tone}" aria-label="{escape(strings["note_header"].rstrip(":"), quote=True)}">{ICONS[tone]}'
           f'<div>{"".join(_note(note, strings) for note in shown)}{more}</div></section>') if said else ""
    return box + "".join(f'<p class="ia-note-linked">{escape(by_day(note.label))} {case_link(cases_root, other_case(note.label))}</p>'
                         for note in notes if note.kind in _LINKED)


def _note(note: NoteView, strings: dict[str, str]) -> str:
    """One note of the notice: its kind in bold, what to do with it where that is known, and the sentence as printed."""
    todo = strings.get(f"note_do:{note.kind}", "")
    return f'<p><b>{escape(note.label)}</b>{f" {escape(todo)}" if todo else ""} <q>{_cut(note.text)}</q></p>'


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


def first_kinds(cases_root: Path, case_ids: Iterable[str]) -> dict[str, str]:
    """The kind of the gravest note of each case that row_texts names, by case id; "linked" for one that only another document of the order says
    something about."""
    found = {case_id: [note.kind for note in case_notes(Path(cases_root) / case_id, "nl") if note.kind not in _LINKED] for case_id in case_ids}
    return {case_id: min(kinds, key=lambda kind: ORDER.index(kind) if kind in ORDER else len(ORDER)) if kinds else "linked" for case_id, kinds in found.items()}


def _cut(text: str) -> str:
    """A sentence of a document, escaped, and when it is longer than SHOWN characters cut with an ellipsis in a span whose title holds the whole text."""
    whole = " ".join(text.split())
    if len(whole) <= SHOWN:
        return escape(whole)
    return f'<span title="{escape(whole, quote=True)}">{escape(whole[:SHOWN - 1].rstrip())}…</span>'
