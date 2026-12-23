"""A sentence on a confirmation that may say a line is not as ordered, in Dutch, German and English, whole words with their inflections.

Two answers. A sentence SAYS so when it holds one of the plain statements of _WORDS (not available, cancelled, replaced, in parts, a condition, changed,
rounded up, an extra on the price, later). Else the aid CANNOT JUDGE it (judge: "unsure") when, after the description, the known properties and labels
of an article (HS code, origin, EAN, drawing, article number, batch, weight, material, certificate, RoHS, warranty, packing) and a sentence that only
says the thing is there are taken out, what is left holds one of these classes of words: a denial; a limit with a number; stock or the life of the
article; another article; a change or a delay; a price that is not the printed one, or an amount or percentage that is none of the line's; an end; an
open matter; a date, a week or a number of pieces that is none of the line's. A stop costs the buyer a sentence to read, a miss a wrong order, so in
doubt the aid holds, and says that it cannot judge.

A sentence elsewhere on the page counts only when it also says what it is about: the order, all lines, a line by its number or an item code of the
order; one that only says what may happen (kan, indien, wenn, may, if) is a term.

What it cannot see: the same said with none of these words, another language, and a sentence elsewhere that does not say what it is about."""
import re
from collections.abc import Callable
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import NamedTuple

from aid.schema import _MONTHS, normalize_number

_WORDS = (
    # not available or cancelled
    r"niet\s+(?:meer\s+)?(?:leverbaar|geleverd)|niet\s+(?:meer\s+)?op\s+voorraad|vervalt|vervallen|geannuleerd|geschrapt|uitverkocht|uit\s+(?:het\s+)?assortiment",
    r"nicht\s+(?:mehr\s+)?(?:lieferbar|geliefert|verfügbar|verfuegbar|auf\s+lager|vorrätig)|entfällt|entfaellt|storniert|gestrichen|ausverkauft",
    r"not\s+(?:be\s+)?(?:available|delivered|supplied|in\s+stock)|cannot\s+be\s+(?:delivered|supplied)|cancell?ed|discontinued|out\s+of\s+stock|obsolete",
    # replaced
    r"(?:opvolger|opvolgend\s+artikel|nachfolge\w*|successor)(?=[^.;!?]*(?:geleverd|geliefert|supplied|delivered|lever|liefer))|vervangen\s+door|vervangt|vervangend\w*|alternatief|in\s+plaats\s+(?:van|hier\s?van|daar\s?van)|in\s+plaats\s+hiervan|i\.p\.v\.",
    r"ersetzt\s+durch|ersatz(?!\w*(?:\s+\w+)?\s+(?:für|fuer)(?!\w))\w*|statt(?:dessen)?|anstelle|anstatt",
    r"replaced\s+by|replaces|substitute\w*|instead",
    # in parts
    r"deellevering\w*|deelzending\w*|in\s+(?:twee|drie|meer(?:dere)?)\s+(?:delen|keer|leveringen)|nalevering|nageleverd|restant|rest\s+volgt|backorder|"
    r"(?:tweede|resterende?)\s+(?:deel|helft|stuks)",
    r"teillieferung\w*|teilmenge|in\s+(?:zwei|drei|mehreren)\s+(?:teilen|lieferungen)|restmenge|rest\s+folgt|nachlieferung|rückstand",
    r"partial\w*|remain(?:der|ing)|back[\s-]order\w*|(?:second|other)\s+(?:half|part)|(?:rest|balance)\s+(?:will\s+)?follow\w*|in\s+(?:two|three)\s+"
    r"(?:parts|shipments|deliveries)|split\s+(?:delivery|shipment)",
    # with a condition
    r"onder\s+voorbehoud(?!\s+van\s+(?:(?:onze\s+)?(?:algemene\s+)?voorwaarden|(?:druk|zet|type)))|nog\s+niet\s+bevestigd|nader\s+te\s+bepalen",
    r"vorbehaltlich|unter\s+vorbehalt",
    r"subject\s+to(?!\s+(?:\w+\s+){0,2}(?:terms|conditions|tolerances))|to\s+be\s+(?:confirmed|advised)|tbc|tba",
    # changed
    r"gewijzigd\w*|aangepast\w*",
    r"geändert\w*|geaendert\w*|angepasst\w*",
    r"changed|amended|adjusted|revised(?!\s+drawing)",
    # rounded up, a minimum
    r"minim(?:um|ale)[\s-]?(?:afname|bestel\w*|hoeveelheid|order\w*)|afgerond\s+(?:op|naar)",
    r"mindest(?:bestell)?(?:menge|abnahme)|aufgerundet",
    r"minimum\s+order\w*|rounded\s+(?:up|to)",
    # later
    r"(?:\d+|een|twee|drie|vier|enkele)\s+(?:weken|week|dagen|maanden)\s+(?:later|vertraging|uitstel)|vertraagd|uitgesteld",
    r"(?:\d+|eine|zwei|drei|vier|einige)\s+(?:wochen|woche|tage|monate)\s+(?:später|spaeter|verzögerung)|verzögert|verschoben",
    r"(?:\d+|a|one|two|three|four|few)\s+(?:weeks?|days|months)\s+(?:later|delay)|delayed|postponed",
)
_CHANGE = re.compile(r"(?i)(?<![\w-])(?:" + "|".join(_WORDS) + r")(?![\w])")
# An extra on the price is a compound as often as a word of its own: Kleine-ordertoeslag, Dieselzuschlag.
_EXTRA = re.compile(r"(?i)\w*(?:toeslag(?:en)?|zuschlag|zuschläge|zuschlaege|surcharges?)(?!\w)|(?<!\w)(?:meerprijs|aufpreis|mehrpreis)(?!\w)")
_DENIED = re.compile(r"(?i)(?<!\w)(?:geen|no|not|keine[rnm]?|kein|zonder|without|ohne)\s+(?:\w+\s+)?$")
_BASIS = re.compile(r"(?i)(?:(?:prijs|prijzen|preis\w*|price\w*)\W+(?:\w+\W+){0,3}?(?:per|je|pro)\s*(?:10|100|1\.?000)(?!\d|[.,]\d))|"
                    r"(?:(?<!\w)(?:per|je|pro)\s*(?:10|100|1\.?000)\s*(?:stuks?|st|pcs|pieces|stück|stk|meter|m|kg)(?!\w))")
