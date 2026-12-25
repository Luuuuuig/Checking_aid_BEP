"""The facts of the points of a case, ready for the decision panel: one entry for each language and each review item, built once when a
case is shown (build) from the modules of the facts round, each of which is pure and tested on its own (aid/review/size_facts.py,
line_facts.py, model_notes.py, verdict.py, effects.py, done_notes.py, reason_words.py). This module imports no page library.

What a point shows without opening anything: the line under its name (Rendered.reason: the limit that the difference passes, what the aid
would have done for a new or marked supplier, or the finding's own reason where the reason of the whole case stands above the points), the
size of the difference (Rendered.facts), the sum of a line that could not be compared (Rendered.total), the AI service's note where it is the
reason or asks for a check (Rendered.note), and, once a choice is made, one line of what closing will do (aid/review/effects.py, shown by the
page). Everything else is in the one closed fold "Uitleg" of the point (Rendered.fold). Above the points stand once a reason that is about the
whole case (Built.above) and what the aid already did (Built.done), and under them the free answer of the AI service (Built.free). A fault in
any part leaves that part out: a point then shows what it showed before, never a fault of the page."""
import json
from html import escape
from pathlib import Path
from typing import NamedTuple

from aid.case import Case
from aid.comparison import Uncompared
from aid.review import done_notes, line_facts, model_notes, reason_words, size_facts, verdict
from aid.review.facts_data import CaseData, load_data, shown
from aid.review.i18n import STRINGS, reason_label
from aid.review.layout import both, link, notice
from aid.review.reason_words import by_day
from aid.safe_mode import ASKS_CHECK, asks_for_a_check

LANGUAGES = ("nl", "en")
_PASSED = ("price above threshold", "delivery date beyond the lead time plus the tolerance")      # the reasons that a passed limit says better
OVERVIEW = "overzicht"                           # the tab "Overzicht" (TAB of aid/review/overview.py, which cannot be imported here: it imports app.py)
DONE_SHOWN = 2                                   # the lines of what the aid already did that stand open; of more, the last one


class Rendered(NamedTuple):
    """The facts of one point in one language; every text is plain, and escaped where the page makes HTML of it, except `fold` and `note`,
    whose parts are HTML already. `reason` is None where the page's own words of the reason stand."""
    doc_value: str | None = None                 # the value the supplier states, when the comparison rounded it
    printed: str = ""                            # what the document prints of it, where that is another number
    head: str = ""                               # the name of a point of the whole case, in a few words
    reason: str | None = None                    # the line under the name of the point
    whole: str = ""                              # the whole sentence of that line, its title
    judged: bool = False                         # that line says what the aid would have done (aid/review/verdict.py)
    facts: str = ""                              # the size of the difference
    total: line_facts.Sum | None = None          # the sum of a line that could not be compared
    other: str = ""                              # HTML: the way to the other case that the reason names
    note: str = ""                               # HTML: the AI service's note, where it is the reason or asks for a check
    fold: tuple[str, ...] = ()                   # HTML parts of the fold "Uitleg"
    lines: str = ""                              # HTML: the two lines, for the fold where the point does not quote them


class Built(NamedTuple):
    """The facts of a case: those of each point by language and item id, and the HTML above and under the points by language."""
    points: dict[str, dict[str, Rendered]]
    above: dict[str, str]
    done: dict[str, str] = {}
    free: dict[str, str] = {}


def build(case: Case, settings=None) -> Built:
    """The facts of each review item of the case, by language and item id, and what stands above and under the points; empty for a case
    whose records cannot be read."""
    data = load_data(case)
    if data is None:
        return Built({}, {})
    try:
        words, form = model_notes.read_words(case), model_notes.form_of(case)
    except Exception:
        words, form = None, []
    points, parts = {}, {"above": {}, "done": {}, "free": {}}
    for language in LANGUAGES:
        strings, sizes = STRINGS[language], {}
        for item_id in data.items:
            try:
                sizes[item_id] = size_facts.size_of(data, item_id, strings, language)
            except Exception:
                sizes[item_id] = None
        over = {item_id: size.over for item_id, size in sizes.items() if size is not None and size.over}
        said = verdict.verdicts(data, settings, strings, language, over) if settings is not None else {}
        points[language] = {item_id: _one(data, item_id, language, words, form, said.get(item_id), sizes[item_id]) for item_id in data.items}
        for part, made in (("above", lambda: _above(data, strings)), ("done", lambda: _done(data, strings, language)),
                           ("free", lambda: _free(data, words, form, strings, language))):
            try:
                parts[part][language] = made()
            except Exception:
                parts[part][language] = ""
    return Built(points, **parts)


def case_link(cases_root: Path, case_id: str | None) -> str:
    """The way to another case that a point names: into the case itself while it waits for the buyer, else to the tab Overzicht, where the
    script of aid/review/view_case.py seeks its order; "" for a text that names none and for a case whose folder is gone."""
    if not case_id or Path(case_id).name != case_id or not (Path(cases_root) / case_id).is_dir():
        return ""
    try:
        waits = json.loads((Path(cases_root) / case_id / "steps" / "08_result.json").read_text(encoding="utf-8"))["status"] == "review"
    except (OSError, ValueError, KeyError, TypeError):
        waits = False
    words = both("case_other")
    return f'<span class="ia-other-case ia-both" data-case="{escape(case_id, quote=True)}">{link(words, act="case-other") if waits else link(words, go=OVERVIEW)}</span>'


