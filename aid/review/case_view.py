"""The HTML of one case on the tab "Beoordelen": the comparison of its order with the supplier's document as one table (comparison_of,
comparison_html) and the switch between the documents and that table (switch_html), the line that says what the chosen word of a point
does (choice_effects, effects_html), the line that says what "Zaak afsluiten" does with the choices that stand now (closing_of,
closing_html), and what the case was closed with (ended_html).

Every text stands in both languages, so that a switch of the language asks the server for nothing: the style rules of .ia-both show the
one of the page. Every text of a document, a supplier or a file is escaped.

Nothing here writes, sends or decides. What a choice does is asked of the close itself (_Close of aid/review/close.py), made here for its
facts and never run, so that the page cannot promise something else than the close does. The labels of a row, its field, its values and
its reason, are those of aid/review/page.py, so that the table and the points say the same; they are looked up inside the functions, since
that module imports this one."""
from collections.abc import Callable, Container
from html import escape
from typing import NamedTuple
from urllib.parse import quote

from aid.case import Case
from aid.comparison import Flag, Match
from aid.execution.by_hand import KINDS
from aid.messaging import QUESTIONS, announcement
from aid.pipeline import LOOKS, NOT_APPLIED_LOOK, SENT, Deps
from aid.review import done_notes, size_facts
from aid.review.app import (FlagRow, _bases, _combined_rows, _context, _entered, _in_exact, _parents, _reading, _rows, _saved_result,
                            _selected_version, _unpaired)
from aid.review.close import ONE_MESSAGE, AskNow, _Close, _records, _same, _target, ask_now, charges_now
from aid.review.effects import sentences, short
from aid.review.exact_work import Work
from aid.review.facts_data import CaseData, load_data
from aid.review.hand_list import TAB
from aid.review.i18n import STRINGS
from aid.review.layout import both, button, link, notice
from aid.review.line_facts import Sum
from aid.review.pairs import Pair, Side, cause_text, pairs_of, side_parts
from aid.review.points import PointGroup, point_groups, points_of
from aid.review.row_notes import RowNotes
from aid.review.rows import ICONS
from aid.schema import DocValue
from aid.settings import Settings

FIELDS = ("price", "quantity", "unit", "delivery_date")          # the columns of the comparison, in their order
FEW = 2                                          # up to so many points of a case show the lines of the documents under their values


def _spans(said: Callable[[str], str], shown: Callable[[str], str] = escape) -> str:
    """What `said` gives for a language, as `shown` puts it in HTML (escaped): once where the languages say the same, else a span for each
    that names its language."""
    texts = {language: said(language) for language in STRINGS}
    if len(set(texts.values())) == 1:
        return shown(texts["nl"])
    return "".join(f'<span lang="{language}">{shown(text)}</span>' for language, text in texts.items())


def _number(number: int | None) -> str:
    """The number of a point as the marks on the documents show it; nothing for a value without a point."""
    return f'<b class="case-no">{number}</b>' if number else ""


# --- the comparison as one table ---

class Cell(NamedTuple):
    """What the comparison found for one field of an order line."""
    row: FlagRow                                 # the row of the page's own lists, so that the table and the lists say the same
    number: int | None                           # of its point; None where there is nothing to decide
    same: bool                                   # both documents give this value
    pair: Pair | None                            # what the two documents say, of a value that could not be compared
    told: bool                                   # its reason stands in the cell, whose values do not show why they were not compared


class Line(NamedTuple):
    """One row of the table: an order line, the order lines that one finding names together, or a line that only the supplier has."""
    ids: str                                     # "1", or "1, 2" for lines that the supplier merged; "" for a line only he has
    code: str
    name: str
    paired: tuple[str, ...]                      # how its lines were paired, when not one with one ("merged", "split")
    whole: tuple[tuple[str, str, int | None], ...]     # said across the row: the key of the text, the supplier's line, the point
    cells: dict[str, list[Cell]]                 # by field


class Told(NamedTuple):
    """One value that differs or was not compared, or the values of a line that could not be paired, which are one point together: what is said
    of it stands in its point at the right, and behind "Hoe waarden zijn gevonden" where no point shows it."""
    rows: tuple[FlagRow, ...]
    number: int | None                           # of its point
    group: PointGroup | None                     # the point of a line that could not be paired, for its heading
    pair: Pair | None = None                     # of a value that could not be compared, for the cause


class Comparison(NamedTuple):
    """The comparison of a case, as comparison_html draws it."""
    case_id: str
    cart: bool
    fields: tuple[str, ...]                      # the fields that were compared, each a column
    lines: tuple[Line, ...]
    info: tuple[Cell, ...]                       # the incoterm, which belongs to no line
    differ: tuple[Told, ...]                     # every value that differs or was not compared, in the order of the page's lists
    same: tuple[FlagRow, ...]                    # the values that are the same, with how they were found
    equal: int                                   # how many values are the same; a line that is present is no value
    points: int