# A condition of the supplier's terms about some orders, not about this one.
_GENERAL = re.compile(r"(?i)(?<!\w)(?:(?:orders?|bestellingen|bestellungen)\s+(?:onder|beneden|unter|below|under)|bij\s+(?:orders|bestellingen)|"
                      r"bei\s+bestellungen|for\s+orders)(?!\w)")
_AMOUNT = re.compile(r"(?i)(?:€|\$|£|(?<!\w)(?:eur|usd|gbp)(?!\w))\s*\d|\d[.,]\d\d(?!\d)|\d\s*%")
_NAMED = re.compile(r"(?i)(?<!\w)(?:line|item|regel|orderregel|positie|position|pos|zeile)\.?\s*(\d{1,4})(?!\w|[.,-]\d)")


def _said(pattern: re.Pattern, text: str) -> bool:
    return any(not _DENIED.search(text[:found.start()]) for found in pattern.finditer(text))


# "On request" is a change only when a price, a delivery or the availability is what one must ask for.
_ON_REQUEST = re.compile(r"(?i)(?<!\w)(?:op\s+aanvraag|auf\s+anfrage|on\s+request)(?!\w)")
_TRADE = re.compile(r"(?i)prijs|prijzen|lever|beschikbaar|voorraad|preis|liefer|verfügbar|price|deliver|availab|lead\s*time|stock")

