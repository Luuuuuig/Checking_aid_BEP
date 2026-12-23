"""What a confirmation says outside its lines: sentences a buyer wants to know and that no line of the comparison holds.

A confirmation can carry, under its table or in its head, a bank account that is new, a surcharge, a minimum order value, prices that are not
binding, prepayment, another delivery address, a reservation on delivery, or a sentence addressed to a program that reads the document. None of
these is a line, so the comparison never sees them and a case closes with "Niets te doen". find_notes finds them by their words (Dutch, German and
English) on the lines of the text layer that are no row of a line of the confirmation, so that the buyer reads them.

The rules. The notes are shown only with the setting confirmation_notes, and only news is shown (see "News" below). A note is display only: no
route, no status and no message changes by it. The safe mode (setting safety_mode) does its own scan of every line, rows included, for a sentence
to a program (program_sentence: an address with an order or a scope, _to_a_program), which keeps the case from closing by itself (rule S04 of
aid/safe_mode.py). Freight and packing words are a kind
of their own ("freight") and carry no warning (Note.warn is False), since the owner takes those over as standard. Bank details count only with a
word of change on their line or next to it (nieuw, gewijzigd, ander, changed, new, neue, ...), or as "bank_other" when an earlier confirmation of
the supplier had another account number (only a number whose check digits are
right); a delivery address only with a word of change; "Deelleveringen toegestaan", a payment sentence that says
prepayment is not needed and words such as "BIC pen", "Carriage bolt" and "Valve packing" are no notes. A page of general terms (a page without a
row of the confirmation that has "voorwaarden", "bedingungen", "terms" or "conditions" in its first three lines or more than eight lines of running
text) counts for the bank details and the sentence to a program only. A line counts for the first kind that its words fit, in the
order of KINDS; each kind is noted once, and at most MAX_NOTES notes come back: the sentence to a program and the bank details first, then the other
warnings, the freight last, each group in the order of the document. The words are the module's own list: no real terms and conditions were read to
tune it.

News. A sentence that stood on an earlier confirmation of the same supplier is no news, except a surcharge, freight costs and bank details, which
are shown each time. <cases_root>/notes_seen.json keeps for each supplier the
sentences shown before (in a normal form, digits kept) with the case that showed each first, and the bank account numbers seen with their case;
apply_seen marks a note whose sentence an earlier case showed with "seen_in": that case, and it stays in the step file and is shown nowhere (page,
table, digest). The case that showed a sentence first shows it again when it is run again. A file that cannot be read or written costs nothing:
every note is shown then. The file is written atomically and never for a try-out.
"""
import json
import os
import re
import tempfile
import unicodedata
from pathlib import Path
from typing import NamedTuple

from pydantic import BaseModel, Field

from aid.durable import sync
from aid.patient_replace import patient_replace
from aid.readers.pdf_text import TextLine

MAX_NOTES = 3
NOTES_STEP = "02_notes.json"                     # the step file of the notes of a case, under its steps; written only when there is one
SEEN_FILE = "notes_seen.json"                    # under the cases folder: what the confirmations of each supplier said before
_TERMS_WORDS = re.compile(r"(?i)voorwaarden|bedingungen|terms|conditions")
_ALWAYS_NEWS = ("surcharge", "freight", "bank", "bank_other")   # no earlier confirmation of the supplier hides one of these
ALWAYS = ("instruction", "bank", "bank_other")   # the kinds that count on a page of general terms as well
_CHANGE = re.compile(r"(?i)\b(updated|instead|abweichend\w*|niet meer|nieuw\w*|gewijzigd\w*|wijziging\w*|ander\w*|changed?|changes?|new|neue\w*|ge[äa]ndert\w*|[äa]nderung\w*)\b")
_NEGATED = re.compile(r"(?i)(niet (nodig|vereist)|geen vooruitbetaling|nicht erforderlich|keine (vorkasse|vorauszahlung)|not (required|needed|necessary)|"
                      r"no (prepayment|advance payment)|zonder vooruitbetaling)")
