"""The page's texts of the set-up work of 22 December 2026 (the section "Extra functies", who helps, the help file, a settings file with a
slip, the block "Klaar voor gebruik?" and the self-test), in Dutch and in English with the same keys. aid/review/i18n.py merges them
into STRINGS; they stand here so that the work of the other builders in i18n.py does not meet them. No other module imports this one."""

TEXTS: dict[str, dict[str, str]] = {"nl": {}, "en": {}}


def add(key: str, nl: str, en: str) -> None:
    """Add one text in both languages."""
    TEXTS["nl"][key], TEXTS["en"][key] = nl, en


add("help_chip", "Hulp: {contact}", "Help: {contact}")
add("help_chip_word", "Hulp", "Help")
add("help_chip_where", "Hulpbestand maken: Instellingen, Stand van de assistent", "Make a help file: Settings, The assistant's state")


# --- the section "Extra functies" (aid/review/extras.py) ---

add("settings_section:extras", "Extra functies", "Extra functions")
add("rail_state:extras_on", "{n} aan", "{n} on")
add("rail_state:extras_off", "Alles uit", "All off")
add("extra_intro",
    "Deze functies staan standaard uit, behalve Gescande documenten lezen. Zet er een aan als u wilt dat de assistent meer zelf doet. Een vinkje werkt vanaf de volgende ronde "
    "en u kunt het altijd weer uitzetten.",
    "These functions are off by default, except Read scanned documents. Tick one when you want the assistant to do more by itself. A tick works from the next pass and "
    "you can always untick it.")
add("extra_needs", "Nodig:", "Needed:")
add("extra_saved", "Opgeslagen. De assistent gebruikt dit vanaf de volgende ronde, binnen een minuut.",
    "Saved. The assistant uses this from the next pass, within a minute.")
add("extra_refused_unreadable", "Niet opgeslagen: het instellingenbestand kan nu niet worden gelezen.",
    "Not saved: the settings file cannot be read now.")
add("extra_refused_number", "Vul een heel getal in van 1 tot 4.", "Enter a whole number from 1 to 4.")
add("extra_refused_amount", "Vul een bedrag in van 0 of meer, bijvoorbeeld 50 of 50,00.", "Enter an amount of 0 or more, for example 50 or 50.00.")
add("extra_refused_decimals", "Hoogstens twee decimalen: schrijf duizend als 1000, zonder punt of komma.",
    "At most two decimals: write a thousand as 1000, without a point or a comma.")
add("extra_not_saved", "Niet opgeslagen: {fields} is niet geldig.", "Not saved: {fields} is not valid.")
add("extra_words_label", "Woorden die zo'n regel herkennen (één per regel)", "Words that make such a line (one per line)")
add("extra_max_label", "Hoogste bedrag dat de assistent zonder vraag overneemt (leeg: geen grens)",
    "Highest amount the assistant takes over without asking (empty: no limit)")
add("extra_days_info", "Eén dag of periode per regel, bijvoorbeeld 25-12-2026 of 28-12-2026 t/m 01-01-2027.",
    "One day or period per line, for example 25-12-2026 or 28-12-2026 to 01-01-2027.")
add("extra_holidays_button", "Voeg de Nederlandse feestdagen toe", "Add the Dutch public holidays")
add("extra_holidays_added", "De feestdagen van dit jaar en het volgende zijn toegevoegd en opgeslagen. Controleer de lijst.",
    "The public holidays of this year and the next are added and saved. Check the list.")
add("extra_holidays_note", "Goede Vrijdag en Bevrijdingsdag staan er niet bij: de meeste bedrijven werken dan. Voeg ze zelf toe als u dan dicht bent.",
    "Good Friday and Liberation Day are not added: most companies work then. Add them yourself if you are closed.")
for _group, _nl, _en in (("read", "Documenten lezen", "Reading documents"), ("compare", "Vergelijken", "Comparing"),
                         ("decide", "Beslissen", "Deciding"), ("messages", "Berichten", "Messages"),
                         ("exact", "In Exact invoeren", "Entering in Exact"), ("warn", "Waarschuwen", "Warning")):
    add(f"extra_group:{_group}", _nl, _en)


def _row(setting: str, nl: tuple, en: tuple) -> None:
    """The label, the one sentence and the help of a row, in both languages."""
    for part, nl_text, en_text in zip(("label", "sentence", "help"), nl, en):
        add(f"extra:{setting}:{part}", nl_text, en_text)


def _need(setting: str, state: str, nl: str, en: str) -> None:
    add(f"extra_need:{setting}:{state}", nl, en)


_row("scan_reading",
     ("Gescande documenten lezen", "Een scan of foto van een orderbevestiging of een prijslijst leest de assistent zelf, in plaats van hem aan u te geven.",
      "Met tekstherkenning op deze pc leest de assistent een scan zoals een gewoon document. Een waarde die hij niet op de pagina "
      "terugvindt, legt hij aan u voor. Een pagina duurt tot een halve minuut en een scan van twintig pagina's enkele minuten. Het geldt voor "
      "scans die daarna binnenkomen."),
     ("Read scanned documents", "The assistant reads a scan or photo of a confirmation or a price list itself, instead of leaving it to you.",
      "With text recognition on this PC the assistant reads a scan like an ordinary document. A value it cannot find on the page goes to "
      "you. A page takes up to half a minute and a scan of twenty pages a few minutes. It applies to scans that come in afterwards."))
_need("scan_reading", "ok", "tekstherkenning op deze pc, gevonden", "text recognition on this PC, found")
_need("scan_reading", "missing", "tekstherkenning op deze pc, niet gevonden", "text recognition on this PC, not found")
add("extra_refuse:scan_reading", "Tekstherkenning ontbreekt op deze pc. De assistent moet opnieuw worden geïnstalleerd: vraag dat aan uw beheerder.",
    "Text recognition is missing on this PC. The assistant has to be reinstalled: ask your administrator.")

