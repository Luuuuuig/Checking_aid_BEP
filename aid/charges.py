"""A standard charge: a carriage or packing line of a confirmation that the order does not have, taken over without a question.

The owner's rule of 9 December 2026: "the carriage and packing fee is standard so when it happens we just add it to exact (always) without
asking". With the setting standard_charges on, such a line is no question to the supplier: the pipeline (aid/pipeline.py, rule X01) prepares
the change "add this line to the order" for the list "In Exact invoeren" (kind po_line_add of aid/execution/by_hand.py) and the case can close.

This module holds the rule itself, and nothing else of it. The words decide whether a line is a charge at all: a line whose words say it is not
(goods, a bare ambiguous word with an item code; "carriage" is such a word, as a
linear guide has one) stays a question to the supplier, as it is today. A line whose words say it is a charge is never
asked about by the aid itself: it is added when everything else holds, and when something else is in doubt it is a point for the buyer, the reason
"standard charge to check: <cause>" (CHECK; the causes are in CAUSES: currency, quantity, amount, negative, order line, list), whose "Overnemen" adds
the line only for the cause "order line", where the amount is certain. A line is added by itself (a clean standard charge) when all of these hold:
- the comparison reports it as a line of the confirmation that the order does not have (an "extra line" flag of one document line);
- every word of its description belongs to the vocabulary: a charge word (the setting standard_charge_words, by default DEFAULT_WORDS, in Dutch,
  English, German and French), a cost word ("kosten", "costs", "fee", "toeslag"), a filler ("en", "and", "und", "et") or a number with a percent
  sign or a unit of weight, with at least one charge word. A word of the list may also be the start of a compound with a cost word
  ("Transportkosten", "Verpakkingskosten"). A bare ambiguous word ("packing", "delivery", "handling", "transport", "levering", "port") is no
  charge when the line prints an item code (a seal or a part has an article code); with no item code at all it is one, as the owner's rule is
  "always". Goods stay goods with or without a code ("Transportrolle", "Pakking DN25", "Packing set", "Palletwagen"). A cost word may also be
  "bijdrage", "Beitrag" or "contribution" ("Transportbijdrage"), "palletkosten" is a charge but "Pallet" alone is goods, and the number of a part
  delivery ("Vrachtkosten zending 1") is a filler. So "Carriage and packing", "Transportkosten" and
  "Verpackung und Versand" are charges, and "Transportband op maat", "Carriage bolt M8 x 40", "Pakking DN25" and "Verpakkingsdoos 40 x 40" are goods;
- it prints no quantity, or the quantity 1, and one amount that is read without doubt and is no credit: not uncertain, the same in the unit price
  and the net price when both are there, no discount, a price basis of one, and printed on the line's own row of the document, in the currency of the
  order (the same, or none on either), the number in its printed text and every amount of money on the rows the line cites. A minus before or behind
  an amount, brackets, "CR" or a word for credit make it "negative" (is_credit). When the reading gives
  neither a unit price nor a net price (the amount stands in the total column only) the
  amount is the one amount with two decimals that the line's own row holds (read_amount); a date, a weight, a percentage and the number of a part
  delivery are none, and more than one amount, or none, is the cause "amount". A line of 0,00 is no line to add and needs nothing;
- its item code, when it prints one, is no item code of the order, and the order does not hold a line of the same kind of charge already (the
  order is never given a second line for transport, or for packing).
A highest amount (the setting standard_charge_max, none by default: always) sends a dearer line to the buyer.

A line of the order counts as such a line only when it is a line of costs: a charge itself, or with a cost word ("3-port valve" is goods).

Each charge line of a confirmation has a row of its own on the list: the second and later of the same words get the line_id "2", "3", the same again
when the case is checked again (plan). A second charge of the same kind on one order is not for the aid to decide: a change "add this line" that the
list holds already, asked by this case, a case it takes the place of, or one that paired an order line this case paired too, and of the same amount,
is "settled" (nothing to add; the action X01 has no operation and says so, "standard charge taken over already in case ..."). Any other charge is
"held" when a change of its kind stands on the list that is not an open one of this case or those it takes the place of: a REVIEW point of X01 that
names the earlier line and its case (HELD), whose "Overnemen" adds the line as a row of its own and whose "Houden" adds none. A dropped change keeps
its row for its own delivery only; the freight of a later delivery gets a row of its own.

A row that is outdated (outdated, and linked.superseded). A confirmation takes the place of a case opened on the same files (checked again), and
with linked_confirmations of an earlier case whose matched order lines it holds all of. The open rows that only it and those cases asked leave the
list (marked "replaced", and kept in the record of the case) when its reading has no such charge, or a clean one of another amount. A ticked row, one
that Exact shows and one another case asked stay: the charge of another amount is then "held".

The key of a charge (charge_key) is its charge words without fillers and costs, sorted: two confirmations that ask the same charge in other words
("Carriage and packing", "Packing & carriage") ask one row of the list, and a newer print of the order that shows a line holding those words and the
amount (shows_charge) shows that the buyer entered it.
"""
import re
import unicodedata
from collections.abc import Iterable
from typing import NamedTuple
from decimal import Decimal, InvalidOperation
from pathlib import Path

