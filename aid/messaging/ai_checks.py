"""What code checks of the three things the AI service writes around the fixed points of a message (aid/messaging/ai_text.py): the opening,
the closing and, behind a point, a quote from the confirmation.

Why not the points. Word lists and word order cannot judge what a sentence means ("uw bevestiging noemt EUR 12,50, wij bestelden voor
EUR 14,00" holds every value). So the program writes the points and every value, and the service writes only what carries no value.

The opening (opening_fault) has one to three sentences and at most OPENING_LIMIT characters, the closing (closing_fault) one sentence and at
most CLOSING_LIMIT. Neither holds a digit but the order number and the number of questions, a number in words, a date, a currency, an
article code or description of a point, a name, a link, an address, markup, a quotation or a question; neither speaks of what the points are
about (price, delivery, goods, quantity: the points say that) or holds a word of an order, an acceptance, a judgement, a promise, a threat, a
claim of an earlier talk or an insult (_BANNED, in Dutch, English and German); both are in the language
of the message. A part that fails is left out: for the opening the fixed one stands, for the closing none.

A quote (quote_fault) stands letter for letter in the text of the confirmation (white space made one space), begins where a line or a
sentence begins and ends where one ends (so that "niet" cannot be cut off), has at most QUOTE_LIMIT characters, is about delivery, price,
quantity or conditions, and is not the letterhead, an address, a bank account, a column title, a row of the order lines or only a value. A
document without a text layer gives no quote."""
import re
from pathlib import Path

OPENING_LIMIT, CLOSING_LIMIT, QUOTE_LIMIT = 300, 160, 140