def rows_of(case: Case) -> dict:
    """The state of a case that comparison_of reads, as the page keeps it for the case on screen (show of aid/review/page.py), for a case
    that has just left the screen: its lists and its lines that could not be paired, without drawing a page of its documents."""
    result, reading, parents = _saved_result(case), _reading(case), _parents(case)
    notes = RowNotes(case, reading, case.input_files[0] if case.input_files else None, parents)
    flags, matches, uncompared, _ = _rows(result, _bases(case), _context(case, result).po_basis, notes)
    version, entered = _selected_version(case, result), _in_exact(_entered(case)[0])
    pairs = pairs_of(result, version.document if version is not None else None, reading, entered, notes, case.kind == "cart")
    return {"case_id": case.case_id, "kind": case.kind, "unpaired": _unpaired(result, reading)[0], "pairs": pairs,
            "lists": {"flags": flags, "matches": matches + _combined_rows(case, len(matches)), "uncompared": uncompared}}


def comparison_of(case: Case, current: dict) -> Comparison | None:
    """The comparison of the case from its saved result and `current`, the state the page keeps for the case on screen; None for a case
    that was not compared. The articles are those of the version of the order that the run chose, and for a line that only the supplier
    has those of the reading of his document. A price that the comparison rounded to the cents of the order stands here as at its point: as the
    supplier states it (size_facts.exact_price_of)."""
    from aid.review import page
    result, lists = _saved_result(case), current["lists"]
    if result.findings is None:
        return None
    version, reading, cart = _selected_version(case, result), _reading(case), current["kind"] == "cart"
    order = {line.line_id: line for line in (version.document.lines if version is not None else [])}
    theirs = {line.line_id: line for line in (reading.lines if reading is not None else [])}
    differ = [*lists["flags"], *lists["uncompared"]]
    groups, pairs = point_groups(differ, current), current.get("pairs") or {}
    numbers = {item_id: group.number for group in groups for item_id in group.item_ids}
    unpaired = {item_id: group for group in groups if group.cause is not None for item_id in group.item_ids}
    named: dict[str, str] = {}                   # finding -> the first review item that names it, whose id its row has
    for item in result.review_items:
        if item.finding_id is not None:
            named.setdefault(item.finding_id, item.item_id)
    data, flags = load_data(case), {finding_id: one for finding_id, one in page.findings_by_id(result.findings).items() if isinstance(one, Flag) and one.field == "price"}
    exact = {named.get(finding_id, finding_id): price for finding_id, one in flags.items() if (price := size_facts.exact_price_of(data, one))}
    differ = [row.model_copy(update={"doc_value": exact[row.item_id]}) if row.item_id in exact else row for row in differ]
    by_item = {row.item_id: row for row in differ}
    found = [(finding, by_item[named.get(finding_id, finding_id)]) for finding_id, finding in page.findings_by_id(result.findings).items()
             if named.get(finding_id, finding_id) in by_item]
    found += zip(result.findings.matches, lists["matches"])      # the page's list holds the matches first, in their order
    # the order lines that one finding names together (a merged line, an uncertain pair) are one row, at the place of the first
    together = {line_id: (line_id,) for line_id in order}
    for finding, _ in found:
        for line_id in finding.po_line_ids:
            together.setdefault(line_id, (line_id,))
        joined = {other for line_id in finding.po_line_ids for other in together[line_id]}
        together |= dict.fromkeys(joined, tuple(line_id for line_id in together if line_id in joined))
    extra, info, equal = [], [], 0
    cells: dict[tuple[str, ...], dict[str, list[Cell]]] = {ids: {} for ids in together.values()}
    reasons: dict[tuple[str, ...], set[str]] = {ids: set() for ids in together.values()}      # of what differs on a row
    gone: dict[tuple[str, ...], list[Cell]] = {ids: [] for ids in together.values()}
    paired: dict[tuple[str, ...], set[str]] = {ids: set() for ids in together.values()}
    for finding, row in found:
        same, reason = isinstance(finding, Match), getattr(finding, "reason", "")
        pair = pairs.get(row.item_id)
        untold = not (row.po_value and row.doc_value) if pair is None else not pair.clear
        cell = Cell(row, numbers.get(row.item_id), same, pair, not same and untold and reason != "merged line")
        equal += same and finding.field != "line_presence"
        if finding.field == "required_info":
            info.append(cell)
        elif not finding.po_line_ids:
            line = next((theirs[line_id] for line_id in finding.doc_line_ids if line_id in theirs), None)
            extra.append(Line("", _words(line.item_code) if line else row.doc_value, _words(line.description) if line else "", (),
                              (("compare_extra_cart" if cart else "compare_extra", row.line, cell.number),), {}))
        else:
            ids = together[finding.po_line_ids[0]]
            if finding.field != "line_presence":
                cells[ids].setdefault(finding.field, []).append(cell)
                reasons[ids] |= set() if same else {reason}
            elif same:
                paired[ids] |= {finding.value} - {"matched"}
            elif isinstance(finding, Flag):
                gone[ids].append(cell)
    lines = []
    for ids, own in cells.items():
        articles = [order[line_id] for line_id in ids if line_id in order]
        whole = [("compare_gone_cart" if cart else "compare_gone", "", cell.number) for cell in gone[ids]]
        if not whole and reasons[ids] == {"match uncertain"}:
            whole = [("compare_unpaired", "", number) for number in dict.fromkeys(cell.number for one in own.values() for cell in one if not cell.same)]
        lines.append(Line(", ".join(ids), ", ".join(filter(None, (_words(line.item_code) for line in articles))),
                          " / ".join(filter(None, (_words(line.description) for line in articles))), tuple(sorted(paired[ids])), tuple(whole), own))
    told = []
    for row in differ:
        group = unpaired.get(row.item_id)
        if group is None:
            told.append(Told((row,), numbers.get(row.item_id), None, pairs.get(row.item_id)))
        elif row.item_id == group.item_ids[0]:   # the other values of the line stand with this one
            told.append(Told(tuple(by_item[item_id] for item_id in group.item_ids), group.number, group))
    fields = tuple(field for field in FIELDS if any(field in own for own in cells.values()))
    return Comparison(current["case_id"], cart, fields or FIELDS[:3], (*lines, *extra), tuple(info),
                      tuple(told), tuple(lists["matches"]), equal, len(groups))