def _mismatch(data: CaseData, texts: list[str], form: list[dict], strings: dict[str, str], language: str) -> str:
    """The line that names the amounts of the AI service that stand nowhere in the comparison; "" for none."""
    found = model_notes.amounts_not_in_comparison(data, texts, form)
    if not found:
        return ""
    values = ", ".join(shown(amount, language) for amount in found)
    return f'<p class="ia-model-mismatch">{escape(strings["model_mismatch" if len(found) == 1 else "model_mismatch_many"].format(values=values))}</p>'


def _above(data: CaseData, strings: dict[str, str]) -> str:
    """The reason that is about the whole case, once above the points that carry it beside a difference of their own; "" for a case whose points say
    everything themselves."""
    reason = next((item.reason for item, finding in data.items.values() if finding is not None and item.reason.startswith(verdict.WHOLE)), None)
    if reason is None:
        return ""
    title, text = reason_words.point_name(reason, strings), by_day(reason_words.point_line(reason, strings))
    said = (escape(title or text), escape(text) if title else "")
    return notice("attention", *said, case_link(data.case.root.parent, reason_words.other_case(reason)))


def _done(data: CaseData, strings: dict[str, str], language: str) -> str:
    """What the aid already did, in quiet lines; of more than DONE_SHOWN the last one, and the others behind a press."""
    lines = [f"<p>{escape(line)}</p>" for line in done_notes.done_lines(data, strings, language)]
    if len(lines) <= DONE_SHOWN:
        return "".join(lines)
    return (f'{lines[-1]}<details class="ia-done-all"><summary>{escape(strings["done_all"].format(n=len(lines)))}</summary>{"".join(lines[:-1])}</details>')


def _free(data: CaseData, words: model_notes.Words | None, form: list[dict], strings: dict[str, str], language: str) -> str:
    """The free answer of the AI service in one closed fold, under the last point."""
    if words is None or not words.free:
        return ""
    title = strings["model_free_title"].format(n=words.free_words)
    return (f'<details class="ia-model-free"><summary title="{escape(title, quote=True)}">{escape(strings["model_free_short"])}</summary>'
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
    html = (f'<div class="ia-point-model"><p><span class="ia-model-title" title="{escape(title, quote=True)}"><span aria-hidden="true">{escape(strings["model_note_short"])}</span>'
            f'<span class="ia-sr">{escape(title)}</span></span> <span lang="en" class="ia-model-text">{escape(note)}</span></p>'
            f'{_mismatch(data, [note], form, strings, language)}</div>')
    return html, seen


def _one(data: CaseData, item_id: str, language: str, words=None, form=(), said: verdict.Verdict | None = None,
         size: size_facts.Size | None = None) -> Rendered:
    """The facts of one item; a part that fails is left out."""
    strings = STRINGS[language]
    item, finding = data.items[item_id]
    made: dict = {"facts": size.line, "doc_value": size.doc_value, "printed": size.printed} if size is not None else {}
    fold = []
    try:
        made |= _reason(data, item_id, strings, said, size)
    except Exception:
        pass
    try:
        if help_html := reason_words.help_html(item.reason, strings):
            fold.append(help_html)
        fold += [f"<p>{escape(line)}</p>" for line in (size.fold if size is not None else [])]
    except Exception:
        pass
    try:
        if (lines := line_facts.lines_of(data, item_id, strings, language)) is not None:
            made |= {"total": lines.total, "lines": lines.html}
    except Exception:
        pass
    try:
        html, seen = _note_html(data, item.reason, finding, words, list(form), strings, language)
        if html and seen:
            made["note"] = html
        elif html:
            fold.append(html)
    except Exception:
        pass
    return Rendered(**made, fold=tuple(fold))


def _reason(data: CaseData, item_id: str, strings: dict[str, str], said: verdict.Verdict | None, size: size_facts.Size | None) -> dict:
    """The name of a point of the whole case and the line under the name of any point, with its whole sentence as the title (see the module
    docstring), as fields of Rendered."""
    item, finding = data.items[item_id]
    label = by_day(reason_label(item.reason, strings) or strings["reason:other"])
    head = (reason_words.point_name(item.reason, strings) or label) if finding is None else ""
    if said is not None:
        return {"head": head, "reason": said.short, "whole": said.whole, "judged": True}
    if finding is not None and item.reason.startswith(verdict.WHOLE):             # that reason stands above the points
        own = verdict.own_reason(finding)
        return {"reason": size.over if size is not None and size.over else reason_label(own, strings) or "" if own else ""}
    if size is not None and size.over and item.reason in _PASSED:
        return {"reason": size.over, "whole": label}
    told = done_notes.point_reason(data, item_id, strings)
    line = told or by_day(reason_words.point_line(item.reason, strings))
    return {"head": head, "reason": "" if line == head else line, "whole": label if line != label and not told else "",
            "other": case_link(data.case.root.parent, reason_words.other_case(item.reason))}


def fold_html(parts: tuple[str, ...], strings: dict[str, str]) -> str:
    """The one closed fold of a point, "Uitleg", of its parts; "" without parts."""
    return f'<details class="ia-point-fold"><summary>{escape(strings["fold_title"])}</summary>{"".join(parts)}</details>' if parts else ""
