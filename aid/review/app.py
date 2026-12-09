"""The review page of the checking aid: the cases that wait for the buyer, one case per screen, and the buyer's decisions on them
(design specification, section 5, "The review page"). Dutch, with an English switch.

The review page is three modules. This one holds the view: the functions that read the case folder (aid/case.py) for the page, and
decide, which records a decision; aid/review/close.py carries the decisions out (close_case, undo); aid/review/page.py is the gradio
page (build_app, page_rows). close_case, undo, build_app, import_gradio and page_rows are imported here as well, so that the review
page has one module to import from.

    list_open_cases   the cases whose saved result (steps/08_result.json) is in review, in the order they were opened, but a case
                      of the capture server that is marked as replaced (marked_replaced)
    load_case_view    one case as the page shows it (CaseView)
    decide            a decision of the buyer on a review item, appended to <case root>/decisions.jsonl

The view. doc_pages are the pages of the supplier's document (the case's first input file) as PNG images at 100 dpi, rendered with
render_page of aid/readers/pdf_text.py; a PNG cart is its own one page and an HTML cart has none, its rows being in the lists.
po_pages are the pages of the PDF of the selected PO version, none for a look from an export; when step 01 names the store's copy
of a PDF that is no longer there (the folder of the aid was moved), the page looks the version up in the store as it is now. The
three lists are built from the result's findings: a row per flag, per match and per uncompared item; then `flags` gets a row for each
review item that no row carries (an item without a finding, such as "new supplier" on a case without findings, or a second item on
one finding), but a settled one (the item of a message not sent that was sent since: ReviewItem.settled), which the count of a
case's items leaves out as well. A row's
item_id is that of the first review item that names its finding (RI1, RI2, ...), else the finding's id (F1, ...; U1, ... as the
routing numbers the uncompared items; M1, M2, ... for the matches, which have no id), and the page offers the four decisions on
every row whose item_id is a review item ("ask" only where decide takes it). A row shows its values in normal form (else as printed; a match its value on both
sides, an uncompared item none), its sources as "p<page> r<line>: <text>", and its reason: the review item's, else the flag's
detail or the uncompared item's reason. A price row also holds its bases: the price basis of each document line of its finding as
step 02 of the case holds the lines (_bases: the last line of an id counts, as in the comparison; none when the step cannot be
read), on a difference or a match with the basis of its PO line as the routing context holds it ("1" for a PO line that states
none), and on an uncompared item without one; but only when one of those bases did not stand on its line or is in doubt
(DocValue.origin and DocValue.doubt of aid/schema.py), which the page says (basis_text of aid/review/page.py), so that a row whose
bases all stood on their lines is as it was. thumbnail is None, kept for a later crop of the cited line. reapproval_banner is true when
the PO is above the buyer's authorization, by the routing context of step 06, or by the selected version of step 01 without it.
entered names the values entered in Exact that the case was compared with in place of the selected version's own, as step
03_entered of the case holds them (aid/pipeline.py), and entered_unread says that the list of them could not be read when the case
ran; the page says either above the decisions. A case without that step has neither. compared is False for a case whose result holds
no findings: nothing was compared, as when the run failed before the comparison or had no version to compare with; the page then
shows no comparison.

The marks. doc_marks and po_marks mark the lines that the values of the differences (the rows of `flags`) were read from, on the
pages of the supplier's document and of the selected version's PDF (the file whose pages po_pages holds): the same sources that a
row cites as "p<page> r<line>", the document's value marking the supplier's document and the PO's value the purchase order. A mark
(LineMark) is the line's page, the line's box in pixels of the page image as _pages renders it at DPI (its box in points by
line_boxes of aid/readers/pdf_text.py, measured from the page's top left corner, where the image starts also on a page whose
MediaBox does not start at 0 0, times DPI/72) and the item of its row. Only a PDF gets marks: a PNG or an HTML cart, an export, a
scan without a text layer and a file that is gone get none, and so does a source whose line has no box. A page whose image differs
from the page's size in points times DPI/72 by more than 2 pixels (a page cut to a crop box) gets none, and so do a page that its
/Rotate turns, which the aid does not mark (its text layer and its turned image need not agree where a line stands, as with a turn
written as 90.0), and a line that does not lie on the page's image (text of the text layer printed above or beside the page, hidden
or cut off), so that a mark is never drawn in the wrong place; reading the boxes never raises into the page: any error means no
marks. The matches and the uncompared items are not marked, but for a line that could not be paired (below): its lines get a
mark whose edge the page draws dashed (LineMark.dashed), the supplier's line on the supplier's document and each candidate line of
the purchase order on the purchase order, once each, by the first item of the line; such a line is marked where a source of its
reading cites it (its item code's, else its description's, else that of another of its values), by the same rules as above. A
price item whose basis is in doubt (the pipeline's rule K01, BASIS_DOUBT) is uncompared and has no values, so the supplier's lines
whose basis is in doubt are marked too, as a difference is, by the item and by the line's unit price as step 02 read it, else by
another of its values as a line that could not be paired is (_doubted_lines), so that the buyer finds the line its block names. The
page draws the marks on the page images it shows, each with the number of its point (LineMark.number, which the view leaves
empty: aid/review/page.py numbers the points).

A line that could not be paired (P25 of the open work packages, points 2 and 3). The review items whose reason is "match uncertain"
on an uncompared item of that reason (an uncertain pair of the matching, which compares nothing of its lines) are in `unpaired`
(Unpaired), by item id: the supplier's lines of the pair, the first as the number the page names it by (its id when that is a
whole number, else its place in the reading), and the cause, read from the reading of the supplier's document that the case was
compared on (step 02 of the case, read_document): "unsure" when that line's item code is marked uncertain, "missing" when it has
none, else "other" (a code on several lines of the order, the code of another line, a line claimed twice, candidates by their
description only, or a reading that cannot be read). The page shows the items of one such line as one point.
"""
import io
import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Literal, get_args