from aid.schema import DocLine, DocValue

RULE_ID = "X01"                                  # the pipeline's own rule of a standard charge (as G01, L01 and K01 are of theirs)
TAKEN_OVER = "standard charge taken over: carriage and packing"      # the reason of the AUTO action
HELD = "standard charge already on the order"                       # the reason of the REVIEW action of a charge the list holds a line of already:
                                                                     # "<this>: <amount> | <description> | <case>"
SETTLED = "standard charge taken over already in case"               # the reason of the AUTO action without operation: "<this> <case>"
CHECK = "standard charge to check"                                   # the reason of the REVIEW action of a charge in doubt: "<this>: <cause>"
CAUSES = ("currency", "quantity", "amount", "negative", "order line", "list")      # the causes, the first that holds being the one named
NOT_TAKEN = "standard charge not taken over"                       # the reason of an item settled for a close that can no longer take it
ABOVE_MAX = "standard charge above the highest amount"               # the reason of the REVIEW action of a charge above standard_charge_max
AT_CLOSE = "standard charge taken over when the case closes"         # the reason of the settled review item of a charge on a case that goes whole to the buyer
SETTING, MAX_SETTING = "standard_charges", "standard_charge_max"
ARTICLE = "INK"                                  # the article the buyer gives such a line in Exact: a free-text line (FREE_TEXT_CODES of aid/own_words.py)

# The charge words: Dutch, English, German and French. Whole words; a compound with a cost word is a charge word as well.
DEFAULT_WORDS = ("transport", "transportation", "vracht", "verpakking", "emballage", "verzending", "verzend", "bezorging", "bezorg", "porto",
                 "levering", "aflevering", "carriage", "freight", "shipping", "shipment", "postage", "packaging", "packing", "delivery", "handling",
                 "fracht", "versand", "verpackung", "lieferung", "fret", "expedition", "livraison", "port", "vervoer", "aflever", "koerier", "courier",
                 "kurier", "zustell", "zustellung", "anlieferung", "expeditie", "verscheping", "beforderung", "affranchissement", "acheminement")
# Words that are also goods (a seal is a "packing"), a charge only with a cost word or a second charge word.
AMBIGUOUS = frozenset(("carriage", "packing", "delivery", "handling", "transport", "levering", "aflevering", "lieferung", "livraison", "port"))
COST_WORDS = ("kosten", "kost", "costs", "cost", "charge", "charges", "fee", "fees", "toeslag", "gebuhr", "gebuehr", "gebuhren", "pauschale",
              "spesen", "surcharge", "frais", "forfait", "bijdrage", "bijdragen", "beitrag", "contribution")
# Words that name a charge only in a compound with a cost word ("palletkosten"): alone they are goods (a pallet).
COMPOUND_NOUNS = ("pallet", "palette", "paletten")
FILLERS = frozenset(("en", "und", "and", "et", "or", "oder", "ou", "plus", "incl", "inclusief", "inkl", "of", "the", "het", "de", "du", "des", "d",
                     "la", "le", "les", "pour", "voor", "for", "fur", "van", "von", "per", "&", "order", "bestelling", "bestellung", "commande"))
# Which kind of charge a word is, so that an order that holds a line for transport is not given a second one.
_PACKING = frozenset(("verpakking", "emballage", "packaging", "packing", "verpackung"))
_NUMBER = r"\d+(?:[.,]\d+)?"
_PART = r"(?:zending|shipment|sendung|levering|delivery|partij|part)\s*\d{1,2}(?!\d)"      # the number of a part delivery: "zending 1"
_TOKEN = re.compile(rf"{_PART}|{_NUMBER}\s*%|{_NUMBER}\s*(?:kg|gr|g|lbs?|tons?|tonnes?|t)(?![^\W\d_])|[^\W\d_]+|{_NUMBER}|&")
_COST_SUFFIX = tuple(sorted(COST_WORDS, key=len, reverse=True))
MAX_WORDS = 10                                   # a longer description is a sentence, not a charge


def _tokens(text: str | None) -> list[str]:
    """The words of a text, folded (no case, no accents, no ß): a word, "&", a number alone ("#number") and a number with a percent sign or a unit
    of weight ("#unit"). An apostrophe or a hyphen separates words."""
    folded = unicodedata.normalize("NFKD", (text or "").replace("ß", "ss")).encode("ascii", "ignore").decode().casefold()
    return [("#part" if re.fullmatch(_PART, token) else "#unit" if re.match(rf"{_NUMBER}\s*(?:%|[a-z])", token)
             else "#number" if token[0].isdigit() else token) for token in _TOKEN.findall(folded)]


def _noun(word: str, nouns: frozenset[str]) -> tuple[str, bool] | None:
    """The charge word that `word` is, and whether it is with a cost word: the word itself, or a charge word, an optional linking "s" and a cost
    word ("transportkosten", "verpakkingskosten"); None for any other word."""
    if word in nouns:
        return word, False
    for noun in nouns:
        if word.startswith(noun) and len(word) > len(noun):
            rest = word[len(noun):]
            rest = rest[1:] if rest[:1] == "s" and rest[1:] in COST_WORDS else rest
            if rest in COST_WORDS:
                return noun, True
    for noun in COMPOUND_NOUNS:
        if word.startswith(noun):
            rest = word[len(noun):]
            rest = rest[1:] if rest[:1] == "s" and rest[1:] in COST_WORDS else rest
            if rest in COST_WORDS:
                return noun, True
    return None