_row("body_as_confirmation",
     ("E-mail zonder bijlage lezen",
      "Een e-mail zonder bijlage geldt als orderbevestiging als de tekst een bekende inkooporder noemt en een artikelcode van die order.",
      "Zonder dit vinkje slaat de assistent een e-mail zonder bijlage over. Met het vinkje maakt hij van de tekst een document en opent hij "
      "een zaak, alleen als de tekst één bekende order noemt met een artikelcode van die order."),
     ("Read e-mails without attachment",
      "An e-mail without attachment counts as a confirmation when its text names a known purchase order and an item code of that order.",
      "Without this tick the assistant skips an e-mail without attachment. With it, the assistant makes a document of the text and opens a "
      "case, only when the text names one known order with an item code of that order."))
_need("body_as_confirmation", "ok", "een postvak dat de assistent leest, map gekozen", "a mailbox the assistant reads, folder chosen")
_need("body_as_confirmation", "partly", "een postvak dat de assistent leest: nog niet gekozen, zie Postvak en AI",
      "a mailbox the assistant reads: not chosen yet, see Mailbox and AI")

_row("reread_missing_lines",
     ("Ontbrekende regels opnieuw opvragen",
      "Mist de AI regels die wel op het document staan, dan vraagt de assistent nog een keer precies om die regels.",
      "Staan er regels op het document die de AI niet heeft gelezen, dan vraagt de assistent daar één keer om, met de artikelcodes erbij. "
      "Wat de AI teruggeeft, wordt net zo gecontroleerd als de rest. Het kost één extra vraag aan de AI-dienst voor zo'n document."),
     ("Ask again for missing lines", "When the AI misses lines that are on the document, the assistant asks once more for exactly those lines.",
      "When lines on the document were not read, the assistant asks the AI once for them, with their item codes. What it returns is "
      "checked like the rest. It costs one extra request to the AI service for such a document."))
_need("reread_missing_lines", "ok", "Copilot als lezer, ingesteld", "Copilot as the reader, set")
_need("reread_missing_lines", "partly", "Copilot als lezer: nu is dat niet gekozen, zie Postvak en AI",
      "Copilot as the reader: it is not chosen now, see Mailbox and AI")

_row("templates_after_service_failure",
     ("Bekende indelingen als de AI uitvalt",
      "Kan de AI-dienst een pdf niet lezen, dan probeert de assistent eerst de bekende indelingen voordat de zaak mislukt.",
      "Een pdf met tekst die de AI-dienst niet kan lezen, gaat eerst langs de indelingen die de assistent kent. Past er een en leest die "
      "alles, dan gaat de zaak gewoon verder. Voor een eigen leverancier moet er eerst een indeling worden gemaakt."),
     ("Known layouts when the AI fails", "When the AI service cannot read a PDF, the assistant tries the known layouts before the case fails.",
      "A PDF with text that the AI service cannot read first goes past the layouts the assistant knows. If one fits and reads everything, "
      "the case simply goes on. For your own supplier a layout has to be made first."))
_need("templates_after_service_failure", "ok", "een AI-lezer; er zijn nu {n} voorbeeldindelingen, voor uw eigen leverancier moet er een worden gemaakt",
      "an AI reader; there are {n} example layouts now, one has to be made for your own supplier")
_need("templates_after_service_failure", "partly", "een AI-lezer: nu leest de assistent zonder AI; er zijn {n} voorbeeldindelingen",
      "an AI reader: the assistant reads without AI now; there are {n} example layouts")

_row("several_orders_to_buyer",
     ("Een document met meer dan één order aan u voorleggen",
      "Noemt een bevestiging meer dan één bekende order, dan beslist de assistent niet zelf maar legt hij de zaak aan u voor.",
      "De assistent zoekt in de hele tekst naar andere ordernummers. Staat er een bekende order bij met een artikelcode van die order, "
      "dan komt de hele zaak bij u, met de nummers erbij. Een oud ordernummer zonder artikelcode telt niet."),
     ("Put a document with more than one order to you",
      "When a confirmation names more than one known order, the assistant does not decide by itself but puts the case to you.",
      "The assistant searches the whole text for other order numbers. If a known order stands there with an item code of that order, the "
      "whole case comes to you, with the numbers. An old order number without an item code does not count."))
_need("several_orders_to_buyer", "none", "niets extra", "nothing extra")

_row("stuck_files_to_review",
     ("Vastgelopen bestanden aan u geven",
      "Een bestand dat drie rondes achter elkaar niet te lezen is, komt onder Zelf bekijken te staan in plaats van 30 dagen te blijven liggen.",
      "Zonder dit vinkje blijft zo'n bestand liggen en gaat het na 30 dagen opzij, zonder dat u het ziet. Met het vinkje staat het onder "
      "Zelf bekijken, één keer."),
     ("Give stuck files to you",
      "A file that cannot be read three passes in a row is listed under Look yourself instead of lying there for 30 days.",
      "Without this tick such a file stays where it is and is set aside after 30 days without you seeing it. With the tick it is listed "
      "under Look yourself, once."))
_need("stuck_files_to_review", "none", "niets extra", "nothing extra")

_row("parallel_readings",
     ("Aantal documenten dat de assistent tegelijk leest",
      "Bij 1 leest de assistent de documenten één voor één. Bij 2 tot 4 gaat het sneller als er veel binnenkomen.",
      "Met een getal boven 1 begint de assistent met het lezen van meer documenten tegelijk. Wat hij daarna schrijft, verstuurt en beslist, "
      "gaat net als anders in dezelfde volgorde. Een AI-dienst die weigert, brengt hem terug naar één voor één."),
     ("Number of documents the assistant reads at the same time",
      "At 1 the assistant reads documents one by one. At 2 to 4 it goes faster when many come in.",
      "With a number above 1 the assistant starts reading several documents at once. What it then writes, sends and decides goes in the "
      "same order as before. An AI service that refuses brings it back to one by one."))
_need("parallel_readings", "ok", "een AI-lezer, ingesteld", "an AI reader, set")
_need("parallel_readings", "partly", "een AI-lezer: nu leest de assistent zonder AI, dan verandert dit niets",
      "an AI reader: the assistant reads without AI now, so this changes nothing")

