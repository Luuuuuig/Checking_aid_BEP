"""What the aid would have done without the rule that sent the whole case to the buyer (point 6 of the facts round).

For a case whose one action is rule R11 (a new supplier, or one the buyer marked: the reading is trusted) every point wears the reason of
the case, so that the buyer cannot tell a point the aid would have settled by itself from one it would have refused. This module calls
route of aid/routing.py, read only, on the stored findings and the stored context of step 06, with the supplier counted as no longer new
and not marked, and with the thresholds the run was made with, and says for each point which action fires: the price or the date taken
over, a question to the supplier, or a point that would have come to the buyer anyway, with its reason. A case without any finding says
that there is none. For the rules G01, I01, L01, C01 to C05 and R09, where the order or the reading is in doubt (WHOLE), no verdict is made:
that reason stands once above the points, and each point shows the finding's own. Nothing is written, sent or changed, and no rule is bent:
routing is only called."""
from collections.abc import Mapping
from decimal import Decimal
from typing import NamedTuple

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


class Verdict(NamedTuple):
    """What the aid would have done with a point: in few words, with why the case came to the buyer, and as a whole sentence."""
    short: str
    whole: str


def verdicts(data: CaseData, today: Settings, strings: dict[str, str], language: str, over: Mapping[str, str] = {}) -> dict[str, Verdict]:
    """The line in the place of the reason of each point of the case, by item id, in the language: the verdict of an R11 case. `over` says
    of a point which limit its difference passes (Size.over). Points that need no line are left out; any fault gives {}."""
    try:
        actions = data.result.actions
        r11 = len(actions) == 1 and actions[0].rule_id == "R11" and data.findings is not None and data.context is not None
        return _r11(data, today, strings, language, over) if r11 else {}
    except Exception:
        return {}


# The reasons of the whole-case rules that make no verdict (G01, I01, L01, C01 to C05, the version item of R09, D01 and M01 of
# aid/linked.py, and S02 to S06 of aid/safe_mode.py), or the text each begins with: the order or the reading is in doubt, so that reason
# stands once above the points, the finding's own reason at each of them, and nothing is said of what the aid would have done.
WHOLE = (GUESSED_PO, GUESSED_CART, UNREAD_LIST, NO_VERSION, INCOMPLETE, SCAN_CUT_OFF, SCAN_DARK, SCAN_TOTAL, SCAN_UPRIGHT, SCAN_ALONE, linked.OLDER, linked.SEVERAL,
         safe_mode.OTHER_ORDER, safe_mode.NOT_PRINTED, safe_mode.PROGRAM_SENTENCE, safe_mode.NO_TEXT, safe_mode.TEXT_TOTAL,
         safe_mode.ROW_NOT_READ)


def _r11(data: CaseData, today: Settings, strings: dict[str, str], language: str, over: Mapping[str, str]) -> dict[str, Verdict]:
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
    marked = any(item.reason == "supplier marked for review" for item, _ in data.items.values())
    why, reason = strings["verdict_marked" if marked else "verdict_new"], strings[f"reason:{WHOLE_CASE[marked]}"]

    def said(key: str, short: dict | None = None, **values) -> Verdict:
        return Verdict(strings[f"{key}_short"].format(**{"why": reason, **values, **(short or {})}), strings[key].format(**values))
    for item_id, (item, finding) in data.items.items():
        if item.finding_id is None:
            if not findings.flags and not findings.uncompared:
                out[item_id] = said("verdict_none", n=len(findings.matches), why=why)
            continue
        action = by_finding.get(item.finding_id)
        if action is None:
            continue
        rule = action.base_rule_id or action.rule_id
        pct = f"{limits.price_pct.normalize():f}" if limits.price_pct is not None else ""
        if action.route == "AUTO" and action.rule_id in ("R04", "R10") and rule == "R04":
            out[item_id] = said("verdict_price", pct=pct, abs=_money(limits.price_abs, language))
        elif action.route == "AUTO" and rule == "R02":
            out[item_id] = said("verdict_date")
        elif action.route == "ASK":
            out[item_id] = said("verdict_ask", supplier=data.result.supplier or strings["done_supplier"])
        elif action.route == "REVIEW":
            label = reason_label(action.reason, strings)
            if label is not None:
                passed = over.get(item_id) or label
                out[item_id] = said("verdict_review", {"reason": f"{passed[:1].lower()}{passed[1:]}"}, reason=label)
    return out


def _money(amount: Decimal | None, language: str) -> str:
    """A limit in euros in the form of the language."""
    return "" if amount is None else format(amount.quantize(Decimal("0.01")), "f").replace(".", "," if language == "nl" else ".")
