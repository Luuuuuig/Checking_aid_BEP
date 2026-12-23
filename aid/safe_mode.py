"""The safe mode of the pipeline (the setting safety_mode): the rules that send a case to the buyer when the aid could not find what it relies on
on the confirmation itself, and the reasons they give, per line and per value.

The values of the check (aid/readers/order_check.py, "The safe mode") that were not found on their row come here as the records of
steps/02_unproven.json: {"line_id", "po_line", "item_code", "field", "printed", "why"}. The step file is written only when there is one.
- S01: each price item, quantity item, delivery date item or item of the delivery terms that the comparison left uncompared as "unreadable or
  unverified source" and that a record names (the same document line and field; a currency names the price items of all lines) leaves the
  REVIEW action of R09 for an action of its own, one for each item, with a reason that says why, as K01 does for a price basis in doubt. An
  item that is uncertain for another reason stays with R09.
- S02: the order number the document prints is another than the case's; closing such a case writes nothing for the order. Both must be present; numbers are compared as the project recognises them
  (the pattern of the settings; separators and a longer reference that holds the number are no difference).
- S03: a line of the answer whose item code and quoted text stand nowhere on the page. The supplier is not asked about it.
- S04: the document holds a sentence addressed to a program that reads it (aid/readers/notes.py, program_sentence: every line, rows included).
- S05: the document has no text layer, so that nothing can be found on it: one point for the whole case, not one for each value.
- S06: a line of the confirmation that looks like a row and that no entry of the answer read, such as a line the supplier added (Proof.unread of
  aid/readers/row_proof.py, which says what it cannot see).
- S07: a line whose note from the AI service asks somebody to check something (asks_for_a_check) is a point for the buyer, when the case is not
  held back as a whole and no REVIEW action names a finding of that line. Its updates (route AUTO) wait at that point; a question to the supplier
  stays (doubt_actions).
- S08: a line that a sentence on the confirmation says is not as ordered (Proof.changed of aid/readers/row_proof.py, the words of
  aid/readers/row_sentences.py) is a point that quotes the sentence, made as that of S07 (changed_actions). A line with a point already gets none;
  a line with both gets S08 only.
Which readers have the proof of the values: only the check with the order in hand (the readers azure_openai and foundry, aid/readers/order_check.py).
With another reader the mode does S02, S04 and C03 only, which need no answer of the check.
The whole-case rules take the place of the routing, as I01 does: nothing is asked and nothing is prepared.
A reason is "<what>: <line>|<item code>|<field>|<printed text>" for S01 ("<what> (document): <field>|<printed text>" for a value of the head), which
aid/review/i18n.py (reason_label) turns into a sentence.
"""
import json
import re
from collections.abc import Callable, Iterable
from pathlib import Path

from aid.comparison import Findings
from aid.routing import Action, _uncompared_ids

S01, S02, S03, S04, S05, S06, S07, S08 = "S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08"
UNVERIFIED = "unreadable or unverified source"
UNPROVEN_STEP = "02_unproven.json"               # the step file of the values the check could not find on the confirmation, under a case's steps
INVENTED_STEP = "02_invented.json"               # the ids of the findings of the lines that stand nowhere on the page (S03), under a case's steps
# The reason of an S01 item by why the value is unproven; each label ends in " *" in i18n.py.
WHY_REASONS = {"not on the row": "value not on the row of the confirmation", "no row": "row not found on the confirmation",
               "disagrees with the print": "value disagrees with the print", "discount or per not named": "discount or price per not named",
               "more than one value on the row": "more than one value on the row", "cannot read": "printed value the aid cannot read",
               "another unit": "quantity in another unit than the order"}