_row("pack_size_conversion",
     ("Verpakkingen omrekenen",
      "Staat op de bevestiging 1 doos = 25 stuks, dan rekent de assistent om naar de eenheid van de inkooporder; klopt de omrekening niet "
      "precies, dan komt de regel naar u.",
      "Alleen als het document de inhoud van de verpakking zelf afdrukt en de omrekening precies uitkomt, vergelijkt de assistent in de "
      "eenheid van de order. Is er twijfel, dan beslist u."),
     ("Convert pack sizes",
      "When the confirmation says 1 box = 25 pieces, the assistant converts to the order's unit; if the conversion is not exact the line "
      "comes to you.",
      "Only when the document prints the pack contents itself and the conversion comes out exactly does the assistant compare in the "
      "order's unit. When in doubt, you decide."))
_need("pack_size_conversion", "none", "niets extra", "nothing extra")

_row("combined_lines",
     ("Samengevoegde regels splitsen",
      "Bevestigt de leverancier twee orderregels van hetzelfde artikel op een regel, dan vergelijkt de assistent ze apart met elke orderregel.",
      "Dit gebeurt alleen als artikel, eenheid en prijs van die orderregels gelijk zijn en het artikel nergens anders op het document staat. "
      "Een verschil telt dan voor die ene orderregel."),
     ("Split combined lines",
      "When a supplier confirms two order lines of the same article on one line, the assistant compares them separately with each order line.",
      "This happens only when the article, the unit and the price of those order lines are the same and the article stands nowhere else on "
      "the document. A difference then counts for that one order line."))
_need("combined_lines", "none", "niets extra", "nothing extra")

_row("proven_by_amounts",
     ("Totaalbedragen narekenen",
      "Een regel met alleen een totaalbedrag, of transportkosten zonder aantal, wordt vergeleken als het bedrag precies klopt met de order.",
      "De assistent neemt nooit een prijs uit een totaal dat niet exact aantal keer prijs is, en nooit een prijs die afwijkt van de order. "
      "Zonder dit vinkje komen zulke regels naar u."),
     ("Check line totals",
      "A line that prints only a total, or a transport charge without a quantity, is compared when the amount matches the order exactly.",
      "The assistant never takes a price from a total that is not exactly quantity times price, and never a price that differs from the "
      "order. Without this tick such lines come to you."))
_need("proven_by_amounts", "none", "niets extra", "nothing extra")

_row("standard_charges",
     ("Vracht- en verpakkingskosten zonder vraag overnemen",
      "Een regel met alleen vracht of verpakking die niet op de order staat, neemt de assistent over in plaats van de leverancier te vragen.",
      "Het moet een regel zijn met alleen woorden van de lijst, zonder aantal of met aantal 1, met één duidelijk bedrag. "
      "Is er twijfel, dan gaat het zoals nu. U kunt de lijst met woorden en een hoogste bedrag hieronder aanpassen."),
     ("Take over freight and packing costs without asking",
      "A line with only freight or packing that is not on the order is taken over by the assistant instead of asking the supplier.",
      "It must be a line with only words of the list, with no quantity or quantity 1, and one clear amount. When in doubt it goes as it "
      "does now. You can change the list of words and a highest amount below."))
_need("standard_charges", "none", "niets extra", "nothing extra")

_row("linked_confirmations",
     ("Een nieuwere bevestiging bij dezelfde order volgen",
      "Komt er een nieuwe bevestiging bij dezelfde order, ook als antwoord op een vraag, dan telt de nieuwste en vraagt de assistent niets dubbel.",
      "De assistent leest ook de documenten in een antwoord van de leverancier. Een nieuwere bevestiging die alle regels van de oudere heeft "
      "en heel is gelezen, vervangt de oudere zaak. Dezelfde vraag gaat niet twee keer weg."),
     ("Follow a newer confirmation of the same order",
      "When a new confirmation of the same order comes in, also as a reply to a question, the newest counts and the assistant asks nothing twice.",
      "The assistant also reads the documents in a supplier's reply. A newer confirmation that holds every line of the older one and was "
      "read whole replaces the older case. The same question does not go twice."))
_need("linked_confirmations", "ok", "een postvak dat de assistent leest, map gekozen", "a mailbox the assistant reads, folder chosen")
_need("linked_confirmations", "partly", "een postvak dat de assistent leest: nog niet gekozen, zie Postvak en AI",
      "a mailbox the assistant reads: not chosen yet, see Mailbox and AI")

_row("review_shortcuts",
     ("Sneller beslissen: één keuze voor alle punten, sneltoetsen, en de volgende zaak vanzelf openen",
      "Boven de punten van een zaak staat een keuze voor allemaal tegelijk, de toetsen 1 tot 4 werken, en na het afsluiten opent de volgende zaak.",
      "De toetsen werken alleen als er geen tekstveld actief is, en de cijfers staan klein op de knoppen. De toetsen zijn nooit de enige "
      "manier: elke knop blijft er."),
     ("Decide faster: one choice for all points, shortcut keys, and the next case opens by itself",
      "Above the points of a case there is one choice for all of them, the keys 1 to 4 work, and after closing the next case opens.",
      "The keys work only when no text field is active, and the digits show small on the buttons. The keys are never the only way: every "
      "button stays."))
_need("review_shortcuts", "none", "niets extra", "nothing extra")

_row("safety_mode",
     ("Veilige stand: sluit een zaak alleen als elke waarde op de bevestiging is teruggevonden",
      "De assistent sluit een zaak alleen zelf af als hij elke waarde op de bevestiging terugvindt; anders komt de zaak naar u, met de reden.",
      "Het maakt van een verschil nooit een overeenkomst en sluit nooit een zaak die nu naar u komt. Er komen meer zaken naar u. Per punt "
      "staat in gewone woorden wat niet is teruggevonden. Met Copilot controleert de assistent op dezelfde manier wat er gelezen is, maar een "
      "twijfel die de AI-dienst zelf zou noemen is er dan niet."),
     ("Safety mode: close a case only when every value is found on the confirmation",
      "The assistant closes a case by itself only when it finds every value on the confirmation; otherwise the case comes to you, with the reason.",
      "It never turns a difference into a match and never closes a case that comes to you now. More cases come to you. For each point it says "
      "in plain words what was not found. With Copilot the assistant checks what was read in the same way, but there is no doubt that the AI "
      "service itself would name."))