def _words(value: DocValue | None) -> str:
    return (value.text or value.value or "").strip() if value is not None else ""


def comparison_html(found: Comparison | None, ended: bool = False) -> str:
    """The comparison as one table: a row per order line with its article and a column per field, then the incoterm. A value that differs
    or could not be compared shows what both documents say with the number of its point; one of an order line that the other side lacks
    says so across the row. Why a value differs and the line it was read on stand in its point at the right, and so not here. Behind "Hoe
    waarden zijn gevonden" stands what no point says: the reason and the lines of a value that differs without a point, and how a value that
    is the same was found. `ended`: the case was closed, so nothing is left to count as a point, and the fold holds every value that
    differs, since no point stands beside the table then. One sentence for a case that was not compared."""
    if found is None:
        return f'<section class="ia-both case-compare"><p class="case-note">{both("compare_none")}</p></section>'
    name = both("compare_cart" if found.cart else "record")
    counted = [_spans(lambda one: STRINGS[one]["compare_equal_one" if found.equal == 1 else "compare_equal_many"].format(n=found.equal))]
    if found.points and not ended:
        counted.append(_spans(lambda one: STRINGS[one]["item_one" if found.points == 1 else "items_many"].format(n=found.points)))
    heads = "".join(f'<th scope="col" class="case-col-{key}">{both(text)}</th>'
                    for key, text in (("line", "line"), ("item", "compare_item"), *((field, f"field:{field}") for field in found.fields)))
    rows = [_line_html(line, found) for line in found.lines]
    rows += [f'<tr><td></td><th scope="row" class="is-quiet">{both("compare_incoterm")}</th>{_cells_html([cell], len(found.fields))}</tr>'
             for cell in found.info]
    after = "" if "delivery_date" in found.fields else f'<p class="case-note">{both("compare_no_date_cart" if found.cart else "compare_no_date")}</p>'
    notes = "".join(_told_html(told) for told in found.differ if ended or not told.number)
    notes += "".join(f"<div><dt>{_name_html(row)}</dt><dd>{note}</dd></div>" for row in found.same for note in _notes(row))
    fold = f'<details class="case-found"><summary>{both("compare_notes")}</summary><dl>{notes}</dl></details>' if notes else ""
    label = f'case-name-{"ended" if ended else "now"}'
    return (f'<section class="ia-both case-compare{" is-only" if found.cart else ""}" data-case="{escape(found.case_id)}">'
            f'<header><strong id="{label}">{name}</strong><span>{", ".join(counted)}</span></header>'
            f'<div class="case-scroll" tabindex="0" role="region" aria-labelledby="{label}"><table class="case-table"><thead><tr>{heads}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>{after}{fold}</div></section>')


def _line_html(line: Line, found: Comparison) -> str:
    how = "".join(f"<small>{both(f'pair:{kind}')}</small>" for kind in line.paired)
    head = (f'<th scope="row">{escape(line.ids)}</th><td class="case-item"><strong>{escape(line.code)}</strong>'
            f'<span>{escape(line.name)}</span>{how}</td>')
    if line.whole:
        said = "".join(f'<div class="case-diff">{_number(number)}<strong>{both(key, line=theirs) if theirs else both(key)}</strong></div>'
                       for key, theirs, number in line.whole)
        return f'<tr>{head}<td class="is-off" colspan="{len(found.fields)}">{said}</td></tr>'
    return f'<tr>{head}{"".join(_cells_html(line.cells.get(field, [])) for field in found.fields)}</tr>'


def _cells_html(cells: list[Cell], columns: int = 1) -> str:
    """One cell of the table with what was found for its field: several findings, of a line that the supplier split, under each other, a
    value that is the same on each of them once."""
    span = f' colspan="{columns}"' if columns > 1 else ""
    if not cells:
        return f'<td class="is-quiet"{span}>{both("compare_nothing")}</td>'
    off = any(not cell.same for cell in cells)
    return f'<td{" class=" + chr(34) + "is-off" + chr(34) if off else ""}{span}>{"".join(dict.fromkeys(map(_cell_html, cells)))}</td>'