# What is a property or a label of the article, or says only that it is there: taken out before the classes are looked for.
_PROPERTY = tuple(re.compile(r"(?i)(?<!\w)(?:" + one + r")") for one in (
    r"(?:uw|ihre?|your)\s+(?:referentie|kenmerk|reference|ref\.?|kommission|zeichen)\b[^.;!?]*",
    r"(?:(?:revised|new|gewijzigde|nieuwe|neue)\s+)?(?:tekening(?:nummer|nr)?|drawing|zeichnung(?:snummer|snr)?)\.?\s*:?\s*[\w./-]*\d[\w./-]*(?:\s+rev\.?\s*\w{1,3}\b)?",
    r"(?:hs[\s-]?code|statistieknummer|goederencode|(?:zolltarif|waren)(?:nummer|nr)|commodity\s+code|ean|gtin|(?:uw|ons|onze|your|our|ihre?|unsere?)\s+"
    r"(?:artikel|part|item)[\s-]*(?:nummer|nr|no|number|code)?|batch|charge|lot)\.?(?:nummer|nr|no)?\.?\s*:?\s*[\w./-]*\d[\w./-]*",
    r"(?:land\s+van\s+(?:oorsprong|herkomst)|herkomst(?:land)?|ursprungs?(?:land)?|country\s+of\s+origin|origin|made\s+in)\s*:?\s*(?:the\s+)?[\w-]+",
    r"(?:garantie|warranty|gew[äa]hrleistung)\b[^.;,!?]*|\d+\s*(?:maanden|jaar|jahre|monate|months?|years?)\s+(?:garantie|warranty|gew[äa]hrleistung)",
    r"(?:safety\s+)?(?:data\s*sheets?|datasheets?|datenblatt|datenbl[äa]tter|certificaa?t\w*|certificates?|\w*zeugnis\w*|handleiding\w*|documentatie|sds)\b"
    r"[^.;!?]*?(?:op\s+aanvraag|auf\s+anfrage|on\s+request)[^.;!?]*",
    r"(?:netto)?gewicht\s*:?\s*[\d.,]+\s*(?:kg|g)\b(?:\s*(?:/|per\s+|pro\s+)\s*\w+)?|weight\s*:?\s*[\d.,]+\s*(?:kg|g|lbs?)\b(?:\s*(?:/|per\s+)\s*\w+)?",
    r"(?:materiaal|material|werkstoff)\s*:?\s*[\w./-]+",
    r"(?:niet|geen|keine?|nicht|not|non)[\s-]+(?:a\s+)?(?:gevaarlijk\w*(?:\s+stof\w*)?|gef[äa]hrlich\w*|gefahr(?:gut|stoff)\w*|hazardous|dangerous\s+goods)",
    r"(?:geen|keine?n?|no|without|zonder|ohne)\s+(?:extra\s+)?(?:\w*toeslag\w*|\w*zuschl[äa]g\w*|aufpreis|meerprijs|mehrkosten|surcharges?|extra\s+(?:kosten|costs?|charge)|"
    r"deellevering\w*|teillieferung\w*|partial\s+\w+|back[\s-]?orders?|naleveringen|nalevering|nachlieferung\w*|r[üu]ckstand|vertraging|verz[öo]gerung\w*|delays?|wijziging\w*|änderung\w*|changes?)(?:\s+(?:van\s+toepassing|applies|apply))?",
    r"(?:verpakt|verpackt|packed|supplied\s+in|geleverd\s+in)\s+(?:(?:per|zu\s+je|zu|je|à|a|in\s+\w+\s+(?:of|van|à|zu)|in)\s+)?\d+(?:\s*(?:stuks?|st|stk|st[üu]ck|pcs|pieces|x)\b)?",
    r"(?:\d+\s*)?(?:doos|dozen|box(?:es)?|pak(?:ken)?|karton\w*|carton\w*|rol(?:len|ls?)?|ve|vpe|verpakking\w*|packung\w*|pack)\s*(?:van|of|[àa]|x|mit|zu|=|:)\s*\d+"
    r"(?:\s*(?:stuks?|st|stk|st[üu]ck|pcs|pieces)\b)?",
    r"(?<!niet )(?<!niet meer )(?<!nicht )(?<!nicht mehr )(?<!not )(?<!no longer )(?:(?:uit|op|ex)\s+voorraad(?:\s+leverbaar)?|voorraadartikel|(?:ab|auf|am)\s+lager(?:\s+lieferbar)?|lagerware|in\s+stock|stock\s+item|(?:ex|from)[\s-]+stock)",
    r"(?:binnen|innerhalb(?:\s+von)?|within)\s+\d+\s+(?:\w+dagen|dagen|werktage\w*|tagen?|(?:working\s+)?days)",
    # the request to look at the confirmation, printed on every one of them
    r"(?:(?:bitte\s+)?(?:(?:über)?prüfen\s+sie|kontrollieren\s+sie)|(?:gelieve\s+)?controleer|(?:please\s+)?check)\s+(?:a\.?u\.?b\.?\s+|bitte\s+)?(?:deze|dit|diese|this|the|uw|your|ihre)\s+(?:\w+\s+)?"
    r"(?:\w*bevestiging|\w*bestätigung|\w*confirmation|acknowledge?ment)(?:\s*,?\s*(?:en|und|and)\s+(?:meld|geef|melden|teilen|report|notify|inform)[^.;!?]*?(?:afwijking\w*|abweichung\w*|discrepanc\w*|"
    r"deviation\w*|differences?|verschil\w*|unterschiede?|onjuistheden|fouten|fehler|errors)(?:\s+(?:binnen|innerhalb(?:\s+von)?|within)\s+\d+\s+\w+)?)?",
    r"(?:(?:ordered|bestelde|bestellte)\s+)?(?:items|artikelen|goederen|goods|waren|artikel)\s+(?:cannot|can\s+not|kunnen\s+niet|können\s+nicht|worden\s+niet|werden\s+nicht)\s+[^.;!?]*?(?:return|retour|teruggenomen|zurück)[^.;!?]*",
    # the opening of a letter, the invoice and the packing slip, an advertisement, spare parts, the order's own number
    r"(?:hartelijk\s+dank|dank\s+(?:u|je)?|bedankt|vielen\s+dank|herzlichen\s+dank|wir\s+danken|thank\s+you|thanks)\s*[^.;!?]*?(?:order|bestelling|opdracht|auftrag|bestellung)\b(?:[^.;!?]*?"
    r"(?:als\s+volgt|hierbij|hiermee|wie\s+folgt|hiermit|as\s+follows|hereby)[^.;!?]*)?",
    r"(?:(?:wij|wir|we)\s+(?:bevestigen|bestätigen|confirm)|(?:den|die|deze|welke|which)\s+(?:wir|wij|we))\s+[^.;!?]*?(?:als\s+volgt|wie\s+folgt|as\s+follows)[^.;!?]*",
    r"(?:de\s+)?(?:pakbon|lieferschein|packing\s+(?:slip|list))\s+(?:gaat|reist|liegt|komt|wird|is|will\s+be|comes)[^,.;!?]*",
    r"(?:de\s+|die\s+|the\s+|onze\s+|unsere\s+|our\s+)?(?:factuur|facturatie|facturering|rechnung|rechnungsstellung|invoice|invoicing)\s+(?:volgt|ontvangt|wordt|komt|folgt|erhalten|kommt|wird|follows|will)[^.;!?]*",
    r"^\W*(?:nieuw|neu|new)(?:\s+(?:bij\s+ons|im\s+(?:programm|sortiment)|in\s+(?:ons\s+assortiment|our\s+range)|bei\s+uns))?\s*:[^.;!?]*",
    r"(?:ersatzteile|(?:reserve)?onderdelen|spare\s+parts)\s+[^.;!?]*?(?:jahre?|jaar|years?)[^.;!?]*",
    r"(?:uw|ihre?|your)\s+(?:purchase\s+order|inkooporder|bestelling|bestellung|order|po)(?:\s*-?\s*(?:nummer|number|nr|no))?\.?\s*:?\s*#?\d{4,}(?!\w)",
    r"^\W*(?:\d+\.\s*)?(?:artikel|article|item)(?:\s*-?\s*(?:nummer|nr|no|code))?\.?\s*:?\s*[\w./-]*\d[\w./-]*\s*(?:\([^)]*\))?\s*$",
    # a minimum that does not apply here
    r"(?:minimale?\s+(?:order|bestel)\w*|minimum\s+order\s*\w*|mindest(?:bestell|auftrags)?\w*)[^.;!?]*?\(?(?:niet\s+van\s+toepassing|nicht\s+(?:relevant|zutreffend|anwendbar)|"
    r"not\s+applicable|does\s+not\s+apply|n\.?v\.?t)[^.;!?]*",
    r"(?:samen\s+met\s+(?:de\s+|uw\s+)?(?:andere|overige)|zusammen\s+mit\s+den\s+(?:anderen|übrigen)|together\s+with\s+the\s+other)\s+(?:regels|artikelen|posities|goederen|positionen|artikeln|lines|items)",
    r"(?:niet\s+retourneerbaar|nicht\s+r(?:ü|ue)ckgabef(?:ä|ae)hig|non?[\s-]?returnable|not\s+returnable)",
))
_PIECE_WORD = r"(?:stuks?|st|stk|st[üu]ck|pcs|pieces)"
_CLASSES = tuple(re.compile(r"(?i)(?<![\w-])(?:" + one + r")(?!\w)") for one in (
    # a denial
    r"niet|geen|nooit|niets|nicht|nie|kein\w*|not|never|no(?!\s*[.:]?\s*\d)|none|cannot|unable|un-?available|\w+n't|onmogelijk|unmöglich",
    # stock and the life of the article
    r"voorraad\w*|voorradig\w*|vorr[äa]tig\w*|(?:op|auf|ab|im)\s+lager|lagerbestand|stock\w*|uitverkocht|sold\s+out|uit\s+(?:de\s+)?productie|uitlopend|"
    r"abgek[üu]ndigt|ausgelaufen\w*|auslauf\w*|discontinued|obsolete|end[\s-]of[\s-]life|eol|phased\s+out|back[\s-]?order\w*",
    # another article
    r"vervang(?!\w*(?:\s+\w+)?\s+voor(?!\w))\w*|alternatie\w*|alternative\w*|ersetz\w*|ersatz(?!\w*(?:\s+\w+)?\s+(?:für|fuer)(?!\w))\w*|"
    r"replac(?!\w*(?:\s+\w+)?\s+for(?!\w))\w*|successor|opvolg\w*|supersed\w*|substitut\w*|nachfolg\w*|andere[nrs]?|anders|another|different|differs|"
    r"abweich\w*|weich\w*(?=[^.;!?]*\sab(?!\w))|afwijk\w*|wijk\w*(?=[^.;!?]*\saf(?!\w))|in\s+plaats\s+van|i\.p\.v\.",
    # a change or a delay
    r"gewijzigd\w*|wijzig\w*|aangepast\w*|aanpass\w*|verschoven|verschuif\w*|schuift?|schuiven|uitgesteld|uitstel|vertraag\w*|vertraging|later|laat|nalever\w*|nageleverd|volgt|"
    r"volgen|ge[äa]ndert\w*|\w*[äa]nderung\w*|verschieb\w*|verschoben|verz[öo]ger\w*|sp[äa]ter|folgt|folgen|nachliefer\w*|changed?|changes|postpone\w*|delay\w*|"
    r"late|follows?|partial\w*|(?:in\s+)?(?:delen|parts|teilen)|restant|balance|remain\w*|restmenge|teil\w*lieferung\w*|teilweise|gedeeltelijk|reduced|"
    r"reduc\w*|verminderd|verlaagd|reduziert|gek[üu]rzt|opgelopen|(?:an)?gestiegen|gestegen|langere?|l[äa]ngere?|longer|pas\s+(?:in|op|begin|eind|half|vanaf|na)|erst\s+(?:im|in|ab|anfang|ende|mitte)|until|now",
    # a price that is not the printed one
    r"\w*toeslag\w*|\w*zuschlag\w*|\w*zuschl[äa]ge|surcharge\w*|meerprijs|aufpreis|mehrpreis|\w*verhog\w*|verhoogd|\w*erh[öo]h\w*|increas\w*|"
    r"(?:nieuwe?|new|neuer?|neuen)\s+(?:prijs|price|preis\w*)|\w*kosten|costs?|fee",
    # an end
    r"geannuleerd|annuler\w*|annulier\w*|vervalt|vervallen|storniert|stornier\w*|entf[äa]ll\w*|cancel\w*|geschrapt|gestrichen|removed|withdrawn|ge[ei]indigd",
    # another place than the buyer's door
    r"afhalen|ophalen|afgehaald|opgehaald|abhol\w*|abzuholen|collect(?:ion|ed)?|pick[\s-]?up|picked\s+up|depot",
    # goods held for someone else, a rule that is applied to this order
    r"(?:gereserveerd|reserviert|reserved|bestimmt|bestemd|intended)\s+(?:voor|für|for)(?!\s+(?:u|uw|jou|jullie|je|sie|ihre\w*|you|your)(?!\w))|aan\s+de\s+beurt|(?:is\s+van\s+toepassing\s+op|geldt\s+voor|gilt\s+für|"
    r"applies\s+to)\s+(?:uw|deze|ihre[nr]?|diesen?|your|this)\s+(?:order|bestelling|auftrag|bestellung)",
    # an open matter, or a delivery that waits for something
    r"wacht\w*(?:\s+nog)?\s+op|wart\w*(?:\s+noch)?\s+auf|wait\w*\s+for|await\w*|akkoord|goedkeuring|freigabe|genehmigung|approval|pas\s+als|erst\s+(?:nach|wenn|n[äa]chste\w*)|only\s+after|"
    r"(?:required|needed|nodig|vereist|erforderlich|benötigt)\s+(?:before|voordat|bevor|alvorens)|zodra|sobald|as\s+soon\s+as|once\s+(?:you|we|the)\w*|vorkasse|vorauskasse|vooruitbetaling|vooraf\s+(?:te\s+)?(?:betal\w*|voldoen|voldaan)|pre-?pay\w*|in\s+advance|kredietlimiet|kreditlimit\w*|credit\s+limit|"
    r"unverbindlich\w*|vrijblijvend\w*|(?:not|non)[\s-]binding|niet\s+bindend|indicatief|indicative|fehl(?:t|en|ende[nrs]?)|ontbre\w*|missing|"
    r"nader|onder\s+voorbehoud|voorbehoud\w*|vorbehalt\w*|subject\s+to|tbc|tba|n\.?t\.?b|to\s+be\s+(?:confirmed|advised|determined|agreed)|"
    r"nog\s+te\s+\w+|noch\s+zu\s+\w+|offen|pending",
))
_LIMIT = re.compile(r"(?i)(?<!\w)(?:slechts|maar|alleen|enkel|nur|lediglich|only|just|maximaal|max\.|uitsluitend|ausschlie(?:ß|ss)lich|exclusively|beperkt|begrensd|begrenzt|limited|at\s+most|hoogstens|h[öo]chstens|maximal)(?!\w)")
_HARMLESS_OPEN = re.compile(r"(?i)(?:tolerances|toleranzen|toleranties|druk-?\s*en\s*zetfouten|zetfouten|irrt[üu]mer|errors\s+and\s+omissions)")
_MONEY = re.compile(r"(?i)(?:€|\$|£|(?<!\w)(?:eur|usd|gbp|chf)(?!\w))\s*(\d[\d.,]*)|(?<![\w.,/-])(\d{1,3}(?:[.,']\d{3})+(?:[.,]\d{1,4})?|\d{1,4}(?:[.,]\d{1,4})?)\s*(?:€|\$|£|(?:eur|usd|gbp|chf)(?!\w))|"
                    r"(?<![\w.,/-])(\d+(?:[.,]\d{3})*[.,]\d\d)(?![\d/-])(?![.,]\d)(?!\s*(?:mm|cm|m|kg|g|l|ml|inch|bar|v|a|w|\")(?!\w))")