_need("safety_mode", "ok", "een AI-lezer, ingesteld", "an AI reader, set")
_need("safety_mode", "partly", "een AI-lezer: nu leest de assistent zonder AI en houdt dit alleen een document van een andere order en een zin aan "
      "een programma tegen", "an AI reader: the assistant reads without AI now, so this stops only a document of another order and a sentence to a program")

_row("plain_messages",
     ("Berichten in gewone zinnen, één bericht per bevestiging",
      "Een vraag aan een leverancier is één bericht per bevestiging, met per punt een duidelijke zin met wat besteld is en wat u vraagt.",
      "Het onderwerp zegt hoeveel vragen er zijn, eenheden, prijzen en data staan zoals de leverancier ze kent, en één antwoord dekt het "
      "bericht. U beoordeelt of het antwoord alles dekt. Ook de herinnering en de vraag aan de fiatteur zijn korter en duidelijker."),
     ("Messages in plain sentences, one message per confirmation",
      "A question to a supplier is one message per confirmation, with a clear sentence for each point of what was ordered and what you ask.",
      "The subject says how many questions there are, units, prices and dates are written as the supplier knows them, and one answer covers "
      "the message. You judge whether the answer covers everything. The reminder and the request to the approver are also shorter and "
      "clearer."))
_need("plain_messages", "ok", "een manier om te versturen, ingesteld", "a way to send, set")
_need("plain_messages", "partly", "een manier om te versturen: nu worden berichten alleen als bestand bewaard, zie Postvak en AI",
      "a way to send: messages are only kept as files now, see Mailbox and AI")

_row("follow_up_messages",
     ("Berichten opvolgen",
      "Een vraag die niet verstuurd kon worden wordt nog drie keer geprobeerd, een teruggekomen vraag gaat nog eens naar de afzender van de "
      "e-mail en halverwege de wachttijd gaat een herinnering naar de leverancier.",
      "Pas als dat alles niet lukt, komt de zaak bij u met de reden. Wat de testmodus tegenhoudt, houdt hij ook nu tegen."),
     ("Follow messages up",
      "A question that could not be sent is tried three more times, a bounced question goes once more to the sender of the e-mail, and a "
      "reminder goes to the supplier halfway through the wait.",
      "Only when all of that fails does the case come to you, with the reason. What the test mode holds back, it holds back now too."))
_need("follow_up_messages", "ok", "een manier om te versturen, ingesteld", "a way to send, set")
_need("follow_up_messages", "partly", "een manier om te versturen: nu worden berichten alleen als bestand bewaard, zie Postvak en AI",
      "a way to send: messages are only kept as files now, see Mailbox and AI")

_row("non_working_days",
     ("Dagen die niet meetellen als werkdag",
      "Op deze dagen telt de wachttijd op een antwoord van een leverancier niet mee, naast zaterdag en zondag.",
      "Zonder lijst telt alleen het weekend niet mee, en komt een vraag van 22 december op eerste kerstdag terug als 'geen antwoord'. "
      "Schrijf één dag (25-12-2026) of een periode (28-12-2026 t/m 01-01-2027) per regel."),
     ("Days that do not count as working days",
      "On these days the wait for a supplier's answer does not count, besides Saturday and Sunday.",
      "Without a list only the weekend does not count, and a question of 22 December comes back on Christmas Day as 'no answer'. Write one "
      "day (25-12-2026) or one period (28-12-2026 to 01-01-2027) per line."))
_need("non_working_days", "none", "niets extra", "nothing extra")

_row("hand_helpers",
     ("Hulp bij het invoeren in Exact: alles van één order bij elkaar",
      "Op het tabblad In Exact invoeren staat alles van één order bij elkaar, met één vinkje voor de hele order.",
      "Per order staan de wijzigingen, de bevestiging die u bijvoegt en de status die u zet in één blok. Een vinkje bij de order vinkt alle "
      "stappen eronder aan. De assistent zet zelf niets in Exact."),
     ("Help entering in Exact: everything of one order together",
      "On the tab Enter in Exact everything of one order stands together, with one tick for the whole order.",
      "For each order the changes, the confirmation you attach and the status you set stand in one block. A tick at the order ticks every "
      "step under it. The assistant puts nothing into Exact itself."))
_need("hand_helpers", "none", "niets extra", "nothing extra")

_row("desktop_alerts",
     ("Melding op het scherm als de assistent stilvalt",
      "Valt de assistent stil, dan verschijnt er een melding van Windows op uw scherm, hoogstens één per dag per soort.",
      "Er staat geen documenttekst en geen adres in de melding. De starter kijkt elke tien minuten, zoals de pagina. Zonder dit vinkje ziet "
      "u het alleen als u de pagina opent."),
     ("Message on the screen when the assistant stands still",
      "When the assistant stands still, a Windows message appears on your screen, at most one a day for each kind.",
      "The message holds no document text and no address. The launcher looks every ten minutes, as the page does. Without this tick you "
      "see it only when you open the page."))
_need("desktop_alerts", "ok", "Windows, gevonden", "Windows, found")
_need("desktop_alerts", "partly", "Windows: dit is geen Windows-pc, de melding komt dan alleen in het logboek",
      "Windows: this is not a Windows PC, the message then goes to the log only")


_row("confirmation_notes",
     ("Zinnen buiten de regels tonen (toeslag, voorbehoud, ander rekeningnummer)",
      "Staat er naast de orderregels een toeslag, een voorbehoud of een ander rekeningnummer, dan ziet u die zin bij de zaak.",
      "De assistent zoekt met een vaste woordenlijst in de tekst van de pdf, buiten de orderregels. U ziet hoogstens drie zinnen, en alleen "
      "nieuwe: niet wat deze leverancier al eerder schreef. Ze veranderen niets aan de beslissing of aan een bericht. Hij kan een zin missen."),
     ("Show sentences outside the lines (surcharge, reservation, another bank account)",
      "When a surcharge, a reservation or another bank account stands beside the order lines, you see that sentence with the case.",
      "The assistant searches the text of the PDF outside the order lines with a fixed list of words. You see at most three sentences, "
      "and only new ones: not what this supplier wrote before. They change no decision and no message. It can miss a sentence."))