def _cell_html(cell: Cell) -> str:
    from aid.review import page
    row, pair = cell.row, cell.pair

    def said(value: str, side: Side | None) -> Callable[[str], str]:
        return (lambda one: "\n".join(side_parts(pair, side, one))) if side is not None else (lambda one: page._value(row, value, one))

    def parts(text: str) -> str:                     # the values of two order lines may break between the two only
        return " ".join(f'<span class="is-short">{escape(part)}</span>' for part in text.split("\n")) if "\n" in text else escape(text)

    def kept(*texts: Callable[[str], str]) -> str:   # so short a text stays on one line: a date would break at its strokes
        return "is-short" if all(len(whole := "".join(text(one) for text in texts)) < 16 and "\n" not in whole for one in STRINGS) else "is-long"
    ours, theirs = said(row.po_value, pair and pair.order), said(row.doc_value, pair and pair.supplier)
    po, doc = (_spans(ours, parts), _spans(theirs, parts)) if pair is not None else (_value_html(row, value) for value in (row.po_value, row.doc_value))
    if cell.same:
        return f'<div class="{kept(ours)}">{po}</div>'
    if po and doc:                               # may break before the arrow, which stays with what the supplier says; the two of a point that
        under = pair is not None and cell.number is not None                     # was not compared always do, so that its cells stand alike
        long = " is-long" if under or kept(ours, theirs) == "is-long" else ""
        shown = (f'<span class="case-pair{long}"><span class="{kept(ours)}">{po}</span><wbr>'
                 f'<span class="{kept(theirs)}">{ICONS["arrow"]}<strong>{doc}</strong></span></span>')
    else:
        shown = f"<span>{po}</span>" if po else f"<strong>{doc}</strong>" if doc else ""
    if cell.told:
        shown += f"<small>{_spans(lambda one: page._reason(STRINGS[one], row.reason))}</small>"
    return f'<div class="case-diff">{_number(cell.number)}<div>{shown}</div></div>'


def _value_html(row: FlagRow, value: str) -> str:
    """A value in the form of each language; two days joined by a stroke may break after that stroke only."""
    from aid.review import page
    if not value:
        return ""

    def days(text: str) -> str:
        return "/<wbr>".join(f'<span class="is-short">{escape(day)}</span>' for day in text.split("/"))
    return _spans(lambda one: page._value(row, value, one), days if row.field == "delivery_date" and "/" in value else escape)


def _name_html(row: FlagRow) -> str:
    """What a row is about: "Prijs, regel 1", or its reason for an item about the whole case."""
    from aid.review import page

    def said(one: str) -> str:
        strings = STRINGS[one]
        parts = (page._field(strings, row.field), f"{strings['line_word']} {row.line}" if row.line else "")
        return ", ".join(filter(None, parts)) or page._reason(strings, row.reason)
    return _spans(said)


def _notes(row: FlagRow) -> list[str]:
    """What a row says of how its values were found: its price basis, a pack size, a line total, a scan, the check of a week, and the
    order lines that the supplier confirmed together on one line."""
    from aid.review import page
    said = [[*page.basis_text(row, one, place=False, markdown=False), *page.note_texts(row, one),
             *([page._value(row, row.doc_value, one)] if row.doc_value == "combined" else [])] for one in STRINGS]
    return [_spans(dict(zip(STRINGS, texts)).__getitem__) for texts in zip(*said)]


def _told_html(told: Told) -> str:
    """Behind "Hoe waarden zijn gevonden", one value that differs and that no point shows: its cause (cause_text) or its reason, the line of
    each document it was read on, and how it was found, for a line that could not be paired each note once, though each of its values holds
    it. Nothing for an item about the whole case, which has no value."""
    from aid.review import page
    row, notes = told.rows[0], list(dict.fromkeys(note for one in told.rows for note in _notes(one)))
    if not row.field:
        return ""
    said = [_spans(lambda one: cause_text(told.pair, one) or page._reason(STRINGS[one], row.reason))] if row.reason else []
    said += [f"{both(key)}: {_spans(lambda one, source=source: _read_on(source, STRINGS[one]))}"
             for key, source in (("point_po", row.po_source), ("doc_value", row.doc_source)) if source]
    name = _name_html(row) if told.group is None else _spans(lambda one: page.group_words(told.group, one)[0])
    return f"<div><dt>{name}</dt>{''.join(f'<dd>{one}</dd>' for one in (*said, *notes))}</div>"


def _read_on(source: str, strings: dict[str, str]) -> str:
    """The text of the line a value was read on and then its place: "1 KM-0701 ... (pagina 1, regel 8)"."""
    from aid.review import page
    place = page._SOURCE.match(source)
    if place is None:
        return source
    return f'{source[place.end():]} ({strings["source_place"].format(page=place[1], line=place[2])})'


def switch_html(found: Comparison | None) -> str:
    """The switch between the documents of a case and its comparison, as the page's one-row choice (ia-seg of aid/review/layout.py), the
    documents chosen; the script of the page keeps the choice for the case it names. Nothing for a cart, whose comparison stands in the
    place of its documents, and for a case that was not compared."""
    if found is None or found.cart:
        return ""
    views = "".join(f'<label{chosen[0]}><input type="radio" name="case-view" value="{view}"{chosen[1]}><span>{both(text)}</span></label>'
                    for view, text, chosen in (("documents", "documents", (' class="selected"', " checked")), ("comparison", "record", ("", ""))))
    return (f'<div class="ia-both ia-seg case-view" role="radiogroup" aria-labelledby="case-view-name" data-case="{escape(found.case_id)}">'
            f'<span class="ia-sr" id="case-view-name">{both("view_label")}</span><div class="wrap">{views}</div></div>')