def norm_code(text: str | None) -> str | None:
    """An item code without case and punctuation, as aid/matching.py compares codes (not imported here: the settings import this module)."""
    return "".join(char for char in (text or "").upper() if char.isalnum()) or None


def _fold_words(words: Iterable[str]) -> frozenset[str]:
    return frozenset(" ".join(_tokens(word)) for word in words if word and word.strip())


def is_charge_text(text: str | None, words: Iterable[str] = DEFAULT_WORDS, has_code: bool = True) -> bool:
    """Whether a description is made of charge words, cost words, fillers and numbers with a percent sign or a unit of weight alone, with a charge
    word that is no bare ambiguous one (see the module docstring); a bare ambiguous word is a charge when the line prints no item code at all
    (has_code False): a seal or a part has an article code."""
    nouns = _fold_words(words)
    tokens = _tokens(text)
    if not tokens or len(tokens) > MAX_WORDS:
        return False
    found, cost = [], False
    for token in tokens:
        if token in ("#unit", "#part") or token in FILLERS:
            continue
        if token in COST_WORDS:
            cost = True
        elif (hit := _noun(token, nouns)) is not None:
            found.append(hit[0])
            cost = cost or hit[1]
        else:
            return False                         # any other word, and a number alone: goods
    if not found:
        return False
    return cost or len(set(found)) > 1 or any(noun not in AMBIGUOUS for noun in found) or not has_code


def charge_key(text: str | None) -> tuple[str, ...]:
    """The words of a charge's description without fillers, costs and numbers, a compound with a cost word cut back to its charge word, sorted and
    each once: the identity of a charge for the list and for the print that shows it."""
    key = set()
    for token in _tokens(text):
        if token in FILLERS or token in COST_WORDS or token.startswith("#"):
            continue
        for cost in _COST_SUFFIX:
            if token.endswith(cost) and len(token) > len(cost):
                token = token[:-len(cost)].removesuffix("s")
                break
        key.add(token)
    return tuple(sorted(key))


def kinds_of(text: str | None, words: Iterable[str] = DEFAULT_WORDS) -> frozenset[str]:
    """The kinds of charge a text names, "packing" or "transport" or the charge word itself for a word of the buyer's: of the charge words it holds."""
    nouns, kinds = _fold_words(words), set()
    for token in _tokens(text):
        if (hit := _noun(token, nouns)) is not None:
            kinds.add("packing" if hit[0] in _PACKING else "transport" if hit[0] in DEFAULT_WORDS else hit[0])
    return frozenset(kinds)


def _number(text: str | None) -> Decimal | None:
    try:
        number = Decimal(text)
    except (InvalidOperation, TypeError, ValueError):
        return None
    return number if number.is_finite() else None


def _squash(text: str) -> str:
    return "".join(text.split())


# What stands on a row and is no amount of money: a date, a percentage, a weight, the number of a part delivery and a count of one ("1,00 st").
_NO_AMOUNT = re.compile(rf"\b\d{{1,2}}[-./]\d{{1,2}}[-./]\d{{2,4}}\b|\b\d{{4}}-\d\d-\d\d\b|{_PART}|{_NUMBER}\s*%|"
                        rf"{_NUMBER}\s*(?:kg|gr|g|lbs?|tons?|tonnes?|t)(?![^\W\d_])|(?<![\d.,])1[.,]0+\s*(?:st|stk|stuks?|pcs?|pce|x|ea)\b", re.IGNORECASE)
# An amount of money on a row: two decimals or ",-", with thousands marks: a dot, a comma or an apostrophe, or a space (`spaced`).
_MONEY = re.compile(r"(?<![\d.,'])(?:(?P<spaced>\d{1,3}(?:[ \u00a0\u202f]\d{3})+)|(?P<whole>\d{1,3}(?:[.']\d{3})+|\d{1,3}(?:,\d{3})+(?=\.\d\d)|\d+))"
                    r"(?:[,.](?P<decimals>\d{2})|,-)(?![\d,]|\.\d)")
_SIGNED = r"\d+(?:[.,' \u00a0\u202f]\d{3})*(?:[.,]\d{2}|[.,]-)?"          # an amount as a sign stands beside it
_CURRENCY = r"(?:(?:eur|usd|gbp|chf)\b|\u20ac|\$|\u00a3)"
_MINUS = r"[-\u2012\u2013\u2212]"
# A credit: a minus before or behind an amount, brackets around it, or a word that says so. A date is taken out before.
_CREDIT = re.compile(rf"(?:\bcr\b|\bcredit\w*|\bgutschrift\b|\bavoir\b)|{_MINUS}\s*{_CURRENCY}?\s*(?=\d+(?:[.,' ]\d{{3}})*(?:[.,]\d{{2}}|[.,]-))|"
                     rf"\d(?:[.,]\d{{2}})?{_MINUS}(?![\w])|\d[.,]\d{{2}}\s+{_MINUS}\s*(?:{_CURRENCY}\s*)?$|"
                     rf"\(\s*{_CURRENCY}?\s*{_SIGNED}\s*{_CURRENCY}?\s*\)", re.IGNORECASE)