_need("confirmation_notes", "none", "niets extra", "nothing extra")

_row("keep_pricelist_copy",
     ("Een kopie van elke prijslijst bewaren",
      "Zet u een prijslijst op de lijst In Exact invoeren, dan bewaart de assistent een kopie van het bestand.",
      "De kopie staat op deze pc in de map van de zaken, onder pricelists, per dag. Zo kunt u later nakijken welk bestand u gebruikte. "
      "De assistent ruimt de kopieën niet op."),
     ("Keep a copy of every price list",
      "When you put a price list on the list Enter in Exact, the assistant keeps a copy of the file.",
      "The copy stays on this PC in the folder of the cases, under pricelists, by day. So you can check later which file you used. "
      "The assistant does not remove the copies."))
_need("keep_pricelist_copy", "none", "niets extra", "nothing extra")

_row("ai_messages",
     ("Berichten door de AI-dienst laten schrijven (u ziet ze eerst)",
      "Bij een zaak kunt u de AI-dienst een aanhef en een slot laten schrijven bij de vragen aan de leverancier. Hij gaat pas weg met Zaak afsluiten.",
      "De knop staat onder de punten waarbij u Vragen kiest. Pas na uw druk gaan de punten en de bevestiging naar de AI-dienst. De vragen en de "
      "getallen schrijft de assistent zelf. De AI-dienst schrijft de aanhef en het slot en mag bij een vraag een zin letterlijk uit de "
      "bevestiging aanhalen; die stukken zijn gemarkeerd. Wat de controle niet doorstaat, valt weg. Berichten die vanzelf weggaan, houden de "
      "vaste zinnen."),
     ("Have the AI service write messages (you see them first)",
      "At a case you can have the AI service write an opening and a closing around the questions to the supplier. It leaves only with Close case.",
      "The button stands under the points where you choose Ask. Only after your press do the points and the confirmation go to the AI "
      "service. The assistant writes the questions and the numbers itself. The AI service writes the opening and the closing and may quote a "
      "sentence word for word from the confirmation behind a question; those parts are marked. What fails the check is left out. Messages "
      "that leave by themselves keep the fixed sentences."))
_need("ai_messages", "ok", "berichten in gewone zinnen en een AI-lezer, ingesteld", "messages in plain sentences and an AI reader, set")
_need("ai_messages", "missing", "eerst Berichten in gewone zinnen aanzetten", "first turn on Messages in plain sentences")
_need("ai_messages", "noreader", "een AI-lezer: nu leest de assistent zonder AI, zie Postvak en AI",
      "an AI reader: the assistant reads without AI now, see Mailbox and AI")
add("extra_refuse:ai_messages", "Zet eerst Berichten in gewone zinnen aan: die tekst geldt als de AI-tekst niet klopt.",
    "First turn on Messages in plain sentences: that text is used when the AI text is not right.")
add("extra_refuse:ai_messages:noreader", "Kies eerst onder Postvak en AI een lezer die een AI-dienst gebruikt.",
    "First choose a reader that uses an AI service, under Mailbox and AI.")
add("extra_idle:ai_messages", "Berichten door de AI-dienst laten schrijven staat nog aan, maar doet nu niets.",
    "Have the AI service write messages is still on, but does nothing now.")


# --- the block "Aanbevolen voor de start" and the trial of the safe mode ---

for _setting, _nl, _en in (
        ("scan_reading", "Scans lezen", "Read scans"), ("several_orders_to_buyer", "Meer dan één order aan u", "More than one order to you"),
        ("stuck_files_to_review", "Vastgelopen bestanden aan u", "Stuck files to you"),
        ("confirmation_notes", "Zinnen buiten de regels", "Sentences outside the lines"),
        ("standard_charges", "Vracht en verpakking overnemen", "Take over freight and packing"),
        ("linked_confirmations", "Nieuwere bevestiging volgen", "Follow a newer confirmation"),
        ("review_shortcuts", "Sneller beslissen", "Decide faster"), ("safety_mode", "Veilige stand", "Safety mode"),
        ("plain_messages", "Berichten in gewone zinnen", "Messages in plain sentences"),
        ("hand_helpers", "Hulp bij invoeren in Exact", "Help entering in Exact"), ("desktop_alerts", "Melding op het scherm", "Message on the screen")):
    add(f"extra:{_setting}:short", _nl, _en)
add("advised_chip", "Aanbevolen", "Advised")
add("advised_title", "Aanbevolen voor de start", "Advised for the start")
add("advised_off", "Nog uit: {names}.", "Still off: {names}.")
add("advised_all_on", "Alle aanbevolen functies staan aan.", "All advised functions are on.")
add("advised_safety", "Met de veilige stand komen er meer zaken en meer punten bij u.", "With the safety mode more cases and more points come to you.")
add("advised_button_one", "Zet deze functie aan", "Turn this function on")
add("advised_button_many", "Zet deze {n} functies aan", "Turn these {n} functions on")
add("advised_unchanged", "Dit blijft zo: de assistent zet nooit uit zichzelf iets in Exact.",
    "This stays: the assistant never puts anything into Exact by itself.")
add("advised_on", "Aangezet: {names}.", "Turned on: {names}.")
add("advised_not", "Niet aangezet: {name}. {why}", "Not turned on: {name}. {why}")
add("advised_partly", "Bij sommige ontbreekt nog iets; zie de regel Nodig eronder.", "Some still lack something; see the line Needed under them.")
add("advised_put_back", "Zet ze weer uit", "Turn them off again")
add("advised_put_back_done_one", "1 functie weer uitgezet.", "1 function turned off again.")
add("advised_put_back_done", "{n} functies weer uitgezet.", "{n} functions turned off again.")
add("safety_trial_button", "Wat had dit veranderd?", "What would this have changed?")
add("safety_trial_wait", "Even geduld, dit kan een paar minuten duren.", "Please wait, this can take a few minutes.")
add("ready_row:advised", "Aanbevolen functies", "Advised functions")
add("ready_word:advised", "{on} van {total} aan", "{on} of {total} on")
add("ready_detail:advised", "Ze maken het werk lichter. U kiest zelf; dit hoeft niet om te beginnen.",
    "They make the work lighter. You choose; this is not needed to start.")