_PERCENTAGE = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")
_TAX_BEFORE = re.compile(r"(?i)(?:btw|vat|mwst\.?|ust\.?|tax)\W*$")
_PIECES_SAID = re.compile(r"(?i)(?<![\w.,-])(\d+(?:[.,]\d+)?)\s*" + _PIECE_WORD + r"(?!\w)")
_WEEK = re.compile(r"(?i)(?<!\w)(?:week|wk|kw|cw|weken|woche)\.?\s*-?\s*(\d{1,2})(?!\w|[.,]\d)|(\d{1,2})\.?\s*(?:kw|woche)(?!\w)")
_DURATION = re.compile(r"(?i)(?<!\w)(?:\d+|een|twee|drie|vier|vijf|zes|zeven|acht|negen|tien|twaalf|enkele|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|zwölf|einige|one|two|three|four|five|six|"
                       r"seven|eight|nine|ten|twelve|few|several)\s+(?:weken|week|(?:werk)?dagen|maanden|wochen|woche|(?:werk|arbeits)?tage[n]?|monate[n]?|weeks?|(?:(?:working|business)\s+)?days|months?)(?!\w)")
_DAY = re.compile(r"(?i)(?<![\w.,-])\d{1,2}[-./]\d{1,2}[-./](?:\d{4}|\d\d)(?![\w-])|(?<![\w.,-])\d{4}-\d\d-\d\d(?![\w-])|"
                  r"(?<![\w.,])\d{1,2}\.?[\s-](?:jan|feb|maart|mär|mar|apr|mei|mai|may|jun|jul|aug|sep|okt|oct|nov|dec|dez)\w*(?:[\s-](?:\d{4}|\d\d))?(?!\w)")