def _rows_of(line: DocLine) -> list[str]:
    """The rows of the document that the line's description, item code and prices cite, each once."""
    found = (value.source.text for value in (line.description, line.item_code, line.unit_price, line.net_price) if value.source is not None)
    return list(dict.fromkeys(text for text in found if text))


def is_credit(line: DocLine) -> bool:
    """Whether the printed price of the line, or a row it cites, shows a credit: a minus before or behind an amount (U+2212 and a spaced one
    included), brackets around it, "CR" or a word for credit. A value that the reading gives as positive does not count against this."""
    printed = [value.text for value in (line.unit_price, line.net_price) if value.text]
    return any(_CREDIT.search(_NO_AMOUNT.sub(" ", text)) for text in [*printed, *_rows_of(line)])


def _printed_numbers(text: str) -> set[Decimal]:
    """The numbers that a printed price can be read as, without its sign, its currency and its words; two when one mark before three digits can
    be a decimal or a thousands mark. Empty when the text is no one number."""
    bare = re.sub(r"[.,]-", ",00", text)
    bare = re.sub(rf"{_CURRENCY}|[^\W\d_]+|[\s'()\u00a0\u202f/:+*=]|{_MINUS}", "", bare, flags=re.IGNORECASE).rstrip(".,")
    if not re.fullmatch(r"\d+(?:[.,]\d+)*", bare):
        return set()
    marks = re.findall(r"[.,]", bare)
    whole = Decimal(re.sub(r"[.,]", "", bare))
    if not marks:
        return {whole}
    head, _, tail = bare.rpartition(marks[-1])
    decimal = _number(re.sub(r"[.,]", "", head) + "." + tail)
    if len(set(marks)) > 1:
        return {decimal}
    if len(marks) > 1:
        return {whole}
    return {decimal, whole} if len(tail) == 3 else {decimal}


def _amounts_on_rows(line: DocLine, rows: list[str]) -> list[tuple[Decimal, bool]]:
    """The amounts of money on these rows of the line, each with whether a space stands in it as a thousands mark; what is no amount (_NO_AMOUNT)
    and the printed quantity and price basis are taken out first."""
    found = []
    for row in rows:
        text = _NO_AMOUNT.sub(" ", row)
        for value in (line.quantity, line.price_basis):
            if value.text and value.text.strip():
                text = re.sub(rf"(?<![\d.,']){re.escape(value.text.strip())}(?![\d.,'])", " ", text, count=1)
        for match in _MONEY.finditer(text):
            whole = re.sub(r"[^\d]", "", match["spaced"] or match["whole"])
            found.append((Decimal(f"{whole}.{match['decimals'] or '00'}"), match["spaced"] is not None))
    return found


def read_amount(line: DocLine) -> tuple[str | None, str | None]:
    """The one amount a line prints, in normal form, and why there is none: (the amount, None), or (None, "quantity") when the quantity is neither
    missing nor 1, or (None, "amount") when a value is uncertain, the unit price and the net price differ, there is a discount or a price basis other
    than one or in doubt, or an amount does not stand in the line's own row of the document, is not the number in its printed text, or is not every
    amount of money on the rows the line cites (percentages, weights and dates are none). When the reading gives neither a unit price nor a net
    price (the amount stands in the total column only) the amount is the one amount with two decimals that the line's own row holds (the source of its
    description, else of its item code); a date, a weight, a percentage and the number of a part delivery are none, and a space as a thousands mark
    is in doubt there ("1 250,00" may be a quantity and an amount). A negative amount is returned (classify refuses it, as it does a credit)."""
    quantity = line.quantity
    if quantity.uncertain or (quantity.value is None and (quantity.text or "").strip()) or (quantity.value is not None and _number(quantity.value) != 1):
        return None, "quantity"
    if line.discount_pct.value is not None or line.discount_pct.uncertain:
        return None, "amount"
    basis = line.price_basis
    if basis.doubt is not None or basis.uncertain or (basis.value is not None and _number(basis.value) != 1):
        return None, "amount"
    prices = [value for value in (line.unit_price, line.net_price) if value.value is not None or value.uncertain]
    if not prices:
        return _in_the_row(line)
    if any(not _stands(value) for value in prices):
        return None, "amount"
    amounts = {_number(value.value) for value in prices}
    if len(amounts) != 1 or None in amounts:
        return None, "amount"
    amount = abs(next(iter(amounts)))
    if any(amount not in _printed_numbers(value.text) for value in prices) or any(found != amount for found, _ in _amounts_on_rows(line, _rows_of(line))):
        return None, "amount"
    return next(value.value for value in prices), None


def _in_the_row(line: DocLine) -> tuple[str | None, str | None]:
    """The amount of a line that stands in the total column only: the one amount with two decimals of the row its description cites (else its item
    code); none when that row holds none, more than one different, or one with a space in it."""
    source = line.description.source or line.item_code.source
    rows = [source.text] if source is not None and source.text else []
    found = _amounts_on_rows(line, rows)
    amounts = {amount for amount, _ in found}
    if len(amounts) != 1 or any(spaced for _, spaced in found):
        return None, "amount"
    if not any(re.search(r"\d[.,]\d\d(?!\d)", row) for row in rows):
        return None, "amount"                     # "45,-" alone is not read from a total column
    return str(next(iter(amounts))), None