# --- who helps, and the help file (aid/review/contact.py, aid/support.py) ---

add("support_title", "Hulp nodig?", "Need help?")
add("help_contact_label", "Wie helpt u als er iets misgaat?", "Who helps you when something goes wrong?")
add("help_contact_hint", "Een naam en een telefoonnummer of e-mailadres, bijvoorbeeld: IT-helpdesk, 088 123 45 67.",
    "A name and a phone number or e-mail address, for example: IT helpdesk, 088 123 45 67.")
add("help_contact_saved", "Opgeslagen. Deze naam staat nu in de teksten van de pagina.", "Saved. This name now stands in the texts of the page.")
add("help_contact_refused", "Niet opgeslagen: een regel van hoogstens 200 tekens, zonder accolades.",
    "Not saved: one line of at most 200 characters, without braces.")
add("support_button", "Hulpbestand maken", "Make a help file")
add("support_intro",
    "Gaat er iets mis? Maak een hulpbestand en stuur het aan degene die u helpt. Het is één tekstbestand dat u eerst kunt lezen. Er staan geen "
    "documenten in; adressen, bestandsnamen en de namen van leveranciers die de assistent kent zijn eruit gehaald, net als sleutels.",
    "Is something going wrong? Make a help file and send it to whoever helps you. It is one text file that you can read first. It holds no "
    "documents; addresses, file names and the names of suppliers that the assistant knows are taken out, and so are keys.")
add("support_done",
    "Het hulpbestand staat in {folder}. Er staan geen documenten in; adressen, bestandsnamen, de namen van leveranciers die de assistent kent, "
    "wachtwoorden en sleutels zijn eruit gehaald. Open het gerust en lees mee. Stuur het aan {contact}.",
    "The help file is in {folder}. It holds no documents; addresses, file names, the names of suppliers that the assistant knows, "
    "passwords and keys are taken out. Open it and read along. Send it to {contact}.")
add("support_failed", "Het hulpbestand kon niet worden gemaakt ({code}).", "The help file could not be made ({code}).")
add("support_contact_default", "uw beheerder", "your administrator")


# --- the silent stops, the slip in the settings file and the authorization limit ---

add("problem:mailbox_error", "Postvak niet gelezen sinds {since}: er komen geen nieuwe bevestigingen binnen",
    "Mailbox not read since {since}: no new confirmations are coming in")
add("problem:disk_low", "Schijf bijna vol: nog {gb} GB vrij", "Disk almost full: {gb} GB free")
add("problem:settings_unreadable", "Instellingenbestand kan niet worden gelezen: de assistent werkt met de oude waarden",
    "Settings file cannot be read: the assistant works with the old values")
add("assistant_mailbox_error",
    "De assistent kan het postvak sinds {since} niet lezen ({reason}). Nieuwe e-mails komen pas weer binnen als dit is opgelost. Geef dit door aan "
    "uw beheerder.",
    "The assistant has not been able to read the mailbox since {since} ({reason}). New e-mails come in again only when this is solved. Pass "
    "this on to your administrator.")
add("mailbox_cause:denied", "geen toegang meer tot het postvak", "no access to the mailbox any more")
add("mailbox_cause:missing", "de map bestaat niet meer: is hij in Outlook verplaatst of verwijderd?",
    "the folder does not exist any more: was it moved or deleted in Outlook?")
add("mailbox_cause:busy", "Microsoft is druk; de assistent probeert het zelf opnieuw", "Microsoft is busy; the assistant tries again by itself")
add("mailbox_cause:unreachable", "deze computer kan Microsoft niet bereiken: controleer de internetverbinding",
    "this computer cannot reach Microsoft: check its internet connection")
add("problem:orders_error", "Map {folder} niet gelezen sinds {since}: er komen geen nieuwe inkooporders binnen",
    "Folder {folder} not read since {since}: no new purchase orders are coming in")
add("orders_error_note",
    "De assistent kan de map met inkooporders ({folder}) sinds {since} niet lezen ({reason}). Nieuwe inkooporders komen pas weer binnen als dit "
    "is opgelost. Geef dit door aan uw beheerder.",
    "The assistant has not been able to read the purchase order folder {folder} since {since} ({reason}). New purchase orders come in again "
    "only when this is solved. Pass this on to your administrator.")
add("alert:orders_error",
    "De assistent kan de map met inkooporders ({folder}) niet lezen: er komen geen nieuwe inkooporders binnen. Open de beoordelingspagina en kijk "
    "onder Instellingen, Stand van de assistent.",
    "The assistant cannot read the purchase order folder {folder}: no new purchase orders come in. Open the review page and look under "
    "Settings, The assistant's state.")
add("mailbox_row:orders", "Map inkooporders", "Purchase order folder")
add("mailbox_cause:other", "onbekende fout", "unknown error")
add("assistant_disk_low",
    "De schijf waarop de assistent zijn bestanden bewaart is bijna vol: nog {gb} GB vrij. Is hij vol, dan kan de assistent niets meer opslaan en "
    "staat hij stil. Maak ruimte vrij, bijvoorbeeld door downloads te verwijderen.",
    "The disk that holds the assistant's files is almost full: {gb} GB free. When it is full the assistant can save nothing and stands "
    "still. Free some space, for example by deleting downloads.")
add("assistant_row:disk", "Schijf", "Disk")
add("assistant_row:digest", "Dagoverzicht", "Daily digest")
add("assistant_row:settings_file", "Instellingenbestand", "Settings file")
add("assistant_word:disk_low", "Bijna vol", "Almost full")
add("assistant_word:slip", "Fout in het bestand", "Fault in the file")
add("assistant_word:mailbox_error", "Niet gelezen", "Not read")
add("assistant_digest_note",
    "Komt het dagoverzicht na {time} niet binnen, dan staat de assistent stil: dubbelklik op Inkoopassistent starten.",
    "If the daily digest has not arrived by {time}, the assistant is not running: double-click Inkoopassistent starten.")