READ_OTHER = "value read other than printed"
OTHER_ORDER = "document names another order"
NOT_PRINTED = "line of the answer not on the confirmation"
PROGRAM_SENTENCE = "sentence addressed to a program"
NO_TEXT = "document has no text to check"
MODE_FAULT = "the values could not be checked"      # a fault of the mode itself, under rule S05
ROW_NOT_READ = "row of the confirmation not read"
TEXT_TOTAL = "lines do not add up to the printed total"
ASKS_CHECK = "the AI service asks for a check"
LINE_CHANGED = "the document says the line changed"
LINE_UNJUDGED = "a sentence on the line the aid cannot judge"
NOTE_CUT, SENTENCE_CUT, DOUBT_POINTS = 240, 140, 5
# What makes a note a request: see asks_for_a_check. The verbs count as an order only where a sentence or clause begins, or after a word that asks.
_REQUEST = re.compile(r"""
    (?:^|[.;:!?(]\s*|\b(?:so|please|kindly|then|and|or|buyer\s+to|you\s+to|(?:can|could)\s+you)\s+)
      (?:confirm|verify|clarify|check(?!\s+valves?\b)|ask|review|investigate|double[- ]check)\b
    | \bplease\b[^.;!?]*?\b(?:confirm|verify|clarify|check|correct|advise|compare|ask)\b
    | \b(?:should|must|may\s+want\s+to|might\s+want\s+to|need(?:s)?\s+to|ha(?:s|ve)\s+to|recommend\s+to)\s+
      (?:be\s+)?(?:confirm|verif|clarif|check|review|ask|approv)\w*
    | \b(?:to\s+be|worth)\s+(?:confirm|verif|clarif|check)\w*
    | \b(?:need|require)s?\s+(?:\w+(?:'s)?\s+){0,2}?(?:approval|confirmation|verification|checking|clarification|review|attention|a\s+check)\b
    | \b(?:unclear|uncertain|unsure|ambiguous|not\s+(?:entirely\s+)?(?:clear|sure|certain))\b
    | \b(?:controleer|controleren|gecontroleerd\s+(?:moet\w*\s+)?worden|nagaan|ga\s+(?:dit\s+)?na|navragen|vraag\s+(?:\w+\s+){0,2}?na|vraag\s+de\s+leverancier
          |nakijken|na\s+te\s+(?:kijken|gaan|vragen)|kijk\b[^.;!?]*?\bna|verifieer|te\s+(?:verifi\w+|bevestigen|controleren)|graag\s+(?:bevestigen|checken)
          |(?:moet|dient)\b[^.;!?]*?\b(?:bevestigd|gecontroleerd|nagekeken)|onduidelijk|niet\s+(?:duidelijk|zeker)|onzeker|twijfel\w*
          |(?:goedkeuring|akkoord)\s+(?:van\s+de\s+inkoper\s+)?(?:is\s+)?(?:nodig|vereist)
          |(?:controle|navraag|nazien)\s+(?:is\s+)?(?:aanbevolen|gewenst)|kan\s+de\s+inkoper\b|aan\s+de\s+inkoper|waarschijnlijk\s+niet)\b
    | \b(?:prüfen|überprüfen|überprüft\s+werden|geprüft\s+werden|klären|nachfragen|rückfragen|unklar|unsicher|nicht\s+(?:eindeutig|sicher|klar)
          |zu\s+bestätigen|bitte\s+bestätigen|kontrollieren|(?:freigabe|genehmigung)\s+(?:durch\s+\w+\s+\w+\s+)?(?:ist\s+)?(?:erforderlich|nötig)
          |erfragen|fraglich|zweifelhaft|rücksprache\b[^.;!?]*?\b(?:empfohlen|erforderlich|nötig))\b
    | \b(?:could\s+not|cannot|can't|couldn't)\s+(?:tell|determine|say)\b | \b(?:doubtful|a\s+guess)\b | \bnot\s+(?:stated|printed|shown)\s+clearly\b
    | \b(?:should|must)\s+be\s+(?:queried|looked\s+at)\b | \b(?:buyer|you)\s+(?:should|must|may\s+want\s+to)\s+look\b
    | \brecommend\w*\s+(?:verif|check|confirm|clarif)\w*
    # a guess, a chance, a clash and a check that is due, in any wording
    | \b(?:guess\w*|assum(?:e[ds]?|ing|ption)|presum\w*|estimat\w*|inferred|could\s+be|might\s+be|may\s+be|possibl[ey]\w*|perhaps|probably|likely|seems?|appears?\s+to)\b
    | \b(?:inconsisten\w*|conflict\w*|contradict\w*|mismatch\w*|discrepanc\w*)\b
    | \b(?:verification|confirmation|checking|clarification|review)\s+(?:is\s+)?(?:needed|required|advised|recommended|wanted)\b
    | \bworth\s+(?:a\s+)?(?:check|look|second\s+look|verifying)\b
    | \b(?:mogelijk(?:erwijs)?|misschien|wellicht|vermoedelijk|waarschijnlijk|lijkt|schijnt|gok\w*|gegokt|inschatting|geschat|aanname|aangenomen|tegenstrijdig\w*)\b
    | \b(?:moet\w*|dient|graag)\b[^.;!?]*?\b(?:bevestig\w*|controle\w*|nakijken|navragen)\b
    | \b(?:möglich(?:erweise)?|vielleicht|vermutlich|wahrscheinlich|eventuell|anscheinend|scheint|geschätzt|schätzung|annahme|angenommen|widersprüch\w*)\b
    | \b(?:sollte\w*|muss|müsste)\b[^.;!?]*?\b(?:bestätigt|geprüft|überprüft|geklärt|nachgefragt)\b
""", re.IGNORECASE | re.VERBOSE)
# Words that say that nothing has to be done are taken out first.
_NO_REQUEST = re.compile(r"""
    \b(?:no|nothing)\s+(?:need|reason)\s+to\s+\w+ | \b(?:does|do|need)\s+not\s+(?:need\s+)?(?:to\s+)?(?:be\s+)?\w+
    | \bno\s+(?:further\s+)?(?:check|confirmation|clarification|action|approval|review)\s+(?:is\s+)?(?:needed|required|necessary)
    | \b(?:controle|bevestiging|actie|goedkeuring)\s+(?:is\s+)?niet\s+nodig | \b(?:geen|keine)\s+\w+\s+(?:is\s+)?(?:nodig|erforderlich|notwendig|nötig)
    | \bhoeft\s+niet\b[^.;!?]*
""", re.IGNORECASE | re.VERBOSE)
_FIELDS = {"price": ("price", "currency"), "quantity": ("quantity",), "delivery_date": ("delivery_date",), "required_info": ("incoterm",)}