# --- the points: their case, their one reason, what a choice does, and what a close does ---

def case_of_html(case_id: str) -> str:
    """The case that the panel shows, out of sight: the script of the page (aid/review/view_case.py) takes the panel out of use while this
    is not the case chosen in the list, which is then still on its way."""
    return f'<i data-case="{escape(case_id)}"></i>'


def again_goes_html(at: int, case_id: str) -> str:
    """The answer to "Opnieuw controleren" for a case that the new one replaces: no question, the script of the page goes on with the press at
    once (caseAgainAsked of aid/review/view_case.py). `at` is the moment of the press, so that the browser sees each answer as a new one."""
    return f'<i data-at="{at}" data-case="{escape(case_id)}" data-goes="1"></i>'


def shared_html(groups: list[PointGroup], rows: dict[str, FlagRow], pairs: dict[str, Pair]) -> str:
    """Why the points of a case could not be compared, once above them, when it is the same for two or more and none of them was compared (a
    unit that cannot be converted, a merged line): the points then leave it out. The cause where the case holds it (cause_text of
    aid/review/pairs.py), else the reason, which counts them; "" for any other case. `rows` and `pairs` by their item."""
    from aid.review import page
    own = [rows[group.item_ids[0]] for group in groups if group.cause is None]
    if len(own) < 2 or len(own) < len(groups) or len({row.reason for row in own}) > 1 or any(
            not row.field or row.po_value or row.doc_value for row in own):
        return ""
    causes = [{one: cause_text(pairs.get(row.item_id), one) for one in STRINGS} for row in own]
    if any(cause != causes[0] for cause in causes):          # each point says its own
        return ""
    if causes[0]["nl"]:
        return f'<p class="ia-both">{_spans(causes[0].__getitem__)}</p>'
    reason = {one: page._reason(strings, own[0].reason) for one, strings in STRINGS.items()}
    return f'<p class="ia-both">{both("points_same", reason=reason, n=len(own))}</p>'


def shared_sum(groups: list[PointGroup], facts: dict) -> dict[str, Sum]:
    """The sum that the points of a case share, by language, for the line above them: that of a line on which the supplier puts lines of the
    order together. Empty when a point has none or another. `facts` are those of point_facts.build, by language and item."""
    found = {}
    for language, by_item in facts.items():
        sums = [getattr(by_item.get(group.item_ids[0]), "total", None) for group in groups]
        if not sums or sums[0] is None or sums[0].order or any(one != sums[0] for one in sums):
            return {}
        found[language] = sums[0]
    return found


def sum_html(total: dict[str, Sum]) -> str:
    """That sum under the reason above the points, in both languages, with the whole sum as its title; a difference stands out."""
    said = "".join(f'<span lang="{language}" title="{escape(one.sentence, quote=True)}">{escape(one.short)}</span>' for language, one in total.items())
    return f'<p class="ia-both ia-sum{" is-other" if next(iter(total.values())).differs else ""}">{said}</p>' if said else ""


class Effects(NamedTuple):
    """What the choices of a point do when the case is closed."""
    writes: bool                                 # "Overnemen" makes a change, so that the tick of the article's price has a meaning
    said: dict[str, str]                         # by choice, in both languages, as HTML


def effects_said(data: CaseData, settings: Settings, above: bool, added: dict[str, tuple[str, str]],
                 asking: AskNow, words: Callable = sentences) -> dict[str, dict[str, dict[str, str]]]:
    """What each choice on each review item of the case does at the close, by language, item and choice, in whole sentences or, with `words`
    short, in the few words of the point (both of aid/review/effects.py).
    `above`: the order is above the limit of the buyer, so a change goes to the approver again; `added`: the new lines of the standard
    charges (charges_now); `asking`: which questions of the points are out (ask_now)."""
    return {language: {item_id: words(data, item_id, strings, language, settings.approver_email, above, added,
                                      done_notes.situation_of(data, item_id, asking.out.get(item_id))._replace(covered=item_id in asking.covered))
                       for item_id in data.items} for language, strings in STRINGS.items()}


def told(whole: str, brief: str) -> str:
    """A line in few words with the whole sentence as its title, which is what a screen reader reads; escaped."""
    if not brief or brief == whole:
        return escape(whole)
    return f'<span title="{escape(whole, quote=True)}"><span aria-hidden="true">{escape(brief)}</span><span class="ia-sr">{escape(whole)}</span></span>'