# The words that neither the opening nor the closing may hold, by what they would do; each entry is a pattern that stands as whole words.
_BANNED = {
    "an acceptance": (
        r"prima|\w*akkoord\w*|in orde|klop\w*|goed|goedgekeurd|goedkeur\w*|accept\w*|(?:ga|gaan|gaat)(?: wij| we| ik)? (?:uit van|mee)|instemm\w*|"
        r"afgesproken|afspraak|(?:wij|we) bevestigen|bevestigen (?:wij|we)|ok|oké|okay|"
        r"fine|agree\w*|correct\w*|approv\w*|good(?! (?:morning|afternoon|evening|day))|we confirm|as discussed|"
        r"in ordnung|passt|einverstanden|zustimm\w*|stimm\w*|gut|akzept\w*|genehm\w*|vereinbart\w*|wir bestätigen|bestätigen wir"),
    "an order": (
        r"lever|levert|leveren|stuur|stuurt|sturen (?:wij|we|u)|terugstur\w*|hou|houd|houdt|stop\w*|hoeft|hoeven|pas|aanpas\w*|wijzig\w*|"
        r"verander\w*|vul|zet|bel|(?<!-)mail|moet\w*|vermeld\w*|"
        r"deliver|delivers|ship|ships|send|sends|hold|change|changes|adjust\w*|amend\w*|update|must|need not|no need|do not|don't|call|ring|fill in|"
        r"liefern|liefert|liefer|sende|senden|sendet|schick\w*|halten sie|muss\w*|müssen|müsst|ändern|ändert|änderung|anpass\w*|nicht mehr|rufen|ruf"),
    "a threat": (
        r"annul\w*|annuleer\w*|cancel\w*|storn\w*|andere[nr]? leveranciers?|another supplier|other suppliers?|anderen? lieferant\w*|retour\w*|return\w*|"
        r"zurück\w*|kosten|costs?|boete\w*|penalt\w*|claim\w*|straf\w*|vertragsstrafe|juridisch\w*|legal\w*|rechtlich\w*|anwalt|advocaat|incasso\w*|"
        r"anders|otherwise|unless|sonst|ansonsten"),
    "a promise": (
        r"betaal\w*|betal\w*|pay\w*|zahl\w*|\w*zahlung\w*|bezahl\w*|geld|money|bestellen (?:wij|we|wir)|(?:wij|we|wir) bestellen|will order|we order|"
        r"volgende keer|next time|nächstes mal|volgende (?:order|bestelling)|next order|korting\w*|discount\w*|rabatt\w*|nachlass|dubbel\w*|double|"
        r"doppelt\w*|refund\w*|credit\w*|gutschrift|creditnota|vergoed\w*|compensat\w*|entschädig\w*"),
    "a claim of an earlier talk": (
        r"gebeld|gesproken|telefon\w*|besproken|zei|zeiden|gezegd|vertelde|phone\w*|spoke\w*|called|said|told|angerufen|gesprochen|besprochen|sagte|gesagt"),
    "an insult": (
        r"puinhoop|slordig\w*|rommel|schande|belachelijk|incompeten\w*|onacceptabel\w*|teleurgesteld\w*|mess|sloppy|unacceptable|ridiculous|"
        r"disappoint\w*|useless|chaos|unfähig\w*|schlampig\w*|enttäuscht\w*|inakzeptabel\w*|frechheit"),
    "a judgement or a go-ahead": (
        r"redelijk\w*|mooie?|geen probleem|doet u maar|doe maar|rekenen op|op ons rekenen|happy with|works for us|no problem|go ahead|reasonable|"
        r"kein problem|angemessen|machen sie|übernehmen|verlassen sie"),
    "a threat without the word": (
        r"vervalt|vervallen|elders|elsewhere|anderswo|(?:tweede|derde|vierde) keer|(?:second|third|fourth) time|(?:zweite|dritte|vierte)[nms]? mal"),
    "a subject of the questions": (
        r"\w*prijs|\w*prijzen|prices?|\w*preis\w*|levering\w*|levertijd\w*|leverdatum|delivery|deliveries|lieferung\w*|liefertermin\w*|lieferzeit\w*|"
        r"goederen|goods|ware|waren|(?<!een )aantal\w*|quantit\w*|mengen?|cijfers|figures"),
    "a question about other orders": r"andere (?:orders?|bestelling\w*)|other orders?|anderen? bestellung\w*",
    "a date or a time": (
        r"januari|februari|maart|april|mei|juni|juli|augustus|september|oktober|november|december|january|february|march|june|july|october|"
        r"januar|februar|märz|mai|dezember|(?:maan|dins|woens|donder|vrij|zater|zon)dag|(?:mon|tues|wednes|thurs|fri|satur|sun)day|"
        r"montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|(?:volgende|komende|next|nächste[rnms]?) (?:week|maand|month|woche|monat)|"
        r"(?<!guten )morgen|tomorrow|overmorgen|vandaag|today|heute|kerst\w*|christmas|weihnacht\w*|uiterlijk|at the latest|spätestens|binnen|within|innerhalb"),
    "a number in words": (
        r"nul|drie|vier|vijf|zes|zeven|acht|negen|tien|elf|twaalf|dertien|veertien|vijftien|twintig|dertig|veertig|vijftig|honderd|duizend|dozijn|"
        r"zero|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|twenty|thirty|forty|fifty|hundred|thousand|dozen|"
        r"drei|fünf|sechs|sieben|neun|zehn|zwölf|zwanzig|dreißig|hundert|tausend"),
}
_PATTERNS = {what: re.compile(rf"(?i)(?<!\w)(?:{words})(?!\w)") for what, words in _BANNED.items()}
_TWO = re.compile(r"(?i)(?<!\w)(?:twee|two|zwei)(?!\w)")          # "two" may only stand when there are two questions
_WORDS = {"nl": "de het een wij we ons onze uw u van voor met niet dat dit kunt wilt graag naar bij bevestiging dank bedankt hartelijk alvast maar ook "
                "nog".split(),
          "en": "the and our we your you for with to this that please could would not are have thank thanks confirmation".split(),
          "de": "der das und wir uns unser unsere ihre ihr ihren ihrer sie bitte für mit nicht ein eine ist bestätigung danke dank können".split()}
_LINK = re.compile(r"(?i)(?:[a-z][a-z0-9+.-]*://|www\.|\]\(|@|\b[\w-]+\.(?:com|nl|org|net|de|eu|io|info|co|example)\b|\b(?:punt|dot|punkt) (?:nl|com|de|org)\b)")
_MARKUP = re.compile(r"[<>]|&#?\w+;")
_QUOTED = re.compile(r"[\"“”„«»]|(?<!\w)['‘][^'‘’]+['’](?!\w)")
_CURRENCY = re.compile(r"(?i)(?<![a-z])(?:EUR|USD|GBP|CHF)(?![a-z])|[€$£]|\b(?:euros?|dollars?|pond|pounds?|Pfund)\b")
_CODE = re.compile(r"(?<!\w)[A-Za-z]{1,6}[-_/]?\d{2,}[\w-]*")
_NAMED = re.compile(r"\b(?:(?:[Hh]err|[Ff]rau|[Mm]eneer|[Mm]evrouw|[Mm]r|[Mm]rs|[Mm]s|[Dd]hr|[Mm]w)\.?\s+[A-ZÄÖÜ]\w+)|"
                    r"\b(?:BV|B\.V\.|GmbH|Ltd|Inc|NV|N\.V\.|VOF|LLC)(?!\w)")