add("settings_slip_place", " (regel {line}, teken {char})", " (line {line}, character {char})")
add("settings_slip_digest",
    "Het instellingenbestand kan sinds {since} niet worden gelezen{place}: de assistent werkt met de oude waarden. Herstel het bestand, of zet "
    "onder Instellingen de laatste werkende versie terug.",
    "The settings file has not been readable since {since}{place}: the assistant works with the old values. Repair the file, or put the last "
    "working version back under Settings.")
add("settings_file_slip", "Regel {line}, teken {char} van het bestand klopt niet.", "Line {line}, character {char} of the file is wrong.")
add("settings_restore", "Herstel de laatste werkende versie", "Restore the last working version")
add("settings_restored",
    "Hersteld: de instellingen van {when} gelden weer. Wijzigingen van na dat moment zijn weg. Het bestand met de fout is bewaard als "
    "settings.met-fout.json.",
    "Restored: the settings of {when} are in use again. Changes made after that moment are gone. The file with the fault is kept as "
    "settings.met-fout.json.")
add("settings_restore_none", "Er is nog geen werkende versie bewaard.", "No working version has been kept yet.")
add("settings_restore_failed", "Herstellen lukte niet ({code}).", "Restoring did not work ({code}).")
add("settings_limit_set", "De fiatteringsgrens is ingesteld. Het bedrag staat niet op deze pagina.",
    "The authorization limit is set. The amount is not shown on this page.")
add("settings_limit_unset",
    "Er is geen fiatteringsgrens ingesteld: de assistent vraagt de fiatteur nooit om een inkooporder opnieuw te fiatteren. De grens wordt ingesteld "
    "door uw beheerder.",
    "No authorization limit is set: the assistant never asks the approver to approve a PO again. The limit is set by your administrator.")
add("assistant_row:limit", "Fiatteringsgrens", "Authorization limit")
add("assistant_word:limit_set", "Ingesteld", "Set")
add("assistant_word:limit_unset", "Niet ingesteld", "Not set")


# --- the self-test (aid/selftest.py) ---

add("selftest_title", "Zelftest", "Self-test")
add("selftest_intro",
    "Laat de assistent een paar verzonnen bevestigingen van het programma zelf nakijken, zonder AI en zonder iets te versturen. Het duurt "
    "hooguit een minuut en raakt uw zaken, bestanden en instellingen niet aan.",
    "Let the assistant check a few made-up confirmations of the program itself, without AI and without sending anything. It takes a minute at most "
    "and does not touch your cases, files or settings.")
add("selftest_button", "Zelftest starten", "Start the self-test")
add("selftest_running", "De zelftest loopt. Even geduld, dit duurt hooguit een minuut.", "The self-test is running. A moment, it takes a minute at most.")
add("selftest_result", "{good} van {total} goed", "{good} of {total} good")
add("selftest_at", " (stap: {step})", " (step: {step})")
add("selftest_failed", "De zelftest kon niet worden gedaan ({code}).", "The self-test could not be done ({code}).")
add("selftest:parts", "De onderdelen van het programma", "The parts of the program")
add("selftest:pictures", "Lettertypen en de afbeelding van een pagina", "Fonts and the picture of a page")
add("selftest:writing", "Schrijven op deze pc", "Writing on this PC")
add("selftest:case", "Een verzonnen zaak door het hele traject", "A made-up case through the whole chain")
add("selftest:ocr", "Tekstherkenning", "Text recognition")
add("selftest_fix:parts", "Er ontbreekt een onderdeel. De assistent moet opnieuw worden geïnstalleerd: vraag dat aan uw beheerder.",
    "A part is missing. The assistant has to be reinstalled: ask your administrator.")
add("selftest_fix:pictures", "Het tekenen van een pagina lukt niet. De assistent moet opnieuw worden geïnstalleerd: vraag dat aan uw beheerder.",
    "Drawing a page does not work. The assistant has to be reinstalled: ask your administrator.")
add("selftest_fix:writing", "Schrijven lukt niet. Controleer of de schijf niet vol is en of een virusscanner de map niet blokkeert.",
    "Writing does not work. Check that the disk is not full and that no virus scanner blocks the folder.")
add("selftest_fix:case", "Het nakijken van een zaak mislukte. Maak een hulpbestand en stuur het aan uw beheerder.",
    "Checking a case failed. Make a help file and send it to your administrator.")
add("selftest_fix:ocr", "Tekstherkenning werkt niet, dus scans lezen kan niet. Opnieuw installeren gaat via uw beheerder.",
    "Text recognition does not work, so scans cannot be read. Reinstalling goes through your administrator.")


# --- the block "Klaar voor gebruik?" (aid/review/ready.py) ---

add("ready_title", "Klaar voor gebruik?", "Ready for use?")
add("ready_label_done", "Klaar voor gebruik? Alles is gedaan", "Ready for use? All done")
add("ready_label_todo", "Klaar voor gebruik? Nog {n} te doen", "Ready for use? {n} still to do")
add("ready_lead", "Wat er klaar is en wat nog moet, voor wie de assistent instelt. Elke knop opent de plek waar het gebeurt.",
    "What is ready and what is still to do, for whoever sets the assistant up. Each button opens the place where it is done.")
for _key, _nl, _en in (("addresses", "Adressen van inkoper en fiatteur", "Addresses of buyer and approver"),
                       ("limit", "Fiatteringsgrens", "Authorization limit"), ("mailbox", "Postvak", "Mailbox"),
                       ("send", "Berichten versturen", "Sending messages"), ("read", "Documenten lezen", "Reading documents"),
                       ("orders", "Inkooporders", "Purchase orders"), ("export", "Export voor de prijslijst", "Export for the price list"),
                       ("autostart", "Starten met Windows", "Starting with Windows"), ("test", "Proefstand", "Test mode"),
                       ("help", "Wie helpt u", "Who helps you")):
    add(f"ready_row:{_key}", _nl, _en)
