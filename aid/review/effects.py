"""What a choice on a point will do when the case is closed, in one line (point 4 of the facts round), and the one rule that says whether
"Overnemen" writes a change.

confirm_kind and confirm_writes are the rule of the close: "confirm" on a flag of the price, the delivery date or the quantity of one PO
line, whose document value is known, writes that value over the PO line's; on anything else it writes nothing and the buyer enters it
himself. The close (aid/review/close.py) and the page both ask these two functions, so that what the page says and what the close does
cannot differ; a test holds them equal on every point of the made-up set. The one exception is an extra line that is a standard charge
(freight, packing; the setting standard_charges, aid/charges.py): "confirm" on it adds a new line, and only the close can say which (its
charges_now), so its answer is given to the functions here as `added`: the id of the flag -> (its description, its amount).

sentences gives, for each review item, the line of each choice in both languages: which row comes on the list "In Exact invoeren" (with
the exact price when the comparison rounded it, and the article price when the tick is on), that nothing is prepared and the buyer enters
it himself, that "Houden" changes nothing and the supplier is not told, that a point of the whole case means the same for both, and that
an order above the limit asks the approver again. approval_needed says whether the banner about it shows: only when a choice that is
made would cause it. Display only; nothing here writes or sends."""
from typing import NamedTuple

from aid.comparison import Flag
from aid.review import size_facts
from aid.review.facts_data import CaseData
from aid.safe_mode import LINE_CHANGED, LINE_UNJUDGED, ROW_NOT_READ, names_another_order

WRITES = {"price": "po_line_price", "delivery_date": "po_line_date", "quantity": "po_line_quantity"}      # what "confirm" writes, by field


class Situation(NamedTuple):
    """What holds of a point besides its finding (situation_of of aid/review/done_notes.py): the kinds of the changes that its own
    "Overnemen" of an earlier close put on the list "In Exact invoeren" and that are still to enter (open) or are ticked (entered),
    the day since which a question about its line is out, the day of its own question while that is out, what the close tries to
    send again for it ("approval" or "question"), and whether its own question is another message's that asks the same thing
    (covered)."""
    open: frozenset[str] = frozenset()
    entered: frozenset[str] = frozenset()
    line_out: str | None = None
    own_out: str | None = None
    resend: str | None = None
    covered: bool = False


def confirm_kind(finding) -> str | None:
    """The kind of the write that "confirm" on this finding makes (po_line_price, po_line_date or po_line_quantity); None when it writes
    nothing: not a flag of those fields, not exactly one PO line, or no document value."""
    kind = WRITES.get(finding.field) if isinstance(finding, Flag) else None
    if kind is None or len(finding.po_line_ids) != 1 or finding.doc_value is None or finding.doc_value.value is None:
        return None
    return kind


def confirm_writes(finding, added: dict[str, tuple[str, str]] | None = None) -> bool:
    """Whether "Overnemen" on this finding writes a change, a new line for a standard charge (`added`) included."""
    return confirm_kind(finding) is not None or _added(finding, added) is not None


def _added(finding, added: dict[str, tuple[str, str]] | None) -> tuple[str, str] | None:
    """The new line that "confirm" on this finding adds, (its description, its amount); None for any other finding."""
    return (added or {}).get(finding.flag_id) if isinstance(finding, Flag) else None


def approval_needed(data: CaseData, decisions: dict, above: bool, added: dict[str, tuple[str, str]] | None = None, at_close: bool = False) -> bool:
    """Whether the banner about the approval shows: the order is above the authorization and a decision that stands is "confirm" on a
    point where the close writes a change of a PO line or adds one (`added`), or the close takes a standard charge over without a decision
    on it (`at_close`)."""
    if names_another_order(data.result.actions):
        return False
    return bool(above) and (at_close or any(
        (found := data.items.get(item_id)) is not None and record.get("decision") == "confirm" and confirm_writes(found[1], added)
        for item_id, record in decisions.items()))


def _value(value: str, kind: str, language: str) -> str:
    """A value of a write in the form of the language: a day or a range as dd-mm-yyyy, a number with the decimal mark."""
    if kind == "po_line_date":
        return size_facts.day_words(value, language)
    return value.replace(".", "," if language == "nl" else ".")