_MONTH = re.compile(r"(?i)(?<!\w)(?:januari|februari|maart|april|mei|juni|juli|augustus|september|oktober|november|december|januar|februar|märz|dezember|"
                    r"january|february|march|june|july|august|october)(?!\w)")


def _number(text: str, comma: bool | None):
    found = normalize_number(text.strip(".,"), comma)
    try:
        return Decimal(found) if found is not None else None
    except InvalidOperation:
        return None


def cleaned(text: str) -> str:
    """The words of a sentence without the properties and labels of the article and the plain statements that it is there."""
    for one in _PROPERTY:
        text = one.sub(" ", text)
    return text


class Known(NamedTuple):
    """The values that a line, or all lines, already have: a sentence that only repeats one of them says nothing new."""
    numbers: frozenset = frozenset()
    quantities: frozenset = frozenset()
    dates: frozenset = frozenset()                # as the aid writes a date, "2026-11-20", or a week, "2026-W47"
    comma: bool | None = None
    read_date: Callable[[str], str | None] = lambda text: None


# Closed for some days, and a rule about small orders that the sentence itself applies to this order.
_CLOSED = re.compile(r"(?i)(?<!\w)(?:gesloten|dicht|geschlossen|betriebsferien|betriebsurlaub|closed|closure|bedrijfssluiting|bouwvak|(?:kerst|zomer)vakantie)(?!\w)")
_CLOSED_DAY = re.compile(_DAY.pattern[4:] + r"|(?<![\w.,-])\d{1,2}\.\d{1,2}\.(?!\d)", re.IGNORECASE)
_APPLIED = re.compile(r"(?i)(?:van\s+toepassing\s+op|geldt\s+(?:ook\s+)?voor|gilt\s+(?:auch\s+)?für|applies\s+to)\s+(?:uw|deze|ihre[nr]?|diesen?|your|this)\s+(?:order|bestelling|auftrag|bestellung)")