def amount_of(line: DocLine) -> Decimal | None:
    """The one amount a line prints, read without doubt (read_amount); None when there is none."""
    amount, _ = read_amount(line)
    return _number(amount)


def _stands(value: DocValue) -> bool:
    """Whether a price is certain and its printed text stands in the row of the document that it was read from."""
    return (not value.uncertain and bool(value.text) and value.source is not None and _squash(value.text) in _squash(value.source.text or ""))


def is_standard_charge(line: DocLine, order_codes: Iterable[str | None], words: Iterable[str] = DEFAULT_WORDS) -> bool:
    """Whether the description of a line is a charge by the vocabulary and its item code, when it prints one, is none of the order's. The amount and
    the rest are judged by the caller (amount_of)."""
    code = norm_code(line.item_code.value or line.item_code.text)
    return is_charge_text(line.description.value or line.description.text, words, has_code=code is not None) and (code is None or code not in set(order_codes))


def _is_charge_line(line: DocLine, words: Iterable[str]) -> bool:
    """Whether a line of the order is a line of costs: its description is a charge (is_charge_text; the free-text article counts as no article code)
    or holds a cost word. A valve with a port and a carriage bolt are goods."""
    text = line.description.value or line.description.text
    nouns = _fold_words(words)
    code = norm_code(line.item_code.value or line.item_code.text)
    return (is_charge_text(text, words, has_code=code is not None and code != ARTICLE)
            or any(token in COST_WORDS or ((hit := _noun(token, nouns)) is not None and hit[1]) for token in _tokens(text)))


def order_has_one(description: str | None, order: Iterable[DocLine], words: Iterable[str] = DEFAULT_WORDS) -> bool:
    """Whether a line of costs of the order names a kind of charge that the description names too: the order is not given a second line for
    transport."""
    kinds = kinds_of(description, words)
    return bool(kinds) and any(kinds & kinds_of(line.description.value or line.description.text, words) and _is_charge_line(line, words)
                               for line in order)


class Charge(NamedTuple):
    """A line whose words say it is a charge: its description, its amount in normal form (None when none is read) and why it is in doubt (one of
    CAUSES; None for a line that is clean, or a line of 0,00, which needs nothing)."""
    description: str
    amount: str | None
    cause: str | None


class Take(NamedTuple):
    """A clean charge to add: its description and its amount."""
    description: str
    amount: str


class Check(NamedTuple):
    """A charge in doubt, for the buyer: the cause."""
    cause: str


def classify(flag, doc_lines: dict[str, DocLine], codes: list, po_lines: dict[str, DocLine], settings, doc_currency: str | None,
             order_currency: str | None) -> Charge | None:
    """The charge that an extra-line flag is, by its words (is_standard_charge), with the cause that it is in doubt: the first of CAUSES that holds, the
    currency other than the order's, a quantity other than 1, no amount read without doubt, a negative amount, or a line of the same kind in the order
    already (the amount is then certain). None for a flag that is no extra line, a line whose words do not say it is a charge, and one whose item code is
    one of the order's. A line of 0,00 needs nothing whatever else is in doubt: it has no cause."""
    if flag is None or (flag.field, flag.detail) != ("line_presence", "extra line") or len(flag.doc_line_ids) != 1 or flag.doc_line_ids[0] not in doc_lines:
        return None
    line = doc_lines[flag.doc_line_ids[0]]
    if not is_standard_charge(line, codes, settings.standard_charge_words):
        return None
    description = line.description.value or line.description.text or ""
    amount, cause = read_amount(line)
    number = _number(amount)
    causes = [cause] if cause else []
    if (doc_currency or None) != (order_currency or None):
        causes.append("currency")
    if number is None or number != 0:
        if (number is not None and number < 0) or is_credit(line):
            causes.append("negative")
    if number != 0 and order_has_one(description, po_lines.values(), settings.standard_charge_words):
        causes.append("order line")
    return Charge(description, amount, min(causes, key=CAUSES.index) if causes else None)


def shows_charge(line: DocLine, description: str | None, amount: str | None) -> bool:
    """Whether a line of a print of the order holds the words of a charge and its amount, with the quantity 1 or none: the buyer entered it."""
    key, wanted = set(charge_key(description)), _number(amount)
    if not key or wanted is None:
        return False
    quantity = _number(line.quantity.value)
    if line.quantity.value is not None and quantity != 1:
        return False
    held = set(charge_key(line.description.value or line.description.text))
    return key <= held and any(_number(value.value) == wanted for value in (line.unit_price, line.net_price))


# --- the charges of a case against the list: a second charge of the same kind, and a row that is outdated ---