from PIL import Image
from pydantic import BaseModel

from aid.case import Case
from aid.comparison import Findings, Flag, Match, Uncompared
from aid.messaging import _append_line           # the lines of a file of records, appended as the messaging module appends them
from aid.pipeline import BASIS_DOUBT, LOOKS, RESULT_FILE, UNADDRESSED, UNSENT, CaseResult, ReviewItem, asked_by_the_run
from aid.po_store import PoStore, PoVersion
from aid.readers.pdf_text import line_boxes, page_count, render_page
from aid.routing import CaseContext, findings_by_id
from aid.routing import _shown                   # a value as the routing's questions show it
from aid.schema import DocLine, DocValue, Document
from aid.tryout_mark import case_is_tryout, tryout_case

DECISIONS_FILE = "decisions.jsonl"
CAPTURE_FILE = "capture.json"                    # what the capture server keeps of its case, in the case folder (aid/capture_server.py)
DPI = 100
MARK_FIT = 2                                     # pixels: a page image farther than this from its page's size gets no marks
Decision = Literal["confirm", "keep", "ask", "unresolved"]


class CaseSummary(BaseModel):
    """A case in the list of the open cases."""
    case_id: str
    po_number: str | None
    supplier: str | None
    status: str
    opened_at: str                               # from case.json
    items: int                                   # the number of review items, a settled one left out (ReviewItem.settled)
    tryout: bool = False                         # whether the case is made from a try-out (aid/tryout_mark.py)


class LineBasis(BaseModel):
    """The price basis of a document line of a price row, as step 02 holds it (see the module docstring)."""
    line_id: str
    basis: DocValue                              # the line's price_basis, with its origin and its doubt (aid/schema.py)
    po_basis: str | None                         # the PO line's basis on a difference or a match ("1" when it states none), else None


class FlagRow(BaseModel):
    """One row of a list of the page (see the module docstring)."""
    item_id: str
    field: str
    line: str                                    # the PO line ids joined by ", ", else the document line ids
    po_value: str
    doc_value: str
    po_source: str
    doc_source: str
    thumbnail: bytes | None
    reason: str = ""
    bases: list[LineBasis] = []                  # a price row's document lines with their bases, when one came from elsewhere


class EnteredValue(BaseModel):
    """A value entered in Exact that the case was compared with in place of the selected version's own (step 03_entered)."""
    line: str                                    # the line id in the selected version
    field: str                                   # "price", "delivery_date" or "quantity"
    value: str                                   # the entered value, in normal form


class LineMark(BaseModel):
    """A line of a document that a difference was read from, or a line of a line that could not be paired, as the page marks it (see
    the module docstring)."""
    page: int                                    # counted from 1
    box: tuple[float, float, float, float]       # left, top, right, bottom, in pixels of the page image of _pages, at DPI
    item_id: str                                 # the row of the differences that cites the line, or the first item of the unpaired line
    number: int | None = None                    # the number of its point on the page (point_groups of aid/review/page.py); the view gives none
    dashed: bool = False                         # a line of a line that could not be paired: the page draws its edge dashed