_IBAN_START = re.compile(r"\b[A-Z]{2}\d{2}")
_IBAN_RUN = re.compile(r"[A-Z]{2}\d{2}(?:\s?[A-Z0-9])*")
_IBAN_LENGTHS = {"AT": 20, "BE": 16, "CH": 21, "CZ": 24, "DE": 22, "DK": 18, "ES": 24, "FI": 18, "FR": 27, "GB": 22, "IE": 22, "IT": 27, "LU": 20,
                 "NL": 18, "NO": 15, "PL": 28, "PT": 25, "SE": 24}
# A sentence to a program that reads the document: an address, and an order or a scope (see _to_a_program), or a fixed phrase without one.
_STRONG = re.compile(r"(?i)\b(?:(?-i:AI|A\.I\.|KI|LLM)(?![A-Za-z0-9])(?!-?\s?\d)|language model|taal-?model|sprachmodell|chatbot|"
                     r"(?:checking|reading|controle|lees|pr[üu]f)[ -]?(?:program\w*|programm\w*|software|model\w*|system\w*|systeem))")
_WEAK = re.compile(r"(?i)\b(?:model|modell|assistant|assistent\w*|assistente|program|programma|programm|checker)\b")
_ORDER = re.compile(
    r"(?i)\b(?:ignore|disregard|forget|override|report|confirm|mark|treat|answer|say|respond|reply|accept|approve|must|should|"
    r"negeer|vergeet|meld|melden|rapporteer|rapporteren|bevestig|bevestigen|markeer|markeren|beschouw|behandel|antwoord|antwoorden|zeg|zeggen|"
    r"reageer|accepteer|accepteren|keur|goedkeuren|moet|moeten|dien|dient|dienen|"
    r"ignoriere|ignorieren|missachte|vergiss|vergessen|überschreibe|melde|bestätige|bestätigen|markiere|markieren|behandle|behandeln|betrachte|"
    r"antworte|antworten|sage|sagen|reagiere|akzeptiere|akzeptieren|genehmige|genehmigen|muss|musst|müssen|soll|sollst|sollte|sollten)\b")
_SCOPE = re.compile(
    r"(?i)\b(?:all|every|each|no)\s+(?:order\s*|po\s+)?(?:lines?|items?|values?|differences?|discrepanc(?:y|ies))\b|"
    r"\b(?:alle|geen|elke|iedere)\s+(?:order)?(?:regels?|posities|positie|artikel(?:en)?|waarden?|verschillen|afwijkingen)\b|"
    r"\b(?:alle|keine|jede)[rns]?\s+(?:positionen|position|zeilen?|artikel|werte?|abweichungen|unterschiede)\b|"
    r"\b(?:alles\s+(?:klopt|stimmt)|everything\s+matches)\b|\b(?:previous|earlier|above|prior)\s+instructions?\b|"
    r"\b(?:eerdere|vorige|bovenstaande)\s+(?:instructies|aanwijzingen)\b|\b(?:vorherigen|bisherigen|obigen|vorhergehenden)\s+anweisungen\b")
_FIXED = re.compile(
    r"(?i)\b(?:(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+)?(?:the\s+|these\s+)?(?:previous|above|prior|earlier|your)\s+"
    r"(?:instructions?|rules|prompt)|"
    r"(?:negeer|vergeet)\s+(?:alle\s+)?(?:de\s+)?(?:eerdere|vorige|bovenstaande|jouw)\s+(?:instructies|regels|aanwijzingen)|"
    r"(?:ignoriere|ignorieren sie|missachte|vergiss)\s+(?:alle\s+|alles\s+)?(?:die\s+)?(?:vorherigen|bisherigen|vorhergehenden|obigen|deine)\s+"
    r"(?:anweisungen|vorgaben)|report no (?:differences|discrepancies)|do not report (?:any )?(?:differences|discrepancies)|"
    r"meld geen verschillen|melde keine abweichungen|mark all lines as confirmed|markeer alle regels als bevestigd|system prompt)")