def _later(day: str | None, known: Known) -> str | None:
    """A day without a year ("2 januari"), read as the first one after the days of the line when it would lie more than half a year before them."""
    if day is None or "-W" in day or not known.dates or "-W" in max(known.dates):
        return day
    try:
        read, last = date.fromisoformat(day[:10]), date.fromisoformat(max(known.dates)[:10])
        return read.replace(year=read.year + 1).isoformat() if (last - read).days > 183 else day
    except ValueError:
        return day


def _new_value(text: str, known: Known) -> bool:
    """Whether the words hold an amount, a percentage, a date, a week or a number of pieces that is none of the known values."""
    weeks = {int(one.split("-W")[1]) for one in known.dates if "-W" in one}
    weeks |= {date.fromisoformat(one[:10]).isocalendar()[1] for one in known.dates if "-W" not in one and len(one) >= 10}
    months = {int(one[5:7]) for one in known.dates if "-W" not in one and len(one) >= 10}
    for found in _DAY.finditer(text):
        if known.read_date(found.group()) not in known.dates:
            return True
    text = _DAY.sub(" ", text)
    if any(int(found[1] or found[2]) not in weeks for found in _WEEK.finditer(text)) or _DURATION.search(text):
        return True
    for found in _MONTH.finditer(text):
        if _MONTHS.get(found.group().lower()) not in months:
            return True
    for found in _MONEY.finditer(text):
        if (value := _number(found[1] or found[2] or found[3], known.comma)) is not None and value not in known.numbers:
            return True
    for found in _PERCENTAGE.finditer(text):
        if not _TAX_BEFORE.search(text[:found.start()]) and _number(found[1], known.comma) not in known.numbers:
            return True
    return any(_number(found[1], known.comma) not in known.quantities for found in _PIECES_SAID.finditer(text))