class Unpaired(BaseModel):
    """A review item "match uncertain": the supplier's line that could not be paired, and why, as the case's records give it (see the
    module docstring)."""
    doc_lines: tuple[str, ...]                   # the line ids of the supplier's document in the uncertain pair, as the reading gives them
    line: int | None                             # the first of them as the number the page names it by; None when the reading lacks it
    cause: Literal["unsure", "missing", "other"]


class CaseView(BaseModel, arbitrary_types_allowed=True):
    """One case as the page shows it (see the module docstring)."""
    summary: CaseSummary
    doc_pages: list[bytes]
    po_pages: list[bytes]
    flags: list[FlagRow]
    matches: list[FlagRow]
    uncompared: list[FlagRow]
    decisions: dict[str, str]                    # item_id -> its last decision
    reapproval_banner: bool
    entered: list[EnteredValue] = []             # the values entered in Exact that took the place of the selected version's own
    entered_unread: bool = False                 # the list of them could not be read when the case ran
    compared: bool = True                        # False when nothing was compared: the result holds no findings
    doc_marks: list[LineMark] = []               # the lines of the supplier's document that the differences were read from
    po_marks: list[LineMark] = []                # the lines of the selected version's PDF that the differences were read from
    unpaired: dict[str, Unpaired] = {}           # the review items "match uncertain", by item id, with their line and its cause
    required_items: set[str] = set()


# --- the open cases and the view ---

def list_open_cases(cases_root: Path) -> list[CaseSummary]:
    """The cases under cases_root whose saved result is in review, in the order they were opened (then by id). A folder without a
    case.json or a result is not listed, and neither is a result that cannot be read, which the pipeline's count of closed cases
    skips as well, nor a case of the capture server that is marked as replaced (marked_replaced)."""
    return _list_cases(cases_root, lambda root, result: result.status == "review")