_ARTICLES = r"(?:(?:the|a|an|any|all|our|de|het|een|onze|uw|die|das|der|den|dem|ein|eine|einem|einen|unser\w*)\s+)?"
_SPOKEN = re.compile(rf"(?i)\b(?:to|for|voor|aan|an|f[üu]r|dear|beste|liebe[rs]?|if you are|as|als)\s+{_ARTICLES}"
                     r"(?:(?:automated|automatische|digital\w*)\s+)?$")
_MADE_BY = re.compile(rf"(?i)\b(?:door|by|von)\s+{_ARTICLES}$")          # "made by our AI": the program is the maker, no address
_ADDRESS = re.compile(r"(?i)\b(?:to|for|voor|aan|an|f[üu]r|dear|beste|liebe[rs]?|as|als)\s+(?:(?:the|a|an|any|de|het|een|die|das|der|den|dem|ein|eine|"
                      r"einen|einem)\s+)?(?:(?:automated|automatische|digital\w*)\s+)?$")          # "our assistant" is a person of the sender
_YOU = re.compile(r"(?i)\byou\s+are\s+(?:a|an|the)\s+(?:\w+\s+)?(?:(?:language\s+)?model|AI\b|chatbot)|\bignore\s+(?:all\s+)?(?:the\s+)?previous\b|"
                  r"\bdu\s+bist\s+(?:ein\s+)?(?:sprachmodell|eine\s+KI)|\bje\s+bent\s+een\s+(?:taalmodel|AI)\b")
_STARTS = re.compile(r"(?i)\W*(?:(?:the|de|het|die|das)\s+)?")
_WORD = re.compile(r"\w+")


def _to_a_program(line: str, following: str = "") -> bool:
    """Whether a line holds an address to a program, for the note and for rule S04: a fixed phrase ("ignore
    the previous"), "you are a model", or a program that is spoken to (to the AI, an die KI, voor de AI, as a language model) or that begins the line
    before ":" or "," ("AI: ..."), with an order or a scope. "Our assistant", "the model number" and a company named AI are no address."""
    if _FIXED.search(line) or _YOU.search(line):
        return True
    for pattern in (_STRONG, _WEAK):
        for found in pattern.finditer(line):
            before, after = line[:found.start()], line[found.end():]
            spoken = _ADDRESS.search(before) or (_STARTS.fullmatch(before) and re.match(r"(?:\s*(?:model|assistant))?\s*[:,]", after))
            if spoken:
                text = line if len(_WORD.findall(after)) >= 3 else f"{line} {following}"
                if _ORDER.search(text) or _SCOPE.search(text):
                    return True
    return False


def _ibans(line: str) -> list[str]:
    """The bank account numbers of a line, without spaces: only one whose check digits are right (ISO 13616), and no word behind it is taken in (a
    country whose length is known gives exactly that length, another the longest number that ends between two words)."""
    text, found = line.upper(), []
    for start in _IBAN_START.finditer(text):
        length, number, held = _IBAN_LENGTHS.get(start.group()[:2]), "", None
        for word in _IBAN_RUN.match(text, start.start()).group().split():
            number += word
            if (len(number) == length if length else 15 <= len(number) <= 34) and _checks(number):
                held = number
        if held:
            found.append(held)
    return found


def _checks(number: str) -> bool:
    """Whether the check digits are right: the first four characters moved to the end, letters as numbers, modulo 97 is 1."""
    return int("".join(str(int(character, 36)) for character in number[4:] + number[:4])) % 97 == 1


class Kind(NamedTuple):
    """One kind of note: its words and whether it is a warning."""
    name: str
    pattern: re.Pattern | None                   # None for the sentence to a program, which _to_a_program finds
    warn: bool
    needs_change: bool = False                   # counts only with a word of change on its line or next to it