def reason_of(record: dict, line: str) -> str:
    """The reason of the S01 item of a record: the why, then the line (the order's, else the document's), the item code, the field and the text."""
    clean = lambda text: (text or "").replace("|", "/").replace("\n", " ")       # noqa: E731
    what, shown = WHY_REASONS[record["why"]], clean(record.get("printed"))
    if record.get("read"):                                # a disagreement with both values: what is printed, then what the assistant took
        what, shown = READ_OTHER, f"{shown}|{clean(record['read'])}"
    if record.get("line_id", "1") == "":                  # a value of the head of the document (the currency, the delivery terms): no line, no code
        return f"{what} (document): {record['field']}|{shown}"
    return f"{what}: {clean(line)}|{clean(record.get('item_code'))}|{record['field']}|{shown}"


def unproven_actions(actions: list[Action], findings: Findings, records: list[dict]) -> list[Action]:
    """The actions with those of S01: each uncompared item that R09 held as "unreadable or unverified source" and that a record names leaves
    that action, which keeps its other ids and goes if none is left, for a REVIEW action of S01 right after it. Every other action stays."""
    if not records:
        return actions
    items = dict(zip(_uncompared_ids(findings), findings.uncompared))
    found: dict[str, dict] = {}
    for finding_id, item in items.items():
        if item.reason != UNVERIFIED or item.field not in _FIELDS:
            continue
        named = [one for one in records if one["field"] in _FIELDS[item.field] and (one["line_id"] in item.doc_line_ids or one["line_id"] == "")]
        named.sort(key=lambda one: one["line_id"] == "")
        if named:
            found[finding_id] = named[0]
    result: list[Action] = []
    for action in actions:
        moved = [finding_id for finding_id in action.finding_ids if finding_id in found]
        if not moved or action.route != "REVIEW" or action.rule_id != "R09" or action.reason != UNVERIFIED:
            result.append(action)
            continue
        if kept := [finding_id for finding_id in action.finding_ids if finding_id not in found]:
            result.append(action.model_copy(update={"finding_ids": kept}))
        for finding_id in moved:
            record = found[finding_id]
            result.append(Action(route="REVIEW", rule_id=S01, finding_ids=[finding_id], reason=reason_of(record, record.get("po_line") or record["line_id"])))
    return result


def asks_for_a_check(note: object) -> bool:
    """Whether a note of the AI service asks somebody to check, confirm, clarify or ask, or says that something is unclear or not sure; in
    English, Dutch and German. A note that tells what was done ("Matched by item code", "The supplier confirms the price") is no request.

    What it cannot see: a doubt said in other words ("the codes differ", "probably the same article"), and another language."""
    if not isinstance(note, str):
        return False
    return _REQUEST.search(_NO_REQUEST.sub(" ", " ".join(note.split()))) is not None


def changed_actions(actions: list[Action], doubts: list[tuple[str, str, str]], held: dict[str, list[str]],
                    said: str = LINE_CHANGED) -> list[Action]:
    """The actions with those of S08 at the end, made as those of S07 (doubt_actions) from (order line, document line, sentence): a line of which the
    buyer has a point already, a question too, gets none."""
    points = {finding_id for action in actions if action.route != "AUTO" for finding_id in action.finding_ids}
    doubts = [one for one in doubts if not points & set(held.get(one[1], []))]
    return doubt_actions(actions, doubts, held, S08, said, SENTENCE_CUT)