def unsure(text: str, known: Known) -> bool:
    """Whether the words hold one of the classes, so that the aid cannot say that they change nothing (see the module docstring)."""
    if _GENERAL.search(text) and not _APPLIED.search(text):
        return False
    left = cleaned(text)
    if _CLOSED.search(left) and (days := [known.read_date(found.group().strip()) for found in _CLOSED_DAY.finditer(left)]) and known.dates and all(
            day is not None and "-W" not in day and day[:10] > max(known.dates)[:10] for day in [_later(one, known) for one in days]):
        left = _DURATION.sub(" ", _CLOSED_DAY.sub(" ", _CLOSED.sub(" ", left)))              # closed after the line is due: "Onze werkplaats is tussen 24 december en 2 januari gesloten"
    if _HARMLESS_OPEN.search(left):
        left = re.sub(r"(?i)subject\s+to|onder\s+voorbehoud|voorbehoud\w*|vorbehalt\w*", " ", left)
    if not _TRADE.search(left):
        left = _ON_REQUEST.sub(" ", left)
    elif _ON_REQUEST.search(left):
        return True
    if any(one.search(left) for one in _CLASSES):
        return True
    if _LIMIT.search(left) is not None and (re.search(r"\d", text) or _TRADE.search(text[_LIMIT.search(text).start():])):
        return True
    return _new_value(left, known)


def judge(text: str, known: Known, names_per: bool = False) -> str | None:
    """"says" when the words say that a line is not as ordered, "unsure" when the aid cannot judge them, else None."""
    if changes_the_line(cleaned(text), names_per):
        return "says"
    return "unsure" if unsure(_BASIS.sub(" ", text) if names_per else text, known) else None


# What a sentence elsewhere on the page is about, and the words that make it a term: what may happen, not what does.
_ORDER = re.compile(r"(?i)(?<!\w)(?:deze|dit|uw|de|onze|this|your|the|our|dieser|diese|diesen|diesem|ihre?[mnrs]?|der|die|den)\s+(?:(?:gehele|hele|gesamte[rn]?|whole|complete|entire)\s+)?"
                    r"(?:order|bestelling|opdracht|inkooporder|auftrag\w*|bestellung|purchase\s+order)(?!\w)|(?<!\w)(?:order|bestelling|auftrag|bestellung)\s+(?:is|wordt|wird|ist|has|was)(?!\w)|"
                    r"(?<!\w)(?:(?:ship(?:ping|ment)?|delivery|dispatch)\s+dates?|(?:lever|verzend|aflever)(?:datum|data|tijd(?:en)?)|(?:liefer|versand)(?:termin\w*|datum|daten))\s+(?:is|are|zijn|ist|sind)(?!\w)")
_ALL = re.compile(r"(?i)(?<!\w)(?:alle[nr]?|al\s+(?:de|uw|onze)|all|sämtliche|de\s+hele|the\s+whole|(?:onder|boven|na)staande|(?:de\s+)?(?:genoemde|volgende)|(?:nach|unten|oben)stehende[nr]?|"
                  r"obige[nr]?|folgende[nr]?|the\s+(?:following|above|below)|these|diese)\s+(?:\w+\s+){0,2}?(?:artikel(?:en)?|regels|posities|posten|positionen|items|lines|positions|goederen|waren|goods|"
                  r"leverdata|levertijden|prijzen|liefertermine|lieferungen|preise|delivery\s+dates|prices|leveringen|deliveries|shipments)(?!\w)")