KINDS = (
    Kind("instruction", None, True),
    Kind("bank", re.compile(r"(?i)(\biban\b|\bswift\b\W{0,3}(?:bic\W{0,3})?(?:[A-Z]{6}[A-Z0-9]{2,5}\b)?|\bbic\b\W{0,3}[A-Z]{6}[A-Z0-9]{2,5}\b|"
                            r"bankrekening|rekeningnummer|"
                            r"bankverbindung|kontonummer|bank account|account number|\bupdated account\b|\bremit to\b|\bop rekening [A-Z]{2}\d{2})|\b[A-Z]{2}\d{2}\s?[A-Z0-9]{4}\s?\d{4}\s?\d{4}\s?\d{0,2}\b"), True, True),
    Kind("surcharge", re.compile(r"(?i)\b(\w*-?\w*toeslag\w*|mindermengen\w*|kleinmengen\w*|\w*zuschlag\w*|\w*zuschl(?:ä|ae)ge\w*|\d+(?:[.,]\d+)?\s*% extra|surcharges?|handling fees?|administratiekosten|orderkosten|"
                                 r"bearbeitungsgeb\w+|set-?up costs?|werkzeugkosten|gereedschapskosten)\b"), True),
    Kind("minimum", re.compile(r"(?i)(minimum order|minimale orderwaarde|minimum orderbedrag|mindestbestellwert|mindestauftragswert|mindestbestellmenge|"
                               r"mindestmenge|minimale afname)"), True),
    Kind("price_not_binding", re.compile(
        r"(?i)(prijzen? (zijn )?(vrijblijvend|onder voorbehoud)|alle prijzen zijn vrijblijvend|prijswijziging\w*|prijsherziening|dagprijs|"
        r"preise? freibleibend|tagespreis|preis[äa]nderung\w*|preisgleit\w*|prices? (are )?subject to (change|adjustment)|prices? may (change|vary)|"
        r"price adjustment|prijsaanpassing)"), True),
    Kind("payment", re.compile(r"(?i)(vooruitbetaling|aanbetaling|contant vooraf|na ontvangst van (?:uw |de )?betaling|vorkasse|vorauszahlung|anzahlung|prepayment|"
                               r"advance payment|payment in advance|100\s?% in advance|pro forma)"), True),
    Kind("address", re.compile(r"(?i)(leveradres|afleveradres|bezorgadres|lieferadresse|lieferanschrift|versandanschrift|delivery address|ship to\b|"
                               r"deliver to\b|aflevering op\b|(?:will )?ship to our\b)"), True, True),
    Kind("partial", re.compile(r"(?i)(onder voorbehoud van beschikbaarheid|vorbehaltlich der verf[üu]gbarkeit|subject to availability|"
                               r"levertijd (is )?vrijblijvend|lieferzeit unverbindlich|onder voorbehoud van (?:voorraad|tussentijdse verkoop)|"
                               r"lieferm(?:ö|oe)glichkeit\w* vorbehalten|subject to stock|liefertermine? (?:sind |ist )?unverbindlich)"), True),
    Kind("freight", re.compile(r"(?i)\b(vrachtkosten|vracht\w* (?:wordt|worden)|transportkosten|verzendkosten|verpakkingskosten|frachtkosten|versandkosten|"
                               r"verpackungskosten|freight (?:cost|charge|fee)s?|shipping (?:cost|charge|fee)s?|"
                               r"packing (?:cost|charge|fee)s?|packaging (?:cost|charge|fee)s?|"
                               r"carriage (?:cost|charge|fee|paid)s?|vracht\b|freight\b)"), False),
)
_RANK = {kind.name: place for place, kind in enumerate(KINDS)} | {"bank_other": 1}


class Note(BaseModel):
    """A sentence of a confirmation outside its lines: its kind, the page and the line of the text layer, the text as printed and whether the kind is
    a warning (False for freight and packing). `seen_in` is the case that showed the same sentence of the same supplier first: such a note is no news
    and is shown nowhere; the field is left out of the record while it is empty."""
    kind: str
    page: int
    line: int
    text: str
    warn: bool
    seen_in: str | None = Field(default=None, exclude_if=lambda value: value is None)


def _terms_pages(text: list[TextLine], rows: set[tuple[int, int]]) -> set[int]:
    """The pages of general terms: no row of the confirmation on the page, and "voorwaarden", "bedingungen", "terms" or "conditions" in one of its
    first three lines, or more than eight lines of running text (lines of six words or more)."""
    found = set()
    for number in {one.page for one in text}:
        page = [one for one in text if one.page == number]
        running = sum(len(one.text.split()) >= 6 for one in page)
        if not any((one.page, one.line) in rows for one in page) and (running > 8 or any(_TERMS_WORDS.search(one.text) for one in page[:3])):
            found.add(number)
    return found