def doubt_actions(actions: list[Action], doubts: list[tuple[str, str, str]], held: dict[str, list[str]], rule: str = S07,
                  said: str = ASKS_CHECK, cut: int = NOTE_CUT) -> list[Action]:
    """The actions with those of S07 at the end. `doubts` are (order line, document line, note) of the lines in doubt and `held` the findings of
    each document line. A line of which a REVIEW action names a finding stays as it is: the page shows the note there. Else the findings of the
    line leave every AUTO action for an S07 action, which lets them wait for the buyer; lines with the same note are one action, at most
    DOUBT_POINTS of them, the last saying how many notes more (their findings are its own). An AUTO action left without findings is dropped."""
    reviewed = {finding_id for action in actions if action.route == "REVIEW" for finding_id in action.finding_ids}
    automatic = {finding_id for action in actions if action.route == "AUTO" for finding_id in action.finding_ids}
    points: dict[str, tuple[list[str], list[str]]] = {}
    for line, document_line, note in doubts:
        found = held.get(document_line, [])
        if reviewed & set(found):
            continue
        text = " ".join(note.replace("|", "/").split())[:cut]
        lines, moved = points.setdefault(text, ([], []))
        lines += [line] if line not in lines else []
        moved += [finding_id for finding_id in found if finding_id in automatic and finding_id not in moved]
    if not points:
        return actions
    taken = {finding_id for _, moved in points.values() for finding_id in moved}
    result = []
    for action in actions:
        if action.route != "AUTO" or not taken & set(action.finding_ids):
            result.append(action)
        elif kept := [finding_id for finding_id in action.finding_ids if finding_id not in taken]:
            result.append(action.model_copy(update={"finding_ids": kept}))
    listed = list(points.items())
    more = listed[DOUBT_POINTS:]
    for number, (note, (lines, moved)) in enumerate(listed[:DOUBT_POINTS], 1):
        if number == DOUBT_POINTS and more:
            note += f" (+{len(more)})"
            moved = moved + [finding_id for _, (_, others) in more for finding_id in others if finding_id not in moved]
        result.append(Action(route="REVIEW", rule_id=rule, finding_ids=list(dict.fromkeys(moved)), reason=f"{said}: {', '.join(lines)}|{note}"))
    return result


def _squash(text: str) -> str:
    return re.sub(r"[^0-9a-z]", "", text.casefold())


def other_order(printed: str | None, number: str | None, pattern: str, text: str = "", known: Callable[[str], bool] | None = None) -> str | None:
    """The reason of S02, or None: the order number the document prints (`printed`, the reference the answer or the reading gives) and the case's
    `number`, both present, and the case's number is not held by what the document prints. "PO 250.101" and a longer reference ("PO250101-1") hold
    250101; the recognised numbers of the pattern are read first, so that "Order 250102 (your ref 250101)" names 250102. When a number of the
    reference is an order the store knows (`known`, a fault of it meaning not known) and the reference does not hold the case's number, the reason
    holds whatever else stands on the document. Else never when the case's own
    number stands on the document as a word of its own beside the reference (`text`, its text layer, squashed as pipeline._text_layer gives it): a
    supplier's own order number ("SO-77412") is no other purchase order. When the case's own number stands nowhere on the document the reference
    decides, as it did."""
    if not printed or not printed.strip() or not number or not number.strip():
        return None
    try:
        named = {_squash(found.group(found.lastindex or 0)) for found in re.finditer(pattern, printed)}
    except re.error:
        named = set()
    squashed = _squash(printed)
    wanted = _squash(number)
    others = named | ({squashed} if squashed.isdigit() else set())
    if wanted not in squashed and any(_known(known, one) for one in others - {wanted}):
        return f"{OTHER_ORDER}: {printed.strip()}|{number.strip()}"
    if wanted in named or wanted == squashed or (not named and wanted in squashed):
        return None
    if text and re.search(rf"(?<![0-9a-z]){re.escape(wanted)}(?![0-9a-z])", text.casefold()):
        return None
    return f"{OTHER_ORDER}: {printed.strip()}|{number.strip()}"