def choice_effects(case: Case, rows: list[FlagRow], deps: Deps, asked: dict[str, str], said: dict | None = None,
                   out: Container[str] | None = None, brief: dict | None = None, asked_brief: dict[str, str] | None = None,
                   hint: str = "") -> dict[str, Effects]:
    """For each review item of the case what each of its choices does at the close, as a close with `deps` would carry it out, in the few
    words of aid/review/effects.py with its whole sentence behind them (told): "Overnemen" writes the value of the supplier for a price, a
    quantity or a delivery date of one order line only, with the tick the article's price too ("confirm+article"), adds a standard charge,
    and leaves any other difference to the buyer. `rows` are the page's rows; `asked` says per language where a question goes (none for a
    cart, which asks nothing), and `asked_brief` that in few words; `hint` (HTML) stands behind it, the way to the language of the
    supplier's messages. `said` are the sentences that the page made when it showed the case (effects_said, with those of a message that may
    have left), `brief` the few words of each, and `out` the items whose own question is out; without them they are read here."""
    from aid.review import page
    result, found = _saved_result(case), {}
    if not said:
        asking, data = ask_now(case, deps), load_data(case)
        facts = (data, deps.settings, bool(_context(case, result).po_above_authorization), charges_now(case, deps).added, asking)
        said, brief = (effects_said(*facts), effects_said(*facts, short)) if data is not None else ({}, {})
        out = asking.out
        for texts, few in ((said, False), (brief, True)):
            for item_id, lines in page.doubtful_points(case, few).items():
                for language, choices in lines.items():
                    texts.setdefault(language, {})[item_id] = choices
    close = _Close(case, deps, result)           # for what it knows of the case: it is never run
    shown = {row.item_id for row in rows}
    for item in result.review_items:
        if item.item_id not in shown:
            continue
        finding = close.by_id.get(item.finding_id)
        writes = bool(close.ops(finding, {"article_update": False}))
        texts = {one: dict(said.get(one, {}).get(item.item_id, {})) for one in STRINGS}
        few = {one: dict((brief or said).get(one, {}).get(item.item_id, {})) for one in STRINGS}
        if "sent" not in texts["nl"]:            # a message that may have left has two choices of its own
            for one, own, strings, goes in ((one, made[one], STRINGS[one], where) for made, where_asked in ((texts, asked), (few, asked_brief or asked))
                                       for one, where in ((one, where_asked.get(one, "")) for one in STRINGS)):
                if item.reason in LOOKS:         # he looked in Exact whether a change was made: it stays, or its old value comes back
                    own["confirm"], own["keep"] = strings["effect_look_confirm"], strings["effect_look_keep"]
                    own.pop("confirm+article", None)
                if own is texts[one] and own.get("confirm+article") == own.get("confirm"):          # the tick changes nothing
                    own.pop("confirm+article", None)
                own["unresolved"] = " ".join(filter(None, (own.get("unresolved"), strings["effect_unresolved"])))
                if not asked:
                    own.pop("ask", None)
                elif item.item_id not in (out or ()):          # its own question is out: no second message goes
                    own["ask"] = " ".join(filter(None, (own.get("ask"), goes)))
        found[item.item_id] = Effects(writes, {choice: "".join(
            f'<span lang="{one}">{told(texts[one].get(choice, ""), few[one].get(choice, ""))}</span>' for one in STRINGS)
            + (f" {hint}" if hint and choice == "ask" and item.item_id not in (out or ()) else "") for choice, text in texts["nl"].items() if text})
    return found


def language_link(hints: dict[str, str]) -> str:
    """The way to the language of the supplier's messages, behind what "Vragen" does: that the supplier writes another one (language_hint of
    aid/review/page.py, whose whole sentence is its title), as a press that opens "Leveranciers"."""
    spans = []
    for language, strings in STRINGS.items():
        found = next(key for key in ("de", "en") if strings[f"row_asks_writes:{key}"] == hints[language])
        spans.append(f'<span lang="{language}">{told(hints[language], strings[f"row_asks_writes_short:{found}"])}</span>')
    return link("".join(spans), go="leveranciers")


def effects_html(effects: Effects | None) -> str:
    """What each choice of a point does; the style rules show the one of the choice that is made, "Overnemen" with the tick of the article's
    price included."""
    lines = "".join(f'<p data-choice="{choice}">{text}</p>' for choice, text in effects.said.items()) if effects is not None else ""
    return f'<div class="ia-both case-effects">{lines}</div>' if lines else ""


NAME = 24                                        # the letters of a supplier's name in the foot, whose title has the whole name


class Closing(NamedTuple):
    """What "Zaak afsluiten" does with the choices that stand now."""
    writes: int                                  # the changes it prepares for Exact
    asks: int                                    # the questions it sends to the supplier
    left: int                                    # the points that stay open: without a choice, "Onopgelost", or a question that cannot go
    undecided: int                               # of those, the points without a choice