def _on_the_list(prepared: Path, po_number: str, tryout: bool) -> tuple[list, set[str]]:
    """The changes "add this line" of the order, the put-back and undo rows apart, and the entry ids that such a row takes back. An OSError of
    the list's files is raised."""
    from aid.execution.by_hand import ADD_KIND, changes
    found = changes(prepared)[0]
    back = {one.puts_back for one in found if one.puts_back is not None and one.state in ("open", "entered", "seen", "already")}
    return [one for one in found if one.kind == ADD_KIND and one.po_number == po_number and one.tryout == tryout and one.new_value is not None
            and one.puts_back is None and one.rule_id != "undo"], back


def held_changes(prepared: Path, po_number: str, tryout: bool = False) -> tuple[list, list]:
    """The changes "add this line" of the order that a new charge can meet (open, entered or seen, not put back), and those that were dropped;
    both oldest first. A change that was withdrawn, replaced or undone is neither. An OSError of the list's files is raised."""
    found, back = _on_the_list(prepared, po_number, tryout)
    return ([one for one in found if one.state in ("open", "entered", "seen") and not set(one.ids) & back],
            [one for one in found if one.state == "dropped"])


def pairs_of(cases_root: Path, case_id: str) -> set[str] | None:
    """The order lines that the case paired a line of its confirmation with (step 04_match), None when that cannot be read."""
    from aid.case import load_case
    try:
        return {line_id for pair in load_case(Path(cases_root), case_id).read_step("match")["pairs"] for line_id in pair["po_line_ids"]}
    except (OSError, ValueError, KeyError, TypeError):
        return None


class Met(NamedTuple):
    """What a charge of a case is against the list: "new" (add it, as the row `line_id`: None for the first of its words on the order, else "2",
    "3"), "settled" (the change holds it already, nothing to add), "held" (the change is a charge of its kind that only the buyer can tell from
    this one; `line_id` is that of the row his "Overnemen" adds) or "unknown" (the list cannot be read)."""
    verdict: str
    change: object = None
    other: str | None = None
    line_id: str | None = None


def plan(found: dict[str, tuple[str, str]], prepared: Path, po_number: str, case_id: str, paired: set[str], words: Iterable[str],
         tryout: bool = False, kin: Iterable[str] = ()) -> dict[str, Met]:
    """The charges of one case (`found`, flag id -> (description, amount), in the order they are to be served) against the list: flag id -> Met.

    Each charge line gets a row of its own. A charge is first held by a change of the same amount that no charge line before it took, of the same
    words or the same kind: one that only this case and the cases it takes the place of asked (`kin`, linked.superseded), or one of a case that
    paired an order line this case paired too ("settled"; "new" with its own row when only this case asked it, so that a run again writes it
    again). Any other charge is "held" when a change of its kind stands on the list that is not an open one of its own or its kin's, else "new".
    Its row is the lowest number that no such change, no dropped change of another delivery and no earlier line of this case has; a dropped change
    of its own delivery and amount keeps its row, and so stays dropped. A list that cannot be read gives "unknown" for all."""
    from aid.execution.by_hand import ADD_KIND, same_value
    cases_root, kin = Path(prepared).parent, set(kin) | {case_id}
    try:
        held, dropped = held_changes(prepared, po_number, tryout)
    except OSError:
        return {flag_id: Met("unknown") for flag_id in found}

    def mine(one) -> bool:
        return set(one.case_ids) <= kin

    def shares(one) -> bool:
        theirs = pairs_of(cases_root, one.case_ids[-1])
        return theirs is not None and bool(paired & theirs)

    def other(one) -> str:
        return next((case for case in reversed(one.case_ids) if case != case_id), case_id)

    def number(one) -> int:
        return int(one.line_id) if (one.line_id or "").isdigit() else 1

    def alike(one, description: str) -> bool:
        return charge_key(one.description) == charge_key(description) or bool(kinds_of(description, words) & kinds_of(one.description, words))

    out: dict[str, Met] = {}
    taken: list = []                              # the changes that a charge of this case took
    used: dict[tuple, set[int]] = {}              # the words of a charge -> the numbers of rows that are spoken for
    for one in [*held, *[one for one in dropped if not (mine(one) or shares(one))]]:
        used.setdefault(charge_key(one.description), set()).add(number(one))
    for flag_id, (description, amount) in found.items():          # first those that the list holds already
        same = [one for one in held if one not in taken and alike(one, description) and same_value(ADD_KIND, one.new_value, amount)
                and (mine(one) or shares(one))]
        same.sort(key=lambda one: charge_key(one.description) != charge_key(description))
        if same:
            one = same[0]
            taken.append(one)
            out[flag_id] = (Met("new", line_id=one.line_id) if set(one.case_ids) == {case_id}
                            else Met("settled", one, other(one), one.line_id))
    for flag_id, (description, amount) in found.items():
        if flag_id in out:
            continue
        key = charge_key(description)
        numbers = used.setdefault(key, set())
        again = next((one for one in dropped if one not in taken and charge_key(one.description) == key and (mine(one) or shares(one))
                      and same_value(ADD_KIND, one.new_value, amount) and number(one) not in numbers), None)
        if again is not None:
            taken.append(again)
            row = number(again)
        else:
            row = next(n for n in range(1, len(numbers) + 2) if n not in numbers)
        numbers.add(row)
        line_id = str(row) if row > 1 else None
        foreign = [one for one in held if alike(one, description) and not (mine(one) and one.state == "open")]
        out[flag_id] = Met("held", foreign[-1], other(foreign[-1]), line_id) if foreign else Met("new", line_id=line_id)
    return out