def marked_replaced(root: Path) -> bool:
    """Whether the case of the folder is a case of the capture server that is marked as replaced by another: its capture.json holds
    replaced_by, which the server writes before it finishes the case as replaced (aid/capture_server.py, _replace). From the mark
    on the page offers the case no more, and a decision, a close and an undo on it are refused, as on a case finished as replaced
    (aid/review/close.py), also while that finish is still missing: a decision saved then would never be carried out. A folder
    without the file, or whose file cannot be read as an object, is not marked."""
    try:
        meta = json.loads((Path(root) / CAPTURE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(meta, dict) and meta.get("replaced_by") is not None


def _list_cases(cases_root: Path, listed: Callable[[Path, CaseResult], bool]) -> list[CaseSummary]:
    """The cases under cases_root for which listed(case root, saved result) is true, as list_open_cases gives them, each with whether
    it is made from a try-out (case_is_tryout of aid/tryout_mark.py), which is asked of these cases only. A capture case marked as
    replaced (marked_replaced) is never among them."""
    summaries = []
    for path in Path(cases_root).glob(f"*/steps/{RESULT_FILE}"):
        root = path.parents[1]
        try:
            meta = json.loads((root / "case.json").read_text(encoding="utf-8"))
            result = CaseResult.model_validate_json(path.read_text(encoding="utf-8"))
            summary = _summary(root.name, meta, result)
        except (OSError, ValueError, KeyError):
            continue
        if listed(root, result) and not marked_replaced(root):
            summaries.append(summary.model_copy(update={"tryout": case_is_tryout(cases_root, root.name)}))
    return sorted(summaries, key=lambda summary: (summary.opened_at, summary.case_id))


def load_case_view(case: Case, store: PoStore | None = None) -> CaseView:
    """The case as the page shows it (see the module docstring). A case without a result raises FileNotFoundError. When the store's
    copy of the selected version's PDF (its po.pdf) is not where step 01 names it (the folder of the aid was moved), the same
    version is looked up in `store`, the store as it is now, which gives the po.pdf of the version's own folder; a look from an
    export names its export, which has no pages and is not looked up."""
    result = _saved_result(case)
    meta = json.loads((case.root / "case.json").read_text(encoding="utf-8"))
    context = _context(case, result)
    flags, matches, uncompared, read = _rows(result, _bases(case), context.po_basis)
    reading = _reading(case)
    unpaired, doc_lines, po_lines = _unpaired(result, reading)
    version = _selected_version(case, result)
    pdf = version.pdf_path if version is not None else None
    if version is not None and store is not None and Path(pdf).name == "po.pdf" and not Path(pdf).is_file():
        pdf = next((stored.pdf_path for stored in store.versions(version.po_number) if stored.version == version.version), pdf)
    summary = _summary(case.case_id, meta, result).model_copy(update={"tryout": tryout_case(case)})
    entered, unread = _entered(case)
    document = case.input_files[0] if case.input_files else None
    doc_pages, po_pages = _pages(document), _pages(pdf)
    return CaseView(summary=summary, doc_pages=doc_pages, po_pages=po_pages, flags=flags, matches=matches, uncompared=uncompared,
                    decisions={item_id: record["decision"] for item_id, record in _decisions(case).items()},
                    reapproval_banner=bool(context.po_above_authorization), entered=entered, entered_unread=unread,
                    compared=result.findings is not None,
                    doc_marks=_dashed(_marks(document, doc_pages, [(item_id, doc) for item_id, _, doc in read] + _cited_lines(reading, doc_lines)
                                             + _doubted_lines(reading, uncompared)), unpaired),
                    po_marks=_dashed(_marks(pdf, po_pages, [(item_id, po) for item_id, po, _ in read]
                                            + _cited_lines(version.document if version is not None else None, po_lines)), unpaired),
                    unpaired=unpaired, required_items=required_review_items(result))


def required_review_items(result: CaseResult) -> set[str]:
    """Items that need a buyer decision before closing. A message that could not be sent is retried at close."""
    return {item.item_id for item in result.review_items if not item.settled and item.reason not in (UNSENT, UNADDRESSED)}


def _reading(case: Case) -> Document | None:
    """The reading of the supplier's document that the case was compared on, as its step 02 recorded it; None for a case without
    the step, or whose step cannot be read as a reading."""
    try:
        return Document.model_validate(case.read_step("read_document"))
    except (OSError, ValueError, TypeError):
        return None


def _unpaired(result: CaseResult, reading: Document | None) -> tuple[dict[str, Unpaired], list[tuple[str, str]], list[tuple[str, str]]]:
    """The review items "match uncertain" of the case (P25, see the module docstring), by item id: each item whose reason is "match
    uncertain" on an uncompared item of that reason, with the supplier's lines of its uncertain pair, the first of them as a number
    and the cause. Then, for the marks, the first item of each such line of the supplier with that line's id, and the first item
    of each candidate line of the purchase order with that line's id. A settled item is left out, as the page leaves it out."""
    by_id = findings_by_id(result.findings) if result.findings is not None else {}
    unpaired, doc_lines, po_lines = {}, {}, {}
    for item in result.review_items:
        finding = by_id.get(item.finding_id)
        if item.settled or item.reason != "match uncertain" or not isinstance(finding, Uncompared) or finding.reason != "match uncertain":
            continue
        unpaired[item.item_id] = Unpaired(doc_lines=tuple(finding.doc_line_ids), line=_line_number(reading, finding.doc_line_ids),
                                          cause=_cause(reading, finding.doc_line_ids))
        for line_id in finding.doc_line_ids:
            doc_lines.setdefault(line_id, item.item_id)
        for line_id in finding.po_line_ids:
            po_lines.setdefault(line_id, item.item_id)
    return unpaired, [(item_id, line_id) for line_id, item_id in doc_lines.items()], [(item_id, line_id) for line_id, item_id in po_lines.items()]


def _line_number(reading: Document | None, line_ids: list[str]) -> int | None:
    """The number the page names the first supplier's line of `line_ids` by: its id when that is a whole number, as the readers
    number the lines, else its place in the reading counted from 1; None without a line, or when the reading does not hold it."""
    if not line_ids:
        return None
    if line_ids[0].isdecimal():                  # not isdigit, which also takes a superscript two that int() refuses
        return int(line_ids[0])
    places = [line.line_id for line in reading.lines] if reading is not None else []
    return places.index(line_ids[0]) + 1 if line_ids[0] in places else None


def _cause(reading: Document | None, line_ids: list[str]) -> str:
    """Why the supplier's line could not be paired, as its reading gives it: "unsure" when the item code of its first line is marked
    uncertain, "missing" when that line has no item code, else "other" (a code on several lines of the order, the code of another
    line, a line claimed twice, candidates by their description only), and "other" too when the reading does not hold the line."""
    line = next((line for line in (reading.lines if reading is not None else []) if line_ids and line.line_id == line_ids[0]), None)
    if line is None:
        return "other"
    if line.item_code.uncertain:
        return "unsure"
    return "missing" if line.item_code.value is None and not (line.item_code.text or "").strip() else "other"


def _cited_lines(document: Document | None, lines: list[tuple[str, str]]) -> list[tuple[str, DocValue | None]]:
    """For each (item id, line id) the item id with a value of that line of the document that has a source (_marks marks the line
    the source cites): its item code, else its description, else the first of its other values with a source."""
    found = {line.line_id: line for line in (document.lines if document is not None else [])}
    cited = []
    for item_id, line_id in lines:
        line = found.get(line_id)
        values = [getattr(line, name) for name in DocLine.model_fields if name != "line_id"] if line is not None else []
        cited.append((item_id, next((value for value in values if value.source is not None), None)))
    return cited


def _doubted_lines(reading: Document | None, uncompared: list[FlagRow]) -> list[tuple[str, DocValue | None]]:
    """For each uncompared row of a price item whose basis is in doubt (BASIS_DOUBT), each of its document lines whose basis is in
    doubt with the item id: that line's unit price as the reading holds it when it has a source, else a value of the line with a
    source (_cited_lines); none without a reading."""
    found = {line.line_id: line for line in (reading.lines if reading is not None else [])}
    doubted = []
    for row in uncompared:
        if row.reason != BASIS_DOUBT:
            continue
        for one in row.bases:
            line = found.get(one.line_id)
            if one.basis.doubt is None or line is None:
                continue
            doubted += [(row.item_id, line.unit_price)] if line.unit_price.source is not None else _cited_lines(reading, [(row.item_id, one.line_id)])
    return doubted


def _dashed(marks: list[LineMark], unpaired: dict[str, Unpaired]) -> list[LineMark]:
    """The marks with a dashed edge for those of an unpaired line (their item is in `unpaired`)."""
    return [mark.model_copy(update={"dashed": True}) if mark.item_id in unpaired else mark for mark in marks]


def _entered(case: Case) -> tuple[list[EnteredValue], bool]:
    """The values of the case's step 03_entered, and whether that step says that the list could not be read; none and False for a
    case without the step, or whose step cannot be read."""
    try:
        step = case.read_step("entered")
        values = [EnteredValue(line=one["line_id"], field=one["field"], value=one["entered"]) for one in step["replaced"]]
        return values, step.get("unread") is True
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return [], False


def _bases(case: Case) -> dict[str, DocValue]:
    """The price basis of each line of the case's step 02, by line id, the last line of an id counting as in the comparison
    (aid/comparison.py); none for a case without the step, or whose step cannot be read as a document."""
    try:
        document = Document.model_validate(case.read_step("read_document"))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}
    return {line.line_id: line.price_basis for line in document.lines}


def _summary(case_id: str, meta: dict, result: CaseResult) -> CaseSummary:
    return CaseSummary(case_id=case_id, po_number=meta.get("po_number"), supplier=result.supplier, status=result.status,
                       opened_at=meta["opened_at"], items=sum(not item.settled for item in result.review_items))


def _rows(result: CaseResult, bases: dict[str, DocValue], po_basis: dict[str, str]) -> tuple[
        list[FlagRow], list[FlagRow], list[FlagRow], list[tuple[str, DocValue | None, DocValue | None]]]:
    """The rows of the three lists (see the module docstring), and for each row of `flags` its item id with the PO's and the
    document's value it shows, whose sources it cites (_values). bases is the price basis of each line of step 02 (_bases) and
    po_basis that of each PO line that states one, as the routing context holds them, from which a price row takes its bases."""
    findings = result.findings or Findings(version=None, flags=[], matches=[], uncompared=[])
    by_id = findings_by_id(findings)
    naming: dict[str, ReviewItem] = {}           # finding id -> the first review item that names it
    for item in result.review_items:
        if item.finding_id is not None:
            naming.setdefault(item.finding_id, item)
    flags, uncompared, read = [], [], []
    for finding_id, finding in by_id.items():
        item = naming.get(finding_id)
        row = _row(item.item_id if item else finding_id, finding, item, bases, po_basis)
        if isinstance(finding, Flag):
            flags.append(row)
            read.append((row.item_id, *_values(finding, item)))
        else:
            uncompared.append(row)
    matches = [_row(f"M{n}", match, None, bases, po_basis) for n, match in enumerate(findings.matches, 1)]
    shown = {row.item_id for row in flags + uncompared}
    for item in result.review_items:
        if item.item_id not in shown and not item.settled:
            flags.append(_row(item.item_id, by_id.get(item.finding_id), item, bases, po_basis))
            read.append((item.item_id, *_values(by_id.get(item.finding_id), item)))
    return flags, matches, uncompared, read


def _row(item_id: str, finding: Flag | Match | Uncompared | None, item: ReviewItem | None = None,
         bases: dict[str, DocValue] | None = None, po_basis: dict[str, str] | None = None) -> FlagRow:
    """The row of a finding, or of a review item without one; item is the review item the row is decided by, if any. A price row
    holds the bases of its document lines (_line_bases), from the bases of step 02 and of the PO lines (_rows)."""
    line_bases = _line_bases(finding, bases or {}, po_basis or {})
    if isinstance(finding, Match):
        return FlagRow(item_id=item_id, field=finding.field, line=_line(finding), po_value=finding.value, doc_value=finding.value,
                       po_source="", doc_source="", thumbnail=None, bases=line_bases)
    flag = finding if isinstance(finding, Flag) else None
    po_value, doc_value = _values(finding, item)
    own = flag.detail if flag else (finding.reason if finding is not None else "")
    field = finding.field if finding is not None else (item.field or "" if item else "")
    return FlagRow(item_id=item_id, field=field, line=_line(finding) if finding is not None else "", po_value=_shown(po_value),
                   doc_value=_shown(doc_value), po_source=_cited(po_value), doc_source=_cited(doc_value), thumbnail=None,
                   reason=item.reason if item is not None else own, bases=line_bases)


def _line_bases(finding: Flag | Match | Uncompared | None, bases: dict[str, DocValue], po_basis: dict[str, str]) -> list[LineBasis]:
    """The bases of a price row (see the module docstring): the price basis of each document line of its finding that step 02 holds,
    with the basis of its PO line on a difference or a match ("1" for a PO line that states none, as the routing takes it), and
    without one on an uncompared item, whose price was neither converted nor compared. None when no basis of them has an origin
    or a doubt, so that a row with nothing to say of its basis stays as it was."""
    if finding is None or finding.field != "price":
        return []
    po = po_basis.get(finding.po_line_ids[0], "1") if not isinstance(finding, Uncompared) and finding.po_line_ids else None
    found = [LineBasis(line_id=line_id, basis=bases[line_id], po_basis=po) for line_id in finding.doc_line_ids if line_id in bases]
    return found if any(one.basis.origin is not None or one.basis.doubt is not None for one in found) else []


def _values(finding: Flag | Uncompared | None, item: ReviewItem | None) -> tuple[DocValue | None, DocValue | None]:
    """The PO's and the document's value of a row that is not a match: the flag's, else the review item's."""
    if isinstance(finding, Flag):
        return finding.po_value, finding.doc_value
    return (item.po_value, item.doc_value) if item is not None else (None, None)


def _line(finding: Flag | Match | Uncompared) -> str:
    return ", ".join(finding.po_line_ids) or ", ".join(finding.doc_line_ids)


def _cited(value: DocValue | None) -> str:
    """Where a value is printed, as "p<page> r<line>: <text>"; "" without a source."""
    if value is None or value.source is None:
        return ""
    return f"p{value.source.page} r{value.source.line}: {value.source.text}"


def _pages(path: Path | None) -> list[bytes]:
    """The pages of a document as PNG images at DPI: those of a PDF, the bytes of a PNG, none of anything else (an HTML cart, an
    export) or of a file that is not there."""
    if path is None or not Path(path).is_file():
        return []
    suffix = Path(path).suffix.lower()
    if suffix == ".pdf":
        return [render_page(path, number, dpi=DPI) for number in range(1, page_count(path) + 1)]
    return [Path(path).read_bytes()] if suffix == ".png" else []


def _marks(path: Path | None, pages: list[bytes], read: list[tuple[str, DocValue | None]]) -> list[LineMark]:
    """The marks of the lines that the values `read` were read from, each with the item id of its row, on the pages of the document
    at `path` as _pages rendered them (`pages`): only on a PDF, only for a source whose line has a box, only on an upright page whose
    image is the page's size at DPI to within MARK_FIT pixels, and only for a box that lies on that image once it is measured from
    the page's corner (see the module docstring). Reading the boxes never raises: a PDF that cannot be read for any reason gives no
    marks."""
    sources = [(item_id, value.source) for item_id, value in read if value is not None and value.source is not None]
    if not sources or not pages or path is None or Path(path).suffix.lower() != ".pdf":
        return []
    scale = DPI / 72
    marks = []
    try:
        boxes = line_boxes(path)
        sizes = {number: _fitted(png, boxes.pages.get(number), scale) for number, png in enumerate(pages, 1)}
        for item_id, source in sources:
            box, size = boxes.lines.get((source.page, source.line)), sizes.get(source.page)
            if box is None or size is None or boxes.turns[source.page]:      # a turned page is not marked (module docstring)
                continue
            x, y = boxes.origins[source.page]                  # the page's corner: its image starts there
            left, top, right, bottom = ((box[0] - x) * scale, (box[1] - y) * scale, (box[2] - x) * scale, (box[3] - y) * scale)
            if 0 <= left < right <= size[0] and 0 <= top < bottom <= size[1]:
                marks.append(LineMark(page=source.page, box=(left, top, right, bottom), item_id=item_id))
    except Exception:                            # any fault of the file or of its reading means no marks, never a fault of the page
        return []
    return marks


def _fitted(png: bytes, size: tuple[float, float] | None, scale: float) -> tuple[int, int] | None:
    """The width and the height in pixels of the page image `png` when it is the page's size in points (`size`) at `scale` pixels a
    point, to within MARK_FIT pixels; None when it is not, or when the page's size is not known."""
    if size is None:
        return None
    with Image.open(io.BytesIO(png)) as image:
        width, height = image.size
    return (width, height) if abs(width - size[0] * scale) <= MARK_FIT and abs(height - size[1] * scale) <= MARK_FIT else None


def _saved_result(case: Case) -> CaseResult:
    return CaseResult.model_validate_json((case.root / "steps" / RESULT_FILE).read_text(encoding="utf-8"))


def _selected_version(case: Case, result: CaseResult) -> PoVersion | None:
    """The version the run selected, as step 01 holds it; None without a selected version or without step 01."""
    if result.version is None or result.version.version is None:
        return None
    try:
        versions = case.read_step("po_versions")["versions"]
    except FileNotFoundError:
        return None
    return next((PoVersion.model_validate(version) for version in versions if version["version"] == result.version.version), None)


def _context(case: Case, result: CaseResult) -> CaseContext:
    """The routing context of the case as step 06 holds it; without step 06, one made from the selected version of step 01 (its
    item codes and whether it is above the authorization) and the case."""
    try:
        return CaseContext.model_validate(case.read_step("route")["context"])
    except FileNotFoundError:
        pass
    version = _selected_version(case, result)
    lines = version.document.lines if version is not None else []
    return CaseContext(supplier=result.supplier or "", po_number=case.po_number or "",
                       version=result.version.version if result.version is not None else None, po_date={},
                       po_item_code={line.line_id: line.item_code.value for line in lines if line.item_code.value is not None},
                       po_above_authorization=version.above_authorization if version is not None else None, supplier_lead_time_days=None,
                       cases_seen_for_supplier=0, document_path=str(case.input_files[0]) if case.input_files else "", kind=case.kind)


def _decisions(case: Case) -> dict[str, dict]:
    """The last decision of each item in decisions.jsonl, by item id; {} without the file. A line that is not a decision raises
    ValueError naming the file and the line: a damaged record is not read around."""
    return _decision_log(case)[0]


def _decision_log(case: Case) -> tuple[dict[str, dict], dict[str, int], int]:
    """The last decision of each item in decisions.jsonl by item id (_decisions), the number of the line each stands on, and the
    number of the last line that holds a decision (0 without one). The file is only ever added to, so a line number tells a
    decision made after a close from the one that close carried out, also when both were made within one second."""
    path = case.root / DECISIONS_FILE
    if not path.exists():
        return {}, {}, 0
    latest, lines, last = {}, {}, 0
    for number, line in enumerate(path.read_bytes().split(b"\n"), start=1):
        if line.strip():
            try:
                record = json.loads(line)
                latest[record["item_id"]] = record
            except (ValueError, KeyError, TypeError) as error:
                raise ValueError(f"{path}, line {number}: not a decision") from error
            lines[record["item_id"]], last = number, number
    return latest, lines, last


# --- the decisions ---

class NothingAsked(ValueError):
    """"ask" on a case made from a try-out document (aid/tryout_mark.py): the aid sends nothing about it to a supplier."""


class CaseClosed(ValueError):
    """A decision on a case that is already closed: closed cases take no new decisions."""


def decide(case: Case, item_id: str, decision: Decision, article_update: bool = False) -> None:
    """Record the buyer's decision on a review item: append {"item_id", "decision", "article_update", "at"} to <case
    root>/decisions.jsonl, "at" being the time now to the second. The last decision of an item counts; close_case carries it out.

    "confirm" takes the supplier's value into the system, "keep" keeps the PO's value, "ask" asks the supplier, "unresolved" leaves
    the item open. On an item without a finding, "confirm" and "keep" both acknowledge it. article_update, on a price, also updates
    the article's price. Refused with ValueError, recording nothing: a decision that is not one of the four, an item that is not a
    review item of the case, and "ask" on an item without a finding (there is no value to ask about; but the item of a bounce or
    a silence of a question the run asked itself takes it, and the close asks that question again: asked_by_the_run of
    aid/pipeline.py, ruling C4 of the clean-up of Task 44), on a cart (the buyer
    corrects a cart or its PO before ordering) or on an item that asks him to look in Exact, because a write was made and not
    verified or its outcome is not known (it is no question for the supplier: "confirm" lets the change stand and "keep" has the
    close put the old value back, see close_case). "ask" on any item of a case made from a try-out document is refused with
    NothingAsked, a ValueError of its own, since the aid sends nothing about a try-out (aid/tryout_mark.py). Any decision on a
    capture case that is marked as replaced (marked_replaced) is refused too: another case took its place. The capture server is
    another process and marks without a lock, so the mark is looked at twice: before anything else, and again after the line was
    appended. When the case was marked meanwhile, the line is taken out again (_take_back) and the decision refused in the same
    way, so that no decision is saved in a case that is finished as replaced; the server, for its part, reads a case again after
    its mark and takes the mark back when it then finds a decision (aid/capture_server.py, _replace)."""
    if decision not in get_args(Decision):
        raise ValueError(f"unknown decision {decision!r}: expected one of {', '.join(get_args(Decision))}")
    if marked_replaced(case.root):
        raise ValueError(f"case {case.case_id} was replaced by another case, so no decision is taken on it")
    result = _saved_result(case)
    item = next((item for item in result.review_items if item.item_id == item_id), None)
    if item is None:
        raise ValueError(f"case {case.case_id} has no review item {item_id!r}")
    if decision == "ask" and tryout_case(case):
        raise NothingAsked(f"case {case.case_id} is made from a try-out document, so nothing about it is sent to a supplier")
    if decision == "ask" and item.finding_id is None and asked_by_the_run(result, item) is None:
        raise ValueError(f"{item_id} is about the whole case and names no value, so there is no question to ask the supplier")
    if decision == "ask" and case.kind == "cart":
        raise ValueError("a cart is not asked about: the buyer corrects the cart or the PO before ordering")
    if decision == "ask" and item.reason in LOOKS:
        raise ValueError(f"{item_id} asks for a look in Exact after a write of the aid, which is no question for the supplier")
    record = {"item_id": item_id, "decision": decision, "article_update": bool(article_update), "at": datetime.now().isoformat(timespec="seconds")}
    path, line = case.root / DECISIONS_FILE, json.dumps(record, ensure_ascii=False)
    _append_line(path, line)
    if marked_replaced(case.root):               # marked between the first look and the append: the line is not left in the case
        _take_back(path, line)
        raise ValueError(f"case {case.case_id} was replaced by another case, so no decision is taken on it")
    if _saved_result(case).status == "closed":   # already closed, or closed in another tab before the append
        _take_back(path, line)
        raise CaseClosed(f"case {case.case_id} is already closed, so no decision is taken on it")


def _take_back(path: Path, line: str) -> None:
    """Take the line that this decision just appended out of the file again, and no other: the file's tail is compared with the
    line, and only when the tail is that line is it cut off. A file that holds nothing after that is removed. When another line
    was appended behind it in the same instant, the file is left as it is. (On a file that did not end with a newline the
    append put one before its line; that newline stays.)"""
    own = line.encode("utf-8") + b"\n"
    with open(path, "rb+") as f:
        data = f.read()
        if not data.endswith(own):
            return
        f.truncate(len(data) - len(own))
    if len(data) == len(own):
        path.unlink(missing_ok=True)


# The close and the page, imported here after the view they build on (see the module docstring).
from aid.review.close import close_case, undo  # noqa: E402,F401
from aid.review.page import build_app, import_gradio, page_rows  # noqa: E402,F401