def closing_of(case: Case, standing: dict[str, dict], deps: Deps, goes: bool) -> Closing | None:
    """What a close with `deps` does now, counted by the rules of _Close.carry_out of aid/review/close.py: what an earlier close did is
    not done again, and a question that is out is not sent again. `standing` are the choices that stand (standing_decisions), and `goes`
    says whether a question can be sent at this moment; one that cannot leaves its point open. A standard charge that the run took over
    counts as a change, and so does a message that may have left and is sent again, as a question. None while points wait and none has
    a choice."""
    from aid.review import page
    result, writes, asks, staying = _saved_result(case), set(), set(), set()
    close = _Close(case, deps, result)           # for what it knows of the case: it is never run
    for item in result.review_items:
        decision, finding = standing.get(item.item_id), close.by_id.get(item.finding_id)
        if item.settled and decision is None and close.takes(item.finding_id):          # taken over with the close, no point of its own
            decision = {"decision": "confirm", "article_update": False}
            if not _same(close.done.get(item.item_id), decision):
                writes |= {_target(op) for op in close.ops(finding, decision)} - close.made
            continue
        choice = decision["decision"] if decision is not None and not item.settled else None
        if item.announced:                       # did the message leave? "sent" notes that it did, "resend" sends it once more
            line = announcement(case, item.announced) if choice == "resend" else None
            if line is not None and not goes:
                staying.add(item.item_id)
            elif line is not None and line["template"] in QUESTIONS:
                asks.add(item.announced)
            continue
        if choice == "unresolved":
            staying.add(item.item_id)
        elif choice == "ask" and not close.dealt_with(item.item_id) and close.own_question(item.item_id) not in close.out:
            question = close.question_of(item, finding)
            if goes and question is not None:
                asks.add(ONE_MESSAGE if close.settings.plain_messages else question[0])        # one message, or one for each template
            else:
                staying.add(item.item_id)
        elif choice in ("confirm", "keep") and not _same(close.done.get(item.item_id), decision):
            look = close.looks.get(item.entry_id) if item.reason in LOOKS else None
            if choice == "keep" and look is not None:
                writes.add(look.entry_id)        # its old value is put back
            elif choice == "confirm" and not (close.kept and item.reason.startswith(NOT_APPLIED_LOOK)):
                writes |= {_target(op) for op in close.ops(finding, decision)} - close.made
    items, undecided = {item.item_id for item in result.review_items if not item.settled}, page._points_left(result, standing)
    if undecided and not items.intersection(standing):
        return None
    # the item that an earlier close made for a message of its own is over with that message, so it keeps nothing open by itself; the
    # item of a question that the run could not send does, though it is no point left to decide
    items -= {*close.unsent.values(), (close.pending or {}).get("review_item")}
    opened = (items - standing.keys()) | (items & staying)
    return Closing(len(writes), len(asks), sum(1 for point in points_of(result) if opened.intersection(point.item_ids)), undecided)


def closing_html(closing: Closing | None, supplier: str | None, approver: str = "", standard: bool = False) -> str:
    """What a close does now, under the button at the foot of the panel: the changes, the questions with their supplier, the points that stay
    open, and that the approver is asked again (`approver`, his address where a choice made causes that). With every point decided in at most
    two lines: "Bij afsluiten: 1 wijziging, 1 vraag aan S09, opnieuw fiatteren.", each in fewer words the more of them there are. While a point
    is left to decide on one line, "Bij afsluiten: 1 wijziging, 1 vraag.", under the line that says how many are left, which keep the case
    open. data-left says which of the two it is, for the style rules, which leave the line above it out in the first. The whole of it is its
    title (the script of the start page puts it there in the language of the page). With a question the way to its message stands behind
    it; `standard` says that the text of the AI service does not go, but the standard text."""
    if closing is None:
        return ""
    several = sum(map(bool, (closing.writes, closing.asks, closing.left and not closing.undecided, approver)))
    brief = bool(closing.undecided) or several > 2 or (standard and several > 1)

    def said(one: str, whole: bool = False) -> str:
        strings = STRINGS[one]
        few = {"writes": brief or several > 1, "asks": brief, "open": False}

        def counted(what: str, n: int) -> str:
            key = f"closing_{'short_' if few[what] and not whole else ''}{what}_{'one' if n == 1 else 'many'}"
            name = supplier or strings["unknown_po"]
            return strings[key].format(n=n, supplier=name if whole or len(name) <= NAME else f"{name[:NAME - 1].rstrip()}…")
        asks = counted("asks", closing.asks) if closing.asks else ""
        parts = [counted("writes", closing.writes) if closing.writes else "",
                 strings["closing_standard"].format(asks=asks) if asks and standard else asks,
                 counted("open", closing.left) if closing.left and not closing.undecided else "",
                 strings["closing_short_approval" if brief and not whole else "closing_approval"].format(approver=approver) if approver else ""]
        return strings["closing_does"].format(what=", ".join(filter(None, parts)) or strings["closing_nothing"])
    titles = "".join(f' data-title-{one}="{escape(said(one, True), quote=True)}"' for one in STRINGS)
    message = link(both("closing_message"), act="case-message") if closing.asks else ""
    return (f'<p class="ia-both case-closing" data-left="{int(bool(closing.undecided))}"{titles}><span class="case-does">{_spans(said)}</span>'
            f'{message}</p>')


class Did(NamedTuple):
    """What a close did, from its record (did_of): the sentences in both languages; the key of the title for a question that did not go, ""
    for any other close; whether the buyer has something to look up or to do himself; and the list of "In Exact invoeren" that holds what waits for him in Exact:
    "open", "attach" when it is the confirmation alone, or "" when nothing does."""
    lines: list[str]
    unsent: str
    look: bool
    exact: str