def outdated(prepared: Path, po_number: str, case_id: str, kin: Iterable[str], found: list[Charge], words: Iterable[str],
             tryout: bool = False) -> list:
    """The open changes "add this line" that only this case and the cases it takes the place of asked (`kin`) and that this case's reading no
    longer asks: it has no such charge, or a clean one of another amount. A charge in doubt keeps the row of its words or kind, for the buyer. A
    change that is ticked, that Exact shows or that another case asked too is never among them."""
    from aid.execution.by_hand import ADD_KIND, same_value
    held, _ = held_changes(prepared, po_number, tryout)
    stale = [one for one in held if one.state == "open" and set(one.case_ids) <= set(kin) | {case_id}]
    left = list(found)

    def take(one, fits) -> Charge | None:
        charge = next((charge for charge in left if fits(charge)), None)
        if charge is not None:
            left.remove(charge)
        return charge

    kept = []
    for one in stale:                                      # the same words and amount: it stays
        if take(one, lambda charge: charge.cause is None and charge_key(charge.description) == charge_key(one.description)
                and same_value(ADD_KIND, one.new_value, charge.amount)):
            kept.append(one)
    for one in [one for one in stale if one not in kept]:
        if (take(one, lambda charge: charge.cause is not None and charge_key(charge.description) == charge_key(one.description))
                or take(one, lambda charge: charge.cause is not None and kinds_of(charge.description, words) & kinds_of(one.description, words))):
            kept.append(one)
    return [one for one in stale if one not in kept]


# --- the rule of the pipeline: X01 ---

def standard_charges(actions: list, findings, ctx, settings, doc_lines: dict[str, DocLine], po_lines: dict[str, DocLine],
                     doc_currency: str | None, order_currency: str | None, case_id: str = "", paired: set[str] = frozenset(),
                     tryout: bool = False, kin: Iterable[str] = ()) -> list:
    """The actions of the routing with rule X01 (see the module docstring), for a confirmation with the setting standard_charges on; `actions` itself
    when the setting is off, for a cart, and when no extra line is a standard charge.

    Each extra line that is one (is_standard_charge, one amount read without doubt that is no more than standard_charge_max, no line of the same kind
    in the order, the currency of the order) leaves the question to the supplier, or the review item "messages off for this supplier", of rule R07 of
    its template: the action keeps its other items and ids, and is left out when none is left, as K01 of aid/pipeline.py does. It is the AUTO action
    X01 of its own, the operation po_line_add (description, quantity 1, the amount), after the action it left. A line of 0,00 needs nothing and
    is just left out. A line above standard_charge_max is a REVIEW action of X01 with the reason ABOVE_MAX; a line that passes the words but not the
    rest stays as it was, a question. On a PO above the authorization the action is R10 as a price change is (routing), and on one whose total is
    unknown with a limit set a review item of R10, "PO total unknown". When anything changed the last action R01 (attach and confirm) is made again
    by the rules of the routing, since it depends on the other actions: the case closes when nothing else is open.

    Each charge line gets a row of its own on the list (plan; `case_id` is this case, `paired` the order lines it paired and `kin` the cases it
    takes the place of). A charge that the list holds already is an AUTO action of X01 without operation (SETTLED), one that only the buyer can
    tell from a line of its kind a REVIEW action of X01 (HELD). A list that cannot be read is the cause "list"."""
    if not settings.standard_charges or ctx.kind != "confirmation":
        return actions
    from aid.routing import Action, MessageSpec, _Rules, _reapproval, _total_unknown      # the routing imports the settings, which import this module
    codes = [norm_code(line.item_code.value or line.item_code.text) for line in po_lines.values()]
    out, changed = [], False
    verdicts = {flag.flag_id: _verdict(flag, doc_lines, codes, po_lines, settings, doc_currency, order_currency) for flag in findings.flags}
    met = plan({flag_id: verdict for flag_id, verdict in verdicts.items() if isinstance(verdict, Take)}, Path(settings.cases_root) / "prepared",
               ctx.po_number, case_id, set(paired), settings.standard_charge_words, tryout, kin) if ctx.po_number else {}
    for action in actions:
        asked = (action.route == "ASK" and action.message is not None and action.message.template == "line_missing_extra") or (
            action.route == "REVIEW" and action.rule_id == "R07" and action.reason == "messages off for this supplier")
        items = action.message.items if action.message is not None else None
        if not asked or action.rule_id != "R07" or (items is not None and len(items) != len(action.finding_ids)):
            out.append(action)
            continue
        kept, kept_items, made, dear, known, doubted = [], [], [], [], [], []
        for position, finding_id in enumerate(action.finding_ids):
            verdict = verdicts.get(finding_id)
            if isinstance(verdict, Take) and finding_id in met:
                state = met[finding_id]
                if state.verdict == "unknown":            # the list cannot be read: the buyer looks
                    verdict = Check("list")
                elif state.verdict != "new":
                    known.append((finding_id, state))
                    changed = True
                    continue
            if verdict is None:
                kept.append(finding_id)
                kept_items += [items[position]] if items is not None else []
            elif verdict == "zero":
                changed = True
            elif isinstance(verdict, Check):
                doubted.append((finding_id, verdict.cause))
                changed = True
            elif isinstance(verdict, str):
                dear.append(finding_id)
                changed = True
            else:
                made.append((finding_id, verdict))
                changed = True
        if len(kept) == len(action.finding_ids):
            out.append(action)
            continue
        changed = True
        if kept:
            out.append(action.model_copy(update={"finding_ids": kept} | ({"message": MessageSpec(template=action.message.template, items=kept_items)}
                                                                          if items is not None else {})))
        if dear:
            out.append(Action(route="REVIEW", rule_id=RULE_ID, finding_ids=dear, reason=ABOVE_MAX, setting=MAX_SETTING))
        for finding_id, cause in doubted:
            out.append(Action(route="REVIEW", rule_id=RULE_ID, finding_ids=[finding_id], reason=f"{CHECK}: {cause}", setting=SETTING))
        for finding_id, (verdict, one, other, _) in known:
            if verdict == "settled":
                out.append(Action(route="AUTO", rule_id=RULE_ID, finding_ids=[finding_id], reason=f"{SETTLED} {other}", setting=SETTING))
            else:
                out.append(Action(route="REVIEW", rule_id=RULE_ID, finding_ids=[finding_id], setting=SETTING,
                                  reason=f"{HELD}: {one.new_value} | {one.description} | {other}"))
        for finding_id, (description, amount) in made:
            row = met[finding_id].line_id if finding_id in met else None
            op = _Rules(findings, ctx, settings).op("po_line_add", new_value=amount, description=description, quantity="1",
                                                    **({"line_id": row} if row else {}))
            charge = Action(route="AUTO", rule_id=RULE_ID, finding_ids=[finding_id], ops=[op], reason=TAKEN_OVER, setting=SETTING)
            if ctx.po_above_authorization:
                charge = _reapproval(charge)
            elif ctx.po_above_authorization is None and settings.authorization_limit is not None:
                charge = _total_unknown(charge)
            out.append(charge)
    if not changed:
        return actions
    rest = [action for action in out if not (action.rule_id == "R01" and action.route == "AUTO")]
    return rest + _Rules(findings, ctx, settings).case_operations(rest)


