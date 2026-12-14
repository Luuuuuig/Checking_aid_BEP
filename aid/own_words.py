"""Lines the supplier names in its own words.

A purchase order can hold a line without an article of its own: a free-text line, which the buyer's ERP prints under a general
item code (FREE_TEXT_CODES: "INK" at the company of the pilot). A supplier answers such a line in its own words, with its own
article number or with none. No rule of aid/matching.py pairs the two: neither line names a code of the other, and their
descriptions are too unlike for a candidate (rule 4), so the decider is not asked, the PO line ends as missing and the document
line as extra, and the buyer gets two differences that are none. Found on 7 December 2026 by reading every confirmation of the
unseen set perfectly and holding the result against its answer key: 19 of its 100 cases had such a line.

pair_own_words asks the decider about these lines, after match_lines. It asks once for each document line that answers no PO
line, when at least one free-text PO line is unanswered, with a Decision of kind "line_match": the options are the line ids of
the unanswered free-text PO lines, and the context is the document line and each of those PO lines as rule 5 of aid/matching.py
gives them (item code, description, quantity, and for a PO line its line id and the similarity of the descriptions), with the
unit and the unit price added, and "own_words": true. A choice among the options with a confidence of at least MIN_CONFIDENCE
counts when no other document line chose the same PO line: the two lines are then one pair, matched, of basis "model" with the
decider's confidence, and they leave unmatched_po and extra_doc. Any other answer leaves the lines where they were, for the
buyer: no choice, a low confidence, or two document lines that chose one PO line.

Only free-text PO lines are offered. A PO line with an article code of its own that the confirmation leaves out stays missing,
whatever stands on the confirmation in its place, so that an article replaced by another one is never paired away. The
comparison then compares the fields of a new pair as those of any other pair, by the buyer's tolerances, so a pair the decider
made wrongly shows as differences and is never accepted on the decider's word. Nothing else of the match changes, and a match
without such lines is returned as it is, with no question asked.
"""
from collections.abc import Iterable

from aid.decider import MIN_CONFIDENCE, Decider, Decision
from aid.matching import MatchResult, Pair, _similarity, _summary, _text, norm_code
from aid.schema import DocLine, Document

FREE_TEXT_CODES = ("INK",)                       # the item code of a PO line without an article of its own, at the company of the pilot


def pair_own_words(match: MatchResult, doc: Document, po: Document, decider: Decider,
                   codes: Iterable[str] = FREE_TEXT_CODES) -> MatchResult:
    """`match` with each unanswered free-text PO line paired with the document line that the decider says answers it (see the
    module docstring); `match` itself when no such PO line or no extra document line is left, or when the decider pairs none."""
    free = {norm_code(code) for code in codes}
    po_lines = {line.line_id: line for line in po.lines}
    doc_lines = {line.line_id: line for line in doc.lines}
    unanswered = [line_id for line_id in match.unmatched_po if norm_code(_text(po_lines[line_id].item_code)) in free]
    if not unanswered or not match.extra_doc:
        return match
    chosen: dict[str, list[tuple[str, float]]] = {}
    for doc_id in match.extra_doc:
        line = doc_lines[doc_id]
        candidates = [{"line_id": line_id, **_shown(po_lines[line_id]), "ratio": _similarity(line, po_lines[line_id])}
                      for line_id in unanswered]
        answer = decider.decide(Decision(kind="line_match", options=list(unanswered),
                                         context={"document_line": _shown(line), "candidates": candidates, "own_words": True}))
        if answer.choice in unanswered and answer.confidence >= MIN_CONFIDENCE:
            chosen.setdefault(answer.choice, []).append((doc_id, answer.confidence))
    made = [Pair(po_line_ids=[po_id], doc_line_ids=[picks[0][0]], basis="model", confidence=picks[0][1], kind="matched")
            for po_id, picks in chosen.items() if len(picks) == 1]
    if not made:
        return match
    paired_po = {pair.po_line_ids[0] for pair in made}
    paired_doc = {pair.doc_line_ids[0] for pair in made}
    return MatchResult(pairs=[*match.pairs, *made], unmatched_po=[line_id for line_id in match.unmatched_po if line_id not in paired_po],
                       extra_doc=[line_id for line_id in match.extra_doc if line_id not in paired_doc], uncertain=match.uncertain)


def _shown(line: DocLine) -> dict:
    """A line as the decider sees it here: its code, description and quantity (rule 5 of aid/matching.py), its unit and its
    unit price."""
    return {**_summary(line), "unit": _text(line.unit), "unit_price": _text(line.unit_price)}