for _key, _nl, _en in (("set", "Ingesteld", "Set"), ("not_set", "Nog niet ingesteld", "Not set yet"), ("connected", "Verbonden", "Connected"),
                       ("not_connected", "Niet verbonden", "Not connected"), ("lapsed", "Aanmelding verlopen", "Sign-in lapsed"),
                       ("not_read", "Wordt niet gelezen", "Not being read"), ("send_mailbox", "Via het postvak", "Through the mailbox"),
                       ("send_smtp", "Via de mailserver", "Through the mail server"), ("send_file", "Alleen als bestand", "As files only"),
                       ("not_sent", "Wordt niet verstuurd", "Not sent"),
                       ("copilot", "Copilot", "Copilot"), ("parser", "Zonder AI", "Without AI"), ("service", "Proefdienst", "Trial service"),
                       ("came_in", "Binnengekomen", "Came in"), ("none_yet", "Nog geen", "None yet"), ("unknown", "Onbekend", "Unknown"),
                       ("on", "Aan", "On")):
    add(f"ready_word:{_key}", _nl, _en)
add("ready_detail:addresses",
    "Het adres van de inkoper of dat van de fiatteur is nog een voorbeeld (example.com). Vul de echte adressen in onder Uw regels.",
    "The address of the buyer or of the approver is still an example (example.com). Enter the real addresses under Your rules.")
add("ready_detail:mailbox",
    "Zonder postvak komen bevestigingen alleen binnen via de bewaakte map. Verbind een postvak onder Postvak en AI.",
    "Without a mailbox confirmations come in only through the watched folder. Connect a mailbox under Mailbox and AI.")
add("ready_detail:lapsed", "De aanmelding bij Microsoft is verlopen. Meld u opnieuw aan onder Postvak en AI.",
    "The Microsoft sign-in has lapsed. Sign in again under Mailbox and AI.")
add("ready_detail:send",
    "Vragen aan leveranciers worden alleen als bestand bewaard en niet verstuurd. Kies onder Postvak en AI, stap 4, hoe berichten weggaan.",
    "Questions to suppliers are only kept as files and not sent. Choose under Mailbox and AI, step 4, how messages leave.")
add("ready_detail:send_way",
    "De assistent verstuurt nu niets: er is geen postvak gekoppeld en geen mailserver ingesteld. Kies onder Postvak en AI, stap 4, hoe "
    "berichten weggaan.",
    "The assistant sends nothing now: no mailbox is connected and no mail server is set. Choose under Mailbox and AI, step 4, how messages "
    "leave.")
add("ready_detail:send_user",
    "De assistent verstuurt nu niets: bij de mailserver staat geen gebruikersnaam (smtp_user in het instellingenbestand). Kies het postvak "
    "onder Postvak en AI, stap 4, of vraag uw beheerder.",
    "The assistant sends nothing now: the mail server has no user name (smtp_user in the settings file). Choose the mailbox under Mailbox "
    "and AI, step 4, or ask your administrator.")
add("ready_detail:send_password",
    "De assistent verstuurt nu niets: het wachtwoord van de mailserver ontbreekt (Windows-gebruikersvariabele AID_MAIL_PASSWORD, daarna de pc "
    "opnieuw starten). Kies het postvak onder Postvak en AI, stap 4, of vraag uw beheerder.",
    "The assistant sends nothing now: the password of the mail server is missing (Windows user variable AID_MAIL_PASSWORD, then restart the "
    "PC). Choose the mailbox under Mailbox and AI, step 4, or ask your administrator.")
add("ready_detail:copilot",
    "Let op: Copilot leest echte documenten alleen als uw bedrijf dat toestaat, en Copilot vraagt een licentie.",
    "Note: Copilot reads real documents only when your company allows it, and Copilot asks for a licence.")
add("ready_detail:read_problem", "Het lezen lukt nu niet. Zie het bericht bovenaan het tabblad Beoordelen en onder Postvak en AI.",
    "Reading does not work now. See the message at the top of the tab Review and under Mailbox and AI.")
add("ready_detail:parser",
    "De assistent leest alleen met bekende indelingen, zonder AI. Voor andere documenten kiest u onder Postvak en AI een AI-dienst.",
    "The assistant reads with known layouts only, without AI. For other documents choose an AI service under Mailbox and AI.")
add("ready_detail:service",
    "Deze AI-dienst leest alleen verzonnen documenten, geen echte. Kies onder Postvak en AI hoe echte documenten worden gelezen.",
    "This AI service reads made-up documents only, not real ones. Choose under Mailbox and AI how real documents are read.")
add("ready_detail:orders", "De laatste kwam binnen op {date}.", "The last one came in on {date}.")
add("ready_detail:orders_none",
    "Er zijn nog geen inkooporders binnengekomen. Zonder inkooporders kan de assistent niets vergelijken. Zie Koppeling met Exact.",
    "No purchase orders have come in yet. Without purchase orders the assistant cannot compare anything. See Connection with Exact.")
add("ready_detail:export", "Het tabblad Prijslijst biedt dan niets. Stel het in onder Koppeling met Exact, deel 3.",
    "The tab Price list then offers nothing. Set it up under Connection with Exact, part 3.")
add("ready_detail:autostart",
    "De assistent start dan niet vanzelf als u zich aanmeldt. Dubbelklik op Inkoopassistent starten: daarna start hij bij elke aanmelding.",
    "The assistant then does not start by itself when you sign in. Double-click Inkoopassistent starten: it then starts at every sign-in.")
add("ready_detail:autostart_unknown", "Dit is geen Windows-pc, dus dit is niet te zien.", "This is not a Windows PC, so this cannot be seen.")
add("ready_detail:test",
    "Berichten gaan alleen naar uw eigen adressen en wijzigingen alleen naar de testomgeving van Exact. Zet de proefstand uit bij de overdracht.",
    "Messages go to your own addresses only and changes to the test environment of Exact only. Switch the test mode off at the hand-over.")
add("ready_detail:help",
    "Vul in wie u helpt als er iets misgaat: die naam komt in de teksten van de pagina. Dat kan hieronder bij Hulp nodig.",
    "Enter who helps you when something goes wrong: that name appears in the texts of the page. You can do it below under Need help.")
add("ready_go:regels", "Naar Uw regels", "To Your rules")
add("ready_go:koppelingen", "Naar Postvak en AI", "To Mailbox and AI")
add("ready_go:exact", "Naar Koppeling met Exact", "To Connection with Exact")
add("ready_go:assistent", "Hier invullen", "Fill in here")
add("ready_go:extras", "Naar Extra functies", "To Extra functions")
