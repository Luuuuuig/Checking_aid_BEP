"""The facts of the points of a case, ready for the decision panel: one entry for each language and each review item, built once when a
case is shown (build) from the modules of the facts round, each of which is pure and tested on its own (aid/review/size_facts.py,
line_facts.py, model_notes.py, verdict.py, effects.py, done_notes.py, reason_words.py). This module imports no page library.

What a point shows without opening anything is at most one line of facts (Rendered.facts), the AI service's note where it is the reason or
asks for a check (Rendered.note), the line of what the aid would have done without a rule of the whole case (Rendered.verdict), and, once a
choice is made, one line of what closing will do (aid/review/effects.py, shown by the page). Everything else is in the one closed fold
"Uitleg" of the point (Rendered.fold). A fault in any part leaves that part out: a point then shows what it showed before, never a fault of the page."""
from html import escape
from typing import NamedTuple

from aid.case import Case
from aid.comparison import Uncompared
from aid.review import done_notes, line_facts, model_notes, reason_words, size_facts, verdict
from aid.review.facts_data import CaseData, load_data, shown
from aid.review.i18n import STRINGS
from aid.safe_mode import ASKS_CHECK, asks_for_a_check

LANGUAGES = ("nl", "en")


class Rendered(NamedTuple):
    """The facts of one point in one language; every text is plain, and escaped where the page makes HTML of it, except `fold`,
    whose parts are HTML already."""
    doc_value: str | None = None                 # the value the supplier states, when the comparison rounded it
    facts: str = ""                              # the one line of facts
    verdict: str = ""                            # what the aid would have done without the rule of the whole case
    note: str = ""                               # HTML: the AI service's note, where it is the reason or asks for a check
    fold: tuple[str, ...] = ()                   # HTML parts of the fold "Uitleg"


class Built(NamedTuple):
    """The facts of a case: those of each point by language and item id, and the HTML above the points by language."""
    points: dict[str, dict[str, Rendered]]
    above: dict[str, str]


def build(case: Case, settings=None) -> Built:
    """The facts of each review item of the case, by language and item id, and what stands above the points; empty for a case whose
    records cannot be read."""
    data = load_data(case)
    if data is None:
        return Built({}, {})
    try:
        words, form = model_notes.read_words(case), model_notes.form_of(case)
    except Exception:
        words, form = None, []
    said = {language: (verdict.verdicts(data, settings, STRINGS[language], language) if settings is not None else {}) for language in LANGUAGES}
    points = {language: {item_id: _one(data, item_id, language, words, form, said[language].get(item_id, "")) for item_id in data.items}
              for language in LANGUAGES}
    above = {}
    for language in LANGUAGES:
        try:
            above[language] = _above(data, words, form, language)
        except Exception:
            above[language] = ""
    return Built(points, above)


def _mismatch(data: CaseData, texts: list[str], form: list[dict], strings: dict[str, str], language: str) -> str:
    """The line that names the amounts of the AI service that stand nowhere in the comparison; "" for none."""
    found = model_notes.amounts_not_in_comparison(data, texts, form)
    if not found:
        return ""
    values = ", ".join(shown(amount, language) for amount in found)
    return f'<p class="ia-model-mismatch">{escape(strings["model_mismatch" if len(found) == 1 else "model_mismatch_many"].format(values=values))}</p>'


def _above(data: CaseData, words: model_notes.Words | None, form: list[dict], language: str) -> str:
    """What stands above the points: the free answer of the AI service in one closed fold."""
    strings = STRINGS[language]
    done = ""
    try:
        lines = done_notes.done_lines(data, strings, language)
        done = (f'<div class="ia-done"><p><strong>{escape(strings["done_title"])}</strong></p><ul>'
                f'{"".join(f"<li>{escape(line)}</li>" for line in lines)}</ul></div>') if lines else ""
    except Exception:
        done = ""
    if words is None or not words.free:
        return done
    title = strings["model_free_title"].format(n=words.free_words)
    return done + (f'<details class="ia-point-model ia-model-free"><summary>{escape(title)}</summary>'
            f'<div lang="en" class="ia-model-text">{escape(words.free)}</div>{_mismatch(data, [words.free], form, strings, language)}</details>')


def _note_html(data: CaseData, said: str | None, finding, words: model_notes.Words | None, form: list[dict], strings: dict[str, str],
               language: str) -> tuple[str, bool]:
    """The note of the AI service on a point as HTML, and whether it stands open: where it is the reason (an uncompared match that is uncertain)
    or asks for a check (asks_for_a_check of aid/safe_mode.py), since the buyer reads a doubt before deciding. A point whose reason (`said`)
    quotes the note already, that of rule S07, gets only the line on an amount that stands nowhere."""
    note = model_notes.note_of(words, finding.po_line_ids, finding.doc_line_ids) if finding is not None else ""
    if not note:
        return "", False
    if (said or "").startswith(f"{ASKS_CHECK}: "):
        return _mismatch(data, [note], form, strings, language), True
    number = next((one for one in [*finding.doc_line_ids, *finding.po_line_ids] if one), "?")
    title = strings["model_note_title"].format(line=number)
    seen = isinstance(finding, Uncompared) and finding.reason == "match uncertain" or asks_for_a_check(note)
    html = (f'<div class="ia-point-model"><span class="ia-model-title">{escape(title)}</span>'
            f'<div lang="en" class="ia-model-text">{escape(note)}</div>{_mismatch(data, [note], form, strings, language)}</div>')
    return html, seen


def _one(data: CaseData, item_id: str, language: str, words=None, form=(), said: str = "") -> Rendered:
    """The facts of one item; a part that fails is left out."""
    strings = STRINGS[language]
    facts, doc_value, fold, note = "", None, [], ""
    try:
        if help_html := reason_words.help_html(data.items[item_id][0].reason, strings):
            fold.append(help_html)
    except Exception:
        pass
    try:
        if (size := size_facts.size_of(data, item_id, strings, language)) is not None:
            facts, doc_value = size.line, size.doc_value
            fold += [f"<p>{escape(line)}</p>" for line in size.fold]
    except Exception:
        pass
    try:
        if (lines := line_facts.lines_of(data, item_id, strings, language)) is not None:
            facts = facts or lines.sentence
            fold += [lines.html] if lines.html else []
    except Exception:
        pass
    try:
        html, seen = _note_html(data, data.items[item_id][0].reason, data.items[item_id][1], words, list(form), strings, language)
        if html and seen:
            note = html
        elif html:
            fold.append(html)
    except Exception:
        pass
    return Rendered(doc_value=doc_value, facts=facts, verdict=said, note=note, fold=tuple(fold))


def fold_html(parts: tuple[str, ...], strings: dict[str, str]) -> str:
    """The one closed fold of a point, "Uitleg", of its parts; "" without parts."""
    return f'<details class="ia-point-fold"><summary>{escape(strings["fold_title"])}</summary>{"".join(parts)}</details>' if parts else ""