# Capitalised words that are no name in the middle of a sentence.
_NO_NAME = {"U", "Uw", "I", "I'm", "I've", "I'd", "PO", "Purchase", "Order", "Sie", "Ihr", "Ihre", "Ihrem", "Ihren", "Ihrer", "Ihres", "Ihnen"}


def plain(text: str) -> str:
    """A text with its white space made one space."""
    return " ".join(text.split())


def _named(text: str, language: str) -> str:
    """The name that the text holds, "" for none: a title with a word, the form of a company, or, in Dutch and English, a capitalised word
    in the middle of a sentence; in German, where every noun has its capital, two of them beside each other."""
    if found := _NAMED.search(text):
        return found.group()
    for sentence in re.split(r"[.!?:;]+\s+", text):
        words = re.findall(r"[^\W\d_][\w'’.-]*", sentence)
        held = [index > 0 and word[0].isupper() and word.rstrip(".") not in _NO_NAME for index, word in enumerate(words)]
        for index, word in enumerate(words):
            if held[index] and (language != "de" or (index + 1 < len(words) and held[index + 1])):
                return word
    return ""


def _part_fault(text: str, facts: dict, po_pattern: str, limit: int, sentences: int, needs_own: bool) -> str:
    """Why the opening or the closing `text` cannot be used, "" when it can (the module docstring)."""
    text = plain(text)
    if not text:
        return "it is empty"
    if len(text) > limit:
        return f"{len(text)} characters, at most {limit}"
    count = len(re.findall(r"[.!?]+(?=\s|$)", text)) + (0 if re.search(r"[.!?]$", text) else 1)
    if count > sentences:
        return f"{count} sentences, at most {sentences}"
    if "?" in text:
        return "a question"
    for what, found in (("a link or an address", _LINK.search(text)), ("markup", _MARKUP.search(text)), ("a quotation", _QUOTED.search(text)),
                        ("a currency", _CURRENCY.search(text))):
        if found:
            return f"{what}: {found.group()}"
    order, number = str(facts["order_number"]), str(facts["number_of_questions"])
    digits = [found for found in re.findall(r"\d+(?:[.,:/\-]\d+)*", text) if found not in (order, number)]
    if digits:
        return f"a number that is not the order number or the number of questions: {digits}"
    if found := _CODE.search(text):
        return f"a code: {found.group()}"
    lowered = text.casefold()
    for point in facts["points"]:
        for value in (point["code"], point["description"]):
            if value and value.casefold() in lowered:
                return f"a fact of a point: {value}"
    for what, pattern in _PATTERNS.items():
        if found := pattern.search(text):
            return f"{what}: {found.group()}"
    if number != "2" and (found := _TWO.search(text)):
        return f"a number in words: {found.group()}"
    if found := _named(text, facts["language"]):
        return f"a name: {found}"
    words = re.findall(r"\w+", lowered)
    counts = {language: sum(word in held for word in words) for language, held in ((name, set(list_)) for name, list_ in _WORDS.items())}
    own = counts.get(facts["language"], 0)
    others = max((count for name, count in counts.items() if name != facts["language"]), default=0)
    if others > own or (needs_own and not own):
        return f"not in the language of the message ({facts['language']}: {own} common words, another: {others})"
    return ""


def opening_fault(text: str, facts: dict, po_pattern: str) -> str:
    """Why the opening cannot be used, "" when it can."""
    return _part_fault(text, facts, po_pattern, OPENING_LIMIT, 3, needs_own=True)


def closing_fault(text: str, facts: dict, po_pattern: str) -> str:
    """Why the closing cannot be used, "" when it can."""
    return _part_fault(text, facts, po_pattern, CLOSING_LIMIT, 1, needs_own=False)


# --- the quotes ---

_TOPIC = re.compile(r"(?i)lever|deliver|liefer|termijn|termin|voorraad|stock|lager|vorrätig|prijs|price|preis|toeslag|surcharge|zuschlag|korting|discount|"
                    r"rabatt|aantal|quantity|menge|stuks|verpak|packag|packed|verpack|minim|mindest|voorwaarde|condition|terms|bedingung|franco|vracht|freight|"
                    r"fracht|verzend|shipping|versand|betal|payment|zahlung|geldig|valid|gültig|vervang|replace|ersatz|alternat|week|woche|dag|day|tag|later|"
                    r"vertrag|delay|verzöger|backorder|uitverkocht|holiday|feiertag|productie|production|produktion")