def charge_checks(findings, doc_lines: dict[str, DocLine], po_lines: dict[str, DocLine], settings, doc_currency: str | None,
                  order_currency: str | None) -> dict[str, str | None]:
    """Every extra line of the findings whose words say it is a charge, by the id of its flag, with the cause that it is in doubt (classify; None for a
    clean one, and for a line of 0,00). Empty with the setting standard_charges off."""
    if not settings.standard_charges:
        return {}
    codes = [norm_code(line.item_code.value or line.item_code.text) for line in po_lines.values()]
    found = ((flag.flag_id, classify(flag, doc_lines, codes, po_lines, settings, doc_currency, order_currency)) for flag in findings.flags)
    return {flag_id: charge.cause for flag_id, charge in found if charge is not None}


def charge_flags(findings, doc_lines: dict[str, DocLine], po_lines: dict[str, DocLine], settings, doc_currency: str | None,
                 order_currency: str | None) -> dict[str, tuple[str, str]]:
    """The extra lines of the findings that "Overnemen" adds as a new line, whatever their amount (the highest amount and the authorization are not
    looked at): the clean charges and those whose only doubt is a line of the same kind in the order, since their amount is certain; the id of the flag
    -> (the description, the amount in normal form; "0.00" for a line that needs nothing). A charge in doubt of any other cause has no amount that can
    be added and is not among them. Empty with the setting standard_charges off. Used by the close, and for a case that goes to the buyer as a whole
    (a rule above X01, R11), where a clean charge is taken over when the case closes."""
    if not settings.standard_charges:
        return {}
    codes = [norm_code(line.item_code.value or line.item_code.text) for line in po_lines.values()]
    found = {}
    for flag in findings.flags:
        one = classify(flag, doc_lines, codes, po_lines, settings, doc_currency, order_currency)
        if one is not None and one.cause in (None, "order line"):
            found[flag.flag_id] = (one.description, one.amount if one.amount is not None else "0.00")
    return found


def _verdict(flag, doc_lines: dict[str, DocLine], codes: list, po_lines: dict[str, DocLine], settings, doc_currency: str | None,
             order_currency: str | None):
    """What a flag of an extra line is for the rule: None (its words do not say it is a charge: the question stays), "zero" (a line of 0,00: no line to
    add), ABOVE_MAX (above the highest amount), Check(cause) (a charge in doubt, for the buyer) or Take(description, amount) of a line to add."""
    found = classify(flag, doc_lines, codes, po_lines, settings, doc_currency, order_currency)
    if found is None:
        return None
    number = _number(found.amount)
    if found.cause is None and number == 0:
        return "zero"
    if found.cause in (None, "order line") and settings.standard_charge_max is not None and number > settings.standard_charge_max:
        return ABOVE_MAX
    return Take(found.description, found.amount) if found.cause is None else Check(found.cause)