def sentences(data: CaseData, item_id: str, strings: dict[str, str], language: str, approver: str | None, above: bool,
              added: dict[str, tuple[str, str]] | None = None, situation: Situation = Situation()) -> dict[str, str]:
    """The line of each choice on an item, by "confirm", "confirm+article", "keep", "unresolved" and "ask" (the last only what to say
    before the page's own words on where the question goes; with its own question out, instead of them); empty for an item the data
    does not hold. `added` are the new lines of the standard charges, `situation` what holds of the point besides its finding."""
    found = data.items.get(item_id)
    if found is None:
        return {}
    finding = found[1]
    kind = confirm_kind(finding)
    out = {}
    out_since = situation.line_out
    waits = strings["effect_question_out"].format(day=out_since) if out_since else ""
    if situation.own_out:
        out["ask"] = strings["effect_covered" if situation.covered else "effect_asked_out"].format(day=situation.own_out)
    elif out_since:
        out["ask"] = strings["done_open_since"].format(day=out_since)
    left = found[0].reason.startswith((ROW_NOT_READ, LINE_CHANGED, LINE_UNJUDGED))       # the safe mode: a row or a sentence, no value
    if left and confirm_kind(finding) is None and _added(finding, added) is None and not names_another_order(data.result.actions):
        out["confirm"] = out["confirm+article"] = out["keep"] = strings["effect_line_left"]
        out["unresolved"] = ""
        return out
    if finding is None:
        same = strings[f"effect_resend_{situation.resend}"] if situation.resend else strings["effect_same"]
        out["confirm"] = out["confirm+article"] = out["keep"] = same
        out["unresolved"] = same if situation.resend else ""
        return out
    po_value = getattr(finding, "po_value", None)
    old = _value(po_value.value, WRITES.get(finding.field, ""), language) if po_value is not None and po_value.value else ""
    if waits:
        out["keep"] = " ".join([strings["effect_keep_out"].format(old=old) if old else strings["effect_keep_out_plain"], waits])
    else:
        out["keep"] = strings["effect_keep_old"].format(old=old) if old else strings["effect_keep"]
    ask = strings["effect_reapproval"].format(approver=approver or strings["effect_approver"]) if above else ""
    line = _added(finding, added)
    if names_another_order(data.result.actions):
        out["confirm"] = out["confirm+article"] = strings["effect_other_order"]
    elif line is not None:
        out["confirm"] = out["confirm+article"] = (strings["effect_confirm_line"].format(
            description=line[0], amount=_value(line[1], "po_line_add", language)) + ask).strip()
    elif kind is None:
        nothing = " ".join([strings["effect_confirm_nothing_out"], waits]) if waits else strings["effect_confirm_nothing"]
        out["confirm"] = out["confirm+article"] = nothing
    else:
        new = finding.doc_value.value
        if kind == "po_line_price":
            new = size_facts.exact_price_of(data, finding) or new
        row = strings["effect_confirm_row"].format(kind=strings[f"other_field:{kind}"].lower(), line=finding.po_line_ids[0],
                                                   old=_value(finding.po_value.value, kind, language) if finding.po_value and finding.po_value.value else "-",
                                                   new=_value(new, kind, language))
        article = strings["effect_article"] if kind == "po_line_price" else ""
        out["confirm"] = " ".join(part for part in (f"{row}{ask}".strip(), waits) if part)
        out["confirm+article"] = " ".join(part for part in (f"{row} {article}{ask}".replace("  ", " ").strip(), waits) if part) if article else out["confirm"]
    out["unresolved"] = ""
    return _listed(out, finding, kind, strings, situation)


def _listed(out: dict[str, str], finding, kind: str | None, strings: dict[str, str], situation: Situation) -> dict[str, str]:
    """With a row of the point on the list already, each choice says so: the close does not put it there again, and the page takes
    nothing off by itself."""
    kinds = situation.open or situation.entered
    if not kinds:
        return out
    said = strings["effect_listed_open" if situation.open else "effect_listed_entered"]
    out["keep"] = out["unresolved"] = said
    out["ask"] = " ".join(part for part in (said, out.get("ask", "")) if part)
    if kind is not None and kind in kinds:
        out["confirm"] = said
        article = strings["effect_article"] if kind == "po_line_price" and "article_price" not in kinds else ""
        out["confirm+article"] = f"{said} {article}".strip()
    return out
