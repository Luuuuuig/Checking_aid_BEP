"""What the aid would have done without the rule that sent the whole case to the buyer (point 6 of the facts round).

For a case whose one action is rule R11 (a new supplier, or one the buyer marked: the reading is trusted) every point wears the reason of
the case, so that the buyer cannot tell a point the aid would have settled by itself from one it would have refused. This module calls
route of aid/routing.py, read only, on the stored findings and the stored context of step 06, with the supplier counted as no longer new
and not marked, and with the thresholds the run was made with, and says for each point which action fires: the price or the date taken
over, a question to the supplier, or a point that would have come to the buyer anyway, with its reason. A case without any finding says
that there is none. For the rules G01, I01, L01, C01 to C05 and R09, where the order or the reading is in doubt, no verdict is made; the
point shows the finding's own reason instead. Nothing is written, sent or changed, and no rule is bent: routing is only called."""
from decimal import Decimal

from aid import linked, safe_mode
from aid.comparison import Flag, Uncompared
from aid.pipeline import (GUESSED_CART, GUESSED_PO, INCOMPLETE, NO_VERSION, SCAN_ALONE, SCAN_CUT_OFF, SCAN_DARK, SCAN_TOTAL, SCAN_UPRIGHT, UNREAD_LIST)
from aid.review.facts_data import CaseData
from aid.review.i18n import reason_label
from aid.routing import route
from aid.settings import Settings

WHOLE_CASE = ("new supplier", "supplier marked for review")


def own_reason(finding: Flag | Uncompared | None) -> str | None:
    """The reason of a finding by itself: the detail of a flag, the reason of an uncompared item; None for no finding."""
    return finding.detail if isinstance(finding, Flag) else finding.reason if isinstance(finding, Uncompared) else None


def verdicts(data: CaseData, today: Settings, strings: dict[str, str], language: str) -> dict[str, str]:
    """The line under the reason of each point of the case, by item id, in the language: the verdict of an R11 case, else the finding's
    own reason for the points of a whole-case rule that makes none. Points that need no line are left out; any fault gives {}."""
    try:
        return _verdicts(data, today, strings, language)
    except Exception:
        return {}


def _verdicts(data: CaseData, today: Settings, strings: dict[str, str], language: str) -> dict[str, str]:
    actions = data.result.actions
    whole = [item for item, _ in data.items.values() if item.finding_id is None and item.reason in WHOLE_CASE]
    if len(actions) == 1 and actions[0].rule_id == "R11" and data.findings is not None and data.context is not None:
        return _r11(data, today, strings, language, whole)
    out = {}
    for item_id, (item, finding) in data.items.items():
        own = own_reason(finding)
        if finding is not None and own is not None and item.reason != own and item.reason not in ("price above threshold",):
            label = reason_label(own, strings)
            if label is not None and item.reason.startswith(_OTHER_WHOLE):
                out[item_id] = strings["verdict_own"].format(reason=label)
    return out


# The reasons of the whole-case rules that make no verdict (G01, I01, L01, C01 to C05, the version item of R09, D01 and M01 of
# aid/linked.py, and S02 to S06 of aid/safe_mode.py), or the text each begins with: the order or the reading is in doubt, so the
# finding's own reason is shown and nothing is said of what the aid would have done.
_OTHER_WHOLE = (GUESSED_PO, GUESSED_CART, UNREAD_LIST, NO_VERSION, INCOMPLETE, SCAN_CUT_OFF, SCAN_DARK, SCAN_TOTAL, SCAN_UPRIGHT, SCAN_ALONE, linked.OLDER, linked.SEVERAL,
                safe_mode.OTHER_ORDER, safe_mode.NOT_PRINTED, safe_mode.PROGRAM_SENTENCE, safe_mode.NO_TEXT, safe_mode.TEXT_TOTAL,
                safe_mode.ROW_NOT_READ)


def _r11(data: CaseData, today: Settings, strings: dict[str, str], language: str, whole: list) -> dict[str, str]:
    findings, limits = data.findings, data.limits
    settings = today.model_copy(update={"first_cases_review": 0, "review_suppliers": [],
                                        **({"price_pct": limits.price_pct} if limits.price_pct is not None else {}),
                                        **({"price_abs": limits.price_abs} if limits.price_abs is not None else {}),
                                        **({"lead_time_tolerance_days": limits.tolerance_days} if limits.tolerance_days is not None else {})})
    context = data.context.model_copy(update={"cases_seen_for_supplier": 10 ** 6})
    would = route(findings, context, settings)
    by_finding = {}
    for action in would:
        for finding_id in action.finding_ids:
            by_finding.setdefault(finding_id, action)
    out = {}
    why = strings["verdict_marked" if any(item.reason == "supplier marked for review" for item, _ in data.items.values()) else "verdict_new"]
    for item_id, (item, finding) in data.items.items():
        if item.finding_id is None:
            if not findings.flags and not findings.uncompared:
                out[item_id] = strings["verdict_none"].format(n=len(findings.matches), why=why)
            continue
        action = by_finding.get(item.finding_id)
        if action is None:
            continue
        rule = action.base_rule_id or action.rule_id
        pct = f"{limits.price_pct.normalize():f}" if limits.price_pct is not None else ""
        if action.route == "AUTO" and action.rule_id in ("R04", "R10") and rule == "R04":
            out[item_id] = strings["verdict_price"].format(pct=pct, abs=_money(limits.price_abs, language))
        elif action.route == "AUTO" and rule == "R02":
            out[item_id] = strings["verdict_date"]
        elif action.route == "ASK":
            out[item_id] = strings["verdict_ask"].format(supplier=data.result.supplier or strings["done_supplier"])
        elif action.route == "REVIEW":
            label = reason_label(action.reason, strings)
            if label is not None:
                out[item_id] = strings["verdict_review"].format(reason=label)
    return out


def _money(amount: Decimal | None, language: str) -> str:
    """A limit in euros in the form of the language."""
    return "" if amount is None else format(amount.quantize(Decimal("0.01")), "f").replace(".", "," if language == "nl" else ".")