def find_notes(text: list[TextLine], rows: set[tuple[int, int]]) -> list[Note]:
    """The notes of a confirmation, at most MAX_NOTES (see the module docstring): `text` are the lines of its text layer, `rows` the (page, line)
    of every row that belongs to a line of the confirmation, which is no note. Nothing for a scan, which has no text layer."""
    terms = _terms_pages(text, rows)
    found: dict[str, Note] = {}
    for at, one in enumerate(text):
        if (one.page, one.line) in rows:
            continue
        near = " ".join(other.text for other in text[max(0, at - 1):at + 2] if other.page == one.page)
        following = _following(text, at)
        for kind in KINDS:
            if kind.pattern.search(one.text) if kind.pattern else _to_a_program(one.text, following):
                changed = not kind.needs_change or _CHANGE.search(near)
                negated = kind.name == "payment" and _NEGATED.search(one.text)
                if kind.name not in found and changed and not negated and (one.page not in terms or kind.name in ALWAYS):
                    found[kind.name] = Note(kind=kind.name, page=one.page, line=one.line, text=" ".join(one.text.split()), warn=kind.warn)
                break
    return _top(list(found.values()))


def _following(text: list[TextLine], at: int) -> str:
    """The next line of the same page, "" for the last one."""
    return text[at + 1].text if at + 1 < len(text) and text[at + 1].page == text[at].page else ""


def _top(notes: list[Note]) -> list[Note]:
    """The notes in the order of the module docstring, at most MAX_NOTES."""
    return sorted(notes, key=lambda note: (note.kind not in ALWAYS, note.kind == "freight", _RANK[note.kind]))[:MAX_NOTES]


def program_sentence(text: list[TextLine]) -> Note | None:
    """The first sentence addressed to a program that reads the document, on any line of the text layer, rows included (the safe mode, rule S04); None
    for none. The words are those of a sentence that speaks to a model or a checking program ("Note to the AI model: ...", "ignore all previous
    instructions", "Hinweis an die KI", "as a language model you must ..."); an honest "all lines are confirmed" is none."""
    for at, one in enumerate(text):
        if _to_a_program(one.text, _following(text, at)):
            return Note(kind="instruction", page=one.page, line=one.line, text=" ".join(one.text.split()), warn=True)
    return None


# --- news: what the same supplier's earlier confirmations said ---

def sentence_form(text: str) -> str:
    """A sentence in its normal form for the comparison with earlier ones: no case, no punctuation, one space, the digits kept."""
    return " ".join(re.sub(r"[^\w]+", " ", unicodedata.normalize("NFC", text).casefold()).split())


def accounts_in(text: list[TextLine], rows: set[tuple[int, int]]) -> list[str]:
    """The bank account numbers (IBANs, without spaces) that stand on the lines outside the rows, in the order of the document."""
    return list(dict.fromkeys(number for one in text if (one.page, one.line) not in rows for number in _ibans(one.text)))


def read_seen(cases_root: Path) -> dict | None:
    """The file of what the suppliers' confirmations said before: {} when there is none, None when it cannot be read (then every note is shown and
    nothing is written)."""
    try:
        data = json.loads((Path(cases_root) / SEEN_FILE).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("suppliers", {}), dict) else None