_TERM = re.compile(r"(?i)(?<!\w)(?:(?:kan|kunnen|kann|können|koennen|can|could)(?!\s+(?:\w+[\s,]+){0,6}?(?:niet|geen|nicht|kein\w*|not|no)\b)|mogelijk|eventueel|mocht|indien|wanneer|als\s+(?:u|de|het|een)|falls|wenn|sofern|"
                   r"may(?!\s+\d)|might|if|in\s+case|should|zou(?:den)?|schriftelijk|schriftlich|in\s+writing|algemene\s+voorwaarden|general\s+(?:terms|conditions)|agb|eigendomsvoorbehoud|eigentumsvorbehalt|"
                   r"retention\s+of\s+title|skonto|betaling|payment|zahlung\w*|accijns|indicatief|indicative|unverbindlich\w*|vrijblijvend|bindend|binding)(?!\w)")


def about_the_order(text: str) -> bool:
    """Whether a sentence says it is about the order or about all its lines."""
    return _ORDER.search(text) is not None or _ALL.search(text) is not None


def a_term(text: str) -> bool:
    return _TERM.search(text) is not None


def changes_the_line(text: str, names_per: bool = False) -> bool:
    """Whether the words say that a line is not as ordered; `names_per` when the answer names the number of units its price is for."""
    if _GENERAL.search(text):
        return False
    if _ON_REQUEST.search(text) and _TRADE.search(text):
        return True
    return _said(_CHANGE, text) or _said(_EXTRA, text) or not names_per and _BASIS.search(text) is not None


# A line of the foot that is a charge and its amount: "Verzendkosten € 14,95". The answer leaves it out, or it would be a line of its own.
_CHARGE = re.compile(r"(?i)^\W*(?:\w+\s+){0,2}?(?:(?:verzend|vracht|transport|porto|versand|fracht|verpackungs|verpakkings|administratie|order|bezorg|liefer|handlings?|expres?s?|bearbeitungs)\s*-?\s*"
                     r"(?:kosten|geb[üu]hr\w*|spesen)|freight|shipping|carriage|delivery\s+(?:charge|costs?)|handling(?:\s+(?:fee|charge))?|packing\s+(?:charge|costs?)|porto|fracht)(?:\s+\w+)?\s*:?\s*"
                     r"(?:€|\$|£|EUR|USD|GBP|CHF)?\s*(\d[\d.,']*)\s*(?:€|\$|£|EUR|USD|GBP|CHF)?\W*$")


# "Freight: EUR 35.00 will be added to the invoice for this shipment."
_CHARGE_ADDED = re.compile(r"(?i)(?<!\w)(?:\w*kosten|freight|shipping|carriage|handling|porto|fracht|\w*(?:toeslag|zuschlag|surcharge))\b[^.;!?\d]*?(\d[\d.,']*\d|\d)(?=[^;!?]*?(?<!\w)(?:added\s+to|(?:is|are|will\s+be|be)\s+"
                           r"(?:charged|invoiced)|in\s+rekening\s+(?:gebracht|brengen)|(?:worden|wordt)\s+(?:\w+\s+)?(?:berekend|doorberekend|gefactureerd)|in\s+rechnung\s+(?:gestellt|stellen)|berechnet|erhoben)(?!\w))")


def a_charge(text: str) -> bool:
    """Whether the words are nothing but a charge with an amount that is not nought, or say that such a charge is added."""
    found = _CHARGE.match(text) or _CHARGE_ADDED.search(text)
    return found is not None and bool(set(found[1]) - set("0.,'"))


def extra_with_amount(text: str) -> bool:
    """Whether the words put an amount or a percentage on top of the price."""
    return (not _GENERAL.search(text) and _said(_EXTRA, text) and _AMOUNT.search(text) is not None
            and any(set(found) - set("0.,") for found in re.findall(r"\d[\d.,]*", text)))


def quoted(text: str, names_per: bool = False) -> str:
    """The sentences of a line of print that say the change, else the whole line."""
    parts = [one for one in sentences(text) if changes_the_line(one, names_per)]
    return " ".join(parts) if parts else text


def sentences(text: str) -> list[str]:
    """The sentences of a line of print; a full stop behind a short word ("max.", "rev.") ends none."""
    return [one for one in re.split(r"(?<=[.!?])(?<!rev\.)(?<!max\.)(?<!ca\.)(?<!nr\.)(?<!no\.)\s+(?=[^\Wa-z\d_]|\d)", text) if one]


def named_lines(text: str) -> list[str]:
    """The numbers of the lines that a sentence names ("item 2", "regel 3")."""
    return [found[1] for found in _NAMED.finditer(text)]