_ORDER_LABEL = re.compile(r"(?i)(?<![^\W\d_])(?:(?:uw\s+(?:order|bestelling|inkooporder|bestelnummer|bestelnr|ordernummer|order-?nr|referentie\s+inkooporder)|inkoop(?:order|ordernummer)|"
                          r"bestelnummer(?:\s+klant)?|klantordernummer|your\s+(?:order|po|p\.o\.|purchase\s+order)|customer\s+(?:order|po)|purchase\s+order|"
                          r"ihre\s+(?:bestellung|bestell-?nr\.?|bestellnummer|auftragsnummer))(?![^\W\d_])(?:\s*[-.]?\s*(?:nr|no|nummer|number|n°)(?![^\W\d_])\.?)?)"
                          r"\s*[:#]?\s*(?:PO[\s-]?)?((?=[\w/-]*\d{4})[A-Za-z]{0,4}[-/]?\d{4,}[\w/-]*)(?![.,]\d)")


_LOOSE_LABEL = re.compile(r"(?i)(?<![^\W\d_])(?:order|bestelling|bestellung|(?:uw|jouw|je|ihre?|your)\s+(?:referentie|kenmerk|reference|ref\.?|referenz|zeichen))(?![^\W\d_])"
                          r"(?:\s*(?:nr|no|nummer|number)\.?)?\s*[:#]?\s*(?:PO[\s-]?)?(\d{4,})(?![\d-]|[.,/]\d)")


def named_order(lines: list[str], number: str | None) -> str | None:
    """The reason of S02 from the page alone, or None: the number of the case stands nowhere on it and another number stands after a label for our
    order ("Uw inkooporder", "Your PO", "Ihre Bestell-Nr."), or after "Order" or "Uw referentie" when it looks like ours. With the case's number somewhere on the page, or with no other one named, None."""
    if not number or not number.strip():
        return None
    wanted = _squash(number)
    if any(wanted in _squash(line) for line in lines):
        return None
    for line in lines:
        for found in _ORDER_LABEL.finditer(line):
            if re.fullmatch(r"(?:19|20)\d\d", found[1]) or re.match(r"[-./]\d", line[found.end():]):
                continue                              # a year, or the day of a date
            return f"{OTHER_ORDER}: {found[1]}|{number.strip()}"
    for line in lines:                                    # "Order 261505", "Ihre Referenz: 261605": only a number that looks like ours
        for found in _LOOSE_LABEL.finditer(line):
            if number.strip().isdigit() and len(found[1]) == len(number.strip()) and found[1][0] == number.strip()[0]:
                return f"{OTHER_ORDER}: {found[1]}|{number.strip()}"
    return None


def _known(known: Callable[[str], bool] | None, number: str) -> bool:
    """Whether the store knows the order number; False without a store to ask and on a fault of it."""
    try:
        return known is not None and bool(known(number))
    except Exception:
        return False


def names_another_order(actions: list[Action]) -> bool:
    """Whether the case's document names another order (S02): closing it writes nothing, whatever the buyer takes over (aid/review/close.py)."""
    return any(action.rule_id == S02 for action in actions)


def invented_findings(case_root: Path) -> frozenset[str]:
    """The findings of the lines of the answer that the page does not hold (S03): the supplier is not asked about them. None for a case without
    the step file."""
    try:
        return frozenset(json.loads((Path(case_root) / "steps" / INVENTED_STEP).read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        return frozenset()


def not_printed_reason(count: int) -> str:
    """The reason of S03 for `count` lines of the answer that the page does not hold."""
    return f"{NOT_PRINTED}: {count}"


def unread_reason(rows: list[str]) -> str:
    """The reason of S06: the text of the first row that no entry read, cut at 90 characters, and the number of the others."""
    first = " ".join(rows[0].replace("|", "/").split())[:90]
    return f"{ROW_NOT_READ}: {first}" + (f" (+{len(rows) - 1})" if len(rows) > 1 else "")


def whole_rules(found_order: str | None, not_printed: Iterable[str], program: str | None, no_text: bool = False,
                unread: Iterable[str] = (), fault: bool = False) -> list[tuple[str, str]]:
    """The whole-case rules of the safe mode that hold, as (rule id, reason), in their order."""
    rules = [(S05, MODE_FAULT)] if fault else []
    rules += [(S05, NO_TEXT)] if no_text else []
    rules += [(S02, found_order)] if found_order else []
    count = len(list(not_printed))
    rules += [(S03, not_printed_reason(count))] if count else []
    rules += [(S04, f"{PROGRAM_SENTENCE}: {' '.join(program.replace('|', '/').split())[:SENTENCE_CUT]}")] if program else []
    rows = list(unread)
    rules += [(S06, unread_reason(rows))] if rows else []
    return rules
