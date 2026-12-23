"""What the facts of a point (aid/review/size_facts.py, line_facts.py, model_notes.py, verdict.py, done_notes.py) read from a case folder, and
the way they write a number. No module here imports the page library, and a record that cannot be read leaves a part out and raises nothing.

load_data reads a case once: its saved result, the review items that are not settled with the finding each names, the lines of the
selected version of the purchase order (step 01) and of the reading of the supplier's document (step 02), the routing context of
step 06 and the limits the run was made with. The limits are those in the audit record of the run (audit.json, "settings"), and
never the settings of today, so that a point says what the run did, also after the buyer changed a threshold. The lead time of
the supplier is that of the context. A case that has no audit record gives no limits, and the facts that need them are left out.

Numbers are written in the form of the language: the decimal comma in Dutch and the decimal point in English, amounts with the
decimals they have and at least two, a percentage with one decimal. Every sum is made with Decimal and compared exactly."""
import json
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import NamedTuple

from aid.case import Case
from aid.comparison import Findings, Flag, Uncompared
from aid.pipeline import CaseResult, ReviewItem
from aid.po_store import PoVersion
from aid.routing import CaseContext, findings_by_id
from aid.schema import DocLine, Document

_MARK = {"nl": ",", "en": "."}


class RunLimits(NamedTuple):
    """The limits a run was made with: the thresholds of the price rules, the margin of the date rules and the lead time of the supplier."""
    price_pct: Decimal | None
    price_abs: Decimal | None
    tolerance_days: int | None
    lead_time_days: int | None


class CaseData(NamedTuple):
    """The records of a case that the facts of a point read (see the module docstring)."""
    case: Case
    result: CaseResult
    items: dict[str, tuple[ReviewItem, Flag | Uncompared | None]]      # the review items that are not settled, by item id, with their finding
    findings: Findings | None
    po_lines: dict[str, DocLine]                                      # the lines of the selected version of the order
    doc_lines: dict[str, DocLine]                                     # the lines of the reading of the supplier's document
    context: CaseContext | None
    limits: RunLimits
    compared: dict[str, DocLine] = {}                                 # doc_lines as the comparison used them (compared_lines)


def load_data(case: Case) -> CaseData | None:
    """The records of the case as the facts read them; None when the saved result cannot be read. Any other record that is missing
    or cannot be read is left out: its lines, its context or its limits are then empty."""
    try:
        result = CaseResult.model_validate_json((case.root / "steps" / "08_result.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    by_id = findings_by_id(result.findings) if result.findings is not None else {}
    items = {item.item_id: (item, by_id.get(item.finding_id)) for item in result.review_items if not item.settled}
    po_lines: dict[str, DocLine] = {}
    try:
        if result.version is not None and result.version.version is not None:
            for version in case.read_step("po_versions")["versions"]:
                if version["version"] == result.version.version:
                    po_lines = {line.line_id: line for line in PoVersion.model_validate(version).document.lines}
    except (OSError, ValueError, KeyError, TypeError):
        po_lines = {}
    try:
        reading = Document.model_validate(case.read_step("read_document"))
        doc_lines = {line.line_id: line for line in reading.lines}
    except (OSError, ValueError, KeyError, TypeError):
        doc_lines = {}
    try:
        context = CaseContext.model_validate(case.read_step("route")["context"])
    except (OSError, ValueError, KeyError, TypeError):
        context = None
    return CaseData(case, result, items, result.findings, po_lines, doc_lines, context, run_limits(case, context), compared_lines(case, doc_lines))


def compared_lines(case: Case, doc_lines: dict[str, DocLine]) -> dict[str, DocLine]:
    """The document's lines by id as the comparison used them: the lines of the reading, the parts of each line that step 04_combined
    split (each the line with its part's quantity), and each line that step 05_pack_size read in pieces. A step that the case does not
    have or that cannot be read leaves its lines as they were."""
    lines = dict(doc_lines)
    try:
        for record in case.read_step("combined")["combined"]:
            original = lines[record["line_id"]]
            for part in record["parts"]:
                lines[part["line_id"]] = original.model_copy(update={"line_id": part["line_id"], "quantity": original.quantity.model_copy(
                    update={"value": part["quantity"]})})
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        for entry in case.read_step("pack_size")["converted"]:
            lines[str(entry["line_id"])] = DocLine.model_validate(entry["converted"])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return lines


def run_limits(case: Case, context: CaseContext | None) -> RunLimits:
    """The limits the run was made with, from the audit record of the case and the context of its routing; a limit that cannot be read
    is None."""
    try:
        settings = json.loads((case.root / "audit.json").read_text(encoding="utf-8"))["settings"]
    except (OSError, ValueError, KeyError, TypeError):
        settings = {}
    settings = settings if isinstance(settings, dict) else {}
    tolerance = settings.get("lead_time_tolerance_days")
    return RunLimits(decimal(settings.get("price_pct")), decimal(settings.get("price_abs")),
                     tolerance if isinstance(tolerance, int) and not isinstance(tolerance, bool) else None,
                     context.supplier_lead_time_days if context is not None else None)


def decimal(text: object) -> Decimal | None:
    """A finite number from a text in normal form (or a number); None for anything else."""
    try:
        found = Decimal(str(text))
    except (InvalidOperation, ValueError):
        return None
    return found if found.is_finite() else None


def shown(amount: Decimal, language: str, places: int | None = 2, at_least: int = 2) -> str:
    """A number in the form of the language: rounded half up to `places` decimals, or, with places None, with the decimals it has but
    at least `at_least` and without trailing zeros beyond them; a sign only for a negative number."""
    if places is not None:
        amount = amount.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    else:
        amount = amount.normalize()
        if -amount.as_tuple().exponent < at_least:
            amount = amount.quantize(Decimal(1).scaleb(-at_least))
    return format(amount, "f").replace(".", _MARK[language])


def whole(amount: Decimal, language: str) -> str:
    """A quantity: the number with the decimals it has and none that are zeros, 12 and 2,5."""
    return format(amount.normalize() if amount != amount.to_integral() else amount.to_integral(), "f").replace(".", _MARK[language])


def percent(amount: Decimal, language: str) -> str:
    """A percentage with one decimal, 12,0 %."""
    return f"{shown(amount, language, 1)} %"


def unit_word(line: DocLine | None, strings: dict[str, str]) -> str:
    """The unit of a line by its label (st for pieces), else as the line states it; "" when it states none."""
    value = (line.unit.value if line is not None else None) or ""
    return strings.get(f"unit:{value}", value) if value else ""


def first_line(ids: list[str], lines: dict[str, DocLine]) -> DocLine | None:
    """The line of the first of these ids that the lines hold; None when none."""
    return next((lines[one] for one in ids if one in lines), None)