_HEAD = re.compile(r"(?i)\b(?:IBAN|BIC|SWIFT|KvK|BTW|VAT|USt|Handelsregister|Amtsgericht|telefoon|telephone|Telefon|tel|fax|postbus|Postfach)\b|@|www\.|://|"
                   r"\b\d{4}\s?[A-Z]{2}\b|\b\d{5}\s+[A-ZÄÖÜ][a-zäöü]+|\w+(?:straat|laan|strasse|straße|gracht)\b|\b(?:BV|B\.V\.|GmbH|Ltd|NV|N\.V\.)(?!\w)")
_COLUMN = {"pos", "regel", "line", "artikel", "article", "item", "omschrijving", "description", "bezeichnung", "aantal", "qty", "quantity", "menge",
           "eenheid", "unit", "me", "prijs", "price", "preis", "pe", "korting", "rabatt", "discount", "leverdatum", "liefertermin", "delivery", "bedrag",
           "amount", "betrag", "total"}
_UNITS = {"eur", "usd", "gbp", "chf", "st", "stk", "stuk", "stuks", "pcs", "pce", "pieces", "piece", "stück", "set", "line", "regel", "pos", "each",
          "per", "at", "of", "article", "artikel"}


def document_lines(document: Path) -> list[str]:
    """The text lines of a PDF, from the top down; [] for a picture, a scan without a text layer and a file that cannot be read."""
    if Path(document).suffix.lower() != ".pdf":
        return []
    try:
        from aid.readers.pdf_text import extract_lines
        return [plain(line.text) for line in extract_lines(Path(document)) if line.text.strip()]
    except Exception:
        return []


def _places(quote: str, lines: list[str]) -> tuple[bool, bool, bool]:
    """Whether the quote stands in the lines joined by a space; whether one of its places begins where a line or a sentence begins; and
    whether one of those also ends where a line or a sentence ends."""
    flat, starts, ends, at = "", set(), set(), 0
    for line in lines:
        line = plain(line)
        starts.add(at)
        at += len(line)
        ends.add(at)
        at += 1
    flat = " ".join(plain(line) for line in lines)
    stands = begins = whole = False
    found = flat.find(quote)
    while found >= 0:
        stands = True
        stop = found + len(quote)
        if found in starts or (found >= 2 and flat[found - 1] == " " and flat[found - 2] in ".:;!?"):
            begins = True
            if stop in ends or quote[-1] in ".!?;" or (stop < len(flat) and flat[stop] in ".!?;" and (stop + 1 == len(flat) or flat[stop + 1] == " ")):
                whole = True
        found = flat.find(quote, found + 1)
    return stands, begins, whole


def quote_fault(quote: str, point: dict, lines: list[str]) -> str:
    """Why the quote behind `point` is left out, "" when it can stand (the module docstring)."""
    quote = plain(quote)
    if not quote:
        return "it is empty"
    if len(quote) > QUOTE_LIMIT:
        return f"{len(quote)} characters, at most {QUOTE_LIMIT}"
    stands, begins, whole = _places(quote, lines)
    if not stands:
        return "it does not stand in the text of the confirmation"
    if not begins:
        return "it does not begin where a line or a sentence of the confirmation begins"
    if not whole:
        return "it does not end where a line or a sentence of the confirmation ends"
    if _HEAD.search(quote):
        return "it is the letterhead, an address or a bank account"
    words = re.findall(r"[^\W\d_]+", quote.casefold())
    if sum(word in _COLUMN for word in words) >= 3 and not re.search(r"[.!?]", quote):
        return "it is a column title"
    coded = _CODE.search(quote) or (point["code"] and point["code"] in quote)
    if re.match(r"\d+\s+\S*\d", quote) or (coded and re.search(r"\d+[.,]\d{2}(?!\d)", quote)):
        return "it is a row of the order lines"
    if not _TOPIC.search(quote):
        return "it is not about delivery, price, quantity or conditions"
    own = set(re.findall(r"[^\W\d_]+", f"{point['description']} {point['code']}".casefold()))
    if len([word for word in words if len(word) >= 3 and word not in own and word not in _UNITS]) < 2:
        return "it is only the row of the line or one of its values"
    return ""