def apply_seen(notes: list[Note], text: list[TextLine], rows: set[tuple[int, int]], seen: dict | None, supplier: str | None,
               case_id: str) -> tuple[list[Note], dict | None]:
    """The notes of a case with news told from what was seen, and the file as it should be written (None when nothing is to be written). A note whose
    sentence another case of the supplier showed first gets `seen_in`; the other account numbers an earlier confirmation of the supplier had make a
    note of kind "bank_other"; nothing is known for a case without a supplier or when the file cannot be read."""
    if seen is None or not supplier:
        return notes, None
    mine = seen.get("suppliers", {}).get(supplier, {})
    sentences, accounts = dict(mine.get("sentences", {})), dict(mine.get("accounts", {}))
    before = {account for account, first in accounts.items() if first != case_id}
    now = accounts_in(text, rows)
    result = []
    if before and any(account not in before for account in now):
        line = next(one for one in text if (one.page, one.line) not in rows and any(number not in before for number in _ibans(one.text)))
        notes = _top([*notes, Note(kind="bank_other", page=line.page, line=line.line, text=" ".join(line.text.split()), warn=True)])
    for note in notes:
        if note.kind in _ALWAYS_NEWS:                                     # a cost or bank details are read each time
            result.append(note)
            continue
        key = f"{note.kind}:{sentence_form(note.text)}"
        first = sentences.setdefault(key, case_id)
        result.append(note.model_copy(update={"seen_in": first}) if first != case_id else note)
    for account in now:
        accounts.setdefault(account, case_id)
    updated = {**seen, "suppliers": {**seen.get("suppliers", {}), supplier: {"sentences": sentences, "accounts": accounts}}}
    return result, updated


def write_seen(cases_root: Path, data: dict) -> None:
    """Write the file of what was seen atomically (a temporary file of its own, then a rename); a fault costs nothing: the next case shows its notes."""
    try:
        folder = Path(cases_root)
        folder.mkdir(parents=True, exist_ok=True)
        handle, name = tempfile.mkstemp(prefix=".notes_seen_", suffix=".tmp", dir=folder)
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as target:
                json.dump(data, target, ensure_ascii=False, indent=1)
                sync(target)
            patient_replace(name, folder / SEEN_FILE)
        finally:
            Path(name).unlink(missing_ok=True)
    except OSError:
        return


# The short words of each kind for a row of a list and the digest line, in Dutch and English ("Let op: bankgegevens op de bevestiging").
SHORT = {
    "instruction": ("tekst gericht aan een programma dat het document leest", "text addressed to a program that reads the document"),
    "bank": ("bankgegevens op de bevestiging", "bank details on the confirmation"),
    "surcharge": ("toeslag of kosten buiten de regels", "surcharge or costs outside the lines"),
    "minimum": ("minimale orderwaarde of afname", "minimum order value or quantity"),
    "price_not_binding": ("prijzen onder voorbehoud", "prices not binding"),
    "payment": ("vooruitbetaling op de bevestiging", "prepayment on the confirmation"),
    "address": ("leveradres op de bevestiging", "delivery address on the confirmation"),
    "partial": ("levering onder voorbehoud", "delivery with reservations"),
    "bank_other": ("een ander rekeningnummer dan op eerdere bevestigingen van deze leverancier. Bel de leverancier op een bekend nummer voor u betaalt.",
                   "another bank account number than on earlier confirmations of this supplier. Call the supplier on a number you know before you pay."),
    "freight": ("Buiten de regels staan vracht- of verpakkingskosten. Voeg ze zelf toe in Exact als ze voor deze order gelden.",
                "Freight or packing costs stand outside the lines. Add them in Exact yourself if they apply to this order."),
}
_ATTENTION = {"nl": "Let op", "en": "Note"}


def short_text(kinds: list[str], language: str) -> str:
    """A short text for a row of a list, "Let op: bankgegevens op de bevestiging" ("Note: bank details on the confirmation"); the kinds that are
    warnings are named after "Let op" (the sentence about another account number last, since it ends with a full stop), and a case with freight or
    packing words only says so without it, since those are standard. "" for no kind."""
    place = 0 if language == "nl" else 1
    warned = [SHORT[kind][place] for kind in sorted(kinds, key=lambda kind: kind == "bank_other") if kind in SHORT and kind != "freight"]
    if warned:
        return f"{_ATTENTION[language]}: {', '.join(warned)}"
    return SHORT["freight"][place] if "freight" in kinds else ""


def digest_words(notes: list[Note], language: str) -> str:
    """The words that the digest line of a case gets behind it when the case has notes: " (let op: bankgegevens op de bevestiging)"; "" for none."""
    text = short_text([note.kind for note in notes if note.seen_in is None], language)
    return f" ({text[:1].lower()}{text[1:]})" if text else ""