def did_of(case: Case, folder: str | None = None, work: Work | None = None) -> Did:
    """What a close that took the case out of the review did, for the panel (ended_html) and for the line above the case that opens by
    itself after it (after_html): what waits in Exact, on one line: the changes that stand on "In Exact invoeren", the attaching and the
    status (`work`, for a case that is closed); that the question went to the supplier; and what the close says of its messages itself
    (page.messages_told: a request to the approver written as a file into `folder` without a question beside it, a question that is still open). A hand-over that was not
    confirmed, a value to put back himself, the lines and rows that nothing was written for (page._left_by_hand) and a question that was
    written as a file, which did not go, are for the buyer to look at."""
    from aid.review import page
    result, record = _saved_result(case), _records(case)[-1]
    made = [entry.get("status") for entry in record["write_entries"] if entry["op"]["kind"] in KINDS]
    waits = work if work is not None and result.status == "closed" else None
    writes, done = max(made.count("prepared"), waits.changes if waits else 0), made.count("done")     # the list holds those of the run as well

    def left(one: str) -> str:
        strings = STRINGS[one]
        parts = [strings[f"ended_writes_{'one' if writes == 1 else 'many'}"].format(n=writes)] if writes else []
        parts += [strings[key] for key, wanted in (("ended_attach", waits and waits.attach), ("ended_status", waits and waits.status)) if wanted]
        return strings["ended_exact"].format(todo=", ".join(parts)) if parts else ""
    exact = ("open" if writes else "attach") if left("nl") else ""
    lines = [_spans(lambda one: STRINGS[one][f"ended_done_{'one' if done == 1 else 'many'}"].format(n=done))] if done else []
    lines += [_spans(left)] if exact else []
    unsure = any(message.get("unconfirmed") for message in record["messages"])
    sent = [message["template"] in QUESTIONS for message in record["messages"] if message["status"] == SENT]        # a question, or to the approver
    supplier, asked = result.supplier or {one: strings["unknown_po"] for one, strings in STRINGS.items()}, sum(sent)
    filed = asked if folder is not None else 0
    if filed:
        request = "_request" if filed < len(sent) else ""                  # the request to the approver lies beside them
        lines.append(both(f"ended_filed_{'one' if filed == 1 else 'many'}{request}", n=filed, supplier=supplier, folder=folder))
    elif asked and not unsure:
        lines.append(both("ended_asked", supplier=supplier))
    told = {one: page.messages_told(record, None if filed else folder, strings) for one, strings in STRINGS.items()}
    lines += [_spans(dict(zip(told, texts)).__getitem__) for texts in zip(*told.values())]
    by_hand = bool(record.get("put_back_by_hand"))
    lines += [both("hand_put_back_cannot")] if by_hand else []
    rows = {one: page._left_by_hand(result, strings, markdown=False) for one, strings in STRINGS.items()} if result.status == "closed" else {}
    lines += [_spans(dict(zip(rows, texts)).__getitem__) for texts in zip(*rows.values())]
    return Did(lines, "ended_unsent_many" if filed > 1 else "start_unsent" if filed else "", unsure or by_hand or bool(filed) or any(rows.values()), exact)


def ended_html(case: Case, folder: str | None = None, following: dict[str, str] | None = None, work: Work | None = None) -> str:
    """What the panel says once a close took the case out of the review, from the record of that close: the order and its supplier; what the
    close did (did_of), in green, or in the colour of attention where the buyer has something to look up or to do, with the way to the order on
    "In Exact invoeren"; the way back to the start page; and at the foot the way on to the oldest case that waits, as `following` names it in
    each language, none without one."""
    result, did = _saved_result(case), did_of(case, folder, work)
    title = did.unsent or ("ended_waiting" if result.status == "waiting" else "ended_closed")
    supplier = f" · {escape(result.supplier)}" if result.supplier else ""
    number = escape(case.po_number) if case.po_number else both("unknown_po")
    said = notice("attention" if did.look else "done", both(title), " ".join(did.lines) or both("ended_nothing"),
                  exact_link(case.po_number, did.exact) if did.exact else "")
    on = (f'<footer>{button(both("review_open_next"), act="case-next", kind="primary")}<p>{both("review_next_preview", case=following)}</p></footer>'
          if following else "")
    return (f'<div class="ia-both case-ended"><header><h2>{both("po_document")} {number}{supplier}</h2></header><div>{said}'
            f'{link(both("ended_overview"), act="case-overview")}</div>{on}</div>')


def after_html(case: Case, folder: str | None = None, work: Work | None = None) -> str:
    """The line above the case that opened by itself after a close (the setting review_shortcuts): the order that was closed and what the close
    did with it (did_of), as the panel says it when no other case opens, with the way to the order on "In Exact invoeren"."""
    did = did_of(case, folder, work)
    order = case.po_number or {one: strings["unknown_po"] for one, strings in STRINGS.items()}
    return (f'<div class="ia-both case-after tone-{"attention" if did.look else "done"}">{ICONS["attention" if did.look else "done"]}<p>'
            f'<b>{both("after_closed", po=order)}</b> {" ".join([*([both(did.unsent) + "."] if did.unsent else []), *did.lines]) or both("ended_nothing")}'
            f'{" " + exact_link(case.po_number, did.exact) if did.exact else ""}</p></div>')


def exact_link(po_number: str | None, view: str = "open") -> str:
    """The way to an order on "In Exact invoeren": the address fills the search field of that tab, whose script opens it without loading the
    page again, at the list that holds the work (Did.exact)."""
    order = f"&amp;order={quote(po_number)}" if po_number else ""
    there = "" if view == "open" else f' data-enter-view="{view}"'
    return f'<a class="ia-go" href="?tab={TAB}{order}"{there}><span>{both("ended_list")}</span>{ICONS["chevron"]}</a>'
