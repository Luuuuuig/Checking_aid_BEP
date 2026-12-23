"""The review page itself, built with gradio (aid/review/app.py has the view it shows, aid/review/close.py the close it calls).

build_app builds the page and page_rows gives the rows of a list as the page shows them. gradio is imported inside build_app, so that
the rest of the review page works without it. gradio makes an asyncio event loop for each lock it creates outside a running loop
and leaves it open (safe_get_lock of gradio/utils.py, 6.31.0), which the garbage collector later reports as unclosed; build_app
therefore builds the page inside a short-lived event loop of its own, which it closes, and directly when a loop is running already
(a notebook). The page shows no rule code and no error text, and no setting value outside the settings tab: fields, reasons, writes
and failures by their labels in i18n.STRINGS.

The cases the page offers (offered_cases) are those in review and any case with a write to undo, whatever its status: a write made
in the system (status "done") that is not undone, so that a write the aid made on its own can be undone from the page. A change only prepared was not made in
the system and is not offered for undo, as the digest gives it no undo link. The page reads the query of its address when it opens
(selection_from_query): ?case=<case id>, the link of the digest, selects that case when the page offers it, and &undo=<entry id>,
the digest's undo link, also selects that write in the list of writes to undo. Opening a link undoes nothing: the buyer undoes the
write with the undo button. A case the page does not offer, or a write it does not offer for undo, selects nothing. A case that waits
for its PO (waiting_for_po of aid/review/close.py, a case with a PO number of its own) shows a hint above its decisions that names
the PO, or the version of it that the confirmation quotes ("Inkooporder 250101 kent de assistent nog niet. ..."), which the
language switch relabels; the runner checks such a case again by itself once that PO comes in, and a case it replaced is closed, so
the page no longer offers it. A decision saved on the case hides the hint at once, since the runner then no longer checks the case
again, and so does "Lijst vernieuwen" for a decision saved in another browser tab or a case replaced meanwhile. A case that was
compared with values entered in Exact (step 03_entered of aid/pipeline.py: the buyer entered and ticked them, or the aid saw them
in a newer print, after the selected version was filed) names them in one line above its decisions (entered_text), "Sinds deze
inkooporder is opgenomen, is in Exact ingevoerd: regel 1: prijs 12,70. De assistent vergelijkt met deze waarden.", since the order
shown beside the document is the version as it was filed; a case that ran while the list of those values could not be read says
that in the line's place. The language switch relabels the line. All this is on the tab "Beoordelen".

A case whose supplier replied shows the replies above its decisions, after the notices and before "Besluiten" (the block
review-replies, replies_html): each reply that is filed under messages/replies/ of the case folder (read by aid/review/replies.py),
the newest first, with who sent it and when, its plain text as it was written, at most 4000 characters with "…" where it is cut, and
the names of its attachments, or, for a file that cannot be read, one sentence that names the file and shows nothing of it. Every
text of the e-mail goes through html.escape and stands in a block that keeps its line breaks (the style rules of aid/review/look.py),
so that no mark of it is read as Markdown and no tag as HTML. show gives the block with the case, and relabel gives it its words in
the other language from the state of the view, which holds the replies, so that the language switch reads no file again and adds no
listener.

A case chosen on that tab stands in three parts, top to bottom, in the order of the work. First what the buyer decides (the column
review-case): the banner, the hint and the line of the values entered in Exact, the notice of a failed case, "Besluiten" and a row
per review item. Then the close (review-close): "Zaak afsluiten", shown with a case in review only, or "Als afgehandeld noteren",
the status line under them, which holds the answer of a close, of that press and of an undo, and the part to undo a write
(review-undo), shown while the case has a write made in Exact and not undone, so with the prepared writer never. Last what the
decisions rest on (review-evidence): under "Documenten" the purchase order on the left and the supplier's document on the right,
each page at the full width of its column (the style rules of aid/review/look.py), with the lines that the differences were read
from marked on both (the marks of the view, aid/review/app.py, which _marked draws: the line's ground in the tint of attention
inside an edge in its mark colour, nothing else of a page changed), then under "Vergelijking" the lists "Afwijkingen", "Niet te
vergelijken" and "Overeenkomsten", each its table or, while it has no row, one sentence in its place ("Geen afwijkingen in deze
zaak."); a case that was not compared, such as one that failed before the comparison, and a document left to the buyer show no
comparison, rather than sentences that are not true of them. The frame of the purchase order shows only while the case has a page of
one (show, order_pages): a case whose PO number names an order the store does not hold, a case without a PO number for which no
order is likely (below), a document left to the buyer with no likely order (below) and a cart matched against an export from Exact have
none, and the supplier's document then takes the width of
the row, rather than stand beside an empty frame 560 px high; the next case with pages brings the frame back. A case that failed
before its order was chosen, and one whose run could not choose a version, show the order of their PO number as the store holds it
now (_stored_order of aid/review/app.py), unmarked; a case opened without a PO number, in review with nothing done on it, shows the
order that is likely first (placing_shown, below). The first and the last part show while a case is chosen (case_framed);
the close's part always stands, so that what a close said stays on the screen once the case has left the review and its parts have
closed. record_shown, on the change of the state of the view and on the language switch, gives each list its table or its sentence
and the undo part its visibility, from the case's write log as it is then, as undo_shown does after each undo, so that the part
closes once its last write is undone, and review_texts gives the headings of these parts their language.

A decision row (spec 2.1.1) says on its left what is decided, each fact once (_describe): the field and the line ("Prijs, regel 1"),
the purchase order's value first and the supplier's after it, in the form of the page's language (a decimal comma in Dutch, a day as
16-11-2026), with the reason, and where each value was read, by its page and line in words and the text of that line as it was read
("Gelezen op de inkooporder (pagina 1, regel 8): ..."), the lines whose marks the documents show; no item id. On its right stand the
four decisions, "Waarde van de leverancier overnemen", "Waarde van de inkooporder houden", "Leverancier vragen" and "Onopgelost
laten", and under them the tick of the article price beside the row's note, where a decision answers once it is saved (row_note):
"Opgeslagen.", for "Leverancier vragen" where the question goes when the case is closed ("Bij afsluiten gaat er een vraag naar S07.",
or that no address of the supplier is known, or that sending is set to Bestanden), or why it would not go when the close would have
no way to send it ("Er is geen postvak verbonden: ...", the mail server's password, the settings file), judged as the close judges
it, by the settings as they are then (_asked_text), for "Onopgelost laten" that the item stays open, and last what is left to decide
("Nog 1 punt te besluiten.", "Alles is besloten: u kunt de zaak afsluiten."). A decision that is not saved says why there, in the colour of a problem. When the rows are rendered again (the
language switch, the case shown again), a decision that stands says "Opgeslagen." in its note. The status line answers the close,
"Als afgehandeld noteren" and an undo, and no decision.

A price whose basis the aid took from the title of the price column or from words, from the line's own amount, or assumed per one
unit (DocValue.origin of aid/schema.py), or whose basis is in doubt (DocValue.doubt: the other basis, against the basis the reading
gave, which need not be printed where the reading cites it; the line's own amount can put any basis in doubt, the title of the price
column only a basis read in a title or in words, or one that the amount settled, never one stated on the line), says so with the
price (basis_text): in the block of its point in the decision panel of layout B as a paragraph of its own under the values and
the reason, above the fold "Bron" (_point_html, plain text escaped as HTML), and in the block of a line that could not be paired
before its candidate lines (_group_html), each with the line that a basis of a title or of words, or the basis in doubt, was read
on (none for a basis in doubt that the line amount settled, whose source is the line's own row), and in the column Reden of the
lists after the reason, without that line. The decision row of before round 2 (_describe, Markdown) says the same between the values
and where they were read; layout B no longer draws it, and only its tests call it. The prices compared under such a basis that
have no point in the panel, said only in the column Reden of the closed fold "Vergelijking", are counted under the points
(basis_note). On a difference or a match
whose PO line has another basis it adds that the price was converted to that basis, and a row of several document lines names the
line of each sentence. A basis stated on the line is not said, so such a row shows as it did before the basis was settled; nor is a
basis that the reading gives where it is not printed (carried from another line, or on another row of a line printed over two rows)
and that no title or amount confirms, which stays uncertain with no origin and no doubt when the line amount proves no basis: its
price comes as "Bron onleesbaar of niet gecontroleerd" (when the amount proves another basis, it is in doubt, and said as such).

How a row's values were found, beside the row (package P31, Task 8; aid/review/row_notes.py has the records and the rules). Three kinds of note
stand with a row, in the block of its point in the decision panel as a paragraph each after the basis (ia-point-pack, ia-point-scan, escaped as
HTML), in the block of a line that could not be paired (_group_html: the scan notes of its items, each once), and in the column Reden of the three
lists after the reason and the basis (note_texts, plain text, with the check of a delivery date beside a week, check_text): a line converted by its pack size reads "4 doos × 25 = 100 st, omgerekend met de
verpakking op regel 3 (1 BOX = 25 PCS)" (pack_text), a line with a pack size that was left reads "Niet omgerekend met de verpakking op regel 3
(1 BOX = 25 PCS): <the reason>", the reason in the language where it has one of the fixed forms of refusal in aid/readers/pack_size.py and as it
stands behind a Dutch lead where it is a doubt (pack_reason); a price that a line total proved reads "bewezen met het regelbedrag 167,40"
(total_text, on the row of that price in the list of what agrees); and a value read from a scan reads "De waarde van de leverancier is gelezen uit
een scan" (scan_text), and a value the proof of the scan refused "De waarde van de leverancier is gelezen uit een scan, maar niet bevestigd door
tekstherkenning (OCR). OCR: 20657, gelezen: 20457", with, where OCR
was not sure of the line, how sure. A row of several lines names the line of each sentence, as basis_text does. Every text of a record comes
from a document and is shown as text, never as Markdown or HTML. The marks on the document of a scan lie on the OCR boxes of the lines
(aid/review/app.py).

The case list of that tab ("Zaak") names each case in one grammar, its order and supplier, what it holds and the time it was
opened, "Inkooporder 250107 (S07): 1 punt, 12-11-2026 09:00" (_case_label), and offers, after the cases offered_cases gives, the
cases that failed and that the buyer has not noted as handled, oldest first, each as "Inkooporder 250105 (S05): mislukt, zelf
bekijken, 12-11-2026 17:03"; offered_cases itself, and so the digest's links and the undo, do not change. A failed case chosen
shows its supplier's document, and above it, in the place of the decisions, why it failed in words, never by its error (fail_text
of aid/review/status.py), and the step it failed at in words when the audit record of the case names one (failed_step of that
module: "Het ging mis tijdens het lezen van het document."), with what to do ("De assistent kon deze zaak niet afmaken: de assistent
herkent de opmaak van dit document niet. Het ging mis tijdens het lezen van het document. Bekijk het document van de leverancier en
handel de bevestiging zelf af in Exact. ...", which the language switch relabels: failed_relabel); the order of the case's PO number
stands beside the document, as the store holds it (_stored_order of aid/review/app.py); "Als afgehandeld noteren" stands in place of
"Zaak afsluiten", and the title of the decisions goes, as such a case has none (case_framed, bound beside show to the change of the
case list).
That press (handled_marked) writes <case folder>/handled_by_hand.json, {"at": <the time of the clock of the page's Deps>}, the one
file it writes, and only into a case that failed: the case then leaves the list and the counts, and a mark written before, from
another browser tab, stays as it was. A case on screen that leaves the list meanwhile (closed in another browser tab, replaced by the
runner, noted as handled) keeps its place in it, named as the list names it now (_kept_label: a failed case noted as handled as
"Inkooporder 250105 (S05): mislukt, door u afgehandeld, 12-11-2026 17:03"), wherever the list is sent again ("Lijst vernieuwen",
the language switch, the timer), until another case is chosen, and a line under the field says so and why ("Inkooporder 250107
staat niet meer op de lijst: de zaak is intussen afgesloten of vervangen. Kies een andere zaak.", or "... als afgehandeld
genoteerd. ..." for a failed case, whose notice and button the language switch then hide rather than leave the notice in the
language it was shown in): the page library refuses a value that is not among a dropdown's choices. It keeps those choices for each
session and checks every request against them before the handler runs. A close sends the list without its case, and a request that the
browser put together just before it applied that answer still carries the case (a listener of the language switch, a tick of the
timer): the library would refuse it in a red box, in English and with the case's id. So the three handlers that the switch and the
timer give the value of "Zaak" (relabel, queue_ticked, failed_relabel) take what the browser sent without that check
(preprocess=False) and judge the value themselves (as_sent: the id of a document left to the buyer or one folder name, anything else
as no case chosen); the case just closed then keeps its place in the list as any case that left it, until the list is read again.
The handlers of the buyer's own presses keep the library's check. While no case is chosen, a line under the
field says to choose one ("Kies een zaak bij Zaak, of open de oudste.") or that none waits for the buyer, with "Oudste zaak openen"
while one does, which chooses the oldest case in review, else the oldest failed one, else the oldest document left to the buyer
(below), and sends the case list with it, so that the case is among its choices (oldest_opened). The row of that line and that
button shows and hides with the value of "Zaak" alone (case_framed, on its change), never by the timer, whose tick may have been
sent before a case was chosen.

After the failed cases the list offers the documents the intake left to the buyer to look at himself, which open no case: a scan
that nobody could class, a confirmation that names more than one purchase order (the scan's lines of <cases_root>/review_items.jsonl,
aid/sources/mailbox.py, as review_items of aid/review/status.py reads them), those that wait for him, oldest first, each as "Document
MU05_conf.pdf: zelf bekijken, 12-11-2026 17:03" (_item_label), its file as the list of skipped items names it and the time of the
scan, with its id as the value (ITEM_PREFIX and twelve hex digits: no case id begins so). The strip counts them ("Zelf bekijken: 3"),
the tab's label counts them with the cases that wait for the buyer, and the fold lists them among the cases by their time, those that
wait first, and those he noted as handled for 7 days ("Door u afgehandeld"). A document chosen shows why the intake left it to the
buyer in words, never by the scan's own reason (look_text of aid/review/status.py), in the place and the look of the notice of a
failed case ("De assistent kon dit document niet plaatsen: het is een scan zonder leesbare tekst, en de assistent kon niet zien wat
voor document het is. ..."), with "Als afgehandeld noteren" and neither "Zaak afsluiten" nor the title of the decisions; its pages
stand in the gallery of the supplier's document, rendered as a case's document is, from where the scan put it on this PC
(_item_document): a file of its own in processed/ of the watched folder, under its own name or with _2, _3 and so on, and an
attachment inside its e-mail there, of the files of that name the one whose bytes have the sha256 the scan noted, whatever the times
of the files (of a line written before the scan noted one, the one file of that name, and none of several). When it is no longer
there, or cannot be told from another document of the same name, that gallery stays empty, and the notice ends with where to look for
it ("Het document staat niet meer op deze pc: zoek het in uw postvak, in de e-mail van 12-11-2026 17:03."), rather than show another
document of the same name. "Als afgehandeld noteren" on a document (item_marked) appends its mark
(handled_mark of aid/review/status.py) to <cases_root>/review_items_handled.jsonl in one write, the one file it writes, with the
time of the page's clock; the document then leaves the list and the counts, and a mark written before, from another browser tab,
is not written again. Every other handler that takes the value of "Zaak" reads no document's id as a case: show gives the document's
pages and nothing else of a case (no list, no write to undo, no decision), a close and an undo answer as with no case chosen, and
the language switch and "Lijst vernieuwen" treat it as no case; a document on screen that was noted as handled in another browser
tab keeps its place in the list, "door u afgehandeld", and the line under the field says so, until another case is chosen.

The order beside a document left to the buyer (package P31, Task 7; aid/review/placing.py). A document that waits for the buyer shows,
in the frame of the purchase order beside it (put there by placing_shown, the step after show: show gives the document's own pages at once, and
reading its text for the order takes seconds a page with scan_reading on; the second reader's finding 5), the order that is likely first (likely_orders: the order whose number stands in the text
of its first page or its e-mail, else the orders with the most of their item codes on the page, else the open orders of the supplier
its sender names), the pages of that order as the store holds it now, and under the notice a field "Bij welke inkooporder hoort dit?"
(review-place, shown by placing_shown for a document that waits, and for a case opened without a PO number that waits for the buyer with
nothing done on it (package P31, Task 12a, row 1.9; below), never for any other case) with the likely orders as its choices, short
("Inkooporder 250101 (S01)"), the first chosen, the whole reason of each in words under the field (review-place-why, reasons_html: "Inkooporder 250101 (S01):
3 van de 3 artikelcodes staan op het document", wrapped, since the field cut a reason off at 1366 pixels), and any order the
assistant holds that the buyer types (place_picked shows the pages of the order chosen or typed in the same frame). Under the field
a warning (review-place-warn) says, in paragraphs, when the document names another purchase order than the one chosen, when the
supplier its sender names is another than the order's, and when the document names the supplier of another order, and that the
assistant does not hold an order that was typed; "Als bevestiging bij deze inkooporder openen" (item_placed) opens a case for the
document with the order chosen (place_item), which the runner reads at its next pass, marks the document handled and says so in the
line under the buttons; the field is emptied at once when the document changes (place_cleared, the first listener of "Zaak" that reads a document's
text), and a press places only for the document that placing_shown filled the field for (a gr.State that item_placed takes back), so that
the orders of the document chosen before are never placed on the one chosen now (finding 4); nothing chosen, an order the assistant does not hold, an item that is handled already and a document that is
no longer on this PC are answered and open nothing. The document is read as it lies in processed/ of the watched folder (_item_read:
its first page, the text of its e-mail, and the address its reply goes to, which is no address of the aid's own side); a scan has no
text layer, so with scan_reading off only its sender gives it orders, and with it on the page reads the document through its searchable
copy (package P31, Task 8; _item_copy, aid/review/placing.py ItemCopies: made once for each document, kept for the page's life, in a
folder under <cases_root>/tmp/work) and the text of the copy, the text OCR read, gives the orders and the warnings of a choice; the
press then opens the case with the copy first and the original second, the record of the copy beside it, as the intake opens a scan's
case, and a scan whose text recognition fails is not opened ("place_scan_failed"). Every number, name and file shown in the field's warning and in the answer goes
through _literal, and the field's choices are plain text. The language switch gives the field, its hint, its choices, the warning and
the button their words (placing_relabelled). A file that stays in the watched folder as an error for three passes (the kind "stuck" of
aid/review/status.py, package P31, Task 12a, row 1.7) is such a document too, but it has no field: no confirmation to place, so
_placeable is false for it (_showable is not: the order its text or its sender names stands beside it, finding 3), and its document is found in the watched folder itself while the runner has not set it aside (_item_document).

A case opened without a PO number (package P31, Task 12a, row 1.9) that is in review with nothing done on it, the case the runner may
still link to an order that comes in (_placeable_case: checked_again of aid/review/close.py), has the same field, the same frame and the
same button: placing_shown puts the pages of the order that is likely first (_placing_of_case, by likely_orders on the text of the first page of
the case's first input file, the searchable copy for a scan, and on the sender the case kept) in the frame of the purchase order, the
field offers the likely orders, and "Als bevestiging bij deze inkooporder openen" opens a new case for the same input files on the
order chosen, found by the buyer, and finishes the case as replaced by it (place_case of aid/review/placing.py); the case list then
offers the new case's order and no longer the old case. A failed case opened without a PO number (failed_unplaced of aid/review/placing.py:
nothing done on it, not noted as handled; the second reader's finding 2) has the same. A case with a PO number, a failed case that has one,
a case the buyer has begun on and a case that was replaced have no field.

Help beside a point (package P31, part 12c; aid/review/point_help.py, which has the rules). It only adds to the decision panel: no
setting turns it on, no decision does anything else, and it is made inside the render of the decision rows, so that the language
switch, which that render follows, has no listener more and the page's fixed handlers are those of before. A point "Prijsverschil
boven de drempel" has under its reason, before the fold "Bron", a closed fold "Andere prijzen van dit artikel (n)" (_point_html):
the other prices of its article from the versions of the order, the list "In Exact invoeren" and the tab "Prijslijst", each with its
day and where it comes from. A point "Geen levertijd bekend voor de leverancier" and one "Geen e-mailadres van de leverancier" have
under them a row of their own (help_row, class decision-help): a line that names the supplier, a field, which for the address holds the
sender the case kept, and a button, and under them the note of the press (help_saver), which saves the field into the settings for
the supplier the case's saved result names, as the supplier form of the settings tab does, tells that it did, that nothing changed,
that the field is empty or what the settings refuse, and hands the settings to the page's own actions at once (_Live.take); a name and
an address stand as text (escaped as HTML above the field, _literal in the note). The rows show on the page of this PC with its
settings file only, and while the settings, as they are then, hold no value for the supplier. show keeps the help of the case in
the state of the view (state["help"], the supplier, the sender and the history of each price point), so that the switch reads no
file again; a fault of reading it means no help.

Above the case list, a strip shows the state of the aid, read from the aid's own files on this PC and never from Microsoft
(aid/review/status.py): a status word for each state (the icon of its tone and its words, no filled pill) with its number of cases,
"Ter beoordeling: 2" always and "Mislukt", "Wacht op Copilot", "Wacht op leverancier" and "Vanzelf afgesloten" (of the last 7 days)
while their number is above 0; while the assistant has a problem, a status word on its tint for each, the most urgent first ("De
assistent heeft nog geen ronde gemaakt", "Aanmelden kan niet: de beveiligde opslag is geweigerd", "Copilot werkt niet sinds 12-11-2026
15:57: 2 zaken wachten", ...), never with an error's text, and one button beside the strip that names the place that handles the first
("Stand van de assistent openen" for the runner and its launcher, "Postvak en AI openen" for the sign-in, the mailbox and Copilot) and
opens the tab "Instellingen" on that section, by the problem the files tell at the press (strip_acted; "Stand van de assistent" when
it went meanwhile), after which the section "Stand van de assistent" is read again (assistant_shown); and a last line (an element of
its own, review-strip-meta) with the runner's last pass, the mailbox as the settings tab tells it, the reader and the time the strip
was read ("Laatste ronde: 18:19 · Postvak gelezen om 18:18 · Documenten lezen zonder AI · Bijgewerkt om 18:20"). On a public share
link, and without a settings file, the strip holds the counts alone and has no button. Under it, the fold "Alle zaken van
de laatste 7 dagen (22)" holds a table of every case that is not done and of every case done in the last 7 days (case_lines), those
that wait for the buyer first, each with the time it came in, its order, its state and what the buyer does: mostly "Niets te doen.",
and for a closed case whose changes stand on the list "In Exact invoeren" to enter them there. Every name in the two goes through
html.escape. Their style rules stand among the page's own (PAGE_CSS of aid/review/look.py), under the ids of the two, and the page
library's own style of an HTML block (apply_default_css), which rules a table's rows in the text colour, is left off them; on a page
launched without that look (the Colab notebook) they show their words alone. The label of the tab counts the cases that wait for
the buyer, "Beoordelen (3)" (review_label: in review, or failed and not noted as handled, and the documents left to him that wait
for him), and has no number while none waits.

The strip, the fold, the tab's label, the line under the case list and the case list are read again when the page loads, when the
tab is selected, with "Lijst vernieuwen", at the language switch and every TICK_SECONDS seconds, by one gr.Timer at the top level of
the page, through two handlers of their own (strip_ticked and queue_ticked), which never call Microsoft. After "Zaak afsluiten" and
"Als afgehandeld noteren" they are read again at once, by two thin handlers that call them (strip_after_close, queue_after_close),
and the label of the tab "In Exact invoeren" with them (hand_label_read, below), so that each of the two stays bound once.
Neither sets the value of "Zaak" nor reaches the view of the case chosen, and the list of the tab "In Exact invoeren", whose read
empties the buyer's ticks, is not on the timer: the timer gives that tab its label and a line of the changes that came in, and
nothing else (hand_label_ticked, below). It also reads the table of the tab "Bestanden" again, and nothing else of that tab
(files_ticked, below).
A tick reads again only the case folders whose files changed since it read them: through the cache of aid/review/status.py for the
states, and through offered_cases' own for the cases offered.
queue_ticked sends the case list only when it differs from the one it sent last, which a gr.State keeps, so that an open dropdown
is not closed for nothing; a list that another handler sent meanwhile (a close, "Lijst vernieuwen", the language switch) and that
differs from the kept one is sent once more at the next tick, the same list, which changes nothing on the screen. At a language switch the relabel of the tabs names the tab "Beoordelen" by
review_label as queue_ticked does, so that the label is the same whichever runs last.
The page library's client (gradio 6.31.0) runs the listeners of one click, change, select or tick one after another, each to its end
(those of the page load and of a State's change it starts together), and a listener on the queue costs a round trip of the queue, a
quarter of a second in the browser: the language switch, which thirty-one listeners share on the page of this PC, is as slow as their
number. So the five handlers that the redesign added to it after its first part (record_shown, review_texts, hand_new_cleared,
removal_relabelled, files_ticked), each a read of a few files or none, skip the queue (queue=False), and the switch takes about as
long as before them. The read of the copy buttons of "In Exact invoeren" (copies_opened), which the switch shares since
16 November, skips it as well.
Since 16 November seventeen listeners that the switch had before skip the queue too, each a relabel or a read of the aid's own files
that asks Microsoft nothing: of this tab relabel, the relabel of the names of the tabs "Beoordelen" and "Instellingen", strip_ticked,
queue_ticked and failed_relabel; of "In Exact invoeren" hand_relabel, done_opened and pricelists_opened; pricelist_relabel;
files_relabel; buyer_relabel; and of "Koppeling met Exact" exact_relabel, exact_numbers_relabel, export_relabel, articles_relabel,
tryout_relabel and tryout_cart_relabel. A listener is bound once, so strip_ticked, queue_ticked, done_opened and pricelists_opened
skip the queue on their other triggers as well (the page load, the timer, the tab selected, "Lijst vernieuwen"); the read of
done_opened after a press of the tab keeps it. The clear of the answer of a close (close_answer_cleared), added on 16 November
so that the answer does not keep the language it was given in, skips it too; it is bound first of the switch's listeners that
skip the queue, so that a close pressed during a switch is not answered before the clear and then wiped by it. Seven of the thirty-one stay on the queue: the
rendering of the decision rows, which the page library binds itself, the settings tab's own three (settings_relabel, sections_relabelled, the name of "Postvak en AI") and
the three of that section (reader_shown, ai_relabel, extension_code_relabel). A listener that skips the queue is answered in one
request, in about a hundredth of a second; after each answer the browser takes its own time before it sends the next request,
about 0.16 seconds, so the switch stays slower than one press should be. Measured on 16 November in headless Chromium, on fresh
pages of the made-up demo with a case open, five each: the first switch took 8.1 to 8.3 seconds before (the medians of two runs)
and 6.0 to 6.1 seconds after, a second switch on the same page 11.0 to 11.7 seconds before and 7.8 to 7.9 seconds after; with no
case chosen the first switch took 5.3 seconds before and 4.5 seconds after. Each further switch on one page takes longer than the
one before it, before and after alike: four in a row took 7.7, 10.0, 12.0 and 13.3 seconds before and 5.7, 8.3, 10.8 and 11.7
seconds after.

Above the tabs, the head of the page (the Row page-head) names the tool, "Inkoopassistent" in both languages, as the page's one h1
(its class page-title) and as the title of the browser's tab, and holds the language switch (its class language-switch), which the
style rules of aid/review/look.py show on the right as the pair "Nederlands" and "English". The switch keeps its label "Taal" for a
screen reader, which reads it, but the page does not show it. Since the settings redesign of 3 December 2026 the head is one bar of
56 px into whose line the style rules draw the page's tabs, and it holds two more blocks before the switch: the chip "Proefstand
aan" (test-mode-chip), shown while the test mode is on, and a hidden style element (settings-rail-style) that holds the words of
the rail of the settings tab; both are filled by rail_filled of _settings_tab (aid/review/rail.py), bound in build_app. Round 2 of
the redesign (plan of 4 December 2026, Task 5) adds a third, the hidden style element of the drop zones' words (files-words),
filled by files_words_styled of _files_tab; it stands in the head, since the page library builds a tab's content only once the
tab is opened, and it is not made on a public share link nor without a settings file, where no tab offers a drop zone.

The page has six tabs in one gr.Tabs (its class page-tabs), each with an id: "Beoordelen" (REVIEW_TAB, "beoordelen"), "In Exact
invoeren" (hand_list.TAB, "invoeren"), "Overzicht" (overview_tab.TAB, "overzicht"), "Prijslijst" (pricelist_page.TAB, "prijslijst"),
"Bestanden" (FILES_TAB, "bestanden") and "Instellingen" (SETTINGS_TAB, "instellingen"). The query tab=invoeren, the link of the digest's
line of the changes to enter (aid/notify.py, list_link), selects the second tab when the page opens; any other value of tab selects nothing.

The tab "In Exact invoeren" lists what the buyer enters in Exact by hand: the open changes of <cases_root>/prepared
(aid/execution/by_hand.py), as aid/review/hand_list.py shows them: the rows of the purchase orders, by order, each named
"Inkooporder 250108 (S08), regel 1 (KM-0801): prijs 12,50 → 12,70", and after them the article prices, each named "artikel KM-0801:
nieuwe inkoopprijs 12,70 (geen vorige prijs in deze wijziging)". Its label is "In Exact invoeren (3)" with the number of open changes, without a number when none is
open, and "In Exact invoeren (?)" while the list cannot be read. Its controls are fixed, none made in a rendered function and every
button outside the rows, so that each handler is one of the page's functions (the tests find them by name): the intro, with under it
the line of the test mode while the setting test_mode is true ("Proefstand: voer deze wijzigingen alleen in het test-Exact in."), the
hint of each order above the authorization, "Er is niets in te voeren." when nothing is open and how many lines of the list could not
be read, and "Lijst vernieuwen" beside it; "Alles selecteren" and "Selectie wissen", which tick every row or none in the browser;
"In Exact invoeren", the one filled button of the tab, and "Niet invoeren", which mark the ticked changes as entered or as dropped
(changes_entered, changes_dropped), with right under
them the note of what a press of the list did ("Selecteer eerst één of meer regels." when nothing is ticked or chosen, and "Er is niets
genoteerd: ..." when no ticked row was still open; either way nothing is written), in one column (hand-actions) that the page's style
keeps at the top of the window while the list scrolls; one group of tick boxes with every open change, one under the other (a style
rule given to the page in the head of an HTML block, for the group's class "hand-rows"), so that the rows of one order stand together;
behind each row its copy buttons, "Kopieer 250108", "Kopieer KM-0801" and "Kopieer 12,70", which copy the order number, the article
code and the new value for pasting into Exact and tick nothing: the tab gives them in a hidden element in the column of the two
buttons (hand-copy: _copy_data, read by copies_opened with the list and after each press), the page's load script draws them and
copies (PAGE_JS of aid/review/look.py), and the line under those two buttons, which stays in view, says what a press copied,
"Gekopieerd: 12,70", while the pressed button itself reads "Gekopieerd" for a moment (no second pair under the rows: the pair above
stays in view, and a list without a row is not drawn as an empty bar); the dropdown "Inkooporder of artikelprijzen"
with "Groep invoeren" (block_entered), which marks the changes of the block chosen as the page showed them when the list
was last read (kept per block in a gr.State that each read fills, with the dropdown's choices), each only while it is open, so that a
change prepared after that read stays on the list; and under it, shown only while a price list has article prices to enter, the
dropdown "Prijslijst" with those price lists, the newest first (hand_list.price_lists), and "Prijslijst invoeren"
(pricelist_entered), which marks the article prices of the list chosen as the page showed them when its price lists
were last read (pricelists_opened, which reads them when the list is read and after each press of the tab), each only while it is
open.
The list is read again (list_opened) when the page loads, when the tab is selected and with "Lijst vernieuwen", and after each press.
After a close on the tab "Beoordelen" and after "Op de lijst In Exact invoeren zetten" of the tab "Prijslijst" the tab's label is
read again at once, and nothing else of the tab (hand_label_read, which _hand_tab returns for them).
The page's timer gives the tab its label again every TICK_SECONDS seconds (hand_label_ticked), from a read of the list that writes
nothing and gives neither the rows, the note nor the blocks, so that what the buyer ticked stays as it is; when changes came in that
the list on screen does not hold (none of their entry ids stands in a row the last read showed), a line under the intro says how
many ("Er zijn 2 nieuwe wijzigingen bijgekomen: druk op Lijst vernieuwen."), which goes when the list on screen is read again: the
tab selected, "Lijst vernieuwen", the language switch and each press of the tab (hand_new_cleared).
With the switch hand_helpers on (aid/settings.py, the settings tab "Extra functies") the table of the open changes, the choice of a group
and the table of the confirmations give way to one list of blocks, one per order (aid/review/order_blocks.py draws it in the table's
place, hand_table_drawn gives it; its style and script are in aid/review/order_blocks_look.py): the steps of a block are ticked
through the same hidden group, the two steps of a confirmation (attaching it, setting the status) with the values "attach:<entry id>"
and "status:<entry id>", marked in <cases_root>/prepared/attach_marks.jsonl (aid/execution/attach_marks.py), never in marks.jsonl. The
tab's label counts the open changes and the open steps; the handled rows hold the ticked steps; the ready PDFs are kept in
<cases_root>/prepared/bijvoegen (aid/execution/attach_folder.py, brought in line whenever the blocks are drawn and by the runner),
"Map openen" opens it on Windows (folder_opened); "Laatste keer terugnemen" (last_undone) takes back what the last press of
this browser session wrote (marked keeps it in last_pressed), by reopen for a change and attach_marks.reopen for a step.
A press marks all its rows with one read and one write (by_hand.mark_many, attach_marks.tick) and names every ticked row it did not
note, with what stands now (aid/review/hand_missed.py). The page's script sets the hidden group to the whole list of ticked values in
one event, through the hidden text box hand-rows-set.
A mark is a line of <cases_root>/prepared/marks.jsonl, at the time of the clock of the page's Deps; nothing else is written, so a
case's result, its write log, its dispositions and prepared_changes.csv stay as they are. A list that cannot be read (another program
holds a file of it, or any other error) leaves the rows as they were, with the label "In Exact invoeren (?)" and the note "Dit is niet
gelukt (<the class of the error>).", as the settings tab says it; a list that cannot be understood (by_hand.ListUnread: the file
was saved outside the aid and lost the writer's columns) has a sentence of its own in place of that note, which names no class
and says whom to tell. On a public share link and without a settings file the tab offers
nothing, as the settings tab does. The review tab's own list of writes to undo is not this list: it offers writes made in a system.
An undo of such a write that the page's writer only prepares is not undone in Exact: the page then says, as the tab does for a
put-back (below), "Nog niet teruggedraaid in Exact. Op de lijst staat nu: ...", never "Ongedaan gemaakt".

The button into Exact. The tab has one more button only when build_app is given a route into Exact (its argument route; the review
command gives it the route of route_for of aid/execution/exact_route.py when there is one, and there is none in this version, so
that the page shows none of what follows and is as described above, control for control): "Aangevinkte regels in Exact zetten" (changes_written), first in the row of
buttons above the list and then the one filled button of the tab, beside the two buttons for what the buyer enters themselves, with
"De assistent zet alleen iets in Exact als u daarom vraagt. ..." in the place of the intro. A press takes the ticked rows one at a
time, under a lock of the page's own (held for a row from its checks to its mark, the route's call included, so that a slow route
makes a press in another browser tab wait), and for each reads the settings file and the list again: it sends nothing more once the
settings file cannot be read at that moment (as a close's sending, _Live; the settings and whether they could be read come from one
look, _Live.look), the test mode is off, the route's target is not "test" or the route is not available, and the note says why,
judged before the row's own reads and again as the last step before its attempt is logged (available() counts only when it returns
True, in both; the last check, write_gate, asks it first, then judges the settings, reading the settings file itself as well, and
reads the target once, after them, the one both lines of the route's log name); it passes a row over unless the change that holds
the row's first entry id is still open with the same entry ids, of a kind of the
list, with one number or one day as its new value (hand_list.one_value) in the normal form of the aid's own writers
(exact_route.sendable), not of a try-out document, as the list read it nor as the documents of its cases read at the press
(mark_for_writing of aid/tryout_mark.py: a case that cannot be read, or whose folder is gone, may be a try-out's, and a price list,
told by its case id, is none), and not kept off (exact_route.doubt_of: a write in doubt from an earlier press, a verified write whose
row was not ticked off, or a put-back, which the button never writes: a change that holds an undo row, linked to the change it puts
back or not, judged by the rows of the change as prepared_changes.csv reads at the press (an entry id on more than one line counting
as an undo row), or one with an entry whose row that read does not give). Every one of these checks comes before the attempt is
logged. It appends the attempt to the route's log,
<cases_root>/prepared/exact_writes.jsonl, before the call, and sends nothing when that fails; it gives the route a copy of the change,
and takes a write that raises, or that gives no Outcome or one that does not validate again, as not_known; it appends the outcome
after the call, and marks the change "entered" by "exact" only after a verified write whose outcome line is in the log (a row whose
outcome line cannot be appended counts as not sure, whatever the route answered: its attempt stands for a write in doubt), saying so
when that mark writes nothing (the row was no longer open: a newer change of its line or article stands open on the list and asks
another value, or another browser tab ticked it, or a case withdrew it) or the file of the marks is held. The
note counts what became of the rows ("1 wijziging in Exact gezet.", in Exact but not ticked off, in Exact while a newer change asks
another value, not put in, not sure, handed over, passed over); an error nobody foresaw at one row keeps those counts and ends the
note with a sentence of its own. The ticked rows still listed stay ticked, but the rows the press left in doubt (not sure, handed
over, or passed over because an earlier press left them in doubt), so that "In Exact invoeren" beside the button
cannot tick them off before the buyer looked in Exact; a row that the button keeps off carries a note of why (a write in doubt, to
look in Exact; a write in Exact not ticked off, to tick it off, without the note of a print that ended an earlier tick of the row,
and with what a print shows only when the store was given that print after the write;
a put-back, to enter it by hand, with what the route read in Exact before the aid's write when the change put back is still marked
entered by the aid and that is not the put-back's value), and the route's own reason is never shown. The press is followed by the reads that
follow every press of the tab (done_opened, pricelists_opened, copies_opened, hand_new_cleared); its label follows the language
switch as the last output of hand_relabel, so that the switch has no listener more; nothing of it is on the timer. Among the handled
changes a change the aid put into Exact reads "(door de assistent in Exact gezet op 18-11-2026)", and "Weer op de lijst zetten"
refuses it ("Deze wijziging heeft de assistent zelf in Exact gezet. Kies Oude waarde op de lijst zetten als de oude waarde terug moet.");
"Oude waarde op de lijst zetten" prepares its old value as a row, as for a tick, and the button never puts a change back: the buyer enters
every put-back, and its row says so, naming what the route read in Exact before the aid's write when the change put back is still
marked entered by the aid and that is not the put-back's value (the note of Terugdraaien names it too). A newer print of the order that ends a tick
the aid made says that the assistant put the change into Exact ("De assistent zette dit in Exact, maar de inkooporder die daarna
binnenkwam toont 12,50. ...").

Under the list the tab has two sections, fixed controls as well (aid/review/hand_list.py makes what they show). First, a task of
every day, "Bevestigingen om bij te voegen" lists the confirmations to attach in Exact, under a line that counts them and says what to
do ("2 bevestigingen van de laatste 7 dagen: voeg ze in Exact bij en zet de status op Bevestigd."), each with whether the status is to
be set to Bevestigd as well; it shows nothing when there is none. Last, "Afgehandeld in de laatste 14 dagen" lists the changes
entered, seen or dropped in that time, the newest first, each with how the aid knows it ("(door u afgevinkt op 18-11-2026)",
"(gezien in versie 2 van de inkooporder)", "(gezien in een export uit Exact)", "(niet ingevoerd, op 18-11-2026)"); under it the
dropdown "Afgehandelde wijziging" with the same changes, "Weer op de lijst zetten" (change_reopened), which takes back a tick or a
drop of the buyer's own (the mark reopened) but not a change the aid saw, nor one that was put back ("Deze wijziging is
teruggedraaid; zij komt niet terug op de lijst."), and "Oude waarde op de lijst zetten" (change_put_back), which prepares the old value as a
change to enter (hand_list.take_back), and a note of what a press did; with nothing chosen either button says "Kies eerst een
wijziging bij Afgehandelde wijziging." and writes nothing. Both sections are read again (done_opened) when the page loads, when the
tab is selected, with "Lijst vernieuwen", when the language switches and after each press of the list's buttons; the two buttons
show the list and the sections again.

The tab "Overzicht" (aid/review/overview_tab.py builds it, aid/review/overview.py draws it, aid/unconfirmed.py and aid/changed_orders.py
give its lists) shows what still waits for the buyer: the orders without a confirmation and the orders that changed after it, each line
opening on a press into the e-mail to the supplier, to copy or to open in the buyer's own mail program (the assistant sends none of these
messages), with the buyer's notes on it ("Ik heb deze verstuurd", "Geen bevestiging nodig", "Gezien", "Weer tonen") and a fold that leaves
out the orders sent before a day. It is read when the tab is opened and never at the start of the page, a part that fails shows one line, and
its label counts the orders that wait ("Overzicht (4)"). Above the two lists it finds a case of any age again (aid/review/overview_find.py:
the case file of a pressed result, and for a case that "Beoordelen" has open the way to it there), and under them it suggests a fixed rule
for what the buyer keeps deciding the same way (aid/review/overview_habits.py) and has two closed folds that count what the assistant did
and the figures per supplier (aid/review/overview_figures.py). The module docstring of
aid/review/overview_tab.py has the rest.

The tab "Prijslijst" (_pricelist_tab; aid/review/pricelist_page.py has what it shows and writes, aid/pricelist.py the article prices)
compares a supplier's price list with the purchase prices that Exact holds, and puts what changes on the list "In Exact invoeren"; the
aid changes nothing in Exact. Its controls are fixed. While the columns of the export of articles are not set (the setting
article_columns, read as the settings file is now), it shows one sentence and nothing else: "De kolommen van de export van de
artikelen zijn nog niet ingesteld. ...". Else, top to bottom: the introduction; "Leverancier", a dropdown of the suppliers with stored
prices in which a new name can be typed (a name is taken without the spaces around it, and one that differs from a stored name in
capitals or spaces only is that supplier), with "Inkoopprijzen van deze leverancier weghalen" beside it, small, which only asks
(remove_asked): right under that row a question says how many stored prices of which supplier go ("De 12 opgeslagen inkoopprijzen
van S08 worden weggehaald. De lijst In Exact invoeren blijft zoals hij is."), with "Ja, weghalen" (prices_removed), which takes the
stored prices and the kept columns of that supplier away, whole or not at all, and no row of the list (a supplier given under two
spellings), and "Niet weghalen" (remove_kept), which closes the question as another supplier chosen does; the answer of a removal
stands under that row (removal_shown), never with the note of the export far lower; the state of the supplier's stored prices
("Inkoopprijzen van S01 opgenomen op ... uit
...: 12 artikelen.", that none are filed yet, or "Kies eerst een leverancier."); the field "Export van de artikelen uit Exact (Excel
of csv)" with "Inkoopprijzen opnemen" (prices_filed), active only while a file is chosen, which stores the export's prices for its
supplier (store_current: the supplier the export's supplier column names, else the supplier chosen, without whom nothing is stored)
and leaves every other supplier's prices as they are, and a note of what was stored or why not; and, shown only for a supplier
with stored prices, the price list: the field "Prijslijst (Excel, csv, pdf of scan)", five column fields that offer the titles of the list's
first row and are filled from the columns kept for the supplier, else from the titles that equal the aid's own (pricelist_file_chosen),
under them one line that says to point out the column for what a price is per when the list has one, "Bekijken"
(pricelist_shown), the table of the list's rows with their outcomes, at most 320 px high, the count line, and "Op de lijst In
Exact invoeren zetten" (pricelist_carried_out), which a step of the browser after "Bekijken" brings into view with the count line.
"Bekijken" writes nothing anywhere: it compares the list with the supplier's current prices
(current_prices: the stored prices with every article price entered or seen on the list since) and keeps what it showed in a
gr.State. The press is active only after a view, and a change of the list's file, of the supplier or of a column field ends the
view. It carries out the view the page showed: the changes are prepared through the prepared writer into <cases_root>/prepared and
logged in the price list's own write log, and the list's columns are kept for the supplier beside the stored article prices
(keep_columns of aid/pricelist.py); the tab never writes the settings file. When the list file, the supplier, the columns, the
supplier's current prices or what the list would change is no longer what the view showed (a mark on the list, a newer export,
an export of another supplier that holds one of the list's articles), nothing is carried out and the note says "De gegevens zijn
veranderd sinds u de lijst bekeek. Bekijk de lijst opnieuw."; a view is carried out once, and a press without one changes
nothing. After the press the table is shown again from what the press did, a change that could not be prepared with "niet
gelukt", and the note names the articles of those rows; when the columns could not be kept, or the price list's own write log
could not be written, the changes stand on the list all the same and the note says so after the count. Four kinds of rows the
view shows and the press leaves out (pricelist_page.held_back): a price of an article that another supplier holds too, by its
stored prices or by an open change on the list "In Exact invoeren", whose outcome names that supplier; a price more than three
times as high or as low as the purchase price in Exact; a price that the list holds as ticked after the supplier's export; and a
price that the buyer took off the list. So what the view shows as changing, the press puts on the list. When a row kept off the
list leaves an older price of the same supplier's earlier list on the list, the count line and the note name its article
(pricelist_page.older_asked). Before that, both name the articles of the rows whose outcome is "artikel niet bekend in Exact",
for the buyer to look them up in Exact and add a new one himself (pricelist_page.unknown_line). A change that the list holds as entered from before the supplier's newer export is asked again by
the press (pricelist_page.ask_again). A supplier's name of more than 100 characters, or with a line
break or a control character, is refused wherever the tab takes one. Both file fields, 64 px high, take any file, so that the page
library refuses none in its own words: a file of another type, an empty file, a workbook with more than one visible sheet with data (one
sheet is read, the one the buyer sees), a CSV file with a row that holds more cells than its row of titles, a price list with a
heading above its titles, an export whose columns are not those set, an export that gave no article and a file that cannot be
read are each named by a sentence, the file's name shown as it is (_literal), and one press stores one export, as one press of the tab
"Bestanden" gives one file. A stored file
of article prices that cannot be read is nothing stored, and the notice at the top says so. The tab is filled (pricelist_opened) when
the page loads and each time it is selected, and the language switch relabels it (pricelist_relabel), emptying the notes, the table
and the view. On a public share link and without a settings file the tab offers nothing, as the settings tab does. Under the
introduction a block (pricelist_record_shown, pricelist_page.record_text) names the price lists whose prices still wait on the list
"In Exact invoeren", the suppliers with purchase prices that have no price list put on the list this year, and the comparisons saved
last; it is read when the page loads, when the tab is selected, when the language switches and after an export is filed, a
supplier's prices are removed and a list is put on the list. The press saves and logs its comparison (note_compared of
aid/pricelist.py), also one that puts no price on the list; when that fails, the note says so after the count. Under the hint of the
column fields a line (pricelist_tier_shown, pricelist_page.tier_line) names the price column kept for the supplier, the choice of a
list with several price columns; it is read when the page loads, the tab is selected, another supplier is chosen, the language
switches and after a press. With round 2's two columns the introduction and the block stand together at the top of the right column
(pricelist-aside), and from a window of 1100 px wide the line of the price column stands in that column too, above the comparison
(OTHER_CSS), so that the steps at the left keep the height they had.

The tab "Bestanden" (_files_tab; aid/review/intake.py has what it shows and writes) takes a file that does not come in by itself: the
title "Een bestand aan de assistent geven", an intro that names the export from Exact only while the export's columns are set
(export_columns, read as the settings file is now), the upload field "Kies een bestand", which takes any file, so that the page library
refuses none in its own words (its drop zone 120 px high), and "Aan de assistent geven" (file_given), active only while a file is
chosen (file_chosen), which puts the file into the watched folder of the settings through intake.accept, the only file it writes, and
says so ("... is aangenomen. De assistent leest het bij de volgende ronde, binnen een minuut; wat ermee gebeurt, komt dan vanzelf in
Laatst verwerkt.") or why not, in a sentence of its own for a type the scan does not read, a spreadsheet while the export's columns
are not set and an empty file, with the file's name shown as it is (_literal: no mark of it is read as Markdown or HTML); the field
is emptied after each press. One press gives one file: a second press with the same upload (a double click) or with the field the
press before it emptied changes nothing, its note included; a press without a file when none came before it says "Kies eerst een
bestand.". What the tab keeps for the session (a gr.State) is the upload given last and whether the note says that the list failed.
Under it, "Laatst verwerkt" with "Lijst vernieuwen" and a table of the last lines of <cases_root>/intake.jsonl, the newest first: the
time ("12-11-2026 18:48"), the file and what the runner did with it, each outcome by its fixed label and never an error's text, and
behind a line that opened a case what the case is now ("Zaak geopend voor inkooporder 250105. Nu: mislukt.", intake.rows), read again
(files_opened) when the page loads, when the tab is selected and with "Lijst vernieuwen", and after each press. The page's timer reads
the table again every TICK_SECONDS seconds (files_ticked), so that what the runner did with a file shows without a press; that
handler runs with every other read of the table as well, and shows the table while it has a line and in its place a sentence while
it has none ("Nog geen bestanden verwerkt. Wat de assistent met een bestand doet, komt hier vanzelf."). It gives neither the field,
the note nor what the tab keeps, and writes nothing. An intake file that cannot be read leaves the table as it was, with "Dit is niet
gelukt (<the class of the error>).", which the next read of files_opened that succeeds clears. The language switch relabels the tab
(files_relabel) and clears the note; while the intake file cannot be read the table stays as it was, in the language it was read in,
and the note says so. On a public share link and without a settings file the tab offers nothing, as the settings tab does, and
nothing of it is on the timer.

The settings tab ("Instellingen") holds, under the line of a settings file that cannot be read (below), its five sections in a gr.Tabs
of its own (settings-sections), the buyer's things first and the installer's after (finding 7 of the owner's test): "Uw regels" (its
id "regels"), chosen when the page opens, "Leveranciers" ("leveranciers"), "Postvak en AI" ("koppelingen"), "Koppeling met Exact"
("exact", with the block's id exact-block) and "Stand van de assistent" ("assistent"). A click on a section's name opens it, and so
does the button beside the strip of the tab "Beoordelen" for the section that handles the problem it names (strip_acted, _SECTIONS);
the language switch relabels the five. Since the settings redesign of 3 December 2026 the style rules draw the list of the five as a
rail beside the open section (RAIL_CSS of aid/review/look.py), in three groups, "Dagelijks", "Inrichting" and "Stand", with the
number of suppliers beside "Leveranciers" and under "Postvak en AI", "Koppeling met Exact" and "Stand van de assistent" an icon and
a word of their state ("Verbonden", "1 van 3 ingesteld", "Loopt"); these words are generated content of the hidden style element of
the head (rail_filled, rail_facts and aid/review/rail.py), read again at the load, at the tab's select, at the language switch, at
the page's timer and after each save that changes them, and the load script gives both tab lists one stop of the Tab key and the
arrow keys. Each save of the tab names what it saves: "Regels opslaan", "Leverancier opslaan", "Postvak
opslaan", "Opmaak opslaan", "Nummerherkenning opslaan", "Exportkolommen opslaan" and "Artikelkolommen opslaan". "Uw regels" shows the
buyer's settings as a form (aid/review/buyer_settings.py has what it shows and writes): in four groups, each field with its label and
a help text that says what the rule does, without a rule code or a setting's name: "Wat de assistent zelf mag afhandelen" (the two
price thresholds, the days a delivery date may pass the supplier's lead time, the tick that always takes the delivery date over (P26),
the first cases of a supplier that always come to the buyer), "Vragen aan leveranciers" (the wait for an answer, the tick that sends a
question without an address to the sender of the e-mail (P26), the name under the messages), "Dagoverzicht en taal" (daily at a time or
after every case, the time, the buyer's address, in the test mode the owner's own addresses, the language) and "Fiattering" (the
approver's address, and a line that the limit itself is set at the installation), under "Regels opslaan". The field of the own
addresses stands in a part of its own (settings-own-addresses) that shows only while the file's test mode is on: the fill gives its
visibility (buyer_opened), and so does choosing the section "Uw regels" (own_part_shown), since the switch of the test mode stands
in the section "Koppeling met Exact"; a hidden field keeps what was typed into it, and a save while the file's test mode is off
neither reads nor writes it (save_buyer). Above the four groups stands the control "Uiterlijk", which chooses the look of the page in
this browser (aid/review/looks.py) and writes nothing into the settings file.
"Leveranciers", whose label names it in place of its heading, which stays hidden: a table of every supplier the seven supplier
settings name, and a form for one supplier, chosen from a dropdown, which fills the form, or added with its choice "Leverancier
toevoegen", with "Leverancier opslaan" and "Leverancier verwijderen". Since the settings redesign of 3 December 2026 (Task 4) the
buyer sees the table as a small piece of HTML (suppliers-table, suppliers_table_html), with a search on name and address above it
and a count, and the form of one supplier beside it as one column under its title; a click on a row, or Enter on its name, puts
the supplier into the dropdown, whose change fills the form as before. The dropdown and the table of today stay in the page, hidden
by a class, as the carriers of what the handlers of today show (_suppliers_wired). "Leverancier toevoegen" stands at the top right
and empties the form. "Leverancier verwijderen", shown while a supplier is chosen, asks first, in place ("S02 verwijderen? ..."):
only the button of the question, "Verwijderen", removes, and "Laten staan" closes the question.

The form shows the file, and a save writes only what the buyer changed. The fourteen fields, the table and the dropdown are filled
from the settings file when the page loads and each time the settings tab is selected (buyer_opened), so that a change made in the
file by hand or from another browser tab shows. Two states of the page keep what the forms were filled with: the fourteen texts,
and the supplier form with the supplier it was filled for. "Regels opslaan" writes the fields whose text differs from the text the form
was filled with, and no other: a field the buyer changed wins over a change made in the file meanwhile, a field he did not touch
is never written and not checked, and with no field changed nothing is written and the file keeps its modification time. A
refused field writes nothing and is named by its label with its problem ("1.000" for a thousand is refused: a percentage and an
amount take two decimals at most). After a save the fields show the values as the file now holds them. A supplier save builds
the seven supplier settings from the file as update_settings_file reads it inside its lock (aid/settings.py), so that two saves
pressed at the same moment both land, and changes of a listed supplier only the values the buyer changed; a listed supplier's name
is used as the file has it (also when another browser tab took the supplier out of the file meanwhile, so that the save adds it
again under that name), a typed name trimmed. Three saves of a supplier write nothing and say why: a typed name that is
listed already (the buyer is told to choose that supplier in the list), a new supplier with a name and nothing else, and a listed
one with nothing changed. When the page no longer knows what a form was filled with (the page was started again while a browser
tab stayed open), it fills the form again from the file and writes nothing. The note of a supplier save is no output of the
dropdown's change, which a save causes itself: only the buyer's own choice in the dropdown (its input event) clears it.

When the settings file cannot be read (it is missing, locked, no JSON, or holds a value the settings refuse), the tab shows one
fixed line at its top that says so, naming the fields (a field of the tab by its label, any other setting by its name) and never a
value; the form then shows the settings in use, those the page's own actions run with, and every save of the tab (the main one,
the suppliers', the one of the purchase order's layout, the one of the export's columns, the mailbox's and the reader's) refuses with
that line and writes nothing, the one of the columns of the export of articles included.
The page's own actions (a close, an undo) use the settings a save wrote at once, and the settings of the file whenever the file
changed on disk, looked at by its modification time when the review tab opens or shows a case, before a close or an undo, and each
time the settings tab reads the file (_Live); a file that became invalid keeps the settings in use. The authorization limit, the
folders, the SMTP server, the tokens and the reserved precheck_suppliers are not on the tab: they are set at the installation. The
three keys of a write route into Exact (exact_base_url, exact_endpoints, exact_fields) are not on it either: no command builds
that route, and a file in which exact_base_url is set is not used, which the tab says with a line of its own
("settings_file_write_route").

The mailer of a close. A page built with `environ` (the review command gives it the environment of its process) sends the questions
and the requests of a close the way the runner sends its own: for each close it makes the mailer that the setting send_via names,
with mailer_of of aid/messaging/microsoft_mailer.py, the one builder the runner makes its mailer with, from the settings as they are
at that close, the clock of the page's Deps and the Microsoft account of the settings' tenant and client, the one the settings tab
signs in with. So a sign-in or a save on the settings tab counts for the next close, without a restart. In the test mode the
mailer of each close carries the guard of the test mode, as the runner's does (mailer_of; OwnOnly of aid/messaging): a question or
a request whose To or Cc holds an address that is not one of the owner's own is neither sent nor written. A message that is not
sent leaves the case in review with a review item of its own, as the close records it (aid/review/close.py), and close_text says
"Een bericht is niet verzonden; de zaak blijft ter beoordeling." and then the kind of its cause with what to do, by a fixed
sentence that holds no address and no text of a server: the sign-in has lapsed; the mailbox or the mail server was not reached,
or refused the message; no mailbox is connected, or the mail server's password is not set (the settings name a way to send that
is not there: nothing is written as a file in its place); an address of the message is not one of the owner's own while the
test mode is on; the case's document cannot be read at that moment; or the settings file cannot be read at that moment, in which
case the page sends nothing rather than by the settings it read before (_Live.sending). With send_via "file", the owner's choice
for a run in which nothing may leave, the message is written to <cases_root>/outbox and counts as asked, and close_text says so after
the status, with the folder the mailer writes into: "Het bericht is niet verstuurd maar als bestand klaargezet (cases/outbox): de
instellingen laten berichten als bestand schrijven." A message whose hand-over the mailbox did not confirm counts as asked, and
close_text says to look in Sent items. A page built without `environ` (a test's, the notebook's) keeps the mailer of the Deps it was
given, and so does a page on a public share link, which never makes a mailer: it is for the made-up set only. Nothing about a case
made from a try-out document is sent by either: the close asks no mailer for it (aid/tryout_mark.py).

What the page says after a close stays on the screen. A close that takes the case out of the review empties the case list, and
that change runs the function that shows the chosen case (show): with no case chosen it leaves the status line alone.

The choices shown. The radios of a case show the decisions that stand on its items (standing_decisions of aid/review/close.py):
the last decision of each item, without a "Leverancier vragen" whose question has ended (answered, bounced, or without an answer
in time), also one chosen again while that question was out. Such an item shows no choice, and what the buyer chooses then is a new
decision, also "Leverancier vragen" again. "Leverancier vragen" is offered on an item with a finding, and on the item of a bounce
or a silence of a question the run asked itself ("Bericht kwam terug", "Geen antwoord binnen de wachttijd"), where it asks that
question again (the state's "again", ruling C4 of the clean-up of Task 44).

The section "Koppeling met Exact", after "Postvak en AI", holds the block of the connection to Exact (aid/review/exact_settings.py
has what it shows and writes; _exact_section builds it). It shows the state of the
connection ("Stand van de koppeling": whether the layout of the purchase order is set, the POs the aid knows and the one filed last,
whether the columns of the export are set, when the last export was filed, the files of the watched folder it could not read, and the
number of cases that wait for their PO), read again with "Stand vernieuwen" and each time the tab is selected. Its part 1,
"1. Inkooporders die Exact per e-mail stuurt (pdf)", sets the layout of the PO PDF that Exact e-mails and the senders of those e-mails
(the settings po_layout and po_senders) from one sample PDF of the company's own purchase order. Choosing the sample shows its first
page line by line, the first PAGE_LINES lines with a line under the table when the page has more; "Kopregel zoeken" finds the title row
by one of its words and shows, for each of its words, one of SLOTS dropdowns made once, labelled with the word; "Testen" reads the
sample with the layout of the form and writes nothing; "Opmaak opslaan" reads it the same way and writes the two settings with
update_settings_file, or writes nothing and names each problem. Both show the reading below: the header values and the order lines as
two tables, and a line for each problem and each warning of the reader, never the total or the authorization limit; the summary above
the tables only when there is no problem. The sample field takes any file, so that the page library refuses none in its own words: a
file that is no PDF by its name, and a sample that cannot be opened, are each named by a sentence of their own in each of them. The sample
is read where the page library put it when it was chosen, its temporary folder (GRADIO_TEMP_DIR, which the review command sets to
<cases_root>/tmp, aid/review/__main__.py), and is copied nowhere; nothing is filed from it. The block is filled from the settings file
when the page loads and each time the tab is selected, so that it opens with the saved layout and senders (a saved title row of more
than SLOTS words, which the form cannot show, is left out with a line that says so), and keeps what it was filled with: a save from a
form whose two settings the file no longer holds, because another browser tab saved meanwhile, writes nothing and says so. At the end
of part 1 two fields set how a confirmation's PO number is found, the setting po_number_pattern (pattern_from and pattern_parts of
aid/review/exact_settings.py): the words after which suppliers print it, and the fewest and the most digits, with "Nummerherkenning
opslaan", under a heading of their own ("Hoe de assistent het inkoopordernummer op een orderbevestiging vindt"), so that they do not
read as part of the reading of the sample above them. They are filled from the file at the load and at each select of the tab, a
pattern of another form as empty fields with "eigen patroon (in het instellingenbestand)" standing in the field of the words, and a
gr.State keeps the pattern they were filled with. The save writes po_number_pattern and nothing else through update_settings_file: fields as they were filled write nothing, so an
own pattern is left alone while they are empty; a refused field writes nothing and is named by its label with its problem; and a file
whose pattern changed after the fill writes nothing and gives the fields' own note ("Niet opgeslagen: de nummerherkenning is intussen
op een andere plek gewijzigd. ...").

Its part 2, "2. Inkooporders als export uit Exact (voor de controle voor het bestellen)" (_export_part), sets the export of order lines
that a cart is checked against before ordering, from one sample export of the company, an .xlsx or .csv file: the column of each field
(the setting export_columns), the convention of the numbers written as text (export_decimal_comma) and the tick that the PO number
stands on the first line of each PO only (export_fill_down). Choosing the sample shows its first rows, each with its row number, and
fills "Rij met de kolomnamen" with the row found and one dropdown for each field of EXPORT_FORM with the titles of that row beside
"(staat niet in het bestand)"; a column chosen before stays chosen. Typing another row offers that row's titles; the row field has no
minimum, and an empty field, 0 or a negative number lets the row be found again. One read of the sample gives its first rows and its
titles, and is kept for the same file (its path, size and modification time) and row, so that a select of the settings tab or a
language switch reads the sample no more. "Testen" reads the sample once with the three settings of the form and writes nothing;
"Exportkolommen opslaan" reads it the same way and writes the three with update_settings_file, or writes nothing and names each
problem. Both show
below the buttons what the trial read says and the lines of the first order and, with two orders or more, of the last order: the order
of the file's last order line, where with the tick a total row at the end of the file joins, and the PO the file names last when that
is yet another (exact_settings.export_lines). The sample field takes any file, so that the page library refuses none in its own words:
a file that the export reader refuses as a whole (another type than .xlsx and .csv included), or that cannot be opened, is named by a
sentence of its own, and the sample is read where the page library put it, as in part 1. The part is filled from the settings file when
the page loads and each time the tab is selected, also without a sample (the dropdowns then hold the saved titles), and keeps what it
was filled with: a save from a form whose three settings the file no longer holds writes nothing and says so.

Its part 3, "3. Inkoopprijzen van artikelen als export uit Exact (voor de prijslijst)" (_articles_part), sets the export of a
supplier's articles that the tab "Prijslijst" takes, from one sample of it, as part 2 sets the export of order lines: the column of
the item code, of the purchase price and, when the export names the supplier of each row, of the supplier (the setting
article_columns), and the convention of the numbers written as text (article_decimal_comma). Choosing the sample shows its first rows
and fills "Rij met de kolomnamen" and the three dropdowns with the titles of that row, as in part 2; of a workbook the one sheet
the buyer sees is read, as the tab "Prijslijst" reads the export itself, and a workbook with more than one visible sheet with
data is refused by the names of those sheets. "Testen" (articles_tested) reads
the sample once with the two settings of the form and writes nothing; "Artikelkolommen opslaan" (articles_saved) reads it the same
way and writes
the two with update_settings_file, or writes nothing and names each problem. It stores no price: the export itself is given on the
tab "Prijslijst". Both show what the trial read says ("12 artikelen gelezen; 3 rijen overgeslagen (zonder artikelcode: 2, prijs niet
te lezen: 1).", a count of one in the singular) and a table of the first articles as read. The part is filled from the settings file
when the page loads and each time the tab is selected, and a save from a form whose two settings the file no longer holds writes
nothing and says so, as in part 2.

The block ends with the part "Proefdraaien met een inkooporder uit Exact" (_tryout_section; aid/tryout.py makes the try-out): the
switch "Proefstand: de assistent werkt met het test-Exact", which says under its label that switching the test mode off lifts the
guard of the test mode on the mail ("tryout_switch_help"; OwnOnly of aid/messaging), and writes the setting test_mode and nothing
else as soon as the buyer ticks or clears it, but for the reader: cleared while Azure OpenAI or Foundry reads, it writes "parser" as
the reader too, as those two read in the test mode only ("Opgeslagen.", and when it turns the test mode off while the list "In Exact
invoeren" holds changes that only try-out documents asked, how many, to be dropped and not entered in the real Exact) and, as the
block's form, writes nothing when the file no longer holds the value it was filled with (another browser tab, or the file itself,
changed it), filling itself again from the file and saying so in a sentence of its own; and, only while test_mode is true and no
authorization limit is set (offers_tryouts of aid/tryout_mark.py), a try-out confirmation of a purchase order the store knows
("Inkooporder", known_pos, the one filed last first) with one change ("Wat wijkt af?", aid/tryout.py's CHANGES). Otherwise the part
shows one line that says why. Each try-out is read back before it leaves the page (checked_confirmation of aid/tryout.py), and one
that would not read back as the order with the change alone, or whose order the scan would not find, is refused. "Proefbevestiging
maken (pdf)" writes the PDF into a folder of its own in the page library's temporary folder, the one the download is served from, so
that it is the one file written and goes as the library's other temporary files go; "Proefbevestiging direct aan de assistent geven"
puts it into the watched folder of the settings (drop of aid/sources/dropin.py, from a copy under <cases_root>/tmp/work that goes
again at once), for the runner's next pass, and clears the download, as a new choice of the order or of the change by the buyer does,
so that the file offered is always the one of the choice shown. A purchase order that gives no try-out is named by the sentence of
its reason, and nothing is written. The part is filled when the page loads, each time the tab is selected and with the block's "Stand
vernieuwen", which keeps the order chosen while the store knows it; a button pressed with no order chosen fills the dropdown from the
store first and takes the order filed last. The language switch keeps the note that the store knows no purchase order. A try-out's
moment of making, which gives it its date, its title and the time in its file's name, is the clock's of the page's Deps. The note
that answers the two buttons stands right under them (tryout-note), outside the column of the controls (tryout-controls), which is
hidden while the test mode is off, as the note also answers the switch; the download and the cart follow in a second column
(tryout-cart), shown and hidden with the first. The settings redesign puts the switch in the overview of the block and repeats the
note's answer to a toggle right under it there (exact-switch-note), since the part's own view is hidden while the overview shows.

Under the download the part offers a try-out cart for the pre-check in the browser, with a choice of its own under a question of
its own, "Wat wijkt af in de proefwinkelwagen?": "Niets" or the price of the first line 1 percent higher (aid/tryout.py's
CART_CHANGES); the part's introduction says that the assistant makes a made-up cart of the same order. "Proefwinkelwagen maken"
makes the cart page of the order chosen as it stands in the store, which is what a cart is compared with, reads it back
(checked_cart: refused, with the sentence of its reason and nothing written, unless it reads back as the order with the change alone
and the pre-check, asked at that moment, would find its order), writes it as <cases_root>/tryout/<PO number>_<change>.html
(write_cart) and says where to open it: the note holds the link to the page on the capture server of this PC, which serves it while
try-outs are offered (aid/capture_server.py). The moment of making is that of the page's clock, and its day stands on the page.

The review tab answers "Leverancier vragen" on a case made from a try-out document with "Dit is een proefdocument: de assistent stuurt
hierover niets naar een leverancier." (decision_text; decide of aid/review/app.py refuses it), and close_text does not count a message
that the aid does not send about such a case as a message not sent.

The section "Postvak en AI" (its label names no installation, because a sign-in that has lapsed sends the buyer there, as the
digest's two lines say) connects the work mailbox through the buyer's own Microsoft sign-in
(aid/connections/). The part shows its state first: the signed-in account, read from the token cache only, so that opening the tab
asks Microsoft nothing, and under "Stand van het postvak" the state of the trigger, from mailbox_state.json
(aid/sources/microsoft_mail.py), with a sentence of the folder for purchase orders while one is chosen (_orders_text, from
mailbox_orders_state.json: not connected yet, not read yet, or connected since, last read and the purchase orders fetched), its times in
the local time of the PC; both are read when the page loads and again each time the
section is selected (connections_selected). Five numbered steps follow (MAIL_STEPS), each group of buttons with its answer line right under
it (finding 1 of the owner's test): "1. Gegevens van de app-registratie", the Directory (tenant) ID and the Application (client) ID
of the app registration; "2. Aanmelden bij Microsoft", where "Aanmelden bij Microsoft" opens Microsoft's sign-in page in a browser
window on the PC where the page runs, as the tab says, and says that it waits for it, "Aanmelden met een code" shows a code and an
address and then waits until the code has been entered, and "Afmelden" signs out, the three answering on settings-sign-note; "3. Map
van het postvak", the mailbox (empty: the account's own; another mailbox signs in with the shared scopes), the folder, chosen from the
mailbox's folders once signed in ("Mappen ophalen" lists them again, for another mailbox, and a folder listed for another mailbox than
the one in the field is not saved), "Map voor inkooporders", a second folder of the same mailbox that the runner reads for purchase
orders only (typically Verzonden items, when Exact sends the orders through the buyer's own Outlook; sync_orders of
aid/sources/microsoft_mail.py), chosen from the same folders, with the sentence under it that says when to choose it and "Geen map voor
inkooporders" as its first choice, which a sign-out leaves alone, and "Verbinding testen", which shows how many messages the folder
holds and when the newest arrived, and the same of the folder for purchase orders in a paragraph of its own, never a subject or a
sender, or that the sign-in has lapsed (as "Mappen ophalen" does), the two answering on settings-folder-note; "4. Verzenden", how the
aid sends (send_via), and "Postvak opslaan", the one filled button of the part, which validates the eight settings and writes them
into the settings file with update_settings_file (aid/settings.py), and the runner takes them over at its next pass (this part is
filled when the page loads, and its save gives update_settings_file the settings of the mailbox, those of the folder for purchase
orders only when one is chosen or the file holds one, and it writes those that differ from the file's). A folder for purchase orders
without a folder, or the same folder as it, is refused before anything is written, each with a sentence that names the way out
("settings_order_alone", "settings_order_same"). A save that turns the trigger off or names another folder removes the stored
connection (forget_connection), so that a folder connected again later is read from that moment; one that empties the folder for
purchase orders removes its connection and the marks of the messages the two folders used, and one that names another folder for
purchase orders or another mailbox removes its connection (forget_orders); and "5. Documenten lezen", the AI section below.
The tab never shows a token of the sign-in, and an error by its code ("invalid_grant"), its status ("HTTP 404"), its class, a refused
field by its label and a browser sign-in that timed out by a fixed line. A store of the sign-in that the PC refuses is said in words,
with what to do (finding 2 of the owner's test, _refusal_text): a store inside a git work tree by the store's folder and the folder that
holds .git, a store made by another Windows user or in another kind of session by its folder, each shown as it is, and any other failure
to make the account by a fixed line. The refusal of a store inside a git work tree stands on the line under the sign-in buttons before
any press, from the moment the page loads and each time the section is selected (store_checked, which work_tree_refusal tells without making
anything), and so does the refusal of a store of another kind, which making the page's account of the saved IDs tells, as the account line
makes it, while the account line says "Niet aangemeld", so that it stands once; the buttons of the other steps, and the choice of the
reader, then point to that line ("Aanmelden kan niet: onder stap 2, Aanmelden bij Microsoft, staat waarom."). The language switch
relabels the five steps and empties the new answer lines, but for that refusal, which it gives in the language (sections_relabelled).
On a page opened on a public share link the tab says only "Niet beschikbaar op een openbare link" and offers nothing, no folder
included, and on a page built without its settings file (the Colab notebook) it offers nothing either.

In the settings redesign (plan of 3 December 2026, Task 5) the part reads as its introduction, three status rows (mailbox-status:
"Postvak" in the words and tone of the rail with the signed-in account and the sentence of the state above as its detail,
"Verzenden" and "Documenten lezen", mailbox_status_html), the heading "Inrichting", and the five steps as folds (mail-step-1 to
mail-step-5) whose label is the step's title with its result in one line and the mark of its class (mail_step_marks): done,
attention, a problem (a lapsed sign-in, as the rail tells it) or info (a step the watched folder does not need). The account line
stands in step 2 above its buttons; the line of the state and the steps' headings stay as the carriers of their handlers, hidden.
"Postvak opslaan" and its answer stand in a save bar under step 4 (mailbox-savebar), the answer in the look of what it says
(mailbox_answer_toned). A row's action runs in the browser only (MAILBOX_STATUS_JS): it opens its step, and either presses today's
button there ("Aanmelden bij Microsoft", or "Copilot testen" while Copilot reads), whose answer stands right under it, or puts the
focus on the step's choice. The rows and the labels are read when the page loads (by the IDs of the file) and, by the IDs typed in
step 1 as the account line reads them, when the section is chosen, after each save and sign-in of the part (mailbox_status_shown,
mail_steps_labelled) and at the language switch (mailbox_relabelled, the one listener of its words); at the page's timer, when the
settings tab is chosen and when a field of step 1 is left they are given again only where they changed (mailbox_followed). The load
alone opens the step that needs the buyer (mail_steps_opened), so that no later read closes a fold the buyer opened.

The AI section of the settings tab, step 5 of "Postvak en AI", is first the line of what reads the documents now (reader_shown): the
parser, Copilot, or one of the two exploration services for the made-up documents, and Copilot failing as a whole since when, with
its cause by a status code and the cases that wait for it, or refusing documents, from the runner's digest state and the case folders
(aid/review/status.py), read when the page loads, when the section is selected, at the language switch and after each choice. Then
"Documenten lezen met", in this order Copilot, "Azure OpenAI (verzonnen documenten)", "Foundry (verzonnen documenten)" or "zonder AI
(parser)", writes the setting reader ("llm", "azure_openai", "foundry" or "parser") into the settings file as soon as it is chosen, as
"Postvak opslaan" writes the settings of the mailbox, and answers on settings-reader-note right under it. Under that line the tick box
"Bekende indelingen eerst zonder AI lezen" writes the setting template_first as soon as it is ticked or cleared, filled from the
settings file when the page loads, and answers on the same line. Copilot is written only once
the tenant and the client are saved, and only once Copilot answered the test message of "Copilot testen", sent with them (finding 6 of
the owner's test): a refusal writes nothing, keeps the reader of the file and says why by the status code with a hint (400: most often
no licence or a personal account; 401: sign in for Copilot first; 403: a permission or a consent missing), never by Copilot's own
words. It is the one choice of the page that sends something to Microsoft, at the buyer's own press, and never when the page loads or
its language changes. Azure OpenAI and Foundry (the owner's decision of 26 November) are written likewise only once the service answered
the same test message, sent through settings_client of aid/readers/exploration.py as the runner calls it, of the saved settings and
of the key in the secrets store of this PC, but without the unseen cases: the page's guard holds the made-up files of the package
only, the runner's also the manifest of the unseen cases, and the test sends no document at all: a
refusal writes nothing and says why by the field of the tab, in the page's language (the test mode by its switch, a field or the key
missing, an address in another form, both Foundry addresses, and Foundry's address beside the other one in the environment of the
window the aid was started from, by that variable; a mailbox in the settings is no refusal), a store of the keys that the PC refuses with
its folders as the sign-in says it, and a service that did not answer by its status code with a hint by the field, never by the
service's own words or a value. Then Microsoft 365 Copilot (aid/readers/copilot_client.py), under a short text of what Copilot needs:
"Aanmelden voor Copilot" signs in in the browser as "Aanmelden bij Microsoft" does, saying first that it waits, with the permissions of
the mailbox in the field (mail_scopes) and of Copilot together, and "Copilot testen" sends Copilot one message, "Answer with the word OK
only.", and shows "Copilot antwoordt" with the first 20 characters of the answer, or the error of the client by its text, which names
a status and Graph's error code ("Copilot refused: 403 Forbidden") and never a token or a message of Microsoft; the two answer on the
line under them. Then one block for each exploration service (_service_block), under its name and one sentence of what it is for: its
fields (for Azure OpenAI the endpoint of the resource and the deployment; for Foundry the name of the resource, or its full address in
a second field, never both, and the deployment), filled from the settings file when the page loads; a box for its key, which shows no
key, is never filled and asks the browser not to remember it (autocomplete "new-password", which the page's load script sets,
PAGE_JS of aid/review/look.py, as the page library does not); the line that says only whether the secrets store of this PC (the store of the Microsoft sign-in in
default_secrets_dir(), aid/connections/secrets.py) holds the key, read without making the store, which a save of a key alone
makes (KeyLook of aid/connections/secrets.py); and two buttons that answer on the line under them. Its named save,
"Azure OpenAI opslaan" or "Foundry opslaan" (no save of the tab reads "Opslaan" alone, finding 7 of the owner's test), refuses an
address in another form, both Foundry addresses, or a key with a space or a character that is no printable ASCII, by the field;
while the settings file names that service as the reader, it first sends the test message through the reader of the new fields
and the key typed, and keeps and writes nothing unless the service answered (the review's keys-1); then it puts a key typed into
the store, never into the settings file, writes the fields through the tab's own save, puts the key back as it was when that write
fails, gives the settings file a new modification time when only the key of the service that reads changed, so that the runner
builds its reader again with it, and empties the box, whatever it gives; with the box empty the key that is stored stays.
"Sleutel verwijderen" removes the key from the store and, while the settings file names that service as the reader, writes the parser
in its place, since the runner keeps the key it read until it builds its reader again and a runner started without it is refused. A
key is never in the settings file, in what the page gives back, in its configuration or in its log.

The part ends with "Code voor de uitbreiding in de browser": the code the browser extension sends to the capture server
(capture_token of the settings file), one line that cannot be edited, with a button to copy it, filled from the settings file each
time the page loads, for the buyer to paste into the extension's options. Like the rest of the tab it is on the page of this PC only:
a page on a public share link, or without its settings file, has none.

The last section, "Stand van de assistent" (_assistant_section, finding 8 of the owner's test), says what the assistant is doing, read
from the files of this PC by aid/review/status.py and never from Microsoft, each time the section is selected, at a press of "Stand
van de assistent vernieuwen" and after a press of the strip's button (assistant_shown): a line each for the runner's last pass (the
modification time of its digest state), or since when it made none once status.PASS_LATE passed without one, or that it made none yet;
whether the launcher runs (its heartbeat), since when and how often it started the runner; a STOP file next to the settings file; a
runner the launcher gave up; the mailbox as "Postvak en AI" tells it, and since when its sign-in has lapsed; what reads the documents
(_reader_text, the line of reader_shown) with the purchase orders that wait for Copilot; and a store of the sign-in that the PC
refuses (_assistant_lines). A line that tells one of the problems of status.problems, the problems the review tab tells too, is in
bold. Under them the last status.LOG_LINES lines of <cases_root>/runner.log stand as the runner wrote them, the newest first, in a box
that cannot be edited (a box and no Markdown, so that an underscore of a case id stays as it is), with a line that says that they are
for the researcher and stay on this PC: the runner's own words, the one place of the page that shows them, on the page of this PC
only. A file that cannot be read leaves the section as it is, and the language switch gives it in the language, its lines and its log
read again (sections_relabelled). In the settings redesign (plan of 3 December 2026, Task 7) the section shows these facts as status
rows under a lead ("Wat de assistent nu doet en of alles nog werkt. Hier stelt u niets in."), each with the icon and word of its
state, a problem of status.problems always in the tone of a problem (assistant_status_html, filled by assistant_status_shown on the
same triggers, after the strip's button and, skipping the queue, at the language switch; and read again at the page's timer, as the
rail is, by assistant_status_followed); the lines stay in the page, hidden, as what the handlers of today write. The refresh button
has its answer beside it, and the log stands in a quiet box with its note under it.
"""
import asyncio
import functools
import hashlib
import io
import itertools
import json
import logging
import math
import os
import re
import tempfile
import threading
import time
import warnings
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from datetime import date, datetime, timedelta, timezone
from html import escape, unescape
from pathlib import Path
from typing import NamedTuple, get_args

from msal.oauth2cli.oauth2 import BrowserInteractionTimeoutError

from aid import linked
from aid.safe_mode import LINE_CHANGED, LINE_UNJUDGED, ROW_NOT_READ
from aid.case import TEMPORARY, WORK, Case, load_case, names_a_folder, sha256_file, work_copy_folder
from aid.connections.microsoft import COPILOT_SCOPES, MicrosoftAccount, SignInFailed, SignInNeeded, mail_scopes
from aid.connections.secrets import KeyLook, LazySecretStore, SecretStore, StoreRefused, default_secrets_dir, work_tree_refusal
from aid.charges import TAKEN_OVER
from aid.execution import attach_folder, attach_marks, exact_route
from aid.execution.by_hand import (ARTICLE_KIND, FIELDS, FOLDER, KINDS, Change, ListUnread, changes, mark, mark_many, open_changes, place_of,
                                   prepared_rows, reopen)
from aid.execution.exact_route import WRITTEN, Outcome, Route
from aid.execution.ops import WriteOp
from aid.execution.writer import LOG_FILE as WRITE_LOG
from aid.execution.writer import WriteLog, WriteLogEntry, WriterError, read_before
from aid.messaging import REAPPROVAL, TEST_MODE, FileMailer, Mailer, NoRoute, ai_text, announcement
from aid.comparison import Reason
from aid.messaging.sentences import askable_reason, guess_language
from aid.messaging import _append_line           # a line appended in one write, a line a crash cut off ended first
from aid.messaging.microsoft_mailer import MicrosoftMailer, mailer_of
from aid.pipeline import LOOKS, NOT_SENT, RESULT_FILE, SENT, UNADDRESSED, CaseResult, Deps, asked_by_the_run, supplier_address
from aid.po_store import PoStore
from aid.pricelist import (NameRefused, NoArticle, also_held, current_prices, is_supplier_name, keep_columns, kept_columns, list_of,
                           note_compared, others_asking, remove_stored, store_current, stored_prices, supplier_named, with_others)
from aid.readers.copilot_client import UNREACHABLE, CopilotClient, CopilotError
from aid.readers import exploration, stand_in
from aid.readers.llm_client import ReaderError
from aid.readers.ocr_text import MIN_CONFIDENCE, reads_scans
from aid.readers.po_export import ExportRefused
from aid.review import (done_notes, effects, exact_work, hand_list, hand_missed, intake, list_files, list_reading, list_scan, notes_view, order_blocks, order_blocks_look,
                        point_facts, point_help, price_review, price_tiers, pricelist_page, size_facts)
from aid.review import status as aid_status      # the module: the page has a status line of its own
from aid.review.app import (CAPTURE_FILE, DECISIONS_FILE, DOUBT_CHOICES, CaseClosed, CaseSummary, Decision, EnteredValue, FlagRow, LineMark, NothingAsked, NotOnPage,
                            _context,
                            _pages, _saved_result, _summary, decide, load_case_view, marked_replaced, required_review_items, unsent_points)
from aid.review.app import _decisions, _reading, _selected_version, _unpaired      # P25: the lines of a point of a line that could not be paired
from aid.review.app import _cited                # where a value was read, as the view cites it
from aid.routing import findings_by_id
from aid.schema import DocLine, DocValue
from aid.review.buyer_settings import (BUYER_FIELDS, BUYER_SWITCHES, SUPPLIER_FIELDS, changed_fields, parse, shown, supplier_changes, supplier_names,
                                       supplier_rows, supplier_shown, supplier_update, without_supplier)
from aid.messaging.working_days import wait_days
from aid.review import ai_message, seen
from aid.review.close import (_records, ask_now, charges_now, checked_again, close_case, outgoing_messages, replaced, standing_decisions, undo,
                              waiting_for_po)
from aid.review.exact_settings import FORM as EXACT_FORM
from aid.review.exact_settings import (ARTICLE_FORM, EXPORT_FORM, MEANINGS, NO_COLUMN, PAGE_LINES, SLOTS, ArticlesTrial, ExportTrial, NotPdf,
                                       SampleUnreadable, Trial, article_label, articles_from_form, articles_headers, articles_rows,
                                       articles_text, articles_trial, as_setting, export_from_form, export_headers, export_lines, export_text,
                                       export_trial, field_label, form_from_articles, form_from_export, form_from_layout, head_headers,
                                       layout_from_form, line_headers, line_widths, page_lines, pattern_from, pattern_parts, reading_shown,
                                       refusal_text, sample_head, saved_articles, saved_export, saved_values, senders_from, state_lines,
                                       title_words, trial, typed_words)
from aid.review.facts_data import load_data
from aid.review.i18n import STRINGS, reason_label
from aid.review.look import TONES
from aid.review.placing import (Doubt, ItemCopies, ItemCopy, Likely, doubts, email_text, failed_unplaced, held, item_sender, likely_orders,
                                option_label, option_reason, place_case, place_item)
from aid.review import attention, contact, extras, extras_section, ready, setup_pages
from aid.review.progress import quiet, where_waited
from aid.review.rail import HELP_CHIP_JS, chip_html, help_chip_html, rail_marks, rail_style
from aid.review.replies import Reply
from aid.review.row_notes import PackNote, ScanNote, TotalNote
from aid.settings import (Settings, SettingsInvalid, WriteRouteSet, is_client_id, is_tenant_id, keep_last_working, load_settings, read_settings,
                          update_settings_file)
from aid.settings import slip as settings_slip
from aid.sources.dropin import drop
from aid.sources.mailbox import DOCUMENT_SUFFIXES, PROCESSED_FOLDER, _first_page_text, attachment_of
from aid.sources.microsoft_mail import (GraphError, connection_of, folder_summary, forget_connection, forget_orders, list_folders, orders_connection_of,
                                        orders_on, trigger_on)
from aid.tryout import (CART_CHANGES, CHANGES, TryoutRefused, as_compared, cart_link, checked_cart, checked_confirmation, file_name,
                        known_pos, made_from, write_cart)
from aid.tryout_mark import TRYOUT_NOT_SENT, case_is_tryout, mark_for_writing, offers_tryouts, tryout_case

ANY_DOCUMENT = object()                          # item_placed's `filled_for` for a caller that names none (the browser always names one): not checked
_REVIEW_ITEM = re.compile(r"RI\d+")              # the ids of the review items (aid/pipeline.py)
# The ids of three tabs; "In Exact invoeren" has hand_list.TAB and "Prijslijst" pricelist_page.TAB.
REVIEW_TAB, FILES_TAB, SETTINGS_TAB = "beoordelen", "bestanden", "instellingen"
# the tick boxes of that tab, one under the other; the list without a row is not drawn as an empty bar (the form block the page library
# puts it in is hidden while it holds no tick box), and stays in the page for its copy buttons' script
_ONE_PER_LINE = (".hand-rows .wrap { flex-direction: column; align-items: flex-start; } "
                 ".form:has(> .block.hand-rows):not(:has(input)) { display: none; }")
# The two tables of part 2 of the block "Koppeling met Exact": a column title breaks between its words only, never inside one ("Rij" stays
# whole), so that a table wider than the block scrolls sideways inside it, as the page library's table does when it is wider.
_WHOLE_TITLES = "#export-head th, #export-head th *, #export-lines th, #export-lines th * { word-break: normal; overflow-wrap: normal; }"
# The step of the browser after "Bekijken" on the tab "Prijslijst": once the view is drawn, the count line under the table stands in the
# middle of the window, with "Op de lijst In Exact invoeren zetten" right under it. It runs in the page alone and names no address.
_COUNT_INTO_VIEW = '() => { requestAnimationFrame(() => document.getElementById("pricelist-note")?.scrollIntoView({block: "center"})); }'
SEND_VIA = get_args(Settings.model_fields["send_via"].annotation)     # the values of send_via, in the order the tab offers them
# the values of reader: "llm" (Copilot), "parser" and the two exploration services, "azure_openai" and "foundry"
READERS = get_args(Settings.model_fields["reader"].annotation)
COPILOT_TEST = "Answer with the word OK only."                         # the message of "Copilot testen"
# The fields of the block of each exploration service in step 5 of "Postvak en AI", in their order: its settings; its key is no setting.
SERVICE_FIELDS = {"azure_openai": ("azure_openai_endpoint", "azure_openai_deployment"),
                  "foundry": ("foundry_resource", "foundry_base_url", "foundry_deployment")}
# The rows of those fields in each block, in their order: Foundry's full address, whose label and example are long, on a row of its
# own, so that at 1366 by 768 neither breaks inside a word (the review's page-9).
FIELD_ROWS = {"azure_openai": (("azure_openai_endpoint", "azure_openai_deployment"),),
              "foundry": (("foundry_resource",), ("foundry_base_url",), ("foundry_deployment",))}
MAIL_STEPS = ("ids", "sign_in", "mailbox", "send", "read")             # the five numbered steps of "Postvak en AI" ("mail_step:<step>")
_STATUS_CODE = re.compile(r"^[A-Za-z]+ refused: ([1-5][0-9]{2})\b")
_LOG = logging.getLogger(__name__)
# The label on the tab of each setting the tab writes, by which a refused field is named, never by its value: the eight of the mailbox,
# the reader and the five of its two exploration services, the fourteen of the buyer's form, the seven supplier settings by the heading of the suppliers, the three fields of the
# supplier form (the keys of with_supplier's problems), the layout of the purchase order and its senders of the block "Koppeling met
# Exact", the three settings of the export of its part 2, the two of the export of articles of its part 3, and the test mode by its
# switch at the end of that block.
FIELD_LABELS = {"ms_tenant_id": "settings_tenant", "ms_client_id": "settings_client", "mailbox": "settings_mailbox",
                "mail_folder": "settings_folder", "mail_folder_name": "settings_folder", "order_folder": "settings_order_folder",
                "order_folder_name": "settings_order_folder", "send_via": "settings_send_via",
                "reader": "settings_ai_reader"} | {field: f"settings_field:{field}" for field in BUYER_FIELDS} | {
                field: "settings_suppliers" for field in SUPPLIER_FIELDS} | {
                "supplier_name": "settings_supplier_name", "supplier_email": "settings_supplier_email",
                "supplier_lead_time": "settings_supplier_lead_time", "supplier_language": "settings_supplier_language"} | {"po_layout": "exact_layout", "po_senders": "exact_field:senders"} | {
                "export_columns": "exact_export_columns", "export_decimal_comma": "exact_export_field:numbers",
                "export_fill_down": "exact_export_field:fill_down", "test_mode": "tryout_switch"} | {
                "article_columns": "exact_articles_columns", "article_decimal_comma": "exact_export_field:numbers"} | {
                field: f"settings_ai_field:{field}" for field in ("azure_openai_endpoint", "azure_openai_deployment", "foundry_resource",
                                                               "foundry_base_url", "foundry_deployment")} | {
                extra.setting: f"extra:{extra.setting}:label" for extra in extras.EXTRAS} | {
                "standard_charge_words": "extra_words_label", "standard_charge_max": "extra_max_label", "help_contact": "help_contact_label"}
NEW_SUPPLIER = "(new supplier)"                  # the value of "Leverancier toevoegen" in the dropdown of suppliers
# The supplier form as "Leverancier toevoegen" fills it: what a new supplier's values are compared with.
NEW_FORM = {"name": NEW_SUPPLIER, "email": "", "lead_time": "", "review": False, "off": False, "incoterm": False, "price": False, "language": ""}
# The groups of the buyer's form, top to bottom, each with its fields in the order of the page.
BUYER_GROUPS = (("handled", ("price_pct", "price_abs", "lead_time_tolerance_days", "always_take_delivery_date", "first_cases_review")),
                ("questions", ("ask_wait_working_days", "sender_as_supplier_address", "buyer_name")),
                ("digest", ("digest", "digest_time", "buyer_email", "own_addresses", "language")),
                ("approval", ("approver_email",)))
# Round 2 of the redesign (plan of 4 December 2026, Task 4): the three headings under which "Uw regels" shows its rules since then
# (compact_group:<group> of aid/review/i18n.py), each with its fields in the order of the page; the digest and its time share a row,
# and the control "Uiterlijk" follows the last group. BUYER_GROUPS stays as the order of today's four headings, kept hidden.
COMPACT_GROUPS = (("handle", ("price_pct", "price_abs", "lead_time_tolerance_days", "always_take_delivery_date", "first_cases_review")),
                  ("messages", ("ask_wait_working_days", "sender_as_supplier_address", "buyer_name", "buyer_email", "approver_email",
                                "own_addresses")),
                  ("digest", ("digest", "digest_time", "language")))
_COLUMNS = ("item", "field", "line", "po_value", "doc_value", "reason", "po_source", "doc_source")
# The width of each column of the three lists, in whole percents that make 100 together, so that a list fits the page and its cells
# wrap inside their columns: a long reason (the guess's) never pushes the two sources out of view.
_WIDTHS = {"item": 5, "field": 9, "line": 6, "po_value": 10, "doc_value": 10, "reason": 24, "po_source": 18, "doc_source": 18}
COLUMN_WIDTHS = [f"{_WIDTHS[column]}%" for column in _COLUMNS]
_ENTERED = {field: kind for kind, field in FIELDS.items()}        # the kind of change of each field of an entered value, for its form
_NUMBER = re.compile(r"-?[0-9]+(\.[0-9]+)?")       # a number in normal form (aid/schema.py), which a row shows with the language's mark
_SOURCE = re.compile(r"p([0-9]+) r([0-9]+): ")     # the page and the line at the head of a source, as the view cites it (aid/review/app.py)
# The fields of "Uw regels" that hold a number or a time, which the style rules of aid/review/look.py keep short (short-field).
_SHORT_FIELDS = ("price_pct", "price_abs", "lead_time_tolerance_days", "first_cases_review", "ask_wait_working_days", "digest_time")
# The strip of the tab "Beoordelen" (see the module docstring): the states it counts, in their order, each with the tone of its chip
# (a key of TONES of aid/review/look.py, whose style rules give each tone's class its colours), "look" for the documents the intake
# left to the buyer that wait for him; the tone of each state in the fold's table, a document's two states among them; the place
# that handles each problem of the assistant (aid/review/status.py), which names the strip's button ("act:<place>"); and the section
# of the settings tab that is that place, which the button opens: the id of its gr.Tab in settings-sections (_settings_tab,
# _assistant_section).
_CHIPS = (("review", "attention"), ("failed", "problem"), ("look", "attention"), ("copilot_wait", "waiting"), ("waiting", "waiting"),
          ("closed_itself", "done"))
_TONE = {"review": "attention", "waiting_po": "waiting", "failed": "problem", "handled": "done", "copilot_wait": "waiting",
         "reading": "waiting", "waiting": "waiting", "closed_itself": "done", "closed_by_you": "done", "look": "attention", "looked": "done"}
_PLACES = {"stopped": "assistant", "given_up": "assistant", "no_pass_ever": "assistant", "no_pass": "assistant", "store": "connections",
           "lapsed": "connections", "copilot_down": "connections", "copilot_refused": "connections", "service_wait": "connections",
           "damaged": "assistant", "disk_low": "assistant", "mailbox_error": "connections", "orders_error": "connections",
           "settings_unreadable": "assistant"}
_SECTIONS = {"assistant": "assistent", "connections": "koppelingen"}
_CLOSED = ("closed_itself", "closed_by_you")
TICK_SECONDS = 30                                # how often the page reads the strip, the count and the case list again
# A line of a document that a difference was read from, as the page marks it (_marked): its box this many pixels wider on every side,
# and an edge this many pixels wide.
MARK_PAD, MARK_EDGE = 3, 2
# The number of a mark's point (P25): a disc this many pixels wide, drawn only where the page has this many pixels of left margin
# (the disc and a gap of 4, _page_margin); and the dash and the gap of the dashed edge of a line that could not be paired.
NUMBER_DISC, NUMBER_ROOM, MARK_DASH = 16, 20, (6, 4)
INK_LEVEL = 160                                  # a pixel darker than this grey is ink of the page (_page_margin); a light fill is not
GROUP_DECISIONS = ("keep", "ask", "unresolved")  # the choices on the point of a line that could not be paired (P25): no "confirm"
WHEN_FORM = "%d-%m-%Y %H:%M"                     # a time of the mailbox on the tab "Postvak en AI" (_when), the day first as below
DAY_FORM = "%d-%m-%Y %H:%M"                      # a time in the section "Stand van de assistent" (_day_time), the mailbox's too, and
                                                 # the time of a case or a document in the case list of "Beoordelen" (_day)
# The files of a case folder whose offer offered_cases tells by (case.json first), and what it read of each folder at its last call,
# by cases root, by folder: the stamp of each of those files (_stamp), and the case as offered then (None: not offered); the folders
# of the last aid_status.CACHED_ROOTS cases roots are kept.
_OFFER_FILES = ("case.json", f"steps/{RESULT_FILE}", WRITE_LOG, CAPTURE_FILE)
_OFFERED: dict[Path, dict[str, tuple[tuple, CaseSummary | None]]] = {}
_OFFERED_LOCK = threading.Lock()                 # the page reads in threads of its own


def page_rows(rows: list[FlagRow], language: str) -> list[list[str]]:
    """The rows of a list as the page shows them in the language: the item, the field, the line, the two values, the reason (with,
    after it, what a price row says of its basis: basis_text, without the line it was read on, and what a row says of the pack size of its lines, a
    line total and a scan: note_texts) and the two sources. Fields, reasons
    and the kinds of matched pairs are shown by their labels in i18n.STRINGS, never as their text, which may carry a rule code; a
    reason without a label shows as "other reason". The values stand in the form of the language (_value), a price as 12,50 in
    Dutch and a day as 16-11-2026, as on the tab "In Exact invoeren"; the sources as the line was read."""
    strings = STRINGS[language]
    return [[row.item_id, _field(strings, row.field), row.line, _value(row, row.po_value, language), _value(row, row.doc_value, language),
             " · ".join(part for part in (_reason(strings, row.reason), *basis_text(row, language, place=False), *note_texts(row, language)) if part),
             row.po_source, row.doc_source] for row in rows]


def entered_text(entered: list[EnteredValue], unread: bool, language: str) -> str:
    """The line above the lists of a case, as Markdown in the language (see the module docstring): the values entered in Exact that
    the case was compared with, each named by its line and its kind, with its value as the tab "In Exact invoeren" shows a value (a
    price or a quantity with the decimal mark of the language, a day as dd-mm-yyyy, a week by its number and its days, "week 47 (2026): 16-11-2026 t/m 20-11-2026"), joined by semicolons; for
    a case that ran while the list could not be read (unread), the sentence that says so; "" for any other case."""
    strings = STRINGS[language]
    if unread:
        return strings["entered_unread"]
    named = [strings[f"entered:{one.field}"].format(line=hand_list._markdown(one.line),
                                                    value=hand_list._value(one.value, _ENTERED[one.field], language))      # the tab's own form
             for one in entered if one.field in _ENTERED]
    return strings["entered_values"].format(changes="; ".join(named)) if named else ""


def replies_html(replies: list[Reply], language: str) -> str:
    """The block above the decisions of a case whose supplier replied, as HTML in the language (see the module docstring): a heading
    that counts the replies when there are several and, for each, in the order given (the newest first), who sent it and when, its
    plain text as it was written and the names of its attachments; a reply that holds no text says so, and a file of the replies
    that cannot be read is one sentence that names the file and shows nothing else of it. "" while there is no reply. The time is
    the reply's own (Reply.at), shown as _moment shows a time, in both languages, after a dot, the two kept together on a line.
    Every text of the e-mail, the names of its attachments and the name of a file that cannot be read among them, goes through
    html.escape, and the text stands in an element of its own to which the style rules of aid/review/look.py give its line breaks,
    so that nothing of an e-mail is read as Markdown or as HTML."""
    if not replies:
        return ""
    strings = STRINGS[language]
    title = strings["replies_title_one"] if len(replies) == 1 else strings["replies_title_many"].format(n=len(replies))
    parts = [f'<p class="ia-replies-head"><strong>{escape(title)}</strong></p>']
    for reply in replies:
        if not reply.readable:
            parts.append(f'<p class="ia-reply ia-reply-unreadable">{escape(strings["replies_unreadable"].format(file=reply.file))}</p>')
            continue
        who = (f'{escape(strings["replies_from"])} <strong>{escape(reply.sender)}</strong>' if reply.sender
               else escape(strings["replies_from_unknown"]))
        when = f' <span class="ia-reply-time">· {escape(_moment(reply.at))}</span>' if reply.at else ""
        body = (f'<div class="ia-reply-text">{escape(reply.text)}</div>' if reply.text
                else f'<p class="ia-reply-none">{escape(strings["replies_no_text"])}</p>')
        files = (f'<p class="ia-reply-files-head">{escape(strings["replies_attachments"])}</p><ul class="ia-reply-files">'
                 + "".join(f"<li>{escape(name)}</li>" for name in reply.attachments) + "</ul>") if reply.attachments else ""
        asked = (f'<div class="ia-reply-question"><p class="ia-reply-question-head">'
                 f'{escape(strings["reply_question"].format(date=_moment(reply.question_at) if reply.question_at else ""))}</p>'
                 f'<div class="ia-reply-text">{escape(reply.question)}</div></div>') if reply.question else ""
        parts.append(f'{asked}<div class="ia-reply"><p class="ia-reply-head">{who}{when}</p>{body}{files}</div>')
    return f'<div class="ia-replies">{"".join(parts)}</div>'


def outgoing_html(outgoing: list, language: str, opened: bool = False) -> str:
    """The messages that closing the case would send (outgoing_messages of aid/review/close.py), each in a closed fold under the
    summary "Bericht dat bij afsluiten naar <supplier> gaat": its subject and its text as the supplier gets them, as text in a block
    that keeps its line breaks. Several points that go in one message give one fold. Every text is escaped; "" for no message."""
    strings = STRINGS[language]
    return "".join(
        f'<details class="ia-outgoing"{" open" if opened else ""}><summary>{escape(strings["outgoing_summary"].format(supplier=one.supplier))}</summary>'
        f'<p class="ia-outgoing-subject"><strong>{escape(strings["outgoing_subject"])}:</strong> {escape(one.message.subject)}</p>'
        f'<div class="ia-reply-text">{escape(one.message.body)}</div></details>' for one in outgoing)


def basis_text(row: FlagRow, language: str, place: bool, markdown: bool = True) -> list[str]:
    """What a price row says of its price basis in the language (see the module docstring): a sentence for each of its document
    lines (FlagRow.bases) whose basis the aid took from a title or words, from the line amount or by assumption (it has an origin),
    or is in doubt; none for a basis stated on the line, nor for one that the reading gives where it is not printed and that nothing
    confirms or contradicts (uncertain, with no origin and no doubt). A basis read in a column title or in words, one that the line's own amount
    proves and one assumed per one unit each say so, with "basis:converted" on a difference or a match whose PO line has another
    basis, to which the price was converted; a basis in doubt says the other basis and the one the reading gave, which is true also
    of a basis carried from another line or cited where it is not printed. With place, for the decision row of before round 2
    (_describe, which layout B no longer draws), as Markdown, where a basis read in a title or in words, or the basis of a
    doubt (by the amount or by the title), was read follows (_place), unless the line amount settled the basis in doubt: its source
    is then the amount on the line's own row, which is not where a basis was read, so its doubt by the title names no place; without
    place, for the column Reden of the lists, as plain text. The line is named only in a row of several document lines. With place
    and without markdown, for the block of a point in the decision panel of layout B (_point_html, and _group_html for a line that
    could not be paired), which escapes it as HTML, the
    same sentences with the place as plain text (_place_plain) and the line id as it is."""
    strings, said = STRINGS[language], []
    for one in row.bases:
        basis = one.basis
        if basis.value is None or (basis.origin is None and basis.doubt is None):
            continue
        if basis.doubt is not None:
            sentence = strings[f"basis:doubt_{basis.doubt.by}"].format(other=basis.doubt.basis, basis=basis.value)
            placed = basis.origin != "amount"   # where the basis in doubt was read; one the amount settled stands on the line's row
        else:
            converted = strings["basis:converted"].format(po=one.po_basis) if one.po_basis not in (None, basis.value) else ""
            sentence = strings[f"basis:{basis.origin}"].format(basis=basis.value, converted=converted)
            placed = basis.origin == "title"
        if place and placed and basis.source is not None:
            sentence += _place(_cited(basis), strings) if markdown else _place_plain(_cited(basis), strings)
        if len(row.bases) > 1:
            line = hand_list._markdown(one.line_id) if place and markdown else one.line_id
            sentence = f"{strings['line_word'][:1].upper()}{strings['line_word'][1:]} {line}: {sentence}"
        said.append(sentence)
    return said


# The reasons that refusal of aid/readers/pack_size.py gives, each by its form: the page says them in the language (pack_reason), the words of the
# form from i18n.STRINGS and the numbers and names of the reason put in. A reason of another form stays as it is.
_PACK_REASONS = (
    ("count", re.compile(r"the count of the pack size, (?P<count>.+), is no whole number above zero")),
    ("per_piece", re.compile(r"a price of the line is stated per piece \((?P<named>.+)\), so dividing it by the pack size would count the pack "
                             r"size twice")),
    ("no_quantity", re.compile(r"the line states no quantity that can be converted")),
    ("fraction", re.compile(r"(?P<quantity>[0-9.]+) (?P<pack>\S+) of (?P<count>[0-9]+) is (?P<pieces>[0-9.]+) pieces, which is no whole number of "
                            r"pieces")),
    ("inexact", re.compile(r"the (?P<label>unit price|net price) (?P<price>[0-9.]+) per (?P<pack>\S+) divided by (?P<count>[0-9]+) is not an exact "
                           r"price per piece at (?P<places>[0-9]+) decimals?, the precision of the order's price, and the aid never rounds a price")),
    ("doubt", re.compile(r"the pack size is in doubt: (?P<doubt>.+)", re.DOTALL)),
)

# The reasons that put a pack size in doubt (PackSize.doubt of aid/readers/pack_size.py), each by its form: one doubt joins the reasons that apply
# with "; ". Each reason has its words in the strings ("pack_doubt:<form>"); the document's own words in it (a pack's text, an item code, a
# money amount) and the places stay as they stand. The forms are tried in this order.
_PACK_DOUBTS = (
    ("unread", re.compile(r"the pack size (?P<count>\S+) (?P<pack>\S+) does not read as its text (?P<text>.+)")),
    ("no_source", re.compile(r"the pack size has no source")),
    ("no_text", re.compile(r"the document has no text to prove the pack size against")),
    ("not_there", re.compile(r"the pack size text (?P<text>.+) does not stand on the line its source names \(page (?P<page>\d+), line (?P<line>\d+)\)")),
    ("also", re.compile(r"the line also states (?P<other>.+?), not (?P<given>.+)")),
    ("two_on_line", re.compile(r"the line states two pack sizes for the (?P<pack>\S+): (?P<first>.+?) and (?P<second>.+)")),
    ("two_in_document", re.compile(r"the document states two pack sizes for the (?P<pack>\S+): (?P<first>.+?) \(page (?P<page1>\d+), line (?P<line1>\d+)\)"
                                   r" and (?P<second>.+?) \(page (?P<page2>\d+), line (?P<line2>\d+)\)")),
    ("recognition", re.compile(r"the pack size (?P<text>.+?) stands on a line that only text recognition read \(page (?P<page>\d+), line (?P<line>\d+)\), "
                               r"and the AI service did not give it for this line")),
    ("line_against_document", re.compile(r"the line states (?P<given>.+?) and the document states (?P<other>.+?) \(page (?P<page>\d+), "
                                         r"line (?P<line>\d+)\)")),
    ("document_against_line", re.compile(r"the document states (?P<other>.+?) \(page (?P<page>\d+), line (?P<line>\d+)\), but line (?P<id>.+?) states "
                                         r"(?P<given>.+)")),
    ("two_for_article", re.compile(r"two pack sizes for article (?P<code>.+?): (?P<first>.+?) on line (?P<id1>\S+) and (?P<second>.+?) on line "
                                   r"(?P<id2>\S+)")),
    ("amount", re.compile(r"the line amount (?P<amount>.+?) is not the quantity (?P<quantity>.+?) times the price (?P<price>.+?) \(that is "
                          r"(?P<expected>[0-9.\-]+)\), so the quantity or the price may not be per (?P<pack>\S+)")),
)
_PACK_DOUBT_START = re.compile(r"; (?=(?:the line also states|the line states|the document states|the document has|the pack size|"
                               r"two pack sizes for article|the line amount) )")


def _pack_doubt_parts(doubt: str) -> list[tuple[str | None, dict[str, str], str]]:
    """The reasons that a doubt of a pack size joins (_PACK_DOUBTS), each as (its form or None for a reason of no known form, what it quotes, its text
    as it stands): the doubt is cut at each "; " that a reason of a known beginning follows."""
    parts = []
    for piece in _PACK_DOUBT_START.split(doubt):
        found = next(((form, pattern.fullmatch(piece)) for form, pattern in _PACK_DOUBTS if pattern.fullmatch(piece)), None)
        parts.append((found[0], found[1].groupdict(), piece) if found is not None else (None, {}, piece))
    return parts


def pack_doubt(doubt: str, language: str) -> str:
    """The doubt of a pack size (PackSize.doubt, English, quoting the document) in the language: each reason it joins, of a form of _PACK_DOUBTS, said
    with the words of the language ("pack_doubt:<form>"), its numbers with the decimal mark of the language, a pack as the page names it, and the
    words of the document in it, its places and its codes as they stand; the reasons are joined with "; " again. A reason of no known form stands as it
    is, so that none is lost for want of a translation. In English every form says again what the reason says."""
    strings = STRINGS[language]
    said = []
    for form, given, piece in _pack_doubt_parts(doubt):
        if form is None:
            said.append(piece)
            continue
        if language == "nl" and "expected" in given:
            given["expected"] = given["expected"].replace(".", ",")
        if "pack" in given:
            given["pack"] = strings.get(f"pack_word:{given['pack']}", given["pack"])
        said.append(strings[f"pack_doubt:{form}"].format(**given))
    return "; ".join(said)


def pack_reason(reason: str, language: str) -> str:
    """The reason why a line with a pack size was not converted (step 05_pack_size.json: the English sentence of refusal in aid/readers/pack_size.py,
    which quotes the document) in the language: a reason of one of the forms of _PACK_REASONS is said with the words of the language, its numbers with
    the decimal mark of the language and the pack as the page names it ("doos" for a box in Dutch); the doubt of a pack size, which names the
    document's own words and both sizes, is led by its sentence and then said reason by reason (pack_doubt), the document's own words in it as they stand; a reason of no known form stands as it is, so that none is
    ever lost for want of a translation. In English every form says again what the reason says."""
    strings = STRINGS[language]
    comma = (lambda number: number.replace(".", ",")) if language == "nl" else (lambda number: number)
    for form, pattern in _PACK_REASONS:
        found = pattern.fullmatch(reason)
        if found is None:
            continue
        given = found.groupdict()
        for name in ("quantity", "pieces", "price"):
            if name in given:
                given[name] = comma(given[name])
        if "pack" in given:
            given["pack"] = strings.get(f"pack_word:{given['pack']}", given["pack"])
        if "label" in given:
            given["label"] = strings[f"pack_reason:label_{given['label'].replace(' ', '_')}"]
        if "places" in given:
            given["decimals"] = strings["pack_decimals_one" if given["places"] == "1" else "pack_decimals_many"]
        if "doubt" in given:
            given["doubt"] = pack_doubt(given["doubt"], language)
        return strings[f"pack_reason:{form}"].format(**given)
    return reason


def pack_text(row: FlagRow, language: str) -> list[str]:
    """What a row says of the pack size of its lines, a sentence for each line that was converted or left (FlagRow.packs; the module docstring of
    aid/review/row_notes.py), as plain text in the language: "4 doos × 25 = 100 st, omgerekend met de verpakking op regel 3 (1 BOX = 25 PCS)", and for
    a line left "Niet omgerekend met de verpakking op regel 3 (1 BOX = 25 PCS): <the reason>" (pack_reason). The line is named, as basis_text names it,
    only in a row of several lines."""
    strings, said = STRINGS[language], []
    for note in row.packs:
        place = {"line": note.pack_line} if note.pack_line is not None else {}
        if note.converted:
            sentence = strings["pack:converted" if place else "pack:converted_bare"].format(
                printed=" ".join(part for part in (note.printed_quantity, note.printed_unit) if part), count=note.count,
                quantity=_formed(note.quantity, "quantity", language), unit=_formed(note.unit, "unit", language), pack=note.pack_text, **place)
        else:
            sentence = strings["pack:left" if place else "pack:left_bare"].format(pack=note.pack_text, reason=pack_reason(note.reason, language), **place)
        said.append(_of_line(strings, note.line_id, sentence, len(row.packs) > 1))
    return said


def total_text(row: FlagRow, language: str) -> list[str]:
    """What a row says of a price that a line total proved (FlagRow.totals), as plain text in the language: "bewezen met het regelbedrag 167,40", the
    amount in the form of the language; the line is named only in a row of several lines."""
    strings = STRINGS[language]
    return [_of_line(strings, note.line_id, strings["total:proven"].format(amount=_formed(note.amount, "price", language)), len(row.totals) > 1)
            for note in row.totals]


def scan_text(row: FlagRow, language: str) -> list[str]:
    """What a row says of the values read from a scan (FlagRow.scans), as plain text in the language, a sentence for each: "De waarde van de leverancier
    is gelezen uit een scan" for a value of a difference, and for a value that the proof refused (the module docstring of aid/review/row_notes.py) "...,
    maar niet bevestigd door tekstherkenning (OCR)", then both readings, "OCR: 20657, gelezen: 20457" (the whole OCR line, "OCR-regel: ...; gelezen:
    ...", where no part of it reads like the value), or, where both read the same text and the value was refused for another reason, "..., maar kon
    niet worden gecontroleerd"; and, when OCR was not sure of the line, how sure. A row of several lines names the line of a sentence, and a line of
    several values the value."""
    strings, said = STRINGS[language], []
    lines = {note.line_id for note in row.scans}
    for note in row.scans:
        parts = [strings[{"read": "scan:read", "differs": "scan:refused", "unproven": "scan:unproven"}[note.why]]]
        if note.why == "differs":
            parts.append(strings["scan:both"].format(ocr=note.ocr, read=note.read) if note.ocr is not None
                         else strings["scan:both_line"].format(line=note.source.text, read=note.read))
        if note.confidence is not None and note.confidence < MIN_CONFIDENCE:
            parts.append(strings["scan:unsure"].format(confidence=round(100 * note.confidence)))
        value = strings.get(f"scan_value:{note.name}", "") if sum(one.line_id == note.line_id for one in row.scans) > 1 else ""
        sentence = _of_line(strings, note.line_id, ". ".join(parts), len(lines) > 1, value)
        if sentence not in said:
            said.append(sentence)
    return said


def _of_line(strings: dict[str, str], line_id: str, sentence: str, several: bool, value: str = "") -> str:
    """The sentence with the words that name its line and its value in front of it ("Regel 2, Eenheid: ..."), where a row holds several of either."""
    head = ", ".join(part for part in (f"{strings['line_word'][:1].upper()}{strings['line_word'][1:]} {line_id}" if several else "", value) if part)
    return f"{head}: {sentence}" if head else sentence


def check_text(row: FlagRow, language: str) -> list[str]:
    """What a row says of whether the order's delivery date falls in the document's, as plain text in the language: one sentence, "18-01-2027
    valt niet in week 4 (2027): 7 dagen ervoor." or "27-01-2027 valt in week 4 (2027).", for a delivery date row where either value is a week
    (hand_list.delivery_check, which uses the comparison's own date_matches and date_span); none for any other row and for values that cannot
    be read as delivery dates. For the page only: nothing that the aid reads, compares, decides or records takes it."""
    if row.field != "delivery_date":
        return []
    return [sentence] if (sentence := hand_list.delivery_check(row.po_value, row.doc_value, language)) else []


def note_texts(row: FlagRow, language: str) -> list[str]:
    """Everything a row says of how its values were found besides its price basis (basis_text), as plain text in the language: the pack size (pack_text),
    a line total (total_text), a scan (scan_text) and the check of a delivery date against a week (check_text), in that order."""
    return [*pack_text(row, language), *total_text(row, language), *scan_text(row, language), *check_text(row, language)]


def _field(strings: dict[str, str], field: str) -> str:
    return strings.get(f"field:{field}", strings["reason:other"]) if field else ""


def _value(row: FlagRow, value: str, language: str) -> str:
    """A value of a row as the page shows it in the language: the kind of a matched pair (matched, split, merged) by its label, and
    any other value in the form of the language (_formed). The value "combined" of the row of a split line (aid/review/app.py) is
    its label with the row's order lines in it: "regel 1 en 2 samen bevestigd op één regel", "regel 1, 2 en 3 ...", and in English
    "lines 1 and 2 confirmed together on one line"."""
    if row.field == "line_presence":
        label = STRINGS[language].get(f"pair:{value}", value)
        if value == "combined":
            *first, last = row.line.split(", ")
            return label.format(lines=f"{', '.join(first)} {STRINGS[language]['combined_and']} {last}" if first else last)
        return label
    return _formed(value, row.field, language)


def _reason(strings: dict[str, str], reason: str) -> str:
    """A reason by its label, or by the label of the reason it begins with (a key ending in " *")."""
    if not reason:
        return ""
    label = reason_label(reason, strings)
    return label if label is not None else strings["reason:other"]


def _write_words(op: WriteOp, strings: dict[str, str]) -> str:
    """A write in words: its kind and its line or article."""
    words = strings[f"kind:{op.kind}"]
    if op.description:                           # a new line: its description
        return f"{words}, {op.description}"
    if op.line_id:
        return f"{words}, {strings['line_word']} {op.line_id}"
    return f"{words}, {strings['article_word']} {op.article_code}" if op.article_code else words


def _case_label(summary: CaseSummary, strings: dict[str, str]) -> str:
    """A case in the dropdown, in one grammar (spec 4.6): its order and supplier, its number of points (_points_summary: a review item,
    or the items of a line that could not be paired as one) and the time it was opened
    (_day), "Inkooporder 250107 (S07): 1 punt, 12-11-2026 09:00", then its status when it is not in review; a case made from a
    try-out has "(proefdocument)" behind it (hand_tryout, the mark of the list "In Exact invoeren"), so that it never looks like a
    supplier's confirmation of the same order opened in the same minute."""
    supplier = f" ({summary.supplier})" if summary.supplier else ""
    items = strings["item_one"] if summary.items == 1 else strings["items_many"].format(n=summary.items)
    status = "" if summary.status == "review" else f", {strings[f'status:{summary.status}']}"
    mark = f" {strings['hand_tryout']}" if summary.tryout else ""
    return f"{strings['po_document']} {summary.po_number or strings['unknown_po']}{supplier}: {items}, {_day(summary.opened_at)}{status}{mark}"


def _day(opened_at: str) -> str:
    """The time a case was opened, as its case.json holds it, as the case list shows it: dd-mm-yyyy HH:MM in both languages
    (DAY_FORM), as the hand list shows a day; a text that is no time, as it is."""
    try:
        return datetime.fromisoformat(opened_at).strftime(DAY_FORM)
    except ValueError:
        return opened_at


def _failed_label(line: aid_status.CaseLine, strings: dict[str, str], tryout: bool, handled: bool = False) -> str:
    """A failed case in the dropdown, which the buyer has not noted as handled, as _case_label names a case, with "mislukt, zelf
    bekijken" in place of the number of items: "Inkooporder 250105 (S05): mislukt, zelf bekijken, 12-11-2026 17:03", and the mark
    of a try-out; once he noted it as handled (it stays on screen until another case is chosen), "mislukt, door u afgehandeld" in
    place of "mislukt, zelf bekijken"."""
    supplier = f" ({line.supplier})" if line.supplier else ""
    mark = f" {strings['hand_tryout']}" if tryout else ""
    return (f"{strings['po_document']} {line.po_number or strings['unknown_po']}{supplier}: "
            f"{strings['case_failed_handled' if handled else 'case_failed_look']}, {line.opened_at.strftime(DAY_FORM)}{mark}")


def _kept_label(cases_root: Path, case_id: str, strings: dict[str, str]) -> str:
    """A case on screen that left the list (closed in another browser tab, replaced by the runner, a failed case noted as handled),
    named as the list names it now, with the mark of a try-out: as _case_label names a case, its status saying why it left, and a
    failed case as _failed_label names one, as handled once its mark (status.HANDLED_FILE) stands; its id when its folder can no
    longer be read."""
    try:
        meta = json.loads((Path(cases_root) / case_id / "case.json").read_text(encoding="utf-8"))
        summary = _points_summary(case_id, meta, _saved_result(load_case(cases_root, case_id)))
        tryout = case_is_tryout(cases_root, case_id)
        if summary.status != "failed":
            return _case_label(summary.model_copy(update={"tryout": tryout}), strings)
        opened = _local(datetime.fromisoformat(summary.opened_at))       # as the status module reads it for the list (case_lines)
        line = aid_status.CaseLine(case_id, summary.po_number, summary.supplier, opened, "failed", None)
        return _failed_label(line, strings, tryout, handled=(Path(cases_root) / case_id / aid_status.HANDLED_FILE).exists())
    except (OSError, ValueError, KeyError):
        return case_id


def _item_label(item: aid_status.LookItem, strings: dict[str, str]) -> str:
    """A document the intake left to the buyer in the dropdown, in the grammar of _case_label: "Document MU05_conf.pdf: zelf bekijken,
    12-11-2026 17:03", its file as the list of skipped items names it and the time of the scan that left it, written as
    _failed_label writes a time; once the buyer noted it as handled (it stays on screen until another case is chosen), "door u
    afgehandeld" in place of "zelf bekijken"."""
    return strings["item_label" if item.state == "look" else "item_label_handled"].format(file=item.file, time=item.time.strftime(DAY_FORM))


class _Found(NamedTuple):
    """Where the document of an item lies on this PC (_item_document)."""
    path: Path                                   # the file in processed/: the document itself, or the e-mail that holds it
    attachment: str | None                       # the attachment's name in that e-mail; None for a document that is a file of its own
    data: bytes | None                           # the attachment's bytes; None for a document that is a file of its own


def _item_document(item: aid_status.LookItem, watched: Path) -> _Found | None:
    """Where the document of an item lies on this PC (see the module docstring), found as the scan of the watched folder put it there
    (aid/sources/mailbox.py): a file of its own, named in the item as it was named in the folder, moved to processed/ in the folder
    under its own name, or with _2, _3 and so on before its extension when processed/ held that name already; an attachment, named
    "<e-mail>/<attachment>", inside its e-mail, which moved there in the same way (attachment_of). Of the files of that name, the one
    whose bytes (an attachment's own) have the sha256 that the scan noted in the item's line, whatever the times of the files say;
    for a line written before the scan noted one, the one file of that name, and none of several, as the page cannot tell which of
    them is the document. None when no such file is there, or it cannot be read, rather than another document of the same name."""
    email, slash, attachment = item.file.partition("/")
    name = Path(email if slash else item.file)
    numbered = re.compile(rf"{re.escape(name.stem)}_([2-9]|[1-9][0-9]+){re.escape(name.suffix)}")
    candidates = []
    # A file that stays in the watched folder as an error (the kind "stuck", package P31, Task 12a) lies there under its own name, not in
    # processed/, until the runner sets it aside after STAY_DAYS days; the document of any other item only ever lies in processed/.
    for folder, exact in (((Path(watched), True),) if item.reason == aid_status.STUCK_KIND else ()) + ((Path(watched) / PROCESSED_FOLDER, False),):
        try:
            candidates += sorted(path for path in folder.iterdir() if path.name == name.name or (not exact and numbered.fullmatch(path.name)))
        except OSError:
            continue
    found = []
    for path in candidates:
        try:
            if not path.is_file():
                continue
            data = attachment_of(path, attachment) if slash else None
            if slash and data is None:           # an e-mail of that name without the attachment
                continue
            if item.sha256 is not None and (hashlib.sha256(data).hexdigest() if slash else sha256_file(path)) != item.sha256:
                continue
        except Exception:                        # an e-mail that cannot be read holds no document: the scan reads it as an error too
            continue
        found.append(_Found(path, attachment if slash else None, data))
        if item.sha256 is not None:              # its own bytes: the document itself
            break
    return found[0] if len(found) == 1 else None


def _item_pages(item: aid_status.LookItem, watched: Path, cases_root: Path) -> list[bytes]:
    """The pages of the document of an item, as _pages of aid/review/app.py renders the document of a case: those of a PDF, the bytes
    of a PNG. An attachment is rendered from a copy in a folder of its own under <cases_root>/tmp/work (work_copy_folder of aid/case.py),
    which goes again at once. None for a document that is not on this PC (_item_document), or that cannot be rendered."""
    found = _item_document(item, watched)
    if found is None:
        return []
    try:
        if found.data is None:
            return _pages(found.path)
        with work_copy_folder(Path(cases_root) / TEMPORARY / WORK, "aid_review_item_") as folder:
            copy = folder / found.attachment
            copy.write_bytes(found.data)
            return _pages(copy)
    except Exception:                            # a file that cannot be rendered shows no page, and no error's text
        return []


class _ItemRead(NamedTuple):
    """What the page reads of a document left to the buyer to find the order it belongs to (_item_read)."""
    text: str                                    # the text of its first page and of its e-mail, the one a PO number or an item code may stand in
    sender: str | None                           # the address a reply to its e-mail goes to; None for a document that is no attachment


class _Placing(NamedTuple):
    """The document of an item as the page reads it, and the orders it is likely to belong to (_placing_of)."""
    read: _ItemRead
    likely: list[Likely]


def _item_copy(item: aid_status.LookItem, found: _Found, settings: Settings, cases_root: Path, copies: ItemCopies | None) -> ItemCopy | None:
    """The searchable copy of the document of an item (aid/review/placing.py, ItemCopies) when the setting scan_reading is on and the document has
    a page that is a picture, made once for the document and kept; None with the setting off, for a document with no picture page, and where the page
    keeps no copies (`copies` is None). Raises what the OCR raises, and OSError for a file that cannot be read."""
    if copies is None or not reads_scans(settings):
        return None
    data = found.data if found.data is not None else found.path.read_bytes()
    return copies.of(cases_root, Path(found.attachment or item.file).name, data)


def _item_read(item: aid_status.LookItem, settings: Settings, cases_root: Path, copies: ItemCopies | None = None) -> _ItemRead:
    """The text and the sender of the document of an item as the intake reads them (see the module docstring, "The order beside a
    document left to the buyer"): the text of the e-mail an attachment came in (email_text of aid/review/placing.py) and the text of
    the first page of the document (_first_page_text of aid/sources/mailbox.py: "" for a scan, which has no text layer, and for a PNG
    or a JPEG; with scan_reading on, the text of the first page of the searchable copy of a scan, _item_copy: the text OCR read), joined by a
    line break, the e-mail's first, as the intake joins them for a number; and the address a reply to the
    e-mail goes to (item_sender), which is none for an e-mail of the aid's own side. An attachment is read from a copy in a folder of
    its own under <cases_root>/tmp/work (work_copy_folder of aid/case.py), which goes again at once. Nothing is found for a document
    that is not on this PC (_item_document), or whose first page cannot be read, or, with scan_reading on, whose copy cannot be made."""
    found = _item_document(item, settings.watched_folder)
    if found is None:
        return _ItemRead("", None)
    mail, sender = "", None
    if found.attachment is not None:
        mail = email_text(found.path)
        sender = item_sender(found.path, (settings.buyer_email, settings.aid_email, settings.mailbox), settings.po_senders)
    try:
        if (kept := _item_copy(item, found, settings, cases_root, copies)) is not None:
            first = _first_page_text(kept.copy)
        elif found.data is None:
            first = _first_page_text(found.path)
        else:
            with work_copy_folder(Path(cases_root) / TEMPORARY / WORK, "aid_review_item_") as folder:
                copy = folder / Path(found.attachment).name
                copy.write_bytes(found.data)
                first = _first_page_text(copy)
    except Exception:                            # a file that cannot be read has no text, and no error's text
        first = ""
    return _ItemRead("\n".join(part for part in (mail, first) if part), sender)


def _placing_of(item: aid_status.LookItem, deps: Deps, cases_root: Path, copies: ItemCopies | None = None) -> _Placing:
    """The document of an item as _item_read reads it, and the orders it is likely to belong to (likely_orders), by the store and the
    supplier addresses of the settings in `deps`."""
    read = _item_read(item, deps.settings, cases_root, copies)
    return _Placing(read, likely_orders(cases_root, deps.store, item, read.text, read.sender, deps.settings.supplier_emails))


def _placeable(item: aid_status.LookItem | None) -> bool:
    """Whether the field that places a document (review-place) is offered for the document of an item: it waits for the buyer, and it is
    no file that the aid could not read (the kind "stuck": no confirmation to place on an order)."""
    return item is not None and item.state == "look" and item.reason != aid_status.STUCK_KIND


def _placeable_case(case: Case) -> bool:
    """Whether the field that places a document is offered for a case (package P31, Task 12a, row 1.9): a confirmation opened without a PO
    number that waits for the buyer with nothing done on it, the case the runner may still link to an order that comes in (checked_again
    of aid/review/close.py), and not one that was replaced; and, as the second reader's finding 2 asks, a confirmation opened without a
    PO number whose run failed, with nothing done on it and not noted as handled (failed_unplaced of aid/review/placing.py), since the
    aid found no order for it either."""
    return (case.kind == "confirmation" and case.po_number is None and not marked_replaced(case.root)
            and (checked_again(case) is not None or failed_unplaced(case)))


def reasons_html(store, likely: list[Likely], strings: dict[str, str]) -> str:
    """The block under the field that places a document: why each order it offers is likely, one line to each in full (option_reason), under
    a heading, as HTML with every text escaped (an order's number and its supplier's name come from the document and the store); "" for no
    order. The field's own choices are short, since the field cut a reason off at 1366 pixels; these lines wrap (REVIEW_CSS)."""
    if not likely:
        return ""
    lines = "".join(f"<li>{escape(option_reason(store, one, strings))}</li>" for one in likely)
    return f'<p class="ia-place-why-head">{escape(strings["place_reasons_title"])}</p><ul class="ia-place-why">{lines}</ul>'


def _showable(item: aid_status.LookItem | None) -> bool:
    """Whether the order that is likely for the document of an item is shown beside it: any document that waits for the buyer, a file that
    the aid could not read (the kind "stuck") included, since an order may be named in its text or by its sender (the second reader's
    finding 3), though no field places it (_placeable)."""
    return item is not None and item.state == "look"


def _case_read(case: Case) -> _ItemRead:
    """The text and the sender of a case opened without a PO number as the field that places it reads them (the counterpart of _item_read for
    a document left to the buyer): the text of the first page of its first input file, the searchable copy for a scan, which is all the
    case keeps of its document (the e-mail's own text is not kept), and the address it kept as the sender (P26). A file that cannot be read
    has no text, and no error's text."""
    try:
        text = _first_page_text(case.input_files[0]) if case.input_files else ""
    except Exception:
        text = ""
    return _ItemRead(text, case.sender)


def _placing_of_case(case: Case, deps: Deps, cases_root: Path) -> _Placing:
    """The case as _case_read reads it, and the orders it is likely to belong to (likely_orders), by the store and the supplier addresses
    of the settings in `deps`."""
    read = _case_read(case)
    return _Placing(read, likely_orders(cases_root, deps.store, None, read.text, read.sender, deps.settings.supplier_emails))


def _order_pages_of(store: PoStore, po_number: str) -> list[bytes]:
    """The pages of the order `po_number` as the store holds it now, as the PO frame shows an order: its latest PDF version
    (PoStore.candidates of a confirmation); none for an order that is a look from an export, one the store does not hold, a number
    that is no name of a folder, and a PDF that cannot be rendered."""
    try:
        found = store.candidates(po_number, "confirmation")[-1:]
        return _pages(found[0].pdf_path) if found else []
    except Exception:                            # no page, and no error's text
        return []


def _doubt_text(found: list[Doubt], strings: dict[str, str]) -> str:
    """The doubts of a choice of order (doubts of aid/review/placing.py) in words, a paragraph each, every name and number as
    Markdown shows it as it is."""
    return "\n\n".join(strings[f"place_warn:{doubt.kind}"].format(names=", ".join(_literal(name) for name in doubt.names),
                                                                  supplier=_literal(doubt.supplier or "")) for doubt in found)


def review_label(lines: list[aid_status.CaseLine], language: str, items: Sequence[aid_status.LookItem] = ()) -> str:
    """The label of the tab "Beoordelen" for the cases as case_lines of aid/review/status.py gives them, and the documents the intake
    left to the buyer as review_items gives them: the tab's name with the number of cases that wait for the buyer (in review, or
    failed and not noted as handled: NEEDS) and of documents that wait for him, "Beoordelen (3)", and its name alone while none waits.
    The timer's queue_ticked and the relabel of the tabs at a language switch both name the tab by it, so that the label is the same
    whichever of the two runs last."""
    strings = STRINGS[language]
    waiting = sum(1 for line in lines if line.state in aid_status.NEEDS) + sum(1 for item in items if item.state == "look")
    return strings["review_tab_count"].format(n=waiting) if waiting else strings["review_tab"]


def _strip_html(lines: list[aid_status.CaseLine], aid: aid_status.Assistant | None, problems: list[aid_status.Problem], now: datetime,
                language: str, items: Sequence[aid_status.LookItem] = (), service: str | None = None) -> str:
    """The strip of the tab "Beoordelen" (see the module docstring) as HTML: a status word for each state it counts, "Ter beoordeling"
    always and any other only while its count is above 0, the documents the intake left to the buyer (`items`) that wait for him among
    them ("Zelf bekijken"), the cases that wait for the AI service named by `service` while an exploration service reads (its label,
    waits_for of aid/review/status.py) and else by Copilot; and when `aid` is given (the assistant as aid/review/status.py reads it, on
    the PC's own page with its settings file), a status word for each problem, the most urgent first, and a last line with the
    runner's last pass, the mailbox, the reader and the time of `now`. Every word goes through html.escape. A status word (round 2
    of the redesign, design section 6) is the icon of its tone (ICONS of aid/review/rows.py) and its words, without a filled pill; a
    problem keeps its tint (ia-strip-problem). The last line is an element of its own, #review-strip-meta, which the style rules
    place."""
    strings = STRINGS[language]
    counted = Counter(line.state for line in lines) + Counter(item.state for item in items)
    words = [_chips((_waits_text("chip", state, service, strings, n=counted[state]), tone) for state, tone in _CHIPS
                    if counted[state] or state == "review")]
    if aid is not None and problems:
        words.append(_chips(((_problem_text(problem, strings, service), "problem") for problem in problems), problem=True))
    parts = [f'<div class="ia-strip-words">{"".join(words)}</div>']
    if aid is not None:
        parts.append(f'<div class="meta" id="review-strip-meta">{escape(" · ".join(_strip_meta(aid, now, strings)))}</div>')
    return f'<div class="strip">{"".join(parts)}</div>'


def _chips(chips, problem: bool = False) -> str:
    """Status words of the strip, each (its words, its tone): the icon of its tone and its words; a problem of the assistant
    (`problem`) on its tint."""
    from aid.review.rows import ICONS
    kind = "ia-strip-word ia-strip-problem" if problem else "ia-strip-word"
    return "".join(f'<span class="{kind} tone-{tone}">{ICONS[tone]}<span>{escape(words)}</span></span>' for words, tone in chips)


def _problem_text(problem: aid_status.Problem, strings: dict[str, str], service: str | None = None) -> str:
    """A problem of the assistant in words: since when and for how many cases, as aid/review/status.py tells it, never an error's
    text; the documents that wait for the exploration service that reads by `service`, its label (waits_for)."""
    if problem.kind == "no_pass":
        return strings["problem:no_pass"].format(time=_moment(problem.since))
    if problem.kind in ("copilot_down", "copilot_refused", "service_wait"):
        since = _moment(problem.since) if problem.since is not None else ""
        # the save of the service's block, which tests the service again while it reads (the gate's P1)
        save = next((strings[f"settings_ai_save:{value}"] for value in aid_status.SERVICE_READERS
                     if strings[f"settings_reader:{value}"] == service), "")
        return strings[f"problem:{problem.kind}_{'one' if problem.n == 1 else 'many'}"].format(since=since, n=problem.n, service=service,
                                                                                            save=save)
    if problem.kind == "damaged":
        shown = ", ".join(problem.ids[:5]) + (" ..." if len(problem.ids) > 5 else "")
        return strings[f"problem:damaged_{'one' if problem.n == 1 else 'many'}"].format(n=problem.n, ids=shown)
    if problem.kind == "mailbox_error":
        return strings["problem:mailbox_error"].format(since=_moment(problem.since))
    if problem.kind == "orders_error":
        return strings["problem:orders_error"].format(folder=problem.detail, since=_moment(problem.since))
    if problem.kind == "disk_low":
        return strings["problem:disk_low"].format(gb=attention.gigabytes(problem.n, "nl" if strings is STRINGS["nl"] else "en"))
    return strings[f"problem:{problem.kind}"]


def _waits_text(key: str, state: str, service: str | None, strings: dict[str, str], **values) -> str:
    """The words of a state under `key` ("chip", "state" or "todo"), with `values`: for a case that waits for the AI service
    ("copilot_wait") while an exploration service reads, those that name the service by `service`, its label (waits_for of
    aid/review/status.py), in place of Copilot ("<key>:service_wait"); else those of the state, as they were."""
    if state == "copilot_wait" and service is not None:
        return strings[f"{key}:service_wait"].format(service=service, **values)
    text = strings[f"{key}:{state}"]
    return text.format(**values) if values else text


def _strip_meta(aid: aid_status.Assistant, now: datetime, strings: dict[str, str]) -> list[str]:
    """The last line of the strip, in its parts: the runner's last pass (none before the first), the mailbox as the settings tab
    tells it, the reader, and the time the strip was read."""
    parts = [strings["strip_pass"].format(time=_clock(aid.last_pass, now))] if aid.last_pass is not None else []
    mailbox = aid.mailbox
    if mailbox.state == "read":
        parts.append(strings["strip_mailbox:read"].format(last=_clock(mailbox.last_sync, now)))
    elif mailbox.state == "unread":
        parts.append(strings["strip_mailbox:unread"].format(since=_clock(mailbox.connected_at, now) if mailbox.connected_at else "?"))
    else:
        parts.append(strings[f"strip_mailbox:{mailbox.state}"])
    return [*parts, strings[f"strip_reader:{aid.reader}"], strings["strip_updated"].format(time=_clock(now, now))]


def _all_html(lines: list[aid_status.CaseLine], asking: set[str], language: str, items: Sequence[aid_status.LookItem] = (),
              service: str | None = None, noted: Mapping[str, str] | None = None, attaching: Collection[str] = (),
              statusing: Collection[str] = ()) -> str:
    """The table of the fold under the strip (see the module docstring): for each case of `lines` and each document the intake left to
    the buyer (`items`), the time it came in, its order or "Document <its file>", its state as a chip and what the buyer does, which
    for a closed case is to enter its changes while they stand on the list In Exact invoeren (`asking` holds those cases) and to attach
    its confirmation (`attaching` holds those cases); a case that
    waits for the AI service while an exploration service reads names the service, `service` (_waits_text). Those that wait for the
    buyer come first, then the others, each newest first, the cases in the order of `lines` where two times are the same; one sentence
    when there is none. A closed case with nothing to do whose notes say something (`noted`, notes_view.row_texts) shows that in place of "Niets te
    doen". Every name goes through html.escape."""
    strings = STRINGS[language]
    if not lines and not items:
        return f'<p class="empty">{escape(strings["review_all_none"])}</p>'
    head = "".join(f"<th>{escape(strings[f'all_column:{column}'])}</th>" for column in ("time", "case", "state", "todo"))
    rows = [(line.state in aid_status.NEEDS, line.opened_at,
             _all_row(line.opened_at, _order(line, strings), line.state, _todo(line, asking, attaching, statusing), language, service,
                      (noted or {}).get(line.case_id))) for line in lines]
    rows += [(item.state == "look", item.time, _all_row(item.time, strings["item_name"].format(file=item.file), item.state,
                                                        "look" if item.state == "look" else "nothing", language)) for item in items]
    rows.sort(key=lambda row: row[1], reverse=True)          # stable: the order of `lines` stays where two times are the same
    rows.sort(key=lambda row: not row[0])
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(row for _, _, row in rows)}</tbody></table>"


def _all_row(moment: datetime, name: str, state: str, todo: str, language: str, service: str | None = None, note: str | None = None) -> str:
    """A row of the fold's table: the time, the name of the case or document, its state as a chip and what the buyer does ("todo:"),
    both naming the exploration service that reads, `service`, for a case that waits for it (_waits_text). What the notes of the case say
    (`note`) stands in place of "Niets te doen", and behind anything else the buyer does."""
    strings = STRINGS[language]
    shown = _waits_text("state", state, service, strings) if state == "copilot_wait" else aid_status.state_text(state, language)
    return (f"<tr><td>{_moment(moment)}</td><td>{escape(name)}</td>"
            f'<td><span class="chip {_TONE[state]}">{escape(shown)}</span></td>'
            f"<td>{escape(' '.join(part for part in ('' if note and todo == 'nothing' else _waits_text('todo', todo, service, strings), note) if part))}"
            f"</td></tr>")


def _order(line: aid_status.CaseLine, strings: dict[str, str]) -> str:
    """The order of a case in words, "Inkooporder 250107 (S07)", the supplier once the case has a result."""
    supplier = f" ({line.supplier})" if line.supplier else ""
    return f"{strings['po_document']} {line.po_number or strings['unknown_po']}{supplier}"


def _todo(line: aid_status.CaseLine, asking: set[str], attaching: Collection[str] = (), statusing: Collection[str] = ()) -> str:
    """What the buyer does for a case, by its state: the key after "todo:". A closed case whose changes stand on the list In Exact
    invoeren (`asking`), whose confirmation waits to be attached (`attaching`) or of which only the status waits to be set
    (`statusing`, the switch hand_helpers) says what is left there."""
    if line.state in _CLOSED:
        changed = line.case_id in asking
        if line.case_id in attaching:
            return "closed_changes_attach" if changed else "closed_attach"
        if line.case_id in statusing:
            return "closed_changes_status" if changed else "closed_status"
        return "closed_changes" if changed else "nothing"
    return "nothing" if line.state == "handled" else line.state


def _moment(moment: datetime) -> str:
    """A time of the strip and of its fold as dd-mm-yyyy HH:MM, in the local time of this PC."""
    return _local(moment).strftime("%d-%m-%Y %H:%M")


def _clock(moment: datetime, now: datetime) -> str:
    """A time of the strip's last line: HH:MM on the day of `now`, else as _moment."""
    moment = _local(moment)
    return moment.strftime("%H:%M") if moment.date() == _local(now).date() else _moment(moment)


def _local(moment: datetime) -> datetime:
    """The time in the local time of this PC, without a zone; a time without a zone is local time already."""
    return moment.astimezone().replace(tzinfo=None) if moment.utcoffset() is not None else moment


def _formed(value: str, field: str, language: str) -> str:
    """A value of a row in the form of the language, as the tab "In Exact invoeren" shows a value (hand_list._value): a price or a
    quantity in normal form (aid/schema.py) with the decimal mark of the language, 12,50 in Dutch and 12.50 in English, and a day, a
    week or a range of days as 16-11-2026, "week 47 (2026): 16-11-2026 t/m 20-11-2026" ("to" in English) or its two days joined by "/"; the unit for pieces
    by its label. Leave a value that the reader could not read or that has no label as it is."""
    if field in ("price", "quantity") and _NUMBER.fullmatch(value):
        return hand_list._value(value, "po_line_price", language)
    if field == "unit" and value == "pc":
        return STRINGS[language]["unit:pc"]
    return hand_list._value(value, "po_line_date", language) if field == "delivery_date" else value


def _place(source: str, strings: dict[str, str]) -> str:
    """Where a value was read, as a decision row says it after "Gelezen op de inkooporder" or "Gelezen bij de leverancier": its page
    and line in words and the text of that line as it was read, " (pagina 1, regel 8): 1 KM-0701 ...", from a source as the view
    cites it ("p1 r8: <text>", aid/review/app.py); a source in another form as it is. The text is escaped for Markdown."""
    found = _SOURCE.match(source)
    if found is None:
        return f": {hand_list._markdown(source)}"
    text = hand_list._markdown(source[found.end():])
    return f" ({strings['source_place'].format(page=found[1], line=found[2])})" + (f": {text}" if text else "")


def _describe(row: FlagRow, language: str) -> str:
    """The left of the decision row of a review item of before round 2 of the redesign (spec 2.1.1; layout B draws _point_html, and
    only tests call this one), as Markdown in the language, each fact once: the field and the line
    in bold ("Prijs, regel 1"); the purchase order's value first and the supplier's after it, in the form of the language (_formed),
    with the reason by its label ("Inkooporder 12,50 → leverancier 14,00 · Prijsverschil boven de drempel"); and as meta, a paragraph
    each, what a price row says of its basis (basis_text), then where each value was read (_place), the lines whose marks the
    documents show. A row without values has no line of values, and one whose item names no field and no line (an item about the
    whole case) is headed by its reason, which is then not said again. No item id: the column Punt of the lists has it."""
    strings = STRINGS[language]
    line = f"{strings['line_word']} {hand_list._markdown(row.line)}" if row.line else ""
    head, reason = ", ".join(part for part in (_field(strings, row.field), line) if part), _reason(strings, row.reason)
    po, doc = (hand_list._markdown(_value(row, value, language)) for value in (row.po_value, row.doc_value))
    supplier = strings["doc_value"]
    if po:
        values = f"{strings['po_value']} {po}" + (f" → {supplier[:1].lower()}{supplier[1:]} {doc}" if doc else "")
    else:
        values = f"{supplier} {doc}" if doc else ""
    title = head or reason
    paragraphs = [f"**{title}**" if title else "", " · ".join(part for part in (values, reason if head else "") if part)]
    paragraphs += basis_text(row, language, place=True)
    paragraphs += [f"{strings[key]}{_place(source, strings)}" for key, source in (("source_po", row.po_source), ("source_doc", row.doc_source))
                   if source]
    return "\n\n".join(paragraph for paragraph in paragraphs if paragraph)


def can_ask(row: FlagRow) -> bool:
    """Whether a question to the supplier can be made about the row: not for a point that could not be compared for a reason no sentence
    says (no price on the order, an unreadable source and the like), since nothing can be said about it; the buyer writes to the
    supplier himself (messaging.sentences, SAYABLE)."""
    return row.reason not in get_args(Reason) or askable_reason(row.reason)


def overtaken_points(case: Case, settings) -> dict[str, dict[str, str]]:
    """The points of a case whose value a newer confirmation has overtaken (linked.overtaken), by language and item id, the sentence that
    the point shows and that holds the close once; empty without the setting linked_confirmations and when there is none."""
    if not settings.linked_confirmations:
        return {}
    found = linked.overtaken(case.root.parent, case)
    return {language: {item_id: STRINGS[language]["overtaken"].format(case=other, value=_formed(value, field, language))
                       for item_id, (other, field, value) in found.items()} for language in ("nl", "en")} if found else {}


def doubtful_points(case: Case) -> dict[str, dict[str, dict[str, str]]]:
    """The points that ask whether a message left (ReviewItem.announced), by item id: per language what closing does with each of their
    two choices, naming the address and the subject of the message. A point whose message cannot be read any more is left out."""
    found = {}
    for item in _saved_result(case).review_items:
        line = announcement(case, item.announced) if item.announced and not item.settled else None
        if line is not None:
            message = line["message"]
            keys = {choice: f"effect_doubt_{choice}" for choice in DOUBT_CHOICES}
            if line["template"] == REAPPROVAL:                    # the approver sends no answer that the case would wait for
                keys["sent"] += "_approval"
            found[item.item_id] = {language: {choice: STRINGS[language][key].format(to=", ".join(message["to"]), subject=message["subject"])
                                              for choice, key in keys.items()} for language in ("nl", "en")}
    return found


def _decision_choices(row: FlagRow, kind: str, strings: dict[str, str], again: bool = False, askable: frozenset[str] | None = None,
                      doubtful: bool = False) -> list[tuple[str, str]]:
    """The decisions offered on a row: "ask" only on an item with a finding, or on the item of a bounce or a silence of a question
    the run asked itself (`again`: asked_by_the_run of aid/pipeline.py, the question is asked again), not on a cart, not on an
    item that asks for a look in Exact after a write of the aid (see decide), and only where the close makes a question of it
    (`askable`: ask_now of aid/review/close.py; can_ask when the close could not say)."""
    if doubtful:                                  # did the message leave? two choices of its own and no other
        return [(strings[f"short:{choice}"], choice) for choice in DOUBT_CHOICES]
    asked = (bool(row.field) or again) and kind != "cart" and row.reason not in LOOKS and (
        row.item_id in askable if askable is not None else can_ask(row))
    # the short words of layout B (round 2 of the redesign, Task 2), each with today's full sentence as its title (PAGE_JS)
    return [(strings[f"short:{decision}"], decision) for decision in get_args(Decision) if decision not in DOUBT_CHOICES and (decision != "ask" or asked)]


EvidenceTarget = tuple[str, int, tuple[float, float, float, float]]


def _point_evidence(number: int, targets: Sequence[EvidenceTarget], strings: dict[str, str]) -> str:
    if not targets:
        return ""
    data = escape(json.dumps(targets), quote=True)
    name = escape(strings["review_evidence_point"].format(n=number), quote=True)
    return (f'<button type="button" class="ia-show-evidence" aria-label="{name}" data-evidence="{data}">'
            f'{escape(strings["review_evidence"])}</button>')


def _point_html(row: FlagRow, language: str, number: int, evidence: Sequence[EvidenceTarget] = (),
                earlier: point_help.History | None = None, facts: point_facts.Rendered | None = None, newer: str = "") -> str:
    """A point's block in the decision panel of layout B (round 2 of the redesign, Task 2; the picture beoordelen-b), as HTML in the
    language, each fact once, as _describe says it: a head with the point's number, the field and the line ("Prijs, regel 1"), or
    the reason of an item about the whole case, and its state word ("Te besluiten", and "Besloten", of which the style rules show
    the one that the point's choice gives, the page's script naming the decision taken in the second); the values in the form of the
    language (_formed), with the purchase order first; the reason by its label when the head does not say it; what a price
    row says of its basis (basis_text, P29), a paragraph each, with the line it was read on, and after the pack and scan sentences the check of a
    delivery date beside a week (check_text, "18-01-2027 valt niet in week 4 (2027): 7 dagen ervoor."), so that the buyer sees it beside the
    price without opening a fold; a closed fold of the other prices of the article of a point "price above threshold" (`earlier`,
    the history of aid/review/point_help.py, left out while the aid knows no other price), before the fold "Bron"; and that fold
    "Bron" with where each value was read (_place), the lines whose marks the documents show. Every text is escaped."""
    from aid.review.rows import ICONS
    strings = STRINGS[language]
    line = f"{strings['line_word']} {row.line}" if row.line else ""
    head, reason = ", ".join(part for part in (_field(strings, row.field), line) if part), _reason(strings, row.reason)
    po, doc = (_value(row, value, language) for value in (row.po_value, row.doc_value))
    if row.field == "delivery_date":                        # a range of days with t/m on the point, never with a slash
        po, doc = (size_facts.day_words(raw, language) if "/" in raw else shown_text for raw, shown_text in ((row.po_value, po), (row.doc_value, doc)))
    doc = facts.doc_value if facts is not None and facts.doc_value and doc else doc       # the price the supplier states, not the rounded one
    values = [
        f'<span class="ia-point-value"><span>{escape(strings[key])}</span> <strong>{escape(value)}</strong></span>'
        for key, value in (("po_value", po), ("doc_value", doc)) if value
    ]
    # the state word of a decided point is a word of its own (ia-point-word), "Besloten" until the page's script writes the short
    # word of the chosen choice in it (the picture beoordelen-b shows the decision taken)
    states = (f'<span class="ia-point-state ia-point-open">{ICONS["attention"]}{escape(strings["point_open"])}</span>'
              f'<span class="ia-point-state ia-point-decided">{ICONS["done"]}<span class="ia-point-word">'
              f'{escape(strings["point_decided"])}</span></span>')
    parts = [f'<p class="ia-point-head"><span class="ia-point-no">{number}</span> <strong>{escape(head or reason)}</strong> {states}</p>']
    arrow = ' <span class="ia-point-arrow" aria-hidden="true">→</span> '
    parts += [f'<p class="ia-point-values">{arrow.join(values)}</p>'] if values else []
    parts += [f'<p class="ia-point-reason">{escape(reason)}</p>'] if head and reason else []
    parts += [f'<p class="ia-point-verdict">{escape(newer)}</p>'] if newer else []      # a newer confirmation names another value
    parts += [f'<p class="ia-point-basis">{escape(sentence)}</p>' for sentence in basis_text(row, language, place=True, markdown=False)]
    parts += [f'<p class="ia-point-pack">{escape(sentence)}</p>' for sentence in pack_text(row, language)]
    parts += [f'<p class="ia-point-scan">{escape(sentence)}</p>' for sentence in scan_text(row, language)]
    parts += [f'<p class="ia-point-check">{escape(sentence)}</p>' for sentence in check_text(row, language)]
    parts += [point_help.earlier_html(earlier, language)] if earlier is not None and earlier.entries else []
    if facts is not None:
        parts += [f'<p class="ia-point-verdict">{escape(facts.verdict)}</p>'] if facts.verdict else []
        parts += [f'<p class="ia-point-facts">{escape(facts.facts)}</p>'] if facts.facts else []
        parts += [facts.note] if facts.note else []
    sources = [f"<p>{escape(strings[key])}{escape(_place_plain(source, strings))}</p>"
               for key, source in (("source_po", row.po_source), ("source_doc", row.doc_source)) if source]
    links = _point_evidence(number, evidence, strings) + (point_facts.fold_html(facts.fold, strings) if facts is not None else "")
    if sources:
        links += f'<details class="ia-point-source"><summary>{escape(strings["review_source"])}</summary>{"".join(sources)}</details>'
    if links:
        parts.append(f'<div class="ia-point-links">{links}</div>')
    return "".join(parts)


def _place_plain(source: str, strings: dict[str, str]) -> str:
    """Where a value was read, as _place says it, as plain text, for a block of HTML that escapes it (_point_html)."""
    found = _SOURCE.match(source)
    if found is None:
        return f": {source}"
    text = source[found.end():]
    return f" ({strings['source_place'].format(page=found[1], line=found[2])})" + (f": {text}" if text else "")


def _list_day(moment: datetime) -> str:
    """The time a case came in as the case list of layout B shows it: dd-mm HH:MM."""
    return moment.strftime("%d-%m %H:%M")


def _list_case_label(summary: CaseSummary, strings: dict[str, str]) -> str:
    """A case in the case list of layout B (round 2 of the redesign, Task 2): two short lines, its order, then its supplier, its number
    of points and the time it came in, "Inkooporder 250106" and "S06 · 3 punten · 03-12 09:00", with its status when it is not in
    review and the mark of a try-out, as _case_label says them. The supplier stands on the second line, so that the first fits the
    list's width in both languages."""
    supplier = f"{summary.supplier} · " if summary.supplier else ""
    items = strings["item_one"] if summary.items == 1 else strings["items_many"].format(n=summary.items)
    try:
        day = _list_day(datetime.fromisoformat(summary.opened_at))
    except ValueError:
        day = summary.opened_at
    status = "" if summary.status == "review" else f", {strings[f'status:{summary.status}']}"
    mark = f" {strings['hand_tryout']}" if summary.tryout else ""
    return (f"{strings['po_document']} {summary.po_number or strings['unknown_po']}\n"
            f"{supplier}{strings['review_list_line'].format(items=items, time=day)}{status}{mark}")


def _list_failed_label(line: aid_status.CaseLine, strings: dict[str, str], tryout: bool, handled: bool = False) -> str:
    """A failed case in the case list of layout B: its order, then its supplier and "mislukt, zelf bekijken" ("mislukt, door u
    afgehandeld" once the buyer noted it as handled, while it stays on screen), and the mark of a try-out."""
    supplier = f"{line.supplier} · " if line.supplier else ""
    mark = f" {strings['hand_tryout']}" if tryout else ""
    state = strings["case_failed_handled" if handled else "case_failed_look"]
    return f"{strings['po_document']} {line.po_number or strings['unknown_po']}\n{supplier}{state}{mark}"


def _list_item_label(item: aid_status.LookItem, strings: dict[str, str]) -> str:
    """A document the intake left to the buyer in the case list of layout B: "Document <its file>", then its state ("Zelf bekijken",
    or "Door u afgehandeld" once the buyer noted it as handled, while it stays on screen) and its time."""
    state = strings["state:look" if item.state == "look" else "state:looked"]
    return f"{strings['item_name'].format(file=item.file)}\n{strings['review_list_line'].format(items=state, time=_list_day(item.time))}"


def _list_kept_label(cases_root: Path, case_id: str, strings: dict[str, str]) -> str:
    """A case on screen that left the list, in the case list of layout B (after the second reader): on two short lines as any case of
    the list, its state on the second, as _kept_label says it: its status ("S07 · 1 punt · 12-11 09:00, afgesloten"), "mislukt,
    door u afgehandeld" for a failed case noted as handled, "Door u afgehandeld" for a document; its id when it can no longer be
    read."""
    if aid_status.is_item(case_id):
        item = aid_status.look_item(cases_root, case_id)
        return _list_item_label(item, strings) if item is not None else case_id
    try:
        meta = json.loads((Path(cases_root) / case_id / "case.json").read_text(encoding="utf-8"))
        summary = _points_summary(case_id, meta, _saved_result(load_case(cases_root, case_id)))
        tryout = case_is_tryout(cases_root, case_id)
        if summary.status != "failed":
            return _list_case_label(summary.model_copy(update={"tryout": tryout}), strings)
        opened = _local(datetime.fromisoformat(summary.opened_at))
        line = aid_status.CaseLine(case_id, summary.po_number, summary.supplier, opened, "failed", None)
        return _list_failed_label(line, strings, tryout, handled=(Path(cases_root) / case_id / aid_status.HANDLED_FILE).exists())
    except (OSError, ValueError, KeyError):
        return case_id


# The group of each kind of case in the case list of layout B, one letter each, which the list's classes give the page's script
# (list_classes in _page): a case for review, a failed case, a document left to the buyer, a case on screen that left the list.
_LIST_GROUPS = {"review": "r", "failed": "f", "look": "l", "gone": "g"}


def _list_classes(groups: str, language: str) -> list[str]:
    """The classes of the case list of layout B: a frame that scrolls inside itself and fades out at its foot, the group of each case
    in the list's order (ia-groups- and a letter of _LIST_GROUPS per case) and the language of its labels (ia-lang-), from which the
    page's script draws the headings of the groups in the language of the labels they stand over."""
    return ["ia-scroll", "ia-fade", f"ia-groups-{groups}", f"ia-lang-{language}"]


class PointGroup(NamedTuple):
    """A point of the case on the page (P25, point_groups): one review item, or the items "match uncertain" of one supplier's line."""
    number: int                                  # 1, 2, ... in the order of the items, a group at its first item
    item_ids: tuple[str, ...]
    line: int | None                             # the supplier's line that could not be paired (Unpaired.line); None for one item
    cause: str | None                            # "unsure", "missing" or "other" for such a line (Unpaired.cause); None for one item


def point_groups(rows: list, case: dict) -> list[PointGroup]:
    """The points of a case (P25 points 2 and 3): the rows of the review items among `rows` (as decision_rows shows them, by the
    number of their item), each a point of its own, but the items "match uncertain" of one line of the supplier, which are one point
    together: the items in case["unpaired"] (the view's Unpaired, by item id, which show keeps in the state of the case) with the same
    supplier's lines. A point carries its line and the cause of the pairing that failed. The points are numbered 1, 2, ... in the
    order of the items, a group at its first item; the marks on the documents carry these numbers (numbered_marks). A case without
    "unpaired" has one point per item."""
    unpaired = (case or {}).get("unpaired") or {}
    points: list[tuple[list[str], int | None, str | None]] = []
    lines: dict[tuple[str, ...], list[str]] = {}
    for row in sorted((row for row in rows if _REVIEW_ITEM.fullmatch(row.item_id)), key=lambda row: int(row.item_id[2:])):
        one = unpaired.get(row.item_id)
        if one is None:
            points.append(([row.item_id], None, None))
        elif tuple(one.doc_lines) in lines:
            lines[tuple(one.doc_lines)].append(row.item_id)
        else:
            lines[tuple(one.doc_lines)] = [row.item_id]
            points.append((lines[tuple(one.doc_lines)], one.line, one.cause))
    return [PointGroup(number, tuple(item_ids), line, cause) for number, (item_ids, line, cause) in enumerate(points, 1)]


def group_words(group: PointGroup, language: str) -> tuple[str, str]:
    """The heading of the point of a line that could not be paired, "Regel {n}: niet gekoppeld", and the one sentence of its cause
    (design of round 2, section 6), in the language; ("", "") for a point that is one item."""
    if group.cause is None:
        return "", ""
    strings, line = STRINGS[language], group.line if group.line is not None else "?"
    return strings["p25_unpaired:heading"].format(n=line), strings[f"p25_unpaired:{group.cause}"].format(n=line)


def _points_of(result: CaseResult) -> list[PointGroup]:
    """The points of a case as its saved result gives them, as point_groups counts them on the page: each review item that is not
    settled a point, but the items "match uncertain" of one supplier's line, which are one (the Unpaired of aid/review/app.py, whose
    line and cause the count does not need, so that the reading is not read)."""
    unpaired, _, _ = _unpaired(result, None)
    items = [FlagRow(item_id=item.item_id, field="", line="", po_value="", doc_value="", po_source="", doc_source="", thumbnail=None)
             for item in result.review_items if not item.settled]
    return point_groups(items, {"unpaired": unpaired})


def _points_summary(case_id: str, meta: dict, result: CaseResult) -> CaseSummary:
    """A case as _summary of aid/review/app.py gives it, with its number of points in place of its number of review items (P25, round
    2 of the redesign, Task 3): the items "match uncertain" of one supplier's line count as one point, as the decision panel shows
    them (point_groups), so that the case list, the dropdown "Zaak" and the panel's title count as the panel does. A review item
    whose id is no item id of the pipeline, which point_groups leaves out, still counts as one."""
    summary = _summary(case_id, meta, result)
    merged = sum(len(group.item_ids) - 1 for group in _points_of(result))
    return summary.model_copy(update={"items": summary.items - merged})


def _points_left(result: CaseResult, standing: dict) -> int:
    """The points of a case left to decide (P25): those with an item that is not settled, is no message of a close that was not sent,
    and has no decision that stands, as row_note and left_counted counted the items before; a point of a line that could not be paired
    is left while one of its items is."""
    left = (required_review_items(result) | unsent_points(result)) - standing.keys()
    groups = _points_of(result)
    grouped = {item_id for group in groups for item_id in group.item_ids}
    return sum(1 for group in groups if left.intersection(group.item_ids)) + len(left - grouped)


def _left_text(case: Case, result: CaseResult, standing: dict, settings: Settings, strings: dict[str, str]) -> str:
    """What is left to decide on the case (_points_left), as the note of a decision row and the line under "Zaak afsluiten" say it. With
    nothing left to decide, a question of an earlier close can still wait for an address: while the supplier has none, the next close
    keeps the case open, so the line says to save the address or to choose otherwise."""
    left = _points_left(result, standing)          # a point of a line that could not be paired counts once (P25)
    if left:
        return strings["row_left_one"] if left == 1 else strings["row_left_many"].format(n=left)
    if any(item.reason == UNADDRESSED and not item.settled and item.item_id not in standing for item in result.review_items):
        try:
            if supplier_address(settings, _context(case, result).supplier, case)[0] is None:
                return strings["row_address_left"]
        except (OSError, ValueError, KeyError):
            pass
    return strings["row_all_decided"]


def _candidates(case: Case) -> dict[str, tuple[list[DocLine], list[DocLine]]]:
    """The two candidate lines of each review item "match uncertain" of a case (P25 point 3), by item id: the lines of the purchase
    order's selected version and of the reading of the supplier's document that the uncertain pair names, as the case's records
    hold them; none for a case whose records cannot be read, and a line a record lacks is left out."""
    try:
        result = _saved_result(case)
        version = _selected_version(case, result)
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    if result.findings is None:
        return {}
    reading = _reading(case)
    by_id = findings_by_id(result.findings)
    po_lines = {line.line_id: line for line in (version.document.lines if version is not None else [])}
    doc_lines = {line.line_id: line for line in (reading.lines if reading is not None else [])}
    found = {}
    for item in result.review_items:
        finding = by_id.get(item.finding_id)
        if getattr(finding, "reason", None) == "match uncertain" and hasattr(finding, "doc_line_ids"):
            found[item.item_id] = ([po_lines[one] for one in finding.po_line_ids if one in po_lines],
                                   [doc_lines[one] for one in finding.doc_line_ids if one in doc_lines])
    return found


def _candidate_html(line: DocLine, strings: dict[str, str]) -> str:
    """A candidate line as the picture beoordelen-b-mu10 draws it, in HTML: on its first line its number and description, "regel 1:
    Terugslagklep DN20", on its second its values, "KM-0101 · 6 st · 20,00", its item code, quantity and unit, price and discount,
    each as its text on the document and each in a span that does not break (ia-p25-value), so that a code never parts at its
    hyphen; a value without a text is left out, and a line without a description has its values on its first line. Escaped."""
    def text(value: DocValue) -> str:
        return (value.text or value.value or "").strip()
    amount = " ".join(part for part in (text(line.quantity), text(line.unit)) if part)
    values = " · ".join(f'<span class="ia-p25-value">{escape(value)}</span>'
                        for value in (text(line.item_code), amount, text(line.unit_price), text(line.discount_pct)) if value)
    head = " ".join(part for part in (f"{strings['line_word']} {line.line_id}:", text(line.description)) if part)
    return escape(head) + ("<br>" if text(line.description) and values else " " if values else "") + values


def _group_html(group: PointGroup, candidates: dict, language: str, rows: list | tuple = (),
                evidence: Sequence[EvidenceTarget] = (), facts: point_facts.Rendered | None = None) -> str:
    """The block of the point of a line that could not be paired in the decision panel of layout B (P25 points 2 and 3, design of
    round 2, section 6), as HTML in the language, as _point_html draws a point: a head with the point's number, its heading "Regel 1:
    niet gekoppeld" (group_words) and its state word; the one sentence of its cause, in the ink of a point's values; and the two
    candidate lines, the purchase order's first, as the picture beoordelen-b-mu10 draws them: a list whose side names ("Inkooporder",
    "Leverancier") stand quiet in a column of their own beside each line (ia-p25-lines, _candidate_html). Between the sentence and
    the candidate lines, what the rows of the point's items (`rows`, as the lists hold them) say of a price basis (basis_text, P29),
    a paragraph each as _point_html has them, so that a unit price read under a basis from a column title is not judged beside the
    order's price per one without it. Every text is escaped; the list's rules are in REVIEW_CSS of aid/review/look.py."""
    from aid.review.rows import ICONS
    strings = STRINGS[language]
    heading, sentence = group_words(group, language)
    states = (f'<span class="ia-point-state ia-point-open">{ICONS["attention"]}{escape(strings["point_open"])}</span>'
              f'<span class="ia-point-state ia-point-decided">{ICONS["done"]}<span class="ia-point-word">'
              f'{escape(strings["point_decided"])}</span></span>')
    parts = [f'<p class="ia-point-head"><span class="ia-point-no">{group.number}</span> <strong>{escape(heading)}</strong> {states}</p>',
             f'<p class="ia-point-values">{escape(sentence)}</p>']
    # what the price item of the line says of its basis (P29), as the block of a single point says it, before the candidate lines
    by_item = {row.item_id: row for row in rows}
    parts += [f'<p class="ia-point-basis">{escape(said)}</p>' for item_id in group.item_ids if item_id in by_item
              for said in basis_text(by_item[item_id], language, place=True, markdown=False)]
    # the values of the line that the proof of a scan refused, as the items of the point hold them: each once, though every item holds it
    scanned = dict.fromkeys(said for item_id in group.item_ids if item_id in by_item for said in scan_text(by_item[item_id], language))
    parts += [f'<p class="ia-point-scan">{escape(said)}</p>' for said in scanned]
    po, doc = candidates.get(group.item_ids[0], ([], []))
    lines = "".join(f'<dt>{escape(strings[side])}</dt><dd>{_candidate_html(line, strings)}</dd>'
                    for side, found in (("po_value", po), ("doc_value", doc)) for line in found)
    if lines:
        parts.append(f'<dl class="ia-p25-lines">{lines}</dl>')
    if facts is not None:
        parts += [facts.note] if facts.note else []
    link = _point_evidence(group.number, evidence, strings) + (point_facts.fold_html(facts.fold, strings) if facts is not None else "")
    if link:
        parts.append(f'<div class="ia-point-links">{link}</div>')
    return "".join(parts)


def basis_note(lists: dict, shown: set, language: str) -> str:
    """The line under the points of the decision panel of layout B on the prices that were compared under a price basis their line
    did not state (read in a title or in words, worked out from the line amount, or assumed per 1: basis_text) and that have no
    point in the panel: the rows of the lists "flags" and "matches" of a price whose item id is not in `shown` (the items the panel
    draws), with such a basis and none in doubt. They are said with the reason in the column Reden of the lists only, which stand in
    the closed fold "Vergelijking" in layout B, so the panel counts them and points there, as HTML in the language, escaped;
    "" when there is none."""
    def elsewhere(row: FlagRow) -> bool:
        return (row.field == "price" and row.item_id not in shown and bool(row.bases)
                and all(one.basis.doubt is None for one in row.bases) and bool(basis_text(row, language, place=False)))
    count = sum(elsewhere(row) for name in ("flags", "matches") for row in lists.get(name, []))
    if not count:
        return ""
    strings = STRINGS[language]
    said = strings["basis:elsewhere_one"] if count == 1 else strings["basis:elsewhere_many"].format(n=count)
    return f'<p class="ia-basis-note">{escape(said)}</p>'


def numbered_marks(marks: list[LineMark], groups: list[PointGroup]) -> list[LineMark]:
    """The marks, each with the number of the point its item is in (point_groups); a mark of an item in no point keeps none."""
    numbers = {item_id: group.number for group in groups for item_id in group.item_ids}
    return [mark.model_copy(update={"number": numbers.get(mark.item_id)}) for mark in marks]


def _evidence_targets(side: str, images: Sequence, marks: list[LineMark]) -> dict[int, EvidenceTarget]:
    """Each point's first marked line on this document, scaled to the page so it works at any zoom."""
    targets = {}
    for mark in marks:
        if mark.number is None or mark.number in targets or not 1 <= mark.page <= len(images):
            continue
        width, height = images[mark.page - 1].size
        left, top, right, bottom = mark.box
        targets[mark.number] = (side, mark.page, (left / width, top / height, right / width, bottom / height))
    return targets


def _marked(images: list, marks: list[LineMark]) -> list:
    """The page images of a document with the marks of the view drawn on them (see the module docstring): the box of each mark,
    MARK_PAD pixels wider on every side, keeps the line's ink and takes the tint of attention as its ground, multiplied in as a marker
    does, inside an edge of MARK_EDGE pixels in the mark colour of attention (TONES of aid/review/look.py), dashed (MARK_DASH) for a
    line of a line that could not be paired (LineMark.dashed). A mark with a number (numbered_marks) has it in white in a disc of
    NUMBER_DISC pixels in that mark colour, at the height of the mark in the page's left margin (_page_margin): left of the page's
    ink and of every mark on the page, so that a mark whose line starts in the middle of the page never has its disc on the ink of
    the page; a page whose margin is narrower than NUMBER_ROOM pixels has no discs. A line that two rows cite is marked once, as the
    first of them, with a disc for each point among them, side by side from the left in the order of their numbers (as many as the
    margin holds, the first numbers first), so that every point can be found on the page. Nothing else of an image changes, and a
    page without a mark is its image as it was. A box that does not lie on
    its image, which the view never gives (aid/review/app.py), is not drawn, nor is one that is no box of numbers, so that drawing a
    mark never raises into the page."""
    from PIL import Image, ImageChops, ImageDraw

    tone = TONES["attention"]
    boxes: dict[int, dict] = {}
    numbers: dict[tuple, list[int]] = {}             # the points of each line, each once, in the order of their numbers
    for found in marks:
        boxes.setdefault(found.page, {}).setdefault(found.box, found)     # each line once, in the order of the rows
        if found.number is not None and found.number not in numbers.setdefault((found.page, found.box), []):
            numbers[(found.page, found.box)].append(found.number)
    shown = []
    for number, image in enumerate(images, 1):
        if number not in boxes:
            shown.append(image)
            continue
        image = image.convert("RGB")
        numbered = any(mark.number is not None for mark in boxes[number].values())
        margin = _page_margin(image, boxes[number].values()) if numbered else 0      # measured before a mark is drawn
        draw = ImageDraw.Draw(image)
        for box, mark in boxes[number].items():
            if not (all(math.isfinite(value) for value in box) and box[0] < box[2] and box[1] < box[3]
                    and box[0] < image.width and box[2] > 0 and box[1] < image.height and box[3] > 0):
                continue                         # not on the image: nothing of it to draw
            left, top = max(0, math.floor(box[0]) - MARK_PAD), max(0, math.floor(box[1]) - MARK_PAD)
            right, bottom = min(image.width - 1, math.ceil(box[2]) + MARK_PAD), min(image.height - 1, math.ceil(box[3]) + MARK_PAD)
            area = (left, top, right + 1, bottom + 1)
            image.paste(ImageChops.multiply(image.crop(area), Image.new("RGB", (right + 1 - left, bottom + 1 - top), tone.tint)), area[:2])
            if mark.dashed:
                _dashed_edge(draw, (left, top, right, bottom), tone.mark)
            else:
                draw.rectangle((left, top, right, bottom), outline=tone.mark, width=MARK_EDGE)
            if margin >= NUMBER_ROOM:
                points = sorted(numbers.get((number, box), []))
                room = 1 + (margin - NUMBER_ROOM) // (NUMBER_DISC + 2)            # the discs the margin holds side by side
                drawn = points[:room]
                for place, point in enumerate(drawn):
                    _number_disc(draw, point, margin, (top + bottom) // 2, tone.mark, len(drawn) - 1 - place)
        shown.append(image)
    return shown


def _page_margin(image, marks) -> int:
    """The width of the left margin of a page image before its marks are drawn: the least left edge of its ink (a pixel darker than
    INK_LEVEL in grey) and of the boxes of its marks, each MARK_PAD pixels wider as _marked draws them; 0 when that lies off the
    image. One x for every disc of the page, so that the numbers stand in a column in the margin."""
    ink = image.convert("L").point(lambda value: 255 if value < INK_LEVEL else 0).getbbox()
    edges = [math.floor(mark.box[0]) - MARK_PAD for mark in marks if math.isfinite(mark.box[0])]
    edges += [ink[0] - MARK_PAD] if ink else []
    return max(0, min(edges, default=0))


def _dashed_edge(draw, box: tuple[int, int, int, int], colour: str) -> None:
    """The edge of a mark, MARK_EDGE pixels wide inside `box`, as dashes of MARK_DASH: a dash, a gap, from each corner on."""
    left, top, right, bottom = box
    dash, gap = MARK_DASH
    for start in range(left, right + 1, dash + gap):
        end = min(start + dash - 1, right)
        draw.rectangle((start, top, end, top + MARK_EDGE - 1), fill=colour)
        draw.rectangle((start, bottom - MARK_EDGE + 1, end, bottom), fill=colour)
    for start in range(top, bottom + 1, dash + gap):
        end = min(start + dash - 1, bottom)
        draw.rectangle((left, start, left + MARK_EDGE - 1, end), fill=colour)
        draw.rectangle((right - MARK_EDGE + 1, start, right, end), fill=colour)


def _number_disc(draw, number: int, left: int, middle: int, colour: str, step: int = 0) -> None:
    """The number of a mark's point in white in a disc of NUMBER_DISC pixels in `colour`, its right side 4 pixels left of the page's
    margin at `left` (_page_margin), or `step` discs and their gaps of 2 pixels further left (the points of one line side by side),
    its middle at the height `middle` of the mark; the number in Pillow's own font, 11 pixels high, 9 for a number of two digits. A
    Pillow without FreeType, whose bitmap font cannot be centred, draws the disc without the number."""
    from PIL import ImageFont

    right = left - (NUMBER_ROOM - NUMBER_DISC) - step * (NUMBER_DISC + 2)
    disc = (right - NUMBER_DISC, middle - NUMBER_DISC // 2, right - 1, middle + NUMBER_DISC // 2 - 1)
    draw.ellipse(disc, fill=colour)
    try:
        font = ImageFont.load_default(size=11 if number < 10 else 9)
        for shift in (0, 1):                     # drawn twice, a pixel apart, so that its strokes read at this size
            draw.text(((disc[0] + disc[2] + 1) / 2 + shift - 0.5, (disc[1] + disc[3] + 1) / 2), str(number), fill=(255, 255, 255),
                      font=font, anchor="mm")
    except (OSError, ImportError, TypeError, ValueError):
        return


def _undoable(case: Case) -> list[WriteLogEntry]:
    """The entries of the write log the page offers to undo (see _made_and_not_undone)."""
    return _made_and_not_undone(case.root)


def _made_and_not_undone(root: Path) -> list[WriteLogEntry]:
    """The entries of the write log of the case folder that were made in the system (status "done"), are not an undo and are not
    undone. undo_entry would also reverse a prepared change, but a change only prepared was not made, and the digest gives it no undo
    link."""
    entries = WriteLog(root).entries()
    undone = {entry.undo_of for entry in entries if entry.undo_of is not None and entry.status != "failed"}
    return [entry for entry in entries if entry.undo_of is None and entry.status == "done" and entry.entry_id not in undone]


def offered_cases(cases_root: Path) -> list[CaseSummary]:
    """The cases the page offers, in the order they were opened: those in review, and any case with a write to undo
    (_made_and_not_undone), whatever its status (closed, waiting, failed). A case whose write log cannot be read is offered only
    when it is in review. The page asks for them at every tick of its timer, so a case folder is read again only when one of the
    files its offer is told by (_OFFER_FILES: case.json, the result, the write log and capture.json) changed (_stamp) since the last
    call for the same cases root, or could not be opened then (_OFFERED)."""
    root = Path(cases_root)
    key = root.absolute()
    known = _OFFERED.get(key, {})
    seen: dict[str, tuple[tuple, CaseSummary | None]] = {}
    for path in root.glob(f"*/steps/{RESULT_FILE}"):
        folder = path.parents[1]
        stamps = tuple(_stamp(folder / name) for name in _OFFER_FILES)
        hit = known.get(folder.name)
        if hit is None or hit[0] != stamps:
            try:
                hit = (stamps, _offer(root, folder))
            except OSError:                      # a file held for a moment: not offered now, and read again at the next call
                continue
        seen[folder.name] = hit
    with _OFFERED_LOCK:
        _OFFERED.pop(key, None)
        _OFFERED[key] = seen
        while len(_OFFERED) > aid_status.CACHED_ROOTS:
            _OFFERED.pop(next(iter(_OFFERED)))
    return sorted((summary for _, summary in seen.values() if summary is not None), key=lambda summary: (summary.opened_at, summary.case_id))


def _offer(cases_root: Path, folder: Path) -> CaseSummary | None:
    """The case of the folder as offered_cases offers it, with its try-out mark (case_is_tryout of aid/tryout_mark.py), or None when
    it does not, as _list_cases of aid/review/app.py lists a case: a case.json or a result that cannot be understood is not offered,
    and neither is a capture case marked as replaced (marked_replaced). Raises OSError for a file that cannot be opened at that
    moment, which offered_cases then reads again at its next call."""
    try:
        meta = json.loads((folder / "case.json").read_text(encoding="utf-8"))
        result = CaseResult.model_validate_json((folder / "steps" / RESULT_FILE).read_text(encoding="utf-8"))
        summary = _points_summary(folder.name, meta, result)
    except (ValueError, KeyError):
        return None
    if result.status != "review":
        try:
            if not _made_and_not_undone(folder):
                return None
        except ValueError:                       # a write log that cannot be understood offers no undo
            return None
    if marked_replaced(folder):
        return None
    return summary.model_copy(update={"tryout": case_is_tryout(cases_root, folder.name)})


def _stamp(path: Path) -> tuple[int, int, int] | None:
    """The file's number in its file system, its size and its modification time in nanoseconds, so that a result written again
    through a new file (_write_json of aid/case.py) within the same tick of the file system's clock counts as changed; None for a
    file that is not there or cannot be looked at."""
    try:
        found = path.stat()
    except OSError:
        return None
    return found.st_ino, found.st_size, found.st_mtime_ns


def _readable_undoable(root: Path) -> list[WriteLogEntry]:
    """_made_and_not_undone, or none when the write log cannot be read: an unreadable log offers no undo."""
    try:
        return _made_and_not_undone(root)
    except (OSError, ValueError):
        return []


def selection_from_query(cases_root: Path, params: Mapping[str, str]) -> tuple[str | None, str | None]:
    """The case and the write the query of the page's address selects (see the module docstring): (case id, entry id). The case is
    the parameter "case" when the page offers it (a case in review, or any case with a write to undo), else None; the entry is the
    parameter "undo" when it is a write of that case that the page offers to undo, else None (also when the case's write log
    cannot be read). Nothing is undone."""
    case_id, entry_id = params.get("case"), params.get("undo")
    if not case_id or case_id not in {summary.case_id for summary in offered_cases(cases_root)}:
        return None, None
    if not entry_id or entry_id not in {entry.entry_id for entry in _readable_undoable(Path(cases_root) / case_id)}:
        return case_id, None
    return case_id, entry_id


def _undo_choices(case: Case, strings: dict[str, str]) -> list[tuple[str, str]]:
    """The writes to undo as the dropdown names them, each with its entry id: the write in words and its old and new value. The
    old value is the one read before the write (the entry's previous), which the undo puts back and the digest shows; "leeg"
    where the field was empty then and "onbekend" where nothing was read, as the put-back's row says it, never the old value of
    the operation, which is the document's. An attached or detached file has no values."""
    choices = []
    for entry in _undoable(case):
        read = read_before(entry)
        old = entry.previous if read == "value" else strings["hand_empty" if read == "empty" else "hand_unknown"]
        values = f": {old} -> {entry.op.new_value or '-'}" if entry.op.old_value or entry.op.new_value else ""
        choices.append((f"{_write_words(entry.op, strings)}{values}", entry.entry_id))
    return choices


def close_text(case: Case, deps: Deps, language: str) -> tuple[str, bool]:
    """Close the case and say how it went, in the language, and whether the case is still open (in review). A write that did not go
    through and a message not sent are named by fixed labels: the error's own text, which may name an endpoint or a folder of the
    settings, stays in the result, step 09 and the audit record. After a message not sent comes the kind of its cause with what to
    do ("not_sent:<cause>", for each cause among the close's messages once, in the order they arose: a supplier without an address
    among them, "no_address", and an address that the guard of the test mode kept back, "test_mode"; a cause without a sentence has
    its review item). A message of the close that the mailer wrote as a file, by the
    settings' choice (_files_folder), is said too, with the folder it lies in, and so is one whose hand-over was not confirmed.
    A close that did nothing because a reply filed with the case could not be read says to close again."""
    strings = STRINGS[language]
    folder = _files_folder(deps)
    try:
        result = close_case(case, deps)
    except ValueError:
        return strings["not_closed"], False
    text = strings["new_status"].format(status=strings[f"status:{result.status}"])
    record = _records(case)[-1]
    if (stop := record["stop"]) is not None:
        error = _reason(strings, stop["message"]) if stop["waiting"] else strings["write_refused"]
        text += " " + strings["write_stopped"].format(write=_write_words(WriteOp.model_validate(stop["write"]), strings), error=error)
    if record.get("put_back_by_hand"):               # "keep" on a look of a status or a file: no list holds its put-back
        text += " " + strings["hand_put_back_cannot"]
    if record.get("charges_reopened"):               # a freight line that the close could not take over is a point again
        text += " " + strings["charges_reopened"]
    if record.get("unread_reply"):
        text += " " + strings["reply_unread"]
    unsent = [message for message in record["messages"]
              if message["status"].startswith("not sent (") and message["status"] not in (NOT_SENT, TRYOUT_NOT_SENT)]
    if unsent:
        causes = dict.fromkeys(f"not_sent:{message.get('cause')}" for message in unsent)
        text += " " + " ".join([strings["message_not_sent"], *(strings[cause] for cause in causes if cause in strings)])
    if folder is not None and any(message["status"] == SENT for message in record["messages"]):
        text += " " + strings["message_filed"].format(folder=hand_list._markdown(folder))
    if any(message.get("unconfirmed") for message in record["messages"]):
        text += " " + strings["message_unconfirmed"]
    if record.get("already_asked") and not any(message["status"] == SENT for message in record["messages"]):
        text += " " + strings["close_already_asked"]
    if record.get("question_open"):
        text += f" {strings['question_open']}."
    if result.status == "closed":                    # the safe mode: the lines and rows that a point named and for which nothing is written
        text += "".join(" " + said for said in _left_by_hand(result, strings))
    if result.status == "closed":                    # what is left in Exact for this order (exact_work), after everything else
        left = exact_work.left_text(exact_work.work_of_case(Path(deps.settings.cases_root) / FOLDER, deps.clock(), case.case_id,
                                                           bool(deps.settings.hand_helpers)), language)
        text += f" {left} {exact_work.go_link(case.po_number, language)}" if left else ""
    if result.status == "review" and text == strings["new_status"].format(status=strings["status:review"]):
        try:                                         # points still to decide and nothing else to say: how many are left, not only the status word
            left = _points_left(result, standing_decisions(case, wait_days(deps.settings)))
        except (OSError, ValueError, KeyError):
            left = 0
        if left:
            text = strings["case_left_one" if left == 1 else "case_left_many"].format(n=left)
    return text, result.status == "review"


def _left_by_hand(result: CaseResult, strings: dict[str, str]) -> list[str]:
    """One sentence for the lines that a sentence of the confirmation was about (rule S08 of aid/safe_mode.py) and one for the rows that no line
    read (S06): nothing was written for them, so the buyer changes them in Exact when they must change."""
    reasons = [action.reason for action in result.actions]
    lines = [reason.partition(": ")[2].split("|")[0] for reason in reasons if reason.startswith((LINE_CHANGED, LINE_UNJUDGED))]
    said = [strings["closed_line_left"].format(lines=", ".join(dict.fromkeys(lines)))] if lines else []
    said += [strings["closed_row_left"].format(row=hand_list._markdown(reason.partition(": ")[2])) for reason in reasons if reason.startswith(ROW_NOT_READ)]
    return said


def _files_folder(deps: Deps) -> str | None:
    """The folder that a message of a close is written into as a file, in the words the page names it by; None when the mailer
    sends, or has no route (it then writes nothing: aid/review/close.py). That is the file mailer of send_via "file", or the
    one of the Deps the page was given; the mailer of send_via "auto" never writes a file by choice. A folder inside the cases
    folder is named by its path from there, the cases folder's own name first, with the system's path separator; any other by its name."""
    mailer = deps.mailer
    if not isinstance(mailer, FileMailer) or mailer.unrouted is not None:
        return None
    cases, out = Path(deps.settings.cases_root).resolve(), mailer.out_dir.resolve()
    if out.is_relative_to(cases) and out != cases:
        return os.sep.join((cases.name, *out.relative_to(cases).parts))
    return out.name


def _unrouted(deps: Deps) -> str | None:
    """Why the mailer of `deps` (the Deps of a close, _Live.sending) would send a message of the close nowhere at this moment, as the
    close judges the route of each message before it sends it (aid/review/close.py): the `unrouted` of the mailer a message would go
    through now, "no_mailbox" or "no_password" (mailer_of of aid/messaging/microsoft_mailer.py) or "settings" (the settings file
    cannot be read); None for a mailer with a way to send, and for a page without a mailer (the made-up set's), whose close records
    the question as asked. Asks Microsoft nothing: the mailer of send_via "auto" looks at the token cache on this PC. A mailer of the
    work mailbox with nobody signed in is told by _signed_out, after the supplier's address, where the close meets it."""
    mailer = deps.mailer
    if mailer is None:
        return None
    route = mailer.current() if hasattr(mailer, "current") else mailer
    return getattr(route, "unrouted", None)


def _signed_out(deps: Deps) -> str | None:
    """Why a message of the close would not go through the work mailbox at this moment, as the close meets it when it sends, after the
    supplier's address (aid/review/close.py, MicrosoftMailer.send): "sign_in" when the mailer a message would go through now is that
    of the work mailbox (send_via "microsoft") and nobody is signed in, before the first sign-in or after "Afmelden"; "store" when the
    store of the sign-in is refused (StoreRefused); None otherwise. Reads the token cache on this PC only, as "auto" does, and asks
    Microsoft nothing: a sign-in that Microsoft no longer accepts is found at the close. A cache that cannot be read says nothing
    here, and the close says what happened."""
    mailer = deps.mailer
    route = mailer.current() if mailer is not None and hasattr(mailer, "current") else mailer
    if not isinstance(route, MicrosoftMailer):
        return None
    try:
        return "sign_in" if route.account.account() is None else None
    except StoreRefused:
        return "store"
    except Exception:  # a token cache that cannot be read: the close says what happened
        return None


def _held_back(deps: Deps, address: str) -> str | None:
    """Why the guard of the test mode would keep the close's question from going (OwnOnly of aid/messaging): "test_mode" when the
    mailer a message would go through now carries the guard and the question's entries, the supplier's address in To and the
    buyer's in Cc, are not all the owner's own; None otherwise, and for a page whose mailer has no guard. Reads the token cache on
    this PC only, as the guard does, and asks Microsoft nothing."""
    mailer = deps.mailer
    route = mailer.current() if mailer is not None and hasattr(mailer, "current") else mailer
    guard = getattr(route, "guard", None)
    return TEST_MODE if guard is not None and not guard.allows([address], [deps.settings.buyer_email]) else None


def _asked_text(case: Case, result: CaseResult, deps: Deps, strings: dict[str, str]) -> str:
    """Where the question of "Leverancier vragen" on the case goes when the case is closed, as the close would send it with `deps`,
    the Deps of a close as they would be now (spec 2.1.1): with the checks the close makes before it sends, in its order. A mailer
    that would have no way to send it says why not and what to do ("row_asks_unrouted:<cause>", _unrouted); a supplier without an
    address (of the case's routing context, as close.py takes it), that the question does not go until one is filled in; in the test
    mode, an address of the question that the guard would keep back, the supplier's or the buyer's in copy, that the question would
    not go and what to do (_held_back); the work mailbox with nobody signed in or its store refused, that the question would not go
    and what to do (_signed_out); a mailer that writes files by the settings' choice (_files_folder), that the question is kept as a
    file; and else that it goes to the supplier, named and never by its address, and, when the address is the sender the case kept
    (supplier_address of aid/pipeline.py, P26), to the sender of the e-mail with the confirmation ("row_asks_sender")."""
    supplier = _context(case, result).supplier
    named = _literal(supplier) if supplier else strings["unknown_po"]
    if (cause := _unrouted(deps)) is not None:
        return strings[f"row_asks_unrouted:{cause}"]
    address, from_sender = supplier_address(deps.settings, supplier, case)
    if address is None:
        return strings["row_asks_no_address"].format(supplier=named)
    if (cause := _held_back(deps, address)) is not None:
        return strings[f"row_asks_unrouted:{cause}"]
    if (cause := _signed_out(deps)) is not None:
        return strings[f"row_asks_unrouted:{cause}"]
    if _files_folder(deps) is not None:
        return strings["row_asks_as_file"]
    return strings["row_asks_sender" if from_sender else "row_asks"].format(supplier=named)


def language_hint(case: Case, result: CaseResult, settings: Settings, strings: dict[str, str]) -> str:
    """One line under a chosen "Vragen" when the supplier's confirmation is plainly in German or English (guess_language of the text
    layer of its PDF) and the settings give the supplier no language of its own for its messages: that this supplier writes that
    language, and where to choose it (Instellingen, Leveranciers). "" when the supplier has a language, when the document is in the
    language of the settings, when it is neither plainly German nor English, and when its text cannot be read: a hint is only a help."""
    try:
        supplier = _context(case, result).supplier
        if not supplier or supplier in settings.supplier_languages or not case.input_files:
            return ""
        from aid.readers.pdf_text import extract_lines
        found = guess_language("\n".join(line.text for line in extract_lines(case.input_files[0])))
        return strings[f"row_asks_writes:{found}"] if found in ("de", "en") and found != settings.language else ""
    except Exception:
        return ""


def left_alone_note(why: str, numbers: list, language: str) -> str:
    """The line under the row above the points after "Vragen": the points it did not ask about, by their numbers, and why ("not_asked"
    or "tryout")."""
    strings = STRINGS[language]
    named = [str(number) for number in numbers]
    said = named[0] if len(named) == 1 else f"{', '.join(named[:-1])} {strings['bulk_and']} {named[-1]}"
    return strings[f"bulk_{why}_{'one' if len(named) == 1 else 'many'}"].format(points=said)


def decision_text(case: Case, item_id: str, decision: str, article_update: bool, language: str) -> tuple[str, bool]:
    """Record the buyer's decision on a review item (decide) and say how it went, in the language, and whether it was saved: saved,
    or refused; "ask" on a case made from a try-out document is refused with the sentence that the assistant sends nothing about it
    to a supplier (aid/tryout_mark.py)."""
    strings = STRINGS[language]
    try:
        decide(case, item_id, decision, article_update)
    except NothingAsked:
        return strings["tryout_nothing_sent"], False
    except NotOnPage:
        return strings["s03_nothing_asked"], False
    except CaseClosed:
        return strings["case_closed"], False
    except ValueError:
        return strings["refused"], False
    return strings["saved"].format(item=item_id), True


def undo_text(case: Case, entry_id: str, deps: Deps, language: str) -> str:
    """Undo one write of the case and say how it went, in the language; a WriterError by a fixed label, as close_text does. An undo
    that the page's writer only prepared is not undone in Exact: it is a put-back on the tab "In Exact invoeren", and the page says
    so (hand_list.put_back_note), never "Ongedaan gemaakt"."""
    strings = STRINGS[language]
    entry = next((entry for entry in WriteLog(case.root).entries() if entry.entry_id == entry_id), None)
    try:
        made = undo(case, entry_id, deps)
    except WriterError:
        return strings["undo_failed"]
    if made is None:
        return strings["not_undone"]
    if made.status != "done":
        return hand_list.put_back_note(deps, made, entry_id, deps.clock(), language)
    return strings["undone"].format(write=_write_words(entry.op, strings))


def _asked_again(case: Case) -> list[str]:
    """The review items of the case on which "ask" asks a question of the run again: those of a bounce or a silence of a question
    the run asked itself (asked_by_the_run of aid/pipeline.py)."""
    result = _saved_result(case)
    return [item.item_id for item in result.review_items if asked_by_the_run(result, item) is not None]


def _article_items(case: Case) -> set[str]:
    """The review items whose waiting write is an article price, whose article box the page ticks."""
    kinds = {entry.entry_id: entry.op.kind for entry in WriteLog(case.root).entries()}
    return {item.item_id for item in _saved_result(case).review_items if item.entry_id and kinds.get(item.entry_id) == "article_price"}


# --- the page ---

def import_gradio():
    """gradio, imported with the DeprecationWarning and PendingDeprecationWarning that third-party packages raise during the import
    ignored, so that the suite stays clean under -W error (the aid's own warnings are not ignored). gradio 6.31.0 raises none."""
    with warnings.catch_warnings():
        for category in (DeprecationWarning, PendingDeprecationWarning):
            warnings.filterwarnings("ignore", category=category, module=r"(?!aid(\.|$))")
        import gradio
    return gradio


_NO_OUTCOME = Outcome(kind="not_known", reason="no_outcome")      # a write that gave no Outcome that validates


def _newer_open(change: Change, found: list[Change]) -> bool:
    """Whether a newer change of the same line or article as the change stands open on the list `found` (every change, as
    by_hand.changes gives them, in the order they were first asked), after the change that holds its first entry id: the change was
    replaced by a later value that the list asks, for the button's note "replaced". A change that a case withdrew (the mark
    "replaced" of by_hand.withdraw: the supplier asks the value Exact holds again) leaves none."""
    at = next((index for index, one in enumerate(found) if change.ids[0] in one.ids), None)
    if at is None:
        return False
    place = place_of(found[at])
    return any(one.state == "open" and place_of(one) == place for one in found[at + 1:])


class _Live:
    """The Deps the page's own actions use: those the page was built with, carrying the settings of its settings file once that file
    changed. now() looks at the file's modification time and reads a changed file again. A file that cannot be read keeps the
    settings in use, and is read again at every look until it reads (unread): one that does not validate, and one that cannot be
    opened or looked at (missing, or held by another program for a moment), also when it comes back with the time it had. take()
    puts the settings a save of the settings tab wrote into the Deps at once, and settings() gives the settings in use, which the
    settings tab shows when its file cannot be read. The Deps the page was given are never changed: a new copy carries the new
    settings. sending() gives the Deps of a close: those of look(), with the mailer that `mailer` makes of their settings at that
    moment, when the page builds its own (see "The mailer of a close" in the module docstring); without `mailer` the Deps keep
    the mailer they were given. While the settings file cannot be read (unread: its last look failed), the Deps of a close carry
    a mailer that sends nothing and writes nothing (NoRoute of aid/messaging), so that no message goes out by settings the owner
    has since changed: the route and the supplier's address of the settings read before may be the very thing the edit was to
    correct. look() gives the Deps of one look together with whether the file could not be read at that look, taken under the
    lock. Both the close and the button into Exact judge by that pair."""

    def __init__(self, deps: Deps, file: Path | None, mailer: Callable[[Deps], Mailer] | None = None):
        self.deps, self.file, self.modified, self.mailer = deps, file, _modified(file), mailer
        contact.use(deps.settings.help_contact)
        self.unread = False                      # the settings file could not be read, or did not validate, at the last look
        self.lock = threading.Lock()

    def now(self) -> Deps:
        with self.lock:
            return self._looked()

    def look(self) -> tuple[Deps, bool]:
        """The Deps of one look, as now() gives them, and whether the settings file could not be read at that very look (unread),
        taken together under the lock, so that another look between the two cannot give the one without the other."""
        with self.lock:
            deps = self._looked()
            return deps, self.unread

    def _looked(self) -> Deps:
        """now() inside the lock: the file looked at, and read again when it changed or did not read before."""
        modified = _modified(self.file)
        if self.file is not None and (modified != self.modified or modified is None or self.unread):
            try:
                self.deps = self.deps.model_copy(update={"settings": load_settings(self.file)})
            except OSError:                      # not opened at this look: the settings in use are kept, and every look tries again
                self.unread = True
                return self.deps
            except ValueError:                   # a file that does not validate: the settings in use are kept
                self.unread = True
            else:
                self.unread = False
                contact.use(self.deps.settings.help_contact)
            self.modified = modified
        return self.deps

    def sending(self) -> Deps:
        deps, unread = self.look()
        if self.mailer is None:
            return deps
        return deps.model_copy(update={"mailer": NoRoute("settings") if unread else self.mailer(deps)})

    def take(self, settings: Settings) -> None:
        with self.lock:
            self.deps, self.modified, self.unread = self.deps.model_copy(update={"settings": settings}), _modified(self.file), False
            contact.use(settings.help_contact)

    def settings(self) -> Settings:
        """The settings in use: those the page's own actions run with now."""
        return self.now().settings


class _Refused(Exception):
    """A save that its handler refuses while update_settings_file holds its lock, with the note the page then shows; nothing is
    written."""

    def __init__(self, note: str):
        super().__init__(note)
        self.note = note


def _modified(path: Path | None) -> int | None:
    """The modification time of the file in nanoseconds; None when there is no file, or it cannot be looked at."""
    try:
        return path.stat().st_mtime_ns if path is not None else None
    except OSError:
        return None


class _Judged(NamedTuple):
    """What a view and a press of the tab "Prijslijst" work from (_pricelist_tab)."""
    name: str                                    # the supplier, by its stored name
    columns: dict[str, str]                      # the column map of the form
    current: dict[str, str]                      # the supplier's current prices
    stored_at: str                               # when the supplier's export was stored
    shared: dict[str, list[str]]                 # the articles that another supplier holds too, each with those suppliers' names
    result: object                               # the import's result of the view, with nothing written
    after: object                                # the state a row would end with on the list (pricelist_page.after_press)
    older: list[str]                             # the articles whose older price a row kept off the list leaves on the list


class _Strip(NamedTuple):
    """The strip of the tab "Beoordelen" and the fold under it, as the page reads them (see the module docstring)."""
    html: str                                    # the strip
    action: str | None                           # the label of its button; None while nothing is wrong, or where it has no button
    fold: str                                    # the fold's label, with the number of cases in it
    table: str                                   # the fold's table, or the sentence in its place when there is no case


class _Sections(NamedTuple):
    """The sections of the settings tab, as an action of another tab opens them (_settings_tab; the strip's button of "Beoordelen")."""
    tabs: object                                 # the gr.Tabs settings-sections, whose `selected` names the section open
    read_after: Callable                         # reads "Stand van de assistent" again once a given event has run (_assistant_section)
    rail_filled: Callable | None = None          # the words of the rail and the chip of the test mode, in a language (_settings_tab)
    saves: tuple = ()                            # the events of the saves that change a state of the rail or the test mode
    help_filled: Callable | None = None          # the chip of the person who helps, in a language (_settings_tab)


class _Tab(NamedTuple):
    """What the settings tab is built with (see build_app)."""
    file: Path | None                            # the settings file it writes; None: the tab offers nothing
    share: bool                                  # the page is opened on a public share link: the tab offers nothing
    account_factory: Callable[[str, str], MicrosoftAccount]
    session: object                              # the requests session that Graph is called through; None: requests
    environ: Mapping[str, str] | None            # where the password of the aid's mailbox is looked up; None: the page makes no mailer
    route: Route | None = None                   # the route into Exact of the button on "In Exact invoeren"; None: no button


def build_app(deps: Deps, settings_file: Path | None = None, share: bool = False,
              account_factory: Callable[[str, str], MicrosoftAccount] | None = None, session=None,
              environ: Mapping[str, str] | None = None, route: Route | None = None) -> "gr.Blocks":  # noqa: F821
    """The review page, Dutch by default with a switch to English, in six tabs. On "Beoordelen": the strip of the aid's state and
    the fold of every case of the last 7 days, read again every TICK_SECONDS seconds (see the module docstring); a dropdown of the
    cases offered (offered_cases), of the failed cases not noted as handled and of the documents the intake left to the buyer that
    wait for him, with the case and the write of the address's query selected when the page opens (selection_from_query), and under
    it, while no case is chosen, "Oudste zaak openen"; then the case chosen in three parts (see the module docstring): the banner when
    a change sends the PO through approval again, the hint on a case that waits for its PO, the line of the values entered in Exact
    that the case was compared with and the notice of a failed case or of a document left to the buyer, above the four decisions on
    each review item and the tick for the article price on a price; the close button, or for a failed case and a document "Als
    afgehandeld noteren", and the undo buttons; and the PO version and the supplier's document, or the document left to the buyer, as
    image galleries, with the three lists as tables. On "In Exact invoeren", selected when the query holds tab=invoeren: the
    list of the changes to enter in Exact, to tick as entered or as not to enter, and under it the changes handled in the last 14 days,
    to put on the list again or to put back in Exact, and the confirmations to attach in Exact (see the module docstring). On
    "Overzicht": the orders without a confirmation and the orders that changed after it, read when the tab is opened (see the module
    docstring and aid/review/overview_tab.py). On "Prijslijst": a supplier's price list compared with the article prices of an export
    from Exact, and its changes put on that list (see the module docstring). On "Bestanden": a file given to the assistant, put into
    the watched folder, and what the runner did with the last files (see the module docstring). On "Instellingen", in five sections:
    the buyer's settings, the suppliers, the settings of the work mailbox, the connection to Exact (see the module docstring), written
    into settings_file, and the state of the assistant, read from the files of this PC. The last five
    tabs show nothing but a line when the page is opened on a public link (share) or without a settings file. account_factory gives
    the Microsoft account of a tenant and a client (by default with the token cache of the store in default_secrets_dir(); the tests
    give a fake one), and session is the requests session Graph is called through. No rule code is shown, and no setting value
    outside the settings tab. Built inside an event loop of its own (see the module docstring). The part "Postvak en AI" holds the AI
    section (see the module docstring), whose Copilot is called through the same session. With `environ`, the environment that the
    password of the aid's mailbox is looked up in, the page makes the mailer of each close from the settings as they are then, as the
    runner makes its own (see "The mailer of a close" in the module docstring); without it, and on a public link whatever is given, a
    close sends through the mailer of deps. With `route`, a route into Exact (aid/execution/exact_route.py; the review command gives
    the route of route_for(settings) when there is one, and there is none in this version), the tab "In Exact invoeren" of the page of this PC has the button that puts
    the ticked changes into Exact (see "The button into Exact" in the module docstring); without it, the default, the page is as it
    was, and on a public link or without a settings file a route offers nothing."""
    gr = import_gradio()
    tab = _Tab(Path(settings_file) if settings_file is not None else None, share, account_factory or _account, session,
               None if share else environ, route)
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(_built(gr, deps, tab))
        finally:
            loop.close()
    return _page(gr, deps, tab)


async def _built(gr, deps: Deps, tab: _Tab):
    return _page(gr, deps, tab)


def _page(gr, deps: Deps, tab: _Tab):
    from PIL import Image
    from aid.review import overview_find, overview_tab, recheck   # here and not above: aid/unconfirmed.py and aid/changed_orders.py import app.py

    cases_root, first = deps.settings.cases_root, STRINGS["nl"]
    empty = {"flags": [], "matches": [], "uncompared": []}
    accounts: dict[tuple[str, str], MicrosoftAccount] = {}      # the Microsoft accounts of the page, by tenant and client, each made once
    copies = ItemCopies()                        # the searchable copies of the scans left to the buyer, made once for each (package P31, Task 8)

    def sending_mailer(now: Deps) -> Mailer:
        """The mailer of a close, for the settings as they are now: the one send_via names (mailer_of), at the page's clock."""
        return mailer_of(now.settings, tab.environ, lambda: _sending_account(tab, now.settings, accounts), tab.session, now.clock)

    # The Deps of the page's actions, with the settings of the file as it is now, and for a close the mailer of those settings.
    live = _Live(deps, tab.file, sending_mailer if tab.environ is not None else None)
    # The strip has its problems, its last line and its button on the page of this PC with its settings file only (see the module
    # docstring).
    acting = not tab.share and tab.file is not None

    def lines_now() -> list[aid_status.CaseLine]:
        """The cases as case_lines of aid/review/status.py gives them, at the time of the page's clock."""
        return aid_status.case_lines(cases_root, live.now().clock())

    def items_now() -> list[aid_status.LookItem]:
        """The documents the intake left to the buyer as review_items of aid/review/status.py gives them, at the time of the page's
        clock: those that wait for him, and those he noted as handled in the last 7 days."""
        return aid_status.review_items(cases_root, live.now().clock())

    def choices(language: str, lines: list[aid_status.CaseLine] | None = None, items: list[aid_status.LookItem] | None = None,
                keep: str | None = None) -> list[tuple[str, str]]:
        """The case list (see the module docstring): the cases offered (offered_cases), then the failed cases that the buyer has not
        noted as handled and that are not offered already, oldest first, then the documents the intake left to him that wait for him,
        oldest first, and last the case or document `keep` (the one chosen) when it is no longer among them, so that it keeps its
        place until another one is chosen (kept). `lines` and `items` are the cases and the documents as lines_now and items_now give
        them, read here when they are not given."""
        strings = STRINGS[language]
        named = [(_case_label(summary, strings), summary.case_id) for summary in offered_cases(cases_root)]
        offered = {case_id for _, case_id in named}
        failed = sorted((line for line in (lines_now() if lines is None else lines) if line.state == "failed" and line.case_id not in offered),
                        key=lambda line: (line.opened_at, line.case_id))
        named += [(_failed_label(line, strings, case_is_tryout(cases_root, line.case_id)), line.case_id) for line in failed]
        named += [(_item_label(item, strings), item.item_id) for item in (items_now() if items is None else items) if item.state == "look"]
        if keep and keep not in {case_id for _, case_id in named}:
            named.append(kept(keep, strings))
        return named

    def kept(case_id: str, strings: dict[str, str]) -> tuple[str, str]:
        """The choice of a case on screen that left the list, as _kept_label names it, or of a document the buyer noted as handled
        meanwhile (in another browser tab), as _item_label names it; a document no line names any more by its id."""
        if aid_status.is_item(case_id):
            item = aid_status.look_item(cases_root, case_id)
            return (_item_label(item, strings) if item is not None else case_id), case_id
        return _kept_label(cases_root, case_id, strings), case_id

    def waits(lines: list[aid_status.CaseLine], items: list[aid_status.LookItem]) -> bool:
        """Whether a case waits for the buyer, one in review or failed and not noted as handled, or a document left to him."""
        return any(line.state in aid_status.NEEDS for line in lines) or any(item.state == "look" for item in items)

    def pick_text(lines: list[aid_status.CaseLine], items: list[aid_status.LookItem], strings: dict[str, str]) -> str:
        """The line under "Zaak" while no case is chosen: to choose one, or that none waits."""
        return strings["review_pick"] if waits(lines, items) else strings["review_pick_none"]

    def failed_text(line: aid_status.CaseLine, language: str) -> str:
        """The notice of a failed case: why it failed in words (fail_text of aid/review/status.py), the step it failed at in words
        when its audit record names one (failed_step of that module), never its error, and what to do."""
        strings = STRINGS[language]
        step = aid_status.failed_step(cases_root, line.case_id)
        named = " " + strings["failed_step"].format(step=aid_status.fail_step_text(step, language)) if step is not None else ""
        return strings["failed_notice"].format(reason=aid_status.fail_text(line.reason, language), step=named)

    def item_text(item: aid_status.LookItem, language: str) -> str:
        """The notice of a document left to the buyer: why the intake left it to him in words (look_text of aid/review/status.py), never
        the scan's own reason, and what to do; when it is no longer on this PC (_item_document), where to look for it."""
        strings = STRINGS[language]
        text = strings["item_notice"].format(reason=aid_status.look_text(item.reason, language))
        if _item_document(item, live.settings().watched_folder) is None:
            text += " " + strings["item_missing"].format(time=_moment(item.time))
        return text

    def asking(lines: list[aid_status.CaseLine]) -> set[str]:
        """The closed cases among the lines whose changes stand on the list In Exact invoeren, still to enter; none when that list
        cannot be read, or when no case is closed."""
        if not any(line.state in _CLOSED for line in lines):
            return set()
        try:
            return {case_id for change in open_changes(Path(cases_root) / FOLDER) for case_id in change.case_ids}
        except (OSError, ValueError):
            return set()

    def noted_of(lines: list[aid_status.CaseLine], language: str) -> dict[str, str]:
        """What the notes of the closed cases among the lines say, for the table of all cases (notes_view.row_texts); none on a fault."""
        try:
            return notes_view.row_texts(cases_root, [line.case_id for line in lines if line.state in _CLOSED], language)
        except Exception:
            return {}

    def attaching(lines: list[aid_status.CaseLine], now: datetime) -> tuple[set[str], set[str]]:
        """The closed cases among the lines whose confirmation waits to be attached in Exact, and those of which only the status waits
        (exact_work); none when no case is closed or the list cannot be read."""
        if not any(line.state in _CLOSED for line in lines):
            return set(), set()
        prepared, helpers = Path(cases_root) / FOLDER, _helping_now(live)
        return exact_work.cases_attaching(prepared, now, helpers), exact_work.cases_status_only(prepared, now, helpers)

    def strip_read(language: str) -> _Strip:
        """The strip, the label of its button, the fold's label and its table, as the aid's files are now (see the module docstring):
        the problems and the last line only on the page of this PC with its settings file (acting), from files only, at the time of
        the page's clock."""
        now_deps = live.now()
        now, strings = now_deps.clock(), STRINGS[language]
        lines, items = aid_status.case_lines(cases_root, now), aid_status.review_items(cases_root, now)
        aid = aid_status.assistant(tab.file, cases_root, now_deps.settings, now) if acting else None
        problems = aid_status.problems(aid, lines) if aid is not None else []
        service = aid_status.waits_for(now_deps.settings.reader, strings)          # the exploration service that reads, or None
        return _Strip(_strip_html(lines, aid, problems, now, language, items, service),
                      strings[f"act:{_PLACES[problems[0].kind]}"] if problems else None,
                      strings["review_all"].format(n=len(lines) + len(items)),
                      _all_html(lines, asking(lines), language, items, service, noted_of(lines, language), *attaching(lines, now)))

    def tables(lists: dict, language: str) -> list[dict]:
        headers = [STRINGS[language][column] for column in _COLUMNS]
        return [{"headers": headers, "data": page_rows(lists[name], language)} for name in ("flags", "matches", "uncompared")]

    def opened(language: str, request: gr.Request) -> tuple:
        """The page opened: the cases offered, with the case of the query selected, the write of the query to select among the
        writes to undo once the case is shown (selection_from_query), and the tab "In Exact invoeren" selected when the query holds
        tab=invoeren, the link of the digest (aid/notify.py, list_link)."""
        live.now()
        params = getattr(request, "query_params", None) or {}
        case_id, entry_id = selection_from_query(cases_root, params)
        selected = gr.update(selected=hand_list.TAB) if params.get("tab") == hand_list.TAB else gr.update()
        case_update = gr.update(choices=choices(language))
        # Without a deep link, keep any case the buyer already opened while this request was running.
        if case_id is not None:
            case_update["value"] = case_id
        return case_update, entry_id, selected

    def hint_of(case: Case | None, language: str) -> dict:
        """The hint above the documents: shown on a case that waits for its PO (waiting_for_po of aid/review/close.py), naming the PO,
        or the version of it that the confirmation quotes; hidden otherwise, also once a decision was saved on the case."""
        waits = waiting_for_po(case) if case is not None else None
        if waits is None:
            return gr.update(value="", visible=False)
        strings = STRINGS[language]
        if waits == "po":
            return gr.update(value=strings["waiting_hint:po"].format(number=case.po_number), visible=True)
        return gr.update(value=strings["waiting_hint:version"].format(number=case.po_number, version=waits.removeprefix("version ")),
                         visible=True)

    def entered_of(entered: list[EnteredValue], unread: bool, language: str, notes: Sequence = ()) -> dict:
        """The line above the lists (entered_text): shown on a case that was compared with values entered in Exact, or that ran while
        the list of them could not be read, under the block of what the confirmation says outside its lines (notes_view.notes_markdown); hidden
        otherwise."""
        text = "\n\n".join(part for part in (notes_view.notes_markdown(list(notes), language), entered_text(entered, unread, language)) if part)
        return gr.update(value=text, visible=bool(text))

    def replied_of(replies: list[Reply], language: str) -> dict:
        """The block of the replies of the suppliers above the decisions (replies_html): shown on a case that has one, hidden
        otherwise."""
        text = replies_html(replies, language)
        return gr.update(value=text, visible=bool(text))

    def show(case_id: str | None, language: str, wanted: str | None = None) -> tuple:
        """The case chosen: the banner, the documents with the lines a difference was read from marked (_marked), the lists, the writes
        to undo (with the write wanted selected when it is among them), the state the decisions are shown from (those that stand:
        standing_decisions, with the help beside the points, state["help"] of aid/review/point_help.py), the hint of a case that
        waits for its PO, the line of the values entered in Exact, and a message (""
        when there is none). With no case chosen the status line is left as it is: a close that takes its case out of the review
        empties the case list, and what the close said must stay on the screen. A decisions file that cannot be read empties the view
        and says so. A document the intake left to the buyer shows its pages in the place of the supplier's document (_item_pages),
        from where the scan put it, and nothing else of a case: no list, no write to undo and no state, so no decision. The frame
        of the purchase order shows only while it has a page (order_pages): a case whose order the store does not hold, a document
        left to the buyer that no order is likely for and a cart matched against an export have none, and an empty frame would say
        nothing. A case that failed before its order was chosen shows the order of its PO number (load_case_view of aid/review/app.py).
        The order that is likely first for a document that waits for the buyer, and for a case opened without a PO number, is not read
        here: that needs the text of the document, with scan_reading on the OCR of a whole scan, which takes seconds a page, so
        its pages come first and placing_shown puts the order into the frame in the next step (the second reader's finding 5)."""
        nothing = (gr.update(visible=False), [], order_pages([]), *tables(empty, language), gr.update(choices=[], value=None), None,
                   hint_of(None, language), entered_of([], False, language), replied_of([], language))
        now = live.now()
        if not case_id:
            return (*nothing, gr.update())
        if aid_status.is_item(case_id):
            item = aid_status.look_item(cases_root, case_id)
            pages = _item_pages(item, now.settings.watched_folder, cases_root) if item is not None else []
            return (nothing[0], [Image.open(io.BytesIO(page)) for page in pages], order_pages([]), *nothing[3:], "")
        try:
            case = load_case(cases_root, case_id)
        except (OSError, ValueError):
            return (*nothing, STRINGS[language]["case_unreadable"])
        try:
            view = load_case_view(case, now.store)              # the store as it is now: a moved folder keeps its PO pages
            standing = standing_decisions(case, wait_days(now.settings))
        except OSError:
            return (*nothing, STRINGS[language]["case_unreadable"])
        except ValueError:                          # a damaged decisions.jsonl (_decisions)
            return (*nothing, STRINGS[language]["decisions_damaged"].format(file=DECISIONS_FILE))
        lists = {"flags": view.flags, "matches": view.matches, "uncompared": view.uncompared}
        state = {"case_id": case_id, "kind": case.kind, "lists": lists, "decisions": standing, "articles": _article_items(case),
                 "entered": (view.entered, view.entered_unread), "again": _asked_again(case), "compared": view.compared}
        state["unpaired"] = view.unpaired             # P25: the items of the lines that could not be paired, for point_groups
        state["candidates"] = _candidates(case) if view.unpaired else {}     # and their two lines, for the block of each (_group_html)
        state["replies"] = view.replies               # the replies of the suppliers, for the block above the decisions (replies_html)
        state["notes"] = notes_view.case_notes(case.root, language)     # what the confirmation says outside its lines, above the decisions
        try:                                          # package P31, part 12c: the help beside the points (aid/review/point_help.py) only adds
            state["help"] = point_help.help_of(case, view.flags + view.uncompared, view.summary.supplier, now.store, cases_root)
        except Exception:                             # to the page: a fault of its reading means no help, never a fault of the page
            state["help"] = point_help.PointHelp(None, None, {})
        try:                                          # the facts of the points (aid/review/point_facts.py): a fault means none
            built = point_facts.build(case, now.settings)
            state["facts"], state["above"] = built.points, built.above
        except Exception:
            state["facts"], state["above"] = {}, {}
        banner_on = view.reapproval_banner
        asking = ask_now(case, now)                   # where "Vragen" makes a question, and which questions of its points are out
        state["askable"], state["asked_out"] = asking.askable, asking.out
        try:                                          # what each choice will do (aid/review/effects.py) and the banner only when it is needed
            data = load_data(case)
            charges = charges_now(case, now)          # a freight or packing line that Overnemen adds to the order (the setting standard_charges)
            state["effects"] = {language_name: {item_id: effects.sentences(data, item_id, STRINGS[language_name], language_name,
                                                                           now.settings.approver_email, view.reapproval_banner, charges.added,
                                                                           done_notes.situation_of(data, item_id, asking.out.get(item_id))._replace(
                                                                               covered=item_id in asking.covered))
                                                for item_id in data.items} for language_name in ("nl", "en")}
            state["shortcuts"] = bool(now.settings.review_shortcuts)
            state["writes"] = [item_id for item_id, (_, finding) in data.items.items() if effects.confirm_writes(finding, charges.added)]
            banner_on = effects.approval_needed(data, standing, view.reapproval_banner, charges.added, charges.at_close)
        except Exception:
            state["effects"] = {}
        try:                                          # the points that ask whether a message left: two choices and their effects
            doubts = doubtful_points(case)
        except Exception:
            doubts = {}
        state["doubtful"] = set(doubts)
        try:                                          # a newer confirmation names another value for a point (overtaken_points)
            if said := overtaken_points(case, now.settings):
                state["overtaken"] = said
        except Exception:
            pass
        for item_id, said in doubts.items():
            for language_name, lines in said.items():
                state["effects"].setdefault(language_name, {})[item_id] = lines
        points = point_groups(view.flags + view.uncompared, state)
        evidence = {}
        galleries = []
        for side, pages, marks in (("order", view.po_pages, view.po_marks), ("supplier", view.doc_pages, view.doc_marks)):
            images = [Image.open(io.BytesIO(page)) for page in pages]
            numbered = numbered_marks(marks, points)
            for number, target in _evidence_targets(side, images, numbered).items():
                evidence.setdefault(number, []).append(target)
            galleries.append(_marked(images, numbered))
        order, document = galleries
        state["evidence"] = evidence
        state["required_items"] = view.required_items
        undo_choices = _undo_choices(case, STRINGS[language])
        selected = wanted if wanted in [entry_id for _, entry_id in undo_choices] else None
        return (gr.update(visible=banner_on), document, order_pages(order), *tables(lists, language),
                gr.update(choices=undo_choices, value=selected), state, hint_of(case, language),
                entered_of(view.entered, view.entered_unread, language, state["notes"]), replied_of(view.replies, language), "")

    def as_sent(case_id) -> str | None:
        """The value of "Zaak" for a handler that takes it as the browser sent it, without the page library's check against the
        list (relabel, queue_ticked and failed_relabel: see the module docstring): the id of a document left to the buyer and one
        folder name (names_a_folder of aid/case.py) as they are, anything else as no case chosen, so that nothing is looked up for
        a value that could lead out of the cases folder."""
        return case_id if isinstance(case_id, str) and (aid_status.is_item(case_id) or names_a_folder(case_id)) else None

    def order_pages(images: list) -> dict:
        """The frame of the purchase order with these pages, shown only while it has one."""
        return gr.update(value=images, visible=bool(images))

    def relabel(language: str, case_id: str | None, state: dict | None) -> tuple:
        """The language switched: the words of the tab "Beoordelen" and the case list in the language, the case chosen kept in it
        when it left the list. The case comes as the browser sent it (as_sent); one whose folder is gone or cannot be read has no
        hint and no write to undo, as with "Lijst vernieuwen" (refreshed)."""
        strings, case_id = STRINGS[language], as_sent(case_id)
        flags, matches, uncompared = tables(state["lists"] if state else empty, language)
        try:
            case = load_case(cases_root, case_id) if case_id and not aid_status.is_item(case_id) else None     # a document: as no case
        except (OSError, ValueError):
            case = None
        undo_choices = _undo_choices(case, strings) if case is not None else []
        return (f"# {strings['title']}", gr.update(label=strings["language"]),
                gr.update(label=strings["case"], choices=choices(language, keep=case_id)), gr.update(value=strings["refresh"]), f"**{strings['banner']}**", gr.update(label=strings["document"]),
                gr.update(label=strings["po_document"]), f"### {strings['flags']}", flags, f"## {strings['decisions']}",
                f"### {strings['matches']}", matches, f"### {strings['uncompared']}", uncompared, gr.update(value=strings["close"]),
                gr.update(label=strings["undo_choice"], choices=undo_choices, value=None), gr.update(value=strings["undo"]),
                hint_of(case, language), entered_of(*(state or {}).get("entered", ([], False)), language,
                (notes_view.case_notes(case.root, language) if case is not None else [])),
                replied_of((state or {}).get("replies", []), language))

    def banner_changed(case_id) -> dict:
        """The banner about the approval as the decisions that stand now call for it (effects.approval_needed), after each choice; left
        as it is when the case cannot be read. The case comes as the browser sent it (as_sent)."""
        try:
            case = load_case(cases_root, as_sent(case_id))
            data = load_data(case)
            above = _context(case, data.result).po_above_authorization
            charges = charges_now(case, live.now())
            return gr.update(visible=effects.approval_needed(data, _decisions(case), bool(above), charges.added, charges.at_close))
        except Exception:
            return gr.update()

    def bulk_offers(current: dict, group, rows: dict) -> bool:
        """Whether the point offers "Vragen" on the page, as its own radio does: a point of a line that could not be paired when the close
        asks about one of its items (or that cannot be told), every other point as its choices say (_decision_choices)."""
        askable = current.get("askable")
        if group.cause is not None:
            return askable is None or any(item_id in askable for item_id in group.item_ids)
        row = rows[group.item_ids[0]]
        offered = _decision_choices(row, current["kind"], STRINGS["nl"], row.item_id in current.get("again", ()), askable)
        return "ask" in (value for _, value in offered)

    def bulk_saver(case_id: str, decision: str) -> Callable:
        """The saver of the row above two or more open points (the setting review_shortcuts): the choice saved on every open point, as
        saver and group_saver save one (decision_text), a point that refuses it left as it is. A point of a line that could not be paired
        takes only the choices of GROUP_DECISIONS. "Vragen" leaves a point alone that does not offer it, and every point of a try-out,
        and the state says which (bulk_note). Its answer is the state of the page with the choices that stand now, which draws the points
        again, with the line of what is left and the banner about the approval: the press is drawn anew by its own answer, so nothing can
        be chained after it."""
        def bulk_saved(language: str, current: dict | None) -> tuple:
            unchanged = gr.update(), gr.update(), gr.update()
            if not current or current.get("case_id") != case_id or aid_status.is_item(case_id):
                return unchanged
            try:
                case = load_case(cases_root, case_id)
                standing = standing_decisions(case, wait_days(live.now().settings))
                tried_out = decision == "ask" and tryout_case(case)
            except (OSError, ValueError):
                return unchanged
            rows = [row for name in ("flags", "uncompared") for row in current["lists"][name] if _REVIEW_ITEM.fullmatch(row.item_id)]
            decisions = dict(current["decisions"])
            by_item, left_alone = {row.item_id: row for row in rows}, []
            for group in point_groups(rows, current):
                if any(item_id in standing or item_id in current.get("doubtful", ()) for item_id in group.item_ids) or (group.cause is not None and decision not in GROUP_DECISIONS):
                    continue
                if decision == "ask" and (tried_out or not bulk_offers(current, group, by_item)):
                    left_alone.append(group.number)
                    continue
                for item_id in group.item_ids:
                    _, saved = decision_text(case, item_id, decision, False, language)
                    if not saved:
                        break
                    decisions[item_id] = {"item_id": item_id, "decision": decision, "article_update": False}
            drawn = current | {"decisions": decisions, "bulk_note": ("tryout" if tried_out else "not_asked", left_alone) if left_alone else None}
            return drawn, left_counted(case_id, drawn, language), banner_changed(case_id)
        return bulk_saved

    def effect_line(current: dict | None, item_id: str, decision: str | None, article: bool, language: str) -> str:
        """The line of what closing will do after this choice (effects.sentences, made when the case was shown); "" for none."""
        key = "confirm+article" if decision == "confirm" and article else decision
        return ((current or {}).get("effects") or {}).get(language, {}).get(item_id, {}).get(key or "", "")

    def saver(case_id: str, item_id: str, is_price: bool = False, with_tick: bool = False) -> Callable:
        def save(decision: str | None, article: bool, language: str, current: dict | None) -> tuple:
            """A decision saved at once: the note of its row (row_note), the hint of the case as it is now (which a decision hides,
            since the runner no longer checks the case again), and when bound to the radio (with_tick) the visibility of the article
            price tick, shown on a price row only while "confirm" is chosen. A decision that is not saved says why in the note, as a
            refusal (class refused): decision_text's own sentence, leaving the tick unchanged."""
            unchanged = (gr.update(),) if with_tick else ()
            if not decision:
                return gr.update(), gr.update(), *unchanged
            if aid_status.is_item(case_id):      # a document left to the buyer has no decision
                return noted(STRINGS[language]["refused"], refused=True), gr.update(), *unchanged
            try:
                case = load_case(cases_root, case_id)
            except ValueError:
                return noted(STRINGS[language]["refused"], refused=True), gr.update(), *unchanged
            text, saved = decision_text(case, item_id, decision, bool(article), language)
            if not saved:
                return noted(text, refused=True), gr.update(), *unchanged
            if current and current["case_id"] == case_id:      # the state the radios are shown from follows the decision
                current["decisions"][item_id] = {"item_id": item_id, "decision": decision, "article_update": bool(article)}
            tick_update = (gr.update(visible=is_price and decision == "confirm"),) if with_tick else ()
            return noted(row_note(case, decision, language, effect_line(current, item_id, decision, article, language),
                                  item_id in ((current or {}).get("asked_out") or {}))), hint_of(case, language), *tick_update
        return save

    def group_saver(case_id: str, item_ids: tuple[str, ...]) -> Callable:
        """The saver of the choice on the point of a line that could not be paired (P25, point_groups): the choice saved at once on
        every item of the group, in their order, as saver saves one (decision_text), so that the close sees each item decided as
        today. Only the choices of GROUP_DECISIONS are taken; any other is refused and saves nothing. Its answer is the group's note
        (row_note) and the hint of the case as it is now; a refusal says why in the note and stops at the item refused, the items
        before it keeping the choice."""
        def group_saved(decision: str | None, language: str, current: dict | None) -> tuple:
            if not decision:
                return gr.update(), gr.update()
            refused = noted(STRINGS[language]["refused"], refused=True), gr.update()
            if decision not in GROUP_DECISIONS or not item_ids or aid_status.is_item(case_id):
                return refused
            try:
                case = load_case(cases_root, case_id)
            except ValueError:
                return refused
            for item_id in item_ids:
                text, saved = decision_text(case, item_id, decision, False, language)
                if not saved:
                    return noted(text, refused=True), gr.update()
                if current and current["case_id"] == case_id:      # the state the rows are shown from follows the decision
                    current["decisions"][item_id] = {"item_id": item_id, "decision": decision, "article_update": False}
            out = any(item_id in ((current or {}).get("asked_out") or {}) for item_id in item_ids)
            return noted(row_note(case, decision, language, effect_line(current, item_ids[0], decision, False, language), out)), hint_of(case, language)
        return group_saved

    def waits_for_a_choice(case_id: str) -> bool:
        """Whether a question that the run could not send still has no decision: no close sends that one by itself (unsent_points)."""
        try:
            case = load_case(cases_root, case_id)
            return bool(unsent_points(_saved_result(case)) - standing_decisions(case, wait_days(live.now().settings)).keys())
        except (OSError, ValueError, KeyError):
            return False

    def help_saver(case_id: str, kind: str, expected: str = "") -> Callable:
        """The press under a point "no lead time known for the supplier" (`kind` "lead_time") or "no address for the supplier"
        ("address"), for the case `case_id` (package P31, part 12c, rows 4.28 and 4.38): it saves what the field holds into the settings
        for the supplier that the case's saved result names, as the settings tab saves a supplier (save_lead_time and save_address of
        aid/review/point_help.py), and answers in the note under the button: that it is saved (the page's own actions use the settings
        at once), that nothing changed and nothing was saved, that the field is empty, the settings tab's sentence for a value that
        is refused with the label of its field, that another value was saved meanwhile (the press carries `expected`, the value the settings
        held when the row was drawn, "" for none, and writes only while they still hold it; after a save it carries the value it
        saved, so that the buyer may change his own save; the value held is shown as text and nothing is written), or that it did not
        work with the class of the error. The supplier is read from the case
        here and not taken from the browser, a name or an address is shown as text (_literal), and without a settings file, on a
        public link and for a document left to the buyer it saves nothing."""
        carried = [expected]

        def help_saved(text: str | None, language_now: str) -> dict:
            strings = STRINGS[language_now]
            try:
                supplier = None if tab.file is None or tab.share or aid_status.is_item(case_id) else _saved_result(load_case(cases_root, case_id)).supplier
            except (OSError, ValueError, KeyError):
                supplier = None
            if not supplier:
                return noted(strings["help_unavailable"], refused=True)
            lead_time = kind == "lead_time"
            saved = (point_help.save_lead_time if lead_time else point_help.save_address)(tab.file, supplier, text, language_now, carried[0])
            if saved.status in ("saved", "unchanged"):
                carried[0] = str(saved.settings.supplier_lead_times[supplier] if lead_time else saved.settings.supplier_emails.get(supplier, ""))
            if saved.status == "conflict":
                return noted(strings["help_lead_conflict" if lead_time else "help_address_conflict"].format(
                    supplier=_literal(supplier), **({"days": saved.held} if lead_time else {"address": _literal(saved.held)})), refused=True)
            if saved.status == "saved":
                live.take(saved.settings)                  # the page's own actions (a close) use the new value at once
                value = saved.settings.supplier_lead_times[supplier] if lead_time else _literal(saved.settings.supplier_emails[supplier])
                text = strings["help_lead_saved" if lead_time else "help_address_saved"].format(
                    supplier=_literal(supplier), **({"days": value} if lead_time else {"address": value}))
                return noted(text if lead_time or not waits_for_a_choice(case_id) else f"{text} {strings['help_address_then_ask']}")
            if saved.status == "unchanged":
                return noted(strings["settings_buyer_unchanged"])
            if saved.status == "empty":
                return noted(strings["help_lead_empty" if lead_time else "help_address_empty"], refused=True)
            if saved.status == "refused":
                return noted(strings["settings_buyer_refused"].format(fields="; ".join(
                    f"{strings[FIELD_LABELS[field]]}: {problem}" for field, problem in saved.problems.items())), refused=True)
            return noted(strings["settings_failed"].format(code=saved.error), refused=True)
        return help_saved

    windows = seen.Windows()     # what the previews of each browser window show

    def outgoing_for(case_id: str, language_now: str, opened: bool = False) -> str:
        """The folds of the messages that closing the case would send now (outgoing_html), as the close would make them with the
        mailer and the settings a close has now (live.sending); "" when there is none, and when anything fails: it only shows.
        What is shown is kept for the window (aid/review/seen.py); `opened` draws the folds open."""
        held = windows.here()
        try:
            if aid_status.is_item(case_id):
                return ""
            case, now = load_case(cases_root, case_id), live.sending()
            outgoing = outgoing_messages(case, now)
            if ai_message.on(now.settings):            # ai_messages: the preview shows the text that the close will send
                picked = ai_message.chosen(case, now, outgoing)
                html, sent = ai_message.preview(case, now, language_now, opened=opened, picked=picked), [one.message for _, one in picked]
            else:
                html, sent = outgoing_html(outgoing, language_now, opened), [one.message for one in outgoing]
            if held is not None:
                seen.drawn(held, case_id, sent)
            return html
        except Exception:
            if held is not None:                       # nothing is shown, so nothing was seen: the close is not held up
                held.pop(case_id, None)
            return ""

    def preview_changed(case_id: str) -> bool:
        """Whether the close would now send another text than the preview of this window shows; False on any fault."""
        held = windows.here()
        if held is None:
            return False
        try:
            now = live.sending()
            return seen.differs(held, case_id, seen.messages(load_case(cases_root, case_id), now))
        except Exception:
            return False

    def ai_parts(case_id: str, language_now: str, opened: bool = False) -> tuple:
        """The preview, and whether the button that asks the AI service for the text and the one for the standard text show, as one
        update each (ai_message.buttons); only while the page offers the text."""
        try:
            case, now = load_case(cases_root, case_id), live.sending()
            outgoing = outgoing_messages(case, now)
            write_shown, standard_shown = ai_message.buttons(case, now, outgoing)
            picked = ai_message.chosen(case, now, outgoing)
            if (held := windows.here()) is not None:
                seen.drawn(held, case_id, [one.message for _, one in picked])
            return (ai_message.preview(case, now, language_now, opened=opened, picked=picked), gr.update(visible=write_shown, value=STRINGS[language_now]["ai_write"],
                                                                                    interactive=True),
                    gr.update(visible=standard_shown, value=STRINGS[language_now]["ai_standard"]))
        except Exception:
            return "", gr.update(visible=False), gr.update(visible=False)

    def ai_visible(case_id: str) -> tuple[bool, bool]:
        """Whether the two buttons of the AI text show now (ai_message.buttons); neither on any fault."""
        try:
            case, now = load_case(cases_root, case_id), live.sending()
            return ai_message.buttons(case, now, outgoing_messages(case, now))
        except Exception:
            return False, False

    def ai_written(case_id: str, language_now: str):
        """The press that asks the AI service for the text: the button says it works, the page stays usable, and then the preview shows the
        text, or the standard text with the line that says so (ai_message.write)."""
        yield gr.update(), gr.update(value=STRINGS[language_now]["ai_writing"], interactive=False), gr.update()
        try:
            ai_message.write(load_case(cases_root, case_id), live.sending(), datetime.now())
        except Exception:
            pass
        yield ai_parts(case_id, language_now)

    def ai_standard(case_id: str, language_now: str) -> tuple:
        """The press on "Toch de standaardtekst"."""
        try:
            ai_message.standard(load_case(cases_root, case_id))
        except Exception:
            pass
        return ai_parts(case_id, language_now)

    def ai_offered(case_id: str) -> bool:
        """Whether the page offers to have the AI service write the message of the case (ai_message.offered); False on any fault."""
        try:
            return ai_message.offered(live.sending(), load_case(cases_root, case_id))
        except Exception:
            return False

    def noted(text: str, refused: bool = False) -> dict:
        """The note of a decision row with the text, in the colour of done, or of a problem for a refusal (the class refused)."""
        return gr.update(value=text, elem_classes=["row-note", "refused"] if refused else ["row-note"])

    def row_note(case: Case, decision: str, language: str, effect: str = "", out: bool = False) -> str:
        """The note of a decision row once decision_text saved its decision (spec 2.1.1): "Opgeslagen."; for "Leverancier vragen"
        where the question goes when the case is closed, or why it would not go, judged with the Deps of a close as they would be
        now (_asked_text); for "Onopgelost laten" that the item stays open; and last what is left to decide on the case: its points
        with a review item without a decision that stands (standing_decisions; _points_left, the items of a line that could not be
        paired one point, P25), but the item of a message not sent, which needs no choice of its own, since the next close sends
        that message again. A case whose files cannot be read at that moment leaves out what is left."""
        strings = STRINGS[language]
        now = live.sending() if decision == "ask" else live.now()     # for a question, the mailer a close would have now
        parts = [strings["row_saved"], *([effect] if effect else []), *([strings["row_open"]] if decision == "unresolved" else [])]
        try:
            result = _saved_result(case)
            if decision == "ask" and not out:       # its own question out: no second message, so nothing on where one would go
                parts.append(_asked_text(case, result, now, strings))
                parts += [hint] if (hint := language_hint(case, result, now.settings, strings)) else []
            standing = standing_decisions(case, wait_days(now.settings))
        except (OSError, ValueError, KeyError):  # files that cannot be read at this moment: the note leaves out what it cannot tell
            return " ".join(parts)
        return " ".join([*parts, _left_text(case, result, standing, now.settings, strings)])

    def refreshed(language: str, case_id: str | None) -> tuple:
        """"Lijst vernieuwen": the case list as it is now, the case chosen kept in it when it left the list, and the hint of the case
        chosen as it is now (a decision saved in another browser tab, or the runner's check again, may have ended its wait). A case
        whose folder is gone or cannot be read has no hint, and neither has a document the intake left to the buyer."""
        try:
            case = load_case(cases_root, case_id) if case_id and not aid_status.is_item(case_id) else None
        except (OSError, ValueError):
            case = None
        return gr.update(choices=choices(language, keep=case_id)), hint_of(case, language)

    # the line over the case that opened by itself after a close (the setting review_shortcuts), said once; "item" when what opens is a
    # document to look at yourself, and "on" the choice the line is said over
    after = {"line": "", "item": "", "on": ""}

    def close(case_id: str | None, language: str) -> tuple:
        after["line"] = after["on"] = ""
        if not case_id or aid_status.is_item(case_id):           # a document left to the buyer: as no case
            return STRINGS[language]["no_case"], gr.update()
        try:
            case = load_case(cases_root, case_id)
        except (OSError, ValueError):
            return STRINGS[language]["case_unreadable"], gr.update(choices=choices(language), value=None)
        with ai_text.as_it_is(case):               # a text of the AI service that arrives from here on was not shown, so it does not go
            return carried_out(case, case_id, language)

    def carried_out(case: Case, case_id: str, language: str) -> tuple:
        """The close of the case that the buyer pressed for: held once when a newer confirmation names another value, or when the messages
        are no longer those the page shows; else carried out, with what the page says of it."""
        if (held := windows.here()) is not None:   # what is shown is what is sent (aid/review/seen.py)
            said = overtaken_points(case, live.now().settings)      # a newer confirmation names another value: held once per window
            if said and held.get(f"overtaken:{case_id}") != said["nl"]:
                held[f"overtaken:{case_id}"], held["open"] = said["nl"], case_id
                return " ".join(dict.fromkeys(said[language].values())), gr.update()
            now = live.sending()
            sent = seen.messages(case, now)
            if sent and seen.differs(held, case_id, sent):
                held["open"] = case_id             # the view is shown again after a close: the preview then stands open
                return STRINGS[language]["message_changed"], gr.update()
        text, still_open = close_text(case, live.sending(), language)
        if not still_open and live.now().settings.review_shortcuts:
            po = po_of(case_id, STRINGS[language])
            after["line"] = STRINGS[language]["after_closed"].format(po=po)
            after["item"] = STRINGS[language]["after_closed_item"].format(po=po)
        return text, gr.update(choices=choices(language), value=case_id if still_open else None)

    def auto_opened(language_now: str) -> dict:
        """After a close that went well, with the setting review_shortcuts on: the next case of the queue opened by itself (oldest_opened),
        but no case the buyer looked at and left open (left_open); nothing, and no line, when no other waits."""
        if not after["line"]:
            return gr.update()
        opened = oldest_opened(language_now, new_only=True)
        if "value" not in opened:
            after["line"] = ""
        return opened

    def after_shown(case_id: str | None) -> dict:
        """The line over the case that was opened by itself: said once, with the case that follows the close, and gone with the next. A
        close first empties "Zaak" (the closed case has left the list), which the browser reports before the next case is chosen: nothing
        is said then, and the line is kept. The browser may report the same choice twice (a document to look at yourself), which leaves
        the line as it is."""
        case_id = as_sent(case_id)
        if not case_id:
            return gr.update(value="", visible=False)
        if not after["line"] and case_id == after["on"]:
            return gr.update()
        line, after["line"] = after["line"], ""
        line = after["item"] if line and aid_status.is_item(case_id) else line
        after["on"] = case_id if line else ""
        return gr.update(value=line, visible=bool(line))

    def do_undo(case_id: str | None, entry_id: str | None, language: str) -> tuple:
        if not case_id or not entry_id or aid_status.is_item(case_id):     # a document left to the buyer: as no case
            return STRINGS[language]["choose_write"], gr.update()
        try:
            case = load_case(cases_root, case_id)
        except (OSError, ValueError):
            return STRINGS[language]["case_unreadable"], gr.update(choices=[], value=None)
        return undo_text(case, entry_id, live.now(), language), gr.update(choices=_undo_choices(case, STRINGS[language]), value=None)

    # The strip, the fold, the count, the case list and a failed case (see the module docstring): handlers of their own, each bound
    # once. A file that cannot be read leaves on the screen what it showed.

    def strip_ticked(language_now: str) -> tuple:
        """The page loaded, the timer ticked, "Lijst vernieuwen", the tab selected or the language switch: the strip, its button
        (where it has one), the fold's label and its table, as strip_read reads them."""
        try:
            read = strip_read(language_now)
        except (OSError, ValueError):
            return (gr.update(),) * (4 if acting else 3)
        action = (gr.update(value=read.action, visible=True) if read.action else gr.update(visible=False),) if acting else ()
        return (read.html, *action, gr.update(label=read.fold), read.table)

    def queue_ticked(language_now: str, case_id: str | None, listed: list | None) -> tuple:
        """The page loaded, the timer ticked, "Lijst vernieuwen", the tab selected or the language switch: the tab's label with its
        count, the case list only when it differs from the one this handler sent last (`listed`, given back as its last output), the
        line and the button under "Zaak", which stand while no case is chosen, and the line of a case on screen that left the list, which keeps
        its place in it (kept), or of a document the buyer noted as handled in another browser tab. Never a value of "Zaak": the case
        chosen stays chosen and its view is not shown again. Nor whether the row of that line and that button shows, which follows
        the value of "Zaak" alone (case_framed): the case this tick was sent with may have been chosen meanwhile, as a page opened
        from the digest's link chooses its case once it has loaded. The case comes as the browser sent it (as_sent): a tick or a
        switch sent just before a close took the case out of the list is answered, as for a case closed in another browser tab."""
        strings, case_id = STRINGS[language_now], as_sent(case_id)
        try:
            lines, items = lines_now(), items_now()
            offered = choices(language_now, lines, items)
        except (OSError, ValueError):
            return (gr.update(),) * 7
        gone = bool(case_id) and case_id not in {value for _, value in offered}
        if gone:
            offered.append(kept(case_id, strings))
        sent = [[label, value] for label, value in offered]
        gone_line = gr.update(value=gone_text(case_id, strings), visible=True) if gone else gr.update(value="", visible=False)
        return (gr.update(label=review_label(lines, language_now, items)), gr.update(choices=offered) if sent != listed else gr.update(),
                gr.update(), pick_text(lines, items, strings),
                gr.update(value=strings["review_open_oldest"], visible=waits(lines, items)), gone_line, sent)

    def close_answer_cleared(language_now: str) -> tuple:
        """The page's language switched: the line under "Zaak afsluiten" emptied, which holds the answer of the last press in the
        language it was given in, and the next-case preview and button beside it hidden and relabelled; the next press answers in
        the new one."""
        return "", gr.update(value="", visible=False), gr.update(value=STRINGS[language_now]["review_open_next"], visible=False)

    def strip_after_close(language_now: str) -> tuple:
        """A close, or a failed case noted as handled, ended: the strip and the fold read again at once, as strip_ticked reads them.
        A handler of its own, so that strip_ticked stays bound once, to the page's reads and the timer."""
        return strip_ticked(language_now)

    def queue_after_close(language_now: str, case_id: str | None, listed: list | None) -> tuple:
        """A close, or a failed case noted as handled, ended: the label of the tab with its count and the case list read again at
        once, as queue_ticked reads them, which never sets the case chosen. A handler of its own, as strip_after_close."""
        return queue_ticked(language_now, case_id, listed)

    def left_open(case_id: str) -> bool:
        """Whether the buyer decided every point of the case and left one unresolved: it was looked at and left. False for a
        case that cannot be read."""
        try:
            case = load_case(cases_root, case_id)
            points, chosen = _saved_result(case).review_items, _decisions(case)
        except (OSError, ValueError):
            return False
        return bool(points) and all(item.item_id in chosen for item in points) and any(
            chosen[item.item_id].get("decision") == "unresolved" for item in points)

    def oldest_waiting(lines: list[aid_status.CaseLine], items: Sequence[aid_status.LookItem],
                       offered: list[tuple[str, str]], new_only: bool = False) -> tuple[str, str] | None:
        """The (label, case_id) of the oldest waiting case in review, else the oldest failed one, else the oldest waiting document
        among those in `offered`; None when none waits. With `new_only` a case in review that the buyer left open is passed over."""
        labels = {case_id: label for label, case_id in offered}
        reviewed = {line.case_id for line in lines if line.state == "review"}
        waiting = [line.case_id for line in sorted((line for line in lines if line.state in aid_status.NEEDS and line.case_id in labels),
                                                   key=lambda line: (line.state != "review", line.opened_at, line.case_id))]
        waiting += [item.item_id for item in items if item.state == "look" and item.item_id in labels]     # oldest first already
        found = next((one for one in waiting if not (new_only and one in reviewed and left_open(one))), None)
        return (labels[found], found) if found is not None else None

    def next_offered(case_id: str | None, language_now: str) -> tuple:
        """A close, or a failed case or document noted as handled, ended: the completion card beside the answer previews the oldest
        waiting case and offers the button to open it at once while the case has left the review (no case chosen) and another case
        or document waits; both stay hidden otherwise."""
        strings = STRINGS[language_now]
        hidden = gr.update(value="", visible=False), gr.update(value=strings["review_open_next"], visible=False)
        if as_sent(case_id):
            return hidden
        try:
            lines, items = lines_now(), items_now()
            offered = choices(language_now, lines, items)
        except (OSError, ValueError):
            return hidden
        found = oldest_waiting(lines, items, offered)
        if found is None:
            return hidden
        return (gr.update(value=strings["review_next_preview"].format(case=_literal(found[0])), visible=True),
                gr.update(value=strings["review_open_next"], visible=True))

    def gone_text(case_id: str, strings: dict[str, str]) -> str:
        """The line of a case on screen that left the list, by its PO number, saying why: noted as handled meanwhile, for a failed
        case (its state "handled", whatever its age), else closed or replaced; or of a document the buyer noted as handled meanwhile,
        by its file; each as a Markdown text shows it as it is."""
        if aid_status.is_item(case_id):
            item = aid_status.look_item(cases_root, case_id)
            return strings["item_gone"].format(file=_literal(item.file if item is not None else case_id))
        handled = aid_status.case_states(cases_root, [case_id]).get(case_id) == "handled"
        return strings["review_gone_handled" if handled else "review_gone"].format(po=po_of(case_id, strings))

    def po_of(case_id: str, strings: dict[str, str]) -> str:
        """The PO number of a case, as a Markdown text shows it as it is; "onbekend" when it has none or its folder cannot be read."""
        try:
            number = load_case(cases_root, case_id).po_number
        except (OSError, ValueError):
            number = None
        return _literal(number) if number else strings["unknown_po"]

    def case_framed(case_id: str | None, language_now: str) -> tuple:
        """The case chosen, or none after a close that took it out of the review: the line and the button under "Zaak" shown while no
        case is chosen, the line of a case that left the list hidden, the case's parts review-case and review-evidence shown while one
        is chosen (the close's part review-close always stands), "Zaak afsluiten" with a case in review only, and the next-case
        preview and button beside the answer hidden once a case is chosen (left to next_offered when cleared to none); for a failed
        case its notice, with "Als afgehandeld noteren" in place of "Zaak afsluiten" and of the title of the decisions; for a
        document the intake left to the buyer, while it waits for him, its notice (item_text) in the same place, with the same
        button, and neither "Zaak afsluiten" nor the title. A case offered for the undo of its write alone, not in review, keeps the
        title of its decisions."""
        strings = STRINGS[language_now]
        try:
            lines, items = lines_now(), items_now()
        except (OSError, ValueError):
            return (gr.update(),) * 12
        if aid_status.is_item(case_id):
            item = aid_status.look_item(cases_root, case_id)
            closable, titled, handling = False, False, item is not None and item.state == "look"
            notice = gr.update(value=item_text(item, language_now), visible=True) if handling else gr.update(value="", visible=False)
        else:
            line = next((line for line in lines if line.case_id == case_id), None) if case_id else None
            state = line.state if line is not None else None
            closable, titled, handling = state in ("review", "waiting_po"), state not in ("failed", "handled"), state == "failed"
            notice = gr.update(value=failed_text(line, language_now), visible=True) if handling else gr.update(value="", visible=False)
        chosen = gr.update(visible=bool(case_id))
        return (gr.update(visible=not case_id), pick_text(lines, items, strings),
                gr.update(value=strings["review_open_oldest"], visible=waits(lines, items)), gr.update(value="", visible=False), notice,
                gr.update(visible=closable), gr.update(visible=handling), gr.update(visible=titled), chosen, chosen,
                gr.update(value="", visible=False) if case_id else gr.update(),
                gr.update(visible=False) if case_id else gr.update())

    def frame_after_close(case_id: str | None, language_now: str) -> tuple:
        """After "Zaak afsluiten" or "Als afgehandeld noteren": hide the closed case's parts, its undo block and its rendered
        decision state at once without waiting for the queue or the view; when the case stayed open in review (case_id is still set),
        frame it as case_framed does and leave the undo block and state untouched."""
        if not case_id:
            return (gr.update(visible=True), gr.update(), gr.update(), gr.update(value="", visible=False),
                    gr.update(value="", visible=False), gr.update(visible=False), gr.update(visible=False),
                    gr.update(visible=True), gr.update(visible=False), gr.update(visible=False),
                    gr.update(), gr.update(), gr.update(visible=False), None)
        return (*case_framed(case_id, language_now), gr.update(), gr.update())

    def record_shown(current: dict | None, language_now: str) -> tuple:
        """The state of the view changed (show), or the language switched: the comparison of the case chosen, each of its three lists
        as its table or, while it has no row, one sentence in its place ("empty:<list>"), and the part to undo a write, shown while the
        case has a write made in Exact and not undone, as its write log is now (one that cannot be read offers none). A case that was
        not compared (its state says so), a document the intake left to the buyer and no case (no state) show no comparison: no
        table and no sentence, which would not be true of them."""
        strings = STRINGS[language_now]
        compared = bool(current) and current.get("compared", True)
        parts = []
        for name in ("flags", "uncompared", "matches"):
            rows = compared and bool(current["lists"][name])
            parts += [gr.update(visible=rows), gr.update(value=strings[f"empty:{name}"], visible=compared and not rows)]
        undoable = bool(current) and bool(_readable_undoable(Path(cases_root) / current["case_id"]))
        return (gr.update(visible=compared), *parts, gr.update(visible=undoable))

    def undo_shown(case_id: str | None) -> dict:
        """"Ongedaan maken" pressed: the part to undo a write shown while the case chosen still has a write made in Exact and not
        undone, as record_shown shows it (its write log as it is now; one that cannot be read offers none), so that the part closes
        once its last write is undone; no case, and a document left to the buyer, has none."""
        undoable = bool(case_id) and not aid_status.is_item(case_id) and bool(_readable_undoable(Path(cases_root) / case_id))
        return gr.update(visible=undoable)

    def review_texts(language_now: str) -> tuple:
        """The language switched: the headings of the documents, of the comparison and of the part to undo a write."""
        strings = STRINGS[language_now]
        return f"## {strings['documents']}", f"## {strings['record']}", f"### {strings['undo_title']}"

    def failed_relabel(language_now: str, case_id: str | None) -> tuple:
        """The language switched: the words of the notice of a failed case on screen, or of a document left to the buyer that waits
        for him, and of "Als afgehandeld noteren"; the notice and that button hidden, as choosing the case now would (case_framed),
        when the case or the document no longer waits for the buyer (noted as handled in another browser tab meanwhile), so that no
        notice stays in the language it was shown in and no button for what needs it no more. A file that cannot be read leaves the
        notice as it is. The case comes as the browser sent it (as_sent)."""
        words, case_id = STRINGS[language_now]["handled_go"], as_sent(case_id)
        go, gone = gr.update(value=words), (gr.update(value="", visible=False), gr.update(value=words, visible=False))
        if aid_status.is_item(case_id):
            item = aid_status.look_item(cases_root, case_id)
            return (gr.update(value=item_text(item, language_now)), go) if item is not None and item.state == "look" else gone
        try:
            line = next((line for line in lines_now() if line.case_id == case_id), None) if case_id else None
        except (OSError, ValueError):
            return gr.update(), go
        return (gr.update(value=failed_text(line, language_now)), go) if line is not None and line.state == "failed" else gone

    def oldest_opened(language_now: str, new_only: bool = False) -> dict:
        """"Oudste zaak openen" and "Volgende zaak openen": the oldest case in review, else the oldest failed one, else the oldest
        document the intake left to the buyer that waits for him, chosen, with the case list as it is now, so that it is among its
        choices; nothing when none waits."""
        try:
            lines, items = lines_now(), items_now()
            offered = choices(language_now, lines, items)
        except (OSError, ValueError):
            return gr.update()
        found = oldest_waiting(lines, items, offered, new_only)
        return gr.update(choices=offered, value=found[1]) if found is not None else gr.update()

    def handled_marked(case_id: str | None, language_now: str) -> tuple:
        """"Als afgehandeld noteren" on a failed case: its mark, handled_by_hand.json in its folder with the time of the page's clock,
        the one file written, and the case list without it; a mark that stands already (from another browser tab) stays as it is,
        the first counting. A case that did not fail is refused, and its folder is left as it is. A document the intake left to the
        buyer is marked by item_marked."""
        strings = STRINGS[language_now]
        if not case_id:
            return strings["no_case"], gr.update()
        if aid_status.is_item(case_id):
            return item_marked(case_id, language_now)
        try:
            case = load_case(cases_root, case_id)
            failed = _saved_result(case).status == "failed"
        except (OSError, ValueError):
            failed = False
        if not failed:
            return strings["refused"], gr.update()
        try:
            with open(case.root / aid_status.HANDLED_FILE, "x", encoding="utf-8") as noted:
                noted.write(json.dumps({"at": live.now().clock().isoformat(timespec="seconds")}) + "\n")
        except FileExistsError:
            pass
        except OSError as error:
            return strings["settings_failed"].format(code=type(error).__name__), gr.update()
        return (strings["handled_done"].format(po=_literal(case.po_number) if case.po_number else strings["unknown_po"]),
                gr.update(choices=choices(language_now), value=None))

    def item_marked(item_id: str, language_now: str) -> tuple:
        """"Als afgehandeld noteren" on a document the intake left to the buyer: its mark (handled_mark of aid/review/status.py), with
        the time of the page's clock, appended to review_items_handled.jsonl in the cases folder in one write, the one file written,
        and the case list without it; a mark that stands already (from another browser tab) is not written again, the first counting.
        An id that no line of review_items.jsonl gives is refused, and nothing is written."""
        strings = STRINGS[language_now]
        item = aid_status.look_item(cases_root, item_id)
        if item is None:
            return strings["refused"], gr.update()
        if item.handled_at is None:
            try:
                _append_line(Path(cases_root) / aid_status.HANDLED_ITEMS_FILE,
                             json.dumps(aid_status.handled_mark(item, live.now().clock()), ensure_ascii=False))
            except OSError as error:
                return strings["settings_failed"].format(code=type(error).__name__), gr.update()
        return strings["item_handled_done"].format(file=_literal(item.file)), gr.update(choices=choices(language_now), value=None)

    def likely_pages(found: _Placing, now: Deps) -> list:
        """The pages, as images, of the order that is likely first for a document (`found`, _placing_of or _placing_of_case), as the store
        holds it now; none when no order is likely for it or the order has no page (a look from an export), or its files cannot be read."""
        try:
            return ([Image.open(io.BytesIO(page)) for page in _order_pages_of(now.store, found.likely[0].po_number)] if found.likely else [])
        except (OSError, ValueError):
            return []

    def placing_case(case_id: str | None) -> Case | None:
        """The case that the field places for the value of "Zaak" when it is a case opened without a PO number that waits for the buyer
        with nothing done on it (_placeable_case); None for a document, no choice, a folder that is no case, and any other case."""
        if not case_id or aid_status.is_item(case_id) or not names_a_folder(case_id):
            return None
        try:
            case = load_case(cases_root, case_id)
        except (OSError, ValueError):
            return None
        return case if _placeable_case(case) else None

    def place_warning(read: _ItemRead, po_number: str | None, now: Deps, strings: dict[str, str]) -> str:
        """What the buyer is told of the order `po_number` he chose or typed for the document `read` (see the module docstring): "" for
        no number; for a number the assistant does not hold that it does not know it; else the paragraphs of its doubts
        (doubts of aid/review/placing.py), each as Markdown shows it as it is."""
        if not po_number:
            return ""
        if not held(now.store, po_number):
            return strings["place_unknown"].format(po=_literal(po_number))
        return _doubt_text(doubts(cases_root, now.store, read.text, read.sender, po_number, now.settings.po_number_pattern,
                                  now.settings.supplier_emails), strings)

    def place_cleared() -> tuple:
        """The document chosen changed (first of the listeners of "Zaak" that read a document's text): the field that places a document is
        emptied at once, its choices, its choice and its warning, and the document it was filled for forgotten, before placing_shown reads
        the new document, which with scan_reading on takes seconds a page. Until that has finished, the field must not show the orders
        and the warning of the document that was chosen before, nor let a press place the new document on one of them (the second
        reader's finding 4; item_placed checks the same on the server)."""
        return gr.update(choices=[], value=None), gr.update(value="", visible=False), None, gr.update(value="", visible=False)

    def placing_shown(case_id: str | None, language_now: str) -> tuple:
        """The case chosen: the field that places a document, shown (review-place) while the document chosen waits for the buyer, or
        the case opened without a PO number does (_placeable_case, a failed one too) and never for any other case or for none, with the
        orders likely for the document as its choices in the language, each with its reason in words (option_label), the first of them
        chosen, and the warning of that choice; the field of a document with no likely order stays empty, for the buyer to type an
        order. The pages of the order that is likely first go into the frame of the purchase order (the second reader's finding 5:
        show gave the document's own pages first), also for a file the aid could not read (the kind "stuck", _showable), which has the
        order beside it and no field. The last output is the document the field was filled for (the id the browser sent), which a
        press must name again (item_placed): none while the field is hidden. The case comes as the browser sent it (as_sent), and a
        file that cannot be read leaves the field hidden."""
        strings, case_id = STRINGS[language_now], as_sent(case_id)
        hidden = (gr.update(visible=False), gr.update(choices=[], value=None), gr.update(value="", visible=False), gr.update(), None,
                  gr.update(value="", visible=False))
        if not case_id:
            return hidden
        try:
            if aid_status.is_item(case_id):
                item = aid_status.look_item(cases_root, case_id)
                if not _showable(item):
                    return hidden
                now = live.now()
                found = _placing_of(item, now, cases_root, copies)
                if not _placeable(item):             # a file the aid could not read: its likely order beside it, and no field
                    return (*hidden[:3], order_pages(likely_pages(found, now)), None, hidden[5])
            else:                                    # a case opened without a PO number, which nothing was done on, or that failed
                case = placing_case(case_id)
                if case is None:
                    return hidden
                now = live.now()
                found = _placing_of_case(case, now, cases_root)
            options = [(option_label(now.store, likely, strings), likely.po_number) for likely in found.likely]
            first = found.likely[0].po_number if found.likely else None
            warning = place_warning(found.read, first, now, strings)
            pages = likely_pages(found, now)
            why = reasons_html(now.store, found.likely, strings)
        except (OSError, ValueError):
            return hidden
        return (gr.update(visible=True), gr.update(choices=options, value=first, label=strings["place_choice"], info=strings["place_info"]),
                gr.update(value=warning, visible=bool(warning)), order_pages(pages), case_id, gr.update(value=why, visible=bool(why)))

    def place_picked(choice: str | None, case_id: str | None, language_now: str) -> tuple:
        """The order of the field changed (the document's likely order chosen, another chosen or a number typed): the frame of the
        purchase order shows the pages of that order as the store holds it now (none for a number the assistant does not hold, an
        order that is a look from an export, and no choice), and the warning is that of the choice (place_warning). Only for a
        document that waits for the buyer: for a case, and for none, the frame and the warning are left as they are. The case
        comes as the browser sent it (as_sent)."""
        strings, case_id = STRINGS[language_now], as_sent(case_id)
        if not case_id:
            return gr.update(), gr.update()
        number = choice.strip() if isinstance(choice, str) else ""
        try:
            if aid_status.is_item(case_id):
                item = aid_status.look_item(cases_root, case_id)
                if not _placeable(item) or not number:
                    return order_pages([]), gr.update(value="", visible=False)
                now = live.now()
                read = _item_read(item, now.settings, cases_root, copies)
            else:                                    # a case opened without a PO number; any other case is left alone
                case = placing_case(case_id)
                if case is None:
                    return gr.update(), gr.update()
                if not number:
                    return order_pages([]), gr.update(value="", visible=False)
                now = live.now()
                read = _case_read(case)
            warning = place_warning(read, number, now, strings)
            pages = _order_pages_of(now.store, number) if held(now.store, number) else []
        except (OSError, ValueError):
            return gr.update(), gr.update()
        return order_pages([Image.open(io.BytesIO(page)) for page in pages]), gr.update(value=warning, visible=bool(warning))

    def item_placed(choice: str | None, case_id: str | None, language_now: str, filled_for: str | None = ANY_DOCUMENT) -> tuple:
        """"Als bevestiging bij deze inkooporder openen" on a document the intake left to the buyer: a case for its document with the
        order chosen or typed (place_item of aid/review/placing.py, from a copy of the document under its own name in a folder of its
        own under <cases_root>/tmp/work, which goes again), the document marked handled as item_marked marks it, and the case list
        without it. A press with no document that waits for the buyer (none chosen, a case, one handled already or no line gives)
        is refused; no choice and a number the assistant does not hold are answered, and a document that is no longer on this PC says
        where to look for it; none of these opens a case or writes a mark. Every number and file the answer names goes through
        _literal. The press is refused too unless the field was filled for the document now shown: `filled_for` is the document that
        placing_shown filled it for, which the browser sends back (a gr.State), and a field that still holds the orders of the
        document chosen before (its reading takes seconds, or the press crossed the change of the document) is no offer for this
        one (the second reader's finding 4); a caller that gives none (ANY_DOCUMENT: no browser leaves it out) is not checked."""
        strings = STRINGS[language_now]
        if filled_for is not ANY_DOCUMENT and (not case_id or filled_for != case_id):
            return strings["refused"], gr.update()
        item = aid_status.look_item(cases_root, case_id) if case_id and aid_status.is_item(case_id) else None
        case = placing_case(case_id) if item is None else None
        if not _placeable(item) and case is None:
            return strings["refused"], gr.update()
        number = choice.strip() if isinstance(choice, str) else ""
        if not number:
            return strings["place_none"], gr.update()
        now = live.now()
        if not held(now.store, number):
            return strings["place_unknown"].format(po=_literal(number)), gr.update()
        if case is not None:                         # a case opened without a PO number: a new case on the order, and the old one replaced
            try:
                place_case(cases_root, case, number, now.clock(), now.settings.language)
            except ValueError:
                return strings["refused"], gr.update()
            except OSError as error:
                return strings["settings_failed"].format(code=type(error).__name__), gr.update()
            return (strings["place_done"].format(file=_literal(case.input_files[-1].name if case.input_files else case.case_id), po=_literal(number)),
                    gr.update(choices=choices(language_now), value=None))
        try:
            found = _item_document(item, now.settings.watched_folder)
            if found is None:
                return strings["item_missing"].format(time=_moment(item.time)), gr.update()
            try:                                     # with scan_reading on a scan is opened with its searchable copy, as the intake opens one
                kept = _item_copy(item, found, now.settings, cases_root, copies)
            except Exception:                        # the text recognition failed: a case on the original alone would read a scan unchecked
                return strings["place_scan_failed"], gr.update()
            sender = _item_read(item, now.settings, cases_root, copies).sender if now.settings.sender_as_supplier_address else None
            if kept is not None:
                place_item(cases_root, item, number, now.clock(), kept.files, sender)
            else:
                with work_copy_folder(Path(cases_root) / TEMPORARY / WORK, "aid_review_place_") as folder:
                    document = folder / Path(found.attachment or item.file).name
                    document.write_bytes(found.data if found.data is not None else found.path.read_bytes())
                    place_item(cases_root, item, number, now.clock(), document, sender)
        except ValueError:
            return strings["refused"], gr.update()
        except OSError as error:
            return strings["settings_failed"].format(code=type(error).__name__), gr.update()
        return (strings["place_done"].format(file=_literal(item.file), po=_literal(number)),
                gr.update(choices=choices(language_now), value=None))

    def placing_relabelled(language_now: str, case_id: str | None, choice: str | None) -> tuple:
        """The language switched: the words of the field that places a document, its hint, its choices with their reasons, the
        warning on the choice that stands (`choice`, as the browser sent it), the reasons under the field and the button, in the language; the
        value stays. A case
        and no case, and a document that no longer waits for the buyer, have no choices and no warning. The case comes as the
        browser sent it (as_sent)."""
        strings, case_id = STRINGS[language_now], as_sent(case_id)
        words = {"label": strings["place_choice"], "info": strings["place_info"]}
        button = gr.update(value=strings["place_go"])
        nothing = gr.update(**words, choices=[]), gr.update(value="", visible=False), button, gr.update(value="", visible=False)
        if not case_id:
            return nothing
        try:
            if aid_status.is_item(case_id):
                item = aid_status.look_item(cases_root, case_id)
                if not _placeable(item):
                    return nothing
                now = live.now()
                found = _placing_of(item, now, cases_root, copies)
            else:                                    # a case opened without a PO number, which nothing was done on
                case = placing_case(case_id)
                if case is None:
                    return nothing
                now = live.now()
                found = _placing_of_case(case, now, cases_root)
            options = [(option_label(now.store, likely, strings), likely.po_number) for likely in found.likely]
            warning = place_warning(found.read, choice.strip() if isinstance(choice, str) else None, now, strings)
            why = reasons_html(now.store, found.likely, strings)
        except (OSError, ValueError):
            return nothing
        return gr.update(**words, choices=options), gr.update(value=warning, visible=bool(warning)), button, gr.update(value=why, visible=bool(why))

    def strip_acted(language_now: str) -> tuple:
        """The strip's button: the tab Instellingen, on its section that handles the most urgent problem as the aid's files tell it
        now (_PLACES, _SECTIONS), the one the button names, as the strip may be up to TICK_SECONDS old: "Stand van de assistent" for
        the runner and its launcher, "Postvak en AI" for the store of the sign-in, the mailbox and Copilot. A problem that went
        meanwhile, or files that cannot be read, open "Stand van de assistent", which says what the assistant is doing now. That
        section is read again after the press (assistant_shown, chained to it in build_app). Asks Microsoft nothing."""
        try:
            now_deps = live.now()
            now = now_deps.clock()
            found = aid_status.problems(aid_status.assistant(tab.file, cases_root, now_deps.settings, now),
                                        aid_status.case_lines(cases_root, now))
        except (OSError, ValueError):
            found = []
        return gr.update(selected=SETTINGS_TAB), gr.update(selected=_SECTIONS[_PLACES[found[0].kind] if found else "assistant"])

    # Beoordelen in layout B (round 2 of the redesign, plan of 4 December 2026, Task 2): the case list, the case title, the fold of the
    # comparison, the line of what is left and the foot of the case list, each by a handler of its own, bound beside today's or
    # chained after them, so that no handler of today changes. A file that cannot be read leaves on the screen what it showed.

    def list_choices(language: str, keep: str | None = None) -> tuple[list[tuple[str, str]], str]:
        """The case list of layout B: the choices of "Zaak" as choices gives them, in their order and with their values, so that the
        list and the dropdown never disagree, each named on two short lines (_list_case_label, _list_failed_label, _list_item_label,
        and _list_kept_label for a case on screen that left the list, kept); with the group of each, one letter of _LIST_GROUPS per
        choice in their order, for the headings of the list (_list_classes)."""
        strings = STRINGS[language]
        lines, items = lines_now(), items_now()
        offered = choices(language, lines, items, keep=keep)
        summaries = {summary.case_id: summary for summary in offered_cases(cases_root)}
        failed = {line.case_id: line for line in lines if line.state == "failed"}
        looked = {item.item_id: item for item in items if item.state == "look"}
        named, groups = [], ""
        for _, value in offered:
            if value in summaries:
                label, group = _list_case_label(summaries[value], strings), "review"
            elif value in failed:
                label, group = _list_failed_label(failed[value], strings, case_is_tryout(cases_root, value)), "failed"
            elif value in looked:
                label, group = _list_item_label(looked[value], strings), "look"
            else:
                label, group = _list_kept_label(cases_root, value, strings), "gone"
            named.append((label, value))
            groups += _LIST_GROUPS[group]
        return named, groups

    def case_list_picked(choice: str | None) -> str | None:
        """A case picked in the case list of layout B (its input, which the page's own updates do not fire): "Zaak" set to it, whose
        listeners show the case as they do today."""
        return choice

    def case_list_followed(choice: str | None, language_now: str) -> dict:
        """The case list of layout B follows "Zaak": the choices as list_choices names them and the case chosen, kept in the list when
        it left it, at the change of "Zaak" and after every listener whose output is "Zaak" (bound in build_app); with them the list's
        classes, which tell the page's script the group of each case and the language of the labels (_list_classes), in the same
        answer. The case comes as the browser sent it (as_sent), as the timer takes it."""
        case_id = as_sent(choice)
        try:
            named, groups = list_choices(language_now, keep=case_id)
        except (OSError, ValueError):
            return gr.update()
        return gr.update(choices=named, value=case_id, elem_classes=_list_classes(groups, language_now))

    def all_cases_opened() -> dict:
        """"Alle zaken van de laatste 7 dagen" at the foot of the case list: no case chosen, so that the view without a case shows the
        table of every case of the last 7 days; the listeners of "Zaak" do the rest, as after a close."""
        return gr.update(value=None)

    def cases_foot_shown(language_now: str, strip_html: str | None) -> tuple:
        """The foot of the case list, after the strip was read: its button "Alle zaken van de laatste 7 dagen (22)", counted as
        strip_read counts the strip's fold, and the strip's last line (#review-strip-meta, which the strip holds on the page of this
        PC with its settings file only) in small type; no line where the strip has none."""
        try:
            label = gr.update(value=STRINGS[language_now]["review_all"].format(n=len(lines_now()) + len(items_now())))
        except (OSError, ValueError):
            label = gr.update()
        found = re.search(r'<div class="meta" id="review-strip-meta">(.*?)</div>', strip_html or "", re.S)
        return label, f'<p class="meta">{escape(unescape(found.group(1)))}</p>' if found else ""

    def case_titled(case_id: str | None, current: dict | None, language_now: str) -> str:
        """The title of the decision panel: the order and the supplier of the case chosen, "Inkooporder 250106 · S06", and under it its
        points and when it came in, "3 punten · binnengekomen 03-12-2026 09:00" ("mislukt, zelf bekijken" for a failed case, "mislukt,
        door u afgehandeld" once it is noted as handled); for a
        document left to the buyer its file and the time of the scan; nothing without a case, or for one that cannot be read. The
        case comes as the browser sent it (as_sent)."""
        strings, case_id = STRINGS[language_now], as_sent(case_id)
        if not case_id:
            return ""
        if aid_status.is_item(case_id):
            item = aid_status.look_item(cases_root, case_id)
            return "" if item is None else (f"## {_literal(strings['item_name'].format(file=item.file))}\n\n"
                                            f"{strings['review_case_line'].format(items=strings['state:look'], time=item.time.strftime(DAY_FORM))}")
        try:
            meta = json.loads((Path(cases_root) / case_id / "case.json").read_text(encoding="utf-8"))
            summary = _points_summary(case_id, meta, _saved_result(load_case(cases_root, case_id)))
        except (OSError, ValueError, KeyError):
            return ""
        supplier = f" · {_literal(summary.supplier)}" if summary.supplier else ""
        handled = summary.status == "failed" and (Path(cases_root) / case_id / aid_status.HANDLED_FILE).exists()
        items = (strings["case_failed_handled"] if handled else strings["case_failed_look"] if summary.status == "failed"
                 else strings["item_one"] if summary.items == 1 else strings["items_many"].format(n=summary.items))
        number = _literal(summary.po_number) if summary.po_number else strings["unknown_po"]
        return (f"## {strings['po_document']} {number}{supplier}\n\n"
                f"{strings['review_case_line'].format(items=items, time=_day(summary.opened_at))}")

    def comparison_counted(current: dict | None, language_now: str) -> dict:
        """The label of the fold of the comparison under the documents, which counts its three lists: "Vergelijking · Afwijkingen 3 ·
        Niet te vergelijken 0 · Overeenkomsten 13"; the fold shows only for a case that was compared, as record_shown shows its
        lists."""
        strings = STRINGS[language_now]
        compared = bool(current) and current.get("compared", True)
        lists = current["lists"] if compared else empty
        counts = {name: len(lists[name]) for name in ("flags", "uncompared", "matches")}
        # the item of the whole case is no difference, and neither is a standard charge that was taken over
        counts["flags"] -= sum(1 for row in lists["flags"] if not row.field or row.reason.startswith(TAKEN_OVER))
        label = " · ".join([strings["record"], *(f"{strings[name]} {counts[name]}" for name in ("flags", "uncompared", "matches"))])
        return gr.update(label=label, visible=compared)

    def left_counted(case_id: str | None, current: dict | None, language_now: str) -> str:
        """The line under "Zaak afsluiten": what is left to decide on the case chosen, as the note of a decision row says it (row_note):
        its points with a review item without a decision that stands, but the item of a message not sent (_points_left: the items of
        a line that could not be paired are one point, P25); "Alles is besloten: u kunt de zaak afsluiten." once none is left, or what a
        question that waits for an address needs (_left_text); nothing without a case, on a document left to the buyer, on a case that is not in review or
        waiting for its PO (the cases "Zaak afsluiten" shows on, case_framed), or when its files cannot be read. The case comes as the
        browser sent it (as_sent)."""
        strings, case_id = STRINGS[language_now], as_sent(case_id)
        if not case_id or aid_status.is_item(case_id):
            return ""
        try:
            if aid_status.case_states(cases_root, [case_id]).get(case_id) not in ("review", "waiting_po"):
                return ""
            case = load_case(cases_root, case_id)
            result = _saved_result(case)
            now = live.now().settings
            return _left_text(case, result, standing_decisions(case, wait_days(now)), now, strings)
        except (OSError, ValueError, KeyError):
            return ""

    def left_after_close(case_id: str | None, current: dict | None, language_now: str) -> str | dict:
        """The line of what is left (left_counted) after a close that leaves the case on the screen; without a case, what stands."""
        return left_counted(case_id, current, language_now) if as_sent(case_id) else gr.skip()

    def can_recheck_case(case_id: str | None) -> bool:
        """Whether `case_id` is an open review or failed confirmation case on this PC that can be checked again."""
        if not acting or not case_id or aid_status.is_item(case_id):
            return False
        try:
            case = load_case(cases_root, case_id)
            if case.kind != "confirmation" or (case.root / CAPTURE_FILE).exists():
                return False
            if not case.input_files or any(not Path(path).is_file() for path in case.input_files):
                return False
            return aid_status.case_states(cases_root, [case_id]).get(case_id) in ("review", "waiting_po", "failed")
        except (OSError, ValueError):
            return False

    def recheck_choices(language_now: str) -> list[tuple[str, str]]:
        """The confirmation cases offered for re-checking under "Alle zaken van de laatste 7 dagen"."""
        try:
            return recheck.recent_recheck_choices(cases_root, live.now().clock(), language_now)
        except (OSError, ValueError):
            return []

    def recheck_choices_refreshed(language_now: str) -> dict:
        """Refresh the choices of the recheck dropdown under "Alle zaken van de laatste 7 dagen"."""
        return gr.update(choices=recheck_choices(language_now), label=STRINGS[language_now]["review_recheck_pick"])

    def case_recheck_shown(case_id: str | None, language_now: str) -> dict:
        """Show "Opnieuw controleren" inside #review-case while viewing an open review or failed confirmation case."""
        return gr.update(value=STRINGS[language_now]["review_recheck"], visible=can_recheck_case(case_id))

    def case_rechecked(case_id: str | None, language_now: str) -> tuple:
        """"Opnieuw controleren" inside #review-case: queue a fresh confirmation case from the currently open case."""
        strings = STRINGS[language_now]
        if not case_id or aid_status.is_item(case_id):
            return strings["no_case"], gr.update()
        try:
            new = recheck.recheck_case(cases_root, case_id, now=live.now().clock(), language=language_now)
        except (ValueError, FileNotFoundError):
            return strings["review_recheck_failed"], gr.update()
        except OSError as error:
            return strings["settings_failed"].format(code=type(error).__name__), gr.update()
        try:
            still_open = not replaced(load_case(cases_root, case_id))
        except (OSError, ValueError):
            still_open = False
        text = (strings["review_recheck_started"].format(number=_literal(new.po_number)) if new.po_number
                else strings["review_recheck_started_unknown"])
        return text, gr.update(choices=choices(language_now), value=case_id if still_open else None)

    def all_case_rechecked(chosen: str | None, language_now: str) -> tuple:
        """"Opnieuw controleren" under "Alle zaken van de laatste 7 dagen": queue a fresh confirmation case from the chosen case."""
        strings, case_id = STRINGS[language_now], as_sent(chosen)
        if not case_id or aid_status.is_item(case_id):
            return strings["review_recheck_pick_first"], gr.update()
        try:
            new = recheck.recheck_case(cases_root, case_id, now=live.now().clock(), language=language_now)
        except (ValueError, FileNotFoundError):
            return strings["review_recheck_failed"], gr.update(choices=recheck_choices(language_now), value=None)
        except OSError as error:
            return strings["settings_failed"].format(code=type(error).__name__), gr.update()
        text = (strings["review_recheck_started"].format(number=_literal(new.po_number)) if new.po_number
                else strings["review_recheck_started_unknown"])
        return text, gr.update(choices=recheck_choices(language_now), value=None)

    def review_b_relabelled(language_now: str, case_id: str | None, current: dict | None) -> tuple:
        """The language switched: the words of layout B in the language, in one answer, as the switch has many listeners already: the
        heading of the case list, the case title (case_titled), the label of the fold of the comparison (comparison_counted), the
        line of what is left (left_counted), and on this PC the recheck controls. The case comes as the browser sent it (as_sent)."""
        strings = STRINGS[language_now]
        base = (f"## {strings['review_cases']}", case_titled(case_id, current, language_now),
                comparison_counted(current, language_now), left_counted(case_id, current, language_now))
        if not acting:
            return base
        return (*base,
                gr.update(choices=recheck_choices(language_now), label=strings["review_recheck_pick"]),
                gr.update(value=strings["review_recheck"]),
                "",
                gr.update(value=strings["review_recheck"], visible=can_recheck_case(as_sent(case_id))))

    try:                                         # what the page shows before its load reads it again
        first_lines, first_items, first_strip = lines_now(), items_now(), strip_read("nl")
    except (OSError, ValueError):
        first_lines, first_items, first_strip = [], [], _Strip("", None, first["review_all"].format(n=0), _all_html([], set(), "nl"))

    # delete_cache: every hour the page library removes the temporary files of this page that are older than an hour (an uploaded
    # file, the page images of a document), so a file goes between one and two hours after it was made, and all of them at a stop
    # with Ctrl-C in the page's own window. The launcher ends the page with terminate, which leaves them: the page's next start
    # empties <cases_root>/tmp, where they lie (aid/review/__main__.py).
    with gr.Blocks(analytics_enabled=False, title=first["title"], delete_cache=(3600, 3600)) as app:
        state = gr.State(None)
        app.group_saver = group_saver                # the saver of a point of an unpaired line (P25), for its block and the tests
        wanted = gr.State(None)                      # the write of the query to undo, selected when its case is shown
        listed = gr.State(None)                      # the case list as queue_ticked sent it last
        place_for = gr.State(None)    # the document the field that places a document was filled for (placing_shown)
        ticker = gr.Timer(TICK_SECONDS)              # the strip, the count and the case list read again (see the module docstring)
        with gr.Row(elem_id="page-head"):            # the tool's name, and the language switch on its right (see the module docstring)
            title = gr.Markdown(f"# {first['title']}", elem_classes=["page-title"])
            # the chip of the test mode, shown while it is on, and the hidden style element of the rail of the settings tab (its
            # words, filled by rail_filled of _settings_tab and bound below), which stays in the page whichever tab is open
            test_chip = gr.HTML("", visible=False, apply_default_css=False, container=False, padding=False, js_on_load=None,
                                elem_id="test-mode-chip")
            help_chip = gr.HTML("", visible=False, apply_default_css=False, container=False, padding=False, js_on_load=HELP_CHIP_JS,
                                elem_id="help-chip")           # who helps, while help_contact is set (help_filled of _settings_tab)
            rail_style_element = gr.HTML("", visible="hidden", apply_default_css=False, container=False, padding=False, js_on_load=None,
                                         elem_id="settings-rail-style")
            # round 2: the style element of the drop zones' words, here as the rail's is, since the page library builds a tab's
            # content only once it is opened (files_words_styled of _files_tab fills it); none where the tabs offer no drop zone
            files_words = (None if tab.share or tab.file is None else
                           gr.HTML("", visible="hidden", apply_default_css=False, container=False, padding=False, js_on_load=None,
                                   elem_id="files-words"))
            language = gr.Radio(choices=[("Nederlands", "nl"), ("English", "en")], value="nl", label=first["language"], show_label=False,
                                scale=0, elem_classes=["language-switch"])
        # the page's six tabs, in the bar (RAIL_CSS of aid/review/look.py); the settings tab has a gr.Tabs of its own
        with gr.Tabs(elem_classes=["page-tabs"], overflow_behavior="wrap") as tabs:
            with gr.Tab(first["review_tab"], id=REVIEW_TAB) as review_tab:
                with gr.Row(elem_id="review-strip-row"):
                    strip = gr.HTML(first_strip.html, apply_default_css=False, container=False, padding=False, js_on_load=None,
                                    elem_id="review-strip")
                    if acting:
                        strip_action = gr.Button(first_strip.action or "", visible=first_strip.action is not None, size="sm", scale=0,
                                                 min_width=0, elem_id="review-strip-action")
                # Layout B (round 2 of the redesign, plan of 4 December 2026, Task 2): one row of three columns under the strip, the case
                # list, the documents and the decision panel; while no case is chosen the view without a case stands where the
                # documents and the panel stand (REVIEW_CSS of aid/review/look.py shows each by what the page holds). Each part keeps
                # the components of today, moved, so that every handler keeps its wiring.
                with gr.Row(elem_id="review-work", equal_height=False):
                    with gr.Column(scale=0, min_width=0, elem_id="review-cases"):
                        with gr.Row(elem_id="review-cases-head"):
                            cases_title = gr.Markdown(f"## {first['review_cases']}", elem_id="review-cases-title")
                            refresh = gr.Button(first["refresh"], size="sm", scale=0, min_width=0)
                        # the case list, fed with the choices of "Zaak", which stays as the carrier of today's listeners, hidden
                        first_named, first_groups = list_choices("nl")
                        case_list = gr.Radio(choices=first_named, value=None, label=first["review_cases"], show_label=False,
                                             container=False, elem_id="review-case-list", elem_classes=_list_classes(first_groups, "nl"))
                        case_choice = gr.Dropdown(choices=choices("nl", first_lines, first_items), value=None, label=first["case"],
                                                  elem_classes=["ia-hidden-carrier"])
                        with gr.Column(scale=0, min_width=0, elem_id="review-cases-foot"):
                            all_open = gr.Button(first_strip.fold, size="sm", elem_id="review-all-open")
                            cases_meta = gr.HTML("", apply_default_css=False, container=False, padding=False, js_on_load=None,
                                                 elem_id="review-cases-meta")
                    with gr.Column(scale=1, min_width=0, elem_id="review-none"):
                        with gr.Row(elem_id="review-pick-row") as pick_row:
                            pick = gr.Markdown(pick_text(first_lines, first_items, first), elem_id="review-pick", elem_classes=["notice"])
                            oldest = gr.Button(first["review_open_oldest"], variant="primary", visible=waits(first_lines, first_items),
                                               scale=0, min_width=200, elem_id="review-oldest")
                        with gr.Accordion(first_strip.fold, open=True, elem_id="review-all") as fold:
                            fold_table = gr.HTML(first_strip.table, apply_default_css=False, js_on_load=None, elem_id="review-all-table",
                                                 elem_classes=["ia-scroll", "ia-fade"])
                            if acting:
                                with gr.Row(elem_id="review-recheck-row"):
                                    recheck_pick = gr.Dropdown(choices=recheck_choices("nl"), value=None,
                                                               label=first["review_recheck_pick"], scale=3, elem_id="review-recheck-pick")
                                    recheck_all_btn = gr.Button(first["review_recheck"], variant="secondary", size="sm", scale=0,
                                                                min_width=180, elem_id="review-all-recheck")
                                recheck_note = gr.Markdown("", elem_id="review-recheck-note", elem_classes=["answer"],
                                                           latex_delimiters=[])
                    with gr.Column(scale=1, min_width=0, elem_id="review-docs"):
                        with gr.Column(visible=False, elem_id="review-evidence") as evidence_part:
                            documents_title = gr.Markdown(f"## {first['documents']}")
                            gr.HTML('<button type="button" class="ia-review-link" id="review-return-point" hidden></button>',
                                    elem_id="review-evidence-tools", apply_default_css=False, container=False, padding=False,
                                    js_on_load=None)
                            with gr.Column(elem_id="review-documents"):           # the purchase order above, the supplier's document below
                                po_gallery = gr.Gallery(label=first["po_document"], columns=1, height="100%", object_fit="contain",
                                                        elem_classes=["doc-view", "ia-evidence-order"])
                                doc_gallery = gr.Gallery(label=first["document"], columns=1, height="100%", object_fit="contain",
                                                         elem_classes=["doc-view", "ia-evidence-supplier"])
                            # the three lists in one closed fold under the documents, its label counting them (comparison_counted)
                            with gr.Accordion(first["record"], open=False, elem_id="review-comparison") as comparison:
                                with gr.Column(elem_id="review-record") as record_part:          # each list, or one sentence in its place
                                    record_title = gr.Markdown(f"## {first['record']}")
                                    flags_title = gr.Markdown(f"### {first['flags']}")
                                    flags_empty = gr.Markdown("", visible=False, elem_id="review-flags-empty", elem_classes=["empty-line"])
                                    flags_table = gr.Dataframe(value=tables(empty, "nl")[0], interactive=False, wrap=True,
                                                               column_widths=COLUMN_WIDTHS)
                                    uncompared_title = gr.Markdown(f"### {first['uncompared']}")
                                    uncompared_empty = gr.Markdown("", visible=False, elem_id="review-uncompared-empty",
                                                                   elem_classes=["empty-line"])
                                    uncompared_table = gr.Dataframe(value=tables(empty, "nl")[2], interactive=False, wrap=True,
                                                                    column_widths=COLUMN_WIDTHS)
                                    matches_title = gr.Markdown(f"### {first['matches']}")
                                    matches_empty = gr.Markdown("", visible=False, elem_id="review-matches-empty", elem_classes=["empty-line"])
                                    matches_table = gr.Dataframe(value=tables(empty, "nl")[1], interactive=False, wrap=True,
                                                                 column_widths=COLUMN_WIDTHS, max_height=360)
                    # The decisions scroll between the case title and the close controls. The answer of a close stays after the case.
                    with gr.Column(scale=0, min_width=0, elem_id="review-panel", elem_classes=["ia-scroll"]):
                        gone = gr.Markdown("", visible=False, elem_id="review-gone")
                        case_title = gr.Markdown("", elem_id="review-case-title")
                        with gr.Column(visible=False, scale=1, min_width=0, elem_id="review-case") as case_part:
                            after_line = gr.Markdown("", visible=False, elem_id="review-after", elem_classes=["notice"])
                            banner = gr.Markdown(f"**{first['banner']}**", visible=False, elem_classes=["notice", "attention"])
                            hint = gr.Markdown("", visible=False, elem_id="review-hint", elem_classes=["notice"])
                            entered_line = gr.Markdown("", visible=False, elem_id="review-entered", elem_classes=["notice"])
                            failed_notice = gr.Markdown("", visible=False, elem_id="review-failed", elem_classes=["notice", "attention"])
                            if acting:
                                case_recheck_btn = gr.Button(first["review_recheck"], variant="secondary", size="sm", visible=False,
                                                             elem_id="review-case-recheck")
                            # package P31, Task 7: the order that a document left to the buyer belongs to, to choose and place
                            with gr.Column(visible=False, scale=0, min_width=0, elem_id="review-place") as place_part:
                                place_choice = gr.Dropdown(choices=[], value=None, label=first["place_choice"], info=first["place_info"],
                                                           allow_custom_value=True, elem_id="review-place-choice")
                                place_why = gr.HTML("", visible=False, apply_default_css=False, container=False, padding=False, js_on_load=None,
                                                    elem_id="review-place-why")
                                place_warn = gr.Markdown("", visible=False, elem_id="review-place-warn", elem_classes=["notice", "attention"])
                                place_button = gr.Button(first["place_go"], elem_id="review-place-go")
                            replies_block = gr.HTML("", visible=False, apply_default_css=False, container=False, padding=False, js_on_load=None,
                                                    elem_id="review-replies")
                            decisions_title = gr.Markdown(f"## {first['decisions']}")

                            @gr.render(inputs=[state, language])
                            @quiet
                            def decision_rows(current: dict | None, language_now: str):
                                if not current:
                                    return
                                strings = STRINGS[language_now]
                                rows = [row for name in ("flags", "uncompared") for row in current["lists"][name] if _REVIEW_ITEM.fullmatch(row.item_id)]
                                by_item = {row.item_id: row for row in rows}
                                if (held := windows.here()) is not None:   # what the points say of a newer confirmation was read (close)
                                    key = f"overtaken:{current['case_id']}"
                                    held.pop(key, None)
                                    if said := current.get("overtaken", {}).get("nl"):
                                        held[key] = said
                                chains = []
                                if (current.get("above") or {}).get(language_now):
                                    gr.HTML(current["above"][language_now], apply_default_css=False, container=False, padding=False,
                                            js_on_load=None, elem_classes=["decision-above"])
                                if current.get("shortcuts"):
                                    gr.HTML('<span id="ia-shortcuts-on" hidden></span>', apply_default_css=False, container=False, padding=False,
                                            js_on_load=None, elem_classes=["ia-shortcuts-mark"])
                                    bulk_row(current, language_now, rows)
                                if current.get("bulk_note"):
                                    why, numbers = current["bulk_note"]
                                    gr.Markdown(left_alone_note(why, numbers, language_now), elem_classes=["row-note", "decision-bulk-note"])
                                # one block per point (P25, point_groups), numbered as the marks on the documents are: the items of
                                # a line that could not be paired as one block (group_rows), every other item as its own row
                                for group in point_groups(rows, current):
                                    evidence = current.get("evidence", {}).get(group.number, ())
                                    required = current.get("required_items", set()).intersection(group.item_ids)
                                    classes = ["decision-row", *(["ia-decision-required"] if required else [])]
                                    if group.cause is not None:
                                        chains.append(group_rows(current, language_now, group, classes, evidence))
                                        continue
                                    number, row = group.number, by_item[group.item_ids[0]]
                                    chosen = current["decisions"].get(row.item_id, {})
                                    # one block per point (layout B, the picture beoordelen-b): what is decided on top (its number,
                                    # heading, state word, values, reason and sources, _point_html), under it the choice in short
                                    # words, and under the choice the tick of the article price beside the row's note, which answers
                                    # the choice in the row; the style rules stack the two columns of the row
                                    found = current.get("help")           # package P31, part 12c: the help beside a point
                                    with gr.Row(elem_classes=classes):
                                        with gr.Column(scale=2, min_width=0):
                                            gr.HTML(_point_html(row, language_now, number, evidence,
                                                                found.earlier.get(row.item_id) if found else None,
                                                                (current.get("facts") or {}).get(language_now, {}).get(row.item_id),
                                                                current.get("overtaken", {}).get(language_now, {}).get(row.item_id, "")),
                                                    apply_default_css=False, container=False, padding=False, js_on_load=None,
                                                    elem_classes=["decision-what"])
                                        again = row.item_id in current.get("again", ())
                                        with gr.Column(scale=3, min_width=0):
                                            # interactive given: the browser takes a rendered component that holds a value, and whose
                                            # listener it does not know yet, for a display only, and greys out a row on which a choice
                                            # stands
                                            radio = gr.Radio(choices=_decision_choices(row, current["kind"], strings, again, current.get("askable"),
                                                                                       row.item_id in current.get("doubtful", ())),
                                                             value=chosen.get("decision"), label=strings["decision"], show_label=False,
                                                             key=f"decision-{current['case_id']}-{row.item_id}", interactive=True)
                                            is_price = row.field == "price"
                                            with gr.Row(elem_classes=["decision-foot"]):
                                                tick = gr.Checkbox(value=chosen.get("article_update", row.item_id in current["articles"]),
                                                                   label=strings["article_update"],
                                                                   visible=is_price and chosen.get("decision") == "confirm",
                                                                   key=f"article-{current['case_id']}-{row.item_id}", interactive=True)
                                                # its key begins with "note-", and it keeps none of its last answer when the rows are
                                                # rendered again (the language switch, the case shown again): a decision that stands
                                                # says "Opgeslagen." in the language of the page
                                                note = gr.Markdown(" ".join(part for part in (strings["row_saved"], effect_line(
                                                    current, row.item_id, chosen.get("decision"), chosen.get("article_update", False),
                                                    language_now)) if part)
                                                    if chosen.get("decision") else "", elem_classes=["row-note"],
                                                                   key=f"note-{current['case_id']}-{row.item_id}", preserved_by_key=None)
                                    # the line of what is left under "Zaak afsluiten" follows each saved choice (left_counted)
                                    if row.reason not in LOOKS and row.field and not (row.item_id in current["askable"]
                                                                                     if current.get("askable") is not None else can_ask(row)):
                                        gr.Markdown(strings["row_write_yourself"], elem_classes=["row-note"])
                                    chains.append(radio.input(saver(current["case_id"], row.item_id, is_price=is_price, with_tick=True),
                                                              inputs=[radio, tick, language, state], outputs=[note, hint, tick],
                                                              show_progress="hidden").then(
                                        left_counted, inputs=[case_choice, state, language], outputs=left_line, show_progress="hidden",
                                        preprocess=False, queue=False).then(
                                        banner_changed, inputs=case_choice, outputs=banner, show_progress="hidden", preprocess=False, queue=False))
                                    tick.input(saver(current["case_id"], row.item_id),
                                               inputs=[radio, tick, language, state], outputs=[note, hint], show_progress="hidden")
                                    help_row(current, language_now, row)
                                # under the points, the messages that closing the case would send: one closed fold for each message, made by
                                # the code that sends it, and drawn again after each saved choice
                                if chains:
                                    held = windows.here()
                                    outgoing_box = gr.HTML(outgoing_for(current["case_id"], language_now,
                                                                        held is not None and held.pop("open", None) == current["case_id"]),
                                                           apply_default_css=False, container=False,
                                                           padding=False, js_on_load=None, elem_id="review-outgoing")
                                    asking = ai_offered(current["case_id"])
                                    if asking:           # ai_messages: the two buttons under the preview, shown only while they apply
                                        write_now, standard_now = ai_visible(current["case_id"])
                                        write_btn = gr.Button(strings["ai_write"], size="sm", variant="secondary", visible=write_now,
                                                              elem_id="review-ai-write")
                                        standard_btn = gr.Button(strings["ai_standard"], size="sm", variant="secondary", visible=standard_now,
                                                                 elem_id="review-ai-standard")
                                        shown_at = [outgoing_box, write_btn, standard_btn]
                                        write_btn.click(functools.partial(ai_written, current["case_id"]),     # a partial: the press is a generator
                                                        inputs=[language], outputs=shown_at, show_progress="hidden")
                                        standard_btn.click(lambda language_then, case_id=current["case_id"]: ai_standard(case_id, language_then),
                                                           inputs=[language], outputs=shown_at, show_progress="hidden")
                                    for chain in chains:
                                        if asking:
                                            chain.then(lambda language_then, case_id=current["case_id"]: ai_parts(case_id, language_then),
                                                       inputs=[language], outputs=shown_at, show_progress="hidden", queue=False)
                                        else:
                                            chain.then(lambda language_then, case_id=current["case_id"]: outgoing_for(case_id, language_then),
                                                       inputs=[language], outputs=outgoing_box, show_progress="hidden", queue=False)
                                # under the points, the prices compared under a basis their line did not state that have no point
                                # here (P29), which only the column Reden in the closed fold "Vergelijking" names (basis_note)
                                noted = basis_note(current["lists"], set(by_item), language_now)
                                if noted:
                                    gr.HTML(noted, apply_default_css=False, container=False, padding=False, js_on_load=None,
                                            elem_classes=["ia-basis-note"])

                            def bulk_row(current: dict, language_now: str, rows: list) -> None:
                                """The row above two or more open points (the setting review_shortcuts): "Alle 3 open punten:" with
                                Houden, Vragen and Onopgelost, and Overnemen only when each open point would write a change. A press saves
                                the choice on every open point (bulk_saver) and draws the points again."""
                                strings = STRINGS[language_now]
                                groups = [group for group in point_groups(rows, current)
                                          if not any(item_id in current["decisions"] or item_id in current.get("doubtful", ())
                                                     for item_id in group.item_ids)]
                                if len(groups) < 2:
                                    return
                                every = all(group.cause is None and group.item_ids[0] in current.get("writes", ()) for group in groups)
                                by_item = {row.item_id: row for row in rows}
                                asks = any(bulk_offers(current, group, by_item) for group in groups)      # no "Vragen" that asks nothing
                                with gr.Row(elem_classes=["decision-bulk"]):
                                    gr.Markdown(strings["bulk_title"].format(n=len(groups)), elem_classes=["decision-bulk-title"])
                                    for decision in ("confirm", "keep", "ask", "unresolved"):
                                        if (decision == "confirm" and not every) or (decision == "ask" and not asks):
                                            continue
                                        press = gr.Button(strings[f"short:{decision}"], size="sm", scale=0, min_width=0,
                                                          key=f"bulk-{current['case_id']}-{decision}")
                                        press.click(bulk_saver(current["case_id"], decision), inputs=[language, state],
                                                    outputs=[state, left_line, banner], show_progress="hidden")

                            def help_row(current: dict, language_now: str, row: FlagRow) -> None:
                                """The field and the press under a point "no lead time known for the supplier" or "no address for the
                                supplier" (package P31, part 12c, rows 4.28 and 4.38; aid/review/point_help.py), inside decision_rows, a
                                row of its own after the point's (class decision-help): a line that names the supplier and what to do, the
                                field (the lead time in days; the address, filled with the sender of the e-mail the confirmation came in
                                when the case kept it) with its button, and the note of the press (help_saver). Only on the page of this PC
                                with its settings file, as the settings tab offers nothing else, and only while the settings, as they are
                                now, hold no value for the case's supplier (offered). The field is plain text and keyed by the point."""
                                found, kind = current.get("help"), point_help.kind_of(row.reason)
                                if (not acting or found is None or kind not in ("lead_time", "address")
                                        or not point_help.offered(kind, found.supplier, live.now().settings)):
                                    return
                                strings, key = STRINGS[language_now], f"{current['case_id']}-{row.item_id}"
                                with gr.Row(elem_classes=["decision-help"]):
                                    gr.HTML(point_help.help_html(kind, found.supplier, found.sender, language_now), apply_default_css=False,
                                            container=False, padding=False, js_on_load=None, elem_classes=["decision-help-text"])
                                    with gr.Row(elem_classes=["decision-help-field"]):
                                        field = gr.Textbox(value=(found.sender or "") if kind == "address" else "", max_lines=1, interactive=True,
                                                           label=strings["settings_supplier_lead_time" if kind == "lead_time" else "settings_supplier_email"],
                                                           key=f"help-{key}")
                                        button = gr.Button(strings["help_lead_save" if kind == "lead_time" else "help_address_save"], size="sm",
                                                           scale=0, min_width=120)
                                    note = gr.Markdown("", elem_classes=["row-note"], key=f"note-help-{key}", preserved_by_key=None)
                                saved = gr.on(triggers=[button.click, field.submit], fn=help_saver(current["case_id"], kind, ""),
                                              inputs=[field, language], outputs=note, show_progress="hidden")
                                if kind == "address":            # the line under "Zaak afsluiten" asked for it
                                    saved.then(left_counted, inputs=[case_choice, state, language], outputs=left_line, show_progress="hidden",
                                               preprocess=False, queue=False)

                            def group_rows(current: dict, language_now: str, group: PointGroup, classes: list[str],
                                           evidence: Sequence[EvidenceTarget]):
                                """The block of the point of a line that could not be paired (P25 points 2 and 3, design of round 2,
                                section 6), inside decision_rows: what is decided on top (_group_html: its number, its heading, its
                                state word, the sentence of its cause and the two candidate lines), under it the choice in the short
                                words of GROUP_DECISIONS only ("Houden", "Vragen", "Onopgelost"), and the block's note. Its choice is
                                saved on every item of the point (group_saver), and the line of what is left follows the save. The
                                choice shown is the one that stands on every item of the point, none while they differ. Items that
                                each have a decision that stands but not one choice of the block for all (decided one by one by an
                                older page, "Overnemen" too) leave the point decided, as the line of what is left and the close see
                                it: the block then shows no choice, its state word "Besloten" (the class decision-settled) and the
                                note "Opgeslagen." with the sentence that its items were decided one by one. Returns the last listener of the choice, to which
                                decision_rows binds the fold of the message that closing sends."""
                                strings, first = STRINGS[language_now], group.item_ids[0]
                                standing = {current["decisions"].get(item_id, {}).get("decision") for item_id in group.item_ids}
                                chosen = next(iter(standing)) if len(standing) == 1 else None
                                chosen = chosen if chosen in GROUP_DECISIONS else None
                                settled = chosen is None and all(item_id in current["decisions"] for item_id in group.item_ids)
                                with gr.Row(elem_classes=[*classes, "decision-group", *(["decision-settled"] if settled else [])]):
                                    with gr.Column(scale=2, min_width=0):
                                        rows = [row for name in ("flags", "uncompared") for row in current["lists"][name]
                                                if row.item_id in group.item_ids]
                                        gr.HTML(_group_html(group, current.get("candidates") or {}, language_now, rows, evidence,
                                                            (current.get("facts") or {}).get(language_now, {}).get(group.item_ids[0])),
                                                apply_default_css=False,
                                                container=False, padding=False, js_on_load=None, elem_classes=["decision-what"])
                                    with gr.Column(scale=3, min_width=0):
                                        askable = current.get("askable")        # "Vragen" only where the close makes a question of an item
                                        offered = [decision for decision in GROUP_DECISIONS
                                                   if decision != "ask" or askable is None or any(item_id in askable for item_id in group.item_ids)]
                                        radio = gr.Radio(choices=[(strings[f"short:{decision}"], decision) for decision in offered],
                                                         value=chosen, label=strings["decision"], show_label=False,
                                                         key=f"decision-{current['case_id']}-{first}", interactive=True)
                                        with gr.Row(elem_classes=["decision-foot"]):
                                            said = (" ".join(part for part in (strings["row_saved"], effect_line(current, first, chosen, False, language_now)
                                                                              ) if part) if chosen
                                                    else f"{strings['row_saved']} {strings['p25_unpaired:apart']}" if settled else "")
                                            note = gr.Markdown(said, elem_classes=["row-note"],
                                                               key=f"note-{current['case_id']}-{first}", preserved_by_key=None)
                                return radio.input(group_saver(current["case_id"], group.item_ids), inputs=[radio, language, state],
                                                   outputs=[note, hint], show_progress="hidden").then(
                                    left_counted, inputs=[case_choice, state, language], outputs=left_line, show_progress="hidden",
                                    preprocess=False, queue=False)
                        with gr.Column(scale=0, min_width=0, elem_id="review-close"):
                            with gr.Row():                   # a failed case has the second in place of the first
                                close_button = gr.Button(first["close"], variant="primary", visible=False)
                                handled = gr.Button(first["handled_go"], variant="primary", visible=False, elem_id="review-handled")
                            left_line = gr.Markdown("", elem_id="review-left")
                            gr.HTML('<button type="button" class="ia-review-link" id="review-next-point" hidden></button>',
                                    elem_id="review-point-nav", apply_default_css=False, container=False, padding=False, js_on_load=None)
                            with gr.Row(elem_id="review-answer-row"):
                                with gr.Column(elem_id="review-answer-text"):
                                    status = gr.Markdown("", elem_classes=["answer"])
                                    next_preview = gr.Markdown("", visible=False, elem_id="review-next-preview")
                                next_case = gr.Button(first["review_open_next"], variant="primary", visible=False, scale=0, min_width=200,
                                                      elem_id="review-next")
                            # the clear of its answer on a switch, bound here, before every other listener of the switch that skips
                            # the queue: the browser sends a switch's requests in the order of their binding, a few at a time, and a
                            # close pressed during the switch must not have its fresh answer wiped by a clear answered after it
                            language.change(close_answer_cleared, inputs=language, outputs=[status, next_preview, next_case],
                                            show_progress="hidden", queue=False)
                            with gr.Column(visible=False, elem_id="review-undo") as undo_part:     # its answer is the status line, above it
                                undo_title = gr.Markdown(f"### {first['undo_title']}")
                                with gr.Row():
                                    undo_choice = gr.Dropdown(choices=[], value=None, label=first["undo_choice"], scale=4)
                                    undo_button = gr.Button(first["undo"], scale=1)
            with gr.Tab(first["hand_tab"], id=hand_list.TAB) as hand_tab:
                hand_label_read = _hand_tab(gr, app, language, hand_tab, live, tab, cases_root, ticker)
            # what follows every listener that sets "Zaak": the case list of "Beoordelen" takes the dropdown's choices and its value
            follow = dict(fn=case_list_followed, inputs=[case_choice, language], outputs=case_list, show_progress="hidden", preprocess=False,
                          queue=False)
            with gr.Tab(first["overview_tab"], id=overview_tab.TAB) as overview_block:
                review = overview_find.Review(tabs, REVIEW_TAB, case_choice, choices, follow)    # a case found again opens on "Beoordelen"
                overview_tab.build(gr, app, language, overview_block, live, tab, cases_root, ticker, review, _served)
            with gr.Tab(first["pricelist_tab"], id=pricelist_page.TAB) as pricelist_tab:
                pricelist_setup = _pricelist_tab(gr, app, language, pricelist_tab, live, tab, cases_root, hand_tab, hand_label_read)
            with gr.Tab(first["files_tab"], id=FILES_TAB) as files_tab:
                _files_tab(gr, app, language, files_tab, live, tab, cases_root, ticker, files_words)
            with gr.Tab(first["settings_tab"], id=SETTINGS_TAB) as settings_tab:
                # its five sections (None on a public link and without a settings file), which an action on another tab can select
                sections = _settings_tab(gr, app, language, settings_tab, live, tab, accounts, ticker=ticker)

        view = [banner, doc_gallery, po_gallery, flags_table, matches_table, uncompared_table, undo_choice, state, hint, entered_line,
                replies_block]
        loaded = app.load(opened, inputs=language, outputs=[case_choice, wanted, tabs])
        refreshed_list = refresh.click(refreshed, inputs=[language, case_choice], outputs=[case_choice, hint])
        shown = case_choice.change(show, inputs=[case_choice, language, wanted], outputs=[*view, status],
                                   show_progress_on=[doc_gallery, po_gallery])
        # relabel, queue_ticked and failed_relabel take the case as the browser sent it (preprocess=False): the page library would
        # refuse, in a red box, a request that still carries a case a close has just taken out of the list (see the module docstring)
        relabelled = language.change(relabel, inputs=[language, case_choice, state],
                        outputs=[title, language, case_choice, refresh, banner, doc_gallery, po_gallery, flags_title, flags_table, decisions_title,
                                 matches_title, matches_table, uncompared_title, uncompared_table, close_button, undo_choice, undo_button,
                                 hint, entered_line, replies_block], preprocess=False, queue=False)
        closed = close_button.click(close, inputs=[case_choice, language], outputs=[status, case_choice])
        case_choice.change(after_shown, inputs=case_choice, outputs=after_line, show_progress="hidden", preprocess=False, queue=False)
        # a close that leaves the case on the screen changes no choice, so the line of an earlier close goes at the press
        close_button.click(lambda: gr.update(value="", visible=False), inputs=None, outputs=after_line, show_progress="hidden", queue=False)
        undo_button.click(do_undo, inputs=[case_choice, undo_choice, language], outputs=[status, undo_choice]).then(
            undo_shown, inputs=case_choice, outputs=undo_part, show_progress="hidden")       # the part closes with the last write
        language.change(lambda language_now: (gr.update(label=review_label(lines_now(), language_now, items_now())),
                                               gr.update(label=STRINGS[language_now]["settings_tab"])),
                        inputs=language, outputs=[review_tab, settings_tab], queue=False)
        # the strip, the fold, the count and the case list, read again with the timer, and a failed case (see the module docstring)
        every = [app.load, ticker.tick, refresh.click, language.change, review_tab.select]
        strip_read_again = gr.on(triggers=every, fn=strip_ticked, inputs=language,
                                 outputs=[strip, *([strip_action] if acting else []), fold, fold_table], show_progress="hidden", queue=False)
        ticked = gr.on(triggers=every, fn=queue_ticked, inputs=[language, case_choice, listed],
              outputs=[review_tab, case_choice, pick_row, pick, oldest, gone, listed], show_progress="hidden", preprocess=False,
              queue=False)
        case_choice.change(case_framed, inputs=[case_choice, language],
                           outputs=[pick_row, pick, oldest, gone, failed_notice, close_button, handled, decisions_title, case_part, evidence_part,
                                    next_preview, next_case],
                           show_progress="hidden", queue=False)
        language.change(failed_relabel, inputs=[language, case_choice], outputs=[failed_notice, handled], show_progress="hidden",
                        preprocess=False, queue=False)
        opened_oldest = gr.on(triggers=[oldest.click, next_case.click], fn=oldest_opened, inputs=language, outputs=case_choice,
                              show_progress="hidden")
        marked = handled.click(handled_marked, inputs=[case_choice, language], outputs=[status, case_choice], show_progress="hidden")
        # package P31, Task 7: the field that places a document left to the buyer follows the case chosen, the language and its own
        # change, and its button opens the case; each takes the case as the browser sent it (preprocess=False), as the timer does
        case_choice.change(place_cleared, inputs=None, outputs=[place_choice, place_warn, place_for, place_why],
                           show_progress="hidden", queue=False)
        case_choice.change(placing_shown, inputs=[case_choice, language], outputs=[place_part, place_choice, place_warn, po_gallery, place_for, place_why],
                           show_progress="hidden", preprocess=False, queue=False)
        place_choice.change(place_picked, inputs=[place_choice, case_choice, language], outputs=[po_gallery, place_warn],
                            show_progress="hidden", preprocess=False, queue=False)
        language.change(placing_relabelled, inputs=[language, case_choice, place_choice], outputs=[place_choice, place_warn, place_button, place_why],
                        show_progress="hidden", preprocess=False, queue=False)
        placed = place_button.click(item_placed, inputs=[place_choice, case_choice, language, place_for], outputs=[status, case_choice],
                                    show_progress="hidden")
        # a close, or a failed case noted as handled, clears the closed case's parts and changes the counts: frame_after_close hides
        # the closed case's block at once without waiting for the queue or the view, and the strip, the fold, the case list, the
        # label of each tab with a count and the next-case preview and button beside the answer follow at once alongside it
        for pressed in (closed, marked, placed):
            pressed.then(frame_after_close, inputs=[case_choice, language],
                         outputs=[pick_row, pick, oldest, gone, failed_notice, close_button, handled, decisions_title, case_part, evidence_part,
                                  next_preview, next_case, undo_part, state],
                         show_progress="hidden", queue=False)
            foot_after = pressed.then(strip_after_close, inputs=language, outputs=[strip, *([strip_action] if acting else []), fold, fold_table],
                                      show_progress="hidden", queue=False).then(cases_foot_shown, inputs=[language, strip],
                                                                                outputs=[all_open, cases_meta], show_progress="hidden",
                                                                                queue=False)
            if acting:
                foot_after.then(recheck_choices_refreshed, inputs=language, outputs=recheck_pick, show_progress="hidden", queue=False)
            pressed.then(queue_after_close, inputs=[language, case_choice, listed],
                         outputs=[review_tab, case_choice, pick_row, pick, oldest, gone, listed], show_progress="hidden", preprocess=False,
                         queue=False).then(**follow)
            if hand_label_read is not None:
                pressed.then(hand_label_read, inputs=language, outputs=hand_tab, show_progress="hidden", queue=False)
            pressed.then(next_offered, inputs=[case_choice, language], outputs=[next_preview, next_case], show_progress="hidden", queue=False)
        # the view of the case after a close, bound after the counts: the counts take a few hundredths of a second, the view may
        # render the documents again
        def shown_again(case_id: str | None, language_now: str) -> tuple:
            """The case shown again. After a close that was held (aid/review/seen.py) the state of the view gets a number of its own, so
            that the points and the preview are drawn again also when nothing of the view differs: the preview then shows what the close
            would send, and the next press sends."""
            values = list(show(case_id, language_now)[:-1])
            held, at = windows.here(), view.index(state)
            if held is not None and held.get("open") == case_id and isinstance(values[at], dict):
                held["held"] = held.get("held", 0) + 1
                values[at] = values[at] | {"held": held["held"]}
            return tuple(values)

        closed.then(shown_again, inputs=[case_choice, language], outputs=view).then(
            auto_opened, inputs=language, outputs=case_choice, show_progress="hidden", preprocess=False, queue=False).then(**follow)

        def looked_again(current: dict | None, language_now: str):
            """Back on this tab: the case shown again, with its preview open, only when the close would now send another text than the
            preview shows (aid/review/seen.py); else nothing is drawn."""
            if not current or (held := windows.here()) is None or not preview_changed(current["case_id"]):
                return tuple(gr.skip() for _ in view)
            held["open"] = current["case_id"]
            return shown_again(current["case_id"], language_now)

        review_tab.select(looked_again, inputs=[state, language], outputs=view, show_progress="hidden")     # queued, so that the rows follow
        # the lists of the case, each its table or its sentence, and the part to undo a write; the headings of the new parts
        gr.on(triggers=[state.change, language.change], fn=record_shown, inputs=[state, language],
              outputs=[record_part, flags_table, flags_empty, uncompared_table, uncompared_empty, matches_table, matches_empty, undo_part],
              show_progress="hidden", queue=False)
        language.change(review_texts, inputs=language, outputs=[documents_title, record_title, undo_title], show_progress="hidden", queue=False)
        # Layout B (round 2 of the redesign, Task 2): the case list feeds "Zaak" and follows it, after every listener whose output is
        # "Zaak" and at its change; the case title, the comparison's fold and the line of what is left follow show and the language
        # switch (one new listener of the switch, review_b_relabelled, the others chained after it); the foot of the case list
        # follows the strip. Each takes the case as the browser sent it, as the timer does, and skips the queue.
        case_list.input(case_list_picked, inputs=case_list, outputs=case_choice, show_progress="hidden", queue=False)
        case_choice.change(**follow)
        for feeding in (loaded, refreshed_list, relabelled, ticked, closed, opened_oldest, marked, placed):
            feeding.then(**follow)
        all_open.click(all_cases_opened, inputs=None, outputs=case_choice, show_progress="hidden", queue=False)
        titled = dict(fn=case_titled, inputs=[case_choice, state, language], outputs=case_title, show_progress="hidden", preprocess=False,
                      queue=False)
        counted = dict(fn=comparison_counted, inputs=[state, language], outputs=comparison, show_progress="hidden",
                       queue=False)
        left = dict(fn=left_counted, inputs=[case_choice, state, language], outputs=left_line, show_progress="hidden", preprocess=False,
                    queue=False)
        for chained in (titled, counted, left):          # not "after": that name keeps the line over a case opened by itself
            shown.then(**chained)
        # a close that leaves the case on the screen (a question that could not be sent) changes no choice, so the line of what is left is
        # read again by the close itself; after any other close the case that opens writes its own
        closed.then(**(left | {"fn": left_after_close}))
        # the title of a case on screen that left the list (a failed case noted as handled in another browser tab) says so after the
        # timer and "Lijst vernieuwen", as the case list does
        ticked.then(**titled)
        language.change(review_b_relabelled, inputs=[language, case_choice, state],
                        outputs=[cases_title, case_title, comparison, left_line,
                                 *([recheck_pick, recheck_all_btn, recheck_note, case_recheck_btn] if acting else [])],
                        show_progress="hidden", preprocess=False, queue=False)
        foot_read = strip_read_again.then(cases_foot_shown, inputs=[language, strip], outputs=[all_open, cases_meta],
                                          show_progress="hidden", queue=False)
        if acting:
            foot_read.then(recheck_choices_refreshed, inputs=language, outputs=recheck_pick, show_progress="hidden", queue=False)
        if sections is not None:      # the rail and the chip: at the load, the tab chosen, the switch, the timer and after a save
            framed = [rail_style_element, test_chip]
            gr.on(triggers=[app.load, settings_tab.select, language.change, ticker.tick], fn=sections.rail_filled, inputs=language,
                  outputs=framed, show_progress="hidden", queue=False)
            for saved in sections.saves:
                saved.then(sections.rail_filled, inputs=language, outputs=framed, show_progress="hidden", queue=False)
            gr.on(triggers=[app.load, settings_tab.select, language.change, ticker.tick], fn=sections.help_filled, inputs=language,
                  outputs=help_chip, show_progress="hidden", queue=False)
            for saved in sections.saves:
                saved.then(sections.help_filled, inputs=language, outputs=help_chip, show_progress="hidden", queue=False)
        if pricelist_setup is not None and sections is not None:     # round 2: "Instellen" of Prijslijst opens part 3 of Exact
            pricelist_setup.click(pricelist_setup_opened, outputs=[tabs, sections.tabs], show_progress="hidden", queue=False).then(
                None, js=_PRICELIST_PART3_JS, show_progress="hidden")
        if acting:              # bound once all tabs are made, as its outputs are the page's Tabs and the sections of Instellingen
            sections.read_after(strip_action.click(strip_acted, inputs=language, outputs=[tabs, sections.tabs], show_progress="hidden"))
            case_choice.change(case_recheck_shown, inputs=[case_choice, language], outputs=case_recheck_btn,
                               show_progress="hidden", queue=False)
            rechecked_case = case_recheck_btn.click(case_rechecked, inputs=[case_choice, language], outputs=[status, case_choice],
                                                    show_progress="hidden")
            rechecked_case.then(frame_after_close, inputs=[case_choice, language],
                                outputs=[pick_row, pick, oldest, gone, failed_notice, close_button, handled, decisions_title, case_part,
                                         evidence_part, next_preview, next_case, undo_part, state],
                                show_progress="hidden", queue=False)
            rechecked_case.then(strip_after_close, inputs=language, outputs=[strip, strip_action, fold, fold_table],
                                show_progress="hidden", queue=False).then(cases_foot_shown, inputs=[language, strip],
                                                                          outputs=[all_open, cases_meta], show_progress="hidden",
                                                                          queue=False).then(recheck_choices_refreshed, inputs=language,
                                                                                            outputs=recheck_pick, show_progress="hidden",
                                                                                            queue=False)
            rechecked_case.then(queue_after_close, inputs=[language, case_choice, listed],
                                outputs=[review_tab, case_choice, pick_row, pick, oldest, gone, listed], show_progress="hidden",
                                preprocess=False, queue=False).then(**follow)
            rechecked_case.then(next_offered, inputs=[case_choice, language], outputs=[next_preview, next_case],
                                show_progress="hidden", queue=False)
            rechecked_case.then(**follow)
            rechecked_all = recheck_all_btn.click(all_case_rechecked, inputs=[recheck_pick, language], outputs=[recheck_note, recheck_pick],
                                                  show_progress="hidden", preprocess=False)
            rechecked_all.then(strip_after_close, inputs=language, outputs=[strip, strip_action, fold, fold_table],
                               show_progress="hidden", queue=False).then(cases_foot_shown, inputs=[language, strip],
                                                                         outputs=[all_open, cases_meta], show_progress="hidden",
                                                                         queue=False).then(recheck_choices_refreshed, inputs=language,
                                                                                           outputs=recheck_pick, show_progress="hidden",
                                                                                           queue=False)
            rechecked_all.then(queue_after_close, inputs=[language, case_choice, listed],
                               outputs=[review_tab, case_choice, pick_row, pick, oldest, gone, listed], show_progress="hidden",
                               preprocess=False, queue=False).then(**follow)
        where_waited(app)                    # each listener names the parts that show a press at work (aid/review/progress.py)
    return app


# --- the tab "In Exact invoeren" ---

def _copy_data(buttons: dict[str, list[tuple[str, str, str]]], strings: dict[str, str]) -> str:
    """What the tab "In Exact invoeren" gives the page's script (PAGE_JS of aid/review/look.py) for the copy buttons behind its rows:
    a hidden element with the buttons of each row as JSON in data-rows (hand_list.copy_buttons: by the value of the row's tick box,
    each button as the text to copy, its words and its name for a screen reader), the two lines of a press in data-copied and
    data-failed and the word the pressed button shows for a moment in data-done and data-not-done, and after it the line that says
    what a press did, a polite live region that the script fills. Every text stands escaped inside its attribute, so that a code or
    a number taken from a document is data to the browser and never markup."""
    held = {"rows": json.dumps(buttons, ensure_ascii=False), "copied": strings["hand_copied"], "failed": strings["hand_copy_failed"],
            "done": strings["hand_copy_done"], "not-done": strings["hand_copy_not_done"]}
    attributes = " ".join(f'data-{name}="{escape(text, quote=True)}"' for name, text in held.items())
    return f'<div id="hand-copy-data" hidden {attributes}></div><p id="hand-copy-said" role="status" aria-live="polite"></p>'


# Round 2 of the redesign (plan of 4 December 2026, Task 5): the open changes of "In Exact invoeren" as one table, drawn as HTML
# (_hand_table, by hand_table_drawn of _hand_tab); each drawing carries a number of its own (data-read), by which the page's script
# knows that the list was read again. Above the table's head stands the tick-all with its line "{n} van {m} aangevinkt", which the
# page's script fills from the table's words (data-ticked, data-all), so that it needs no handler of its own.
_HAND_READS = itertools.count(1)
# What "Alles selecteren" and "Selectie wissen" of the tab "In Exact invoeren" run in the browser: the tick box above the table set
# (__TICKED__ is true or false) and its change announced, which the page's script takes as a click on that box. Without a table
# there is no box, and the press does nothing.
_TICK_EVERY_ROW = ("() => { const box = document.getElementById('hand-tick-all-box'); if (box) { box.indeterminate = false; "
                   "box.checked = __TICKED__; box.dispatchEvent(new Event('change', {bubbles: true})); } return []; }")
_CLEAR_EVERY_ROW = "() => { window.iaHandClear?.(); return []; }"   # "Selectie wissen": hidden rows and blocks too
_SET_THE_TICKS = "(turn) => [window.iaHandTicked || []]"            # the hidden group gets the whole list of ticked values at once
_HAND_TICK_ALL = ('<div class="ia-hand-tools"><label class="ia-tick-all"><input type="checkbox" id="hand-tick-all-box">'
                  '<span id="hand-ticked-count" aria-hidden="true"></span></label></div>')


def _hand_table(rows: list[dict], ticked: list[str], strings: dict[str, str]) -> str:
    """The table of the open changes of "In Exact invoeren" (round 2, Task 5), as hand_list.table_rows gives its rows, in the language
    of `strings`: a head (tick, Inkooporder, Leverancier, Regel, Artikel, Veld, Oud, the arrow, Nieuw) and a row per change that
    carries the value of its tick box in today's group (data-value), with a tick box of its own named as that box is (its label in
    the group) and ticked while its value is among `ticked`; the order number, the item code and the new value are copy buttons, each
    the value itself with a small copy icon and today's name for a screen reader (hand_copy:<part>), where a copy button of today is
    offered; a row's note is one muted line under it. Every text from a document or a file is escaped. "" for no row."""
    if not rows:
        return ""
    from aid.review.rows import ICONS

    def copy(part: str, text: str | None, copies: dict[str, str]) -> str:
        """The value as its copy button, where the row offers that part to copy; else the value as text."""
        if text is None or part not in copies:
            return escape(text or "")
        name = strings[f"hand_copy:{part}"].format(text=copies[part])
        return (f'<button type="button" class="ia-copy" data-copy="{escape(copies[part], quote=True)}" aria-label="{escape(name, quote=True)}">'
                f'<span>{escape(text)}</span>{ICONS["copy"]}</button>')

    heads = [("ia-hand-tick", f'<span class="ia-sr">{escape(strings["other_column:tick"])}</span>'),
             *[("", escape(strings[f"other_column:{column}"])) for column in ("order", "supplier")],
             ("ia-r", escape(strings["other_column:line"])), ("", escape(strings["other_column:item"])),
             ("", escape(strings["other_column:field"])), ("ia-r", escape(strings["other_column:old"])), ("ia-hand-arrow", ""),
             ("", escape(strings["other_column:new"]))]
    body = []
    for row in rows:
        value = escape(row["value"], quote=True)
        on = row["value"] in ticked
        order = (copy("order", row["order"], row["copies"]) if row["order"] is not None
                 else f'<span class="ia-muted">{escape(strings["other_article"])}</span>')
        field = (f'<span class="ia-hand-back">{escape(strings["other_back"])}</span> ' if row["back"] else "") + escape(row["field"])
        if "description" in row["copies"]:       # a new line: its description, to copy, after the name of the field
            field += ": " + copy("description", row["copies"]["description"], row["copies"])
        new = copy("value", row["new"], row["copies"]) + (f' <span class="ia-muted">{escape(strings["hand_tryout"])}</span>' if row["tryout"] else "")
        cells = [f'<td class="ia-hand-tick"><input type="checkbox" class="ia-hand-tick" data-value="{value}" '
                 f'aria-label="{escape(row["label"], quote=True)}"{" checked" if on else ""}></td>',
                 f"<td>{order}</td>", f'<td>{escape(row["supplier"])}</td>', f'<td class="ia-r">{escape(row["line"])}</td>',
                 f'<td>{copy("article", row["item"], row["copies"])}</td>', f"<td>{field}</td>",
                 f'<td class="ia-r ia-old">{escape(row["old"])}</td>', '<td class="ia-hand-arrow"><span aria-hidden="true">→</span></td>',
                 f"<td>{new}</td>"]
        body.append(f'<tr class="ia-hand-row{" ia-ticked" if on else ""}" data-value="{value}">{"".join(cells)}</tr>')
        if row["note"]:
            body.append(f'<tr class="ia-hand-note" data-for="{value}"><td></td><td colspan="8">{ICONS["attention"]}'
                        f'<span>{escape(row["note"])}</span></td></tr>')
    head = "".join(f'<th class="{kind}">{text}</th>' if kind else f"<th>{text}</th>" for kind, text in heads)
    words = (f'data-read="{next(_HAND_READS)}" data-ticked="{escape(strings["other_ticked"], quote=True)}" '
             f'data-all="{escape(strings["other_tick_all"], quote=True)}"')
    return (f'<div class="ia-hand-frame" {words}>{_HAND_TICK_ALL}<div class="ia-hand-scroll"><table class="ia-hand-table"><thead>'
            f'<tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div></div>')


def _css_string(text: str) -> str:
    """A text as a string of the style rules: in double quotes, a quote and a backslash in it escaped, so that it cannot end the
    string it stands in."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def pricelist_setup_opened() -> tuple:
    """"Instellen" beside the notice of "Prijslijst" that the columns of the export of articles are not set (round 2, Task 5): the tab
    Instellingen, on its section Koppeling met Exact; the browser then opens part 3's view by its own button (_PRICELIST_PART3_JS),
    so that round 1's handler of that button runs as on a click."""
    gr = import_gradio()
    return gr.update(selected=SETTINGS_TAB), gr.update(selected="exact")


# After "Instellen" of "Prijslijst": once the section Koppeling met Exact shows, open part 3 (the export of the articles) as the
# buyer would. Is its view open already, the focus goes to its way back, as opening it does; is another part's view open, its own
# way back is pressed, once, and then part 3's button in the overview, whose handler of round 1 opens the view and puts the focus
# on its way back. It waits at most five seconds.
_PRICELIST_PART3_JS = """() => { let tries = 0; let backed = false; const go = () => {
  const shown = (found) => Boolean(found) && found.offsetParent !== null;
  const back = document.querySelector('#exact-back-articles');
  if (shown(back)) { back.focus({ preventScroll: true }); return; }
  const other = [...document.querySelectorAll('[id^="exact-back-"]')].find(shown);
  if (other && !backed) { backed = true; other.click(); }
  const press = document.querySelector('#exact-part-articles button.ia-exact-open');
  if (!other && shown(press)) { press.click(); return; }
  if (tries++ < 100) setTimeout(go, 50);
}; setTimeout(go, 50); }"""


def _helping_now(live) -> bool:
    """Whether the switch hand_helpers is on as the settings are now, for the words the tab is built with; off when they cannot be read."""
    try:
        return bool(live.now().settings.hand_helpers)
    except Exception:
        return False


def _session(request) -> str:
    """The key of a browser session for what the tab "In Exact invoeren" keeps of its last press: the page library's session hash, "" for a
    call without a request (a test's)."""
    return getattr(request, "session_hash", "") or ""


def _hand_tab(gr, app, language, hand_tab, live: _Live, tab: _Tab, cases_root: Path, ticker) -> Callable[[str], dict] | None:
    """The content of the tab "In Exact invoeren" and its events, inside the tab (see the module docstring): the intro with the lines
    under it and "Lijst vernieuwen", the line of the changes that came in since the list was read (hand-new, hidden until the timer
    finds one), the two buttons for the ticked rows with the note that answers every press of the list right under them (hand-actions,
    which the page's style keeps at the top of the window while the list scrolls; in the same column, so that it stays in view as
    well, the element of the copy buttons that the page's script draws behind each row, with the line of what a press copied:
    hand-copy, _copy_data, which copies_opened reads with the list), one group of tick boxes with every open change, one
    under the other, the two buttons again, small, the dropdown of the blocks with its button, the dropdown of the price lists with its
    button (shown while a price list has article prices to enter), the section of the confirmations to attach in Exact, and last the
    section of the handled changes (its text, the dropdown "Afgehandelde wijziging" with its two buttons, a note). hand_tab is the tab
    itself, whose label counts the open changes and whose selection reads the list again; ticker is the page's gr.Timer, whose tick
    gives the label and the line of new changes (hand_label_ticked) and never reads the rows again. The list is read from
    <cases_root>/prepared (aid/execution/by_hand.py) and shown as aid/review/hand_list.py makes it; the rows of each block, and of
    each price list, as the last read showed them are kept in two gr.States, for the block's and the price list's button. A mark
    carries the time of the clock of the page's Deps. On a public share link and without a settings file the tab says only that it
    is not available, as the settings tab does, and offers nothing, nor is anything of it on the timer. Returns the read of the tab's
    label alone (hand_label_read), which a close on the tab "Beoordelen" and a carry-out of the tab "Prijslijst" bind after their
    press, so that the label follows at once; None on a public share link and without a settings file. With a route into Exact (the
    route of tab, which build_app was given) the row of buttons above the list begins with the button that puts the ticked changes
    into Exact (changes_written; see "The button into Exact" in the module docstring); without one, nothing of it is made or bound.
    Round 2 of the redesign (plan of 4 December 2026, Task 5): the group of tick boxes stays in the page, hidden, as the carrier of
    every handler above; the rows show as one table under it (hand-table, hand_table_drawn after every listener whose output is the
    group), whose ticks the page's script writes into the group (PAGE_JS of aid/review/look.py); the two choose-and-confirm pairs
    stand on one line, and the confirmations and the handled changes side by side, the handled changes as one list to pick from
    (hand-done-list: hand_done_picked sets the dropdown, which stays as the hidden carrier of its two buttons, and
    hand_done_followed follows the dropdown after every listener that fills it)."""
    first = STRINGS["nl"]
    if tab.share or tab.file is None:
        key = "settings_share" if tab.share else "settings_no_file"
        notice = gr.Markdown(first[key])
        language.change(lambda language_now: (STRINGS[language_now][key], gr.update(label=STRINGS[language_now]["hand_tab"])),
                        inputs=language, outputs=[notice, hand_tab])
        return None
    prepared = Path(cases_root) / FOLDER
    last_pressed: dict[str, tuple] = {}              # by browser session: (time, change entry ids, step entry ids) its last press wrote
    route = tab.route                                # the route into Exact of the button; None: no button, the tab as it was
    writing = threading.Lock()                       # one row of the button at a time, from its check to its mark

    def helping(deps_now: Deps | None = None) -> bool:
        """Whether the switch hand_helpers is on, as the settings are now (one block per order, see aid/review/order_blocks.py)."""
        return bool((deps_now or live.now()).settings.hand_helpers)

    def shown(language_now: str, note: str = "", ticked: list[str] | None = None, chosen: str | None = None) -> tuple:
        """The tab as the list is now: its label with the number of open changes, the intro with the lines under it, the tick boxes
        with the rows ticked that are still listed, the dropdown of the blocks with the block chosen while it is listed, the note,
        and the rows of each block as this read shows them, for the block's button."""
        strings = STRINGS[language_now]
        found, passed = changes(prepared)
        open_ = [change for change in found if change.state == "open"]
        deps_now = live.now()
        doubted = exact_route.doubts(prepared, found) if route is not None else None      # the rows the button keeps off
        listed = hand_list.blocks(open_, deps_now.store, cases_root, language_now, doubted, hand_list.last_prices(found),
                                  hand_missed.changed_today(found, deps_now.clock()))
        rows, offered = hand_list.tick_rows(listed), hand_list.block_choices(listed)
        steps = order_blocks.confirmation_state(prepared, deps_now.clock()) if helping(deps_now) else None
        if steps is not None:                    # the switch hand_helpers: the open steps are rows of the group and count in the label
            rows = [*rows, *order_blocks.step_choices(steps, cases_root, language_now)]
        count = len(open_) + (order_blocks.steps_in(steps) if steps is not None else 0)          # as the timer's read counts (counted)
        label = strings["hand_tab_count"].format(n=count) if count else strings["hand_tab"]
        kept = [value for value in ticked or [] if value in {value for _, value in rows}]
        chosen = chosen if chosen in {block_id for _, block_id in offered} else None
        waiting = 0 if listed else len(exact_work.confirmations_waiting(prepared, deps_now.clock()))     # with no change open: the confirmations
        above = hand_list.intro(listed, passed, language_now, deps_now.settings.test_mode, routed=route is not None,
                                to_attach=waiting, helpers=helping(deps_now))  # with the test mode's line
        return (gr.update(label=label), above, gr.update(choices=rows, value=kept),
                gr.update(choices=offered, value=chosen, label=strings["hand_block"]), note,
                {block_id: [value for _, value in block_rows] for block_id, _, block_rows in listed})

    def marked(values: list[str], what: str, language_now: str, request: gr.Request = None) -> tuple:
        """Mark the change of each row's value, by its entry ids, and tick each step, all with one read and one write of each file of
        marks, and show the list again with the note: how many changes were marked and steps ticked, then a sentence for each row that
        was not noted and why (hand_missed): the value was replaced meanwhile, another window or a print handled it, or nothing asks it
        any more."""
        now = live.now().clock()
        strings = STRINGS[language_now]
        of_changes = [value for value in values if not attach_marks.parse(value.partition("+")[0])]
        written, before = mark_many(prepared, [hand_list.ids_of(value) for value in of_changes], what, now)
        done = sum(1 for ids in written if ids)
        missed = hand_missed.missed_changes([value for value, ids in zip(of_changes, written) if not ids], before, what, language_now)
        ticked_steps, step_missed, step_ids = tick_steps([value for value in values if value not in of_changes], what, language_now, now)
        remember(request, now, [entry_id for ids in written for entry_id in ids], step_ids)
        notes = ([strings[f"hand_{what}_one" if done == 1 else f"hand_{what}_many"].format(n=done)] if done else [])
        notes += [strings["blk_steps_done_one" if ticked_steps == 1 else "blk_steps_done_many"].format(n=ticked_steps)] if ticked_steps else []
        notes += [strings["blk_steps_not_dropped"]] if what == "dropped" and len(of_changes) < len(values) else []
        said = [" ".join(notes)] if notes else []
        said += missed + step_missed
        return shown(language_now, "\n\n".join(said) if said else strings["hand_nothing_noted"])

    def tick_steps(values: list[str], what: str, language_now: str, now: datetime) -> tuple[int, list[str], list[str]]:
        """Tick the steps of these row values that are open now: (how many of the rows got a tick, a sentence for each row that did
        not, the entry ids ticked). "Niet invoeren" ticks no step."""
        if not values or what != "entered":
            return 0, [], []
        parsed = [[step for part in hand_list.ids_of(value) if (step := attach_marks.parse(part)) is not None] for value in values]
        state = order_blocks.confirmation_state(prepared, now)
        ticked, open_now = attach_marks.done(prepared), hand_missed.open_steps(state)
        wanted = [entry_id for steps in parsed for kind, entry_id in steps if attach_marks.value(kind, entry_id) in open_now]
        wrote = set(attach_marks.tick(prepared, wanted, now)) if wanted else set()
        missed = [(steps[0][0], [entry_id for _, entry_id in steps]) for steps in parsed if not any(entry_id in wrote for _, entry_id in steps)]
        sentences = hand_missed.missed_steps(missed, state, ticked, prepared_rows(prepared, ("attach_document", "set_status")),
                                             language_now) if missed else []
        return len(values) - len(missed), sentences, sorted(wrote)

    def remember(request: gr.Request, now: datetime, change_ids: list[str], step_ids: list[str]) -> None:
        """Keep what this press wrote, for "Laatste keer terugnemen"; a press that wrote nothing leaves the memory as it is."""
        if change_ids or step_ids:
            last_pressed[_session(request)] = (now.isoformat(), change_ids, step_ids)

    def failed(error: Exception, language_now: str) -> str:
        """The note of an error on this tab: for a list that cannot be understood (its first line lost the writer's columns:
        by_hand.ListUnread) a sentence of its own, which says that the file was changed outside the assistant and whom to tell;
        for any other error the page's note with the class of the error."""
        strings = STRINGS[language_now]
        return strings["hand_list_changed"] if isinstance(error, ListUnread) else strings["settings_failed"].format(code=type(error).__name__)

    def unread(error: Exception, language_now: str) -> tuple:
        """A list that cannot be read (a file of it cannot be opened at all, or any other error): the rows as they were, the label
        "In Exact invoeren (?)", and the note of the error (failed)."""
        strings = STRINGS[language_now]
        return (gr.update(label=strings["hand_tab_unread"]), gr.update(), gr.update(), gr.update(), failed(error, language_now), gr.update())

    def list_opened(language_now: str) -> tuple:
        """The page loaded, the tab selected, or "Lijst vernieuwen" pressed: the list read again."""
        try:
            return shown(language_now)
        except Exception as error:
            return unread(error, language_now)

    def changes_entered(ticked: list[str] | None, language_now: str, request: gr.Request = None) -> tuple:
        """"In Exact invoeren", above the rows: the ticked changes marked as entered in Exact; with nothing
        ticked nothing is written."""
        try:
            return marked(ticked, "entered", language_now, request) if ticked else shown(language_now, STRINGS[language_now]["hand_tick_first"])
        except Exception as error:
            return unread(error, language_now)

    def changes_dropped(ticked: list[str] | None, language_now: str, request: gr.Request = None) -> tuple:
        """"Niet invoeren", above the rows: the ticked changes marked as dropped, so that the aid no longer
        asks for them; with nothing ticked nothing is written."""
        try:
            return marked(ticked, "dropped", language_now, request) if ticked else shown(language_now, STRINGS[language_now]["hand_tick_first"])
        except Exception as error:
            return unread(error, language_now)

    def block_entered(chosen: str | None, seen: dict[str, list[str]] | None, language_now: str, request: gr.Request = None) -> tuple:
        """"Groep invoeren": the changes of the chosen block as the page showed them when the list was last read
        (seen) marked as entered, each only while it is open, so that a change prepared after that read stays on the list; with no
        block chosen nothing is written."""
        try:
            if not chosen:
                return shown(language_now, STRINGS[language_now]["hand_choose_first"])
            return marked((seen or {}).get(chosen, []), "entered", language_now, request)
        except Exception as error:
            return unread(error, language_now)

    def pricelists_opened(language_now: str, chosen: str | None) -> tuple:
        """The page loaded, the tab selected, "Lijst vernieuwen" pressed, the language switched, or a button of the tab pressed: the
        price lists whose article prices are still to enter (hand_list.price_lists), as (their row, shown while there is one; the
        dropdown, with the list chosen kept while it is offered; the button in the language; the rows of each list as this read
        shows them, for the button). A list that cannot be read leaves the row as it was."""
        strings = STRINGS[language_now]
        try:
            lists = hand_list.price_lists([change for change in changes(prepared)[0] if change.state == "open"], cases_root, language_now)
        except Exception:
            return gr.update(), gr.update(label=strings["hand_pricelist"]), gr.update(value=strings["hand_pricelist_entered"]), gr.update()
        chosen = chosen if chosen in {case_id for _, case_id, _ in lists} else None
        return (gr.update(visible=bool(lists)),
                gr.update(choices=[(label, case_id) for label, case_id, _ in lists], value=chosen, label=strings["hand_pricelist"]),
                gr.update(value=strings["hand_pricelist_entered"]), {case_id: values for _, case_id, values in lists})

    def pricelist_entered(chosen: str | None, lists: dict[str, list[str]] | None, language_now: str, request: gr.Request = None) -> tuple:
        """"Prijslijst invoeren": the article prices of the price list chosen, as the page showed
        them when its price lists were last read (lists), marked as entered, each only while it is open; with no list chosen nothing
        is written."""
        try:
            if not chosen:
                return shown(language_now, STRINGS[language_now]["hand_choose_first"])
            return marked((lists or {}).get(chosen, []), "entered", language_now, request)
        except Exception as error:
            return unread(error, language_now)

    def pricelist_not_entered(chosen: str | None, lists: dict[str, list[str]] | None, language_now: str, request: gr.Request = None) -> tuple:
        """"Prijslijst niet invoeren": the open article prices of the price list chosen, as the page showed them when its price lists
        were last read, taken off the list (marked as dropped, as "Niet invoeren" does for ticked rows), each only while it is open;
        with no list chosen nothing is written. A dropped row is never asked again for the same value."""
        try:
            if not chosen:
                return shown(language_now, STRINGS[language_now]["hand_choose_first"])
            now = live.now().clock()
            values = (lists or {}).get(chosen, [])
            written, before = mark_many(prepared, [hand_list.ids_of(value) for value in values], "dropped", now)
            remember(request, now, [entry_id for ids in written for entry_id in ids], [])
            done = sum(1 for ids in written if ids)
            strings = STRINGS[language_now]
            said = [strings["pricelist_dropped_note"].format(n=done)] if done else []
            said += hand_missed.missed_changes([value for value, ids in zip(values, written) if not ids], before, "dropped", language_now)
            return shown(language_now, "\n\n".join(said) if said else strings["hand_nothing_noted"])
        except Exception as error:
            return unread(error, language_now)

    def prices_downloadable(chosen: str | None, lists: dict[str, list[str]] | None, language_now: str) -> tuple:
        """The price list chosen written as the sheet to type from (list_files.prices_file) and offered by "Prijzen downloaden (csv
        voor Excel)", with the folder it stands in; nothing is shown for no list or when it cannot be written. Nothing goes to Exact."""
        strings = STRINGS[language_now]
        try:
            if not chosen and len(lists or {}) == 1:             # one list only: the sheet is of that list
                chosen = next(iter(lists))
            if not chosen or not (lists or {}).get(chosen):
                return gr.update(value=None, visible=False), gr.update(value="", visible=False)
            path, _ = list_files.prices_file(cases_root, chosen, lists[chosen], live.now().clock(), language_now)
            return (gr.update(value=_served(path), label=strings["pricelist_download"], visible=True),
                    gr.update(value=strings["pricelist_download_note"].format(folder=_literal(str(path.parent))), visible=True))
        except Exception:                            # a help only: no button then
            return gr.update(value=None, visible=False), gr.update(value="", visible=False)

    def copies_opened(language_now: str):
        """The page loaded, the tab selected, "Lijst vernieuwen" pressed, the language switched, or a button of the tab pressed: what
        each open row offers the buyer to copy into Exact (hand_list.copy_buttons), as the element the page's script reads
        (_copy_data). A list that cannot be read leaves the buttons as they were, as it leaves the rows."""
        try:
            if helping():                        # the blocks carry their own copy buttons: only the words of a press are given
                return _copy_data({}, STRINGS[language_now])
            open_ = [change for change in changes(prepared)[0] if change.state == "open"]
            return _copy_data(hand_list.copy_buttons(open_, cases_root, language_now), STRINGS[language_now])
        except Exception:
            return gr.update()

    def tick_buttons(ticked: list[str] | None, language_now: str) -> tuple[dict, dict]:
        """The two buttons that act on ticked rows: inactive until at least one row is ticked, with the ticked count once one is."""
        strings = STRINGS[language_now]
        count = len(ticked or [])
        words = "hand_entered_helpers" if helping() else "hand_entered"          # the switch hand_helpers: "Klaar in Exact"
        if not count:
            return (gr.update(value=strings[words], interactive=False),
                    gr.update(value=strings["hand_dropped"], interactive=False))
        return (gr.update(value=strings[f"{words}_count"].format(n=count), interactive=True),
                gr.update(value=strings["hand_dropped_count"].format(n=count), interactive=True))

    def words_opened(ticked: list[str] | None, language_now: str) -> dict:
        """The list read again: the button of the ticked rows in the words of the switch hand_helpers, which the settings tab may have
        turned since the page was built."""
        return tick_buttons(ticked, language_now)[0]

    def hand_relabel(language_now: str, ticked: list[str] | None, chosen: str | None) -> tuple:
        """The page's language switched: the tab in that language, with the rows ticked and the block chosen kept while they are
        listed, the two ticked-row buttons carrying their count and active state, and the note cleared."""
        strings = STRINGS[language_now]
        try:
            listed = shown(language_now, "", ticked, chosen)
            kept = listed[2]["value"]
        except Exception as error:
            listed = unread(error, language_now)
            kept = list(ticked or [])
        entered_now, dropped_now = tick_buttons(kept, language_now)
        return (*listed, gr.update(value=strings["refresh"]), entered_now, dropped_now,
                gr.update(value=strings["hand_block_entered"]),
                gr.update(value=strings["hand_tick_all"]), gr.update(value=strings["hand_tick_none"]),
                *((gr.update(value=strings["hand_exact"]),) if route is not None else ()))

    def done_all(found: list[Change], deps: Deps, now: datetime, language_now: str) -> list[tuple[str, str]]:
        """The handled rows (hand_list.done_rows); with the switch hand_helpers the steps that were ticked among them, the newest first."""
        if not helping(deps):
            return hand_list.done_rows(found, now, language_now, store=deps.store, cases_root=cases_root)
        return order_blocks.done_rows(found, order_blocks.confirmation_state(prepared, now), now, language_now, deps.store, cases_root)

    def sections(language_now: str, note: str = "", chosen: str | None = None) -> tuple:
        """The two sections under the list as the files are now: the handled changes (their text, the dropdown with the change chosen
        while it is listed, the two buttons in the language, the note) and the confirmations to attach in Exact."""
        strings = STRINGS[language_now]
        deps = live.now()
        now = deps.clock()
        found = changes(prepared)[0]
        rows = done_all(found, deps, now, language_now)
        chosen = chosen if chosen in {value for _, value in rows} else None
        return (hand_list.done_text(rows, language_now, hand_list.unchecked_count(found, now)), gr.update(choices=rows, value=chosen, label=strings["hand_done_choice"]),
                gr.update(value=strings["hand_reopen"]), gr.update(value=strings["hand_put_back"]), note,
                hand_list.confirmations_text(hand_list.confirmations(prepared, now), cases_root, language_now))

    def sections_unread(error: Exception, language_now: str) -> tuple:
        """Sections that cannot be read: the controls as they were, and the note of the error (failed)."""
        return gr.update(), gr.update(), gr.update(), gr.update(), failed(error, language_now), gr.update()

    def done_opened(language_now: str, chosen: str | None) -> tuple:
        """The page loaded, the tab selected, "Lijst vernieuwen" pressed, the language switched, or a button of the list pressed:
        the two sections under the list read again, the change chosen kept while it is listed."""
        try:
            return sections(language_now, "", chosen)
        except Exception as error:
            return sections_unread(error, language_now)

    def pressed(chosen: str | None, language_now: str, act: Callable[[Change, str], str],
                act_steps: Callable[[list[str], str], str] | None = None) -> tuple:
        """A button of the handled changes: act on the change of the value chosen (the change that holds its first entry id now) and
        show the list and the sections again with its note; with nothing chosen nothing is written. A list that cannot be read is
        shown as list_opened shows it; an error of the press itself (a writer that cannot prepare the put-back) is named in the note
        by its class, as the settings tab names one."""
        strings = STRINGS[language_now]
        ids = hand_list.ids_of(chosen or "")
        stepped = [step[1] for part in ids if (step := attach_marks.parse(part)) is not None]
        try:
            change = next((change for change in changes(prepared)[0] if ids[0] in change.ids), None) if ids and not stepped else None
        except Exception as error:
            return (*unread(error, language_now), *sections_unread(error, language_now))
        try:
            if stepped and act_steps is not None:                    # a handled confirmation: its steps, not a change
                note = act_steps(stepped, language_now)
            else:
                note = act(change, language_now) if change is not None else strings["hand_done_choose_first"]   # nothing chosen, or gone
        except Exception as error:
            note = failed(error, language_now)
        try:
            return (*shown(language_now), *sections(language_now, note, chosen))
        except Exception as error:
            return (*unread(error, language_now), *sections_unread(error, language_now))

    def taken_back(change: Change, language_now: str) -> str:
        """"Weer op de lijst zetten": a change the buyer ticked or dropped themselves put on the list again; not a change the aid saw,
        nor one the aid put into Exact through a route (the mark "entered" by "exact"), for which the note points to "Terugdraaien in
        Exact", or, for a put-back marked so, which Oude waarde op de lijst zetten cannot put back, says that the aid cannot put it back and
        the buyer puts the old value back in Exact. The button no longer makes the mark of a put-back, since it never writes one, so
        that a put-back marked so comes only from an older log or a mark made by hand: the refusal stays as a guard. A change that
        stays off the list says why: it was put back (its put-back would cancel it: the buyer asked for the value from before), or
        another change of its line or article came in after it."""
        strings = STRINGS[language_now]
        if change.state == "seen":
            return strings["hand_reopen_seen"]
        if change.state == "entered" and change.marked_by == WRITTEN:       # the aid put it into Exact through a route: Terugdraaien
            return strings["hand_put_back_cannot" if change.puts_back is not None else "hand_reopen_written"]   # in Exact puts it back
        if change.state not in ("entered", "dropped"):
            return strings["hand_reopened"] if change.state == "open" else strings["hand_reopen_not"]
        state = reopen(prepared, change.ids, live.now().clock())
        if state == "open":
            return strings["hand_reopened"]
        return strings["hand_reopen_put_back"] if state == "undone" else strings["hand_reopen_not"]

    def change_reopened(chosen: str | None, language_now: str) -> tuple:
        """"Weer op de lijst zetten" on the handled change chosen (see taken_back)."""
        return pressed(chosen, language_now, taken_back, steps_taken_back)

    def steps_taken_back(entry_ids: list[str], language_now: str) -> str:
        """"Weer op de lijst zetten" on a handled confirmation: the ticks of its steps taken back (attach_marks.reopen)."""
        attach_marks.reopen(prepared, entry_ids, live.now().clock())
        return STRINGS[language_now]["hand_reopened"]

    def change_put_back(chosen: str | None, language_now: str) -> tuple:
        """"Oude waarde op de lijst zetten" on the handled change chosen: the old value prepared as a change to enter (hand_list.take_back)."""
        deps = live.now()
        return pressed(chosen, language_now, lambda change, language_then: hand_list.take_back(deps, change, deps.clock(), language_then),
                       lambda entry_ids, language_then: STRINGS[language_then]["blk_step_not_put_back"])

    def changes_written(ticked: list[str] | None, language_now: str) -> tuple:
        """"Aangevinkte regels in Exact zetten", on a page with a route into Exact (see "The button into Exact" in the module
        docstring): the ticked changes put into Exact through the route, one row at a time (written), and the list shown again with the
        note of what became of them; the ticked rows still listed stay ticked, but for the rows the press left in doubt. With nothing
        ticked nothing is sent. When the list cannot be read after the press, the note still says what the press did, before the note
        of the error, which it does not say twice when the press itself stopped on it."""
        strings = STRINGS[language_now]
        if not ticked:
            try:
                return shown(language_now, strings["hand_tick_first"])
            except Exception as error:
                return unread(error, language_now)
        try:
            note, kept = written(list(ticked), language_now)
        except Exception as error:               # unforeseen outside a row: the note of the error, as the tab's other presses give it
            return unread(error, language_now)
        try:
            return shown(language_now, note, kept)
        except Exception as error:               # the note of the error once: the press may have stopped on the same error
            said = failed(error, language_now)
            return (gr.update(label=strings["hand_tab_unread"]), gr.update(), gr.update(), gr.update(),
                    note if note.endswith(said) else f"{note} {said}", gr.update())

    def written(values: list[str], language_now: str) -> tuple[str, list[str]]:
        """Each ticked row in turn through write_one, under the page's lock of the button, and (the note of the press, the rows to keep
        ticked): how many were put into Exact, are in Exact but not ticked off, are in Exact while a newer change replaced theirs, were
        not put in, are not sure, were handed over and were passed over, each count of one in the singular, and last, when the press
        sent nothing more from some row on, why (the rows after it count as not put in). An error nobody foresaw at one row does not
        take the place of that note: the row counts as not sure once its attempt was logged, else as not put in, and the press stops
        with a sentence of its own (hand_exact_stop:error). The rows the press left in doubt (not sure, handed over, or passed over
        because an earlier press left them in doubt) are not kept ticked, so that "In Exact invoeren" beside the
        button cannot tick them off before the buyer looked in Exact; every other row stays ticked: passed over, not put in, or in
        Exact but not ticked off."""
        strings = STRINGS[language_now]
        counts: Counter = Counter()
        doubted: set[str] = set()                # the rows the press leaves in doubt: their ticks go
        stop = None
        for number, value in enumerate(values):
            attempted: list[bool] = []           # write_one notes here that the row's attempt is in the route's log
            with writing:
                try:
                    what, stop = write_one(hand_list.ids_of(value), language_now, attempted)
                except Exception:                # unforeseen: what the press did so far stays in the note
                    what, stop = ("unsure" if attempted else "not_made"), strings["hand_exact_stop:error"]
            if what is not None:
                counts["passed" if what == "doubted" else what] += 1
                if what in ("unsure", "handed_over", "doubted"):
                    doubted.add(value)
            if stop is not None:
                counts["not_made"] += len(values) - number - (what is not None)
                break
        parts = [strings[f"hand_exact_{what}_one"] if counts[what] == 1 else strings[f"hand_exact_{what}_many"].format(n=counts[what])
                 for what in ("written", "unmarked", "replaced", "not_made", "unsure", "handed_over", "passed") if counts[what]]
        return " ".join([*parts, *([stop] if stop is not None else [])]), [value for value in values if value not in doubted]

    def write_one(ids: list[str], language_now: str, attempted: list[bool]) -> tuple[str | None, str | None]:
        """One ticked row of the button: (what became of it, None), or (None, the sentence why the press sends nothing more); a row
        passed over because an earlier press left it in doubt is "doubted", which the note counts as passed over. First the
        settings file is read as it is now (live.look: the settings and whether they could be read, from one look, as a close's sending
        reads them), and nothing is sent unless it could be read, the test mode is on, the route's target is "test" and the route is
        available (write_stop). The change that holds the row's first entry id now is written only when it is open with the same
        entry ids, of a kind of the list, with one value (hand_list.one_value) in the normal form of the aid's own writers
        (exact_route.sendable), not of a try-out document as the list read it nor as its cases' documents read at this moment
        (tried), and not kept off (exact_route.doubt_of: a write in doubt, a verified write not ticked off, or a put-back, judged by
        the rows of the change as prepared_changes.csv reads at the press, which the button never writes); else it is passed over.
        Then the gate is judged again, last (write_gate: available() first, then one more look and the settings file read itself,
        then the target), so that a gate that closed during the row's own reads, or while available() ran, stops it; all of these
        checks come before the attempt is logged, and nothing reads a file between the last one and the attempt. The attempt is
        appended to the route's log before the call, and nothing is sent when that fails ("attempted" is noted once it is in the
        log); the route is given a copy of the change (write_through); the outcome is appended after the
        call, both lines naming the target the last check judged. A row whose outcome line cannot be appended counts as not sure,
        whatever the route answered, since its attempt stands in the log for a write in doubt, and only a verified write whose outcome
        is in the log is marked "entered" by "exact". A mark that writes nothing says "replaced" when a newer change of the change's
        line or article stands open on the list (it replaced the change during the call), else "unmarked", as a mark that cannot
        write (the file of the marks is held) does."""
        strings = STRINGS[language_now]
        deps_now, unread_now = live.look()
        cause = write_stop(deps_now, unread_now)
        if cause is not None:
            return None, strings[f"hand_exact_stop:{cause}"]
        try:
            found = changes(prepared)[0]
            rules = exact_route.rules_of(prepared)        # the rows as they read now: a change that holds an undo row is a put-back
        except Exception as error:               # a list that cannot be read: nothing more is sent
            return None, failed(error, language_now)
        change = next((one for one in found if ids and ids[0] in one.ids), None)
        if (change is None or change.state != "open" or change.ids != ids or change.kind not in KINDS or change.tryout
                or not hand_list.one_value(change) or not exact_route.sendable(change) or tried(change)):
            return "passed", None
        try:
            held = exact_route.doubt_of(prepared, change, found=found, rules=rules)
        except OSError:
            return None, strings["hand_exact_stop:log"]
        if held is not None:                     # in doubt ("doubted": passed over, its tick goes), in Exact and not ticked off, or a
            return ("doubted" if held.kind in exact_route.DOUBTS else "passed"), None       # put-back, which the buyer enters
        deps_now, cause, target = write_gate()
        if cause is not None:
            return None, strings[f"hand_exact_stop:{cause}"]
        try:
            exact_route.log_attempt(prepared, change, target, deps_now.clock())
        except OSError:
            return None, strings["hand_exact_stop:log"]
        attempted.append(True)
        outcome = write_through(change, deps_now.clock())
        try:
            exact_route.log_outcome(prepared, change, target, outcome, deps_now.clock())
        except OSError:                          # the attempt stands in the log for a write in doubt, whatever the route answered:
            return "unsure", None                # not marked, so that the log holds the value read before every write marked
        if outcome.kind != "verified":
            return {"not_verified": "unsure", "not_known": "unsure"}.get(outcome.kind, outcome.kind), None
        try:
            if mark(prepared, change.ids, "entered", deps_now.clock(), by=WRITTEN) > 0:
                return "written", None
        except OSError:                          # the file of the marks is held: the value is in Exact all the same
            return "unmarked", None
        try:                                     # no longer open: a newer change of its line or article on the list now?
            return ("replaced" if _newer_open(change, changes(prepared)[0]) else "unmarked"), None
        except Exception:
            return "unmarked", None

    def tried(change: Change) -> bool:
        """Whether the change may be of a try-out document, judged at the press and fail-closed (mark_for_writing of
        aid/tryout_mark.py, as a close judges a case before it sends): the document of each of its cases is read now, and a case that
        is a try-out, or whose case.json or document cannot be read, or whose folder is gone, may be one. A price list is no case:
        its case id is the one the price-list import gives (list_of of aid/pricelist.py), and it asks article prices only."""
        return any(mark_for_writing(cases_root, case_id) is not False for case_id in change.case_ids
                   if not (change.kind == ARTICLE_KIND and list_of(case_id) is not None))

    def write_stop(deps_now: Deps, unread_now: bool) -> str | None:
        """Why the button sends nothing now, by the cause of its sentence (hand_exact_stop:<cause>), or None: the settings file could
        not be read at the look that gave deps_now (unread_now, of that same look), the test mode is off, the route's target is not
        "test" (during the BEP nothing is written into the live Exact), or the route is not available: as in the last check
        (write_gate), it counts as available only when available() returns True itself (one that raises, or returns anything else,
        is not), so that the two checks agree."""
        if unread_now:
            return "settings"
        if not deps_now.settings.test_mode:
            return "test_mode"
        if getattr(route, "target", None) != "test":
            return "live"
        try:
            up = route.available() is True
        except Exception:
            up = False
        return None if up else "unavailable"

    def write_gate() -> tuple[Deps | None, str | None, str | None]:
        """The gate judged again as the last step before an attempt is logged, after the row's own reads: (the Deps of one more look,
        None when the gate closed before that look, the cause of the sentence why nothing is sent, or None, and the route's target to
        log). First the route counts as available only when available() returns True itself (one that raises, or returns anything
        else, is not); only after it are the settings judged, so that a settings file changed while available() ran is seen: the
        settings and whether they could be read come from one more look (live.look), as for write_stop, and then from the settings
        file read here itself (load_settings on the file _Live reads), since _Live reads the file again only when its modification
        time changed, and a rewrite can keep that time. A file that cannot be read now, or that the settings refuse (exact_base_url
        set), stops it ("settings"), and so does the test mode off in either. Last the target is read once and judged, and that same
        value is the one both lines of the route's log name."""
        try:
            up = route.available() is True
        except Exception:
            up = False
        if not up:
            return None, "unavailable", None
        deps_now, unread_now = live.look()
        if unread_now:
            return deps_now, "settings", None
        if not deps_now.settings.test_mode:
            return deps_now, "test_mode", None
        try:
            settings_now = load_settings(live.file)
        except (OSError, ValueError):            # cannot be opened, is no JSON, does not validate, or sets exact_base_url (WriteRouteSet)
            return deps_now, "settings", None
        if not settings_now.test_mode:
            return deps_now, "test_mode", None
        target = getattr(route, "target", None)
        return deps_now, (None if target == "test" else "live"), target

    def write_through(change: Change, now: datetime) -> Outcome:
        """The route's write of a copy of the change, so that a route that changes what it was given changes nothing of the page's own
        change, which is logged and marked; a write that raises, or that gives no Outcome or one that does not validate again (an
        Outcome built past its checks), is not_known with a fixed reason: the page cannot tell whether anything reached Exact, and
        the error's own text is never kept."""
        try:
            outcome = route.write(change.model_copy(deep=True), now)
        except Exception:
            return Outcome(kind="not_known", reason="raised")
        try:
            return Outcome.model_validate(outcome.model_dump(warnings=False)) if isinstance(outcome, Outcome) else _NO_OUTCOME
        except Exception:
            return _NO_OUTCOME

    def last_undone(language_now: str, request: gr.Request = None) -> tuple:
        """"Laatste keer terugnemen": what the last press of this window wrote is taken back, the changes by reopen as "Weer op de lijst
        zetten" does and the steps by attach_marks.reopen; a row that was handled again since (its mark is no longer the press's) is left
        as it is. The answer counts what is back on the list and says, as that button does, for any change that cannot return
        (hand_reopen_not)."""
        strings = STRINGS[language_now]
        at, change_ids, step_ids = last_pressed.pop(_session(request), ("", [], []))
        try:
            now = live.now().clock()
            found = {entry_id: change for change in changes(prepared)[0] for entry_id in change.ids}
            back = failed_back = 0
            seen: set[str] = set()
            for entry_id in change_ids:
                change = found.get(entry_id)
                if entry_id in seen or change is None or change.state not in ("entered", "dropped") or change.marked_at != at:
                    continue
                seen.update(change.ids)
                if reopen(prepared, change.ids, now) == "open":
                    back += 1
                else:
                    failed_back += 1
            ticked = attach_marks.done(prepared)
            back += attach_marks.reopen(prepared, [entry_id for entry_id in step_ids if ticked.get(entry_id) == at], now)
            notes = [strings["blk_undone_one" if back == 1 else "blk_undone_many"].format(n=back)] if back else []
            notes += [strings["hand_reopen_not"]] if failed_back else []
            return shown(language_now, " ".join(notes) or strings["blk_undo_none"])
        except Exception as error:
            return unread(error, language_now)

    def folder_opened(language_now: str) -> str:
        """"Map openen": the folder of the ready PDFs opened in the file explorer, on Windows (os.startfile, no shell, the path from the
        settings and never from the browser); elsewhere the answer says the path."""
        strings = STRINGS[language_now]
        path = attach_folder.folder_of(cases_root)
        try:
            path.mkdir(parents=True, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(str(path))                   # Windows only
                return strings["blk_folder_opened"]
        except OSError:
            pass
        return strings["blk_folder_not_opened"].format(path=hand_list._markdown(str(path)))

    def counted(open_: list[Change]) -> int:
        """The number in the tab's label: the open changes, and with the switch hand_helpers the open steps as well; a list of steps
        that cannot be read counts the changes alone."""
        try:
            return len(open_) + (order_blocks.open_step_count(prepared, live.now().clock()) if helping() else 0)
        except (OSError, ValueError):
            return len(open_)

    def hand_label_ticked(language_now: str, seen: dict[str, list[str]] | None) -> tuple:
        """The page's timer ticked: (the tab's label with the number of open changes, as a read of the list gives it; the line under
        the intro that says how many open changes came in that the list on screen does not hold, hidden while none did). A change is
        held when one of its entry ids stands in a row of `seen`, the rows of each block as the last read of the list showed them, so
        that a change a second case asked too is not new, and a newer value of a row is. It reads the list and writes nothing, and
        gives neither the rows, the note nor the blocks, so that what the buyer ticked stays as it is; a list that cannot be read
        leaves the label and the line as they are."""
        strings = STRINGS[language_now]
        try:
            open_ = [change for change in changes(prepared)[0] if change.state == "open"]
        except Exception:
            return gr.update(), gr.update()
        held = {entry_id for values in (seen or {}).values() for value in values for entry_id in hand_list.ids_of(value)}
        new = sum(1 for change in open_ if not held & set(change.ids))
        label = strings["hand_tab_count"].format(n=counted(open_)) if counted(open_) else strings["hand_tab"]
        if not new:
            return gr.update(label=label), gr.update(value="", visible=False)
        line = strings["hand_new_rows_one"] if new == 1 else strings["hand_new_rows_many"].format(n=new)
        return gr.update(label=label), gr.update(value=line, visible=True)

    def hand_label_read(language_now: str) -> dict:
        """A press on another tab that can change the list (a close on "Beoordelen", a carry-out of "Prijslijst") ended: the tab's
        label with the number of open changes, as a read of the list gives it, and nothing else, so that what the buyer ticked stays
        as it is; a list that cannot be read leaves the label as it is."""
        strings = STRINGS[language_now]
        try:
            open_ = [change for change in changes(prepared)[0] if change.state == "open"]
        except Exception:
            return gr.update()
        return gr.update(label=strings["hand_tab_count"].format(n=counted(open_)) if counted(open_) else strings["hand_tab"])

    def hand_new_cleared() -> dict:
        """The list on screen read again (the tab selected, "Lijst vernieuwen", the language switch, a press of the tab): the line of
        the changes that came in hidden, as the list now holds them."""
        return gr.update(value="", visible=False)

    def hand_table_drawn(seen_now: dict | None, ticked: list[str] | None, language_now: str) -> str:
        """Round 2 (plan of 4 December 2026, Task 5): the table of the open changes (_hand_table), a row for each value of the group
        of tick boxes as the last read of the list showed them (seen_now, the rows of each block, in their order), each ticked while
        it is among `ticked`; the list read now gives each row's cells, and a value no longer open is left out. Drawn after every
        listener whose output is the group, never on the timer; it writes nothing. A list that cannot be read leaves the table."""
        if helping():
            return blocks_drawn(ticked, language_now)
        values = [value for block_values in (seen_now or {}).values() for value in block_values]
        if not values:
            return ""
        try:
            found = changes(prepared)[0]
            open_ = [change for change in found if change.state == "open"]
            store = live.now().store
            doubted = exact_route.doubts(prepared, found) if route is not None else None
            earlier = hand_list.last_prices(found)
            listed_now = hand_list.blocks(open_, store, cases_root, language_now, doubted, earlier,
                                          hand_missed.changed_today(found, live.now().clock()))
            drawn = {row["value"]: row for row in hand_list.table_rows(listed_now, open_, store, cases_root, language_now, earlier)}
        except Exception:
            return gr.update()
        return _hand_table([drawn[value] for value in values if value in drawn], list(ticked or []), STRINGS[language_now])

    def blocks_drawn(ticked: list[str] | None, language_now: str) -> str:
        """The switch hand_helpers: the table's place holds the blocks of the orders (order_blocks.blocks_html), the ready PDFs brought in
        line first (attach_folder.sync); a failure to copy is said in one line of the folder's part and stops nothing. A list that cannot
        be read leaves what is there."""
        try:
            found = changes(prepared)[0]
            open_ = [change for change in found if change.state == "open"]
            deps_now = live.now()
            now = deps_now.clock()
            state = order_blocks.confirmation_state(prepared, now)
            synced = attach_folder.sync(cases_root, order_blocks.wanted_copies(state, cases_root))
            doubted = exact_route.doubts(prepared, found) if route is not None else None
            listed_now = order_blocks.build(open_, found, deps_now.store, cases_root, prepared, language_now, now, doubted, state)
            folder = {"path": str(attach_folder.folder_of(cases_root).resolve()), "failed": synced.failed, "held": synced.held,
                      "faded": state.faded}
            return order_blocks.blocks_html(listed_now, list(ticked or []), language_now, folder)
        except Exception:
            return gr.update()

    def hand_done_picked(choice: str | None) -> str | None:
        """Round 2: a handled change picked in the list: the same change chosen in the dropdown of today, the carrier of its buttons."""
        return choice

    def hand_done_followed(language_now: str, chosen: str | None) -> dict:
        """Round 2: after every listener that fills the dropdown of the handled changes, the list to pick from with the same choices, in
        the language, the change chosen kept while it is listed, hidden while none was handled (the section's sentence says so). A
        list that cannot be read leaves it as it is."""
        try:
            deps = live.now()
            found = done_all(changes(prepared)[0], deps, deps.clock(), language_now)
        except Exception:
            return gr.update()
        return gr.update(choices=found, value=chosen if chosen in {value for _, value in found} else None, visible=bool(found))

    with gr.Row(elem_id="hand-head"):                # in columns, whose scale a row keeps, as it does not keep a Markdown's
        with gr.Column(scale=4):
            intro = gr.Markdown(first["hand_intro_route" if route is not None else "hand_intro"], elem_id="hand-intro")
        with gr.Column(scale=1, min_width=160):
            refresh = gr.Button(first["refresh"])
    # shown by the timer while changes came in that the list does not show, in the look of every standing message
    new_rows = gr.Markdown("", visible=False, elem_id="hand-new", elem_classes=["notice"])
    with gr.Column(elem_id="hand-actions"):          # the pair and its answer, which the page's style keeps in view while the list scrolls
        with gr.Row():
            # every row ticked, or none: each press sets the tick box above the table in the browser (_TICK_EVERY_ROW), which the
            # page's script follows as it follows a click on that box, so the two buttons need no handler on the server
            tick_all = gr.Button(first["hand_tick_all"], elem_id="hand-tick-all", min_width=120)
            tick_none = gr.Button(first["hand_tick_none"], elem_id="hand-tick-none", min_width=120)
            # with a route into Exact its button comes first and is the one filled button of the tab; without one there is none
            written_above = gr.Button(first["hand_exact"], variant="primary") if route is not None else None
            entered_above = gr.Button(first["hand_entered_helpers" if _helping_now(live) else "hand_entered"],
                                      variant="primary" if route is None else "secondary", interactive=False)
            dropped_above = gr.Button(first["hand_dropped"], interactive=False)
        note = gr.Markdown("", elem_id="hand-note", elem_classes=["answer"])           # the answer of every press of the list
        # what the page's script needs to draw the copy buttons behind the rows, and the line of what a press copied: in this
        # column, so that the line is in view wherever in a long list the press was
        copies = gr.HTML(_copy_data({}, first), elem_id="hand-copy", container=False, padding=False, apply_default_css=False,
                         js_on_load=None)
    # the group of today, kept as the hidden carrier of every handler of today (round 2): the table under it shows the rows
    rows = gr.CheckboxGroup(choices=[], value=[], show_label=False, elem_id="hand-rows", elem_classes=["hand-rows"])
    # written by the page's script: its change sets the group's value in one go (look.py, handPush)
    ticks_set = gr.Textbox("", show_label=False, container=False, elem_id="hand-rows-set")
    hand_table = gr.HTML("", elem_id="hand-table", elem_classes=["ia-scroll"], container=False, padding=False, apply_default_css=False,
                         js_on_load=None)
    with gr.Row(elem_id="hand-pairs"):               # the two choose-and-confirm pairs of today on one line
        with gr.Row():
            block = gr.Dropdown(choices=[], value=None, label=first["hand_block"], scale=4)
            block_button = gr.Button(first["hand_block_entered"], scale=1)
        with gr.Row(visible=False, elem_id="hand-pricelists") as pricelist_row:       # shown while a price list has article prices to enter
            pricelist = gr.Dropdown(choices=[], value=None, label=first["hand_pricelist"], scale=4)
            pricelist_button = gr.Button(first["hand_pricelist_entered"], scale=1)
            files_here = not tab.share and tab.file is not None      # the file to type from and the whole-list button: not on a share link
            if files_here:
                list_dropped = gr.Button(first["pricelist_not_entered"], scale=1, elem_id="hand-pricelist-dropped")
                download = gr.DownloadButton(first["pricelist_download"], scale=1, visible=False, elem_id="hand-pricelist-download")
        download_note = gr.Markdown("", elem_id="hand-pricelist-download-note", latex_delimiters=[], visible=False)
    # the tasks of the price lists, shown while one is open: the articles that an Exact export does not hold and the prices that a
    # list does not give (price_review.panel, whose listeners are bound after the tab's own, below)
    bind_price_tasks = price_review.panel(gr, app, hand_tab, refresh, language, cases_root)
    with gr.Row(elem_id="hand-lower"):               # round 2: the confirmations and the handled changes side by side
        with gr.Column(elem_id="hand-confirm-part"):
            confirmations = gr.Markdown("", elem_id="hand-confirmations")         # a task of every day, before the handled changes
            # the gate of round 2: the confirmations as a table under the heading and the count of today's Markdown, drawn from the
            # same files whenever that Markdown changes (confirmations_drawn), the Markdown's own list left out by OTHER_CSS
            confirmations_table = gr.HTML("", apply_default_css=False, js_on_load=None, elem_id="hand-confirmations-table")
        with gr.Column(elem_id="hand-done-part"):
            done = gr.Markdown(f"**{first['hand_done']}**", elem_id="hand-done")
            # round 2: the handled changes as one list to pick from; the dropdown of today stays as the hidden carrier of its buttons
            done_list = gr.Radio(choices=[], value=None, show_label=False, visible=False, elem_id="hand-done-list")
            with gr.Row(elem_id="hand-done-row"):
                done_choice = gr.Dropdown(choices=[], value=None, label=first["hand_done_choice"], scale=4,
                                          elem_classes=["ia-hidden-carrier"])
                reopen_button = gr.Button(first["hand_reopen"], scale=1)
                put_back_button = gr.Button(first["hand_put_back"], scale=1)
            done_note = gr.Markdown("", elem_id="hand-done-note", elem_classes=["answer"])
    gr.HTML("", head=f"<style>{_ONE_PER_LINE}</style><style>{order_blocks_look.CSS}</style>", container=False, padding=False,
            js_on_load=None)                         # last, so its space shows nowhere
    # the switch hand_helpers (order_blocks.py): the style puts the first of these two into the row of the buttons and shows it only with
    # the blocks, and the proxy of "Map openen" is pressed by the button of the folder's line
    undo_last = gr.Button(first["blk_undo_last"], elem_id="hand-undo-last")
    open_folder = gr.Button(first["blk_open_folder"], elem_id="hand-open-folder")
    seen = gr.State({})                              # {block id: [the values of its rows]} as the last read of the list showed them
    listed_prices = gr.State({})                     # {the case id of a price list: [the values of its rows]} as last read

    listed = [hand_tab, intro, rows, block, note, seen]
    under = [done, done_choice, reopen_button, put_back_button, done_note, confirmations]

    def confirmations_drawn(language_now: str) -> str:
        """The confirmations to attach as a table (hand_list.confirmations_table), read from the files as the section's Markdown
        that just changed was; "" when there is none, or when the files cannot be read (the Markdown says so)."""
        try:
            return hand_list.confirmations_table(hand_list.confirmations(prepared, live.now().clock()), cases_root, language_now)
        except (OSError, ValueError):
            return ""

    confirmations.change(confirmations_drawn, inputs=language, outputs=confirmations_table, show_progress="hidden", queue=False)
    # the copy buttons belong to the rows shown: read with the list, without the queue as the other reads the language switch shares
    # (see the module docstring), and again after any press that can change the list; bound before the read of the list, as the
    # client runs the listeners of one event in the order they were bound, so that the buttons are there when the rows arrive
    gr.on(triggers=[app.load, hand_tab.select, refresh.click, language.change], fn=copies_opened, inputs=language, outputs=copies,
          show_progress="hidden", queue=False)
    read_list = gr.on(triggers=[app.load, hand_tab.select, refresh.click], fn=list_opened, inputs=language, outputs=listed)
    read_list.then(words_opened, inputs=[rows, language], outputs=entered_above, show_progress="hidden", queue=False)
    rows.change(tick_buttons, inputs=[rows, language], outputs=[entered_above, dropped_above], show_progress="hidden", queue=False)
    tick_all.click(None, js=_TICK_EVERY_ROW.replace("__TICKED__", "true"), show_progress="hidden", queue=False)
    tick_none.click(None, js=_CLEAR_EVERY_ROW, show_progress="hidden", queue=False)
    ticks_set.change(None, js=_SET_THE_TICKS, inputs=ticks_set, outputs=rows, show_progress="hidden", queue=False)
    presses = [entered_above.click(changes_entered, inputs=[rows, language], outputs=listed),
               dropped_above.click(changes_dropped, inputs=[rows, language], outputs=listed),
               block_button.click(block_entered, inputs=[block, seen, language], outputs=listed),
               pricelist_button.click(pricelist_entered, inputs=[pricelist, listed_prices, language], outputs=listed)]
    if files_here:
        def list_dropped_relabel(language_now: str) -> dict:
            """The page's language switched: the words of the button that notes a price list as not entered."""
            return gr.update(value=STRINGS[language_now]["pricelist_not_entered"])

        language.change(list_dropped_relabel, inputs=language, outputs=list_dropped, show_progress="hidden", queue=False)
        presses.append(list_dropped.click(pricelist_not_entered, inputs=[pricelist, listed_prices, language], outputs=listed))
        gr.on(triggers=[pricelist.change, listed_prices.change, language.change], fn=prices_downloadable,
              inputs=[pricelist, listed_prices, language], outputs=[download, download_note], show_progress="hidden", queue=False)
    if route is not None:                            # a press of the list as the others, read after it as they are
        presses.append(written_above.click(changes_written, inputs=[rows, language], outputs=listed))
    presses.append(undo_last.click(last_undone, inputs=[language], outputs=listed))
    open_folder.click(folder_opened, inputs=language, outputs=note, show_progress="hidden", queue=False)
    # the reads and the relabel that the language switch shares skip the queue (see the module docstring); a read after a press keeps it;
    # the button into Exact is relabelled last, so that the outputs before it keep their places and the switch has no listener more
    relabelled = language.change(hand_relabel, inputs=[language, rows, block],
                                 outputs=[*listed, refresh, entered_above, dropped_above, block_button, tick_all, tick_none,
                                          *([written_above] if route is not None else [])],
                                 queue=False)
    read_done = [gr.on(triggers=[app.load, hand_tab.select, refresh.click, language.change], fn=done_opened, inputs=[language, done_choice],
                       outputs=under, queue=False)]
    for press in presses:                            # a tick or a drop moves a change into the handled ones: read them after it
        read_done.append(press.then(done_opened, inputs=[language, done_choice], outputs=under))
    lists = [pricelist_row, pricelist, pricelist_button, listed_prices]
    read_lists = gr.on(triggers=[app.load, hand_tab.select, refresh.click, language.change], fn=pricelists_opened, inputs=[language, pricelist],
                       outputs=lists, queue=False)
    if files_here:                                   # once the row of the price lists stands there: before that the button is drawn nowhere
        read_lists.then(prices_downloadable, inputs=[pricelist, listed_prices, language], outputs=[download, download_note], show_progress="hidden",
                        queue=False)
    presses += [reopen_button.click(change_reopened, inputs=[done_choice, language], outputs=[*listed, *under]),
                put_back_button.click(change_put_back, inputs=[done_choice, language], outputs=[*listed, *under])]
    read_done += presses[-2:]
    # round 2 (plan of 4 December 2026, Task 5): the table drawn after every listener whose output is the group of tick boxes, and the
    # list of the handled changes after every listener that fills their dropdown; a pick in that list sets the dropdown
    for drawn in (read_list, relabelled, *presses):
        drawn.then(hand_table_drawn, inputs=[seen, rows, language], outputs=hand_table, show_progress="hidden", queue=False)
    for filled in read_done:
        filled.then(hand_done_followed, inputs=[language, done_choice], outputs=done_list, show_progress="hidden", queue=False)
    done_list.input(hand_done_picked, inputs=done_list, outputs=done_choice, show_progress="hidden", queue=False)
    for press in presses:                            # any press may take a price list's last row off the list, or put one back
        press.then(pricelists_opened, inputs=[language, pricelist], outputs=lists)
    for press in presses:
        press.then(copies_opened, inputs=language, outputs=copies, show_progress="hidden")
    # the label on the page's timer, never the rows (see hand_label_ticked), and its line of new changes gone once the list is read again
    ticker.tick(hand_label_ticked, inputs=[language, seen], outputs=[hand_tab, new_rows], show_progress="hidden")
    gr.on(triggers=[hand_tab.select, refresh.click, language.change, entered_above.click, dropped_above.click,
                    block_button.click, pricelist_button.click, reopen_button.click, put_back_button.click,
                    *([written_above.click] if route is not None else [])],
          fn=hand_new_cleared, outputs=new_rows, show_progress="hidden", queue=False)
    bind_price_tasks()
    return hand_label_read


# --- the tab "Prijslijst" ---

def _table_has_rows(data) -> bool:
    """Whether a Gradio Dataframe value (dict from handlers/tests or DataFrame from the browser) holds at least one non-empty row."""
    if data is None:
        return False
    if isinstance(data, dict):
        rows = data.get("data") or []
    elif hasattr(data, "values"):
        rows = data.values.tolist()
    else:
        rows = data
    return any(any(cell is not None and cell == cell and str(cell).strip() for cell in row) for row in rows)


def _pricelist_tab(gr, app, language, pricelist_tab, live: _Live, tab: _Tab, cases_root: Path, hand_tab=None,
                   hand_label_read: Callable[[str], dict] | None = None):
    """The content of the tab "Prijslijst" and its events, inside the tab (see the module docstring; aid/review/pricelist_page.py has
    what it shows and writes, aid/pricelist.py the stored article prices): a notice, and under it, shown only while the columns of the
    export of articles are set, the introduction, the supplier with the small press that asks to take its stored prices away, the row
    of that question with "Ja, weghalen" and "Niet weghalen" (shown by the press), the answer of a removal and the state of the
    supplier's stored prices, the export of articles with "Inkoopprijzen opnemen" and a note, and, shown only for a supplier with
    stored prices, the price list with its five column fields, "Bekijken", the table, a note and "Op de lijst In Exact invoeren
    zetten"; after "Bekijken" the browser brings that note, the count line, into view (_COUNT_INTO_VIEW). The two file fields are
    64 px high and the table at most 320 px, so that a view and its press fit the window (round 2: the export's button beside its
    field, the comparison in a column of its own, pricelist-result, which OTHER_CSS puts at the right). pricelist_tab is the tab
    itself. The settings are those of the page's own actions as they are now (live), and a time is the clock's of its Deps. Two states of the
    page keep the upload of the export stored last (so that one press stores one export) and what the last view showed (so that the
    press carries out that view, or nothing). hand_tab is the tab "In Exact invoeren" and hand_label_read the read of its label that
    _hand_tab returns, which follows the press. On a public share link and without a settings file the tab says only that it is not
    available, as the settings tab does, and offers nothing. Returns "Instellen" beside the notice (round 2, Task 5), whose press
    build_app binds once the settings tab is made (pricelist_setup_opened); None on a public share link and without a settings file."""
    first = STRINGS["nl"]
    if tab.share or tab.file is None:
        key = "settings_share" if tab.share else "settings_no_file"
        notice = gr.Markdown(first[key])
        language.change(lambda language_now: (STRINGS[language_now][key], gr.update(label=STRINGS[language_now]["pricelist_tab"])),
                        inputs=language, outputs=[notice, pricelist_tab])
        return None
    pr = price_review
    columns_of = pricelist_page.LIST_COLUMNS

    def stored_now() -> tuple[dict, bool]:
        """The stored article prices, and whether their file could be read: one that cannot is nothing stored."""
        try:
            return stored_prices(cases_root), True
        except (OSError, ValueError):
            return {}, False

    def table_of(rows: list[list[str]], language_now: str) -> dict:
        """Pad prices in the table to two decimal places while keeping any further digits."""
        mark = "," if language_now == "nl" else "."

        def with_decimals(price: str) -> str:
            if not price:
                return ""
            whole, _, fraction = price.partition(mark)
            return f"{whole}{mark}{fraction.ljust(2, '0')}"

        return {"headers": pricelist_page.headers(language_now),
                "data": [[article, with_decimals(old), with_decimals(new), outcome] for article, old, new, outcome in rows]}

    def state_of(name: str, stored: dict, language_now: str) -> str:
        """The state line of the supplier, its name and the file of its export shown as they are (_literal); for a name that is no
        supplier's name (is_supplier_name: too long, or with a line break or a control character) the sentence that says so."""
        if not is_supplier_name(name):
            return STRINGS[language_now]["pricelist_refused:name"]
        held = stored.get(name)
        return pricelist_page.state_line(_literal(name), held._replace(file=_literal(held.file)) if held is not None else None, language_now)

    def notice_of(readable: bool, strings: dict[str, str]) -> dict:
        """The notice above the tab while the columns are set: nothing, or that the stored prices cannot be read."""
        return gr.update(value="" if readable else strings["pricelist_stored_unreadable"], visible=not readable)

    def offered(titles: list[str], strings: dict[str, str], unseen=frozenset(), none: str = "exact_export_no_column") -> list[tuple[str, str]]:
        """The choices of a column field: the choice for no column (`none`, the key of its text), then the titles of the list."""
        return [(strings[none], ""),
                *[(f"{title} {strings['pricelist_hidden_title']}" if title in unseen else title, title) for title in titles]]

    def discount_choices(strings: dict) -> list:
        """The two answers about a discount that a list names."""
        return [(strings["pricelist_o:discount_net"], "net"), (strings["pricelist_o:discount_apply"], "apply")]

    def tiers_asked(list_now, supplier_now, columns: tuple, options) -> price_tiers.Asked:
        """What a list leaves to the buyer (price_tiers.asked): its price columns when it has more than one, and the quantities when an
        article has a row for each. `columns` are the values of the five column fields. Nothing for a list that cannot be read: the
        comparison itself says what is wrong with it."""
        if not list_now:
            return price_tiers.Asked()
        stored = stored_now()[0]
        pointed = {column: title or "" for column, title in zip(columns_of, columns)}
        if pr.pdf(list_now):
            pointed = {"price": pointed.get("price", "")}
        try:
            return price_tiers.asked(Path(list_now), options, pointed, stored.get(supplier_named(supplier_now, stored)))
        except Exception:
            return price_tiers.Asked()

    def tiers_first(list_now, supplier_now, columns: tuple, options, strings: dict) -> str:
        """Why there is nothing to compare yet: the sentence that the buyer must first choose the price column or the quantity that
        applies, "" when there is nothing to choose or it was chosen."""
        found = tiers_asked(list_now, supplier_now, columns, options)
        if found.columns and not columns[1]:
            return strings["pricelist_tier:first"]
        return strings["pricelist_tier:first_quantity"] if found.quantities and not (options.quantity_column and options.at_quantity) else ""

    def tiers_shown(list_now, supplier_now, language_now: str, columns: tuple, extras: tuple) -> tuple:
        """The two questions above the table, each as the list and the buyer's choices so far leave it: hidden when there is nothing to
        choose, else its choices with the difference from Exact and the one chosen."""
        strings = STRINGS[language_now]
        hidden = gr.update(choices=[], value=None, visible=False)
        try:
            options = options_known(extras, language_now)
        except LookupError:                              # a row of the titles that is no number: which columns there are is not known
            return hidden, hidden
        found = tiers_asked(list_now, supplier_now, columns, options)
        if not found.columns and not found.quantities:
            return hidden, hidden
        try:
            kept = kept_columns(cases_root)
        except OSError:                                  # the kept columns are a help: without them no answer is known from last time
            kept = {}
        last = kept.get(supplier_named(supplier_now, kept)) or {}

        def question(label: str, offers: tuple, value: str, before: str, quantity: bool) -> dict:
            choices = price_tiers.labels(offers, strings, language_now, before, quantity)
            held = next((name for _, name in choices if name.casefold() == str(value or "").strip().casefold()), None)
            info = strings["pricelist_tier:help_quantity" if quantity else "pricelist_tier:help"]
            if found.untitled and not quantity:          # a column that the buyer can see on the page of the list and not among the choices
                info += " " + strings["pricelist_tier:untitled_one" if found.untitled == 1 else "pricelist_tier:untitled_many"].format(n=found.untitled)
            return gr.update(label=label, info=info, choices=choices, value=held, visible=True)

        ask = strings["pricelist_tier:ask_alone" if len(found.columns) == 1 else "pricelist_tier:ask"].format(n=len(found.columns))
        return (question(ask, found.columns, columns[1], last.get("price", ""), False)
                if found.columns else hidden,
                question(strings["pricelist_tier:ask_quantity"], found.quantities, options.at_quantity if options.quantity_column else "",
                         last.get("at_quantity", ""), True) if found.quantities else hidden)

    def pricelist_tiers_shown(list_now, supplier_now, language_now, code, price, basis, start, end, *extras) -> tuple:
        """A list, a supplier, a column or the language was chosen: the questions of a list with more than one price (tiers_shown). A PDF
        is read at "Bekijken", so before that its questions show only once one was answered."""
        if pr.pdf(list_now) and not price:
            hidden = gr.update(choices=[], value=None, visible=False)
            return hidden, hidden
        return tiers_shown(list_now, supplier_now, language_now, (code, price, basis, start, end), extras)

    def pricelist_code_pointed(list_now, supplier_now, language_now, code, price, basis, start, end, *extras) -> dict:
        """The buyer pointed out the column of the item code, by which the price columns can be found: a list that turns out to have more than one
        empties the field of the price, so that a title filled in before is no answer."""
        if pr.pdf(list_now):
            return gr.update()
        try:
            several = tiers_asked(list_now, supplier_now, (code, "", basis, start, end), options_known(extras, language_now)).columns
        except LookupError:
            return gr.update()
        return gr.update(value="") if several else gr.update()

    def pricelist_tiers_viewed(list_now, supplier_now, language_now, code, price, basis, start, end, *extras) -> tuple:
        """After "Bekijken": the questions of a list with more than one price (tiers_shown), those of a PDF included."""
        return tiers_shown(list_now, supplier_now, language_now, (code, price, basis, start, end), extras)

    def pricelist_tier_chosen(title, list_now, language_now) -> tuple:
        """The buyer answered which price column applies: (the field "Kolom met de prijs", also the hidden one of a PDF, whose choices are that column
        alone; the answer about a discount, which was given for the column before; no kept list that is being opened: pricelist_restored)."""
        only = {"choices": offered([title] if title else [], STRINGS[language_now])} if pr.pdf(list_now) else {}
        return gr.update(value=title or "", **only), pricelist_choice_reset(), None

    def pricelist_quantity_chosen(asked_for, list_now, supplier_now, code, price, basis, start, end, *extras) -> tuple:
        """The buyer answered which quantity applies: (the field of the column with the quantity, the field of the quantity, no kept list that is being
        opened). What stood in the field of the quantity, a number or not, gives way to the answer."""
        try:
            found = tiers_asked(list_now, supplier_now, (code, price, basis, start, end), options_known(extras, "nl"))
        except LookupError:
            return gr.update(), gr.update(), None
        if not found.quantity_title or not asked_for:
            return gr.update(), gr.update(), None
        only = {"choices": [(found.quantity_title, found.quantity_title)]} if pr.pdf(list_now) else {}
        return gr.update(value=found.quantity_title, **only), gr.update(value=asked_for), None

    def pricelist_choice_reset() -> dict:
        """Another list, supplier, sheet, row of titles or price column was chosen: what was said about the discount of the last one is forgotten."""
        return gr.update(value=None, visible=False)

    def pricelist_kept_dropped() -> None:
        """The buyer answered the question of the discount: a kept list that was opened is no longer put back (pricelist_restored)."""

    def pricelist_choice_shown(viewed, value) -> dict:
        """After a view: the two answers, while the list names a discount or one was chosen."""
        asked = isinstance(viewed, dict) and viewed.get("discount_ask")
        return gr.update(visible=bool(asked or value))

    def options_of(extras: tuple, language_now: str) -> pricelist_page.ListOptions:
        """What the buyer chose besides the five columns (the fields under "Meer keuzes"), as pricelist_page.ListOptions; a row number
        that is no whole number from 1, or a quantity that is no number, is a LookupError with the sentence for the buyer. Fewer values than fields (a caller without
        them) are fields left empty."""
        header, sheet_name, qty_title, at_qty, disc_title, fixed, day, per_piece, list_from, list_to, choice = [*extras, *([None] * 11)][:11]
        text = str(header or "").strip()
        if text and not (text.isdigit() and int(text) >= 1):
            raise LookupError(STRINGS[language_now]["pricelist_header_wrong"])
        if qty_title and str(at_qty or "").strip() and price_tiers.wanted_quantity(str(at_qty)) is None:
            raise LookupError(STRINGS[language_now]["pricelist_quantity_wrong"])
        return pricelist_page.ListOptions(header_row=int(text) if text else None, sheet=sheet_name or None, quantity_column=qty_title or "",
                                          at_quantity=str(at_qty or "").strip(), discount_column=disc_title or "",
                                          fixed_discount=str(fixed or "").strip(), compare_on=str(day or "").strip(), per_piece=bool(per_piece),
                                          list_from=str(list_from or "").strip(), list_to=str(list_to or "").strip(),
                                          discount_choice=choice or "")

    def options_known(extras: tuple, language_now: str) -> pricelist_page.ListOptions:
        """options_of for a step that needs no quantity: a quantity that is no number counts as none, so that the questions, their answers and the days of
        the list go on. "Bekijken" refuses it with its sentence."""
        try:
            return options_of(extras, language_now)
        except LookupError:
            return options_of((*extras[:3], "", *extras[4:]), language_now)

    def full_only(options: pricelist_page.ListOptions) -> bool:
        """Whether a choice of the buyer is one that only the full comparison carries out, so that it is taken for it whatever the tick
        "Valuta en ontbrekende artikelen controleren" says: a price break, a discount, a day to compare for, prices per another number."""
        return bool(options.quantity_column or options.discount_column or options.fixed_discount or options.compare_on or options.per_piece
                    or options.list_from or options.list_to or options.discount_choice)

    def says_more(list_now, price_title, options: pricelist_page.ListOptions) -> bool:
        """Whether the list says something outside its five columns that only the full comparison heeds: a day of the whole list, a
        discount, a currency of all its prices, a tax, hidden rows."""
        if not list_now:
            return False
        path = Path(list_now)
        try:
            return bool(any(list_reading.list_days(path, options, price_title or "", live.now().clock().date()))
                        or pr.unapplied_discount(path, {"price": price_title or ""}, options)
                        or list_reading.list_currency(path, options, price_title or "")[0] not in ("", "EUR")
                        or price_tiers.taxed(price_title or "") or list_reading.taxed_line(path, options)
                        or list_reading.hidden(path, options)[1] or list_reading.formula_places(path, options, price_title or ""))
        except Exception:                                # the comparison itself says what is wrong with the file
            return False

    def days_filled(list_now, price_title, options: pricelist_page.ListOptions | None) -> tuple:
        """The fields "Eerste dag van de lijst" and "Laatste dag van de lijst" as the list itself gives them, empty when it gives none."""
        found = (None, None)
        if list_now:
            found = list_reading.list_days(Path(list_now), options, "" if pr.pdf(list_now) else price_title or "", live.now().clock().date())
        return tuple(gr.update(value=pr.day_text(one[0]) if one else "") for one in found)

    def days_kept(list_now, price_title, options, extras: tuple, elsewhere: bool = True) -> tuple:
        """The two fields of the days of the list after another price column, another supplier or another table, and the days that the page itself put in
        them (extras[11], the State days_put): as the list gives them (days_filled), but a day that the buyer typed stays, which is one that the page
        did not put there. Wiped, prices of next year would count as prices of today without a word. With the same table (not `elsewhere`) a field
        that the buyer emptied of a day stays empty while the list gives that same day."""
        out, put = [], []
        for one, now, before in zip(days_filled(list_now, price_title, options), extras[8:10], (extras[11] if len(extras) > 11 else None) or ("", ""), strict=True):
            now = str(now or "").strip()
            typed = now != before if now else bool(before) and one["value"] == before and not elsewhere
            out.append(gr.update() if typed else one)
            put.append(before if typed else one["value"])
        return (*out, tuple(put))

    def pricelist_days_offered(list_now, price_title, *extras) -> tuple:
        """The buyer chose another price column: the days of the list as that title and the headings give them, beside what the buyer typed."""
        try:
            options = options_known(extras, "nl")
        except LookupError:
            return (gr.update(),) * 3
        return days_kept(list_now, price_title, options, extras, elsewhere=False)

    def titles_found(path: Path, options) -> tuple:
        """The column titles of the list, and the row the page took them from when the buyer named none: a list refused because its
        titles stand in a later row is read from the row found, which the field "Kolomtitels staan in rij" then shows. (the titles,
        the options they were read with, the refusal that names the row, or None). Any other refusal is raised."""
        try:
            return pricelist_page.list_titles(path, options), options, None
        except pricelist_page.ListRefused as refused:
            if refused.reason != "title_row" or (options is not None and options.header_row is not None):
                raise
            taken = (options or pricelist_page.ListOptions())._replace(header_row=refused.row)
            return pricelist_page.list_titles(path, taken), taken, refused

    def fields(list_now: str | None, name: str, language_now: str, detailed=False, options=None) -> tuple[list, str]:
        """The five column fields for the list chosen and the supplier (pricelist_page.columns_for, with the map kept for the supplier
        beside the stored article prices: kept_columns of aid/pricelist.py, never the settings file), and the note of a list that
        the tab refuses ("" for none). Without a list, and for a list refused, the fields are emptied. Kept columns that cannot
        be opened leave the fields as for a first list."""
        strings = STRINGS[language_now]
        emptied = [gr.update(choices=offered([], strings), value="") for _ in columns_of]
        if pr.pdf(list_now):
            if scanned := list_scan.picture_pages(Path(list_now)):
                try:                                     # a scan that is not going to be read: the reason at once, and not after the press
                    list_scan.wanted(Path(list_now), pr.read_setting(live, language_now))
                except list_scan.Refused as refused:
                    return emptied, pr.scan_refused(refused, language_now)
                pages = list_scan.pages(Path(list_now))
                kind = ("ahead" if len(scanned) == pages else "ahead_part") + ("_one" if len(scanned) == 1 else "_many")
                return emptied, strings[f"pricelist_scan:{kind}"].format(n=len(scanned), all=pages)
            return emptied, ("Klik op Bekijken om de pdf te vergelijken." if language_now == "nl"
                             else "Click View to compare the PDF.")
        if not list_now:
            return emptied, ""
        path = Path(list_now)
        try:
            titles = pricelist_page.list_titles(path, options)
        except (pricelist_page.ListRefused, ExportRefused) as refused:
            return emptied, pricelist_page.refusal_text(refused, _literal(path.name), language_now, _literal)
        except Exception as error:
            return emptied, strings["settings_failed"].format(code=type(error).__name__)
        try:
            kept = kept_columns(cases_root)
        except OSError:                                  # the kept columns are a help: without them the fields come as for a first list
            kept = {}
        unseen = list_reading.hidden(path, options)[0]
        seen = [title for title in titles if title not in unseen]
        mine = kept.get(supplier_named(name, kept))
        filled = pricelist_page.columns_for(seen, mine)
        if left := not mine and list_reading.net_left(seen, filled["price"]):
            filled["price"] = ""
        if detailed:
            filled = pr.auto(seen, filled, lambda title: pricelist_page.column_cells(path, options, title))
        else:                                            # a column with a day is heeded whatever the tick says
            filled.update({k: v for k, v in pr.auto(seen, dict(filled)).items() if k in ("valid_from", "valid_to")})
        others = tuple("" if column == "price" else filled[column] for column in columns_of)
        found = tiers_asked(list_now, name, others, options)
        several = bool(found.columns)
        if several:                                      # more than one price: the buyer says which one applies
            filled["price"] = ""
        elif detailed and not left and not filled["price"] and found.only in titles:
            filled["price"] = found.only                 # one column holds prices, under a title that the tab does not know by itself
        return [gr.update(choices=offered(titles, strings, unseen, *(["pricelist_tier:open"] if several and column == "price" else [])),
                          value=filled[column]) for column in columns_of], ""

    def unviewed(language_now: str, note: str = "") -> tuple:
        """No view to carry out: (the table emptied, the note, the press inactive, no view kept)."""
        return table_of([], language_now), note, gr.update(interactive=False), None

    def pricelist_opened(supplier_now: str | None, language_now: str) -> tuple:
        """The page loaded, or the tab selected: (the notice, the tab's content, the supplier, the state of its stored prices, the
        part of the price list). While the columns of the export of articles are not set, the notice says so and nothing else is
        shown. Else the dropdown offers the suppliers with stored prices and keeps the supplier chosen, by its stored name when it
        has one; the part of the price list is shown for a supplier with stored prices only."""
        strings = STRINGS[language_now]
        if not live.settings().article_columns:
            return gr.update(value=strings["pricelist_unset"], visible=True), gr.update(visible=False), gr.update(), gr.update(), gr.update()
        stored, readable = stored_now()
        name = supplier_named(supplier_now, stored)
        return (notice_of(readable, strings), gr.update(visible=True), gr.update(choices=list(stored), value=name or None),
                state_of(name, stored, language_now), gr.update(visible=name in stored))

    def pricelist_supplier_chosen(supplier_now: str | None, list_now: str | None, language_now: str, detailed=False) -> tuple:
        """Another supplier chosen or typed: (the state of its stored prices, the part of the price list, the five column fields
        filled for it, the table emptied, the note, the press inactive, no view kept). A view belongs to the supplier it was made
        for."""
        stored, _ = stored_now()
        name = supplier_named(supplier_now, stored)
        filled, refusal = fields(list_now, name, language_now, detailed)
        return (state_of(name, stored, language_now), gr.update(visible=name in stored), *filled, *unviewed(language_now, refusal))

    def pricelist_export_chosen(upload: str | None) -> dict:
        """The field of the export changed: "Inkoopprijzen opnemen" is active while a file is chosen, and only then."""
        return gr.update(interactive=bool(upload))

    def prices_filed(upload: str | None, supplier_now: str | None, language_now: str, given: tuple | None) -> tuple:
        """"Inkoopprijzen opnemen": the article prices of the export stored for its supplier (store_current), and (the note, the field
        emptied, the supplier, the state of its stored prices, the part of the price list, the upload stored last, the notice). The
        supplier is the one the export's supplier column names, else the one chosen, without whom nothing is stored. What the full
        comparison needs of the export (the internal and the supplier's codes, the currency and the unit) is read for each supplier
        stored and kept on disk with its prices (price_review.keep_export_codes), so that it outlasts a start of the page; when it
        cannot be read the prices stay stored without it and the note says to check the export columns. A file that is
        refused is named as it was given, with the reason; an error says so in the note; either way nothing is stored. One press
        stores one export: the same upload again (a double click) and a press that finds the field emptied by the press before it
        change nothing."""
        strings = STRINGS[language_now]
        key = _upload_key(upload) if upload else None
        if (not upload and given is not None) or (key is not None and key == given):
            return tuple([gr.update()] * 7)
        settings = live.settings()
        columns, typed = settings.article_columns, (supplier_now or "").strip()
        filed = None
        if not columns:
            note = strings["pricelist_unset"]
        elif not upload:
            note = strings["files_choose_first"]
        else:
            path = Path(upload)
            try:
                pricelist_page.checked_export(path)
                if "supplier" not in columns and not typed:
                    note = strings["pricelist_refused:supplier"]
                elif "supplier" not in columns and not is_supplier_name(typed):
                    note = strings["pricelist_refused:name"]
                else:
                    filed, kept, left_out = store_current(cases_root, path, columns, settings.article_decimal_comma, live.now().clock(), typed)
                    note = pricelist_page.filed_line([_literal(name) for name in filed], kept, left_out, language_now)
            except (pricelist_page.ListRefused, ExportRefused, NoArticle, NameRefused) as refused:
                note = pricelist_page.refusal_text(refused, _literal(path.name), language_now, _literal)
            except Exception as error:
                note = strings["settings_failed"].format(code=type(error).__name__)
        stored, readable = stored_now()
        typed = typed if is_supplier_name(typed) else ""         # a name that is none is no supplier chosen
        if filed:
            with pr.LOCK:
                for vendor in filed:
                    try:                                 # the codes of the export are kept on disk with the stored prices
                        pr.keep_export_codes(cases_root, path, columns, settings.article_decimal_comma, vendor)
                    except Exception:                    # the prices are stored; only the full comparison lacks the export's codes
                        note += " Controleer de kolommen van de export." if language_now == "nl" else " Check the export columns."
                try:                                     # what was found in the export and what was not (price_review.export_columns_line)
                    note += " ".join(["", pr.export_columns_line(path, columns, settings.article_decimal_comma, filed[0], language_now)]).rstrip()
                except Exception:                        # a sentence that only shows: nothing extra when it cannot be made
                    pass
        name = filed[0] if filed is not None and len(filed) == 1 else supplier_named(typed, stored)
        return (note, gr.update(value=None), gr.update(choices=list(stored), value=name or None), state_of(name, stored, language_now),
                gr.update(visible=name in stored), key, notice_of(readable, strings) if columns else gr.update())

    def prices_removed(supplier_now: str | None, language_now: str, asked_for: str | None) -> tuple:
        """"Ja, weghalen", under the question that "Inkoopprijzen van deze leverancier weghalen" asks (remove_asked): the stored
        article prices of the supplier the question named (asked_for) and the columns kept for its price list taken away
        (remove_stored), whole or not at all, and nothing else: no row of the list "In Exact invoeren" changes. A press without an
        open question or whose supplier field names another supplier than asked_for is refused without removing anything. It gives
        (the note, the supplier, the state of its stored prices, the part of the price list, the table emptied, the list's note, the
        press inactive, no view kept, the notice): after a removal no supplier is chosen, and the note names the supplier removed as
        it was stored. For a name the aid holds no prices of, the note is the tab's own sentence for that and nothing else changes;
        an error says so in the note. The note is that of the export, as before the question was asked; removal_shown, chained after
        this press, moves it right under the supplier's row."""
        strings = STRINGS[language_now]
        typed = (supplier_now or "").strip()
        if not asked_for or not typed or not is_supplier_name(typed) or supplier_named(typed, [asked_for]) != asked_for:
            return (strings["pricelist_remove_changed"], *[gr.update()] * 8)
        try:
            name = remove_stored(cases_root, asked_for)
        except Exception as error:
            return (strings["settings_failed"].format(code=type(error).__name__), *[gr.update()] * 8)
        if name is None:
            return (state_of(asked_for, {}, language_now), *[gr.update()] * 8)
        stored, readable = stored_now()
        return (strings["pricelist_removed"].format(supplier=_literal(name)), gr.update(choices=list(stored), value=None),
                state_of("", stored, language_now), gr.update(visible=False), *unviewed(language_now), notice_of(readable, strings))

    def remove_asked(supplier_now: str | None, language_now: str) -> tuple:
        """"Inkoopprijzen van deze leverancier weghalen": nothing is taken away yet, the tab only asks: (the row of the question right
        under the supplier's field, shown; the question, which says how many stored prices of which supplier go, by its stored name;
        the answer under that row, emptied; the stored supplier name kept in State for prices_removed). For no name, a name that is
        none and a name the aid holds no prices of, the row stays closed, the kept name is None, and the answer is the tab's own
        sentence for that; stored prices that cannot be read are named as such. Nothing is written."""
        strings = STRINGS[language_now]
        typed = (supplier_now or "").strip()
        try:
            stored = stored_prices(cases_root) if typed and is_supplier_name(typed) else {}
        except (OSError, ValueError):
            return gr.update(visible=False), "", strings["pricelist_stored_unreadable"], None
        name = supplier_named(typed, stored)
        if name not in stored:
            return gr.update(visible=False), "", state_of(typed, {}, language_now), None
        count = len(stored[name].prices)
        question = (strings["pricelist_remove_ask_one"].format(supplier=_literal(name)) if count == 1
                    else strings["pricelist_remove_ask"].format(n=count, supplier=_literal(name)))
        return gr.update(visible=True), question, "", name

    def remove_kept() -> tuple:
        """"Niet weghalen", or another supplier chosen or typed: the row of the question closed and the asked supplier cleared, so
        that "Ja, weghalen" never takes away the prices of another supplier than the question named. Nothing is taken away, and the
        answer under the row stays."""
        return gr.update(visible=False), None

    def removal_shown(note: str | None) -> tuple:
        """After "Ja, weghalen" (prices_removed, which gives its sentence as the note of the export, as it always did): (the row of the
        question closed; that sentence right under the supplier's row, where the buyer pressed; the note of the export, far lower on
        the tab, emptied; the asked supplier cleared)."""
        return gr.update(visible=False), note or "", "", None

    def removal_relabelled(language_now: str) -> tuple:
        """The page's language switched: the row of the question closed, the question and the answer under the row emptied, as
        pricelist_relabel empties the tab's notes, "Ja, weghalen" and "Niet weghalen" in that language, and the asked supplier
        cleared."""
        strings = STRINGS[language_now]
        return (gr.update(visible=False), "", gr.update(value=strings["pricelist_remove_yes"]), gr.update(value=strings["pricelist_remove_no"]),
                "", None)

    def pricelist_file_chosen(list_now: str | None, supplier_now: str | None, language_now: str, detailed=False) -> tuple:
        """A price list chosen, or taken away: (the five column fields filled for it, the table emptied, the note, the press inactive,
        no view kept). A list that the tab refuses is named by its sentence."""
        filled, refusal = fields(list_now, supplier_named(supplier_now, stored_now()[0]), language_now, detailed)
        return (*filled, *unviewed(language_now, refusal))

    def pricelist_column_chosen() -> tuple:
        """A column field changed by the buyer: the press is inactive and no view is kept, until the list is viewed again, and a kept list that was
        opened is no longer put back (pricelist_restored)."""
        return gr.update(interactive=False), None, None

    def pricelist_buttons_gone(viewed) -> tuple:
        """The view kept is dropped, by a field, the list, the supplier or the language: "Vergelijk per ..." and "Onthoud deze lijst", which work from it,
        go with it. A view shows them (pricelist_after_view)."""
        if isinstance(viewed, dict) and viewed.get("start"):
            return gr.update(), gr.update()
        return gr.update(visible=False), gr.update(visible=False)

    def judged(list_now: str | None, supplier_now: str | None, chosen: tuple, language_now: str, options=None) -> tuple:
        """What a view and a press work from, or the note that says why there is nothing to view: (a _Judged: the supplier by its
        stored name, the column map of the form, the supplier's current prices, when its export was stored, the articles that
        another supplier holds too, by its stored prices or by an open change on the list "In Exact invoeren", with those
        suppliers' names, the import's result with nothing written, the look ahead that the result was made with, and the
        articles of which a row kept off the list leaves an older price of this supplier on the list; None), or (None, the note). The
        note is: a name that is no supplier's name; no supplier chosen; no stored prices of the supplier; no list chosen; a list
        that the tab refuses; a column field that is missing or chosen twice; or the class of any other error."""
        strings = STRINGS[language_now]
        if not is_supplier_name(supplier_now):
            return None, strings["pricelist_refused:name"]
        stored = stored_now()[0]
        name = supplier_named(supplier_now, stored)
        try:
            current, stored_at = current_prices(cases_root, name) if name else ({}, None)
            if stored_at is None:
                return None, pricelist_page.state_line(_literal(name), None, language_now)
            if not list_now:
                return None, strings["files_choose_first"]
            path = Path(list_now)
            pricelist_page.list_titles(path, options)
            columns, problems = pricelist_page.column_map(dict(zip(columns_of, chosen)), language_now, _literal)
            if columns is None:
                return None, " ".join(problems)
            pricelist_page.checked_columns(path, columns, options)
            on_the_list = pricelist_page.listed(cases_root, stored_at)
            shared = with_others(also_held(stored, name), others_asking(on_the_list.asked, name, cases_root))
            result = pricelist_page.preview(path, name, current, columns, live.now().clock(), shared, on_the_list.after, options)
            older = pricelist_page.older_asked(result, name, on_the_list.asked)
            return _Judged(name, columns, current, stored_at, shared, result, on_the_list.after, older), None
        except (pricelist_page.ListRefused, ExportRefused) as refused:
            return None, pricelist_page.refusal_text(refused, _literal(Path(list_now).name), language_now, _literal)
        except Exception as error:
            return None, strings["settings_failed"].format(code=type(error).__name__)

    def view_of(list_now: str, found: _Judged, options=None) -> dict:
        """What a view showed, as the page keeps it: the upload, the supplier, the columns, the supplier's current prices, what the
        list would change (pricelist_page.plan), which holds the rows that the tab's own check keeps off the list by their reason,
        and the other suppliers that the table named for the rows kept off as shared."""
        plan = pricelist_page.plan(found.result)
        seen = {"upload": _upload_key(list_now), "supplier": found.name, "columns": found.columns, "current": found.current, "plan": plan,
                "shared": {row[0]: found.shared.get(row[0], []) for row in plan if row[1:] == [pricelist_page.SHARED]}}
        if options is not None and options != pricelist_page.ListOptions():      # a view made with the buyer's other choices belongs to them
            seen["options"] = list(options)
        return seen

    def simple_shown(list_now: str | None, supplier_now: str | None, *values, options=None) -> tuple:
        """"Bekijken": the price list compared with the supplier's current prices, with nothing written anywhere: (the table, the count
        line, the press active, the view kept), or the table emptied and the note of why there is nothing to view. The count line is
        followed by the line of the articles that Exact does not know and the warning of an older price, when there are such."""
        *chosen, language_now = values
        found, note = judged(list_now, supplier_now, tuple(chosen), language_now, options)
        if found is None:
            return unviewed(language_now, note)
        left = [code for code, reason in found.result.skipped if reason == "unknown price basis"]
        try:
            per = pr.per_other_line(pr.per_other_rows(Path(list_now), found.columns, options, left), language_now) if left else ""
        except Exception:                                # a sentence that only shows: nothing extra when it cannot be made
            per = ""
        lines = [pricelist_page.count_line(found.result, language_now), per, pricelist_page.unknown_line(found.result, language_now, _literal),
                 pricelist_page.older_line(found.older, language_now, _literal)]
        return (table_of(pricelist_page.shown(found.result, found.current, language_now, found.shared), language_now),
                " ".join(line for line in lines if line), gr.update(interactive=True), view_of(list_now, found, options))

    def simple_carried_out(list_now: str | None, supplier_now: str | None, *values, options=None) -> tuple:
        """"Op de lijst In Exact invoeren zetten": the view that the page showed carried out (pricelist_page.carry_out), and the
        list's columns kept for the supplier beside the stored article prices (keep_columns): (the table, the note, the press
        inactive, no view kept). Without a view nothing happens, the note and the table included: one view is carried out once.
        When the list, the supplier, the columns, the supplier's current prices or what the list would change is no longer what the
        view showed, nothing is carried out and the note says to view the list again. After the press the table says what became
        of each row: a change that could not be prepared reads "niet gelukt", and the note names the articles of those rows. When
        the price list's own write log could not be written, the changes stand on the list all the same: the table is shown, the
        columns are kept, and the note says after the count line that the aid cannot put these changes back itself. When the
        columns could not be kept, the note says so after the count line. The note ends as the view's line does, with the articles
        that Exact does not know and the warning of an older price. The settings file is never written."""
        *chosen, viewed, language_now = values
        strings = STRINGS[language_now]
        if not isinstance(viewed, dict):
            return gr.update(), gr.update(), gr.update(interactive=False), None
        found, _ = judged(list_now, supplier_now, tuple(chosen), language_now, options)
        if found is None or view_of(list_now, found, options) != viewed:
            return gr.update(), strings["pricelist_changed"], gr.update(interactive=False), None
        now = live.now().clock()                         # the moment of the press: the case id of its changes and its record
        try:
            try:
                done, logged = pricelist_page.carry_out(Path(list_now), found.name, found.current, found.columns, cases_root,
                                                        now, found.shared, found.stored_at, found.after, options), True
            except pricelist_page.LogNotWritten as lost:     # the changes are on the list; only the list's own log is not written
                done, logged = lost.result, False
            on_the_list = pricelist_page.on_list(done, cases_root)
            notes = [pricelist_page.carried_line(on_the_list, language_now)]
            notes += [line for line in [pricelist_page.not_prepared_line(done, language_now, _literal)] if line]
            notes += [] if logged else [strings["pricelist_log_lost"]]
        except Exception as error:
            return gr.update(), strings["settings_failed"].format(code=type(error).__name__), gr.update(interactive=False), None
        try:
            keep_columns(cases_root, found.name, found.columns)
        except Exception:                                # the changes are on the list; only the columns were not kept
            notes.append(strings["pricelist_columns_lost"])
        table = table_of(pricelist_page.shown(done, found.current, language_now, found.shared), language_now)
        try:                                             # the comparison saved and logged, also one that put nothing on the list
            note_compared(cases_root, found.name, Path(list_now), found.columns, done, on_the_list, table["headers"], table["data"], now)
        except Exception:                                # the changes are on the list; only the record was not written
            notes.append(strings["pricelist_record_lost"])
        notes += [line for line in [pricelist_page.unknown_line(done, language_now, _literal),
                                    pricelist_page.older_line(found.older, language_now, _literal)] if line]
        return table, " ".join(notes), gr.update(interactive=False), None

    def review_prices(list_now, supplier_now, chosen, lang, prior=None, options=None):
        """The price list compared with the supplier's export in full (price_review.inspect_list): (the table, the note, the view).
        The codes of the export are read from the supplier's stored prices on disk, so this works right after a start of the page.
        A spreadsheet needs its columns pointed out, as the plain comparison does; a PDF has none to point out. `prior` is the view
        that is being carried out, whose reading is taken again. A list or a column that the tab refuses raises as it does for the
        plain comparison, and anything the buyer must read is a LookupError with its sentence."""
        if not list_now:
            raise LookupError(STRINGS[lang]["files_choose_first"])
        held, _ = stored_now()
        vendor = supplier_named(supplier_now, held)
        columns = {"price": chosen[1]} if chosen[1] else {}      # of a PDF only the price column, when it has more than one
        if not pr.pdf(list_now):
            pricelist_page.list_titles(Path(list_now), options)
            columns, problems = pricelist_page.column_map(dict(zip(columns_of, chosen)), lang, _literal)
            if columns is None:
                raise LookupError(" ".join(problems))
            pricelist_page.checked_columns(Path(list_now), columns, options)
        return pr.inspect_list(Path(list_now), vendor, held, columns, cases_root, live.now().clock(), lang,
                               settings=pr.read_setting(live, lang), keys=_keys, preview_state=prior, options=options)

    def pricelist_shown(*now) -> tuple:
        """"Bekijken", or an answer to a question above the table: the comparison (list_viewed), and what stood in the fields when it began with the
        comparison itself (pricelist_still)."""
        made = list_viewed(*now)
        return (*made, (in_fields(now), copied(made)))

    def copied(made: tuple) -> tuple:
        """A comparison to keep or to show again: showing one takes its dicts apart."""
        return tuple(dict(one) if isinstance(one, dict) else one for one in made)

    def in_fields(now: tuple) -> tuple:
        """The list, the supplier, the columns, the language and every choice, as two moments are compared (pricelist_still)."""
        return tuple(str(one or "").strip() for one in now)

    def list_viewed(list_now, supplier_now, code, price, basis, start, end, lang, detailed=False, *extras):
        """The plain comparison of a spreadsheet (simple_shown) while "Valuta en ontbrekende artikelen controleren" is
        off, else the full comparison (review_prices), which a PDF always gets: (the table, the note, the press inactive until
        something is chosen, the view kept), or the table emptied and the sentence of why there is nothing to view."""
        chosen = (code, price, basis, start, end)
        try:
            options = options_of(extras, lang)
        except LookupError as error:
            return unviewed(lang, str(error))
        if list_now and pr.pdf(list_now):                # a list on paper is read here, before its price columns are looked for
            try:                                         # without pr.LOCK: the tab "In Exact invoeren" does not wait for a scan of twenty pages
                pr.scan_made(Path(list_now), pr.read_setting(live, lang), cases_root, lang)
            except LookupError as error:
                return unviewed(lang, str(error))
        if first_ask := tiers_first(list_now, supplier_now, chosen, options, STRINGS[lang]):
            return unviewed(lang, first_ask)
        if not detailed and not pr.pdf(list_now) and not full_only(options) and not says_more(list_now, price, options):
            return simple_shown(list_now, supplier_now, *chosen, lang, options=options)
        try:
            with pr.LOCK:
                result, message, state = review_prices(list_now, supplier_now, chosen, lang, None, options)
            return result, message, gr.update(interactive=False), state
        except (pricelist_page.ListRefused, ExportRefused) as refused:
            reason = pricelist_page.refusal_text(refused, _literal(Path(list_now).name), lang, _literal)
        except LookupError as error:
            reason = str(error) if type(error) is LookupError else pr.bad(list_now, lang)
        except Exception as error:
            reason = pr.bad(list_now, lang) if pr.pdf(list_now) else STRINGS[lang]["settings_failed"].format(code=type(error).__name__)
        return unviewed(lang, reason)

    def pricelist_still(began, emptied, *now) -> tuple:
        """After a comparison: whether what stood in the fields when it began (in_fields) still stands there. One that ended after a field changed is not
        shown: its prices would stand under another choice. (the table, the note, the press, the view kept, whether this check emptied the table).
        When the check before this one did (`emptied`), the comparison is shown again: the page can show the answers of two steps in another order
        than they were given, so that the late one empties the table under a comparison that came after it."""
        if began is None:
            return (gr.update(),) * 5
        fields_then, made = began
        if fields_then == in_fields(now):
            return (*(copied(made) if emptied else (gr.update(),) * 4), False)
        return (*unviewed(now[7], STRINGS[now[7]]["pricelist_view_late"]), True)

    def pricelist_carried_out(list_now, supplier_now, code, price, basis, start, end, prior, lang,
                              picks=None, checks=None, approved=False, *extras):
        """"Op de lijst In Exact invoeren zetten": the view of the plain comparison carried out as before (simple_carried_out), or of
        the full comparison the price changes that the buyer ticked and approved and the tasks that the buyer ticked
        (price_review.prepare): (the table, the note, the press inactive, no view kept). Without a view nothing happens. The list
        is compared again first, and when that no longer gives the view, nothing is carried out and the note says to view the
        list again."""
        chosen = (code, price, basis, start, end)
        try:
            options = options_of(extras, lang)
        except LookupError as error:
            return unviewed(lang, str(error))
        if isinstance(prior, dict) and "plan" in prior and not pr.pdf(list_now):
            return simple_carried_out(list_now, supplier_now, *chosen, prior, lang, options=options)
        if not isinstance(prior, dict):
            return gr.update(), gr.update(), gr.update(interactive=False), None
        try:
            with pr.LOCK:
                _, _, state = review_prices(list_now, supplier_now, chosen, lang, prior, options)
                if state != prior:
                    return unviewed(lang, STRINGS[lang]["pricelist_changed"])
                result, message = pr.prepare(Path(list_now), cases_root, state, picks or [], checks or [], approved,
                                             live.now().clock(), lang, keep_copy=bool(live.settings().keep_pricelist_copy))
            return result, message, gr.update(interactive=False), None
        except LookupError as error:                     # a sentence for the buyer, such as settings that changed since the view
            return unviewed(lang, str(error) if type(error) is LookupError else STRINGS[lang]["pricelist_changed"])
        except Exception as error:
            return unviewed(lang, STRINGS[lang]["settings_failed"].format(code=type(error).__name__) + " "
                            + STRINGS[lang]["pricelist_changed"])

    def options_enabled(state, picks, checks, approved):
        """Whether "Op de lijst In Exact invoeren zetten" is active for a view of the full comparison: something is ticked, every
        tick is a choice of the view, and ticked price changes carry the buyer's approval."""
        if not state or "eligible" not in state:
            return gr.update(interactive=False)
        valid = (bool(picks or checks) and (not picks or approved) and set(picks or []) <= set(state["eligible"])
                 and set(checks or []) <= set(state["checks"]))
        return gr.update(interactive=bool(valid))

    def toggle_controls(path):
        """A PDF has no columns to point out: the row of the column fields, its hint, the line of the price column and the tick
        box of the full comparison are hidden while the list chosen is a PDF."""
        return tuple(gr.update(visible=not pr.pdf(path)) for _ in range(4))

    def pricelist_mode_relabelled(lang):
        """The page's language switched: the tick box of the full comparison in that language."""
        return gr.update(label=modes[lang])

    def pricelist_choices_shown(state, lang, show_all=False):
        """A view arrived or went: what it offers to choose (price_review.choices), the tasks' tick boxes with their count, and
        the row of "Alles selecteren" and "Selectie wissen" above them, shown while the view has a task."""
        updates = list(pr.choices(gr, state, lang, show_all))
        total = len((state or {}).get("checks", {}))
        dutch = lang == "nl"
        drawn = len(updates[2]["choices"])                    # what is drawn is what "Alles selecteren" ticks
        updates[2]["label"] = ("Ontbrekende artikelen en prijzen" if dutch else "Missing items and prices") + (
            f" ({drawn} van {total})" if dutch else f" ({drawn} of {total})") if drawn < total else (
            ("Ontbrekende artikelen en prijzen" if dutch else "Missing items and prices") + f" ({total})")
        return (*updates, gr.update(visible=bool(total)),
                gr.update(value=f"Alles selecteren ({drawn})" if dutch else f"Select all ({drawn})"),
                gr.update(value="Selectie wissen" if dutch else "Clear selection"))

    def pricelist_tasks_ticked(state, picks, approved, every, show_all=False):
        """"Alles selecteren" or "Selectie wissen" above the tasks: every task of the view ticked, or none, and the press active
        as options_enabled says."""
        if not state or "checks" not in state:
            return [], gr.update(interactive=False)
        ticked = (pr.ordered_checks(state) if show_all else pr.ordered_checks(state)[:pr.TASKS_DRAWN]) if every else []
        return ticked, options_enabled(state, picks, ticked, approved)

    def pricelist_tasks_all(state, picks, approved, show_all=False):
        return pricelist_tasks_ticked(state, picks, approved, True, show_all)

    def pricelist_more_tasks(state, lang) -> tuple:
        """A new view: the button that shows the tasks beyond the first hundred, with their number, shown only while there are some,
        and the flag that all are drawn reset."""
        rest = max(0, len((state or {}).get("checks", {})) - pr.TASKS_DRAWN)
        return gr.update(visible=bool(rest), value=STRINGS[lang]["pricelist_tasks_more"].format(n=rest)), False

    def pricelist_tasks_expanded(state, lang) -> tuple:
        """"Toon nog n taken": every task of the view drawn (the tick boxes with all choices), the button gone, the flag set."""
        updates = list(pr.choices(gr, state, lang, True))
        total = len((state or {}).get("checks", {}))
        updates[2]["label"] = ("Ontbrekende artikelen en prijzen" if lang == "nl" else "Missing items and prices") + f" ({total})"
        return (updates[2], gr.update(visible=False), True,
                gr.update(value=f"Alles selecteren ({total})" if lang == "nl" else f"Select all ({total})"))

    def pricelist_tasks_none(state, picks, approved):
        return pricelist_tasks_ticked(state, picks, approved, False)

    def pricelist_prices_all(state):
        """"Alle prijswijzigingen kiezen": every price change of the view ticked, the approval left to the buyer."""
        return list((state or {}).get("eligible", {})), False, gr.update(interactive=False)

    def pricelist_prices_ticked(state, picks, checks):
        """A price change ticked or unticked: the approval is asked again, so the press waits for it."""
        return False, options_enabled(state, picks, checks, False)

    def pricelist_table_shown(data, language_now: str) -> tuple:
        """The comparison table changed or opened: show the table while it holds rows, or the empty-state line in its place."""
        has_rows = _table_has_rows(data)
        return (gr.update(visible=has_rows),
                gr.update(value=STRINGS[language_now]["pricelist_table_empty"], visible=not has_rows))

    def pricelist_record_shown(language_now: str) -> dict:
        """The block above the supplier (pricelist_page.record_text): the price lists whose prices still wait on the list "In Exact
        invoeren", the suppliers with purchase prices that have no price list put on the list this year, and the comparisons saved
        last; hidden when it has nothing to say, and when its files cannot be read."""
        try:
            text = pricelist_page.record_text(cases_root, live.now().clock(), language_now, _literal)
        except Exception:
            text = ""
        return gr.update(value=text, visible=bool(text))

    def pricelist_tier_shown(supplier_now: str | None, language_now: str) -> str:
        """The line under the column fields (pricelist_page.tier_line): the price column kept for the supplier chosen, by its name as
        the columns are kept for it, else as its purchase prices are stored; "" for no supplier and for a name that is none."""
        typed = (supplier_now or "").strip()
        if not typed or not is_supplier_name(typed):
            return ""
        try:
            kept = kept_columns(cases_root)
        except OSError:                                  # the kept columns are a help: without them none is kept
            kept = {}
        name = supplier_named(typed, kept)
        if name not in kept:
            name = supplier_named(typed, stored_now()[0])
        return pricelist_page.tier_line(name, (kept.get(name) or {}).get("price"), language_now, _literal)

    def pricelist_relabel(language_now: str, supplier_now: str | None, list_now: str | None) -> tuple:
        """The page's language switched: the tab in that language, with the supplier and the files kept; the notes and the table are
        emptied and no view is kept, for "Bekijken" to compare the list again in that language."""
        strings = STRINGS[language_now]
        stored, readable = stored_now()
        name = supplier_named(supplier_now, stored)
        unset = not live.settings().article_columns
        notice_now = gr.update(value=strings["pricelist_unset"], visible=True) if unset else notice_of(readable, strings)
        try:
            titles = pricelist_page.list_titles(Path(list_now)) if list_now else []
        except Exception:
            titles = None                                # a list that the tab refuses: the fields as they are
        several = bool(titles and tiers_asked(list_now, name, ("",) * 5, None).columns)       # the empty choice of the price asks, as before the switch
        labelled = [gr.update(label=strings[f"pricelist_column:{column}"], **({} if titles is None else {
            "choices": offered(titles, strings, (), *(["pricelist_tier:open"] if several and column == "price" else []))}))
                    for column in columns_of]
        return (gr.update(label=strings["pricelist_tab"]), notice_now, strings["pricelist_intro"],
                gr.update(label=strings["pricelist_supplier"], info=strings["pricelist_supplier_help"]),
                gr.update(value=strings["pricelist_remove"]), state_of(name, stored, language_now),
                gr.update(label=strings["pricelist_export"]), gr.update(value=strings["pricelist_file_prices"]), "",
                gr.update(label=strings["pricelist_list"]), *labelled, strings["pricelist_columns_hint"],
                gr.update(value=strings["pricelist_view"]),
                gr.update(value=strings["pricelist_table_empty"], visible=True),
                table_of([], language_now), "",
                gr.update(value=strings["pricelist_carry_out"], interactive=False), None)

    no_extras = ("",) * 10                           # the fields under "Meer keuzes" for a list just chosen: nothing of the last one counts

    def pricelist_options_offered(list_now, supplier_now, language_now, detailed=False, *extras) -> tuple:
        """After a list was chosen, or the row of its titles or its sheet was named: the way out of what the tab refuses, and the
        column fields for the choices made. (the five column fields, the row of the titles, the sheet, "Meer keuzes" open or not,
        the columns for the quantity and for the discount, the note, the note of "Onthoud deze lijst", the two days of the list and the days
        that the page put there: days_kept). A list with its titles in a later row is refused with the row
        it seems to stand in, which fills the field "Kolomtitels staan in rij"; a workbook with several sheets with the dropdown of
        their names; a PDF and a list that cannot be read leave everything as it is. A row of titles that was found is taken at
        once, so that the fields are filled and "Bekijken" compares (titles_found)."""
        same = [gr.update()] * 15
        if not list_now or pr.pdf(list_now):
            if list_now:                                 # a PDF has no fields of its own: what the last list left in them would count for it unseen
                none = gr.update(choices=offered([], STRINGS[language_now]), value="")
                return (*same[:8], none, none, *same[10:12], *days_kept(list_now, "", None, extras or no_extras))
            return tuple(same)
        strings = STRINGS[language_now]
        path = Path(list_now)
        try:
            options = options_known(extras, language_now)
        except LookupError as error:
            return (*same[:7], gr.update(open=True), *same[8:10], str(error), *same[11:])
        try:
            titles, options, later = titles_found(path, options)
        except (pricelist_page.ListRefused, ExportRefused) as refused:
            emptied = [gr.update(choices=offered([], strings), value="") for _ in columns_of]
            note_now = pricelist_page.refusal_text(refused, _literal(path.name), language_now, _literal)
            if not isinstance(refused, pricelist_page.ListRefused):
                return (*emptied, *same[5:10], note_now, *same[11:])
            header = gr.update()
            sheet_update = gr.update(choices=refused.names, value=None, visible=True) if refused.reason == "sheets" else gr.update()
            wanted = refused.reason in ("title_row_none", "heading", "sheets")
            return (*emptied, header, sheet_update, gr.update(open=True) if wanted else gr.update(), *same[8:10], note_now, *same[11:])
        except Exception:
            return tuple(same)
        filled, _ = fields(list_now, supplier_named(supplier_now, stored_now()[0]), language_now, detailed, options)
        header, opened_now, told = gr.update(), gr.update(), "" if extras else gr.update()       # a refusal of before the row or the sheet was named is over
        if later is not None:                            # the row found is put in its field, and the note says so
            header, opened_now = gr.update(value=str(later.row)), gr.update(open=True)
            told = pricelist_page.refusal_text(later, _literal(path.name), language_now, _literal)
        return (*filled, header, gr.update(visible=options.sheet is not None), opened_now,
                gr.update(choices=offered(titles, strings), value=""), gr.update(choices=offered(titles, strings), value=""), told, gr.update(),
                *days_kept(list_now, filled[1].get("value", ""), options, extras or no_extras))

    def pricelist_sheet_chosen(list_now, supplier_now, language_now, detailed=False, *extras) -> tuple:
        """A sheet was chosen: as pricelist_options_offered, without the row of titles that stood in its field, which was a row of
        another sheet; the field is emptied or filled with the row found on this one."""
        out = list(pricelist_options_offered(list_now, supplier_now, language_now, detailed, "", *extras[1:]))
        if "value" not in out[5]:
            out[5] = gr.update(value="")
        return tuple(out)

    def pricelist_list_options(list_now, supplier_now, language_now, detailed=False) -> tuple:
        """A new list was chosen: what the buyer chose besides the columns for the last list is emptied, and the list is offered
        its way out as pricelist_options_offered does (with the row of its titles filled in when they are not in the first row)."""
        out = list(pricelist_options_offered(list_now, supplier_now, language_now, detailed))
        if "value" not in out[5]:
            out[5] = gr.update(value="")
        if "choices" not in out[6]:
            out[6] = gr.update(value=None, visible=False)
        out[7] = gr.update(open=False) if "open" not in out[7] else out[7]
        if "value" not in out[12]:                       # a list that waits for its sheet or its row, or none: the days of the last one do not count for it
            out[12:15] = [gr.update(value=""), gr.update(value=""), ("", "")]
        return (*out, "", "", "")

    def per_kept(supplier_now: str | None) -> bool:
        """Whether the supplier's last list was converted to prices per piece: the tick kept with the columns."""
        try:
            kept = kept_columns(cases_root)
        except OSError:                                  # the kept columns are a help: without them nothing is remembered
            return False
        return (kept.get(supplier_named(supplier_now, kept)) or {}).get("per_piece") == "1"

    def pricelist_per_kept(list_now, supplier_now, basis_title) -> dict:
        """A list or a supplier was chosen: the tick of the conversion as it was for the supplier's last list, offered with a column for
        the basis or with the tick on; hidden without a spreadsheet."""
        sheet_chosen = bool(list_now) and not pr.pdf(list_now)
        value = per_kept(supplier_now)
        return gr.update(value=value, visible=sheet_chosen and bool(basis_title or value))

    def pricelist_per_offered(list_now, supplier_now, basis_title, value, viewed) -> dict:
        """The column for the basis changed, or a view came: the tick of the conversion offered while a column for the basis is pointed
        out, while it is on, or when the view left rows out for their basis."""
        left = isinstance(viewed, dict) and bool(viewed.get("per_other"))
        return gr.update(visible=bool(list_now) and not pr.pdf(list_now) and bool(basis_title or value or left))

    def pricelist_per_opened(viewed) -> dict:
        """After a view that left rows out for their basis, "Meer keuzes" opens: the note names the tick in it."""
        return gr.update(open=True) if isinstance(viewed, dict) and viewed.get("per_other") else gr.update()

    def pricelist_more_relabelled(language_now: str) -> tuple:
        """The page's language switched: the labels of the fields under "Meer keuzes" and of its buttons."""
        strings = STRINGS[language_now]
        return (gr.update(label=strings["pricelist_more"]), gr.update(label=strings["pricelist_o:header"]),
                gr.update(label=strings["pricelist_o:sheet"]), gr.update(label=strings["pricelist_o:quantity"]),
                gr.update(label=strings["pricelist_o:at_quantity"]), gr.update(label=strings["pricelist_o:discount"]),
                gr.update(label=strings["pricelist_o:fixed"]), gr.update(label=strings["pricelist_o:compare_on"]),
                gr.update(value=strings["pricelist_remember"]), gr.update(value=strings["pricelist_open_waiting"]),
                gr.update(label=strings["pricelist_o:per_piece"]), gr.update(label=strings["pricelist_o:list_from"]),
                gr.update(label=strings["pricelist_o:list_to"]),
                gr.update(label=strings["pricelist_o:discount_choice"], choices=discount_choices(strings)))

    def pricelist_after_view(list_now, language_now, viewed, *extras) -> tuple:
        """After "Bekijken": (the row of the titles, the sheet, "Meer keuzes", "Vergelijk per ...", "Onthoud deze lijst", the note of
        the last). A view that was refused for the place of the titles or for several sheets fills what the buyer can do (as
        pricelist_options_offered); a view of a list with prices that start later offers to compare for that day and to remember the
        list."""
        strings = STRINGS[language_now]
        hidden = (gr.update(visible=False), gr.update(visible=False))
        if isinstance(viewed, dict):
            start = viewed.get("start")
            if start:
                day = date.fromisoformat(start).strftime("%d-%m-%Y")
                return (gr.update(), gr.update(), gr.update(), gr.update(visible=True, value=strings["pricelist_compare_day"].format(day=day)),
                        gr.update(visible=True, value=strings["pricelist_remember"]), "")
            return (gr.update(), gr.update(), gr.update(), *hidden, "")
        try:
            options = options_of(extras, language_now)
            if list_now and not pr.pdf(list_now):
                pricelist_page.list_table(Path(list_now), options)
        except pricelist_page.ListRefused as refused:
            header = gr.update(value=str(refused.row)) if refused.reason == "title_row" else gr.update()
            sheet_update = gr.update(choices=refused.names, value=None, visible=True) if refused.reason == "sheets" else gr.update()
            return (header, sheet_update, gr.update(open=True), *hidden, "")
        except Exception:
            pass
        return (gr.update(), gr.update(), gr.update(), *hidden, "")

    def pricelist_compare_day_set(viewed, language_now: str) -> str:
        """"Vergelijk per ...": the field "Vergelijken per" set to the start day of the list that the view found (dd-mm-yyyy)."""
        start = (viewed or {}).get("start") if isinstance(viewed, dict) else None
        return date.fromisoformat(start).strftime("%d-%m-%Y") if start else ""

    def pricelist_remembered(list_now, supplier_now, viewed, language_now: str, *shown_now) -> str:
        """"Onthoud deze lijst": a copy of the list kept in the aid's own folder until the day its prices start (list_files.remember_list);
        the note says on which day the block above the supplier names it. Without a view that has a start day nothing is kept."""
        strings = STRINGS[language_now]
        start = (viewed or {}).get("start") if isinstance(viewed, dict) else None
        if not start or not list_now:
            return ""
        try:
            name = supplier_named(supplier_now, stored_now()[0])
            choices = list(shown_now) if len(shown_now) == len(remembered) else None
            list_files.remember_list(cases_root, name, Path(list_now), start, live.now().clock(),
                                     None if choices is None else dict(zip(remembered, choices), _file=Path(list_now).name, _asked=True))
        except Exception as error:
            return strings["settings_failed"].format(code=type(error).__name__)
        return strings["pricelist_remembered"].format(day=date.fromisoformat(start).strftime("%d-%m-%Y"))

    def pricelist_waiting_shown(language_now: str) -> dict:
        """"Open de lijst die klaarstaat": shown while a remembered list has reached its start day."""
        try:
            waits = list_files.waiting(cases_root, live.now().clock().date())
        except Exception:
            waits = []
        return gr.update(visible=bool(waits), value=STRINGS[language_now]["pricelist_open_waiting"])

    remembered = ("item_code", "price", "basis", "valid_from", "valid_to", "detailed", "header_row", "sheet", "quantity", "at_quantity",
                  "discount", "fixed_discount", "compare_on", "per_piece", "list_from", "list_to",
                  "discount_choice")   # the fields a remembered list keeps

    def pricelist_reopened(supplier_now: str | None) -> tuple:
        """"Open de lijst die klaarstaat": the copy of the first list that waits (that of the supplier chosen when it has one) put
        into the field of the list, with its supplier, and the columns and choices it was remembered with, for the step after the
        fields were filled (pricelist_restored); the usual press of "Bekijken" follows."""
        try:
            waits = list_files.waiting(cases_root, live.now().clock().date())
            typed = supplier_named(supplier_now, [one.supplier for one in waits])
            one = next((one for one in waits if one.supplier == typed), waits[0])
            return (_served(cases_root / one.copy, one.file), one.supplier,
                    {**one.choices, "_supplier": one.supplier, "_sha256": one.sha256} if one.choices else None)
        except Exception:
            return gr.update(), gr.update(), None

    def pricelist_restored(list_now, choices, supplier_now=None) -> tuple:
        """The columns and the choices of a remembered list put back into their fields, over what the list offered by itself; a list
        kept by an older version, and any list chosen by hand, leaves the fields as they are. Opening the list sets the list and the supplier,
        and each starts its own steps; both end with this one, so the choices are kept as long as that list and that supplier stand there.
        Once the buyer changed a field the choices are gone (pricelist_column_chosen): what was corrected is not put back.
        A list remembered before the assistant asked for the price column ("_asked") has a price that nobody chose: with more than
        one price column its field stays empty. Last but one: the days that the list itself gives for these choices (days_kept)."""
        same = [gr.update()] * (len(remembered) + 1)
        if not choices or not list_now or Path(list_now).name != choices.get("_file"):
            return (*same, None)
        if choices.get("_supplier") and supplier_named(supplier_now, [choices["_supplier"]]) != choices["_supplier"]:
            return (*same, choices)                      # the field of the supplier may still be on its way
        if choices.get("_sha256") and sha256_file(Path(list_now)) != choices["_sha256"]:
            return (*same, None)
        if not choices.get("_asked"):
            chosen_then = tuple("" if column == "price" else choices.get(column) or "" for column in columns_of)
            kept_options = pricelist_page.ListOptions(header_row=int(choices["header_row"]) if str(choices.get("header_row") or "").isdigit() else None,
                                                      sheet=choices.get("sheet") or None)
            if tiers_asked(list_now, supplier_now, chosen_then, kept_options).columns:
                choices = {**choices, "price": ""}
        titles, options = [choices[field] for field in ("price", "quantity") if choices.get(field)] if pr.pdf(list_now) else [], None
        if not pr.pdf(list_now):
            options = pricelist_page.ListOptions(header_row=int(choices["header_row"]) if str(choices.get("header_row") or "").isdigit() else None,
                                                 sheet=choices.get("sheet") or None)
            try:
                titles = pricelist_page.list_titles(Path(list_now), options)
            except Exception:
                titles = []
        out = []
        for field in remembered:
            value = choices.get(field)
            if field in columns_of or field in ("quantity", "discount"):
                out.append(gr.update(choices=offered(titles, STRINGS["nl"]), value=value if value in titles else ""))
            elif field == "sheet":
                out.append(gr.update(value=value, choices=[value], visible=True) if value else gr.update())
            elif field == "discount_choice":
                out.append(gr.update(value=value or None, visible=bool(value)))
            elif field in ("detailed", "per_piece"):
                out.append(gr.update(value=bool(value)))
            else:
                out.append(gr.update(value=value or ""))
        return (*out, tuple(one["value"] for one in days_filled(list_now, choices.get("price"), options)), choices)

    def pricelist_setup_shown(language_now: str) -> dict:
        """Round 2 (plan of 4 December 2026, Task 5): "Instellen" beside the notice, shown while the columns of the export of articles
        are not set in the settings as they are now, which is when the notice says so; in the language."""
        try:
            unset = not live.settings().article_columns
        except Exception:
            unset = False
        return gr.update(visible=unset, value=STRINGS[language_now]["other_setup"])

    with gr.Row(elem_id="pricelist-empty"):           # round 2: the notice with "Instellen" beside it (pricelist_setup_shown)
        notice = gr.Markdown("", visible=False, elem_id="pricelist-notice")
        setup = gr.Button(first["other_setup"], visible=False, variant="primary", scale=0, min_width=120, elem_id="pricelist-setup")
    with gr.Column(visible=False, elem_id="pricelist-body") as body:
        # the merge of P27 into round 2: the introduction and P27's block of what waits under it stand together at the top of the right
        # column (pricelist-aside, OTHER_CSS), above the comparison, so that the steps at the left keep their place
        with gr.Column(elem_id="pricelist-aside"):
            intro = gr.Markdown(first["pricelist_intro"], elem_id="pricelist-intro")
            record = gr.Markdown("", visible=False, elem_id="pricelist-record", latex_delimiters=[])      # a name as it is
            open_waiting = gr.Button(first["pricelist_open_waiting"], visible=False, size="sm", elem_id="pricelist-open-waiting")
        with gr.Row():                               # the press that asks to take a supplier's stored prices away, beside its field
            supplier = gr.Dropdown(choices=[], value=None, label=first["pricelist_supplier"], info=first["pricelist_supplier_help"],
                                   allow_custom_value=True, elem_id="pricelist-supplier", scale=4)
            # small, at the width of its words (scale 0 and the page's style), level with the field
            remove = gr.Button(first["pricelist_remove"], elem_id="pricelist-remove", scale=0, variant="stop", size="sm")
        with gr.Row(visible=False, elem_id="pricelist-remove-confirm") as confirm:      # its question, shown by the press, and the answers
            with gr.Column(scale=4):
                ask = gr.Markdown("", elem_id="pricelist-remove-ask", latex_delimiters=[])                    # a name as it is
            yes_button = gr.Button(first["pricelist_remove_yes"], variant="stop", elem_id="pricelist-remove-yes", scale=1)
            no_button = gr.Button(first["pricelist_remove_no"], elem_id="pricelist-remove-no", scale=1)
        remove_note = gr.Markdown("", elem_id="pricelist-remove-note", elem_classes=["answer"], latex_delimiters=[])   # what a removal did
        state = gr.Markdown(first["pricelist_choose_supplier"], elem_id="pricelist-state", latex_delimiters=[])   # a name as it is
        with gr.Row(elem_id="pricelist-export-row"):     # round 2: the export's field with its button beside it, both low
            export = gr.File(label=first["pricelist_export"], type="filepath", elem_id="pricelist-export", height=64)  # any file: the tab names another type
            file_button = gr.Button(first["pricelist_file_prices"], interactive=False, elem_id="pricelist-file-prices")
        export_note = gr.Markdown("", elem_id="pricelist-export-note", elem_classes=["answer"], latex_delimiters=[])
        with gr.Column(visible=False, elem_id="pricelist-list-part") as list_part:
            list_file = gr.File(label=first["pricelist_list"], type="filepath", elem_id="pricelist-list", height=64)    # any file, as the export's
            with gr.Row(elem_id="pricelist-columns-row") as list_columns_row:
                chosen = [gr.Dropdown(choices=offered([], first), value="", label=first[f"pricelist_column:{column}"],
                                      elem_id=f"pricelist-column-{column}") for column in columns_of]
            hint = gr.Markdown(first["pricelist_columns_hint"], elem_id="pricelist-columns-hint")
            tier = gr.Markdown("", elem_id="pricelist-tier", latex_delimiters=[])                    # a name as it is
            # what the buyer may choose besides the columns, and the way out of what the tab refuses (price_review, pricelist_page)
            with gr.Accordion(first["pricelist_more"], open=False, elem_id="pricelist-more") as more:
                with gr.Row():
                    header_row = gr.Textbox(label=first["pricelist_o:header"], elem_id="pricelist-header-row", scale=1, min_width=120)
                    sheet_pick = gr.Dropdown(choices=[], value=None, label=first["pricelist_o:sheet"], visible=False, elem_id="pricelist-sheet",
                                             scale=2, min_width=150)
                    qty_col = gr.Dropdown(choices=offered([], first), value="", label=first["pricelist_o:quantity"], elem_id="pricelist-qty-col",
                                          scale=2, min_width=150)
                    at_qty = gr.Textbox(label=first["pricelist_o:at_quantity"], elem_id="pricelist-at-qty", scale=1, min_width=120)
                with gr.Row():
                    disc_col = gr.Dropdown(choices=offered([], first), value="", label=first["pricelist_o:discount"], elem_id="pricelist-disc-col",
                                           scale=2, min_width=150)
                    disc_fixed = gr.Textbox(label=first["pricelist_o:fixed"], elem_id="pricelist-disc-fixed", scale=1, min_width=120)
                    compare_on = gr.Textbox(label=first["pricelist_o:compare_on"], elem_id="pricelist-compare-on", scale=1, min_width=120,
                                            placeholder="01-01-2027")
                with gr.Row():                          # the days of the list as a whole, filled with what the list says
                    list_from = gr.Textbox(label=first["pricelist_o:list_from"], elem_id="pricelist-list-from", scale=1, min_width=150,
                                           placeholder="01-01-2027")
                    list_to = gr.Textbox(label=first["pricelist_o:list_to"], elem_id="pricelist-list-to", scale=1, min_width=150,
                                         placeholder="31-12-2027")
                per_piece = gr.Checkbox(value=False, label=first["pricelist_o:per_piece"], visible=False, elem_id="pricelist-per-piece")
            extras = [header_row, sheet_pick, qty_col, at_qty, disc_col, disc_fixed, compare_on, per_piece, list_from, list_to]
            modes = {"nl": "Valuta en ontbrekende artikelen controleren (uitzetten bij gelijke valuta en artikelcodes)",
                     "en": "Check currencies and missing items (turn off for matching currencies and item codes)"}
            detailed = gr.Checkbox(value=True, label=modes["nl"], elem_id="list-detailed")
            view = gr.Button(first["pricelist_view"], elem_id="pricelist-view")
            # what a view of the full comparison offers to choose (pricelist_choices_shown): the price changes with the buyer's
            # approval, and the tasks for the tab "In Exact invoeren", each one under the other
            with gr.Column(visible=False, elem_id="list-selection") as selection:
                all_prices = gr.Button("Alle prijswijzigingen kiezen", elem_id="list-all-prices", size="sm")
                selected_prices = gr.CheckboxGroup(choices=[], value=[], elem_id="list-selected-prices")
                confirmed = gr.Checkbox(value=False, elem_id="list-confirmed")
                more_tasks = gr.Button("", visible=False, size="sm", elem_id="missing-more")
                all_tasks_shown = gr.State(False)             # whether every task of the view is drawn (price_review.TASKS_DRAWN otherwise)
                with gr.Row(visible=False, elem_id="missing-tools") as missing_tools:
                    missing_all = gr.Button("Alles selecteren", elem_id="missing-all", min_width=130, scale=1)
                    missing_clear = gr.Button("Selectie wissen", elem_id="missing-clear", min_width=130, scale=1)
                selected_checks = gr.CheckboxGroup(choices=[], value=[], elem_id="list-selected-checks")
            with gr.Column(elem_id="pricelist-result"):  # round 2: the comparison in the right column (OTHER_CSS)
                tier_choice, quantity_choice = [gr.Radio(choices=[], value=None, label=first[f"pricelist_tier:{key}"].format(n=2), visible=False, elem_id=name)
                                                for key, name in (("ask", "pricelist-tier-choice"), ("ask_quantity", "pricelist-quantity-choice"))]
                discount_choice = gr.Radio(choices=discount_choices(first), value=None, label=first["pricelist_o:discount_choice"], visible=False,
                                           elem_id="pricelist-discount-choice")
                extras.append(discount_choice)
                table_empty = gr.Markdown(first["pricelist_table_empty"], visible=True, elem_id="pricelist-table-empty", elem_classes=["empty-line"])
                table = gr.Dataframe(value=table_of([], "nl"), visible=False, interactive=False, wrap=True, elem_id="pricelist-table",
                                     max_height=320, column_widths=["21%", "12%", "21%", "17%", "29%"])
                note = gr.Markdown("", elem_id="pricelist-note", elem_classes=["answer"], latex_delimiters=[])
                carry = gr.Button(first["pricelist_carry_out"], variant="primary", interactive=False, elem_id="pricelist-carry-out")
                with gr.Row():
                    compare_btn = gr.Button("", visible=False, size="sm", elem_id="pricelist-compare-day")
                    remember_btn = gr.Button(first["pricelist_remember"], visible=False, size="sm", elem_id="pricelist-remember")
                remember_note = gr.Markdown("", elem_id="pricelist-remember-note", elem_classes=["answer"], latex_delimiters=[])
    given = gr.State(None)                           # the upload of the export stored last: one press stores one export
    viewed = gr.State(None)                          # what the last view showed; None: there is no view to carry out
    reopened = gr.State(None)                        # the choices of a remembered list that is being opened
    began = gr.State(None)                           # what stood in the fields when the last comparison began, and that comparison
    emptied = gr.State(False)                        # whether the last check after a comparison emptied the table
    days_put = gr.State(("", ""))                    # the first and the last day of the list that the page itself put in their fields
    asked_remove = gr.State(None)                    # the stored supplier named in the open removal question, or None

    opened = gr.on(triggers=[app.load, pricelist_tab.select], fn=pricelist_opened, inputs=[supplier, language],
                   outputs=[notice, body, supplier, state, list_part])
    supplier.change(pricelist_supplier_chosen, inputs=[supplier, list_file, language, detailed],
                    outputs=[state, list_part, *chosen, table, note, carry, viewed])
    export.change(pricelist_export_chosen, inputs=export, outputs=file_button)
    filed = file_button.click(prices_filed, inputs=[export, supplier, language, given],
                              outputs=[export_note, export, supplier, state, list_part, given, notice])
    # the press beside the supplier's field asks only; "Ja, weghalen" takes the prices away, and its sentence stands under the row
    remove.click(remove_asked, inputs=[supplier, language], outputs=[confirm, ask, remove_note, asked_remove], show_progress="hidden")
    removed = yes_button.click(prices_removed, inputs=[supplier, language, asked_remove],
                               outputs=[export_note, supplier, state, list_part, table, note, carry, viewed, notice]).then(
        removal_shown, inputs=export_note, outputs=[confirm, remove_note, export_note, asked_remove], show_progress="hidden")
    gr.on(triggers=[no_button.click, supplier.change], fn=remove_kept, outputs=[confirm, asked_remove], show_progress="hidden")
    language.change(pricelist_mode_relabelled, inputs=language, outputs=detailed, show_progress="hidden", queue=False)
    list_file.change(toggle_controls, inputs=[list_file], outputs=[list_columns_row, hint, tier, detailed], queue=False, show_progress="hidden")
    viewed.change(pricelist_choices_shown, inputs=[viewed, language],
                  outputs=[selection, selected_prices, selected_checks, confirmed, all_prices, missing_tools, missing_all, missing_clear],
                  show_progress="hidden")
    missing_all.click(pricelist_tasks_all, inputs=[viewed, selected_prices, confirmed, all_tasks_shown], outputs=[selected_checks, carry],
                      show_progress="hidden")
    viewed.change(pricelist_more_tasks, inputs=[viewed, language], outputs=[more_tasks, all_tasks_shown], show_progress="hidden")
    more_tasks.click(pricelist_tasks_expanded, inputs=[viewed, language], outputs=[selected_checks, more_tasks, all_tasks_shown, missing_all],
                     show_progress="hidden")
    missing_clear.click(pricelist_tasks_none, inputs=[viewed, selected_prices, confirmed], outputs=[selected_checks, carry],
                        show_progress="hidden")
    all_prices.click(pricelist_prices_all, inputs=[viewed], outputs=[selected_prices, confirmed, carry], show_progress="hidden")
    selected_prices.input(pricelist_prices_ticked, inputs=[viewed, selected_prices, selected_checks], outputs=[confirmed, carry],
                          show_progress="hidden")
    gr.on(triggers=[selected_checks.input, confirmed.input], fn=options_enabled,
          inputs=[viewed, selected_prices, selected_checks, confirmed], outputs=carry, show_progress="hidden")
    # the questions of a list with more than one price, read again after each step that can change them
    questions = dict(inputs=[list_file, supplier, language, *chosen, *extras], outputs=[tier_choice, quantity_choice], show_progress="hidden")
    put_back = dict(inputs=[list_file, reopened, supplier], outputs=[*chosen, detailed, *extras, days_put, reopened], show_progress="hidden")
    offered_outputs = [*chosen, header_row, sheet_pick, more, qty_col, disc_col, note, remember_note, list_from, list_to, days_put]
    list_file.change(pricelist_file_chosen, inputs=[list_file, supplier, language, detailed], outputs=[*chosen, table, note, carry, viewed]).then(
        pricelist_list_options, inputs=[list_file, supplier, language, detailed], outputs=[*offered_outputs, at_qty, disc_fixed, compare_on],
        show_progress="hidden").then(
        pricelist_per_kept, inputs=[list_file, supplier, chosen[2]], outputs=per_piece, show_progress="hidden").then(
        pricelist_restored, **put_back).then(
        pricelist_tiers_shown, **questions)
    supplier.change(pricelist_options_offered, inputs=[list_file, supplier, language, detailed, *extras, days_put], outputs=offered_outputs,
                    show_progress="hidden").then(pricelist_per_kept, inputs=[list_file, supplier, chosen[2]], outputs=per_piece,
                                                 show_progress="hidden").then(pricelist_restored, **put_back).then(pricelist_tiers_shown, **questions)
    gr.on(triggers=[chosen[1].input, chosen[2].input, qty_col.input, at_qty.blur, language.change], fn=pricelist_tiers_shown, **questions)
    chosen[0].input(pricelist_code_pointed, inputs=questions["inputs"], outputs=chosen[1], show_progress="hidden").then(pricelist_tiers_shown, **questions)
    gr.on(triggers=[chosen[2].input, header_row.input, sheet_pick.input], fn=pricelist_per_offered,
          inputs=[list_file, supplier, chosen[2], per_piece, viewed], outputs=per_piece, show_progress="hidden")
    language.change(pricelist_more_relabelled, inputs=language,
                    outputs=[more, header_row, sheet_pick, qty_col, at_qty, disc_col, disc_fixed, compare_on, remember_btn, open_waiting, per_piece, list_from, list_to, discount_choice],
                    show_progress="hidden", queue=False)
    chosen[1].input(pricelist_days_offered, inputs=[list_file, chosen[1], *extras, days_put], outputs=[list_from, list_to, days_put], show_progress="hidden")
    header_row.input(pricelist_options_offered, inputs=[list_file, supplier, language, detailed, *extras, days_put], outputs=offered_outputs,
                     show_progress="hidden").then(pricelist_tiers_shown, **questions)
    sheet_pick.input(pricelist_sheet_chosen, inputs=[list_file, supplier, language, detailed, *extras, days_put], outputs=offered_outputs,
                     show_progress="hidden").then(pricelist_per_kept, inputs=[list_file, supplier, chosen[2]], outputs=per_piece,
                                                  show_progress="hidden").then(pricelist_tiers_shown, **questions)
    gr.on(triggers=[field.input for field in [*chosen, detailed, *extras[:-1]]], fn=pricelist_column_chosen, outputs=[carry, viewed, reopened])
    viewed.change(pricelist_buttons_gone, inputs=viewed, outputs=[compare_btn, remember_btn], show_progress="hidden")
    after_view = [header_row, sheet_pick, more, compare_btn, remember_btn, remember_note]
    # a press or an answer while a comparison runs is carried out after it, and the comparison of what stood there before is not shown
    fields_now = [list_file, supplier, *chosen, language, detailed, *extras]
    # and the two never run at the same time
    one_by_one = dict(concurrency_id="pricelist", concurrency_limit=1)
    # a step after a comparison, or an answer, that is asked again while it runs is carried out again, and not left out
    after_it = dict(show_progress="hidden", trigger_mode="always_last")
    shown_with = dict(inputs=fields_now, outputs=[table, note, carry, viewed, began], trigger_mode="always_last", **one_by_one)
    still = dict(inputs=[began, emptied, *fields_now], outputs=[table, note, carry, viewed, emptied], **after_it, **one_by_one)

    def follow(viewing) -> None:
        """The steps after each comparison: what the buyer can do with it, and the questions above the table."""
        viewing.then(pricelist_still, **still).then(
            pricelist_after_view, inputs=[list_file, language, viewed, *extras], outputs=after_view, **after_it).then(
            pricelist_per_offered, inputs=[list_file, supplier, chosen[2], per_piece, viewed], outputs=per_piece, **after_it).then(
            pricelist_per_opened, inputs=viewed, outputs=more, **after_it).then(
            pricelist_choice_shown, inputs=[viewed, discount_choice], outputs=discount_choice, **after_it)
        viewing.then(pricelist_tiers_viewed, **{**questions, **after_it})

    discount_choice.input(pricelist_kept_dropped, outputs=reopened, show_progress="hidden")
    viewing = gr.on(triggers=[view.click, discount_choice.input], fn=pricelist_shown, **shown_with)
    follow(viewing)
    viewing.then(None, js=_COUNT_INTO_VIEW, show_progress="hidden")            # the count line and the press under it into view
    # one click on an answer fills the field it stands for and compares; the page stays where the buyer clicked
    follow(tier_choice.input(pricelist_tier_chosen, inputs=[tier_choice, list_file, language], outputs=[chosen[1], discount_choice, reopened],
                             **after_it).then(
        pricelist_days_offered, inputs=[list_file, chosen[1], *extras, days_put], outputs=[list_from, list_to, days_put], **after_it).then(
        pricelist_shown, **shown_with))
    follow(quantity_choice.input(pricelist_quantity_chosen, inputs=[quantity_choice, list_file, supplier, *chosen, *extras], outputs=[qty_col, at_qty, reopened],
                                 **after_it).then(pricelist_shown, **shown_with))
    gr.on(triggers=[list_file.change, supplier.change, chosen[1].input, header_row.input, sheet_pick.input], fn=pricelist_choice_reset,
          outputs=discount_choice, show_progress="hidden")
    compare_btn.click(pricelist_compare_day_set, inputs=[viewed, language], outputs=compare_on, show_progress="hidden").then(
        pricelist_shown, **shown_with).then(pricelist_still, **still).then(
        pricelist_after_view, inputs=[list_file, language, viewed, *extras], outputs=after_view, **after_it)
    remember_btn.click(pricelist_remembered, inputs=[list_file, supplier, viewed, language, *chosen, detailed, *extras], outputs=remember_note,
                       show_progress="hidden")
    open_waiting.click(pricelist_reopened, inputs=supplier, outputs=[list_file, supplier, reopened], show_progress="hidden")
    carried = carry.click(pricelist_carried_out,
                          inputs=[list_file, supplier, *chosen, viewed, language, selected_prices, selected_checks, confirmed, *extras],
                          outputs=[table, note, carry, viewed])
    if hand_label_read is not None:                  # the label of "In Exact invoeren" follows the press at once, not at the timer
        carried.then(hand_label_read, inputs=language, outputs=hand_tab, show_progress="hidden", queue=False)
    gr.on(triggers=[table.change, pricelist_tab.select], fn=pricelist_table_shown, inputs=[table, language],
          outputs=[table, table_empty], show_progress="hidden", queue=False)
    relabelled = language.change(pricelist_relabel, inputs=[language, supplier, list_file],
                                 outputs=[pricelist_tab, notice, intro, supplier, remove, state, export, file_button, export_note, list_file,
                                          *chosen, hint, view, table_empty, table, note, carry, viewed], queue=False)
    for shown_notice in (opened, relabelled):        # round 2: "Instellen" follows the notice of columns not set
        shown_notice.then(pricelist_setup_shown, inputs=language, outputs=setup, show_progress="hidden", queue=False)
    language.change(removal_relabelled, inputs=language, outputs=[confirm, ask, yes_button, no_button, remove_note, asked_remove],
                    show_progress="hidden", queue=False)
    # the record above the supplier, and the price column kept for the supplier, each read again after what can change it; each a
    # read of the aid's own files, so it skips the queue on the language switch, as the page's other reads there do, while a read
    # after a press of the tab keeps the queue
    gr.on(triggers=[app.load, pricelist_tab.select, language.change], fn=pricelist_record_shown, inputs=language, outputs=record,
          show_progress="hidden", queue=False)
    gr.on(triggers=[app.load, pricelist_tab.select, language.change], fn=pricelist_waiting_shown, inputs=language, outputs=open_waiting,
          show_progress="hidden", queue=False)
    for done in (filed, removed, carried):
        done.then(pricelist_record_shown, inputs=language, outputs=record, show_progress="hidden")
        done.then(pricelist_waiting_shown, inputs=language, outputs=open_waiting, show_progress="hidden")
    gr.on(triggers=[app.load, pricelist_tab.select, supplier.change, language.change], fn=pricelist_tier_shown, inputs=[supplier, language],
          outputs=tier, show_progress="hidden", queue=False)
    carried.then(pricelist_tier_shown, inputs=[supplier, language], outputs=tier, show_progress="hidden")
    return setup


# --- the tab "Bestanden" ---

def kinds_key(key: str, settings: Settings) -> str:
    """The key of a text of the tab "Bestanden" that names the kinds of file it takes, by the settings as they are now: `key` with
    "_export" behind it while the columns of the export are set, and "_pictures" behind that while scan_reading is on (the scan reads a
    JPEG or a TIFF file only then), for the keys "files_intro", "files_refused:type" and "other_drop_types"."""
    return key + ("_export" if settings.export_columns else "") + ("_pictures" if reads_scans(settings) else "")


def _files_tab(gr, app, language, files_tab, live: _Live, tab: _Tab, cases_root: Path, ticker, words=None) -> None:
    """The content of the tab "Bestanden" and its events, inside the tab (see the module docstring): the title, the intro (which names the
    pictures, JPEG and TIFF beside PNG, while scan_reading is on: kinds_key), the upload
    field with "Aan de assistent geven" and a note, then the heading "Laatst verwerkt" with "Lijst vernieuwen" and the table of what the
    runner did with the last files (aid/review/intake.py), with a sentence in its place while it has no line (files-empty). files_tab
    is the tab itself; ticker is the page's gr.Timer, whose tick reads the table again (files_ticked) and gives nothing else. A file
    given goes into the watched folder of the settings as the page's own actions have them now (live), through intake.accept; nothing
    else is written. On a public share link and without a settings file the tab says only that it is not available, as the settings
    tab does, and offers nothing, nor is anything of it on the timer. Round 2 of the redesign (plan of 4 December 2026, Task 5): no
    card; the title and the intro on one line, the drop zone (120 px) with "Aan de assistent geven" beside it, its words in the
    page's language (files_words_styled, into `words`, the style element that build_app puts in the page's head, outside the tabs,
    so that the drop zones of "Prijslijst" have their words also before this tab is opened), and the table of at most 380 px,
    whose rows scroll inside it."""
    first = STRINGS["nl"]
    if tab.share or tab.file is None:
        key = "settings_share" if tab.share else "settings_no_file"
        notice = gr.Markdown(first[key])
        language.change(lambda language_now: (STRINGS[language_now][key], gr.update(label=STRINGS[language_now]["files_tab"])),
                        inputs=language, outputs=[notice, files_tab])
        return
    from aid.review import recheck

    def headers(language_now: str) -> list[str]:
        return [STRINGS[language_now][f"files_column:{column}"] for column in ("time", "file", "what")]

    def table(language_now: str) -> dict:
        """The table as the intake file is now: the last lines, the newest first (intake.rows)."""
        return {"headers": headers(language_now), "data": intake.rows(cases_root, language_now, reader=live.settings().reader)}

    def intro(language_now: str) -> str:
        """The intro, which names the export from Exact only while its columns are set in the settings as they are now, and the
        pictures (a scan or a photo as PNG, JPEG or TIFF) only while scan_reading is on (kinds_key)."""
        return STRINGS[language_now][kinds_key("files_intro", live.settings())]

    def files_opened(language_now: str, kept: dict) -> tuple:
        """The page loaded, the tab selected, or "Lijst vernieuwen" pressed: (the intro, the table read again, the note, what the tab
        keeps). An intake file that cannot be read leaves the table as it was, and the note names the class of the error; the next read
        that succeeds clears that note (kept["failed"]) and leaves any other note as it is."""
        try:
            listed = table(language_now)
        except Exception as error:
            return (intro(language_now), gr.update(), STRINGS[language_now]["settings_failed"].format(code=type(error).__name__),
                    {**kept, "failed": True})
        return intro(language_now), listed, "" if kept["failed"] else gr.update(), {**kept, "failed": False}

    def file_given(upload: str | None, language_now: str, kept: dict) -> tuple:
        """"Aan de assistent geven": the file chosen put into the watched folder (intake.accept), and (the note, the table read again,
        the field emptied, what the tab keeps). The note names the file as it now lies in the watched folder, or, for a file refused, as
        it was given, with the reason, the types it names with the export while the export's columns are set; an error says so in the
        note, and nothing is written. One press gives one file: the same upload again (a double click sends it twice, kept["last"]) and
        a press that finds the field emptied by the press before it change nothing, the note of that press included; a press without a
        file when none came before it says so. When the intake file cannot be read the table stays as it was."""
        strings = STRINGS[language_now]
        key = _upload_key(upload) if upload else None
        if (not upload and kept["last"] is not None) or (key is not None and key == kept["last"]):
            return gr.update(), gr.update(), gr.update(), kept
        if not upload:
            note = strings["files_choose_first"]
        else:
            path, settings = Path(upload), live.settings()
            try:
                given = intake.accept(path, path.name, settings.watched_folder, exports=bool(settings.export_columns),
                                      pictures=reads_scans(settings))
            except intake.NotAccepted as refused:
                note = strings[kinds_key("files_refused:type", settings) if refused.reason == "type" else f"files_refused:{refused.reason}"
                               ].format(name=_literal(refused.name))
            except Exception as error:
                note = strings["settings_failed"].format(code=type(error).__name__)
            else:
                note = strings["files_accepted"].format(name=_literal(given.name))
        try:
            listed = table(language_now)
        except Exception:
            listed = gr.update()
        return note, listed, gr.update(value=None), {"last": key, "failed": False}

    def file_chosen(upload: str | None) -> dict:
        """The field changed: "Aan de assistent geven" is active while a file is chosen, and only then."""
        return gr.update(interactive=bool(upload))

    def file_duplicate_checked(upload: str | None, language_now: str) -> tuple:
        """The field changed: when a chosen PDF or PNG matches an existing confirmation case, show "Opnieuw controleren" and inform the
        buyer without disturbing any confirmation note when the field is cleared."""
        if not upload:
            return gr.update(visible=False), gr.update()
        path = Path(upload)
        if path.suffix.lower() not in DOCUMENT_SUFFIXES:
            return gr.update(visible=False), ""
        try:
            matches = recheck.existing_confirmation_cases(cases_root, path)
        except (OSError, ValueError):
            matches = []
        if not matches:
            return gr.update(visible=False), ""
        active = [case for case in matches if not replaced(case)]
        latest = (active or matches)[-1]
        strings = STRINGS[language_now]
        text = (strings["files_duplicate_found"].format(number=_literal(latest.po_number)) if latest.po_number
                else strings["files_duplicate_found_unknown"])
        return gr.update(value=strings["files_recheck"], visible=True), text

    def file_rechecked(upload: str | None, language_now: str, kept: dict) -> tuple:
        """"Opnieuw controleren": open a fresh confirmation case from an already-checked confirmation upload, clear the field, hide
        the button and refresh "Laatst verwerkt" immediately."""
        strings = STRINGS[language_now]
        if not upload:
            return strings["files_recheck_none"], gr.update(), gr.update(), gr.update(), gr.update(visible=False), kept
        key = _upload_key(upload)
        try:
            new = recheck.recheck_from_upload(cases_root, Path(upload), now=live.now().clock(), language=language_now)
        except (ValueError, FileNotFoundError):
            return strings["files_recheck_none"], gr.update(), gr.update(), gr.update(), gr.update(visible=False), kept
        except Exception as error:
            return (strings["settings_failed"].format(code=type(error).__name__), gr.update(), gr.update(), gr.update(),
                    gr.update(visible=False), kept)
        note_text = (strings["files_recheck_started"].format(number=_literal(new.po_number)) if new.po_number
                     else strings["files_recheck_started_unknown"])
        try:
            listed_now = table(language_now)
            lines = bool(listed_now["data"])
            listed_upd = gr.update(value=listed_now, visible=lines)
            empty_upd = gr.update(value=strings["files_empty"], visible=not lines)
        except Exception:
            listed_upd, empty_upd = gr.update(), gr.update()
        return note_text, listed_upd, empty_upd, gr.update(value=None), gr.update(visible=False), {"last": key, "failed": False}

    def files_ticked(language_now: str) -> tuple:
        """The page's timer ticked, or the table is read again otherwise (the page loaded, the tab selected, "Lijst vernieuwen" or
        "Aan de assistent geven" pressed, the language switched): (the table as files_opened reads it, shown while it has a line; the
        sentence in its place, shown while it has none). So what the runner did with a file shows without a press, and the table and
        the sentence never stand together. It gives neither the field, the note nor what the tab keeps, and writes nothing; an intake
        file that cannot be read leaves both as they are."""
        try:
            listed_now = table(language_now)
        except Exception:
            return gr.update(), gr.update()
        lines = bool(listed_now["data"])
        return (gr.update(value=listed_now, visible=lines),
                gr.update(value=STRINGS[language_now]["files_empty"], visible=not lines))

    def files_relabel(language_now: str, kept: dict) -> tuple:
        """The page's language switched: the tab in that language, the table read again in it, and the note cleared. When the intake
        file cannot be read the table stays as it was, its headers and its lines in the language it was read in, and the note says so
        in the new language, until a read of the list succeeds (files_opened)."""
        strings = STRINGS[language_now]
        try:
            listed, note, failed = table(language_now), "", False
        except Exception as error:
            listed, note, failed = gr.update(), strings["settings_failed"].format(code=type(error).__name__), True
        return (gr.update(label=strings["files_tab"]), f"## {strings['files_title']}", intro(language_now),
                gr.update(label=strings["files_choose"]), gr.update(value=strings["files_give"]),
                gr.update(value=strings["files_recheck"]), note, f"## {strings['files_done']}",
                gr.update(value=strings["refresh"]), listed, {**kept, "failed": failed})

    def files_words_styled(language_now: str) -> str:
        """Round 2 (plan of 4 December 2026, Task 5): the words of the drop zone in the page's language, as a style element that the
        page's style rules draw over the page library's own words (OTHER_CSS of aid/review/look.py), which follow the browser's
        language: what to do, on this drop zone and on the price list's of "Prijslijst" (the export's there, beside its button, has
        room for its label only), and on this one the types it takes, naming the export
        only while its columns are set in the settings as they are now, as the intro does."""
        strings = STRINGS[language_now]
        try:
            types = strings[kinds_key("other_drop_types", live.settings())]
        except Exception:
            types = strings["other_drop_types"]
        return (f'<style>#files-upload, #pricelist-list {{ --ia-files-drop: {_css_string(strings["other_drop"])}; }} '
                f'#files-upload {{ --ia-files-types: {_css_string(types)}; }}</style>')

    with gr.Row(elem_id="files-head"):               # round 2: the title and the introduction on one line
        title = gr.Markdown(f"## {first['files_title']}", elem_id="files-title")
        intro_text = gr.Markdown(first["files_intro"], elem_id="files-intro")
    with gr.Row(elem_id="files-give-row"):           # round 2: the drop zone with "Aan de assistent geven" beside it
        with gr.Column(scale=4, elem_id="files-drop-part"):
            # any file: the tab names another type itself
            upload = gr.File(label=first["files_choose"], type="filepath", height=120, elem_id="files-upload")
        with gr.Column(scale=1, min_width=232, elem_id="files-give-part"):
            give = gr.Button(first["files_give"], variant="primary", elem_id="files-give", interactive=False)
            recheck_btn = gr.Button(first["files_recheck"], variant="secondary", visible=False, elem_id="files-recheck")
    note = gr.Markdown("", elem_id="files-note", elem_classes=["answer"], latex_delimiters=[])    # a name shown as it is: no formula either
    with gr.Row():                                   # in columns, whose scale a row keeps, as it does not keep a Markdown's
        with gr.Column(scale=4, min_width=0):
            done = gr.Markdown(f"## {first['files_done']}", elem_id="files-done")
        with gr.Column(scale=1, min_width=160):
            refresh = gr.Button(first["refresh"], elem_id="files-refresh")
    listed = gr.Dataframe(value={"headers": headers("nl"), "data": []}, interactive=False, wrap=True, elem_id="files-table",
                          column_widths=["18%", "32%", "50%"], max_height=380)     # round 2: its rows scroll inside the window
    # in the table's place while it has no line; files_ticked shows the one or the other from the page's load on
    empty = gr.Markdown(first["files_empty"], visible=False, elem_id="files-empty", elem_classes=["empty-line"])
    kept = gr.State({"last": None, "failed": False})      # for the session: the upload given last, and whether the note says the list failed

    gr.on(triggers=[app.load, files_tab.select, refresh.click], fn=files_opened, inputs=[language, kept],
          outputs=[intro_text, listed, note, kept])
    give.click(file_given, inputs=[upload, language, kept], outputs=[note, listed, upload, kept])
    recheck_btn.click(file_rechecked, inputs=[upload, language, kept], outputs=[note, listed, empty, upload, recheck_btn, kept])
    upload.change(file_chosen, inputs=upload, outputs=give)
    upload.change(file_duplicate_checked, inputs=[upload, language], outputs=[recheck_btn, note], show_progress="hidden", queue=False)
    language.change(files_relabel, inputs=[language, kept],
                    outputs=[files_tab, title, intro_text, upload, give, recheck_btn, note, done, refresh, listed, kept], queue=False)
    # the table on the page's timer, and with every other read of it, never the field, the note or what the tab keeps
    gr.on(triggers=[app.load, ticker.tick, files_tab.select, refresh.click, give.click, language.change], fn=files_ticked, inputs=language,
          outputs=[listed, empty], show_progress="hidden", queue=False)
    if words is not None:                            # round 2: the words of the drop zones, in the page's head (build_app)
        gr.on(triggers=[app.load, language.change, files_tab.select], fn=files_words_styled, inputs=language, outputs=words,
              show_progress="hidden", queue=False)


def _upload_key(upload: str) -> tuple | None:
    """What tells one upload from another: the path the page library saved it under (a folder named by its content, the name made
    safe), with the time and the size of that file, which the page library writes anew for each upload, also of the same file again;
    None when the file cannot be looked at."""
    try:
        status = Path(upload).stat()
    except OSError:
        return None
    return str(upload), status.st_mtime_ns, status.st_size


_LITERAL = re.compile(r"([!-/:-@\[-`{-~])")         # every ASCII mark: Markdown takes each, escaped, as itself


def _served(path: Path, name: str | None = None) -> str:
    """A copy of a file in a folder of its own in the page library's temporary folder, under `name` (default: its own), where the
    library may serve it: the cases folder may stand elsewhere than the working directory and the temporary folder, and a file there
    is refused as an invalid path. The original stays where it is, as the record."""
    import shutil
    from gradio.utils import get_upload_folder

    cache = Path(get_upload_folder())
    cache.mkdir(parents=True, exist_ok=True)
    target = Path(tempfile.mkdtemp(prefix="pricelist_", dir=cache)) / (name or Path(path).name)
    shutil.copy2(path, target)
    return str(target)


def _literal(name: str) -> str:
    """A file's name as Markdown shows it as it is, at the start of a line too: every ASCII mark escaped (a heading, a list, a quote,
    code, emphasis, a link, an HTML tag or entity, a web or e-mail address that the page library would make a link of), and a space
    after a space, or at the start, as a space that HTML does not fold away."""
    return re.sub(r"(?:^|(?<= )) ", "\u00a0", _LITERAL.sub(r"\\\1", name))


# --- the settings tab ---

def rail_facts(settings: Settings, state: aid_status.Assistant | None) -> dict:
    """The facts behind the words of the rail of the settings tab (rail_marks of aid/review/rail.py), from what the page shows today:
    the state of the work mailbox as aid/review/status.py reads it for "Postvak en AI" ("no_mailbox" while the assistant reads no
    mailbox and works from the watched folder, "lapsed" while its sign-in has lapsed, "not_connected" before the first connection,
    else "connected"); how many of the three parts of "Koppeling met Exact" are set (the layout of the PO PDF, the export columns and
    the article columns); whether the assistant runs (a pass of the runner that is not late, no STOP file and a launcher that has not
    given up the runner, as "Stand van de assistent" tells them); the number of suppliers, as "Leveranciers" lists them; and the test
    mode. state is the assistant as aid/review/status.py reads it, or None when its files could not be read: the mailbox and the
    assistant are then "unknown"."""
    if state is None:
        mailbox, running = "unknown", "unknown"
    else:
        mailbox = ("no_mailbox" if state.mailbox.state == "off" else "lapsed" if state.mailbox.lapsed is not None
                   else "not_connected" if state.mailbox.state == "pending" else "connected")
        running = "stopped" if state.stopped or state.launcher.given_up or state.late else "running"
    parts = (settings.po_layout is not None, bool(settings.export_columns), bool(settings.article_columns))
    return {"mailbox": mailbox, "exact_set": sum(parts), "exact_total": len(parts), "assistant": running,
            "supplier_count": len(supplier_names(settings)), "test_mode": settings.test_mode}


def _settings_tab(gr, app, language, settings_tab, live: _Live, tab: _Tab, accounts: dict[tuple[str, str], MicrosoftAccount],
                  ticker=None):
    """The content of the settings tab and its events, inside the tab (see the module docstring): the line of a settings file that
    cannot be read, then the tab's five sections in a gr.Tabs of their own (settings-sections, see the module docstring): the buyer's
    rules and the suppliers (_buyer_section), the part "Postvak en AI", the block of the connection to Exact (_exact_section) and the
    state of the assistant (_assistant_section). settings_tab is the tab itself, whose selection fills the buyer's sections and the Exact
    block again; live holds the Deps of the page's own actions: its clock is the block's time, and its settings are those the tab
    shows when its file cannot be read, and it is given the settings each save wrote, so that the page's own actions use them at
    once. accounts holds the Microsoft accounts of the page by tenant and client, which the tab makes and signs in with and a close
    sends through (_sending_account). The folders listed are kept as {"mailbox": the mailbox they were listed for, "folders": id ->
    display name}, so that a folder is never saved with another mailbox's address. Returns the sections as an action of another tab
    opens them (_Sections: the gr.Tabs of the sections, whose selected section such an action sets, and what reads the section
    "Stand van de assistent" again after it), with rail_filled, the words of the rail and the chip of the test mode in the head, and
    the saves after which build_app runs it (the save and the removal of a supplier, the mailbox's save, sign-in and sign-out, the
    saves of the parts of Exact and the switch of the test mode); None on a public share link and without a settings file, where the
    tab shows one line and nothing else. ticker is the page's gr.Timer, at whose tick the status rows and the steps' labels of
    "Postvak en AI" are read again (mailbox_followed), as the rail is."""
    first = STRINGS["nl"]
    if tab.share or tab.file is None:
        key = "settings_share" if tab.share else "settings_no_file"
        notice = gr.Markdown(first[key])
        language.change(lambda language_now: STRINGS[language_now][key], inputs=language, outputs=notice)
        return None

    def unreadable(fields: list[str], strings: dict[str, str], error: Exception | None = None) -> str:
        """The one line of a settings file that cannot be read, naming the fields at fault by their labels and never a value; for
        a file in which exact_base_url is set, the line that says that this version writes nothing in Exact."""
        if isinstance(error, WriteRouteSet):
            return strings["settings_file_write_route"]
        named = _labels([field for field in fields if field != "the file"], strings)
        line = strings["settings_file_unreadable"].format(fields=strings["settings_file_fields"].format(fields=named) if named else "")
        place = setup_pages.slip_words(settings_slip(tab.file), strings) if not named else ""      # where the wrong character stands
        return f"{line} {place}" if place else line

    def read(strings: dict[str, str]) -> tuple[Settings, str | None]:
        """The settings the file holds, and None. When the file cannot be read (it is missing, locked, no JSON, or holds a value
        the settings refuse): the settings in use, those the page's own actions run with, and the line that says so. A file the
        tab read is also the page's own actions' from then on (live.now()), so that the settings in use are those of the last file
        the page could read, never those of the page's start."""
        try:
            settings = read_settings(tab.file)
        except SettingsInvalid as error:
            return live.settings(), unreadable(error.fields, strings, error)
        except (OSError, ValueError):
            return live.settings(), unreadable([], strings)
        live.now()
        keep_last_working(tab.file)                  # the copy that "Herstel de laatste werkende versie" puts back
        return settings, None

    def write(build: Callable[[Settings], Mapping[str, object]], strings: dict[str, str]) -> tuple[Settings | None, str | None, str | None]:
        """Write into the settings file what build makes of the settings the file holds, read inside the lock of
        update_settings_file, so that a save never builds on a file another save is changing: (the settings the file then holds,
        None, None). A save that is refused writes nothing and gives (None, the note, the line of a file that cannot be read or
        None): the line when the file as it is cannot be read, the note of a _Refused that build raised, the labels of the fields
        whose new values the settings refuse (never a value), or the class of the error of a write that failed. The settings
        written are handed to the page's own actions at once."""
        reached = []                                 # whether the file was read and build was given its settings

        def values(held: Settings) -> Mapping[str, object]:
            reached.append(held)
            return build(held)

        try:
            saved = update_settings_file(tab.file, values)
        except _Refused as refused:
            return None, refused.note, None
        except SettingsInvalid as error:
            if not reached:                          # the file as it is: by the labels, never a value
                return None, (line := unreadable(error.fields, strings, error)), line
            return None, strings["settings_not_saved"].format(fields=_labels(error.fields, strings)), None
        except (OSError, ValueError) as error:
            if not reached:
                return None, (line := unreadable([], strings)), line
            return None, strings["settings_failed"].format(code=type(error).__name__), None
        live.take(saved)
        return saved, None, None

    def account_of(tenant: str | None, client: str | None) -> MicrosoftAccount | None:
        """The account of the tenant and the client, made once for the page; None when they are no valid IDs. Raises when the
        account cannot be made (its store is refused: a folder inside a git repository)."""
        tenant, client = (tenant or "").strip(), (client or "").strip()
        if not (is_tenant_id(tenant) and is_client_id(client)):
            return None
        if (tenant, client) not in accounts:
            accounts[(tenant, client)] = tab.account_factory(tenant, client)
        return accounts[(tenant, client)]

    def known(tenant: str | None, client: str | None) -> MicrosoftAccount | None:
        """account_of for the line that names the account; None also when the account cannot be made."""
        try:
            return account_of(tenant, client)
        except Exception:
            return None

    def begin(tenant: str, client: str, strings: dict[str, str], elsewhere: bool = False) -> tuple[MicrosoftAccount | None, str | None]:
        """The account for an action, or None with the note that says why there is none: a store the PC refuses in words
        (_refusal_text). For a button of another step than the sign-in (`elsewhere`), while the line under the sign-in buttons
        holds that refusal already (store_line), the note points to that line, so that the sentence stands once."""
        try:
            account = account_of(tenant, client)
        except Exception as error:
            refused = _refusal_text(error, strings)
            return None, strings["settings_store_refused_see"] if elsewhere and refused == store_line(strings) else refused
        return (account, None) if account is not None else (None, strings["settings_ids_needed"])

    def store_line(strings: dict[str, str]) -> str | None:
        """Why no sign-in can be made, told before any press: while the store of the sign-in (in default_secrets_dir(), where the
        page's accounts keep their tokens) lies inside a git work tree, which work_tree_refusal tells without making anything; and
        while the store that is there refuses this page (made by another Windows user or in another kind of session), which making
        the page's account of the saved tenant and client tells, as the account line makes it when the page loads; else None, also
        when the folder cannot be looked at or the account cannot be made for another reason, which a press names."""
        try:
            refused = work_tree_refusal(default_secrets_dir())
        except OSError:
            return None
        if refused is None:
            saved = current()
            try:
                account_of(saved.ms_tenant_id, saved.ms_client_id)
            except StoreRefused as error:
                refused = error
            except Exception:
                return None
        return _refusal_text(refused, strings) if refused is not None else None

    def store_checked(language_now: str):
        """The page loaded or the part opened: the line under the sign-in buttons says why no sign-in can be made while the store is
        refused (store_line), so that the buyer reads it before he presses anything; else that line keeps the answer it holds."""
        line = store_line(STRINGS[language_now])
        return line if line is not None else gr.update()

    def connections_selected(language_now: str, tenant_now: str, client_now: str) -> tuple:
        """The part opened: the signed-in account of the IDs in the fields (as the language switch reads it) and the state of the
        mailbox, read again, as the page reads them when it loads."""
        strings = STRINGS[language_now]
        return _account_text(known(tenant_now, client_now), strings), _trigger_text(current(), strings)

    def sections_relabelled(language_now: str) -> tuple:
        """The language switch: the five steps of "Postvak en AI" in the language, and its answer lines of the sign-in, the folder and
        the reader emptied, as the switch empties the tab's other notes, but for the refusal of the store, which the line under the
        sign-in buttons keeps, in the language, while the store is refused; the labels of the three sections that no other relabel
        names ("Uw regels", "Leveranciers", "Stand van de assistent"); and that last section in the language, its lines and its log
        read again (a file that cannot be read leaves them as they are)."""
        strings = STRINGS[language_now]
        try:
            lines, log = assistant_texts(language_now)
        except OSError:
            lines, log = gr.update(), gr.update(label=strings["assistant_log"])
        else:
            log = gr.update(label=strings["assistant_log"], value=log)
        return (*[f"## {strings[f'mail_step:{step}']}" for step in MAIL_STEPS], store_line(strings) or "", "", "",
                *[gr.update(label=strings[f"settings_section:{key}"]) for key in ("rules", "suppliers", "assistant")],
                lines, gr.update(value=strings["assistant_refresh"]), "", log, strings["assistant_log_help"])

    def rail_filled(language_now: str) -> tuple:
        """The words of the rail (rail_style of aid/review/rail.py) and the chip of the test mode, shown while it is on, from the
        settings in the file (or those in use while the file cannot be read) and the files of the assistant (rail_facts), in the
        language. Files of the assistant that cannot be read make its state and that of the mailbox "unknown"."""
        strings, settings = STRINGS[language_now], current()
        try:
            state = aid_status.assistant(tab.file, settings.cases_root, settings, local_now())
        except (OSError, ValueError):
            state = None
        facts = rail_facts(settings, state)
        marks = rail_marks(mailbox=facts["mailbox"], exact_set=facts["exact_set"], exact_total=facts["exact_total"],
                           assistant=facts["assistant"], extras_on=extras.count_on(settings))
        return (rail_style(marks, facts["supplier_count"], strings),
                gr.update(value=chip_html(strings), visible=facts["test_mode"]))

    def help_filled(language_now: str):
        """The chip of the person who helps in the head of the page, "Hulp: IT-helpdesk, 088 123 45 67", from the settings in the file
        (or those in use); hidden while help_contact is empty."""
        found = current().help_contact
        return gr.update(value=help_chip_html(found, STRINGS[language_now]), visible=bool(found))

    def local_now() -> datetime:
        """The time of the page's clock in the local time of this PC, without a zone, as aid/review/status.py reads the times of the
        files it looks at."""
        now = live.now().clock()
        return now.astimezone().replace(tzinfo=None) if now.utcoffset() is not None else now

    def current() -> Settings:
        """The settings in the file, or the settings in use when the file cannot be read."""
        return read(first)[0]

    def folders_shown(account: MicrosoftAccount, mailbox: str | None, strings: dict[str, str]) -> tuple:
        """The folders of the mailbox for the folder list and for the folder for orders, each with the folder saved selected when it is
        among them: (the list, the folders listed, a note, the folder for orders, whose first choice is "Geen map voor
        inkooporders")."""
        mailbox = (mailbox or "").strip()
        try:
            listed = list_folders(account, mailbox or None, tab.session)
        except SignInNeeded:
            return gr.update(), gr.update(), _no_token_text(account, strings), gr.update()
        except GraphError as error:
            return gr.update(), gr.update(), strings["settings_graph_failed"].format(code=error), gr.update()
        folders, saved = {folder: name for name, folder in listed}, current()
        return (gr.update(choices=listed, value=saved.mail_folder if saved.mail_folder in folders else None),
                {"mailbox": mailbox, "folders": folders}, strings["settings_folders_loaded"].format(count=len(listed)),
                gr.update(choices=_order_choices(strings, folders), value=saved.order_folder if saved.order_folder in folders else ""))

    def settings_opened(language_now: str) -> tuple:
        """The tab opened: the eight settings of the file, the signed-in account and the state of the trigger. The folders listed hold
        the saved folder and the saved folder for orders, so that a save without "Mappen ophalen" keeps their names; the folder for
        orders comes last, with its empty choice and the saved one."""
        strings, settings = STRINGS[language_now], current()
        folders = {settings.mail_folder: settings.mail_folder_name or settings.mail_folder} if settings.mail_folder else {}
        orders = {settings.order_folder: settings.order_folder_name or settings.order_folder} if settings.order_folder else {}
        account = known(settings.ms_tenant_id, settings.ms_client_id)
        return (settings.ms_tenant_id or "", settings.ms_client_id or "", settings.mailbox or "",
                gr.update(choices=[(name, folder) for folder, name in folders.items()], value=settings.mail_folder), settings.send_via,
                _account_text(account, strings), _trigger_text(settings, strings),
                {"mailbox": settings.mailbox or "", "folders": folders | orders},
                gr.update(choices=_order_choices(strings, orders), value=settings.order_folder or ""))

    def sign_in_browser(tenant: str, client: str, mailbox: str, language_now: str):
        """Sign in in the browser of this PC, saying first that the page waits for it, then list the folders: (the account, the
        folder list, the folders listed, a note, the folder for orders)."""
        strings = STRINGS[language_now]
        account, refused = begin(tenant, client, strings)
        if refused:
            yield gr.update(), gr.update(), gr.update(), refused, gr.update()
            return
        yield gr.update(), gr.update(), gr.update(), strings["settings_waiting"], gr.update()
        try:
            account.sign_in_browser(mail_scopes((mailbox or "").strip() or None))
        except SignInFailed as error:
            yield _account_text(account, strings), gr.update(), gr.update(), strings["settings_sign_in_failed"].format(code=error), gr.update()
            return
        except BrowserInteractionTimeoutError:       # nobody signed in within BROWSER_SECONDS, or no window opened
            yield gr.update(), gr.update(), gr.update(), strings["settings_browser_timeout"], gr.update()
            return
        except Exception as error:
            yield gr.update(), gr.update(), gr.update(), strings["settings_failed"].format(code=type(error).__name__), gr.update()
            return
        yield (_account_text(account, strings), *folders_shown(account, mailbox, strings))

    def sign_in_code(tenant: str, client: str, mailbox: str, language_now: str):
        """The device sign-in: first the code and the address, then, once the code has been entered, as sign_in_browser."""
        strings = STRINGS[language_now]
        account, refused = begin(tenant, client, strings)
        if refused:
            yield gr.update(), gr.update(), gr.update(), refused, gr.update()
            return
        try:
            flow = account.start_device_sign_in(mail_scopes((mailbox or "").strip() or None))
            yield (gr.update(), gr.update(), gr.update(), strings["settings_code"].format(address=flow["verification_uri"], code=flow["user_code"]),
                   gr.update())
            account.finish_device_sign_in(flow)
        except SignInFailed as error:
            yield _account_text(account, strings), gr.update(), gr.update(), strings["settings_sign_in_failed"].format(code=error), gr.update()
            return
        except Exception as error:
            yield gr.update(), gr.update(), gr.update(), strings["settings_failed"].format(code=type(error).__name__), gr.update()
            return
        yield (_account_text(account, strings), *folders_shown(account, mailbox, strings))

    def sign_out(tenant: str, client: str, language_now: str) -> tuple:
        """Remove the account and its tokens from this PC: (the account, the folder list, the folders listed, a note, the folder for
        orders, which keeps its empty choice alone)."""
        strings = STRINGS[language_now]
        try:
            account = account_of(tenant, client)
        except Exception as error:
            return gr.update(), gr.update(), gr.update(), _refusal_text(error, strings), gr.update()
        try:
            if account is not None:
                account.sign_out()
        except Exception as error:
            return gr.update(), gr.update(), gr.update(), strings["settings_failed"].format(code=type(error).__name__), gr.update()
        return (strings["settings_not_signed_in"], gr.update(choices=[], value=None), {"mailbox": None, "folders": {}}, strings["settings_signed_out"],
                gr.update(choices=_order_choices(strings, {}), value=""))

    def load_folders(tenant: str, client: str, mailbox: str, language_now: str) -> tuple:
        """List the folders again, of the mailbox now in the field: (the folder list, the folders listed, a note, the folder for
        orders)."""
        strings = STRINGS[language_now]
        account, refused = begin(tenant, client, strings, elsewhere=True)
        if refused:
            return gr.update(), gr.update(), refused, gr.update()
        return folders_shown(account, mailbox, strings)

    def check_connection(tenant: str, client: str, mailbox: str, folder: str | None, language_now: str, order_folder: str | None = None) -> str:
        """How many messages the folder holds and when the newest arrived, and, when a folder for orders is chosen, the same of that
        folder in a paragraph of its own; never a subject or a sender. A sign-in that has lapsed gives its line alone."""
        strings = STRINGS[language_now]
        account, refused = begin(tenant, client, strings, elsewhere=True)
        if refused:
            return refused
        if not folder:
            return strings["settings_folder_needed"]
        mailbox = (mailbox or "").strip() or None
        try:
            count, newest = folder_summary(account, mailbox, folder, tab.session)
        except SignInNeeded:
            return _no_token_text(account, strings)
        except GraphError as error:
            line = strings["settings_graph_failed"].format(code=error)
        else:
            line = strings["settings_tested"].format(count=count, newest=_when(newest)) if newest else strings["settings_tested_empty"]
        if not order_folder:
            return line
        try:
            count, newest = folder_summary(account, mailbox, order_folder, tab.session)
        except SignInNeeded:
            return _no_token_text(account, strings)
        except GraphError as error:
            orders = strings["settings_order_failed"].format(code=error)
        else:
            orders = strings["settings_order_tested"].format(count=count, newest=_when(newest)) if newest else strings["settings_order_tested_empty"]
        return f"{line}\n\n{orders}"

    def save_settings(tenant: str, client: str, mailbox: str, folder: str | None, send_via: str, listed: dict, language_now: str,
                      order_folder: str | None = None) -> tuple:
        """Validate the eight settings and write them into the settings file: (a note, the state of the trigger). Nothing is saved, and
        the note says why, for a folder or a folder for orders listed for another mailbox than the one in the field, a folder for
        orders without a folder ("settings_order_alone") or the same folder as it ("settings_order_same"), and a file that cannot be
        read. The two settings of the folder for orders are given to update_settings_file only when one is chosen now or the file holds
        one, so that a file without them keeps its bytes."""
        strings, listed = STRINGS[language_now], listed or {}
        before, line = read(strings)
        if line is not None:
            return line, gr.update()
        given = {"ms_tenant_id": tenant, "ms_client_id": client, "mailbox": mailbox, "mail_folder": folder, "mail_folder_name": None,
                 "order_folder": order_folder, "order_folder_name": None, "send_via": send_via}
        values = {key: (value.strip() or None) if isinstance(value, str) else value for key, value in given.items()}
        if (values["mail_folder"] or values["order_folder"]) and (listed.get("mailbox") or "").lower() != (values["mailbox"] or "").lower():
            return strings["settings_folders_first"], gr.update()
        if values["order_folder"] and not values["mail_folder"]:
            return strings["settings_order_alone"], gr.update()
        if values["order_folder"] and values["order_folder"] == values["mail_folder"]:
            return strings["settings_order_same"], gr.update()
        for setting, name in (("mail_folder", "mail_folder_name"), ("order_folder", "order_folder_name")):
            if values[setting]:
                values[name] = listed.get("folders", {}).get(values[setting]) or (
                    getattr(before, name) if getattr(before, setting) == values[setting] else None)

        def build(held: Settings) -> dict:
            """The values to write: without the two of the folder for orders while neither the save nor the file names one."""
            if values["order_folder"] or held.order_folder:
                return values
            return {key: value for key, value in values.items() if key not in ("order_folder", "order_folder_name")}
        saved, refused, _ = write(build, strings)                      # a refused field by its label, never a value
        if saved is None:
            return refused, gr.update()
        if not trigger_on(saved) or connection_of(saved) is None:      # the trigger off, or another folder: a later connection
            try:                                                          # starts from its own moment (the runner does so too)
                forget_connection(saved.cases_root)
            except OSError:
                pass
        if not orders_on(saved) or orders_connection_of(saved) is None:      # no folder for orders: nothing of it is kept; another
            try:                                                                # folder for orders or mailbox: a connection of its own
                forget_orders(saved.cases_root, used=not orders_on(saved))
            except OSError:
                pass
        return strings["settings_buyer_saved"], _trigger_text(saved, strings)

    def settings_relabel(language_now: str, tenant_now: str, client_now: str, mailbox_now: str, send_via_now: str, listed_now: dict | None = None,
                         order_now: str | None = None) -> tuple:
        """The language switch: the part's labels and lines in the language; the folder for orders with its label, its sentence, its
        empty choice in the language and the folders listed, its choice kept; and the answer of "Postvak opslaan" emptied, last."""
        strings, folders = STRINGS[language_now], (listed_now or {}).get("folders") or {}
        return (strings["settings_intro"], gr.update(label=strings["settings_tenant"]), gr.update(label=strings["settings_client"]),
                gr.update(value=strings["settings_sign_in"]), gr.update(value=strings["settings_sign_in_code"]),
                gr.update(value=strings["settings_sign_out"]), strings["settings_browser_note"],
                _account_text(known(tenant_now, client_now), strings), gr.update(label=strings["settings_mailbox"]),
                gr.update(label=strings["settings_folder"]), gr.update(value=strings["settings_folders"]),
                gr.update(value=strings["settings_test"]),
                gr.update(label=strings["settings_send_via"], choices=_via_choices(strings), value=send_via_now),
                gr.update(value=strings["settings_save"]), f"## {strings['settings_trigger']}", _trigger_text(current(), strings),
                gr.update(label=strings["settings_order_folder"], info=strings["settings_order_folder_help"],
                          choices=_order_choices(strings, folders), value=order_now if order_now in folders else ""), "")

    def mailbox_now(language_now: str, tenant_now: str | None = None, client_now: str | None = None) -> tuple:
        """What the status rows and the labels of the steps of "Postvak en AI" tell, read now from the settings file (or the settings
        in use), the token cache of this PC and the files of the assistant (aid/review/status.py), never from Microsoft: (the
        settings, the signed-in account or None, the state of the assistant or None when its files cannot be read, its case lines,
        the time, whether the reader is a service whose key the secrets store lacks, the tenant and the client the account is read
        for). The account is that of the tenant and the client typed in step 1 when they are given, as today's line of the account
        reads it (connections_selected, settings_relabel), else that of the IDs of the settings file (the page's load, which fills the
        fields with them at the same time)."""
        settings, now = current(), local_now()
        ids = ((settings.ms_tenant_id, settings.ms_client_id) if tenant_now is None and client_now is None
               else (tenant_now or "", client_now or ""))
        account = known(*ids)
        try:
            name = account.account() if account is not None else None
        except Exception:
            name = None
        try:
            state = aid_status.assistant(tab.file, settings.cases_root, settings, now)
            lines = aid_status.case_lines(settings.cases_root, now) if settings.reader != "parser" else []
        except (OSError, ValueError):
            state, lines = None, []
        key_missing = settings.reader in exploration.SERVICES and not _key_known(settings.reader)
        return settings, name, state, lines, now, key_missing, ids

    def mailbox_status_shown(language_now: str, tenant_now: str | None = None, client_now: str | None = None) -> str:
        """The three status rows on top of "Postvak en AI" (mailbox_status_html), in the language: the mailbox as the rail tells it
        (rail_facts) with the account of the tenant and the client typed in step 1 (or of the settings file, at the load) and today's
        sentence of the mailbox, the way of sending, and what reads the documents, in the tone of a problem while its line of step 5
        tells one (_reader_text) and of attention while a service lacks its key."""
        strings = STRINGS[language_now]
        settings, name, state, lines, now, key_missing, _ = mailbox_now(language_now, tenant_now, client_now)
        if key_missing:
            tone, detail = "attention", strings["settings_ai_key:none"]
        elif state is None:
            tone, detail = "info", ""
        else:
            text = _reader_text(state, lines, now, strings)
            tone, detail = ("done", "") if text == strings[f"reader_state:{state.reader}"] else ("problem", text)
        return mailbox_status_html(mailbox=rail_facts(settings, state)["mailbox"], account=name, trigger=_trigger_text(settings, strings),
                                   send_via=settings.send_via, reader=settings.reader, reader_tone=tone, reader_detail=detail,
                                   strings=strings)

    def step_marks(language_now: str, tenant_now: str | None = None, client_now: str | None = None) -> list[tuple[str, str]]:
        settings, name, state, _, _, key_missing, ids = mailbox_now(language_now, tenant_now, client_now)
        lapsed = state is not None and state.mailbox.state != "off" and state.mailbox.lapsed is not None
        return mail_step_marks(settings, name, key_missing, STRINGS[language_now], lapsed=lapsed, ids=ids)

    def labels_of(marks: list[tuple[str, str]], opened: int | None | bool = False) -> tuple:
        """The updates of the five folds for marks, each with the class of its mark (ia-step-<tone>), and last the labels seen, as the
        gr.State of the section keeps them for mailbox_followed. With `opened` an index or None (not False), the fold of that index
        is opened and every other closed."""
        given = (lambda at: {}) if opened is False else (lambda at: {"open": at == opened})
        return (*[gr.update(label=label, elem_classes=["ia-step", f"ia-step-{tone}"], **given(at)) for at, (label, tone) in
                  enumerate(marks)], [[label, tone] for label, tone in marks])

    def mail_steps_labelled(language_now: str, tenant_now: str | None = None, client_now: str | None = None) -> tuple:
        """The labels of the five folds of "Postvak en AI": each step's title and its result in one line, with the class of its mark
        (ia-step-done, ia-step-attention, ia-step-problem, ia-step-info), judged by the tenant and the client typed in step 1, and the
        labels seen. A fold the buyer opened stays open."""
        return labels_of(step_marks(language_now, tenant_now, client_now))

    def mail_steps_opened(language_now: str) -> tuple:
        """The page loaded: the folds labelled as mail_steps_labelled labels them (by the IDs of the settings file, which the same
        load puts in the fields), the first step that needs the buyer (attention or a problem) open and the others closed; with
        nothing missing every fold is closed. Last the labels seen."""
        marks = step_marks(language_now)
        tones = [tone for _, tone in marks]
        wanted = next((at for at, tone in enumerate(tones) if tone in ("attention", "problem")), None)
        return labels_of(marks, opened=wanted)

    def mailbox_relabelled(language_now: str, tenant_now: str | None = None, client_now: str | None = None) -> tuple:
        """The language switch, the one listener of the redesign's words of "Postvak en AI": the heading "Inrichting", the status rows
        and the labels of the five folds in the language, each fold left open or closed as it is, and the labels seen."""
        return (f"## {STRINGS[language_now]['mailbox_setup']}", mailbox_status_shown(language_now, tenant_now, client_now),
                *mail_steps_labelled(language_now, tenant_now, client_now))

    def mailbox_followed(language_now: str, tenant_now: str | None, client_now: str | None, rows_now: str | None, seen_now) -> tuple:
        """The page's timer, the settings tab chosen, or a field of step 1 left: the status rows and the labels of the five folds read
        again, so that they never stay behind the rail, which follows the same timer. Each is given only when it differs from what the
        page shows (the rows' HTML, the labels seen), else an update that changes nothing, so that a button of the rows that holds the
        focus is not drawn again; no fold is opened or closed."""
        rows = mailbox_status_shown(language_now, tenant_now, client_now)
        *labels, seen = mail_steps_labelled(language_now, tenant_now, client_now)
        same = seen == [list(mark) for mark in (seen_now or [])]
        return (gr.update() if rows == rows_now else rows, *([gr.update()] * len(labels) if same else labels),
                gr.update() if same else seen)

    def mailbox_answer_toned(answer: str | None, language_now: str):
        """After "Postvak opslaan": its answer in the look of what it says, with an icon and its words (ia-answer, as the answer of
        "Uw regels"): "Opgeslagen" done, anything else the save answers a refusal; an empty answer plain."""
        text = (answer or "").strip()
        if not text:
            return gr.update(elem_classes=["answer"])
        tone = "done" if text == STRINGS[language_now]["settings_buyer_saved"] else "problem"
        return gr.update(elem_classes=["answer", "ia-answer", f"tone-{tone}"])

    def restore_shown(language_now: str, answer: str = ""):
        """The button that puts the last working version back, offered while the file cannot be read and a copy is kept. Its answer
        stays in sight after the file reads again; a new slip takes an old answer away."""
        offered = setup_pages.restore_available(tab.file)
        return (gr.update(visible=offered or bool(answer)),
                gr.update(value=STRINGS[language_now]["settings_restore"], visible=offered),
                gr.update(value="") if offered else gr.update())

    def restore_pressed(language_now: str) -> tuple:
        """The button: the last working copy is put back (the file with the slip is kept beside it); the line of the unreadable file is
        cleared once it reads again, and the row keeps the answer: what was put back and from when."""
        strings = STRINGS[language_now]
        text, done = setup_pages.restore_press(tab.file, strings)
        if done:
            live.now()
        return (gr.update(value=text, elem_classes=["answer", "ia-answer", f"tone-{'done' if done else 'problem'}"]),
                "" if done else gr.update(), gr.update(visible=True), gr.update(visible=not done))

    # The line of a settings file that cannot be read stands above the sections, as the tab's first block; the sections follow in the
    # order of the work, the buyer's things first and the installer's after.
    file_line = gr.Markdown("", elem_id="settings-file-line")
    with gr.Row(visible=False, elem_id="settings-restore-row") as restore_row:
        restore_button = gr.Button(first["settings_restore"], elem_id="settings-restore", scale=0)
        restore_note = gr.Markdown("", elem_id="settings-restore-note", elem_classes=["answer"])
    with gr.Tabs(elem_id="settings-sections", selected="regels", overflow_behavior="wrap") as sections:     # drawn as the rail
        rules_section, suppliers_section, supplier_saves = _buyer_section(gr, app, language, settings_tab, file_line, read, write)
        with gr.Tab(first["settings_connections"], id="koppelingen") as connections:
            # The settings redesign (Task 5): the introduction, three status rows, then the five steps of today as folds, the step that
            # needs the buyer open when the page loads. Today's line of the state of the mailbox and the steps' headings stay as the
            # carriers of their handlers, hidden: the first status row tells that line and the folds' labels carry the titles.
            intro = gr.Markdown(first["settings_intro"], visible=False)       # round 2: the hidden carrier of its relabel
            gr.HTML(_both_fold_html("settings_intro", "compact_mail_intro"), elem_id="mailbox-intro", apply_default_css=False,
                    container=False, padding=False, js_on_load=None)          # round 2 (Task 4): one line, the whole behind "Meer uitleg"
            mailbox_status = gr.HTML("", elem_id="mailbox-status", apply_default_css=False, container=False, padding=False,
                                     js_on_load=MAILBOX_STATUS_JS)
            trigger_title = gr.Markdown(f"## {first['settings_trigger']}", visible=False)
            trigger_shown = gr.Markdown("", visible=False)
            setup_heading = gr.Markdown(f"## {first['mailbox_setup']}", elem_id="mailbox-setup")
            with gr.Accordion(first["mail_step:ids"], open=False, elem_id="mail-step-1", elem_classes=["ia-step"]) as step_ids:
                steps = [gr.Markdown(f"## {first['mail_step:ids']}")]
                with gr.Row():
                    tenant = gr.Textbox(label=first["settings_tenant"])
                    client = gr.Textbox(label=first["settings_client"])
            with gr.Accordion(first["mail_step:sign_in"], open=False, elem_id="mail-step-2", elem_classes=["ia-step"]) as step_sign_in:
                steps.append(gr.Markdown(f"## {first['mail_step:sign_in']}"))
                account_shown = gr.Markdown(first["settings_not_signed_in"])          # the signed-in account, above its buttons
                browser_note = gr.Markdown(first["settings_browser_note"])
                with gr.Row():
                    sign_in_button = gr.Button(first["settings_sign_in"], elem_classes=["ia-mail-press-sign-in"])   # pressed by its row too
                    code_button = gr.Button(first["settings_sign_in_code"])
                    sign_out_button = gr.Button(first["settings_sign_out"])
                sign_note = gr.Markdown("", elem_id="settings-sign-note", elem_classes=["answer"])          # the answer of the three buttons
            with gr.Accordion(first["mail_step:mailbox"], open=False, elem_id="mail-step-3", elem_classes=["ia-step"]) as step_mailbox:
                steps.append(gr.Markdown(f"## {first['mail_step:mailbox']}"))
                mailbox = gr.Textbox(label=first["settings_mailbox"])
                with gr.Row():
                    folder = gr.Dropdown(choices=[], value=None, label=first["settings_folder"], scale=4)
                    folders_button = gr.Button(first["settings_folders"], scale=1)
                order_folder = gr.Dropdown(choices=_order_choices(first, {}), value="", label=first["settings_order_folder"],
                                           info=first["settings_order_folder_help"])    # the second folder, read for purchase orders only
                test_button = gr.Button(first["settings_test"])
                folder_note = gr.Markdown("", elem_id="settings-folder-note", elem_classes=["answer"])      # the answer of the two buttons above
            with gr.Accordion(first["mail_step:send"], open=False, elem_id="mail-step-4", elem_classes=["ia-step"]) as step_send:
                steps.append(gr.Markdown(f"## {first['mail_step:send']}"))
                send_via = gr.Radio(choices=_via_choices(first), value="auto", label=first["settings_send_via"])
            # "Postvak opslaan" saves steps 1 to 4: with its answer in a save bar under step 4, in reach whichever of them is open
            with gr.Row(elem_id="mailbox-savebar", elem_classes=["ia-savebar", "ia-mailbox-savebar"]):
                save_button = gr.Button(first["settings_save"], variant="primary")
                note = gr.Markdown("", elem_classes=["answer"])                       # the answer of "Postvak opslaan"
            listed = gr.State({})                        # the folders listed and the mailbox they were listed for
            with gr.Accordion(first["mail_step:read"], open=False, elem_id="mail-step-5", elem_classes=["ia-step"]) as step_read:
                steps.append(gr.Markdown(f"## {first['mail_step:read']}"))
                ai = _ai_section(gr, app, language, tab, tenant, client, mailbox, account_shown, begin, read, write, connections.select,
                                 local_now)
            step_folds = [step_ids, step_sign_in, step_mailbox, step_send, step_read]
            for carrier in steps:                        # the steps' headings of today, kept for their relabel and hidden
                carrier.visible = False

            signed = [account_shown, folder, listed, sign_note, order_folder]
            app.load(settings_opened, inputs=language, outputs=[tenant, client, mailbox, folder, send_via, account_shown, trigger_shown, listed,
                                                                 order_folder])
            gr.on(triggers=[app.load, connections.select], fn=store_checked, inputs=language, outputs=sign_note, show_progress="hidden")
            connections.select(connections_selected, inputs=[language, tenant, client], outputs=[account_shown, trigger_shown],
                               show_progress="hidden")
            saves = [*supplier_saves, sign_in_button.click(sign_in_browser, inputs=[tenant, client, mailbox, language], outputs=signed),
                     code_button.click(sign_in_code, inputs=[tenant, client, mailbox, language], outputs=signed),
                     sign_out_button.click(sign_out, inputs=[tenant, client, language], outputs=signed)]
            folders_button.click(load_folders, inputs=[tenant, client, mailbox, language], outputs=[folder, listed, folder_note, order_folder])
            test_button.click(check_connection, inputs=[tenant, client, mailbox, folder, language, order_folder], outputs=folder_note)
            mailbox_saved = save_button.click(save_settings, inputs=[tenant, client, mailbox, folder, send_via, listed, language, order_folder],
                                              outputs=[note, trigger_shown])
            saves.append(mailbox_saved)
            language.change(settings_relabel, inputs=[language, tenant, client, mailbox, send_via, listed, order_folder],
                            outputs=[intro, tenant, client, sign_in_button, code_button, sign_out_button, browser_note, account_shown, mailbox,
                                     folder, folders_button, test_button, send_via, save_button, trigger_title, trigger_shown, order_folder,
                                     note])
            reader_note = ai.note
            _extension_code(gr, app, language, current)
            # the redesign's rows and folds: read when the page loads (by the IDs of the settings file, which the same load puts in
            # the fields), and by the IDs typed in step 1 when the section is chosen, after each save and sign-in that changes what
            # they tell, at the language switch, and, only where they changed, at the page's timer, when the settings tab is chosen
            # and when a field of step 1 is left; the load alone opens the step that needs the buyer. mail_seen holds the labels as
            # the folds show them, for that comparison.
            mail_seen = gr.State([])
            folds_seen = [*step_folds, mail_seen]
            typed = [language, tenant, client]
            app.load(mail_steps_opened, inputs=language, outputs=folds_seen, show_progress="hidden")
            app.load(mailbox_status_shown, inputs=language, outputs=mailbox_status, show_progress="hidden")
            connections.select(mailbox_status_shown, inputs=typed, outputs=mailbox_status, show_progress="hidden")
            connections.select(mail_steps_labelled, inputs=typed, outputs=folds_seen, show_progress="hidden")
            for changed in (*saves[len(supplier_saves):], *ai.changes):
                changed.then(mailbox_status_shown, inputs=typed, outputs=mailbox_status, show_progress="hidden")
                changed.then(mail_steps_labelled, inputs=typed, outputs=folds_seen, show_progress="hidden")
            mailbox_saved.then(mailbox_answer_toned, inputs=[note, language], outputs=note, show_progress="hidden")
            language.change(mailbox_relabelled, inputs=typed, outputs=[setup_heading, mailbox_status, *folds_seen],
                            show_progress="hidden", queue=False)
            gr.on(triggers=[*([ticker.tick] if ticker is not None else []), settings_tab.select, tenant.blur, client.blur],
                  fn=mailbox_followed, inputs=[*typed, mailbox_status, mail_seen], outputs=[mailbox_status, *folds_seen],
                  show_progress="hidden", queue=False)
        saves += _exact_section(gr, app, language, settings_tab, read, write, lambda: live.now().clock(), ai)
        extras_tab, extras_saves, _ = extras_section.build(gr, app, language, settings_tab, read, write, ticker)
        saves += extras_saves
        (assistant_section, assistant_parts, assistant_texts, read_after, help_saves) = _assistant_section(gr, app, language, tab, read, write,
                                                                                                           local_now, ticker=ticker)
        saves += help_saves
    language.change(sections_relabelled, inputs=language,
                    outputs=[*steps, sign_note, folder_note, reader_note, rules_section, suppliers_section, assistant_section, *assistant_parts],
                    show_progress="hidden")
    language.change(lambda language_now: gr.update(label=STRINGS[language_now]["settings_connections"]), inputs=language,
                    outputs=connections)
    gr.on(triggers=[app.load, settings_tab.select, language.change, *([ticker.tick] if ticker is not None else [])], fn=restore_shown,
          inputs=[language, restore_note], outputs=[restore_row, restore_button, restore_note], show_progress="hidden", queue=False)
    restore_button.click(restore_pressed, inputs=language, outputs=[restore_note, file_line, restore_row, restore_button],
                         show_progress="hidden")
    return _Sections(sections, read_after, rail_filled, tuple(saves), help_filled)


# The section "Postvak en AI" in the settings redesign (plan of 3 December 2026, Task 5): three status rows on top, the five steps of
# today as folds (mail-step-1 to mail-step-5) and "Postvak opslaan" in a save bar under step 4. A row's action is a plain button of the
# rows' HTML, run in the browser only: it opens the fold of its step when it is closed (the page library draws a fold's label as a
# button of the class label-wrap, with the class open while it is open). An action that is today's button (data-mail-press) presses
# that button of the step, found by its class (ia-mail-press-<name>), so that today's handler runs and answers right under it, and
# puts the focus on it; the other actions put the focus on the step's first control, the checked choice.
MAILBOX_STATUS_JS = """
element.addEventListener('click', (event) => {
  const go = event.target.closest('button[data-mail-step]');
  if (!go) return;
  const step = document.getElementById('mail-step-' + go.dataset.mailStep);
  const head = step && step.querySelector('button.label-wrap');
  if (!head) return;
  if (!head.classList.contains('open')) head.click();
  const press = go.dataset.mailPress;
  let tries = 0;
  const settle = () => {                         // the page library draws a fold's content some frames after it opens
    const content = step.querySelector('[data-testid="accordion-content"]');
    const found = !content ? [] : press
      ? [...content.querySelectorAll('.ia-mail-press-' + press)].map((block) => block.matches('button') ? block : block.querySelector('button'))
      : [...content.querySelectorAll('input:not([type="hidden"]), textarea, button')];
    const shown = found.filter((control) => control && !control.disabled && control.offsetParent !== null);
    if (!shown.length && ++tries < 60) { requestAnimationFrame(settle); return; }
    const first = shown.find((control) => control.type === 'radio' && control.checked) || shown[0];
    if (press && first) {
      first.click();                             // today's button, with today's handler and its answer right under it
      first.scrollIntoView({ block: 'center' });
    } else {
      head.scrollIntoView({ block: 'start' });
    }
    (first || head).focus({ preventScroll: true });
  };
  requestAnimationFrame(settle);
});
"""


def _mail_press(step: int, press: str, word: str) -> str:
    """The action of a row that is today's button of a step: its words, and the step and the class (ia-mail-press-<press>) by which
    MAILBOX_STATUS_JS finds and presses that button."""
    return f'<button type="button" class="ia-status-go" data-mail-step="{step}" data-mail-press="{press}">{escape(word)}</button>'


def _mail_go(step: int, word: str, name: str) -> str:
    """The action of a row that leads to the choice of a step, named after its row for a screen reader (`name`)."""
    return (f'<button type="button" class="ia-status-go" data-mail-step="{step}" aria-label="{escape(name, quote=True)}">'
            f'{escape(word)}</button>')


def mailbox_status_html(*, mailbox: str, account: str | None, trigger: str, send_via: str, reader: str, reader_tone: str = "done",
                        reader_detail: str = "", strings: dict[str, str]) -> str:
    """The three status rows on top of "Postvak en AI" as HTML (status_row of aid/review/rows.py), in the language of `strings`:
    "Postvak", the state of the work mailbox (one of MAILBOX_STATES of aid/review/rail.py) in the words and tone of the rail, with the
    signed-in account (while the sign-in has lapsed, today's words of a lapse in its place) and today's sentence of the state of the
    mailbox (_trigger_text) as its detail, and as its action today's button "Aanmelden bij Microsoft" of step 2; "Verzenden", the way
    of sending (send_via) in the tone info, since it is a choice and not a state, leading to its choice in step 4; "Documenten lezen",
    what reads the documents (reader) in reader_tone with reader_detail, the line that tells a problem, when there is one, and as its
    action today's button "Copilot testen" of step 5 while Copilot reads, else leading to the choice of step 5 (MAILBOX_STATUS_JS).
    Every text is escaped."""
    from aid.review.rail import mark_word
    from aid.review.rows import status_row
    mark = rail_marks(mailbox=mailbox, exact_set=0, exact_total=1, assistant="unknown")["koppelingen"]
    signed = (strings["settings_not_signed_in"] if not account else strings["settings_lapsed"].format(account=account)
              if mailbox == "lapsed" else strings["settings_signed_in"].format(account=account))
    read_action = (_mail_press(5, "copilot-test", strings["settings_ai_test"]) if reader == "llm"
                   else _mail_go(5, strings["mailbox_go:change"], strings["mailbox_go:change_read"]))
    rows = [status_row(strings["mailbox_row:mailbox"], mark.tone, mark_word(mark, strings), " · ".join(part for part in (signed, trigger) if part),
                       _mail_press(2, "sign-in", strings["settings_sign_in"])),
            status_row(strings["mailbox_row:send"], "info", strings[f"mailbox_send:{send_via}"], "",
                       _mail_go(4, strings["mailbox_go:change"], strings["mailbox_go:change_send"])),
            status_row(strings["mailbox_row:read"], reader_tone, strings[f"mailbox_read:{reader}"], reader_detail, read_action)]
    return f'<div class="ia-status-rows">{"".join(rows)}</div>'


def mail_step_marks(settings: Settings, account: str | None, key_missing: bool, strings: dict[str, str],
                    lapsed: bool = False, ids: tuple[str | None, str | None] | None = None) -> list[tuple[str, str]]:
    """The label and the tone of each of the five steps of "Postvak en AI" (MAIL_STEPS), in the language of `strings`: the step's title
    of today and its result in one line ("1. Gegevens van de app-registratie: ingevuld"), and "done", "attention" (what the step still
    needs from the buyer), "problem" or "info". Step 1 by the tenant and the client typed in its fields (`ids`; those of the settings
    when None): valid IDs as saved are done, valid IDs not saved yet need "Postvak opslaan"; step 2 by the account signed in and
    whether its sign-in has lapsed (lapsed, as the runner notes it in its digest state: a problem, as the rail tells it); step 3 by the
    folder chosen, with the mailbox, the folder and the folder for orders as its result; step 4 by the way of sending, always set;
    step 5 by the reader, which a service without its key in the secrets store of this PC (key_missing) cannot read with. While no
    folder is chosen and no tenant, client or account is given, the assistant works from the watched folder, a complete way of working:
    steps 1 to 3 then say that it does not need them, in the tone info."""
    saved = ((settings.ms_tenant_id or "").strip(), (settings.ms_client_id or "").strip())
    typed = saved if ids is None else tuple((value or "").strip() for value in ids)
    valid = is_tenant_id(typed[0]) and is_client_id(typed[1])
    watched = not settings.mail_folder and not any(typed) and not account
    folder = " · ".join(part for part in (
        settings.mailbox, settings.mail_folder_name or settings.mail_folder,
        strings["mail_result:orders"].format(folder=settings.order_folder_name or settings.order_folder) if settings.order_folder else None)
        if part)
    reader = strings[f"settings_reader:{settings.reader}"]
    found = [("ids", "done") if valid and typed == saved else ("ids_unsaved", "attention") if valid
             else ("ids_optional", "info") if watched else ("ids_missing", "attention"),
             ("lapsed", "problem") if lapsed and account else ("signed_in", "done") if account
             else ("sign_in_optional", "info") if watched else ("not_signed_in", "attention"),
             (None, "done") if settings.mail_folder else ("folder_optional", "info") if watched else ("no_folder", "attention"),
             (f"send_{settings.send_via}", "done")]
    results = [(strings[f"mail_result:{key}"].format(account=account) if key else folder, tone) for key, tone in found]
    results.append((f"{reader}, {strings['mail_result:no_key']}", "attention") if key_missing else (reader, "done"))
    return [(strings["mail_step_label"].format(step=strings[f"mail_step:{step}"], result=result), tone)
            for step, (result, tone) in zip(MAIL_STEPS, results)]


def _extension_code(gr, app, language, current: Callable[[], Settings]) -> None:
    """The code of the browser extension, at the end of the connections: one line that cannot be edited, with a button to copy it,
    filled with capture_token of the settings file (current gives the settings in the file, or those in use) each time the page
    loads. _settings_tab builds it on the page of this PC only, with its settings file."""
    first = STRINGS["nl"]

    def extension_code_opened() -> str:
        return current().capture_token or ""

    def extension_code_relabel(language_now: str) -> dict:
        strings = STRINGS[language_now]
        return gr.update(label=strings["settings_extension_code"], info=strings["settings_extension_code_help"])

    code = gr.Textbox(label=first["settings_extension_code"], info=first["settings_extension_code_help"], interactive=False, max_lines=1,
                      buttons=["copy"], elem_classes=["ia-row", "ia-mailbox-code"])                                    # a form row with its copy button
    app.load(extension_code_opened, outputs=code)
    language.change(extension_code_relabel, inputs=language, outputs=code)


# The section "Uw regels" in the settings redesign (plan of 3 December 2026, Task 3): the unit after each field that has one, by the name
# of its class (ia-unit-<unit>) and of its word in aid/review/i18n.py (rules_unit:<unit>), which RULES_CSS of aid/review/look.py draws.
_RULE_UNITS = {"price_pct": "percent", "price_abs": "euro", "lead_time_tolerance_days": "days", "first_cases_review": "cases",
               "ask_wait_working_days": "working-days"}

# The kind of a refused field's problem (settings_problem:<kind> of aid/review/i18n.py) by its words in each language; the class
# ia-problem-<kind> on the field makes RULES_CSS draw those words under it in the page's language.
_PROBLEM_KINDS = {code: {text: key.split(":", 1)[1] for key, text in words.items() if key.startswith("settings_problem:")}
                  for code, words in STRINGS.items()}

# Run in the browser when "Ongedaan maken" is pressed, before the press hides the button: the focus goes to "Regels opslaan" beside
# it, so that it does not fall to the page and a screen reader keeps its place.
_RULES_UNDO_FOCUS_JS = "() => { const save = document.querySelector('#rules-savebar button.primary'); if (save) save.focus(); }"
# Round 2 (Task 4): after "Ongedaan maken" has hidden the save bar, with the button that had the focus, the focus goes to the rule field
# typed in last (noted by PAGE_JS as window.iaRuleTyped), or else to the first rule field, so that a keyboard keeps its place.
_RULES_UNDO_BACK_JS = """() => { setTimeout(() => {
  if (document.activeElement && document.activeElement !== document.body && document.activeElement.offsetParent !== null) return;
  const last = window.iaRuleTyped;
  const field = last && last.isConnected && last.offsetParent !== null ? last : document.querySelector('#rules-compact textarea');
  if (field) field.focus();
}, 60); }"""


def _rule_classes(field: str, *marks: str) -> list[str]:
    """The classes of a field of "Uw regels": a form row (ia-row: the label and its short help at the left, the field at the right),
    short (short-field, ia-row-narrow) where it holds a number or a time, its unit where it has one (ia-unit, and ia-unit-<unit>
    for its word), and the marks given (ia-changed, ia-refused, ia-problem-<kind>)."""
    classes = ["ia-row"]
    if field in _SHORT_FIELDS:
        classes += ["short-field", "ia-row-narrow"]
    if field in _RULE_UNITS:
        classes += ["ia-unit", f"ia-unit-{_RULE_UNITS[field]}"]
    return [*classes, *marks]


def _rule_fold_html(field: str) -> str:
    """Today's full help of a field of "Uw regels", folded under "Meer uitleg" (a <details> of the browser, which needs no handler),
    in both languages: the style rules show the one of the page's root, so that the language switch sends the fold nothing and an
    open fold stays open."""
    from aid.review.rows import ICONS
    words = "".join(f'<span lang="{code}">{escape(strings["rules_more"])}</span>' for code, strings in STRINGS.items())
    helps = "".join(f'<p lang="{code}">{escape(strings[f"settings_help:{field}"])}</p>' for code, strings in STRINGS.items())
    return f'<details class="ia-more"><summary>{ICONS["chevron"]}{words}</summary>{helps}</details>'


def _both_fold_html(full_key: str, short_key: str | None = None, question: bool = False) -> str:
    """Round 2 of the redesign (Task 4): a line that stands in the page in both languages (ia-both: the style rules show the one of
    the page's root, so that the language switch sends it nothing and an open fold stays open): the short line of `short_key`, if
    given, and today's whole text of `full_key` folded behind "Meer uitleg", or, with `question`, behind a small "?" whose name for a
    screen reader is "Meer uitleg"."""
    from aid.review.rows import ICONS
    if question:
        words = '<span class="ia-q" aria-hidden="true">?</span>' + "".join(
            f'<span class="ia-sr" lang="{code}">{escape(strings["rules_more"])}</span>' for code, strings in STRINGS.items())
    else:
        words = ICONS["chevron"] + "".join(f'<span lang="{code}">{escape(strings["rules_more"])}</span>' for code, strings in STRINGS.items())
    short = "".join(f'<span class="ia-compact-line" lang="{code}">{escape(strings[short_key])}</span>'
                    for code, strings in STRINGS.items()) if short_key else ""
    full = "".join(f'<p lang="{code}">{escape(strings[full_key])}</p>' for code, strings in STRINGS.items())
    kind = "ia-more ia-question" if question else "ia-more"
    return f'<div class="ia-both">{short}<details class="{kind}"><summary>{words}</summary>{full}</details></div>'


def _rule_fold(gr, field: str):
    """The fold of the full help right after its field (ia-more-block), a piece of HTML without a listener of its own."""
    return gr.HTML(_rule_fold_html(field), elem_classes=["ia-more-block"], apply_default_css=False, container=False, padding=False,
                   js_on_load=None)


def _rules_wired(gr, language, read: Callable[[dict[str, str]], tuple[Settings, str | None]], form: list, filled, refused, changes,
                 undo, note, saved, opened) -> None:
    """The handlers that the redesign adds to "Uw regels" (plan of 3 December 2026, Task 3), beside those of today, whose triggers,
    inputs and outputs stay as they were. form holds the fourteen fields in the order of BUYER_FIELDS; filled is what the form was
    filled with; refused holds the refused fields of the last save ({field: [the refused text, the kind of its problem]}); changes
    is the count of the changes in the save bar, undo its button "Ongedaan maken" and note the answer line of "Regels opslaan";
    saved is the event of today's save (save_buyer) and opened that of today's fill (buyer_opened). None of them writes the settings
    file.

    - rules_typed: each key typed into a field (trigger mode always_last, so that of quick keys only the last counts) compares the form
      with what it was filled with, as the save does (changed_fields): a changed field carries the mark ia-changed, which the style
      rules draw as "Gewijzigd, nog niet opgeslagen", and the bar says how many fields changed, with the old and the new value when one
      did, and shows "Ongedaan maken". A refused field keeps its mark of a refusal while it holds the text that was refused. An answer
      that says saved ("Opgeslagen", "niets gewijzigd") goes once a field is changed, so that the bar never says saved beside a change
      it has not saved; an answer of a refusal stays. It never sends a value to a field, so that nothing typed is lost.
    - rules_settled: the same as rules_typed on the change of a field, which also comes for a value pasted with Ctrl+V or the mouse;
      such a paste sends no key, so the input event of the page library does not come for it (found at the gate of Task 8). A change
      the page makes itself (a fill, a save, "Ongedaan maken") is compared too and leaves the form unmarked.
    - rules_undone ("Ongedaan maken"): the form filled again with the file's values, and what it is filled with, without the marks,
      the refusals, the count and the answer of an earlier save. A script bound to the same press first puts the focus on "Regels
      opslaan", since the press hides the button that has it.
    - rules_checked, after today's save: the marks as the form now stands, each refused field marked ia-refused and ia-problem-<kind>
      (the style rules draw the words of its problem under it, in the words of the answer line and in the page's language), the
      refusals kept for rules_typed, and the answer line given the tone of what it says (tone-done "Opgeslagen", tone-info "niets
      gewijzigd", tone-problem otherwise), each drawn with its icon. Only the changed fields are read, and the own addresses only in
      the test mode, as the save reads them. The page library's validator is not used for the words at a field: it clears them
      whenever another event that reads the field starts (a key typed elsewhere, the language switch).
    - rules_after_fill, after today's fill when the page loads and when the tab is chosen: the marks, the refusals and the count
      taken away.
    - rules_relabelled, the one listener of the section on the language switch: the count and "Ongedaan maken" in the other
      language; the answer loses its tone, as today's relabel empties it. The short help lines are the fields' own help, which
      today's relabel (buyer_relabel) gives; the folds hold both languages, and the words of the marks, the refusals and the units
      are strings of the style rules in the language of the page's root.

    Returns the events of the four handlers that give the count of the changes (rules_typed, rules_settled, rules_undone and
    rules_checked, in that order) and of rules_after_fill, after which round 2 of the redesign shows or hides the save bar
    (rules_bar_shown of _buyer_section)."""
    saved_texts = {STRINGS[code]["settings_buyer_saved"] for code in STRINGS}
    unchanged_texts = {STRINGS[code]["settings_buyer_unchanged"] for code in STRINGS}

    def value_text(field: str, text, strings: dict[str, str]) -> str:
        """A value as the bar shows it: a choice by its label, a switch as "aan" or "uit", an empty text as "leeg"."""
        if field in BUYER_SWITCHES:
            return strings["rules_on" if text is True or str(text).strip().lower() == "true" else "rules_off"]
        text = "" if text is None else str(text).strip()
        choices = {"digest": _digest_choices, "language": _language_choices}.get(field)
        if choices is not None:
            text = {value: label for label, value in choices(strings)}.get(text, text)
        return text or strings["rules_empty"]

    def changed_of(values, filled_now) -> tuple[dict, list[str]]:
        typed = dict(zip(BUYER_FIELDS, values))
        return typed, changed_fields(typed, filled_now) if isinstance(filled_now, dict) else []

    def bar(typed: dict, filled_now, changed: list[str], strings: dict[str, str]) -> tuple:
        """The count of the changes in the save bar and "Ongedaan maken": both hidden while nothing is changed."""
        if not changed:
            return gr.update(value="", visible=False), gr.update(visible=False)
        count = strings["rules_count:one"] if len(changed) == 1 else strings["rules_count:many"].format(count=len(changed))
        parts = [f'<span class="ia-changes-count">{escape(count)}</span>']
        if len(changed) == 1:
            field = changed[0]
            detail = strings["rules_one_change"].format(field=strings[f"settings_field:{field}"], old=value_text(field, filled_now.get(field), strings),
                                                        new=value_text(field, typed.get(field), strings))
            parts.append(f'<span class="ia-changes-detail">{escape(detail)}</span>')
        return gr.update(value=f'<div class="ia-changes">{"".join(parts)}</div>', visible=True), gr.update(visible=True)

    def still_refused(typed: dict, held) -> dict[str, str]:
        """The refused fields of the last save that still hold the text that was refused, with the kind of their problem."""
        if not isinstance(held, dict):
            return {}
        return {field: pair[1] for field, pair in held.items()
                if field in typed and isinstance(pair, (list, tuple)) and len(pair) == 2 and str(typed[field] or "").strip() == pair[0]}

    def marked(values, filled_now, language_now: str, held=None) -> tuple:
        typed, changed = changed_of(values, filled_now)
        kinds = still_refused(typed, held)
        marks = [gr.update(elem_classes=_rule_classes(field, *(["ia-changed"] if field in changed else []),
                                                      *(["ia-refused", f"ia-problem-{kinds[field]}"] if kinds.get(field) else
                                                        ["ia-refused"] if field in kinds else [])))
                 for field in BUYER_FIELDS]
        return (*marks, *bar(typed, filled_now, changed, STRINGS[language_now])), changed

    def refusals_of(values, filled_now, language_now: str) -> dict[str, list[str]]:
        """Each changed field that a save refuses, with the text refused and the kind of its problem, as the save reads the form:
        none for a form whose fill the page no longer knows or a settings file that cannot be read; the own addresses only in the
        test mode."""
        typed, changed = changed_of(values, filled_now)
        if not changed:
            return {}
        settings, line = read(STRINGS[language_now])
        if line is not None:
            return {}
        if not settings.test_mode:
            changed = [field for field in changed if field != "own_addresses"]
        problems = parse(typed, language_now, only=changed)[1]
        return {field: [str(typed[field] or "").strip(), _PROBLEM_KINDS[language_now].get(text, "")] for field, text in problems.items()}

    def rules_typed(*given) -> tuple:
        """A key typed into a field: the marks of the changed and the still refused fields, the count, "Ongedaan maken", and the
        answer of a save emptied once a field is changed after it."""
        values, filled_now, held, answer, language_now = given[:len(BUYER_FIELDS)], *given[len(BUYER_FIELDS):]
        shown_now, changed = marked(values, filled_now, language_now, held)
        said_saved = (answer or "").strip() in saved_texts | unchanged_texts
        return (*shown_now, gr.update(value="", elem_classes=["answer"]) if changed and said_saved else gr.update())

    def rules_settled(*given) -> tuple:
        """A field's value changed by any way, a paste with Ctrl+V or the mouse included, which sends no key and so no input event:
        the same marks, count and answer as rules_typed gives."""
        return rules_typed(*given)

    def rules_after_fill(*given) -> tuple:
        """The form filled with the file's values: no mark, no refusal and no count."""
        return (*marked(given[:len(BUYER_FIELDS)], given[-2], given[-1])[0], {})

    def rules_undone(language_now: str) -> tuple:
        """"Ongedaan maken": the file's values in the form and as what it is filled with; no mark, no refusal, no count and no answer."""
        settings, line = read(STRINGS[language_now])
        values = shown(settings, language_now)
        return (*[gr.update(value=values[field], elem_classes=_rule_classes(field)) for field in BUYER_FIELDS], values,
                gr.update(value="", visible=False), gr.update(visible=False), gr.update(value="", elem_classes=["answer"]), {})

    def rules_checked(*given) -> tuple:
        """After a save: the marks as the form now stands, each refused field marked with the kind of its problem, the refusals
        kept, and the answer's tone."""
        values, filled_now, answer, language_now = given[:len(BUYER_FIELDS)], given[-3], given[-2], given[-1]
        held = refusals_of(values, filled_now, language_now)
        text = (answer or "").strip()
        tone = "" if not text else "done" if text in saved_texts else "info" if text in unchanged_texts else "problem"
        return (*marked(values, filled_now, language_now, held)[0],
                gr.update(elem_classes=["answer", "ia-answer", f"tone-{tone}"] if tone else ["answer"]), held)

    def rules_relabelled(language_now: str, *given) -> tuple:
        """The page's language switched: the count and "Ongedaan maken" in the other language."""
        strings = STRINGS[language_now]
        typed, changed = changed_of(given[:len(BUYER_FIELDS)], given[-1])
        changes_now, _ = bar(typed, given[-1], changed, strings)
        return changes_now, gr.update(value=strings["rules_undo"], visible=bool(changed)), gr.update(elem_classes=["answer"])

    quiet = {"show_progress": "hidden", "queue": False}
    counted = [gr.on(triggers=[field.input for field in form], fn=rules_typed, inputs=[*form, filled, refused, note, language],
                     outputs=[*form, changes, undo, note], trigger_mode="always_last", **quiet),
               gr.on(triggers=[field.change for field in form], fn=rules_settled, inputs=[*form, filled, refused, note, language],
                     outputs=[*form, changes, undo, note], trigger_mode="always_last", **quiet)]
    undo.click(None, js=_RULES_UNDO_FOCUS_JS, **quiet)
    counted.append(undo.click(rules_undone, inputs=language, outputs=[*form, filled, changes, undo, note, refused], **quiet))
    counted.append(saved.then(rules_checked, inputs=[*form, filled, note, language], outputs=[*form, changes, undo, note, refused], **quiet))
    counted.append(opened.then(rules_after_fill, inputs=[*form, filled, language], outputs=[*form, changes, undo, refused], **quiet))
    language.change(rules_relabelled, inputs=[language, *form, filled], outputs=[changes, undo, note], **quiet)
    return counted


def _buyer_section(gr, app, language, settings_tab, file_line, read: Callable[[dict[str, str]], tuple[Settings, str | None]],
                   write: Callable) -> tuple:
    """The buyer's two sections of the settings tab and their events, its first two (see the module docstring): "Uw regels", the
    fourteen settings of buyer_settings.BUYER_FIELDS in the groups of BUYER_GROUPS, each field with its label and its help, under
    "Regels opslaan", the own addresses of the test mode in a part of their own that shows in the test mode only; and
    "Leveranciers", a table of the suppliers and a form for one supplier. file_line is the line of a settings file that cannot be
    read, which _settings_tab puts above the sections and the handlers here write. read gives the settings in the file (or those in
    use, with the line), and write saves into it (both of _settings_tab). The fill (buyer_opened) runs when the page loads and each
    time settings_tab is selected, and choosing "Uw regels" shows or hides the part of the own addresses by the file's test mode
    (own_part_shown). Two states of the page hold what the forms were filled with: the fourteen texts, and the supplier form with the
    supplier it was filled for, so that a save writes what the buyer changed and nothing else. Returns the two sections, which the
    language switch of _settings_tab relabels, and the events of the save and the removal of a supplier, after which the count of the
    suppliers on the rail of the settings tab is read again.

    Since the settings redesign of 3 December 2026 each rule is a form row with a short help line, its full help folded under it, and
    "Regels opslaan" with its answer stands in a save bar at the foot of "Uw regels", with the count of the changes and "Ongedaan
    maken"; the handlers that mark and count the changes are those of _rules_wired.

    Above the rules, in a column of its own (look-part), stands the control "Uiterlijk" (look-choice), the look of the page in this browser
    (aid/review/looks.py). It saves nothing and no handler of the server reads it: the page's load gives it the look stored in the
    browser, and its change sets the look and stores it, both by a script in the browser; only its words come from the server, by its
    own listener on the language switch (looks_relabelled), which sends no value, so that the look chosen stays."""
    from aid.review.looks import DEFAULT as DEFAULT_LOOK      # here, in the one function of the page that shows the control
    from aid.review.looks import LOOK_CHOSEN_JS, LOOK_READ_JS, look_choices
    first = STRINGS["nl"]

    def headers(strings: dict[str, str]) -> list[str]:
        return [strings[f"settings_supplier_column:{name}"] for name in ("name", "email", "lead_time", "review", "messages_off", "rules", "language")]

    def table(settings: Settings, strings: dict[str, str]) -> dict:
        """The table of the suppliers: their values as text, a tick as the word for yes, the rules of P26 by their words."""
        data = [[name, email, str(lead), strings["settings_tick"] if review else "", strings["settings_tick"] if off else "",
                 ", ".join(strings[f"suppliers_rule:{rule}"] for rule, on in (("incoterm", incoterm), ("price", price)) if on),
                 strings[f"language_choice:{language}"] if language else ""]
                for name, email, lead, review, off, incoterm, price, language in supplier_rows(settings)]
        return {"headers": headers(strings), "data": data}

    def choices(settings: Settings, strings: dict[str, str]) -> list[tuple[str, str]]:
        return [(strings["settings_supplier_new"], NEW_SUPPLIER)] + [(name, name) for name in supplier_names(settings)]

    def dropdown(settings: Settings, strings: dict[str, str], choice: str | None) -> tuple[dict, str]:
        """The dropdown with the suppliers of the settings, on the choice when it is one of them and else on "Leverancier
        toevoegen": (its update, the value it then has)."""
        value = choice if choice != NEW_SUPPLIER and choice in supplier_names(settings) else NEW_SUPPLIER
        return gr.update(choices=choices(settings, strings), value=value), value

    def supplier_form(settings: Settings, choice: str) -> tuple:
        """The supplier form for a value of the dropdown: (the name, the address, the lead time, the four ticks, what the form is
        filled with). A listed supplier with its values as the settings hold them and its name fixed; "Leverancier toevoegen", or
        a name the settings do not hold: the empty form with the name open."""
        if choice == NEW_SUPPLIER or choice not in supplier_names(settings):
            return gr.update(value="", interactive=True), "", "", False, False, False, False, "", dict(NEW_FORM)
        parts = supplier_shown(settings, choice)
        return (gr.update(value=choice, interactive=False), parts["email"], parts["lead_time"], parts["review"], parts["off"],
                parts["incoterm"], parts["price"], parts["language"], {"name": choice} | parts)

    def refused(problems: dict[str, str], strings: dict[str, str]) -> str:
        """The refused fields of a save, each by its label with its problem, never the value given."""
        return strings["settings_buyer_refused"].format(fields="; ".join(f"{strings[FIELD_LABELS[field]]}: {problem}"
                                                                          for field, problem in problems.items()))

    def top(line: str | None) -> str:
        """The line at the top of the tab: that of a settings file that cannot be read, in bold, or nothing."""
        return f"**{line}**" if line else ""

    def buyer_opened(language_now: str) -> tuple:
        """The page loaded, or the settings tab selected: the line of a file that cannot be read, the fourteen settings of the file
        and what the form is filled with, the table of the suppliers, their dropdown on "Leverancier toevoegen", the supplier form
        emptied, and the part of the own addresses shown while the test mode is on and hidden otherwise. With a file that cannot be
        read, the settings in use."""
        strings = STRINGS[language_now]
        settings, line = read(strings)
        values = shown(settings, language_now)
        return (top(line), *[values[field] for field in BUYER_FIELDS], values, table(settings, strings),
                dropdown(settings, strings, NEW_SUPPLIER)[0], *supplier_form(settings, NEW_SUPPLIER), gr.update(visible=settings.test_mode))

    def limit_shown(language_now: str):
        """The sentence about the authorization limit, by the state of the settings in the file (never the amount): in the tone of
        attention while no limit is set, since the assistant then never asks the approver to approve a PO again."""
        strings = STRINGS[language_now]
        unset = read(strings)[0].authorization_limit is None
        return gr.update(value=ready.limit_text(read(strings)[0], strings),
                         elem_classes=["ia-rules-limit", "ia-limit-unset"] if unset else ["ia-rules-limit"])

    def own_part_shown(language_now: str) -> dict:
        """The section "Uw regels" chosen: the part of the own addresses shown while the file's test mode is on and hidden otherwise,
        so that a toggle of the switch in the section "Koppeling met Exact" shows here; what is typed in the field stays as it is.
        With a file that cannot be read, the settings in use."""
        return gr.update(visible=read(STRINGS[language_now])[0].test_mode)

    def save_buyer(price_pct, price_abs, lead_time_tolerance_days, first_cases_review, ask_wait_working_days, buyer_name, digest,
                   digest_time, buyer_email, language_setting, approver_email, own_addresses, always_take_delivery_date,
                   sender_as_supplier_address, filled: dict | None, language_now: str) -> tuple:
        """Write the fields whose text differs from the text the form was filled with, and no other: (a note, the line of a file
        that cannot be read, the fourteen fields, what they are filled with). A refused field writes nothing and is named by its
        label, and the form keeps what was typed; nothing changed writes nothing; a file that cannot be read refuses with its
        line. While the file's test mode is off the own addresses are neither read nor written, whatever their hidden field
        holds. After a save, and when nothing was changed, the fields show the values as the file now holds them. A form whose
        fill the page no longer knows (the page was started again while the browser tab stayed open) is filled again from the
        file, and nothing is written."""
        strings = STRINGS[language_now]
        same = [gr.update()] * (len(BUYER_FIELDS) + 1)       # the fourteen fields and what they were filled with, left as they are
        settings, line = read(strings)
        if line is not None:
            return (line, top(line), *same)
        if not isinstance(filled, dict):
            values = shown(settings, language_now)
            return (strings["settings_buyer_refilled"], "", *[values[field] for field in BUYER_FIELDS], values)
        form = dict(zip(BUYER_FIELDS, (price_pct, price_abs, lead_time_tolerance_days, first_cases_review, ask_wait_working_days, buyer_name,
                                       digest, digest_time, buyer_email, language_setting, approver_email, own_addresses,
                                       always_take_delivery_date, sender_as_supplier_address)))
        changed = changed_fields(form, filled)
        if not settings.test_mode:                           # the own addresses' field is hidden then: never read or written
            changed = [field for field in changed if field != "own_addresses"]
        if not changed:                                      # nothing typed in a field shown is lost: the form shows the file as it is now
            values = shown(settings, language_now)
            return (strings["settings_buyer_unchanged"], "", *[values[field] for field in BUYER_FIELDS], values)
        values, problems = parse(form, language_now, only=changed)
        if problems:
            return (refused(problems, strings), "", *same)
        saved, note, line = write(lambda held: values, strings)
        if saved is None:
            return (note, top(line), *same)
        values = shown(saved, language_now)
        return (strings["settings_buyer_saved"], "", *[values[field] for field in BUYER_FIELDS], values)

    def supplier_chosen(choice: str | None, language_now: str) -> tuple:
        """The dropdown changed, by the buyer or by a save: the supplier form with the supplier's values as the file holds them
        (its name fixed), or the empty form for "Leverancier toevoegen", and what the form is filled with."""
        return supplier_form(read(STRINGS[language_now])[0], choice or NEW_SUPPLIER)

    def supplier_picked() -> str:
        """The buyer's own choice in the dropdown: the note of the save before it is cleared."""
        return ""

    def save_supplier(choice: str | None, name: str, email: str, lead_time: str, review: bool, off: bool, incoterm: bool, price: bool,
                      filled: dict | None, language_now: str, message_language: str | None = None) -> tuple:
        """Write the supplier of the form into the seven supplier settings, built from the file as it is read inside the lock of the
        save: (a note, the line of a file that cannot be read, the table, the dropdown, the supplier form and what it is filled
        with). Of a listed supplier only the parts the buyer changed are written, its name as the file has it; with
        "Leverancier toevoegen" the typed name, trimmed, with every value typed. Nothing is written for a typed name that is
        listed already, for a new supplier with a name and nothing else, for a listed one with nothing changed, or for a form
        whose fill the page no longer knows (or that was filled for another supplier than the one chosen), which is filled
        again."""
        strings = STRINGS[language_now]
        same = [gr.update()] * 11                            # the table, the dropdown, the eight of the form and what it was filled with
        settings, line = read(strings)
        if line is not None:
            return (line, top(line), *same)
        new = not choice or choice == NEW_SUPPLIER
        form = {"email": email, "lead_time": lead_time, "review": review, "off": off, "incoterm": incoterm, "price": price,
                "language": message_language or ""}
        if new:
            supplier, changes = (name or "").strip(), supplier_changes(form, NEW_FORM)
            if supplier == NEW_SUPPLIER:                     # the dropdown's own value for "Leverancier toevoegen" names no supplier
                return (refused({"supplier_name": strings["settings_problem:supplier_name"]}, strings), "", *same)
        elif not isinstance(filled, dict) or filled.get("name") != choice:
            return (strings["settings_buyer_refilled"], "", table(settings, strings), dropdown(settings, strings, choice)[0],
                    *supplier_form(settings, choice))
        else:
            supplier, changes = choice, supplier_changes(form, filled)
            if not changes:
                return (strings["settings_buyer_unchanged"], "", *same)
        read_inside = []                                     # the settings of the file as the save read them

        def build(held: Settings) -> dict:
            read_inside.append(held)
            if new and supplier in supplier_names(held):
                raise _Refused(strings["settings_supplier_listed"])
            values, problems = supplier_update(held, supplier, changes, language_now, chosen=not new)      # a chosen name as the file had it
            if problems:
                raise _Refused(refused(problems, strings))
            if new and not changes:
                raise _Refused(strings["settings_supplier_empty"])
            return values

        saved, note, line = write(build, strings)
        if saved is None and note == strings["settings_supplier_listed"]:      # the list as the file has it, to choose the supplier in
            return (note, "", table(read_inside[-1], strings), dropdown(read_inside[-1], strings, NEW_SUPPLIER)[0], *[gr.update()] * 9)
        if saved is None:
            return (note, top(line), *same)
        shown_choice, kept = dropdown(saved, strings, supplier)
        return (strings["settings_buyer_saved"], "", table(saved, strings), shown_choice, *supplier_form(saved, kept))

    def remove_supplier(choice: str | None, language_now: str) -> tuple:
        """Take the supplier chosen out of the seven settings, its name as the file has it: (a note, the line of a file that cannot
        be read, the table, the dropdown on "Leverancier toevoegen", the supplier form emptied and what it is filled with)."""
        strings = STRINGS[language_now]
        same = [gr.update()] * 11
        if not choice or choice == NEW_SUPPLIER:
            return (strings["settings_supplier_choose"], gr.update(), *same)
        settings, line = read(strings)
        if line is not None:
            return (line, top(line), *same)
        gone = []                                            # the file no longer holds the supplier: nothing to take out

        def build(held: Settings) -> dict:
            if choice not in supplier_names(held):
                gone.append(choice)
                return {}
            return without_supplier(held, choice)

        saved, note, line = write(build, strings)
        if saved is None:
            return (note, top(line), *same)
        return (strings["settings_buyer_unchanged" if gone else "settings_buyer_saved"], "", table(saved, strings),
                dropdown(saved, strings, NEW_SUPPLIER)[0], *supplier_form(saved, NEW_SUPPLIER))

    def buyer_relabel(language_now: str, digest_now: str | None, language_setting_now: str | None, choice_now: str | None) -> tuple:
        """The page's language switched: the buyer's part in the other language, with what is typed and chosen kept. The note of
        the main save is cleared; the note of a supplier save stays until the buyer's own choice in the dropdown."""
        strings = STRINGS[language_now]
        settings, line = read(strings)
        fields = []
        for field in BUYER_FIELDS:
            update = {"label": strings[f"settings_field:{field}"], "info": strings[f"settings_short:{field}"]}
            if field == "digest":
                update |= {"choices": _digest_choices(strings), "value": digest_now}
            elif field == "language":
                update |= {"choices": _language_choices(strings), "value": language_setting_now}
            fields.append(gr.update(**update))
        relabelled = gr.update(label=strings["settings_supplier_choice"], choices=choices(settings, strings),
                               value=dropdown(settings, strings, choice_now)[1])
        has_suppliers = bool(table(settings, strings)["data"])
        return (top(line), *[f"## {strings[f'settings_group:{group}']}" for group, _ in BUYER_GROUPS], *fields, ready.limit_text(settings, strings),
                gr.update(value=strings["settings_buyer_save"]), "", f"### {strings['settings_suppliers']}",
                strings["settings_suppliers_help"], table(settings, strings),
                gr.update(value=strings["settings_suppliers_empty"], visible=not has_suppliers), relabelled,
                gr.update(label=strings["settings_supplier_name"]), gr.update(label=strings["settings_supplier_email"]),
                gr.update(label=strings["settings_supplier_lead_time"]), gr.update(label=strings["settings_supplier_review"]),
                gr.update(label=strings["settings_supplier_messages_off"]), gr.update(label=strings["settings_supplier_incoterm"]),
                gr.update(label=strings["settings_supplier_price"]),
                gr.update(label=strings["settings_supplier_language"], info=strings["settings_supplier_language_info"],
                          choices=_message_language_choices(strings)), gr.update(value=strings["settings_supplier_save"]),
                gr.update(value=strings["settings_supplier_remove"]))

    def looks_relabelled(language_now: str) -> dict:
        """The page's language switched: the control "Uiterlijk" in the other language, its look as the browser has it."""
        strings = STRINGS[language_now]
        return gr.update(label=strings["look_choice"], info=strings["look_choice_help"], choices=look_choices(strings))

    def suppliers_table_shown(data, language_now: str) -> tuple:
        """The suppliers table changed or opened: show the table while it holds suppliers, or the empty-state line in its place."""
        has_rows = _table_has_rows(data)
        return (gr.update(visible=has_rows),
                gr.update(value=STRINGS[language_now]["settings_suppliers_empty"], visible=not has_rows))

    with gr.Tab(first["settings_section:rules"], id="regels") as rules_section:
        headings, fields = [], {}
        for group, names in BUYER_GROUPS:            # today's four headings: the hidden carriers of their relabel (round 2, Task 4)
            headings.append(gr.Markdown(f"## {first[f'settings_group:{group}']}"))
        for heading in headings:
            heading.visible = False

        def rule(field: str) -> None:
            """One rule of the form: its field, and today's full help folded right after it (behind the "?" of PAGE_JS)."""
            label, info, row = first[f"settings_field:{field}"], first[f"settings_short:{field}"], _rule_classes(field)
            if field == "digest":
                fields[field] = gr.Radio(choices=_digest_choices(first), value=None, label=label, info=info, elem_classes=row)
            elif field == "language":
                fields[field] = gr.Radio(choices=_language_choices(first), value=None, label=label, info=info, elem_classes=row)
            elif field in BUYER_SWITCHES:                # the two switches of P26, ticks
                fields[field] = gr.Checkbox(value=False, label=label, info=info, elem_classes=row)
            else:
                fields[field] = gr.Textbox(label=label, info=info, elem_classes=row)
            _rule_fold(gr, field)

        # Round 2 (Task 4): the rules under three headings of their own (COMPACT_GROUPS), the save bar of round 1 at the right of the
        # first heading, shown only while something is changed (rules_bar_shown), the digest and its time on one row, the own
        # addresses of the test mode among the messages, and the control "Uiterlijk" last.
        compact_heads = []
        with gr.Column(elem_id="rules-compact"):
            for group, names in COMPACT_GROUPS:
                heading = f"## {first[f'compact_group:{group}']}"
                if group == "handle":
                    with gr.Row(elem_id="rules-first-head"):
                        compact_heads.append(gr.Markdown(heading, elem_id=f"rules-head-{group}", elem_classes=["ia-compact-head"]))
                        with gr.Row(elem_id="rules-savebar", elem_classes=["ia-savebar"], visible=False) as savebar:
                            with gr.Column(scale=1, min_width=0):
                                changes = gr.HTML("", visible=False, elem_id="rules-changes", apply_default_css=False, container=False,
                                                  padding=False, js_on_load=None)
                                note = gr.Markdown("", elem_id="settings-buyer-note", elem_classes=["answer"])
                            undo = gr.Button(first["rules_undo"], visible=False, elem_id="rules-undo", variant="secondary")
                            save_button = gr.Button(first["settings_buyer_save"], variant="primary")
                else:
                    compact_heads.append(gr.Markdown(heading, elem_id=f"rules-head-{group}", elem_classes=["ia-compact-head"]))
                for field in names:
                    if field == "own_addresses":         # in the test mode only (buyer_opened, own_part_shown)
                        with gr.Column(visible=False, elem_id="settings-own-addresses") as own_part:
                            rule(field)
                    elif field == "digest":
                        with gr.Row(elem_id="rules-digest-row"):
                            rule("digest")
                            rule("digest_time")
                    elif field != "digest_time":
                        rule(field)
                if group == "messages":
                    limit = gr.Markdown(ready.limit_text(read(first)[0], first), elem_classes=["ia-rules-limit"])
            with gr.Column(elem_id="look-part"):
                look_choice = gr.Radio(choices=look_choices(first), value=DEFAULT_LOOK, label=first["look_choice"],
                                       info=first["look_choice_help"], elem_id="look-choice", elem_classes=["ia-row"])
                # round 2 (Task 4): its help folded after it in both languages, behind the "?" of PAGE_JS; the line shows a short one
                gr.HTML(_both_fold_html("look_choice_help"), elem_classes=["ia-more-block"], apply_default_css=False, container=False,
                        padding=False, js_on_load=None)
        filled = gr.State(None)                      # the fourteen texts the form was filled with
        refusals = gr.State({})                      # the refused fields of the last save (_rules_wired)
    with gr.Tab(first["settings_section:suppliers"], id="leveranciers") as suppliers_section:
        # The settings redesign (Task 4): the help line with "Leverancier toevoegen" at its right; below it the search and the table
        # at the left and the form of one supplier at the right, one column, so that more rules per supplier are more rows of it.
        # The table and the dropdown of today stay, hidden by a class: the handlers of today fill them, the new ones (_suppliers_wired)
        # draw the table of HTML from the file and put a row's supplier into the dropdown.
        # Round 2 (Task 4): the search, its count, the "?" with the section's help and "Leverancier toevoegen" on one line; today's
        # help line stays as the hidden carrier of its relabel. The form is hidden until a row is picked or "Leverancier toevoegen"
        # is pressed (supplier_form_opened), and has a close button of its own (supplier_form_closed).
        with gr.Row(elem_id="suppliers-head"):
            with gr.Column(scale=1, min_width=0, visible=False):
                suppliers_title = gr.Markdown(f"### {first['settings_suppliers']}", visible=False)       # the section's label names it
                suppliers_help = gr.Markdown(first["settings_suppliers_help"])
            suppliers_help.visible = False
            with gr.Row(elem_id="suppliers-tools") as suppliers_tools:
                suppliers_search = gr.Textbox(label=first["suppliers_search"], placeholder=first["suppliers_search_placeholder"],
                                              show_label=False, container=False, lines=1, max_lines=1, elem_id="suppliers-search")
                suppliers_count = gr.HTML("", elem_id="suppliers-count", apply_default_css=False, container=False, padding=False,
                                          js_on_load=SUPPLIERS_COUNT_JS)
            gr.HTML(_both_fold_html("settings_suppliers_help", question=True), elem_id="suppliers-help-q", apply_default_css=False,
                    container=False, padding=False, js_on_load=None)
            suppliers_add = gr.Button(first["settings_supplier_new"], elem_id="suppliers-add", scale=0)
        with gr.Row(elem_id="suppliers-body"):
            with gr.Column(elem_id="suppliers-list", scale=1, min_width=0):
                suppliers = gr.Dataframe(value={"headers": headers(first), "data": []}, visible=False, interactive=False, wrap=True,
                                         elem_classes=["ia-hidden-carrier"])
                suppliers_empty = gr.Markdown(first["settings_suppliers_empty"], visible=True, elem_id="settings-suppliers-empty",
                                              elem_classes=["empty-line"])
                suppliers_table = gr.HTML("", elem_id="suppliers-table", apply_default_css=False, container=False, padding=False,
                                          js_on_load=SUPPLIERS_TABLE_JS)
            with gr.Column(elem_id="supplier-form", scale=0, min_width=280, visible=False) as supplier_form_part:
                with gr.Row(elem_id="supplier-form-head"):
                    supplier_title = gr.HTML(f'<h3 class="ia-supplier-title">{escape(first["suppliers_new_title"])}</h3>',
                                             elem_id="supplier-form-title", apply_default_css=False, container=False, padding=False,
                                             js_on_load=None)
                    supplier_close = gr.Button(first["compact_close"], elem_id="supplier-form-close", size="sm", scale=0)
                supplier = gr.Dropdown(choices=[(first["settings_supplier_new"], NEW_SUPPLIER)], value=NEW_SUPPLIER,
                                       label=first["settings_supplier_choice"], elem_classes=["ia-hidden-carrier"])
                name = gr.Textbox(label=first["settings_supplier_name"], elem_classes=["ia-supplier-name"])
                email = gr.Textbox(label=first["settings_supplier_email"])
                lead_time = gr.Textbox(label=first["settings_supplier_lead_time"], elem_classes=["ia-supplier-lead"])
                review = gr.Checkbox(value=False, label=first["settings_supplier_review"])
                off = gr.Checkbox(value=False, label=first["settings_supplier_messages_off"])
                incoterm = gr.Checkbox(value=False, label=first["settings_supplier_incoterm"])      # the two rules of P26
                price = gr.Checkbox(value=False, label=first["settings_supplier_price"])
                message_language = gr.Dropdown(choices=_message_language_choices(first), value="", label=first["settings_supplier_language"],
                                               info=first["settings_supplier_language_info"], elem_id="supplier-message-language")
                supplier_save = gr.Button(first["settings_supplier_save"], variant="primary")
                supplier_note = gr.Markdown("", elem_id="settings-supplier-note", elem_classes=["answer"])
                supplier_remove_ask = gr.Button(first["settings_supplier_remove"], elem_id="supplier-remove-ask", visible=False)
                with gr.Row(visible=False, elem_id="supplier-remove-confirm") as supplier_confirm:      # the question, in place
                    supplier_question = gr.HTML("", elem_id="supplier-remove-question", apply_default_css=False, container=False,
                                                padding=False, js_on_load=None)
                    supplier_remove = gr.Button(first["suppliers_remove_yes"], variant="stop")
                    supplier_keep = gr.Button(first["suppliers_keep"], elem_id="supplier-keep")
                supplier_filled = gr.State(None)             # the supplier form as it was filled, with the supplier it was filled for

    form = [fields[field] for field in BUYER_FIELDS]
    supplier_form_fields = [name, email, lead_time, review, off, incoterm, price, message_language]
    supplier_shown_again = [supplier_note, file_line, suppliers, supplier, *supplier_form_fields, supplier_filled]
    opened = gr.on(triggers=[app.load, settings_tab.select], fn=buyer_opened, inputs=language,
                   outputs=[file_line, *form, filled, suppliers, supplier, *supplier_form_fields, supplier_filled, own_part])
    gr.on(triggers=[app.load, settings_tab.select, suppliers_section.select, suppliers.change], fn=suppliers_table_shown,
          inputs=[suppliers, language], outputs=[suppliers, suppliers_empty], show_progress="hidden", queue=False)
    rules_section.select(own_part_shown, inputs=language, outputs=own_part)        # the switch of the test mode stands in another section
    gr.on(triggers=[app.load, settings_tab.select, rules_section.select], fn=limit_shown, inputs=language, outputs=limit, show_progress="hidden")
    saved = save_button.click(save_buyer, inputs=[*form, filled, language], outputs=[note, file_line, *form, filled])
    counted = _rules_wired(gr, language, read, form, filled, refusals, changes, undo, note, saved, opened)

    def rules_bar_shown(count_html: str | None, answer: str | None) -> dict:
        """Round 2 (Task 4): the save bar of "Uw regels" shown while its count of the changes says something or its answer line
        holds an answer (a save's "Opgeslagen", which the next change empties, or a refusal), and hidden while nothing is changed
        and nothing is answered; after each handler of round 1 that gives that count, after the form is filled anew and after
        today's relabel, which clears the answer."""
        return gr.update(visible=bool((count_html or "").strip() or (answer or "").strip()))

    typed_event, settled_event, undone_event, checked_event, filled_event = counted
    for counting in counted:
        shown_bar = counting.then(rules_bar_shown, inputs=[changes, note], outputs=savebar, show_progress="hidden", queue=False)
        if counting is undone_event:          # the press hid the bar with its button: the focus back on the field (in the browser)
            shown_bar.then(None, js=_RULES_UNDO_BACK_JS, show_progress="hidden", queue=False)
    # The dropdown's change (the buyer's choice, or the value a save or a removal gave it) fills the form and leaves the note of a
    # save alone; the buyer's own choice (input) clears that note.
    supplier.change(supplier_chosen, inputs=[supplier, language], outputs=[*supplier_form_fields, supplier_filled])
    supplier.input(supplier_picked, outputs=supplier_note)
    saves = (supplier_save.click(save_supplier, inputs=[supplier, *supplier_form_fields[:-1], supplier_filled, language, message_language],
                                 outputs=supplier_shown_again),
             supplier_remove.click(remove_supplier, inputs=[supplier, language], outputs=supplier_shown_again))
    relabelled = language.change(buyer_relabel, inputs=[language, fields["digest"], fields["language"], supplier],
                                 outputs=[file_line, *headings, *form, limit, save_button, note, suppliers_title, suppliers_help, suppliers,
                                          suppliers_empty, supplier, *supplier_form_fields, supplier_save, supplier_remove], queue=False)
    relabelled.then(rules_bar_shown, inputs=[changes, note], outputs=savebar, show_progress="hidden", queue=False)
    picked, added = _suppliers_wired(gr, app, language, read, choices, supplier_form, {
        "section": suppliers_section, "supplier": supplier, "carrier": suppliers, "search": suppliers_search, "table": suppliers_table,
        "count": suppliers_count, "title": supplier_title, "add": suppliers_add, "opener": supplier_remove_ask, "confirm": supplier_confirm,
        "question": supplier_question, "remove": supplier_remove, "keep": supplier_keep, "form": [*supplier_form_fields, supplier_filled],
        "note": supplier_note, "tools": suppliers_tools, "removed": saves[1], "relabelled": relabelled})

    def supplier_form_opened() -> dict:
        """Round 2 (Task 4): a row of the table picked, or "Leverancier toevoegen" pressed: the form of one supplier shown."""
        return gr.update(visible=True)

    def supplier_form_closed() -> dict:
        """Round 2 (Task 4): the form's close button: the form hidden, and the table at the full width of the section; the supplier
        chosen stays chosen, and nothing is read or written."""
        return gr.update(visible=False)

    def compact_relabelled(language_now: str) -> tuple:
        """Round 2 (Task 4), the one listener of the lane on the language switch: the three headings of "Uw regels" and the close
        button of the supplier form in the other language. The other words of the lane are strings of the style rules in the
        language of the page's root, or stand in the page in both languages."""
        strings = STRINGS[language_now]
        return (*[f"## {strings[f'compact_group:{group}']}" for group, _ in COMPACT_GROUPS], gr.update(value=strings["compact_close"]))

    quiet = {"show_progress": "hidden", "queue": False}
    picked.then(supplier_form_opened, outputs=supplier_form_part, **quiet).then(None, js=_SUPPLIER_FORM_INTO_VIEW_JS, **quiet)
    added.then(supplier_form_opened, outputs=supplier_form_part, **quiet).then(None, js=_SUPPLIER_NAME_FOCUS_JS, **quiet)
    supplier_close.click(supplier_form_closed, outputs=supplier_form_part, **quiet).then(None, js=_SUPPLIER_CLOSED_FOCUS_JS, **quiet)
    language.change(compact_relabelled, inputs=language, outputs=[*compact_heads, supplier_close], **quiet)
    app.load(None, outputs=look_choice, js=LOOK_READ_JS, show_progress="hidden", queue=False)
    look_choice.change(None, inputs=look_choice, js=LOOK_CHOSEN_JS, show_progress="hidden", queue=False)
    language.change(looks_relabelled, inputs=language, outputs=look_choice, show_progress="hidden", queue=False)
    return rules_section, suppliers_section, saves


# The section "Leveranciers" of the settings redesign (plan of 3 December 2026, Task 4). The table of the suppliers is a small piece
# of HTML (suppliers_table_html), drawn from the settings file, whose row chooses the supplier in the page's own dropdown; that
# dropdown and the table of today stay in the page, hidden by a class (ia-hidden-carrier), so that every handler of today keeps its
# triggers, inputs and outputs. A click on a row sends the row's name (SUPPLIERS_TABLE_JS); the name stands in an attribute and as
# the text of the row's button, escaped, so that a name with any sign stays text.
SUPPLIERS_TABLE_JS = """
element.addEventListener('click', (event) => {
  const row = event.target.closest('tr[data-supplier]');
  if (row) trigger('click', { supplier: row.dataset.supplier });
});
"""
# The count beside the search is a polite live region, so that a screen reader says "3 van 22 leveranciers" while the buyer types.
SUPPLIERS_COUNT_JS = "element.setAttribute('role', 'status'); element.setAttribute('aria-live', 'polite');"
# After "Leverancier toevoegen" the focus goes to the field of the name, which the press has emptied and opened; after "Leverancier
# verwijderen", which hides itself while the question stands in its place, to "Laten staan", the safe answer, which the question's
# sentence describes (and the row of the question is a group named by it), so that a screen reader reads the sentence; from "Laten
# staan" back to "Leverancier verwijderen", once the server has shown it again; and after the removal, which hides the question and its buttons, to the search, or to
# "Leverancier toevoegen" when no supplier is left and the search is not shown.
_SUPPLIER_KEEP_FOCUS_JS = """() => { setTimeout(() => {
  const row = document.querySelector('#supplier-remove-confirm');
  if (row) { row.setAttribute('role', 'group'); row.setAttribute('aria-labelledby', 'supplier-remove-sentence'); }
  const press = document.querySelector('#supplier-keep');
  if (press) { press.setAttribute('aria-describedby', 'supplier-remove-sentence'); press.focus(); }
}, 80); }"""
_SUPPLIER_REMOVED_FOCUS_JS = """() => { setTimeout(() => {
  const search = document.querySelector('#suppliers-search textarea, #suppliers-search input');
  const press = search && search.offsetParent !== null ? search : document.querySelector('#suppliers-add');
  if (press) press.focus();
}, 300); }"""
# In a narrow or zoomed window the form stands below the table: after a row has chosen its supplier, the form is scrolled into view
# when it stands below the table and out of sight, so that the buyer sees what the row filled; beside the table nothing moves.
_SUPPLIER_FORM_INTO_VIEW_JS = """() => { setTimeout(() => {
  const form = document.querySelector('#supplier-form'), list = document.querySelector('#suppliers-list');
  if (!form || !list) return;
  const top = form.getBoundingClientRect().top;
  if (top >= list.getBoundingClientRect().bottom - 1 && (top < 0 || top > window.innerHeight - 64)) form.scrollIntoView({ block: 'start' });
}, 80); }"""
# Round 2 (Task 4): after the form's close button, which the press hides with the form, the focus goes to the chosen supplier's row
# in the table, or to "Leverancier toevoegen" when no row is chosen.
_SUPPLIER_CLOSED_FOCUS_JS = """() => { setTimeout(() => {
  const press = document.querySelector('#suppliers-table tr.is-chosen button') || document.querySelector('#suppliers-add');
  if (press) press.focus();
}, 120); }"""
_SUPPLIER_ASK_FOCUS_JS = """() => { let tries = 0; const go = () => {
  const press = document.querySelector('#supplier-remove-ask');
  if (press && press.offsetParent !== null) press.focus(); else if (tries++ < 30) setTimeout(go, 50);
}; setTimeout(go, 80); }"""
_SUPPLIER_NAME_FOCUS_JS = """() => { setTimeout(() => {
  const field = document.querySelector('#supplier-form .ia-supplier-name textarea, #supplier-form .ia-supplier-name input');
  if (field) field.focus();
}, 80); }"""


def _message_language_choices(strings: dict[str, str]) -> list[tuple[str, str]]:
    """The choices of the language of a supplier's messages: the language of the settings ("" ), Dutch, English, German."""
    return [(strings[f"language_choice:{code}"], code) for code in ("", "nl", "en", "de")]


def _supplier_found(row: Sequence, wanted: str) -> bool:
    """Whether a row of supplier_rows holds the search text (casefolded and trimmed) in its name or its address; no text finds all."""
    return not wanted or wanted in str(row[0]).casefold() or wanted in str(row[1] or "").casefold()


def suppliers_table_html(rows: list[list], chosen: str | None, query: str | None, strings: dict[str, str]) -> str:
    """The table of the suppliers as HTML, for the rows of buyer_settings.supplier_rows (name, address or "", lead time in days or
    "", always to the buyer, no questions by itself): those whose name or address holds the search text, without regard to case.
    Each row carries its name in data-supplier and has one button, its name; the chosen supplier's row is marked (is-chosen, with a
    chevron) and its button is aria-current. A tick is the word for yes with a check icon; a missing address is a muted "geen
    e-mailadres" with an icon, a missing lead time a muted "geen levertijd"; a lead time carries its unit. Every text is escaped; an
    address may wrap after its "@" and its dots (<wbr>), and each head carries the class of its column's width.
    No rows give "" (the page's line for no suppliers says so); a search that keeps none gives the line that says so."""
    from aid.review.rows import ICONS
    if not rows:
        return ""
    wanted = (query or "").strip().casefold()
    found = [row for row in rows if _supplier_found(row, wanted)]
    if not found:
        return f'<p class="ia-suppliers-none-found">{escape(strings["suppliers_none_found"].format(query=(query or "").strip()))}</p>'
    yes = f'<span class="ia-suppliers-yes">{ICONS["check"]}<span>{escape(strings["settings_tick"])}</span></span>'

    def lead(days) -> str:
        if days is None or days == "":
            return f'<span class="ia-suppliers-none"><span>{escape(strings["suppliers_no_lead_time"])}</span></span>'
        unit = strings["suppliers_day"] if str(days) == "1" else strings["suppliers_days"]
        return f'<span class="ia-days">{escape(str(days))} <span class="ia-unit">{escape(unit)}</span></span>'

    def rules(incoterm: bool, price: bool) -> str:
        """The rules of P26 of a supplier, as a line under its name: "Niet naar u:" and each rule its word with a check icon; ""
        without one. A column of their own would leave the address too little room at 1366 pixels."""
        words = "".join(f'<span class="ia-suppliers-yes">{ICONS["check"]}<span>{escape(strings[f"suppliers_rule:{rule}"])}</span></span>'
                        for rule, on in (("incoterm", incoterm), ("price", price)) if on)
        head = f'<span class="ia-suppliers-rules-head">{escape(strings["settings_supplier_column:rules"])}:</span>'
        return f'<span class="ia-suppliers-rules">{head}{words}</span>' if words else ""

    lines = []
    for name, email, days, review, off, *ruled in found:
        incoterm, price, message_language = (list(ruled) + [False, False, ""])[:3]          # a row of five, as before P26, has no rules
        named, mine = escape(str(name)), name == chosen
        address = (escape(str(email)).replace("@", "@<wbr>").replace(".", ".<wbr>") if email else
                   f'<span class="ia-suppliers-none">{ICONS["info"]}<span>{escape(strings["suppliers_no_email"])}</span></span>')
        row_mark, button_mark = (' class="is-chosen"', ' aria-current="true"') if mine else ("", "")
        lines.append(f'<tr data-supplier="{named}"{row_mark}>'
                     f'<td class="ia-suppliers-name"><button type="button" data-supplier="{named}"{button_mark}>'
                     f'{named}</button>{ICONS["chevron"] if mine else ""}{rules(incoterm, price)}</td><td>{address}</td>'
                     f'<td class="ia-num">{lead(days)}</td><td>{yes if review else ""}</td><td>{yes if off else ""}</td>'
                     f'<td>{escape(strings[f"language_choice:{message_language}"]) if message_language else ""}</td></tr>')
    heads = [strings["settings_supplier_column:name"], strings["settings_supplier_column:email"], strings["suppliers_column:lead_time"],
             strings["settings_supplier_column:review"], strings["settings_supplier_column:messages_off"],
             strings["settings_supplier_column:language"]]
    columns = ("ia-col-name", "ia-col-email", "ia-num ia-col-lead", "ia-col-review", "ia-col-off", "ia-col-language")        # widths in SUPPLIERS_CSS
    head = "".join(f'<th scope="col" class="{column}">{escape(text)}</th>' for column, text in zip(columns, heads))
    return (f'<div class="ia-suppliers-scroll ia-scroll"><table class="ia-suppliers" aria-label="{escape(strings["settings_suppliers"])}">'
            f'<thead><tr>{head}</tr></thead><tbody>{"".join(lines)}</tbody></table></div>')


def suppliers_count_line(rows: list[list], query: str | None, strings: dict[str, str]) -> str:
    """The line beside the search: how many suppliers there are and how many have no address ("22 leveranciers · 1 zonder
    e-mailadres"), or, while a search is typed, how many of them it shows ("3 van 22 leveranciers"); "" without suppliers."""
    if not rows:
        return ""
    wanted, total = (query or "").strip().casefold(), len(rows)
    if wanted:
        return strings["suppliers_found"].format(shown=sum(1 for row in rows if _supplier_found(row, wanted)), total=total)
    line = strings["suppliers_count_one"] if total == 1 else strings["suppliers_count"].format(n=total)
    missing = sum(1 for row in rows if not row[1])
    return f"{line} · {strings['suppliers_without_email'].format(n=missing)}" if missing else line


def _suppliers_wired(gr, app, language, read: Callable[[dict[str, str]], tuple[Settings, str | None]], choices: Callable,
                     form_for: Callable, parts: dict) -> None:
    """The new handlers of the section "Leveranciers" (plan of 3 December 2026, Task 4), bound beside those of _buyer_section, which
    stay as they are. parts names the section's blocks; choices gives the dropdown's choices for the settings and form_for the
    supplier form for a value of the dropdown (both of _buyer_section). The table (suppliers-table), its count and the form's title
    are drawn again at the page's load, at the section's select, at each key of the search (the last one counts), at each change of
    the dropdown and at each change of the hidden table of today, which every save, removal and fill of today gives
    (suppliers_filtered). A row's click puts its supplier into the dropdown, whose change of today fills the form
    (supplier_row_picked). "Leverancier toevoegen" puts the dropdown on its first choice and empties the form, which the change of
    the dropdown does not when it is on that choice already (supplier_added). "Leverancier verwijderen" only asks, in place
    (supplier_remove_asked): the removal of today is bound to the button of the question, "Verwijderen", and "Laten staan", another
    supplier chosen and the removal itself close the question (supplier_remove_closed). "Leverancier verwijderen" shows only while a
    supplier is chosen, and the search with its count only while there are suppliers. One listener relabels the new words on the
    language switch (suppliers_relabelled) without sending a value to the search or a visibility to the question, so that what is
    typed and an open question stay; since buyer_relabel of today gives the button of the question the words "Leverancier
    verwijderen" at every switch, a handler bound after it gives it its own word again (supplier_remove_worded). Scripts in the
    browser move the focus (see above) and, where the form stands below the table, bring the form into view after a row is chosen.
    The page's timer touches nothing of this section. Returns the events of a row's click and of "Leverancier toevoegen", after
    which round 2 of the redesign opens the form (supplier_form_opened of _buyer_section)."""
    supplier, carrier, search, table, count, title = (parts[key] for key in ("supplier", "carrier", "search", "table", "count", "title"))
    add, opener, confirm, question, remove, keep = (parts[key] for key in ("add", "opener", "confirm", "question", "remove", "keep"))
    form, note, section, tools = parts["form"], parts["note"], parts["section"], parts["tools"]

    def listed(language_now: str) -> tuple[Settings, list[list], dict[str, str]]:
        strings = STRINGS[language_now]
        settings = read(strings)[0]
        return settings, supplier_rows(settings), strings

    def form_title(settings: Settings, choice: str | None, strings: dict[str, str]) -> str:
        named = choice if choice and choice != NEW_SUPPLIER and choice in supplier_names(settings) else None
        return f'<h3 class="ia-supplier-title">{escape(named if named else strings["suppliers_new_title"])}</h3>'

    def asked_text(choice: str | None, strings: dict[str, str]) -> str:
        return f'<p id="supplier-remove-sentence">{escape(strings["suppliers_remove_question"].format(name=choice))}</p>'

    def suppliers_filtered(query: str | None, choice: str | None, language_now: str) -> tuple:
        """The table drawn again for the search and the supplier chosen, with its count line, the title of the form, and the row of
        the search shown only while there are suppliers to search."""
        settings, rows, strings = listed(language_now)
        return (suppliers_table_html(rows, choice, query, strings), suppliers_count_line(rows, query, strings), form_title(settings, choice, strings),
                gr.update(visible=bool(rows)))

    def supplier_row_picked(event: gr.EventData, language_now: str) -> tuple:
        """A row of the table clicked: (the dropdown on its supplier, with the choices of the file; the note of a save cleared, as
        the buyer's own choice in the dropdown clears it). A name the file does not hold changes nothing."""
        data = getattr(event, "_data", None)
        name = data.get("supplier") if isinstance(data, dict) else None
        settings, rows, strings = listed(language_now)
        if not isinstance(name, str) or name == NEW_SUPPLIER or name not in supplier_names(settings):
            return gr.update(), gr.update()
        return gr.update(choices=choices(settings, strings), value=name), ""

    def supplier_added(language_now: str) -> tuple:
        """"Leverancier toevoegen": (the dropdown on that choice, the form emptied with the name open and what it is filled with,
        the note cleared, the question closed, and its press hidden, since a new supplier has nothing to remove). Nothing is written."""
        settings, rows, strings = listed(language_now)
        return (gr.update(choices=choices(settings, strings), value=NEW_SUPPLIER), *form_for(settings, NEW_SUPPLIER), "",
                gr.update(visible=False), gr.update(visible=False))

    def supplier_remove_asked(choice: str | None, language_now: str) -> tuple:
        """"Leverancier verwijderen": (the row of the question shown, its sentence for the supplier chosen, the press hidden while it
        asks, the note cleared); without a supplier chosen the row stays closed and the note says to choose one first."""
        strings = STRINGS[language_now]
        if not choice or choice == NEW_SUPPLIER:
            return gr.update(visible=False), "", gr.update(visible=True), strings["settings_supplier_choose"]
        return gr.update(visible=True), asked_text(choice, strings), gr.update(visible=False), ""

    def supplier_remove_closed(choice: str | None) -> tuple:
        """"Laten staan", another supplier chosen, or the removal pressed: the question closed, and its press shown again while a
        supplier is chosen (a new supplier, as after a removal, has nothing to remove)."""
        return gr.update(visible=False), gr.update(visible=bool(choice) and choice != NEW_SUPPLIER)

    def supplier_remove_worded(language_now: str) -> dict:
        """After buyer_relabel of today, which words the button of the question as "Leverancier verwijderen": its own word again."""
        return gr.update(value=STRINGS[language_now]["suppliers_remove_yes"])

    def suppliers_relabelled(language_now: str, query: str | None, choice: str | None) -> tuple:
        """The page's language switched: the new words of the section in that language, the question for the supplier chosen
        (shown or not, as it was), the table, its count and the form's title."""
        settings, rows, strings = listed(language_now)
        asked = "" if not choice or choice == NEW_SUPPLIER else asked_text(choice, strings)
        return (gr.update(label=strings["suppliers_search"], placeholder=strings["suppliers_search_placeholder"]),
                gr.update(value=strings["settings_supplier_new"]), gr.update(value=strings["settings_supplier_remove"]), asked,
                gr.update(value=strings["suppliers_keep"]), suppliers_table_html(rows, choice, query, strings),
                suppliers_count_line(rows, query, strings), form_title(settings, choice, strings))

    quiet = {"show_progress": "hidden", "queue": False}
    gr.on(triggers=[app.load, section.select, search.input, supplier.change, carrier.change], fn=suppliers_filtered,
          inputs=[search, supplier, language], outputs=[table, count, title, tools], trigger_mode="always_last", **quiet)
    picked = table.click(supplier_row_picked, inputs=language, outputs=[supplier, note], **quiet)
    picked.then(None, js=_SUPPLIER_FORM_INTO_VIEW_JS, **quiet)
    added = add.click(supplier_added, inputs=language, outputs=[supplier, *form, note, confirm, opener], **quiet)
    added.then(None, js=_SUPPLIER_NAME_FOCUS_JS, **quiet)
    opener.click(supplier_remove_asked, inputs=[supplier, language], outputs=[confirm, question, opener, note], **quiet).then(
        None, js=_SUPPLIER_KEEP_FOCUS_JS, **quiet)
    keep.click(None, js=_SUPPLIER_ASK_FOCUS_JS, **quiet)
    gr.on(triggers=[keep.click, supplier.change, remove.click], fn=supplier_remove_closed, inputs=supplier, outputs=[confirm, opener], **quiet)
    parts["removed"].then(None, js=_SUPPLIER_REMOVED_FOCUS_JS, **quiet)
    language.change(suppliers_relabelled, inputs=[language, search, supplier],
                    outputs=[search, add, opener, question, keep, table, count, title], **quiet)
    parts["relabelled"].then(supplier_remove_worded, inputs=language, outputs=remove, **quiet)
    return picked, added


# The fields of the block "Koppeling met Exact" above the title row, in the order of the page: the six labels and the supplier's line.
_EXACT_FIELDS = ("po_label", "date_label", "supplier_label", "supplier_line", "version_label", "currency_label", "incoterm_label")
# The settings redesign (Task 6, design 7.2): each field of part 1 is a form row. The six labels and the supplier's line share one
# short help line above them (exact-labels-help, as the target picture of part 1 shows it), with today's two helps of the labels
# folded under it; table_end and senders show a short line of their help beside their label, and today's whole help folded right
# after the field: the key of that whole help for each of them.
_EXACT_FULL_HELP = {"table_end": "exact_help:table_end", "senders": "exact_help:senders"}
_EXACT_LABELS_HELP = ("exact_help:po_label", "exact_help:label")


def _exact_fold_html(*keys: str) -> str:
    """Today's whole help of a field of "Koppeling met Exact" (the strings `keys`, a paragraph each), folded under "Meer uitleg" in both
    languages, as the folds of "Uw regels" are (_rule_fold_html): the style rules show the one of the page's language, so that the
    language switch sends the fold nothing and an open fold stays open."""
    from aid.review.rows import ICONS
    words = "".join(f'<span lang="{code}">{escape(strings["rules_more"])}</span>' for code, strings in STRINGS.items())
    helps = "".join(f'<p lang="{code}">{escape(strings[key])}</p>' for key in keys for code, strings in STRINGS.items())
    return f'<details class="ia-more"><summary>{ICONS["chevron"]}{words}</summary>{helps}</details>'


def _exact_labels_help_html() -> str:
    """The short help line shared by the labels of part 1, in both languages (the style rules show the one of the page's language),
    and today's helps of the labels folded under it."""
    lines = "".join(f'<p class="ia-help" lang="{code}">{escape(strings["exactview:short:label"])}</p>' for code, strings in STRINGS.items())
    return lines + _exact_fold_html(*_EXACT_LABELS_HELP)

# The section "Koppeling met Exact" of the settings redesign (plan of 3 December 2026, Task 6). It opens on an overview
# (exact-overview): the state lines of today as rows (exact_state_html), then one row per part with its state and a button that
# opens it (exact_parts_html), the switch of the test mode under the last. Each part is a view of its own (exact-view-<part>) with a
# way back to the overview; parts 1, 2 and 3 are guided in three steps, one shown at a time (exact_stepper_html above the steps and
# exact_step_nav_html under them), the sample of part 1 beside its fields. The components of today stand in the views unchanged,
# so that every handler of today keeps its triggers, inputs and outputs; the state lines of today stay in the overview, hidden by a
# class, as the carrier of what their handlers show. The new handlers are bound in _exact_views_wired.
EXACT_PARTS = ("po", "numbers", "export", "articles", "tryout")      # the parts, each a view of its own, in the order of the overview
EXACT_STEPPED = ("po", "export", "articles")                         # the parts guided in three steps
_EXACT_STEPS = (1, 2, 3)
# A press in the overview's rows sends the part it opens; a press of a step, in the stepper or under the steps, sends its part and
# its step. The part and the step stand in attributes of the button that the page itself writes.
EXACT_PARTS_JS = """
element.addEventListener('click', (event) => {
  const press = event.target.closest('button[data-part]');
  if (press) trigger('click', { part: press.dataset.part });
});
"""
EXACT_STEPS_JS = """
element.addEventListener('click', (event) => {
  const press = event.target.closest('button[data-step]');
  if (press) trigger('click', { part: press.dataset.part, step: Number(press.dataset.step) });
});
"""
# After a part opens, the focus goes to its way back and the top of the view into sight (the part it opened is kept on the
# section, for the way back); after the way back, to the button of that part's row; after a step is shown, to that step in the
# stepper. Each waits until the server has shown what it looks for.
_EXACT_VIEW_FOCUS_JS = """() => { let tries = 0; const go = () => {
  const press = [...document.querySelectorAll('[id^="exact-back-"]')].find((found) => found.offsetParent !== null);
  if (!press) { if (tries++ < 30) setTimeout(go, 50); return; }
  const block = document.querySelector('#exact-block');
  if (block) block.dataset.iaPart = press.id.slice('exact-back-'.length);
  press.focus({ preventScroll: true });
  const view = press.closest('[id^="exact-view-"]');
  if (view && view.getBoundingClientRect().top < 0) view.scrollIntoView({ block: 'start' });
}; setTimeout(go, 50); }"""
_EXACT_BACK_FOCUS_JS = """() => { let tries = 0; const go = () => {
  const block = document.querySelector('#exact-block');
  const part = block ? block.dataset.iaPart : '';
  const press = part ? document.querySelector('#exact-overview-parts button[data-part="' + part + '"]') : null;
  if (press && press.offsetParent !== null) press.focus(); else if (tries++ < 30) setTimeout(go, 50);
}; setTimeout(go, 50); }"""
_EXACT_STEP_FOCUS_JS = """() => { setTimeout(() => {
  const press = [...document.querySelectorAll('.ia-stepper button[aria-current="step"]')].find((found) => found.offsetParent !== null);
  if (press) press.focus();
}, 120); }"""


def _exact_fact_row(label: str, value: str = "", detail: str = "") -> str:
    """A row of a value that is no state (a count, a moment): its label, its value and a detail, each escaped; no icon, since a
    count is not a state."""
    parts = [f'<span class="ia-status-label">{escape(label)}</span>']
    if value:
        parts.append(f'<span class="ia-status-value">{escape(value)}</span>')
    if detail:
        parts.append(f'<span class="ia-status-detail">{escape(detail)}</span>')
    return f'<div class="ia-status-row ia-exact-fact">{"".join(parts)}</div>'


def exact_state_html(settings: Settings, lines: list[str], strings: dict[str, str]) -> str:
    """The state lines of today (state_lines of aid/review/exact_settings.py, in their order) as rows: the words before a line's
    first colon are its label and the words after it its value, of which a second sentence is the detail; a line without a colon
    stands whole. The first line (the layout of the PO) and the third (the columns of the export) are a state: the icon and the word
    of their tone, done while the setting is set and attention while it is not, the word their own value with a capital. Every text
    is escaped."""
    from aid.review.rows import status_row
    states = {0: settings.po_layout is not None, 2: bool(settings.export_columns)}
    rows = []
    for index, line in enumerate(lines):
        label, colon, value = line.partition(": ")
        if not colon:
            rows.append(_exact_fact_row(line))
            continue
        head, _, detail = value.partition(". ")
        head = head.removesuffix(".")
        if index in states:
            rows.append(status_row(label, "done" if states[index] else "attention", head[:1].upper() + head[1:], detail))
        else:
            rows.append(_exact_fact_row(label, head, detail))
    return f'<div class="ia-exact-rows">{"".join(rows)}</div>'


def _exact_part_row(part: str, label: str, tone: str, word: str, detail: str, action: str) -> str:
    """The row of a part in the overview (exact-part-<part>): its name, the icon and word of its state, a detail, and the button
    that opens it, which sends the part (data-part) and is named with the part for a screen reader."""
    from aid.review.rows import ICONS, status_row
    press = (f'<button type="button" class="ia-exact-open" data-part="{part}" aria-label="{escape(f"{action}: {label}")}">'
             f'{escape(action)}{ICONS["chevron"]}</button>')
    return status_row(label, tone, word, detail, press).replace('">', f'" id="exact-part-{part}">', 1)


def exact_parts_html(settings: Settings, strings: dict[str, str]) -> str:
    """The rows of the parts in the overview, under the heading "Inrichting", in the order of EXACT_PARTS: part 1 (the layout of the
    PO), the number recognition, part 2 (the columns of the export) and part 3 (the columns of the articles), each "Ingesteld" with
    "Wijzigen" while set and "Nog niet ingesteld" with "Instellen" while not; the number recognition always has a pattern, and names
    its words, or an own pattern; and the test mode, "Aan" or "Uit", with "Proefdraaien"."""
    words = pattern_parts(settings.po_number_pattern)
    rows = [("po", settings.po_layout is not None, ""), ("numbers", True, words[0] if words else strings["exact_po_number_own"]),
            ("export", bool(settings.export_columns), ""), ("articles", bool(settings.article_columns), "")]
    shown = []
    for part, done, detail in rows:
        tone, word = ("done", strings["rail_state:set"]) if done else ("attention", strings["rail_state:not_set"])
        shown.append(_exact_part_row(part, strings[f"exactview:row:{part}"], tone, word, detail,
                                     strings["exactview:open:change" if done else "exactview:open:set"]))
    tone, word = ("attention", strings["exactview:mode:on"]) if settings.test_mode else ("info", strings["exactview:mode:off"])
    shown.append(_exact_part_row("tryout", strings["exactview:row:tryout"], tone, word, "", strings["exactview:open:tryout"]))
    return f'<h3 class="ia-exact-subhead">{escape(strings["exactview:setup"])}</h3><div class="ia-exact-rows">{"".join(shown)}</div>'


def exact_stepper_html(part: str, step: int, strings: dict[str, str]) -> str:
    """The stepper of a part guided in three steps: a list of the three steps, each a button with its number and its name that
    sends its part and its step; the step shown is marked (is-current) and is the current step for a screen reader."""
    items = []
    for n in _EXACT_STEPS:
        chosen, mark = (" is-current", ' aria-current="step"') if n == step else ("", "")
        items.append(f'<li class="ia-stepper-step{chosen}"><button type="button" data-part="{part}" data-step="{n}"{mark}>'
                     f'<span class="ia-stepper-number" aria-hidden="true">{n}</span>'
                     f'<span class="ia-stepper-word">{escape(strings[f"exactview:step:{n}"])}</span></button></li>')
    return f'<ol class="ia-stepper" aria-label="{escape(strings["exactview:steps"])}">{"".join(items)}</ol>'


def exact_step_nav_html(part: str, step: int, strings: dict[str, str]) -> str:
    """The buttons under the steps of a part: "Vorige stap" after the first step, and "Volgende stap" with the next step's name
    before the last; each sends its part and the step it shows."""
    from aid.review.rows import ICONS
    buttons = []
    if step > 1:
        buttons.append(f'<button type="button" class="ia-step-previous" data-part="{part}" data-step="{step - 1}">{ICONS["back"]}'
                       f'<span>{escape(strings["exactview:previous"])}</span></button>')
    if step < len(_EXACT_STEPS):
        buttons.append(f'<button type="button" class="ia-step-next" data-part="{part}" data-step="{step + 1}"><span>'
                       f'{escape(strings["exactview:next"])}: {escape(strings[f"exactview:step:{step + 1}"])}</span>{ICONS["chevron"]}</button>')
    return f'<div class="ia-step-nav">{"".join(buttons)}</div>'


def _exact_section(gr, app, language, settings_tab, read: Callable[[dict[str, str]], tuple[Settings, str | None]], write: Callable,
                   clock: Callable[[], datetime], reader: "_Reader | None" = None) -> list:
    """The block "Koppeling met Exact" of the settings tab and its events, the tab's section of that name, after "Postvak en AI" (see
    the module docstring; aid/review/exact_settings.py has what it shows and writes). read gives the settings in the file (or those in
    use, with the line of a file that cannot be read) and write saves into it (both of _settings_tab); clock is the time of the page's
    own actions, against which the state lines tell how long a file lies in the watched folder. Every control is made once, the SLOTS
    dropdowns of the title row among them, so that every handler is one of the page's functions. Two states of the page keep the title
    row found and what the form was filled with (saved_values: the two settings as the file held them at the load, at the select of
    the settings tab or after a save), by which a save from a form that another browser tab overtook is refused. Part 2, the export of
    order lines, stands in the block below part 1 (_export_part), and part 3, the export of articles, below part 2 (_articles_part).
    Returns the events of its saves and of the switch of the test mode, after which the rail of the settings tab is read again."""
    first = STRINGS["nl"]

    def state_text(settings: Settings, language_now: str) -> str:
        """The state lines, one paragraph each."""
        return "\n\n".join(state_lines(settings, PoStore(settings.po_store_root), clock(), language_now))

    def page_table(lines: list[list[str]], strings: dict[str, str]) -> dict:
        return {"headers": [strings["exact_page_line"], strings["exact_page_text"]], "data": lines}

    def first_page(sample: str | None, strings: dict[str, str]) -> tuple[dict, str]:
        """The first page of the sample as the table shows it, and the line under the table: that the table shows the first
        PAGE_LINES lines of a longer page, that the PDF has no text, or that it cannot be opened ("" for none)."""
        if not sample:
            return page_table([], strings), ""
        try:
            lines = page_lines(Path(sample), PAGE_LINES + 1)
        except NotPdf:
            return page_table([], strings), strings["exact_problem:not_pdf"]
        except SampleUnreadable:
            return page_table([], strings), strings["exact_problem:unopenable"]
        except Exception as error:                       # anything else, by the class of its error
            return page_table([], strings), strings["settings_failed"].format(code=type(error).__name__)
        if not lines:
            return page_table([], strings), strings["exact_problem:scan"]
        more = strings["exact_page_more"].format(n=PAGE_LINES) if len(lines) > PAGE_LINES else ""
        return page_table(lines[:PAGE_LINES], strings), more

    def header_table(rows: list[list[str]], strings: dict[str, str]) -> dict:
        return {"headers": [strings["exact_read_what"], strings["exact_read_value"]], "data": rows}

    def lines_table(rows: list[list[str]], language_now: str, layout=None) -> dict:
        """The table of order lines, with a width for each of its columns, so that its cells wrap inside the block (line_widths)."""
        return gr.update(value={"headers": line_headers(language_now, layout), "data": rows}, column_widths=line_widths(layout))

    def listed(texts: list[str]) -> str:
        return "\n".join(f"- {text}" for text in texts)

    def cleared(language_now: str) -> tuple:
        """The reading emptied: (the summary, the table of the header, the table of the lines, the problems and warnings)."""
        return "", header_table([], STRINGS[language_now]), lines_table([], language_now), ""

    def reading(tried: Trial | None, layout, language_now: str) -> tuple:
        """The reading of a trial as the block shows it, in the order of cleared: the summary with the number of order lines and
        whether the total can be worked out, only when the trial found no problem; the two tables; and a line for each problem and each
        warning of the reader."""
        if tried is None:
            return cleared(language_now)
        if tried.document is None:                   # a PDF without text: nothing read, and the problem that says so
            return (*cleared(language_now)[:3], listed(tried.problems))
        strings = STRINGS[language_now]
        header, lines = reading_shown(tried.document, language_now, layout)
        summary = "" if tried.problems else strings["exact_read"].format(n=len(tried.document.lines),
                                                                          answer=strings["exact_yes" if tried.total else "exact_no"])
        return summary, header_table(header, strings), lines_table(lines, language_now, layout), listed(tried.problems + tried.warnings)

    def meaning_choices(strings: dict[str, str]) -> list[tuple[str, str]]:
        return [(strings[f"exact_meaning:{meaning}"], meaning) for meaning in MEANINGS]

    def number_choices(strings: dict[str, str]) -> list[tuple[str, str]]:
        return [(strings[f"exact_numbers:{value}"], value) for value in ("comma", "point")]

    def help_of(field: str, strings: dict[str, str]) -> str | None:
        """The help of a field above the title row beside its label: none, since the settings redesign; the labels share one short
        line above them, with today's helps folded under it (exact-labels-help)."""
        return None

    def slot_updates(words: list[str], meanings: list, strings: dict[str, str]) -> list:
        """The SLOTS dropdowns for a title row of at most SLOTS words: one for each word, labelled with it and on its meaning, the
        others hidden and empty."""
        meanings = [*meanings, *[None] * len(words)]
        return [gr.update(visible=True, label=word, choices=meaning_choices(strings), value=meanings[n]) for n, word in enumerate(words)] + [
            gr.update(visible=False, value=None) for _ in range(SLOTS - len(words))]

    def given(values: tuple) -> tuple:
        """The inputs of "Testen" and "Opmaak opslaan" after the sample: (the form, the title row, the meanings, the senders, what the form
        was filled with, the language)."""
        form = dict(zip(EXACT_FORM, values))
        meanings = list(values[len(EXACT_FORM) + 1:len(EXACT_FORM) + 1 + SLOTS])
        return form, list(values[len(EXACT_FORM)] or []), meanings, values[-3], values[-2], values[-1]

    def judged(sample: str | None, form: dict, title_row: list, meanings: list, senders: str, language_now: str) -> tuple:
        """The form, the sample and the senders judged: (the layout or None, the senders or None, the trial read of the sample with the
        layout or None, the problems before the reading: of the form and of a missing sample, the problems after it: of the senders).
        A sample that cannot be opened raises SampleUnreadable."""
        strings = STRINGS[language_now]
        layout, refused = layout_from_form(form | {"title_row": title_row}, meanings, language_now)
        listed_senders, sender_problem = senders_from(senders, language_now)
        before = [*refused.values(), *([] if sample else [strings["exact_problem:no_sample"]])]
        tried = trial(Path(sample), layout, language_now) if layout is not None and sample else None
        return layout, listed_senders, tried, before, [sender_problem] if sender_problem else []

    def exact_opened(language_now: str) -> tuple:
        """The page loaded, or the settings tab selected: the state lines, and the form filled with the layout and the senders of the
        settings file (the settings in use when the file cannot be read), a dropdown shown on its meaning for each word of the saved
        title row; what the form is filled with; and the line under the search of the title row. A saved title row of more than SLOTS
        words, which the form cannot show, leaves the title row and its dropdowns empty and says so; the layout stays in force."""
        strings = STRINGS[language_now]
        settings = read(strings)[0]
        form = form_from_layout(settings.po_layout)
        words, meanings, line = form["title_row"], form["columns"], ""
        if len(words) > SLOTS:
            words, meanings, line = [], [], strings["exact_title_saved_long"]
        return (state_text(settings, language_now), *[form[field] for field in EXACT_FORM], form["title_word"], words,
                *slot_updates(words, meanings, strings), ", ".join(settings.po_senders), saved_values(settings), line)

    def exact_sample_shown(sample: str | None, language_now: str) -> tuple:
        """A sample chosen, or taken away: (its first page line by line, the line under the table, the reading emptied, the note
        emptied). The reading of an earlier sample goes."""
        return (*first_page(sample, STRINGS[language_now]), *cleared(language_now), "")

    def exact_title_found(sample: str | None, word: str, title_row: list | None, *values) -> tuple:
        """"Kopregel zoeken": (the words of the first line of page 1 that holds the word, the SLOTS dropdowns, a note): a dropdown for
        each word, labelled with it, on the meaning chosen before when the title row is the one found before. No sample, a PDF that
        cannot be opened or has no text, no line with the word and a title row of more than SLOTS words leave the title row and the
        dropdowns as they are."""
        *meanings, language_now = values
        strings, title_row = STRINGS[language_now], list(title_row or [])
        same = (title_row, *[gr.update()] * SLOTS)
        if not sample:
            return (*same, strings["exact_problem:no_sample"])
        try:
            words = title_words(Path(sample), word)
            if words is None and not page_lines(Path(sample), limit=1):
                return (*same, strings["exact_problem:scan"])
        except NotPdf:
            return (*same, strings["exact_problem:not_pdf"])
        except SampleUnreadable:
            return (*same, strings["exact_problem:unopenable"])
        except Exception as error:
            return (*same, strings["settings_failed"].format(code=type(error).__name__))
        if words is None:
            return (*same, strings["exact_title_missing"])
        if len(words) > SLOTS:
            return (*same, strings["exact_title_long"])
        return (words, *slot_updates(words, meanings[:len(words)] if words == title_row else [], strings), strings["exact_title_found"])

    def exact_tested(sample: str | None, *values) -> tuple:
        """"Testen": the sample read with the layout of the form; nothing is written. (The summary, the two tables, the problems and
        warnings of the reading, and the note with the problems of the form, of a missing sample and of the senders, or that the sample
        cannot be opened.)"""
        form, title_row, meanings, senders, _, language_now = given(values)
        strings = STRINGS[language_now]
        try:
            layout, _, tried, before, after = judged(sample, form, title_row, meanings, senders, language_now)
        except NotPdf:
            return (*cleared(language_now), strings["exact_problem:not_pdf"])
        except SampleUnreadable:
            return (*cleared(language_now), strings["exact_problem:unopenable"])
        except Exception as error:
            return (*cleared(language_now), strings["settings_failed"].format(code=type(error).__name__))
        return (*reading(tried, layout, language_now), " ".join(before + after))

    def exact_saved(sample: str | None, *values) -> tuple:
        """"Opmaak opslaan": the sample read as "Testen" reads it, and po_layout and po_senders written into the settings file when nothing
        is wrong (write, which writes the keys whose value changed): (the note, the state lines, what the form is now filled with, the
        reading). Any problem of the form, the sample or the senders refuses the save, each named in the page's language, and nothing
        is written; so does a settings file that cannot be read, with its line, and a file whose two settings are no longer those the
        form was filled with (another browser tab saved meanwhile), which the save sees inside the lock of update_settings_file."""
        form, title_row, meanings, senders, filled, language_now = given(values)
        strings = STRINGS[language_now]
        try:
            layout, listed_senders, tried, before, after = judged(sample, form, title_row, meanings, senders, language_now)
        except NotPdf:
            return (strings["exact_not_saved"].format(problems=strings["exact_problem:not_pdf"]), gr.update(), filled, *cleared(language_now))
        except SampleUnreadable:
            return (strings["exact_not_saved"].format(problems=strings["exact_problem:unopenable"]), gr.update(), filled, *cleared(language_now))
        except Exception as error:
            return (strings["settings_failed"].format(code=type(error).__name__), gr.update(), filled, *cleared(language_now))
        shown_now = reading(tried, layout, language_now)
        problems = before + (tried.problems if tried is not None else []) + after
        if problems:
            return (strings["exact_not_saved"].format(problems=" ".join(problems)), gr.update(), filled, *shown_now)

        def build(held: Settings) -> dict:
            if not isinstance(filled, dict) or saved_values(held) != filled:
                raise _Refused(strings["exact_changed"])
            return {"po_layout": as_setting(layout), "po_senders": listed_senders}

        saved, note, _ = write(build, strings)
        if saved is None:
            return (note, gr.update(), filled, *shown_now)
        return (strings["exact_saved"], state_text(saved, language_now), saved_values(saved), *shown_now)

    def exact_state_shown(language_now: str) -> str:
        """The state lines as the settings file and the folders hold them now ("Stand vernieuwen")."""
        return state_text(read(STRINGS[language_now])[0], language_now)

    def exact_relabel(language_now: str, sample: str | None, numbers_now: str | None, title_row: list | None, *meanings) -> tuple:
        """The page's language switched: the block in the other language, with what is typed and chosen kept, the first page's table
        and the line under it included; the notes and the reading are emptied, for "Testen" to read the sample again in that language."""
        strings = STRINGS[language_now]
        table, line = first_page(sample, strings)
        return (gr.update(label=strings["exact_title"]), strings["exact_intro"], f"### {strings['exact_state_title']}",
                exact_state_shown(language_now), gr.update(value=strings["exact_refresh"]), f"### {strings['exact_part_po']}",
                gr.update(label=strings["exact_sample"]), gr.update(label=strings["exact_page"], value=table), line,
                *[gr.update(label=strings[f"exact_field:{field}"], info=help_of(field, strings)) for field in _EXACT_FIELDS],
                gr.update(label=strings["exact_field:title_word"]), gr.update(value=strings["exact_find"]), "",
                *[gr.update(choices=meaning_choices(strings), value=meaning) for meaning in meanings],
                gr.update(label=strings["exact_field:table_end"], info=strings["exactview:short:table_end"]),
                gr.update(label=strings["exact_field:numbers"], choices=number_choices(strings), value=numbers_now),
                gr.update(label=strings["exact_field:per_piece"]),
                gr.update(label=strings["exact_field:senders"], info=strings["exactview:short:senders"]), gr.update(value=strings["exact_test"]),
                gr.update(value=strings["exact_save"]), "", f"### {strings['exact_reading']}", *cleared(language_now))

    def number_fields(pattern: str, strings: dict[str, str]) -> tuple:
        """The two fields of the number recognition for a PO number pattern: (the words, with the line of an own pattern standing in the
        empty field for a pattern of another form, the fewest digits, the most digits)."""
        parts = pattern_parts(pattern)
        if parts is None:
            return gr.update(value="", placeholder=strings["exact_po_number_own"]), "", ""
        return gr.update(value=parts[0], placeholder=""), str(parts[1]), str(parts[2])

    def number_problems(problems: dict[str, str], strings: dict[str, str]) -> str:
        """The refused fields of the number recognition, each by its label with its problem: the digits by their two labels as one."""
        labels = {"words": strings["exact_field:po_words"],
                  "digits": f"{strings['exact_field:po_digits_least']} {strings['exact_field:po_digits_most']}"}
        return strings["settings_buyer_refused"].format(fields="; ".join(f"{labels[field]}: {problem}" for field, problem in problems.items()))

    def exact_numbers_opened(language_now: str) -> tuple:
        """The page loaded, or the settings tab selected: the two fields filled with the PO number pattern of the settings file (the
        settings in use when the file cannot be read), and the pattern they were filled with."""
        strings = STRINGS[language_now]
        pattern = read(strings)[0].po_number_pattern
        return (*number_fields(pattern, strings), pattern)

    def exact_numbers_saved(words: str, least: str, most: str, filled: str | None, language_now: str) -> tuple:
        """"Nummerherkenning opslaan": po_number_pattern written from the two fields and nothing else: (the note, the two fields, what
        they are now filled with). Fields as they were filled write nothing, so that an own pattern is left alone while they are empty;
        a refused field writes nothing and is named by its label; and a file whose pattern is no longer the one the fields were filled
        with (another browser tab saved meanwhile, or the file was changed) writes nothing and says so with the fields' own note
        ("exact_number_changed"), which the save sees inside the lock of update_settings_file. A settings file that cannot be read
        refuses with its line."""
        strings = STRINGS[language_now]
        same = (gr.update(), gr.update(), gr.update())
        line = read(strings)[1]
        if line is not None:
            return (line, *same, filled)
        parts = pattern_parts(filled) if isinstance(filled, str) else None
        shown = (typed_words(parts[0]), str(parts[1]), str(parts[2])) if parts is not None else ([], "", "")
        if isinstance(filled, str) and (typed_words(words), (least or "").strip(), (most or "").strip()) == shown:
            return (strings["settings_buyer_unchanged"], *same, filled)
        pattern, problems = pattern_from(words, least, most, language_now)
        if problems:
            return (number_problems(problems, strings), *same, filled)

        def build(held: Settings) -> dict:
            if held.po_number_pattern != filled:
                raise _Refused(strings["exact_number_changed"])
            return {"po_number_pattern": pattern}

        saved, note, _ = write(build, strings)
        if saved is None:
            return (note, *same, filled)
        return (strings["settings_buyer_saved"], *number_fields(saved.po_number_pattern, strings), saved.po_number_pattern)

    def exact_numbers_relabel(language_now: str, filled: str | None) -> tuple:
        """The page's language switched: the heading, the two fields and their button in the other language, with what is typed kept,
        and the note emptied."""
        strings = STRINGS[language_now]
        own = isinstance(filled, str) and pattern_parts(filled) is None
        return (f"### {strings['exact_numbers_title']}", gr.update(label=strings["exact_field:po_words"], info=strings["exact_help:po_words"],
                          placeholder=strings["exact_po_number_own"] if own else ""),
                gr.update(label=strings["exact_field:po_digits_least"]), gr.update(label=strings["exact_field:po_digits_most"]),
                gr.update(value=strings["exact_po_number_save"]), "")

    def quiet_html(value: str, elem_id: str, js: str | None = None):
        return gr.HTML(value, elem_id=elem_id, apply_default_css=False, container=False, padding=False, js_on_load=js)

    def way_back(part: str):
        return gr.Button(first["exact_title"], elem_id=f"exact-back-{part}", elem_classes=["ia-exact-back"], size="sm")

    def fold(field: str):
        """Today's whole help of a field, folded right after it (ia-more-block), a piece of HTML without a listener of its own."""
        return gr.HTML(_exact_fold_html(_EXACT_FULL_HELP[field]), elem_classes=["ia-more-block"], apply_default_css=False, container=False,
                       padding=False, js_on_load=None)

    # The overview first; then each part as a view of its own, hidden until its row's button opens it (_exact_views_wired).
    with gr.Tab(first["exact_title"], id="exact", elem_id="exact-block") as block:
        with gr.Column(elem_id="exact-overview") as overview:
            intro = gr.Markdown(first["exact_intro"], visible=False)          # round 2: the hidden carrier of its relabel
            gr.HTML(_both_fold_html("exact_intro", "compact_exact_intro"), elem_id="exact-intro-line", apply_default_css=False,
                    container=False, padding=False, js_on_load=None)          # round 2 (Task 4): one line, the whole behind "Meer uitleg"
            with gr.Row(elem_id="exact-state-head"):
                state_title = gr.Markdown(f"### {first['exact_state_title']}")
                state = gr.Markdown("", elem_id="exact-state", elem_classes=["ia-hidden-carrier"])     # its lines stand as the rows below
                refresh = gr.Button(first["exact_refresh"], scale=0)
            overview_state = quiet_html("", "exact-overview-state")
            overview_parts = quiet_html("", "exact-overview-parts", EXACT_PARTS_JS)
            switch_place = gr.Column(elem_id="exact-overview-switch")       # the switch of the test mode, made by _tryout_section
            title_row = gr.State([])                     # the words of the title row found, whose dropdowns are shown
            filled = gr.State(None)                      # what the form was filled with: saved_values of the file at that moment
            number_filled = gr.State(None)               # the PO number pattern of the file that the two fields were filled with
            exact_view = gr.State("overview")            # the view shown: "overview" or the part open (_exact_views_wired)
            exact_steps = gr.State({})                   # the step shown of each part guided in steps that was moved off its first step
        with gr.Column(visible=False, elem_id="exact-view-po") as view_po:
            back_po = way_back("po")
            part = gr.Markdown(f"### {first['exact_part_po']}", elem_classes=["ia-exact-title"])
            stepper_po = quiet_html(exact_stepper_html("po", 1, first), "exact-stepper-po", EXACT_STEPS_JS)
            with gr.Row(elem_id="exact-po-work"):
                with gr.Column(elem_id="exact-po-main", scale=1, min_width=380):
                    with gr.Column(elem_id="exact-po-step-1") as po_step_1:
                        sample = gr.File(label=first["exact_sample"], type="filepath")      # any file: the block names another type by its sentence
                        sample_note = gr.Markdown("", elem_id="exact-sample-note", elem_classes=["answer"])
                    # round 2 (Task 4): the fields of step 2 in a frame that scrolls inside and fades at its foot (FRAME_CSS)
                    with gr.Column(visible=False, elem_id="exact-po-step-2", elem_classes=["ia-scroll", "ia-fade"]) as po_step_2:
                        fields = {}
                        gr.HTML(_exact_labels_help_html(), elem_id="exact-labels-help", elem_classes=["ia-more-block"], apply_default_css=False,
                                container=False, padding=False, js_on_load=None)
                        for field in _EXACT_FIELDS:              # form rows; a number in a narrow one
                            row = ["ia-row", "ia-row-narrow"] if field == "supplier_line" else ["ia-row"]
                            fields[field] = gr.Textbox(label=first[f"exact_field:{field}"], info=help_of(field, first), elem_classes=row)
                        with gr.Row():
                            title_word = gr.Textbox(label=first["exact_field:title_word"], scale=4)
                            find = gr.Button(first["exact_find"], scale=1)
                        title_note = gr.Markdown("", elem_id="exact-title-note", elem_classes=["answer"])
                        slots = []
                        for start in range(0, SLOTS, 2):                 # two to a row: the column beside the sample is narrow
                            with gr.Row():
                                slots += [gr.Dropdown(choices=meaning_choices(first), value=None, label=str(n), visible=False)
                                          for n in range(start + 1, start + 3)]
                        fields["table_end"] = gr.Textbox(label=first["exact_field:table_end"], info=first["exactview:short:table_end"],
                                                         elem_classes=["ia-row"])
                        fold("table_end")
                        fields["numbers"] = gr.Radio(choices=number_choices(first), value="comma", label=first["exact_field:numbers"],
                                                     elem_classes=["ia-row"])
                        fields["per_piece"] = gr.Checkbox(value=False, label=first["exact_field:per_piece"])
                        senders = gr.Textbox(label=first["exact_field:senders"], info=first["exactview:short:senders"], elem_classes=["ia-row"])
                        fold("senders")
                    with gr.Column(visible=False, elem_id="exact-po-step-3") as po_step_3:
                        reading_title = gr.Markdown(f"### {first['exact_reading']}")
                        summary = gr.Markdown("", elem_id="exact-summary")
                        header = gr.Dataframe(value=header_table([], first), interactive=False, wrap=True, elem_id="exact-header")
                        lines = gr.Dataframe(value={"headers": line_headers("nl"), "data": []}, column_widths=line_widths(), interactive=False,
                                             wrap=True, elem_id="exact-lines")
                        problems = gr.Markdown("", elem_id="exact-problems")
                    # the buttons under the steps, at the foot of the fields and not under the sample
                    nav_po = quiet_html(exact_step_nav_html("po", 1, first), "exact-step-nav-po", EXACT_STEPS_JS)
                with gr.Column(elem_id="exact-po-sample", scale=1, min_width=380, elem_classes=["ia-scroll", "ia-fade"]) as po_sample:      # the text wraps in its column
                    page_shown = gr.Dataframe(value=page_table([], first), label=first["exact_page"], interactive=False, wrap=True,
                                              column_widths=["16%", "84%"], elem_id="exact-page")
            with gr.Row(elem_id="exact-po-savebar", elem_classes=["ia-savebar", "ia-exact-savebar"]):
                test_button = gr.Button(first["exact_test"], scale=0)
                save_button = gr.Button(first["exact_save"], variant="primary", scale=0)
                with gr.Column(scale=1, min_width=200):
                    note = gr.Markdown("", elem_id="exact-note", elem_classes=["answer"])
        with gr.Column(visible=False, elem_id="exact-view-numbers") as view_numbers:
            back_numbers = way_back("numbers")
            numbers_title = gr.Markdown(f"### {first['exact_numbers_title']}", elem_classes=["ia-exact-title"])
            po_words = gr.Textbox(label=first["exact_field:po_words"], info=first["exact_help:po_words"], elem_classes=["ia-row"])
            po_least = gr.Textbox(label=first["exact_field:po_digits_least"], elem_classes=["ia-row", "ia-row-narrow"])
            po_most = gr.Textbox(label=first["exact_field:po_digits_most"], elem_classes=["ia-row", "ia-row-narrow"])
            with gr.Row(elem_id="exact-numbers-savebar", elem_classes=["ia-savebar", "ia-exact-savebar"]):
                number_save = gr.Button(first["exact_po_number_save"], scale=0)
                with gr.Column(scale=1, min_width=200):
                    number_note = gr.Markdown("", elem_id="exact-number-note", elem_classes=["answer"])
        with gr.Column(visible=False, elem_id="exact-view-export") as view_export:
            back_export = way_back("export")
            export_saved, export_view = _export_part(gr, app, language, settings_tab, read, write, state, state_text)
        with gr.Column(visible=False, elem_id="exact-view-articles") as view_articles:
            back_articles = way_back("articles")
            articles_saved, articles_view = _articles_part(gr, app, language, settings_tab, read, write)    # part 3, the export of articles
        with gr.Column(visible=False, elem_id="exact-view-tryout") as view_tryout:
            back_tryout = way_back("tryout")
            toggled, tryout_note = _tryout_section(gr, app, language, settings_tab, refresh, read, write, clock, reader,
                                                   switch_place)                     # "Proefdraaien"
        place_parent = switch_place.parent           # under the switch, its answer (exact_switch_answered); the place keeps its parent
        with switch_place:
            # round 2 (Task 4): the switch's help folded right after it, in both languages, behind the "?" of PAGE_JS
            gr.HTML(_both_fold_html("tryout_switch_help"), elem_classes=["ia-more-block"], apply_default_css=False, container=False,
                    padding=False, js_on_load=None)
            switch_note = gr.Markdown("", elem_id="exact-switch-note", elem_classes=["answer"])
        switch_place.parent = place_parent
        saves = [export_saved, articles_saved, toggled]

    numbers = [po_words, po_least, po_most, number_filled]
    gr.on(triggers=[app.load, settings_tab.select], fn=exact_numbers_opened, inputs=language, outputs=numbers)
    saves.append(number_save.click(exact_numbers_saved, inputs=[*numbers, language], outputs=[number_note, *numbers]))
    language.change(exact_numbers_relabel, inputs=[language, number_filled],
                    outputs=[numbers_title, po_words, po_least, po_most, number_save, number_note], queue=False)
    form = [fields[field] for field in EXACT_FORM]
    read_out = [summary, header, lines, problems]
    gr.on(triggers=[app.load, settings_tab.select], fn=exact_opened, inputs=language,
          outputs=[state, *form, title_word, title_row, *slots, senders, filled, title_note])
    sample.change(exact_sample_shown, inputs=[sample, language], outputs=[page_shown, sample_note, *read_out, note])
    find.click(exact_title_found, inputs=[sample, title_word, title_row, *slots, language], outputs=[title_row, *slots, title_note])
    tried_with = [sample, *form, title_row, *slots, senders, filled, language]
    tested = test_button.click(exact_tested, inputs=tried_with, outputs=[*read_out, note])
    saves.append(save_button.click(exact_saved, inputs=tried_with, outputs=[note, state, filled, *read_out]))
    refresh.click(exact_state_shown, inputs=language, outputs=state)
    language.change(exact_relabel, inputs=[language, sample, fields["numbers"], title_row, *slots],
                    outputs=[block, intro, state_title, state, refresh, part, sample, page_shown, sample_note,
                             *[fields[field] for field in _EXACT_FIELDS], title_word, find, title_note, *slots, fields["table_end"],
                             fields["numbers"], fields["per_piece"], senders, test_button, save_button, note, reading_title, *read_out],
                    queue=False)
    _exact_views_wired(gr, app, language, settings_tab, read, clock, {
        "overview": overview, "view": exact_view, "steps": exact_steps, "state": overview_state, "parts": overview_parts, "refresh": refresh, "saves": saves,
        "toggled": toggled, "tryout_note": tryout_note, "switch_note": switch_note,
        "views": [view_po, view_numbers, view_export, view_articles, view_tryout],
        "backs": [back_po, back_numbers, back_export, back_articles, back_tryout],
        "stepped": {"po": {"steps": [po_step_1, po_step_2, po_step_3], "sample": po_sample, "stepper": stepper_po, "nav": nav_po,
                           "tested": tested, "readings": [summary, problems]},
                    "export": export_view, "articles": articles_view}})
    return saves


def _exact_views_wired(gr, app, language, settings_tab, read: Callable[[dict[str, str]], tuple[Settings, str | None]],
                       clock: Callable[[], datetime], parts: dict) -> None:
    """The new handlers of the section "Koppeling met Exact" (plan of 3 December 2026, Task 6), bound beside those of _exact_section
    and its parts, which stay as they are. parts names the section's blocks: the overview with its rows of the state and of the
    parts, "Stand vernieuwen", the events after which the rows are read again, the five views and their ways back in the order of
    EXACT_PARTS, and for each part guided in steps its three steps, the column of its sample, its stepper, the buttons under its
    steps, the event of its "Testen" and what shows its reading; the switch of the test mode's event, the try-out's answer line and
    the answer line under the switch. The rows are drawn at the page's load, at each select of the settings tab, by "Stand
    vernieuwen" and after each save of a part and the switch of the test mode (exact_overview_shown). A row's button opens its part
    (exact_view_opened) and the way back shows the overview again (exact_view_back); which view is open is kept in a state of the
    page. A step of the stepper, or a button under the steps, shows that step alone (exact_step_shown), and a "Testen" that gave a
    reading shows the step of the reading (exact_reading_shown); a refused one leaves the step where it was, with the field the
    refusal names; the step of each part is kept in a state of the page. After each toggle of the switch of the test mode, its answer
    stands under it (exact_switch_answered: the answer of the part Proefdraaien, whose view is hidden while the overview shows). One
    listener relabels the new words on the language switch (exact_overview_relabelled), each stepper on the step of its part, and
    empties the switch's answer; no listener of the switch and none of the page's timer shows or hides a view or a step, so that what
    is open stays open. Scripts in the browser move the focus after a view or a step is shown. Nothing here writes into the settings
    file."""
    overview, views, backs, stepped = parts["overview"], parts["views"], parts["backs"], parts["stepped"]
    view, steps = parts["view"], parts["steps"]
    shown_steps = [block for part in EXACT_STEPPED for block in (*stepped[part]["steps"], stepped[part]["sample"], stepped[part]["stepper"],
                                                                 stepped[part]["nav"])]
    nothing = gr.update()

    def exact_overview_shown(language_now: str) -> tuple:
        """The rows of the overview as the settings file and the folders hold them now: the state lines and the parts."""
        strings = STRINGS[language_now]
        settings = read(strings)[0]
        lines = state_lines(settings, PoStore(settings.po_store_root), clock(), language_now)
        return exact_state_html(settings, lines, strings), exact_parts_html(settings, strings)

    def views_for(open_part: str) -> list:
        return [gr.update(visible=open_part == "overview"), *[gr.update(visible=part == open_part) for part in EXACT_PARTS]]

    def exact_view_opened(event: gr.EventData) -> tuple:
        """A row's button pressed: (the overview hidden, the view of its part shown and the others hidden, the state of the view on
        the part). A part the page does not know changes nothing."""
        data = getattr(event, "_data", None)
        part = data.get("part") if isinstance(data, dict) else None
        if part not in EXACT_PARTS:
            return tuple([nothing] * (len(EXACT_PARTS) + 2))
        return (*views_for(part), part)

    def exact_view_back() -> tuple:
        """The way back of a view pressed: (the overview shown, every view hidden, the state of the view on the overview)."""
        return (*views_for("overview"), "overview")

    def step_of(part: str, kept) -> int:
        step = kept.get(part, 1) if isinstance(kept, dict) else 1
        return step if step in _EXACT_STEPS else 1

    def moved(part: str, step: int, kept, language_now: str) -> tuple:
        """For each part guided in steps (its three steps, the column of its sample, its stepper, the buttons under its steps), that
        part on that step and the others as they are; and the steps kept, with this one."""
        strings, shown = STRINGS[language_now], []
        for name in EXACT_STEPPED:
            if name != part:
                shown += [nothing] * 6
                continue
            shown += [*[gr.update(visible=n == step) for n in _EXACT_STEPS], gr.update(visible=step < len(_EXACT_STEPS)),
                      exact_stepper_html(part, step, strings), exact_step_nav_html(part, step, strings)]
        return (*shown, {**(kept if isinstance(kept, dict) else {}), part: step})

    def exact_step_shown(event: gr.EventData, kept, language_now: str) -> tuple:
        """A step pressed, in the stepper or under the steps: that step of its part shown alone, the sample beside or below the
        fields in the first two steps only, the stepper and the buttons under the steps on it. A part or a step the page does not
        know changes nothing."""
        data = getattr(event, "_data", None)
        part, step = (data.get("part"), data.get("step")) if isinstance(data, dict) else (None, None)
        if part not in EXACT_STEPPED or isinstance(step, bool) or step not in _EXACT_STEPS:
            return tuple([nothing] * (len(shown_steps) + 1))
        return moved(part, step, kept, language_now)

    def exact_reading_shown(open_part: str, kept, language_now: str, *readings) -> tuple:
        """After "Testen": the open part on its third step, where the reading stands, when the press gave a reading (readings: what
        the part shows of a reading, which "Testen" filled: part 1's summary and the problems of its reading, the text of a trial
        read of part 2 or 3). A refused press empties the reading and gives its answer in the save bar: the part stays on its step."""
        if open_part not in EXACT_STEPPED or not any(isinstance(text, str) and text.strip() for text in readings):
            return tuple([nothing] * (len(shown_steps) + 1))
        return moved(open_part, len(_EXACT_STEPS), kept, language_now)

    def exact_switch_answered(answer: str | None) -> str:
        """After a toggle of the switch of the test mode: its answer, as the part Proefdraaien gives it, under the switch."""
        return answer if isinstance(answer, str) else ""

    def exact_overview_relabelled(language_now: str, kept) -> tuple:
        """The page's language switched: the overview's rows, the ways back, and each stepper with the buttons under its steps on the
        step of its part, in that language; and the answer under the switch emptied, as the part's own answer line is."""
        strings = STRINGS[language_now]
        return (*exact_overview_shown(language_now), *[gr.update(value=strings["exact_title"]) for _ in EXACT_PARTS],
                *[exact_stepper_html(part, step_of(part, kept), strings) for part in EXACT_STEPPED],
                *[exact_step_nav_html(part, step_of(part, kept), strings) for part in EXACT_STEPPED], "")

    quiet = {"show_progress": "hidden", "queue": False}
    rows = [parts["state"], parts["parts"]]
    gr.on(triggers=[app.load, settings_tab.select, parts["refresh"].click], fn=exact_overview_shown, inputs=language, outputs=rows,
          show_progress="hidden")
    for saved in parts["saves"]:
        saved.then(exact_overview_shown, inputs=language, outputs=rows, show_progress="hidden")
    parts["parts"].click(exact_view_opened, inputs=None, outputs=[overview, *views, view], **quiet).then(None, js=_EXACT_VIEW_FOCUS_JS, **quiet)
    gr.on(triggers=[back.click for back in backs], fn=exact_view_back, inputs=None, outputs=[overview, *views, view], **quiet).then(
        None, js=_EXACT_BACK_FOCUS_JS, **quiet)
    gr.on(triggers=[stepped[part][kind].click for part in EXACT_STEPPED for kind in ("stepper", "nav")], fn=exact_step_shown,
          inputs=[steps, language], outputs=[*shown_steps, steps], **quiet).then(None, js=_EXACT_STEP_FOCUS_JS, **quiet)
    for part in EXACT_STEPPED:
        stepped[part]["tested"].then(exact_reading_shown, inputs=[view, steps, language, *stepped[part]["readings"]],
                                     outputs=[*shown_steps, steps], **quiet)
    parts["toggled"].then(exact_switch_answered, inputs=parts["tryout_note"], outputs=parts["switch_note"], **quiet)
    language.change(exact_overview_relabelled, inputs=[language, steps],
                    outputs=[*rows, *backs, *[stepped[part]["stepper"] for part in EXACT_STEPPED],
                             *[stepped[part]["nav"] for part in EXACT_STEPPED], parts["switch_note"]], **quiet)


def _export_part(gr, app, language, settings_tab, read: Callable[[dict[str, str]], tuple[Settings, str | None]], write: Callable, state,
                 state_text: Callable[[Settings, str], str]):
    """Part 2 of the block "Koppeling met Exact", inside the block below part 1, and its events (see the module docstring;
    aid/review/exact_settings.py has what it shows and writes): the columns of an export of order lines, the number convention and the
    tick that the PO number stands on the first line of each PO only, set from one sample with a trial read. read and write are those
    of _settings_tab; state is the block's state lines, which a save fills again with state_text. Every control is made once, the
    twelve dropdowns among them, so that every handler is one of the page's functions. Two states of the page keep the titles the
    dropdowns offer and what the part was filled with (saved_export: the three settings as the file held them at the load, at the select
    of the settings tab or after a save), by which a save from a form that another browser tab, or a change of the file, overtook is
    refused. Returns the event of its save, after which the rail of the settings tab is read again, and the parts of its view that
    _exact_views_wired shows step by step: its three steps, the column of its sample, its stepper, the buttons under its steps, the
    event of its "Testen" and what shows its reading (readings), by which a refused "Testen" leaves the step as it is."""
    first = STRINGS["nl"]
    seen: dict[tuple, tuple[list[list[str]], int, list[str]]] = {}      # the samples read: (file, row) -> (first rows, row, titles)

    def choices(titles: list[str], strings: dict[str, str]) -> list[tuple[str, str]]:
        """The choices of a dropdown: the choice for no column, then the titles offered."""
        return [(strings["exact_export_no_column"], NO_COLUMN), *[(title, title) for title in titles]]

    def number_choices(strings: dict[str, str]) -> list[tuple[str, str]]:
        return [(strings[f"exact_numbers:{value}"], value) for value in ("comma", "point")]

    def help_of(field: str, strings: dict[str, str]) -> str | None:
        """The help under a dropdown: under the line number's only."""
        return strings["exact_export_help:line_id"] if field == "line_id" else None

    def head_table(head: list[list[str]], language_now: str) -> dict:
        return {"headers": head_headers(head, language_now), "data": head}

    def lines_table(rows: list[list[str]], values: dict | None, language_now: str):
        return gr.update(value={"headers": export_headers(values, language_now), "data": rows})

    def offer(titles: list[str], values) -> tuple[list[str], list[str]]:
        """The titles the dropdowns offer and the column each of them holds: the titles of the sample's row with the column titles; a
        column chosen before stays chosen, spelled as the sample spells it where the sample has it (compared as the export reader compares
        titles) and offered after the sample's titles where it has not, so that "Testen" names it."""
        offered = {title.casefold(): title for title in titles}
        kept = []
        for value in values:
            title = (value or "").strip()
            kept.append(NO_COLUMN if title in ("", NO_COLUMN) else offered.setdefault(title.casefold(), title))
        return list(offered.values()), kept

    def updates(offered: list[str], kept: list[str], strings: dict[str, str]) -> list:
        return [gr.update(choices=choices(offered, strings), value=value) for value in kept]

    def file_of(sample: str) -> tuple | None:
        """The sample as what was read of it is kept: its path, size and modification time; None when the file cannot be looked at."""
        try:
            status = Path(sample).stat()
        except OSError:
            return None
        return str(sample), status.st_size, status.st_mtime_ns

    def sample_read(sample: str | None, row, language_now: str) -> tuple[dict, int | None, list[str] | None, str]:
        """The sample as the part shows it: (the table of its first rows, the row with the column titles, its titles, the line under the
        table). The row is the one typed, a whole number from 1; an empty field, 0 or a negative number is none, and the row is then the
        one the sample's titles are found on (sample_head). One read of the file gives the table and the titles, and is kept for the same
        file (the same path, size and modification time) and the same row, so that a select of the settings tab or a language switch
        reads the sample no more. No sample, or one that the export reader refuses as a whole or that cannot be opened: an empty table, no
        row, None for the titles, and the sentence that says why ("" for no sample)."""
        strings = STRINGS[language_now]
        if not sample:
            return head_table([], language_now), None, None, ""
        try:
            typed = int(row) if row is not None and int(row) >= 1 else None
            file = file_of(sample)
            read = seen.get((file, typed)) if file is not None else None
            if read is None:
                read = sample_head(Path(sample), typed)        # the reader's refusal of the file, or the OSError of one that is gone
                if file is not None:
                    if len(seen) > 8:                    # the samples of other files and rows: read again when they come back
                        seen.clear()
                    seen[(file, typed)] = seen[(file, read[1])] = read
            head, found, titles = read
        except ExportRefused as refused:
            return head_table([], language_now), None, None, refusal_text(refused, language_now, _literal)
        except OSError:
            return head_table([], language_now), None, None, strings["exact_export_unopenable"]
        except Exception as error:                       # anything else, by the class of its error
            return head_table([], language_now), None, None, strings["settings_failed"].format(code=type(error).__name__)
        return head_table(head, language_now), found, titles, ""

    def given(values: tuple) -> tuple[dict, object, str]:
        """The inputs of "Testen" and "Exportkolommen opslaan" after the sample: (the form, what the part was filled with, the language)."""
        count = len(EXPORT_FORM)
        return dict(zip(EXPORT_FORM, values)) | {"numbers": values[count], "fill_down": values[count + 1]}, values[-2], values[-1]

    def judged(sample: str | None, form: dict, language_now: str) -> tuple[dict | None, ExportTrial | None, list[str]]:
        """The form and the sample judged: (the three settings or None, the trial read of the sample with them or None, the problems
        before the reading: of the form in the order of its fields, then a missing sample). A file that cannot be opened raises its
        OSError."""
        settings, refused = export_from_form(form, language_now)
        before = [refused[field] for field in EXPORT_FORM if field in refused]
        before += [] if sample else [STRINGS[language_now]["exact_problem:no_sample"]]
        tried = export_trial(Path(sample), settings, language_now, _literal) if settings is not None and sample else None
        return settings, tried, before

    def reading(tried: ExportTrial | None, settings: dict | None, language_now: str) -> tuple:
        """A trial read as the part shows it: (what it says, the table of the first and the last order)."""
        if tried is None:
            return "", lines_table([], None, language_now)
        return export_text(tried, settings, language_now), lines_table(export_lines(tried, settings, language_now), settings, language_now)

    def export_opened(sample: str | None, row, language_now: str) -> tuple:
        """The page loaded, or the settings tab selected: the part filled with the three settings of the file (the settings in use when
        the file cannot be read): each dropdown on its saved column, offering the titles of the sample's row with the column titles while
        a sample is chosen, and the saved columns; the convention and the tick; the titles offered; and what the part is filled with."""
        strings = STRINGS[language_now]
        settings = read(strings)[0]
        form = form_from_export(settings)
        offered, kept = offer(sample_read(sample, row, language_now)[2] or [], [form[field] for field in EXPORT_FORM])
        return (*updates(offered, kept, strings), form["numbers"], form["fill_down"], offered, saved_export(settings))

    def export_sample_shown(sample: str | None, *values) -> tuple:
        """A sample chosen, or taken away: (the table of its first rows, the line under it, the row with the column titles, the twelve
        dropdowns, the titles offered, the reading emptied, the table of the orders emptied, the note emptied). The dropdowns offer
        the titles of the row found and keep each column chosen (offer). A sample that the reader refuses as a whole, or that cannot be
        opened, is named by its sentence and leaves the dropdowns as they are, as does a sample taken away."""
        *chosen, language_now = values
        strings = STRINGS[language_now]
        head, row, titles, line = sample_read(sample, None, language_now)
        cleared = ("", lines_table([], None, language_now), "")
        if titles is None:
            return (head, line, None, *[gr.update()] * (len(EXPORT_FORM) + 1), *cleared)
        offered, kept = offer(titles, chosen)
        return (head, "", row, *updates(offered, kept, strings), offered, *cleared)

    def export_header_shown(sample: str | None, row, *values) -> tuple:
        """Another row typed as the row with the column titles: (the twelve dropdowns offering its titles and keeping each column chosen,
        the titles offered, the line under the table of the first rows). Without a sample nothing changes; a sample that cannot be read
        any more is named by its sentence."""
        *chosen, language_now = values
        if not sample:
            return tuple([gr.update()] * (len(EXPORT_FORM) + 2))
        _, _, titles, line = sample_read(sample, row, language_now)
        if titles is None:
            return (*[gr.update()] * (len(EXPORT_FORM) + 1), line)
        offered, kept = offer(titles, chosen)
        return (*updates(offered, kept, STRINGS[language_now]), offered, "")

    def export_tested(sample: str | None, *values) -> tuple:
        """"Testen": the sample read with the three settings of the form; nothing is written. (What the trial read says, the table of the
        first and the last order, and the note with the problems of the form and of a missing sample, or that the sample cannot be
        opened.)"""
        form, _, language_now = given(values)
        strings = STRINGS[language_now]
        try:
            settings, tried, before = judged(sample, form, language_now)
        except OSError:
            return ("", lines_table([], None, language_now), strings["exact_export_unopenable"])
        except Exception as error:                       # anything else, by the class of its error
            return ("", lines_table([], None, language_now), strings["settings_failed"].format(code=type(error).__name__))
        return (*reading(tried, settings, language_now), " ".join(before))

    def export_saved(sample: str | None, *values) -> tuple:
        """"Exportkolommen opslaan": the sample read as "Testen" reads it, and the three settings written into the settings file when nothing is wrong
        (write, which writes the keys whose value changed): (the note, the state lines, what the part is now filled with, the reading).
        Any problem of the form or of the sample refuses the save, each named in the page's language, and nothing is written; so does a
        settings file that cannot be read, with its line, and a file whose three settings are no longer those the part was filled with
        (another browser tab saved, or the file was changed), which the save sees inside the lock of update_settings_file."""
        form, filled, language_now = given(values)
        strings = STRINGS[language_now]
        try:
            settings, tried, before = judged(sample, form, language_now)
        except OSError:
            return (strings["exact_not_saved"].format(problems=strings["exact_export_unopenable"]), gr.update(), filled,
                    *reading(None, None, language_now))
        except Exception as error:                       # anything else, by the class of its error
            return (strings["settings_failed"].format(code=type(error).__name__), gr.update(), filled, *reading(None, None, language_now))
        shown_now = reading(tried, settings, language_now)
        problems = before + (tried.problems if tried is not None else [])
        if problems:
            return (strings["exact_not_saved"].format(problems=" ".join(problems)), gr.update(), filled, *shown_now)

        def build(held: Settings) -> dict:
            if not isinstance(filled, dict) or saved_export(held) != filled:
                raise _Refused(strings["exact_export_changed"])
            return settings

        saved, note, _ = write(build, strings)
        if saved is None:
            return (note, gr.update(), filled, *shown_now)
        return (strings["exact_export_saved"], state_text(saved, language_now), saved_export(saved), *shown_now)

    def export_relabel(language_now: str, sample: str | None, row, *values) -> tuple:
        """The page's language switched: part 2 in the other language, with what is chosen kept, the table of the first rows and the line
        under it included; the note and the reading are emptied, for "Testen" to read the sample again in that language."""
        *chosen, offered_now, numbers_now = values
        strings = STRINGS[language_now]
        head, _, _, line = sample_read(sample, row, language_now)
        return (f"### {strings['exact_part_export']}", strings["exact_export_intro"], gr.update(label=strings["exact_export_sample"]),
                gr.update(label=strings["exact_export_head"], value=head), line, gr.update(label=strings["exact_export_header_row"]),
                *[gr.update(label=field_label(field, language_now), info=help_of(field, strings), choices=choices(offered_now or [], strings),
                            value=value) for field, value in zip(EXPORT_FORM, chosen)],
                gr.update(label=strings["exact_export_field:numbers"], choices=number_choices(strings), value=numbers_now),
                gr.update(label=strings["exact_export_field:fill_down"]), gr.update(value=strings["exact_test"]),
                gr.update(value=strings["exact_export_save"]), "", "", lines_table([], None, language_now))

    # The settings redesign (Task 6): the part is a view of its own, guided in three steps shown one at a time (_exact_views_wired);
    # the first rows of the sample, a wide table, stand below the fields in the first two steps.
    with gr.Column(elem_id="export-part"):
        part = gr.Markdown(f"### {first['exact_part_export']}", elem_classes=["ia-exact-title"])
        intro = gr.Markdown(first["exact_export_intro"])
        stepper = gr.HTML(exact_stepper_html("export", 1, first), elem_id="exact-stepper-export", apply_default_css=False, container=False,
                          padding=False, js_on_load=EXACT_STEPS_JS)
        with gr.Column(elem_id="exact-export-step-1") as step_1:
            sample = gr.File(label=first["exact_export_sample"], type="filepath", elem_id="export-sample")      # any file, as part 1's
            sample_note = gr.Markdown("", elem_id="export-sample-note", elem_classes=["answer"])
            row = gr.Number(value=None, label=first["exact_export_header_row"], precision=0, elem_id="export-row")   # empty or below 1: found
        with gr.Column(visible=False, elem_id="exact-export-step-2", elem_classes=["ia-scroll", "ia-fade"]) as step_2:
            fields = {}
            for start in range(0, len(EXPORT_FORM), 3):          # three to a row, so that "(staat niet in het bestand)" stays whole
                with gr.Row():
                    for field in EXPORT_FORM[start:start + 3]:
                        fields[field] = gr.Dropdown(choices=choices([], first), value=NO_COLUMN, label=field_label(field, "nl"),
                                                    info=help_of(field, first), elem_id=f"export-field-{field}")
            numbers = gr.Radio(choices=number_choices(first), value="point", label=first["exact_export_field:numbers"], elem_id="export-numbers")
            fill_down = gr.Checkbox(value=False, label=first["exact_export_field:fill_down"], elem_id="export-fill-down")
        with gr.Column(elem_id="exact-export-sample", elem_classes=["ia-scroll", "ia-fade"]) as sample_part:
            head = gr.Dataframe(value=head_table([], "nl"), label=first["exact_export_head"], interactive=False, wrap=True, elem_id="export-head")
        with gr.Column(visible=False, elem_id="exact-export-step-3") as step_3:
            read_text = gr.Markdown("", elem_id="export-read")
            lines = gr.Dataframe(value={"headers": export_headers(None, "nl"), "data": []}, interactive=False, wrap=True, elem_id="export-lines")
        nav = gr.HTML(exact_step_nav_html("export", 1, first), elem_id="exact-step-nav-export", apply_default_css=False, container=False,
                      padding=False, js_on_load=EXACT_STEPS_JS)
        with gr.Row(elem_id="export-savebar", elem_classes=["ia-savebar", "ia-exact-savebar"]):
            test_button = gr.Button(first["exact_test"], elem_id="export-test", scale=0)
            save_button = gr.Button(first["exact_export_save"], variant="primary", elem_id="export-save", scale=0)
            with gr.Column(scale=1, min_width=200):
                note = gr.Markdown("", elem_id="export-note", elem_classes=["answer"])
        offered = gr.State([])                       # the titles the twelve dropdowns offer
        filled = gr.State(None)                      # what the part was filled with: saved_export of the file at that moment
        gr.HTML("", head=f"<style>{_WHOLE_TITLES}</style>", container=False, padding=False, js_on_load=None)   # last: its space shows nowhere

    chosen = [fields[field] for field in EXPORT_FORM]
    gr.on(triggers=[app.load, settings_tab.select], fn=export_opened, inputs=[sample, row, language],
          outputs=[*chosen, numbers, fill_down, offered, filled])
    sample.change(export_sample_shown, inputs=[sample, *chosen, language], outputs=[head, sample_note, row, *chosen, offered, read_text, lines, note])
    row.input(export_header_shown, inputs=[sample, row, *chosen, language], outputs=[*chosen, offered, sample_note])
    tried_with = [sample, *chosen, numbers, fill_down, filled, language]
    tested = test_button.click(export_tested, inputs=tried_with, outputs=[read_text, lines, note])
    saved = save_button.click(export_saved, inputs=tried_with, outputs=[note, state, filled, read_text, lines])
    language.change(export_relabel, inputs=[language, sample, row, *chosen, offered, numbers],
                    outputs=[part, intro, sample, head, sample_note, row, *chosen, numbers, fill_down, test_button, save_button, note, read_text,
                             lines], queue=False)
    return saved, {"steps": [step_1, step_2, step_3], "sample": sample_part, "stepper": stepper, "nav": nav, "tested": tested,
                   "readings": [read_text]}


def _articles_part(gr, app, language, settings_tab, read: Callable[[dict[str, str]], tuple[Settings, str | None]], write: Callable):
    """Part 3 of the block "Koppeling met Exact", inside the block below part 2, and its events (see the module docstring;
    aid/review/exact_settings.py has what it shows and writes): the columns of an export of articles with their purchase prices and the
    convention of its numbers, set from one sample with a trial read, as part 2 sets the export of order lines. It stores no price:
    the export itself is given on the tab "Prijslijst". read and write are those of _settings_tab. Every control is made once, so
    that every handler is one of the page's functions. Two states of the page keep the titles the dropdowns offer and what the part
    was filled with (saved_articles: the two settings as the file held them at the load, at the select of the settings tab or after a
    save), by which a save from a form that another browser tab, or a change of the file, overtook is refused. Returns the event of
    its save, after which the rail of the settings tab is read again, and the parts of its view that _exact_views_wired shows step
    by step, as _export_part returns them."""
    first = STRINGS["nl"]
    seen: dict[tuple, tuple[list[list[str]], int, list[str]]] = {}      # the samples read: (file, row) -> (first rows, row, titles)

    def choices(titles: list[str], strings: dict[str, str]) -> list[tuple[str, str]]:
        """The choices of a dropdown: the choice for no column, then the titles offered."""
        return [(strings["exact_export_no_column"], NO_COLUMN), *[(title, title) for title in titles]]

    def number_choices(strings: dict[str, str]) -> list[tuple[str, str]]:
        return [(strings[f"exact_numbers:{value}"], value) for value in ("comma", "point")]

    def head_table(head: list[list[str]], language_now: str) -> dict:
        return {"headers": head_headers(head, language_now), "data": head}

    def rows_table(rows: list[list[str]], values: dict | None, language_now: str):
        return gr.update(value={"headers": articles_headers(values, language_now), "data": rows})

    def offer(titles: list[str], values) -> tuple[list[str], list[str]]:
        """The titles the dropdowns offer and the column each of them holds, as part 2 offers them: the titles of the sample's row with
        the column titles; a column chosen before stays chosen, spelled as the sample spells it where the sample has it and offered
        after the sample's titles where it has not, so that "Testen" names it."""
        offered = {title.casefold(): title for title in titles}
        kept = []
        for value in values:
            title = (value or "").strip()
            kept.append(NO_COLUMN if title in ("", NO_COLUMN) else offered.setdefault(title.casefold(), title))
        return list(offered.values()), kept

    def updates(offered: list[str], kept: list[str], strings: dict[str, str]) -> list:
        return [gr.update(choices=choices(offered, strings), value=value) for value in kept]

    def sample_read(sample: str | None, row, language_now: str) -> tuple[dict, int | None, list[str] | None, str]:
        """The sample as the part shows it, as part 2 shows its sample: (the table of its first rows, the row with the column titles,
        its titles, the line under the table). One read of the file gives the table and the titles, and is kept for the same file (its
        path, size and modification time) and the same row. No sample, or one that the export reader refuses as a whole or that cannot
        be opened: an empty table, no row, None for the titles, and the sentence that says why ("" for no sample)."""
        strings = STRINGS[language_now]
        if not sample:
            return head_table([], language_now), None, None, ""
        try:
            typed = int(row) if row is not None and int(row) >= 1 else None
            status = Path(sample).stat()
            file = (str(sample), status.st_size, status.st_mtime_ns)
            if (file, typed) not in seen:
                if len(seen) > 8:                        # the samples of other files and rows: read again when they come back
                    seen.clear()
                found = sample_head(Path(sample), typed)     # the reader's refusal of the file, or the OSError of one that is gone
                seen[(file, typed)] = seen[(file, found[1])] = found
            head, found_row, titles = seen[(file, typed)]
        except ExportRefused as refused:
            return head_table([], language_now), None, None, refusal_text(refused, language_now, _literal)
        except OSError:
            return head_table([], language_now), None, None, strings["exact_export_unopenable"]
        except Exception as error:                       # anything else, by the class of its error
            return head_table([], language_now), None, None, strings["settings_failed"].format(code=type(error).__name__)
        return head_table(head, language_now), found_row, titles, ""

    def given(values: tuple) -> tuple[dict, object, str]:
        """The inputs of "Testen" and "Artikelkolommen opslaan" after the sample: (the form, what the part was filled with, the language)."""
        count = len(ARTICLE_FORM)
        return dict(zip(ARTICLE_FORM, values)) | {"numbers": values[count]}, values[-2], values[-1]

    def judged(sample: str | None, form: dict, language_now: str) -> tuple[dict | None, ArticlesTrial | None, list[str]]:
        """The form and the sample judged: (the two settings or None, the trial read of the sample with them or None, the problems
        before the reading: of the form in the order of its fields, then a missing sample). A file that cannot be opened raises its
        OSError."""
        settings, refused = articles_from_form(form, language_now)
        before = [refused[field] for field in ARTICLE_FORM if field in refused]
        before += [] if sample else [STRINGS[language_now]["exact_problem:no_sample"]]
        tried = articles_trial(Path(sample), settings, language_now, _literal) if settings is not None and sample else None
        return settings, tried, before

    def reading(tried: ArticlesTrial | None, settings: dict | None, language_now: str) -> tuple:
        """A trial read as the part shows it: (what it says, the table of the first articles as read)."""
        if tried is None:
            return "", rows_table([], None, language_now)
        return articles_text(tried, language_now), rows_table(articles_rows(tried, settings, language_now), settings, language_now)

    def articles_opened(sample: str | None, row, language_now: str) -> tuple:
        """The page loaded, or the settings tab selected: the part filled with the two settings of the file (the settings in use when
        the file cannot be read): each dropdown on its saved column, offering the titles of the sample's row with the column titles
        while a sample is chosen, and the saved columns; the convention; the titles offered; and what the part is filled with."""
        strings = STRINGS[language_now]
        settings = read(strings)[0]
        form = form_from_articles(settings)
        offered, kept = offer(sample_read(sample, row, language_now)[2] or [], [form[field] for field in ARTICLE_FORM])
        return (*updates(offered, kept, strings), form["numbers"], offered, saved_articles(settings))

    def articles_sample_shown(sample: str | None, *values) -> tuple:
        """A sample chosen, or taken away: (the table of its first rows, the line under it, the row with the column titles, the three
        dropdowns, the titles offered, the reading emptied, the table of the articles emptied, the note emptied). A sample that the
        reader refuses as a whole, or that cannot be opened, is named by its sentence and leaves the dropdowns as they are, as does a
        sample taken away."""
        *chosen, language_now = values
        head, row, titles, line = sample_read(sample, None, language_now)
        cleared = ("", rows_table([], None, language_now), "")
        if titles is None:
            return (head, line, None, *[gr.update()] * (len(ARTICLE_FORM) + 1), *cleared)
        offered, kept = offer(titles, chosen)
        return (head, "", row, *updates(offered, kept, STRINGS[language_now]), offered, *cleared)

    def articles_header_shown(sample: str | None, row, *values) -> tuple:
        """Another row typed as the row with the column titles: (the three dropdowns offering its titles and keeping each column
        chosen, the titles offered, the line under the table of the first rows). Without a sample nothing changes."""
        *chosen, language_now = values
        if not sample:
            return tuple([gr.update()] * (len(ARTICLE_FORM) + 2))
        _, _, titles, line = sample_read(sample, row, language_now)
        if titles is None:
            return (*[gr.update()] * (len(ARTICLE_FORM) + 1), line)
        offered, kept = offer(titles, chosen)
        return (*updates(offered, kept, STRINGS[language_now]), offered, "")

    def articles_tested(sample: str | None, *values) -> tuple:
        """"Testen": the sample read with the two settings of the form; nothing is written. (What the trial read says, the table of
        the first articles as read, and the note with the problems of the form and of a missing sample, or that the sample cannot be
        opened.)"""
        form, _, language_now = given(values)
        strings = STRINGS[language_now]
        try:
            settings, tried, before = judged(sample, form, language_now)
        except OSError:
            return ("", rows_table([], None, language_now), strings["exact_export_unopenable"])
        except Exception as error:                       # anything else, by the class of its error
            return ("", rows_table([], None, language_now), strings["settings_failed"].format(code=type(error).__name__))
        return (*reading(tried, settings, language_now), " ".join(before))

    def articles_saved(sample: str | None, *values) -> tuple:
        """"Artikelkolommen opslaan": the sample read as "Testen" reads it, and the two settings written into the settings file when nothing is wrong
        (write, which writes the keys whose value changed): (the note, what the part is now filled with, the reading). No price is
        stored. Any problem of the form or of the sample refuses the save, each named in the page's language, and nothing is written;
        so does a settings file that cannot be read, with its line, and a file whose two settings are no longer those the part was
        filled with, which the save sees inside the lock of update_settings_file."""
        form, filled, language_now = given(values)
        strings = STRINGS[language_now]
        try:
            settings, tried, before = judged(sample, form, language_now)
        except OSError:
            return (strings["exact_not_saved"].format(problems=strings["exact_export_unopenable"]), filled, *reading(None, None, language_now))
        except Exception as error:                       # anything else, by the class of its error
            return (strings["settings_failed"].format(code=type(error).__name__), filled, *reading(None, None, language_now))
        shown_now = reading(tried, settings, language_now)
        problems = before + (tried.problems if tried is not None else [])
        if problems:
            return (strings["exact_not_saved"].format(problems=" ".join(problems)), filled, *shown_now)

        def build(held: Settings) -> dict:
            if not isinstance(filled, dict) or saved_articles(held) != filled:
                raise _Refused(strings["exact_export_changed"])
            return settings

        saved, note, _ = write(build, strings)
        if saved is None:
            return (note, filled, *shown_now)
        return (strings["exact_export_saved"], saved_articles(saved), *shown_now)

    def articles_relabel(language_now: str, sample: str | None, row, *values) -> tuple:
        """The page's language switched: part 3 in the other language, with what is chosen kept, the table of the first rows and the
        line under it included; the note and the reading are emptied, for "Testen" to read the sample again in that language."""
        *chosen, offered_now, numbers_now = values
        strings = STRINGS[language_now]
        head, _, _, line = sample_read(sample, row, language_now)
        return (f"### {strings['exact_part_articles']}", strings["exact_articles_intro"], gr.update(label=strings["exact_articles_sample"]),
                gr.update(label=strings["exact_export_head"], value=head), line, gr.update(label=strings["exact_export_header_row"]),
                *[gr.update(label=article_label(field, language_now), choices=choices(offered_now or [], strings), value=value)
                  for field, value in zip(ARTICLE_FORM, chosen)],
                gr.update(label=strings["exact_export_field:numbers"], choices=number_choices(strings), value=numbers_now),
                gr.update(value=strings["exact_test"]), gr.update(value=strings["exact_articles_save"]), "", "",
                rows_table([], None, language_now))

    # The settings redesign (Task 6): the part is a view of its own, guided in three steps as part 2 is (_exact_views_wired).
    with gr.Column(elem_id="articles-part"):
        part = gr.Markdown(f"### {first['exact_part_articles']}", elem_classes=["ia-exact-title"])
        intro = gr.Markdown(first["exact_articles_intro"])
        stepper = gr.HTML(exact_stepper_html("articles", 1, first), elem_id="exact-stepper-articles", apply_default_css=False,
                          container=False, padding=False, js_on_load=EXACT_STEPS_JS)
        with gr.Column(elem_id="exact-articles-step-1") as step_1:
            sample = gr.File(label=first["exact_articles_sample"], type="filepath", elem_id="articles-sample")      # any file, as part 2's
            sample_note = gr.Markdown("", elem_id="articles-sample-note", elem_classes=["answer"])
            row = gr.Number(value=None, label=first["exact_export_header_row"], precision=0, elem_id="articles-row")   # empty or below 1: found
        with gr.Column(visible=False, elem_id="exact-articles-step-2", elem_classes=["ia-scroll", "ia-fade"]) as step_2:
            with gr.Row():
                fields = {field: gr.Dropdown(choices=choices([], first), value=NO_COLUMN, label=article_label(field, "nl"),
                                             elem_id=f"articles-field-{field}") for field in ARTICLE_FORM}
            numbers = gr.Radio(choices=number_choices(first), value="point", label=first["exact_export_field:numbers"], elem_id="articles-numbers")
        with gr.Column(elem_id="exact-articles-sample", elem_classes=["ia-scroll", "ia-fade"]) as sample_part:
            head = gr.Dataframe(value=head_table([], "nl"), label=first["exact_export_head"], interactive=False, wrap=True, elem_id="articles-head")
        with gr.Column(visible=False, elem_id="exact-articles-step-3") as step_3:
            read_text = gr.Markdown("", elem_id="articles-read")
            rows = gr.Dataframe(value={"headers": articles_headers(None, "nl"), "data": []}, interactive=False, wrap=True, elem_id="articles-rows")
        nav = gr.HTML(exact_step_nav_html("articles", 1, first), elem_id="exact-step-nav-articles", apply_default_css=False, container=False,
                      padding=False, js_on_load=EXACT_STEPS_JS)
        with gr.Row(elem_id="articles-savebar", elem_classes=["ia-savebar", "ia-exact-savebar"]):
            test_button = gr.Button(first["exact_test"], elem_id="articles-test", scale=0)
            save_button = gr.Button(first["exact_articles_save"], variant="primary", elem_id="articles-save", scale=0)
            with gr.Column(scale=1, min_width=200):
                note = gr.Markdown("", elem_id="articles-note", elem_classes=["answer"])
        offered = gr.State([])                       # the titles the three dropdowns offer
        filled = gr.State(None)                      # what the part was filled with: saved_articles of the file at that moment

    chosen = [fields[field] for field in ARTICLE_FORM]
    gr.on(triggers=[app.load, settings_tab.select], fn=articles_opened, inputs=[sample, row, language], outputs=[*chosen, numbers, offered, filled])
    sample.change(articles_sample_shown, inputs=[sample, *chosen, language], outputs=[head, sample_note, row, *chosen, offered, read_text, rows, note])
    row.input(articles_header_shown, inputs=[sample, row, *chosen, language], outputs=[*chosen, offered, sample_note])
    tried_with = [sample, *chosen, numbers, filled, language]
    tested = test_button.click(articles_tested, inputs=tried_with, outputs=[read_text, rows, note])
    saved = save_button.click(articles_saved, inputs=tried_with, outputs=[note, filled, read_text, rows])
    language.change(articles_relabel, inputs=[language, sample, row, *chosen, offered, numbers],
                    outputs=[part, intro, sample, head, sample_note, row, *chosen, numbers, test_button, save_button, note, read_text, rows],
                    queue=False)
    return saved, {"steps": [step_1, step_2, step_3], "sample": sample_part, "stepper": stepper, "nav": nav, "tested": tested,
                   "readings": [read_text]}


def _tryout_section(gr, app, language, settings_tab, refresh, read: Callable[[dict[str, str]], tuple[Settings, str | None]], write: Callable,
                    clock: Callable[[], datetime], reader: "_Reader | None" = None, switch_place=None):
    """The part "Proefdraaien met een inkooporder uit Exact" at the end of the block "Koppeling met Exact", with the switch of the test
    mode, and their events (see the module docstring; aid/tryout.py makes the try-out and reads it back, aid/sources/dropin.py puts
    it into the watched folder). refresh is the block's button "Stand vernieuwen", which fills the part again; read and write are
    those of _settings_tab; clock is the time of the page's own actions, the moment a try-out is made, which gives it its date, its
    title and the time in its file's name. Every control is made once. A state of the page keeps what the switch was filled with,
    test_mode as the file held it, by which a toggle of a switch that another browser tab overtook is refused, as the block's form is
    (ruling L6). `reader` is the AI section's choice of the reader with its line, which follow a save of the switch that put the
    parser in the place of Azure OpenAI or Foundry. switch_place, when given, is the container the switch stands in, apart from
    the part (the settings redesign puts it in the last row of the overview of "Koppeling met Exact"). Returns the event of the
    switch, after which the rail of the settings tab and the chip of the test mode are read again, and the part's answer line
    (tryout-note), which the overview repeats under the switch."""
    first = STRINGS["nl"]

    def change_choices(strings: dict[str, str]) -> list[tuple[str, str]]:
        return [(strings[f"tryout_change:{change}"], change) for change in CHANGES]

    def store_of(settings: Settings) -> PoStore:
        return PoStore(settings.po_store_root, settings.authorization_limit)

    def part(settings: Settings, strings: dict[str, str], keep: str | None = None) -> tuple:
        """The part as the settings give it: (the line that says why it offers nothing, the controls shown or hidden, the cart's
        part with them, the dropdown of the POs the store knows, with `keep` chosen while the store knows it and else the one filed
        last, a note that the store knows none)."""
        if not offers_tryouts(settings):
            return strings["tryout_not_offered"], gr.update(visible=False), gr.update(visible=False), gr.update(choices=[], value=None), ""
        known = known_pos(store_of(settings))
        numbers = [number for _, number in known]
        chosen = keep if keep in numbers else (numbers[0] if numbers else None)
        return ("", gr.update(visible=True), gr.update(visible=True), gr.update(choices=known, value=chosen),
                "" if known else strings["tryout_none_known"])

    def drawn(po_number: str | None, change: str | None, strings: dict[str, str]) -> tuple[dict, tuple[bytes, str, Settings] | str]:
        """The try-out of the PO chosen with the change chosen, as the settings file and the store now stand, read back before it
        leaves the page (checked_confirmation): (the dropdown, filled from the store when no PO was chosen, with the one filed last
        chosen, which the try-out is then made of; and (its PDF, the name of its file, the settings), or the note that says why
        there is none: the line of a settings file that cannot be read, the part not offered, no PO known, or a PO that gives no
        try-out, by the sentence of its reason). Nothing is written but in the read-back's own folder, which goes again at once."""
        settings, line = read(strings)
        if line is not None:
            return gr.update(), line
        if not offers_tryouts(settings):
            return gr.update(), strings["tryout_not_offered"]
        store, dropdown = store_of(settings), gr.update()
        if not po_number:                                # nothing chosen: the dropdown filled from the store first (ruling Y7)
            known = known_pos(store)
            po_number = known[0][1] if known else None
            dropdown = gr.update(choices=known, value=po_number)
        po = made_from(store, po_number) if po_number else None
        if po is None:
            return dropdown, strings["tryout_none_known"]
        now = clock()
        try:
            return dropdown, (checked_confirmation(po, change or "none", now, settings, store), file_name(po, now), settings)
        except TryoutRefused as refused:
            return dropdown, strings["tryout_refused"].format(reason=strings[f"tryout_reason:{refused.reason}"])

    def tryout_opened(language_now: str) -> tuple:
        """The page loaded, or the settings tab selected: the switch as the settings file holds the test mode (the settings in use when
        it cannot be read), what the switch is filled with, the part as those settings give it, and the download emptied."""
        strings = STRINGS[language_now]
        settings = read(strings)[0]
        why, controls_shown, cart_shown, choices, note = part(settings, strings)
        return settings.test_mode, settings.test_mode, why, controls_shown, cart_shown, choices, gr.update(value=None, visible=False), note

    def tryout_refreshed(language_now: str, po_now: str | None) -> tuple:
        """"Stand vernieuwen" (ruling Y7): the switch and the part filled again as the settings file and the store now stand, the PO
        chosen kept while the store knows it; the download goes when another PO is chosen, or none."""
        strings = STRINGS[language_now]
        settings = read(strings)[0]
        why, controls_shown, cart_shown, choices, note = part(settings, strings, keep=po_now)
        kept = bool(po_now) and choices.get("value") == po_now
        return (settings.test_mode, settings.test_mode, why, controls_shown, cart_shown, choices,
                gr.update() if kept else gr.update(value=None, visible=False), note)

    def tryout_made(po_number: str | None, change: str | None, language_now: str) -> tuple:
        """"Proefbevestiging maken (pdf)": (the dropdown, the download, the note). The try-out is written into a folder of its own in
        the page library's temporary folder, the one the download is served from, so that it is the one file written; the library
        removes it as it removes its own files. Without a try-out the download is emptied and the note says why, and nothing is
        written."""
        strings = STRINGS[language_now]
        dropdown, nothing = gr.update(), gr.update(value=None, visible=False)
        try:
            dropdown, made = drawn(po_number, change, strings)
            if isinstance(made, str):
                return dropdown, nothing, made
            pdf, name, _ = made
            Path(download.GRADIO_CACHE).mkdir(parents=True, exist_ok=True)
            path = Path(tempfile.mkdtemp(prefix="tryout_", dir=download.GRADIO_CACHE)) / name
            path.write_bytes(pdf)
        except Exception as error:
            return dropdown, nothing, strings["settings_failed"].format(code=type(error).__name__)
        return dropdown, gr.update(value=str(path), visible=True), strings["tryout_made"]

    def tryout_given(po_number: str | None, change: str | None, language_now: str) -> tuple:
        """"Proefbevestiging direct aan de assistent geven": the try-out put into the watched folder of the settings (drop), from a copy
        in a folder of its own under <cases_root>/tmp/work that goes again at once; the runner opens the case at its next pass. (the
        dropdown, the download emptied, so that no file of an earlier choice stays offered, the note); without a try-out the note says
        why, and nothing is written."""
        strings = STRINGS[language_now]
        dropdown, nothing = gr.update(), gr.update(value=None, visible=False)
        try:
            dropdown, made = drawn(po_number, change, strings)
            if isinstance(made, str):
                return dropdown, nothing, made
            pdf, name, settings = made
            with work_copy_folder(settings.cases_root / TEMPORARY / WORK, "aid_tryout_") as folder:
                (folder / name).write_bytes(pdf)
                drop(folder / name, name, settings.watched_folder)
        except Exception as error:
            return dropdown, nothing, strings["settings_failed"].format(code=type(error).__name__)
        return dropdown, nothing, strings["tryout_given"]

    def tryout_chosen() -> dict:
        """Another PO or change chosen by the buyer: the download of the choice before goes (ruling Y14)."""
        return gr.update(value=None, visible=False)

    def cart_choices(strings: dict[str, str]) -> list[tuple[str, str]]:
        return [(strings[f"tryout_cart_change:{change}"], change) for change in CART_CHANGES]

    def tryout_cart_made(po_number: str | None, change: str | None, language_now: str) -> tuple:
        """"Proefwinkelwagen maken": (the dropdown, the note). The try-out cart of the PO chosen, as it stands in the store, with the
        change chosen for the cart, read back before the note offers its link (checked_cart) and then written as
        <cases_root>/tryout/<PO number>_<change>.html (write_cart), the one file written; the note gives the link to it on the capture
        server. Without a PO chosen the dropdown is filled from the store first and the order filed last taken, as for a try-out
        confirmation. Without a cart the note says why (the line of a settings file that cannot be read, the part not offered, no PO
        known, or the sentence of the reason for which the PO gives none), and nothing is written."""
        strings = STRINGS[language_now]
        settings, line = read(strings)
        if line is not None:
            return gr.update(), line
        if not offers_tryouts(settings):
            return gr.update(), strings["tryout_not_offered"]
        store, dropdown = store_of(settings), gr.update()
        try:
            if not po_number:
                known = known_pos(store)
                po_number = known[0][1] if known else None
                dropdown = gr.update(choices=known, value=po_number)
            po = store.as_it_stands(po_number) if po_number else None
            if po is None:
                return dropdown, strings["tryout_none_known"]
            now = clock()
            po = as_compared(po, settings, store, now)   # the order as a try-out's case is compared with it: the cart starts from it
            checked_cart(po, change or "none", now, settings, store)
            name = write_cart(settings.cases_root, po, change or "none", now.date())
        except TryoutRefused as refused:
            return dropdown, strings["tryout_refused"].format(reason=strings[f"tryout_reason:{refused.reason}"])
        except Exception as error:
            return dropdown, strings["settings_failed"].format(code=type(error).__name__)
        link = cart_link(name)
        return dropdown, strings["tryout_cart_made"].format(link=f"[{link}]({link})")

    def tryout_cart_relabel(language_now: str, change_now: str | None) -> tuple:
        """The page's language switched: the choice and the button of the try-out cart in that language, the change chosen kept."""
        strings = STRINGS[language_now]
        return (gr.update(label=strings["tryout_cart_change"], choices=cart_choices(strings), value=change_now),
                gr.update(value=strings["tryout_cart_make"]))

    def test_mode_saved(on: bool, filled_with: bool | None, language_now: str) -> tuple:
        """The switch toggled by the buyer: test_mode written into the settings file and nothing else (write of _settings_tab, inside
        whose lock the file is read), but for the reader "parser", written in the same save when the test mode is turned off while
        Azure OpenAI or Foundry reads, which read in the test mode only; and the part as the saved settings give it: (the switch, what it is filled with, the line why,
        the controls, the cart's part, the dropdown, the note). Turned off while the list "In Exact invoeren" holds changes that only
        try-out documents asked, the note says how many, to be dropped and not entered in the real Exact. Nothing is written for a file that cannot be
        read, which keeps the switch as it was filled and says so by its line, for a file whose test mode is no longer the one the
        switch was filled with (another browser tab or the file itself changed it meanwhile), and for a switch whose fill the page no
        longer knows (the page was started again): those two are filled again from the file, and the switch's own note says so."""
        strings = STRINGS[language_now]
        settings, line = read(strings)
        if line is not None:
            kept = filled_with if isinstance(filled_with, bool) else settings.test_mode
            return kept, gr.update(), gr.update(), gr.update(), gr.update(), gr.update(), line
        if not isinstance(filled_with, bool):
            return settings.test_mode, settings.test_mode, *part(settings, strings)[:4], strings["tryout_switch_refilled"]

        services: list[str] = []                    # the service that read when the switch went off, which the parser replaces

        def build(held: Settings) -> dict:
            if held.test_mode != filled_with:
                raise _Refused(strings["tryout_switch_refilled"])
            if not on and held.reader in exploration.SERVICES:     # Azure OpenAI and Foundry read in the test mode only
                services.append(held.reader)
                return {"test_mode": False, "reader": "parser"}
            return {"test_mode": bool(on)}

        saved, note, _ = write(build, strings)
        if saved is None and note == strings["tryout_switch_refilled"]:
            settings = read(strings)[0]
            return settings.test_mode, settings.test_mode, *part(settings, strings)[:4], note
        if saved is None:
            return filled_with, filled_with, gr.update(), gr.update(), gr.update(), gr.update(), note
        made_up = 0 if saved.test_mode else _open_from_tryouts(saved.cases_root)
        note = (strings["tryout_saved"] if not made_up else strings["tryout_saved_open_one"] if made_up == 1
                else strings["tryout_saved_open"].format(n=made_up))
        if services and saved.reader == "parser":     # the sentence of the service first, then that of the try-out changes left
            note = strings["tryout_saved_reader"].format(service=strings[f"settings_reader:{services[0]}"]) + note.removeprefix(
                strings["tryout_saved"])
        return saved.test_mode, saved.test_mode, *part(saved, strings)[:4], note

    def tryout_relabel(language_now: str, change_now: str | None) -> tuple:
        """The page's language switched: the part in that language, the change chosen kept, and the note emptied, but for the note
        that the store knows no PO while the part is offered, which is given in that language (ruling Y13)."""
        strings = STRINGS[language_now]
        settings = read(strings)[0]
        offered = offers_tryouts(settings)
        none_known = offered and not known_pos(store_of(settings), limit=1)
        return (f"### {strings['tryout_title']}", strings["tryout_intro"],
                gr.update(label=strings["tryout_switch"], info=strings["tryout_switch_help"]),
                "" if offered else strings["tryout_not_offered"], gr.update(label=strings["tryout_po"]),
                gr.update(label=strings["tryout_change"], choices=change_choices(strings), value=change_now),
                gr.update(value=strings["tryout_make"]), gr.update(value=strings["tryout_give"]), strings["tryout_none_known"] if none_known else "")

    title = gr.Markdown(f"### {first['tryout_title']}", elem_classes=["ia-exact-title"])
    intro = gr.Markdown(first["tryout_intro"])
    if switch_place is None:
        switch = gr.Checkbox(value=False, label=first["tryout_switch"], info=first["tryout_switch_help"])     # it says what switching off lifts
    else:                                        # made in its own place; the place keeps its parent, which entering it again sets
        place_parent = switch_place.parent
        with switch_place:
            switch = gr.Checkbox(value=False, label=first["tryout_switch"], info=first["tryout_switch_help"])
        switch_place.parent = place_parent
    why = gr.Markdown("", elem_id="tryout-why")
    with gr.Column(visible=False, elem_id="tryout-controls") as controls:
        po_choice = gr.Dropdown(choices=[], value=None, label=first["tryout_po"])
        change = gr.Radio(choices=change_choices(first), value="none", label=first["tryout_change"])
        with gr.Row():
            make = gr.Button(first["tryout_make"])
            give = gr.Button(first["tryout_give"], variant="primary")
    # the answer of the two buttons right under them, in view (finding T1 of 16 November); outside the column, which is hidden while
    # the test mode is off, as the note also says what a toggle of the switch did; the cart's part after it, shown with the column
    note = gr.Markdown("", elem_id="tryout-note", elem_classes=["answer"])
    with gr.Column(visible=False, elem_id="tryout-cart") as cart_part:
        download = gr.File(value=None, visible=False, interactive=False, show_label=False, elem_id="tryout-download")
        cart_change = gr.Radio(choices=cart_choices(first), value="none", label=first["tryout_cart_change"], elem_id="tryout-cart-change")
        cart_make = gr.Button(first["tryout_cart_make"])
    filled = gr.State(None)                          # the test mode as the file held it when the switch was filled

    shown = [switch, filled, why, controls, cart_part, po_choice]
    gr.on(triggers=[app.load, settings_tab.select], fn=tryout_opened, inputs=language, outputs=[*shown, download, note])
    refresh.click(tryout_refreshed, inputs=[language, po_choice], outputs=[*shown, download, note])
    make.click(tryout_made, inputs=[po_choice, change, language], outputs=[po_choice, download, note])
    give.click(tryout_given, inputs=[po_choice, change, language], outputs=[po_choice, download, note])
    gr.on(triggers=[po_choice.input, change.input], fn=tryout_chosen, inputs=None, outputs=download)      # the buyer's choice, not a fill
    toggled = switch.input(test_mode_saved, inputs=[switch, filled, language], outputs=[*shown, note])      # the buyer's toggle, not a fill
    if reader is not None:                       # the choice of the reader and its line follow a save that put the parser back
        toggled.then(reader.refreshed, inputs=language, outputs=[reader.choice, reader.line, reader.note], show_progress="hidden")
    language.change(tryout_relabel, inputs=[language, change], outputs=[title, intro, switch, why, po_choice, change, make, give, note],
                    queue=False)
    cart_make.click(tryout_cart_made, inputs=[po_choice, cart_change, language], outputs=[po_choice, note])
    language.change(tryout_cart_relabel, inputs=[language, cart_change], outputs=[cart_change, cart_make], queue=False)
    return toggled, note


def _open_from_tryouts(cases_root: Path) -> int:
    """How many changes of try-out documents (Change.tryout of aid/execution/by_hand.py) are still open on the list "In Exact
    invoeren"; 0 while the list cannot be read."""
    try:
        found, _ = changes(Path(cases_root) / FOLDER)
        return sum(1 for change in found if change.state == "open" and change.tryout)
    except Exception:                                # a file of the list held by another program, or any other error: no count
        return 0


def _ai_section(gr, app, language, tab: _Tab, tenant, client, mailbox, account_shown,
                begin: Callable[..., tuple[MicrosoftAccount | None, str | None]],
                read: Callable[[dict[str, str]], tuple[Settings, str | None]], write: Callable, opened, clock: Callable[[], datetime]):
    """The AI section of the settings tab and its events, step 5 of its part "Postvak en AI" (see the module docstring): the line of
    what reads the documents now, the choice of the reader with its answer line, then Copilot with its two buttons and their answer
    line. tenant, client and mailbox are the fields of the tab, account_shown the line that names the signed-in account, begin gives
    the account for an action or the note that says why there is none, and read and write are those of _settings_tab: the settings in
    the file (or those in use, with the line of a file that cannot be read), and a save into it. opened is the select of the part's
    section, and clock gives the time of the page's Deps in the local time of this PC. Its buttons and its choice take the account as
    a step other than the sign-in (begin's `elsewhere`). Returns a _Reader: the answer line of the choice, which the language switch
    of _settings_tab empties, and the choice with its line and reader_refreshed, which the switch of the test mode refreshes."""
    first = STRINGS["nl"]

    def ai_opened(language_now: str) -> str:
        """The tab opened: the reader of the settings file."""
        return read(STRINGS[language_now])[0].reader

    def sign_in_copilot(tenant_now: str, client_now: str, mailbox_now: str, language_now: str):
        """Sign in in the browser of this PC for the mailbox and for Copilot together, saying first that the page waits for it: (the
        account, a note)."""
        strings = STRINGS[language_now]
        account, refused = begin(tenant_now, client_now, strings, elsewhere=True)
        if refused:
            yield gr.update(), refused
            return
        yield gr.update(), strings["settings_waiting"]
        try:
            account.sign_in_browser(mail_scopes((mailbox_now or "").strip() or None) + COPILOT_SCOPES)
        except SignInFailed as error:
            yield _account_text(account, strings), strings["settings_sign_in_failed"].format(code=error)
            return
        except BrowserInteractionTimeoutError:       # nobody signed in within BROWSER_SECONDS, or no window opened
            yield gr.update(), strings["settings_browser_timeout"]
            return
        except Exception as error:
            yield gr.update(), strings["settings_failed"].format(code=type(error).__name__)
            return
        yield _account_text(account, strings), strings["settings_ai_signed_in"]

    def test_copilot(tenant_now: str, client_now: str, language_now: str) -> str:
        """Test the connection with one message and show the start of the answer or a sentence for the kind of failure."""
        strings = STRINGS[language_now]
        if stand_in.active():
            settings, line = read(strings)
            if line is not None:
                return line
            try:
                answer = stand_in.stand_in_for(settings, test_text=COPILOT_TEST).ask(COPILOT_TEST).text
            except Exception as error:
                return _service_test_failure(error, strings, demonstration=True)
            return strings["settings_ai_answer"].format(answer=" ".join(answer.split())[:20])
        account, refused = begin(tenant_now, client_now, strings, elsewhere=True)
        if refused:
            return refused
        try:
            answer = CopilotClient(account, session=tab.session).ask(COPILOT_TEST).text
        except Exception as error:
            return _service_test_failure(error, strings)
        return strings["settings_ai_answer"].format(answer=" ".join(answer.split())[:20])

    def copilot_refusal(settings: Settings, strings: dict[str, str]) -> str | None:
        """None once Copilot answered the one test message of "Copilot testen" (COPILOT_TEST, nothing of a document), sent with the
        tenant and the client of the settings; else why it did not: the cause by a status code and its hint (_copilot_cause), never
        Copilot's own words, with the reader of the settings, which reads on, or why no account could be made. While the stand-in for Copilot is on, the stand-in is asked instead,
        and its refusal (outside the test mode, without the key or the library, or, for an exploration reader, without its variables)
        is said in its own words, which name no document."""
        if stand_in.active():
            try:
                stand_in.stand_in_for(settings, test_text=COPILOT_TEST).ask(COPILOT_TEST)
            except (ValueError, ReaderError) as error:
                return strings["settings_ai_failed"].format(error=error)
            except Exception as error:
                return strings["settings_failed"].format(code=type(error).__name__)
            return None
        account, refused = begin(settings.ms_tenant_id, settings.ms_client_id, strings, elsewhere=True)
        if refused:
            return refused
        try:
            CopilotClient(account, session=tab.session).ask(COPILOT_TEST)
        except Exception as error:
            cause, code = _copilot_cause(error)
            kept = (strings["settings_ai_kept:parser"] if settings.reader == "parser"     # the reader that reads on (the review's page-6)
                    else strings["settings_ai_kept"].format(reader=strings[f"settings_reader:{settings.reader}"]))
            return strings["settings_ai_switch_refused"].format(cause=_cause_text(cause, code, strings), kept=kept,
                                                                hint=_copilot_hint(cause, code, strings))
        return None

    def save_reader(reader_now: str, language_now: str) -> tuple:
        """Write the reader chosen into the settings file: (the reader the file then holds, a note). Copilot only once the tenant and
        the client are saved, and only once it answered the test message, sent with the saved tenant and client (copilot_refusal),
        so that a Copilot this account cannot use is never chosen (finding 6 of the owner's test): a refusal writes nothing and
        keeps the reader the file holds. This is the one choice of the page that sends something to Microsoft, at the buyer's own
        press. Azure OpenAI or Foundry, for made-up documents only, likewise only once the service answered the same test message
        through settings_client as the runner calls it, of the saved settings and the key in the secrets store, but without the
        unseen cases, as the test sends no document (service_refusal), and
        only while the file, read again inside the lock of the write, still has the test mode on (the review's guard-miss-1): the
        test mode switched off while the test was out refuses the choice with the tab's own sentence and writes nothing. Nothing is
        written into a file that cannot be read: the note is then the line that says so."""
        strings = STRINGS[language_now]
        before, line = read(strings)
        if line is not None:
            return before.reader, line
        if reader_now == "llm":
            if not (before.ms_tenant_id and before.ms_client_id) and not stand_in.active():     # the stand-in needs no ids
                return before.reader, strings["settings_ai_ids_needed"]
            if (refused := copilot_refusal(before, strings)) is not None:
                return before.reader, refused
        elif reader_now in exploration.SERVICES and (refused := service_refusal(reader_now, before, strings)) is not None:
            return before.reader, refused

        def chosen(held: Settings) -> Mapping[str, object]:
            """The reader, checked again inside the lock: the test mode may have been switched off while the test was out."""
            if reader_now in exploration.SERVICES and not held.test_mode:
                raise _Refused(_why(reader_now, "test_mode", strings, switch=strings["tryout_switch"]))
            return {"reader": reader_now}
        saved, refused, _ = write(chosen, strings)
        if saved is None:
            return before.reader, refused
        if saved.reader in exploration.SERVICES:
            return saved.reader, strings["settings_ai_service_switched"].format(service=strings[f"settings_reader:{saved.reader}"])
        return saved.reader, strings["settings_ai_switched" if saved.reader == "llm" else "settings_buyer_saved"]

    def service_refusal(value: str, settings: Settings, strings: dict[str, str]) -> str | None:
        """None once the service of `value` ("azure_openai" or "foundry") answered the one test message of "Copilot testen"
        (COPILOT_TEST, nothing of a document), sent through settings_client of aid/readers/exploration.py as the runner calls it, of
        the settings and of the key in the secrets store of this PC, behind its guard but without the unseen cases, which only the
        runner's reader takes (unseen_cases); else why it did not, by the field of the tab, never by a value or the key
        (_service_text)."""
        try:
            exploration.settings_client(value, settings, _keys(made_only=True), test_text=COPILOT_TEST).ask(COPILOT_TEST)
        except Exception as error:
            return _service_text(value, settings, error, strings)
        return None

    def template_first_opened(language_now: str) -> bool:
        """The tab opened: the setting template_first of the settings file."""
        return read(STRINGS[language_now])[0].template_first

    def save_template_first(ticked: bool, language_now: str) -> tuple:
        """Write the tick box into the setting template_first: (the value the file then holds, a note). Nothing is written into a
        file that cannot be read: the note is then the line that says so, and the box shows what the settings in use hold."""
        strings = STRINGS[language_now]
        before, line = read(strings)
        if line is not None:
            return before.template_first, line
        saved, refused, _ = write(lambda held: {"template_first": bool(ticked)}, strings)
        if saved is None:
            return before.template_first, refused
        return saved.template_first, strings["settings_buyer_saved"]

    def reader_shown(language_now: str):
        """The line of what reads the documents now, by the settings file (_reader_text), read from the files of this PC by
        aid/review/status.py, also the problem of the cases that wait for the exploration service that reads; it asks Microsoft
        nothing. A file that cannot be read leaves the line as it is."""
        strings = STRINGS[language_now]
        settings = read(strings)[0]
        if settings.reader == "parser":
            return strings["reader_state:parser"]
        now = clock()
        try:
            state = aid_status.assistant(tab.file, settings.cases_root, settings, now)
            lines = aid_status.case_lines(settings.cases_root, now)
        except OSError:
            return gr.update()
        text = _reader_text(state, lines, now, strings)
        if settings.reader in exploration.SERVICES and not _key_known(settings.reader):     # the store emptied by hand (the gate's P7)
            text += "\n\n" + strings["reader_state:no_key"].format(
                service=strings[f"settings_reader:{settings.reader}"], field=strings["settings_ai_field:key"],
                save=strings[f"settings_ai_save:{settings.reader}"], parser=strings["settings_reader:parser"],
                choice=strings["settings_ai_reader"])
        return text

    def reader_refreshed(language_now: str) -> tuple:
        """(the reader of the settings file, the line of what reads now, the answer of the choice emptied), for the choice and its
        lines after a save elsewhere on the tab changed the reader: the switch of the test mode, which puts the parser in the place
        of a service (_tryout_section), so that no answer of an earlier choice stays under it (the review's code-3)."""
        return read(STRINGS[language_now])[0].reader, reader_shown(language_now), ""

    def ai_relabel(language_now: str, reader_now: str | None) -> tuple:
        """The language switch: the section's labels and lines in the language, the answer lines emptied, of each service's block
        its heading, its help, its fields, its key box and its two buttons, with the line of its key read again, and last the label
        and the help of the tick box of template_first."""
        strings = STRINGS[language_now]
        services = [shown for value in exploration.SERVICES for shown in (
            f"### {strings[f'settings_reader:{value}']}", strings["settings_ai_service_help"],
            *[gr.update(label=strings[FIELD_LABELS[field]]) for field in SERVICE_FIELDS[value]],
            gr.update(label=strings["settings_ai_field:key"]), _key_line(value, strings),
            gr.update(value=strings[f"settings_ai_save:{value}"]), gr.update(value=strings["settings_ai_key_remove"]), "")]
        return (f"### {strings['settings_ai']}", strings["settings_ai_needs"], gr.update(value=strings["settings_ai_sign_in"]),
                gr.update(value=strings["settings_ai_test"]),
                gr.update(label=strings["settings_ai_reader"], choices=_reader_choices(strings), value=reader_now), "", *services,
                gr.update(label=strings["settings_template_first"], info=strings["settings_template_first_help"]))

    def services_opened(language_now: str) -> tuple:
        """The page loaded: the fields of the blocks of the two services from the settings file, and the line of each key, which
        says only whether the secrets store of this PC holds it (_key_line). A key box is never filled."""
        strings = STRINGS[language_now]
        settings = read(strings)[0]
        return (*[getattr(settings, field) or "" for value in exploration.SERVICES for field in SERVICE_FIELDS[value]],
                *[_key_line(value, strings) for value in exploration.SERVICES])

    def service_save(value: str) -> Callable:
        """The named save of the block of the service of `value` (save_azure_openai, save_foundry)."""
        def saved(*given) -> tuple:
            """Save the block: (the key box emptied, the line of the key, a note), in this order, so that a runner never reads with
            fields or a key that did not answer (the review's keys-1):
            a. the form, with no network: an address in another form than the reader takes, both Foundry addresses, or a key with a
               space, a line end or a character that is no printable ASCII is refused by its field (_service_form); and a new
               address or resource with the key box empty while a key is stored asks for the key to be typed again, so that the
               stored key never goes to a new address by a save alone (the gate's K2, _new_address);
            b. while the settings file names this service as the reader, the one test message of "Copilot testen" goes out through
               settings_client as the runner calls it, of the new fields and of the key typed, or else the key stored, but without the
               unseen cases, as the test sends no document; the
               key typed is given to it beside the store and kept nowhere, and a refusal or a failure is said in the sentences of the
               choice (_service_text);
            c. the key typed goes into the secrets store of this PC, never into the settings file: a store the PC refuses is said with
               its folders;
            d. the fields are written through the tab's own save, an empty field only where the file holds one; when that write fails,
               the key is put back as it was (exploration.store_key gives what undoes it), and when that fails too, the note says
               that the store holds the key typed, in place of asking for it again;
            e. while the service reads and only the key changed, the settings file gets a new modification time, so that the runner
               builds its reader again, with the new key, at its next pass (_touched); when that time cannot be moved, the note says
               that the new key is used after the next start, or after choosing the parser and the service again.
            Each refusal keeps nothing and writes nothing, and says, when a key was typed, that it must be typed again, since the box
            is emptied whatever the save gives. While another reader reads, the save sends nothing, and the note says that the service
            is tested when it is chosen under "Documenten lezen met"; with the box empty the key that is stored stays."""
            *texts, key, language_now = given
            strings = STRINGS[language_now]
            values = {field: (text or "").strip() or None for field, text in zip(SERVICE_FIELDS[value], texts)}
            key = (key or "").strip()
            again = f" {strings['settings_ai_key_retype']}" if key else ""
            if (refused := _service_form(value, values, key, strings)) is not None:
                return "", gr.update(), refused
            settings, line = read(strings)
            if line is not None:
                return "", gr.update(), line + again
            if not key and _new_address(value, settings, values):
                try:
                    stored = exploration.key_stored(value, _keys(made_only=True))
                except Exception:                        # a store that cannot be read: the save of the key says why
                    stored = False
                if stored:                               # the stored key never goes to a new address by a save alone (K2)
                    return "", gr.update(), strings["settings_ai_key_new_address"].format(
                        service=strings[f"settings_reader:{value}"], field=strings["settings_ai_field:key"],
                        save=strings[f"settings_ai_save:{value}"])
            reading = settings.reader == value
            if reading:
                candidate = settings.model_copy(update=values)
                store = {exploration.KEYS[value]: key} if key else _keys(made_only=True)      # the key typed, or the one stored
                try:
                    exploration.settings_client(value, candidate, store, test_text=COPILOT_TEST).ask(COPILOT_TEST)
                except Exception as error:
                    return "", gr.update(), _service_text(value, candidate, error, strings) + again
            undo = None
            if key:
                try:
                    undo = exploration.store_key(value, _keys(), key)
                except StoreRefused as error:
                    return "", gr.update(), _why_text(_refusal_text(error, strings, "settings_key_refused"), strings) + again
                except Exception as error:               # the store's file cannot be read or written
                    return "", gr.update(), strings["settings_failed"].format(code=type(error).__name__) + again
            changed: list[bool] = []

            def build(held: Settings) -> dict:
                given_values = {field: text for field, text in values.items() if text is not None or getattr(held, field) is not None}
                changed.append(any(getattr(held, field) != text for field, text in given_values.items()))
                return given_values
            written, refused, _ = write(build, strings)
            if written is None:
                if undo is not None:
                    try:
                        undo()
                    except Exception:                    # the store holds the key typed: no "type it again" (the review's code-4)
                        return "", _key_line(value, strings), f"{refused} {strings['settings_ai_key_not_undone']}"
                return "", _key_line(value, strings), refused + again
            if reading and key and not any(changed) and not _touched(tab.file):
                # the key alone changed, and the runner, which notices a settings file that changed, could not be told so
                return "", _key_line(value, strings), strings["settings_ai_saved_tested_later"].format(
                    parser=strings["settings_reader:parser"], choice=strings["settings_ai_reader"])
            note = strings["settings_ai_saved_tested"] if reading else strings["settings_ai_saved_untested"].format(
                choice=strings["settings_ai_reader"])
            return "", _key_line(value, strings), note
        saved.__name__ = saved.__qualname__ = f"save_{value}"
        return saved

    def key_remove(value: str) -> Callable:
        """The removal of the key of the service of `value` (remove_azure_openai_key, remove_foundry_key)."""
        def removed(language_now: str) -> tuple:
            """Remove the key from the secrets store of this PC: (the line of the key, a note, the reader, the line of what reads
            now, the answer of the choice). The runner keeps the key it read until it builds its reader again, and a runner started
            without it is refused: so while the settings file names this service as the reader, the parser is written in its place
            first, which the runner takes at its next pass, and the key is removed only once that write succeeded, so that the
            file never names a service whose key is gone (the review's keys-miss-1); the note says so, and the answer of the choice
            under the reader, which may still say that the service was chosen, is emptied (the review's page-8). A write that is
            refused removes nothing, and the note says that plainly, with why. A removal that fails after the parser was written
            says first that the assistant reads without AI from its next pass and that the key is still stored (the review's
            p2-3). A store the PC refuses is said with its folders."""
            strings = STRINGS[language_now]
            try:
                if not exploration.key_stored(value, _keys(made_only=True)):
                    return strings["settings_ai_key:none"], strings["settings_ai_key:none"], gr.update(), gr.update(), gr.update()
            except StoreRefused as error:
                return gr.update(), _refusal_text(error, strings, "settings_key_refused"), gr.update(), gr.update(), gr.update()
            except Exception as error:                   # the store's file cannot be read
                return gr.update(), strings["settings_failed"].format(code=type(error).__name__), gr.update(), gr.update(), gr.update()
            switched: list[bool] = []                    # whether the write put the parser in this service's place

            def parser(held: Settings) -> Mapping[str, object]:
                if held.reader != value:                 # another reader meanwhile: nothing to write
                    return {}
                switched.append(True)
                return {"reader": "parser"}
            if read(strings)[0].reader == value:
                written, why, _ = write(parser, strings)
                if written is None:                      # nothing written: nothing removed either
                    return (gr.update(), strings["settings_ai_key_kept"].format(service=strings[f"settings_reader:{value}"], why=why),
                            gr.update(), gr.update(), gr.update())
            shown = ("parser", reader_shown(language_now), "") if switched else (gr.update(), gr.update(), gr.update())
            written = f"{strings['settings_ai_key_still_stored']} " if switched else ""     # the parser written, the key kept (p2-3)
            try:
                _keys().delete(exploration.KEYS[value])
            except StoreRefused as error:
                return (gr.update(), written + _refusal_text(error, strings, "settings_key_refused"), *shown)
            except Exception as error:                   # the store's file cannot be written
                return (gr.update(), written + strings["settings_failed"].format(code=type(error).__name__), *shown)
            return (_key_line(value, strings), strings["settings_ai_key_removed_reader" if switched else "settings_ai_key_removed"], *shown)
        removed.__name__ = removed.__qualname__ = f"remove_{value}_key"
        return removed

    reader_state = gr.Markdown("", elem_id="settings-reader-state")         # what reads the documents now
    reader = gr.Radio(choices=_reader_choices(first), value=None, label=first["settings_ai_reader"])
    reader_note = gr.Markdown("", elem_id="settings-reader-note", elem_classes=["answer"])       # the answer of the choice
    known_first = gr.Checkbox(value=False, label=first["settings_template_first"], info=first["settings_template_first_help"],
                              elem_id="settings-template-first", elem_classes=["ia-row", "ia-check-row"])     # template_first, a form row
    title = gr.Markdown(f"### {first['settings_ai']}")
    needs = gr.Markdown(first["settings_ai_needs"])
    with gr.Row():
        copilot_button = gr.Button(first["settings_ai_sign_in"])
        copilot_test_button = gr.Button(first["settings_ai_test"], elem_classes=["ia-mail-press-copilot-test"])   # pressed by its row too
    note = gr.Markdown("", elem_classes=["answer"])                           # the answer of the two buttons above
    blocks = [_service_block(gr, value, first) for value in exploration.SERVICES]      # Azure OpenAI, then Foundry

    app.load(ai_opened, inputs=language, outputs=reader)
    app.load(template_first_opened, inputs=language, outputs=known_first)
    known_first.input(save_template_first, inputs=[known_first, language], outputs=[known_first, reader_note], show_progress="hidden",
                      api_visibility="private")
    app.load(services_opened, inputs=language, outputs=[*(box for block in blocks for box in block.fields), *(block.line for block in blocks)])
    changes = []                                 # the events after which the redesign's rows and folds are read again
    for value, block in zip(exploration.SERVICES, blocks):
        # not in the page's API (the gate's K2): only the page's own buttons call them
        changes.append(block.save.click(service_save(value), inputs=[*block.fields, block.key, language], outputs=[block.key, block.line, block.answer],
                                        api_visibility="private"))
        changes.append(block.remove.click(key_remove(value), inputs=language, outputs=[block.line, block.answer, reader, reader_state, reader_note],
                                          api_visibility="private"))
    changes.append(copilot_button.click(sign_in_copilot, inputs=[tenant, client, mailbox, language], outputs=[account_shown, note]))
    copilot_test_button.click(test_copilot, inputs=[tenant, client, language], outputs=note)
    gr.on(triggers=[app.load, opened, language.change], fn=reader_shown, inputs=language, outputs=reader_state, show_progress="hidden")
    # a choice of the user, not the value the tab loads; its test of Copilot takes a few seconds, the line follows the choice
    changes.append(reader.input(save_reader, inputs=[reader, language], outputs=[reader, reader_note], show_progress="minimal",
                                api_visibility="private").then(
        reader_shown, inputs=language, outputs=reader_state, show_progress="hidden"))
    language.change(ai_relabel, inputs=[language, reader], outputs=[title, needs, copilot_button, copilot_test_button, reader, note, *(
        shown for block in blocks for shown in (block.heading, block.help, *block.fields, block.key, block.line, block.save, block.remove,
                                                 block.answer)), known_first])
    return _Reader(reader_note, reader, reader_state, reader_refreshed, tuple(changes))


class _Reader(NamedTuple):
    """What the AI section gives the rest of the settings tab (_ai_section)."""
    note: object                                 # the answer line of the choice, which the language switch empties
    choice: object                               # the radio "Documenten lezen met"
    line: object                                 # the line of what reads now
    refreshed: Callable[[str], tuple]            # (the reader of the file, the line, the answer emptied) for the choice, the
                                                 # line and the note, after a save elsewhere (reader_refreshed)
    changes: tuple = ()                          # the saves of the two services' blocks, the removals of their keys, the sign-in
                                                 # for Copilot and the choice of the reader with its line: the events after which
                                                 # the status rows and the steps' labels of the settings redesign are read again


class _ServiceBlock(NamedTuple):
    """The block of an exploration service in step 5 of "Postvak en AI" (_service_block)."""
    heading: object                              # "### Azure OpenAI (verzonnen documenten)"
    help: object                                 # one sentence: the made-up documents, the test mode, the key in the store
    fields: list                                 # its settings, SERVICE_FIELDS, in their order, in the rows of FIELD_ROWS
    key: object                                  # the key box, which never shows a key and is emptied by each save
    line: object                                 # whether a key is stored, never the key
    save: object                                 # its named save, "Azure OpenAI opslaan"
    remove: object                               # "Sleutel verwijderen"
    answer: object                               # the answer of the two buttons, right under them


def _service_block(gr, value: str, strings: dict[str, str]) -> _ServiceBlock:
    """The block of the service of `value` ("azure_openai" or "foundry"), made in place (see the module docstring)."""
    heading = gr.Markdown(f"### {strings[f'settings_reader:{value}']}")
    help_line = gr.Markdown(strings["settings_ai_service_help"])
    fields = []
    for group in FIELD_ROWS[value]:
        with gr.Row():
            fields += [gr.Textbox(label=strings[FIELD_LABELS[field]], placeholder=exploration.EXAMPLES.get(field), elem_id=f"settings-{field}")
                       for field in group]
    # a box for a key that the browser does not correct or capitalise (the review's keys-5): the page library applies spellcheck,
    # autocorrect and autocapitalize of html_attributes, but renders a password box with an empty autocomplete and does not apply
    # the one given here, so the page's load script sets autocomplete "new-password" on it (PAGE_JS of aid/review/look.py, code-1)
    key = gr.Textbox(label=strings["settings_ai_field:key"], value="", type="password", elem_id=f"settings-{value}-key",
                     html_attributes=gr.InputHTMLAttributes(autocomplete="new-password", spellcheck=False, autocorrect="off",
                                                            autocapitalize="off"))
    line = gr.Markdown("", elem_id=f"settings-{value}-key-line")
    with gr.Row():
        save = gr.Button(strings[f"settings_ai_save:{value}"])
        # its name for a screen reader names the service (PAGE_JS of aid/review/look.py, the gate's P5)
        remove = gr.Button(strings["settings_ai_key_remove"], elem_id=f"settings-{value}-remove")
    answer = gr.Markdown("", elem_id=f"settings-{value}-note", elem_classes=["answer"])
    return _ServiceBlock(heading, help_line, fields, key, line, save, remove, answer)


def _assistant_section(gr, app, language, tab: _Tab, read: Callable[[dict[str, str]], tuple[Settings, str | None]], write: Callable,
                       clock: Callable[[], datetime], ticker=None) -> tuple:
    """The section "Stand van de assistent" of the settings tab and its events, its last (see the module docstring): the lines of the
    assistant's state (_assistant_lines), "Stand van de assistent vernieuwen", the last status.LOG_LINES lines of runner.log, the
    newest first, in a box that cannot be edited, and the line that says whom they are for. They are read from the files of this PC
    by aid/review/status.py when the section is selected, at a press of its button and after the strip's button of the tab
    "Beoordelen" (assistant_shown), never from Microsoft. tab is what the settings tab is built with (its settings file), read gives
    the settings in the file (or those in use), and clock the time of the page's Deps in the local time of this PC; ticker is the
    page's gr.Timer, at whose tick the status rows of the redesign are read again (assistant_status_followed), as the rail is. Returns (the
    section, its four blocks, the function that gives its lines and its log in a language), for the language switch of
    _settings_tab, and the function that reads the section again once an event of another tab has run (read_after), for build_app."""
    first = STRINGS["nl"]

    def texts(language_now: str) -> tuple[str, str]:
        """The lines of the assistant's state and the last lines of runner.log, in the language; raises OSError for a file that
        cannot be read."""
        strings = STRINGS[language_now]
        settings, now = read(strings)[0], clock()
        state = aid_status.assistant(tab.file, settings.cases_root, settings, now)
        lines = aid_status.case_lines(settings.cases_root, now)
        log = aid_status.log_tail(settings.cases_root)
        return (_assistant_lines(settings, state, lines, aid_status.problems(state, lines), now, strings),
                "\n".join(log) if log else strings["assistant_log_none"])

    def assistant_shown(language_now: str) -> tuple:
        """The section selected, or its button pressed: (the lines, the log, its help line) as the files of this PC hold them now. A
        file that cannot be read leaves the section as it is."""
        try:
            lines, log = texts(language_now)
        except OSError:
            return gr.update(), gr.update(), gr.update()
        return lines, log, STRINGS[language_now]["assistant_log_help"]

    def assistant_refreshed(language_now: str) -> str:
        """The refresh button pressed: a visible answer naming the time of the refresh."""
        return STRINGS[language_now]["assistant_refreshed"].format(time=clock().strftime("%H:%M"))

    def assistant_status_shown(language_now: str):
        """The status rows of the section (assistant_status_html), in the language, read from the files of this PC as today's lines
        are read: when the section is selected, at a press of its button, after the strip's button of "Beoordelen" and at the
        language switch. A file that cannot be read leaves the rows as they are."""
        strings = STRINGS[language_now]
        try:
            settings, now = read(strings)[0], clock()
            state = aid_status.assistant(tab.file, settings.cases_root, settings, now)
            lines_now = aid_status.case_lines(settings.cases_root, now)
        except (OSError, ValueError):
            return gr.update()
        return assistant_status_html(settings, state, lines_now, now, strings)

    def assistant_status_followed(language_now: str, rows_now: str | None):
        """The page's timer: the status rows read again (assistant_status_shown), so that they never stay behind the rail's word
        under the section, which follows the same timer. They are given only when they differ from what the page shows, else an
        update that changes nothing; a file that cannot be read leaves them as they are."""
        rows = assistant_status_shown(language_now)
        return gr.update() if isinstance(rows, dict) or rows == rows_now else rows

    def snapshot(language_now: str) -> tuple:
        """What the block "Klaar voor gebruik?" is made of, read from the files of this PC: the settings, the state of the assistant, its
        case lines, its problems and the time of the page's clock; raises OSError for a file that cannot be read."""
        settings, now = read(STRINGS[language_now])[0], clock()
        state = aid_status.assistant(tab.file, settings.cases_root, settings, now)
        lines = aid_status.case_lines(settings.cases_root, now)
        return settings, state, lines, aid_status.problems(state, lines), now

    with gr.Tab(first["settings_section:assistant"], id="assistent") as section:
        setup_pages.build_top(gr, app, language, section, ticker, snapshot)
        # the settings redesign (Task 7): the state as status rows under a lead; today's lines stay, hidden, as what today's
        # handlers write
        status = gr.HTML(f'<p class="ia-state-lead">{escape(first["assistant_lead"])}</p>', elem_id="assistant-status",
                         apply_default_css=False, container=False, padding=False)
        lines = gr.Markdown("", elem_id="assistant-lines", elem_classes=["ia-hidden-carrier"])
        with gr.Row(elem_id="assistant-refresh-row", elem_classes=["ia-state-refresh"]):
            refresh = gr.Button(first["assistant_refresh"], variant="primary", elem_id="assistant-refresh")
            # in the tone of information: the answer tells that the button was pressed and when, not that every file could be read
            refresh_note = gr.Markdown("", elem_id="assistant-note", elem_classes=["answer", "ia-answer", "tone-info"])
        with gr.Column(elem_id="assistant-log-box", elem_classes=["ia-state-log"]):
            # a box, not a Markdown: the runner's lines are shown as they stand, an underscore of a case id included
            log = gr.Textbox(label=first["assistant_log"], elem_id="assistant-log", interactive=False, lines=15, max_lines=15)
            help_line = gr.Markdown(first["assistant_log_help"], elem_id="assistant-log-help")
        help_saves = setup_pages.build_foot(gr, app, language, section, read, write, tab.file)
    gr.on(triggers=[section.select, refresh.click], fn=assistant_shown, inputs=language, outputs=[lines, log, help_line],
          show_progress="hidden")
    refresh.click(assistant_refreshed, inputs=language, outputs=refresh_note, show_progress="hidden", queue=False)
    section.select(lambda: "", outputs=refresh_note, show_progress="hidden", queue=False)
    gr.on(triggers=[section.select, refresh.click], fn=assistant_status_shown, inputs=language, outputs=status, show_progress="hidden")
    language.change(assistant_status_shown, inputs=language, outputs=status, show_progress="hidden", queue=False)
    if ticker is not None:
        ticker.tick(assistant_status_followed, inputs=[language, status], outputs=status, show_progress="hidden", queue=False)

    def read_after(event) -> None:
        """assistant_shown chained after `event`, an event of another tab that opens the section (the strip's button), so that the
        section shows the state at that moment, also when it was open already and its select does not fire again; and the status
        rows after it (assistant_status_shown), so that the event keeps its one follower."""
        event.then(assistant_shown, inputs=language, outputs=[lines, log, help_line], show_progress="hidden").then(
            assistant_status_shown, inputs=language, outputs=status, show_progress="hidden")

    for helper_saved in help_saves:                  # the line under the log names who helps: it follows a helper that was just saved
        read_after(helper_saved)
    return section, [lines, refresh, refresh_note, log, help_line], texts, read_after, help_saves


def assistant_status_html(settings: Settings, state: aid_status.Assistant, lines: list[aid_status.CaseLine], now: datetime,
                          strings: dict[str, str]) -> str:
    """The section "Stand van de assistent" in the settings redesign (Task 7) as HTML: its lead, then the facts of today's lines
    (_assistant_lines) as status rows (status_row of aid/review/rows.py), in the language of `strings`, every text escaped:
    - "Laatste ronde": "Loopt" with the time of the runner's last pass; "Staat stil" or "Nog geen ronde" as a problem, with today's
      sentence of what to do;
    - "De starter": "Draait" with since when and how often it started the assistant; "Draait niet" as information (the assistant may
      have been started by hand); "Gestopt na fouten" as a problem, with today's sentence, when it gave the runner up;
    - "STOP-bestand", only while one stands next to the settings file: "Aanwezig", a problem, with today's sentence;
    - "Postvak": the state of the work mailbox in the word and the tone of the rail (rail_facts, rail_marks of aid/review/rail.py) with
      today's sentence of the mailbox (_trigger_text in DAY_FORM), after today's sentence of a lapse while the sign-in has lapsed;
    - "Documenten lezen": what reads the documents, done; a problem with today's line (_reader_text) while status.problems holds a
      problem of reading (copilot_down, copilot_refused, service_wait); information with that line while it tells something else,
      such as cases that failed for Copilot in the last days while the runner counts no refusal now;
    - "Wachten op Copilot" (or on the exploration service that reads), only while purchase orders wait for it: how many, and which,
      oldest first, each once;
    - "Beveiligde opslag", only while the PC refuses the store of the sign-in: "Geweigerd", a problem, with today's sentence.
    So every problem that today's lines set in bold (status.problems) is a row in the tone of a problem, never told by colour alone."""
    from aid.review.look import SERVICE_NAMES
    from aid.review.rail import mark_word
    from aid.review.rows import status_row
    rows = []
    if state.last_pass is None:
        rows.append(status_row(strings["assistant_row:pass"], "problem", strings["assistant_word:no_pass"], strings["assistant_pass_none"]))
    elif state.late:
        rows.append(status_row(strings["assistant_row:pass"], "problem", strings["rail_state:stopped"],
                               strings["assistant_pass_old"].format(time=_day_time(state.last_pass))))
    else:
        rows.append(status_row(strings["assistant_row:pass"], "done", strings["rail_state:running"], _day_time(state.last_pass)))
    launcher = state.launcher
    if launcher.running:
        key = "assistant_detail:launcher_one" if launcher.starts == 1 else "assistant_detail:launcher_many"
        detail = strings[key].format(since=_day_time(launcher.since) if launcher.since else "?", n=launcher.starts)
        rows.append(status_row(strings["assistant_row:launcher"], "problem", strings["assistant_word:given_up"],
                               f"{detail}. {strings['assistant_given_up']}") if launcher.given_up
                    else status_row(strings["assistant_row:launcher"], "done", strings["assistant_word:launcher_on"], detail))
    else:
        rows.append(status_row(strings["assistant_row:launcher"], "info", strings["assistant_word:launcher_off"],
                               strings["assistant_detail:launcher_off"]))
    if state.stopped:
        rows.append(status_row(strings["assistant_row:stop"], "problem", strings["assistant_word:stop"], strings["assistant_stop"]))
    mark = rail_marks(mailbox=rail_facts(settings, state)["mailbox"], exact_set=0, exact_total=1, assistant="unknown")["koppelingen"]
    trigger = _trigger_text(settings, strings, DAY_FORM)
    lapse = (strings["assistant_lapsed"].format(since=_day_time(state.mailbox.lapsed)) if state.mailbox.lapsed is not None
             and state.mailbox.state != "off" else "")
    rows.append(status_row(strings["mailbox_row:mailbox"], mark.tone, mark_word(mark, strings), " ".join(filter(None, (lapse, trigger)))))
    text = _reader_text(state, lines, now, strings)
    plain = text == strings[f"reader_state:{state.reader}"]
    reading = {"copilot_down", "copilot_refused", "service_wait"} & {problem.kind for problem in aid_status.problems(state, lines)}
    tone = "problem" if reading else "done" if plain else "info"
    rows.append(status_row(strings["mailbox_row:read"], tone, strings[f"mailbox_read:{state.reader}"],
                           "" if plain and not reading else text))
    waiting = sorted((line for line in lines if line.state == "copilot_wait"), key=lambda line: (line.opened_at, line.case_id))
    if waiting:
        orders = list(dict.fromkeys(line.po_number or strings["unknown_po"] for line in waiting))
        service = aid_status.waits_for(state.reader, strings)
        name = SERVICE_NAMES.get(state.reader, service) if service is not None else "Copilot"
        word = (strings["assistant_word:orders_one"] if len(orders) == 1 else strings["assistant_word:orders_many"].format(n=len(orders)))
        rows.append(status_row(strings["assistant_row:waiting"].format(service=name), "waiting", word,
                               strings["assistant_detail:orders"].format(orders=", ".join(orders))))
    if state.store_refused:
        rows.append(status_row(strings["assistant_row:store"], "problem", strings["assistant_word:store"], strings["assistant_store"]))
    language = "nl" if strings is STRINGS["nl"] else "en"
    if state.mailbox.error is not None and state.mailbox.state != "off":            # the mailbox that cannot be read (aid/review/attention.py)
        found = state.mailbox.error
        rows.append(status_row(strings["mailbox_row:mailbox"], "problem", strings["assistant_word:mailbox_error"],
                               strings["assistant_mailbox_error"].format(since=_day_time(found.since), reason=strings[f"mailbox_cause:{found.cause}"])))
    if state.mailbox.orders is not None and state.mailbox.state != "off":
        found = state.mailbox.orders
        rows.append(status_row(strings["mailbox_row:orders"], "problem", strings["assistant_word:mailbox_error"],
                               strings["orders_error_note"].format(folder=state.mailbox.folder, since=_day_time(found.since),
                                                                   reason=strings[f"mailbox_cause:{found.cause}"])))
    if state.disk is not None and attention.disk_low(*state.disk):
        rows.append(status_row(strings["assistant_row:disk"], "problem", strings["assistant_word:disk_low"],
                               strings["assistant_disk_low"].format(gb=attention.gigabytes(state.disk[0] // 10 ** 6, language))))
    if state.slip is not None:                                                      # the settings file with a slip
        place = setup_pages.slip_words(state.slip, strings)
        rows.append(status_row(strings["assistant_row:settings_file"], "problem", strings["assistant_word:slip"],
                               " ".join(filter(None, (strings["problem:settings_unreadable"] + ".", place)))))
    limit_set = settings.authorization_limit is not None                            # its state only, never its amount
    rows.append(status_row(strings["assistant_row:limit"], "done" if limit_set else "attention",
                           strings["assistant_word:limit_set" if limit_set else "assistant_word:limit_unset"], ready.limit_text(settings, strings)))
    if settings.digest == "daily":                                                  # a missing digest means that the assistant stands still
        rows.append(status_row(strings["assistant_row:digest"], "info", settings.digest_time,
                               strings["assistant_digest_note"].format(time=settings.digest_time)))
    return f'<p class="ia-state-lead">{escape(strings["assistant_lead"])}</p><div class="ia-status-rows">{"".join(rows)}</div>'


def _account(tenant: str, client: str) -> MicrosoftAccount:
    """The Microsoft account of the tenant and the client, with the token cache of the store in default_secrets_dir(), which the
    runner reads too."""
    return MicrosoftAccount(tenant, client, SecretStore(default_secrets_dir()))


def _sending_account(tab: _Tab, settings: Settings, accounts: dict[tuple[str, str], MicrosoftAccount]) -> MicrosoftAccount:
    """The Microsoft account that a close sends through: the page's account of the settings' tenant and client, the one the settings
    tab signs in with, made once (accounts). When it cannot be made (its store is refused), the account as the runner makes it,
    whose store is made, and refused, at its first use: the mailer then takes it as the runner's does, as a store refused (of the
    kind "store"), the message is not sent (aid/messaging/microsoft_mailer.py), and the close says so (not_sent:store)."""
    key = (settings.ms_tenant_id, settings.ms_client_id)
    if key not in accounts:
        try:
            accounts[key] = tab.account_factory(*key)
        except Exception:
            return MicrosoftAccount(*key, LazySecretStore(default_secrets_dir()))
    return accounts[key]


def _refusal_text(error: Exception, strings: dict[str, str], key: str = "settings_store_refused") -> str:
    """Why no account can be made, for the line under a button (finding 2 of the owner's test): a store of the sign-in that lies
    inside a git work tree by its folder and the folder that holds .git, and one made by another Windows user or in another kind of
    session by its folder, each shown as it is (_literal) and with what to do; any other failure by the fixed line, which names
    nothing of the error. The folders are shown on the settings tab of this PC only, which a public link does not offer. With
    `key` "settings_key_refused", the same of the same store as the keeper of the keys of the two exploration services."""
    if isinstance(error, StoreRefused) and error.directory is not None:
        if error.work_tree is not None:
            return strings[f"{key}_git"].format(store=_literal(str(error.directory)), work_tree=_literal(str(error.work_tree)))
        if error.recorded is not None:
            return strings[f"{key}_kind"].format(store=_literal(str(error.directory)))
    return strings[key]


def _keys(made_only: bool = False):
    """The secrets store of this PC that keeps the keys of the two exploration services (exploration.KEYS): the store of the
    Microsoft sign-in in default_secrets_dir(), from which the runner reads them too, made at its first use, so that a store the PC
    refuses is said where it is used (_refusal_text) and nothing is made before. With made_only, a look at it that makes no folder
    and no file (KeyLook of aid/connections/secrets.py, through which the runner reads a key too), so that the page loading, the
    language switch, a removal and a choice make no store: the store is made by a save of a key alone (the review's page-miss-1)."""
    return KeyLook(default_secrets_dir()) if made_only else LazySecretStore(default_secrets_dir())


def _key_line(value: str, strings: dict[str, str]) -> str:
    """Whether the secrets store of this PC holds the key of the service of `value`, in words, never the key, without making the
    store (KeyLook): a store the PC refuses by its folders (_refusal_text), no key while the store holds no file of secrets, a key
    in a store of plain files, which is not encrypted, in words that say so, and a file that cannot be read by the class of its
    error."""
    try:
        look = _keys(made_only=True)
        stored = exploration.key_stored(value, look)      # a bool: the page never holds a key
    except StoreRefused as error:
        return _refusal_text(error, strings, "settings_key_refused")
    except Exception as error:
        return strings["settings_failed"].format(code=type(error).__name__)
    if stored and getattr(look, "plain", lambda: False)():         # no DPAPI and no keyring: said in plain words (the gate's K4)
        return strings["settings_ai_key:stored_plain"]
    return strings["settings_ai_key:stored" if stored else "settings_ai_key:none"]


def _key_known(value: str) -> bool:
    """Whether the secrets store of this PC holds the key of the service of `value`, without making the store; a store that cannot
    be read counts as holding it, since the line of the key then says why (_key_line)."""
    try:
        return bool(exploration.key_stored(value, _keys(made_only=True)))
    except Exception:
        return True


def _service_form(value: str, values: Mapping[str, str | None], key: str, strings: dict[str, str]) -> str | None:
    """Why the fields and the key typed of a service's block cannot be saved as they are, before anything is sent, kept or written:
    an address in another form than the reader needs (aid/readers/exploration.py: on Microsoft's own host of the service, without a
    user name or a password), both Foundry addresses, a name of Foundry's resource that is no bare name (the gate's K1), such as an
    address that belongs in the field of the full address (the review's page-4), or a key with
    a space, a line end or a character that is no printable ASCII (the review's keys-6); None when they can. A field left empty is
    no refusal here: the choice of the service names it. A refusal of a field says that the key typed, if any, must be typed
    again."""
    again = f" {strings['settings_ai_key_retype']}" if key else ""
    for field, valid in (("azure_openai_endpoint", exploration.endpoint_address),
                         ("foundry_base_url", lambda address: exploration.service_address(address, exploration.BASE_URL_HOSTS))):
        if values.get(field) and not valid(values[field]):
            return _why(value, _form_kind(field), strings, field=strings[FIELD_LABELS[field]], example=exploration.EXAMPLES[field]) + again
    if values.get("foundry_resource") and values.get("foundry_base_url"):
        return _why(value, "both", strings, field=strings[FIELD_LABELS["foundry_resource"]],
                    other=strings[FIELD_LABELS["foundry_base_url"]]) + again
    if values.get("foundry_resource") and not exploration.resource_name(values["foundry_resource"]):
        return _why(value, "resource_form", strings, field=strings[FIELD_LABELS["foundry_resource"]],
                    other=strings[FIELD_LABELS["foundry_base_url"]]) + again
    if key and not (key.isascii() and key.isprintable() and not any(sign.isspace() for sign in key)):
        return _why(value, "key_form", strings, field=strings["settings_ai_field:key"])
    return None


def _new_address(value: str, settings: Settings, values: Mapping[str, str | None]) -> bool:
    """Whether the save of the block of `value` gives an address or a resource of the service (the endpoint of Azure OpenAI, the
    resource or the full address of Foundry) that the settings file does not hold."""
    places = ("azure_openai_endpoint",) if value == "azure_openai" else exploration.PLACE_SETTINGS
    return any(values.get(name) is not None and values[name] != getattr(settings, name) for name in places)


def _form_kind(setting: str) -> str:
    """The sentence of an address in another form than its setting needs: the endpoint of Azure OpenAI, the address of the resource
    only, without a path or a query ("endpoint_form", the review's page-7); any other address, an https address ("form")."""
    return "endpoint_form" if setting == "azure_openai_endpoint" else "form"


def _touched(path: Path) -> bool:
    """Give the settings file a new modification time, at least two seconds after the one it had, so that a runner that reads it
    again when that time changes builds its reader again (a key changed in the store alone, the review's keys-1); its content is
    left as it is. Whether the time moved: a file that cannot be touched is left as it is too, and the runner then takes the new
    key only at its next start (the review's code-miss-1)."""
    try:
        before = path.stat().st_mtime_ns
        after = max(time.time_ns(), before + 2_000_000_000)
        os.utime(path, ns=(after, after))
    except OSError:
        return False
    return True


def _why(value: str, kind: str, strings: dict[str, str], **more) -> str:
    """A refusal of the service of `value`, "Niet opgeslagen: " with the sentence of its kind ("service_why:<kind>"), which names the
    service and the block's save and takes the field labels and the rest from `more`."""
    return _why_text(strings[f"service_why:{kind}"].format(service=strings[f"settings_reader:{value}"],
                                                            save=strings[f"settings_ai_save:{value}"], **more), strings)


def _why_text(why: str, strings: dict[str, str]) -> str:
    return strings["settings_service_refused"].format(why=why)


def _service_label(name: str, strings: dict[str, str]) -> str:
    """A setting that a refusal of settings_client names, by its label on the tab: a key by the label of the key's field."""
    return strings["settings_ai_field:key"] if name in exploration.KEYS.values() else strings[FIELD_LABELS[name]]


def _service_text(value: str, settings: Settings, error: Exception, strings: dict[str, str]) -> str:
    """Why the service of `value` was not chosen, as the answer of the choice says it, in the page's language: a store of the keys
    that the PC refuses with its folders (_refusal_text); a refusal of settings_client (exploration.SettingsRefused) by the field of
    the tab and what to do there (the test mode by its switch, an address with the form it needs, and for Foundry's address beside
    the other one in the environment the variable, which only its name can say); a Python without
    the library's client for Foundry; and a service that did not answer the test by its status code, or as not reachable or as no
    usable answer, with a hint by the field of the tab, never by the service's own words: the key for a 401 or a 403, the address
    and the deployment for a 404, the address and the network for a service that cannot be reached and for a redirect (3xx, which
    neither client follows: AzureServiceError, or the Anthropic library's APIStatusError), the deployment, which must be a model
    that reads documents, for a 400, and to try again later for a timeout, a 429, a 5xx and anything else (the review's page-4).
    The page's log names the class of such an error and its status code only. Never a value or the key."""
    service, save = strings[f"settings_reader:{value}"], strings[f"settings_ai_save:{value}"]
    if isinstance(error, StoreRefused):
        return _why_text(_refusal_text(error, strings, "settings_key_refused"), strings)
    if isinstance(error, exploration.SettingsRefused):
        labels = [_service_label(name, strings) for name in error.settings]
        if error.kind in ("environment", "resource_form"):      # the other address, which the settings tab offers instead
            labels.append(_service_label(next(name for name in exploration.PLACE_SETTINGS if name != error.settings[0]), strings))
        kind = "missing_place" if error.kind == "missing" and len(labels) == 2 else error.kind
        kind = _form_kind(error.settings[0]) if kind == "form" else kind
        return _why(value, kind, strings, field=labels[0], switch=labels[0], other=labels[-1], variable=error.variable,
                    example=exploration.EXAMPLES.get(error.settings[0]))
    if isinstance(error, ValueError) and stand_in.setup_kind(str(error)) == "missing_library":
        return _why(value, "library", strings)
    if isinstance(error, (ValueError, OSError)):     # the store's file cannot be read, or another failure on this PC
        return strings["settings_failed"].format(code=type(error).__name__)
    kind, code, _ = (("other", None, "") if isinstance(error, ReaderError) else _demonstration_test_failure(error))
    status = getattr(error, "status_code", None)
    moved = type(status) is int and 300 <= status <= 399          # a redirect, which neither client follows
    if moved:
        kind, code = "refused", str(status)
    _LOG.warning("Service test failed: %s", type(error).__name__ + (f" ({code})" if code else ""))
    if kind == "local":
        return strings["settings_failed"].format(code=type(error).__name__)
    cause = "unreachable" if kind == "unreachable" else "code" if code is not None else "other"
    unconnected = type(error).__name__ in ("APIConnectionError", "AzureNoConnection")     # not reached; a timeout is not one of them
    hint = ("service_hint:key" if code in ("401", "403") else "service_hint:not_found" if code == "404"
            else "service_hint:address" if unconnected or moved else "service_hint:deployment" if code == "400" else "copilot_hint:other")
    address = "azure_openai_endpoint" if value == "azure_openai" else next(
        (name for name in exploration.PLACE_SETTINGS if getattr(settings, name)), exploration.PLACE_SETTINGS[0])
    shown = strings[hint].format(service=service, save=save, deployment=strings[f"settings_ai_field:{value}_deployment"],
                                 field=strings["settings_ai_field:key"] if hint == "service_hint:key" else _service_label(address, strings))
    return strings["settings_service_failed"].format(service=service, cause=_cause_text(cause, code, strings), hint=shown)


def _service_test_failure(error: Exception, strings: dict[str, str], *, demonstration: bool = False) -> str:
    """Put client details in the page process log and give the buyer one sentence for the kind of failure."""
    kind, code = "local", None
    detail = type(error).__name__
    if isinstance(error, (CopilotError, ReaderError, SignInNeeded)):
        kind, code = _copilot_cause(error)
        if kind == "code":
            kind = code if f"settings_ai_test:{code}" in strings else "refused"
        detail = str(error)
    elif demonstration:
        kind, code, detail = _demonstration_test_failure(error)
    _LOG.warning("Service test failed: %s", " ".join(detail.split()))
    return strings[f"settings_ai_test:{kind}"].format(code=code)


def _demonstration_test_failure(error: Exception) -> tuple[str, str | None, str]:
    """Classify demonstration client errors using their class or status, without logging the response body."""
    name = type(error).__name__
    if isinstance(error, ValueError):
        if (kind := stand_in.setup_kind(str(error))) is not None:
            return kind, None, str(error)
    if name in ("APIConnectionError", "APITimeoutError", "AzureNoConnection", "AzureTimeout"):   # the Anthropic library's, Azure OpenAI's
        return "unreachable", None, name
    if isinstance(status := getattr(error, "status_code", None), int) and 400 <= status <= 599:
        kind = {401: "key_refused", 403: "key_refused", 429: "429"}.get(status, "refused")
        return kind, str(status), f"{name} ({status})"
    return "local", None, name


def _copilot_cause(error: Exception) -> tuple[str, str | None]:
    """Why Copilot did not answer the test of a choice, by the error of its client (aid/readers/copilot_client.py), as the status
    module tells the runner's note of it: "sign_in" for a sign-in to make (SignInNeeded), "unreachable" for a Copilot not reached,
    "code" with the status code of a refusal, and "other" for anything else; nothing else of the error."""
    if isinstance(error, SignInNeeded):
        return "sign_in", None
    if isinstance(error, CopilotError):
        if str(error).startswith(UNREACHABLE.partition(":")[0]):
            return "unreachable", None
        if (code := _STATUS_CODE.match(str(error))) is not None:
            return "code", code[1]
    return "other", None


def _cause_text(cause: str, code: str | None, strings: dict[str, str]) -> str:
    """The cause of a Copilot that fails, in words: "code 400", or the words of a sign-in, a Copilot not reached or no usable answer."""
    return strings["copilot_cause:code"].format(code=code) if cause == "code" else strings[f"copilot_cause:{cause}"]


def _copilot_hint(cause: str, code: str | None, strings: dict[str, str]) -> str:
    """What the buyer can do about a choice of Copilot that Copilot did not answer, by its status code: 400 (most often no licence
    for Microsoft 365 Copilot, or a personal account), 401 and a sign-in to make (sign in for Copilot first), 403 (a permission or an
    administrator's consent missing), and else to try again later."""
    key = "401" if cause == "sign_in" else code if cause == "code" and f"copilot_hint:{code}" in strings else "other"
    return strings[f"copilot_hint:{key}"]


def _day_time(moment: datetime) -> str:
    """A moment in the local time of this PC as the lines of the state show it: "12-11-2026 15:57" (DAY_FORM)."""
    return moment.strftime(DAY_FORM)


def _reader_text(state: aid_status.Assistant, lines: list[aid_status.CaseLine], now: datetime, strings: dict[str, str]) -> str:
    """What reads the documents now, in words, by the reader of the settings: the parser, the exploration service of Azure OpenAI
    or of Foundry (for the made-up documents only), which while cases wait for it is the problem line of the strip ("problem:
    service_wait", by the number of the documents that wait: reading does not work now, and what to check), or Copilot, and while it
    is Copilot, Copilot failing as a whole as the runner notes it in its digest state (since when, its cause by a status code, never the error's text,
    and the cases that wait for it now), or refusing documents (the cases that failed for it in the last status.DAYS days before
    `now`, the page's clock in the local time of this PC, named only while there are any). The line of step 5 of "Postvak en AI"
    (reader_shown) and of the section "Stand van de assistent" (_assistant_lines)."""
    if state.reader != "llm":                         # the parser, or the exploration service that reads
        waiting = sum(1 for case in lines if case.state == "copilot_wait")
        if (service := aid_status.waits_for(state.reader, strings)) is not None and waiting:
            return _problem_text(aid_status.Problem("service_wait", n=waiting), strings, service)
        return strings[f"reader_state:{state.reader}"]
    if state.copilot is not None:
        waiting = sum(1 for case in lines if case.state == "copilot_wait")
        return strings["reader_state:down"].format(since=_day_time(state.copilot.since), n=waiting,
                                                   cause=_cause_text(state.copilot.cause, state.copilot.code, strings))
    since = now - timedelta(days=aid_status.DAYS)
    failed = sum(1 for case in lines if case.reason == "copilot" and case.opened_at >= since)
    if failed:
        return strings["reader_state:refused"].format(n=failed)
    return strings["reader_state:refused_none" if state.refused else "reader_state:llm"]


def _assistant_lines(settings: Settings, state: aid_status.Assistant, lines: list[aid_status.CaseLine], problems: list[aid_status.Problem],
                     now: datetime, strings: dict[str, str]) -> str:
    """The lines of the section "Stand van de assistent", a paragraph each, in this order: the runner's last pass, or since when it
    made none, or that it made none yet; whether the launcher runs, since when and how often it started the runner; a STOP file; a
    runner the launcher gave up; the mailbox as the tab tells it (_trigger_text) and since when its sign-in has lapsed; what reads the
    documents (_reader_text) and the purchase orders that wait for Copilot, or for the exploration service that reads, named by its
    label (waits_for of aid/review/status.py), oldest first; and a store of the sign-in that the PC
    refuses, whose folders "Postvak en AI" names. A line that tells one of `problems` (status.problems: the same as the review tab's)
    is in bold. Every time is in the local time of this PC, and every day in one form, that of _day_time ("12-11-2026 15:57"), the
    mailbox's line too; no line holds an error's text."""
    told = {problem.kind for problem in problems}
    shown: list[tuple[str, str | None]] = []            # each line with the problem it tells, or None
    if state.last_pass is None:
        shown.append((strings["assistant_pass_none"], "no_pass_ever"))
    elif state.late:
        shown.append((strings["assistant_pass_old"].format(time=_day_time(state.last_pass)), "no_pass"))
    else:
        shown.append((strings["assistant_pass"].format(time=_day_time(state.last_pass)), None))
    launcher = state.launcher
    if launcher.running:
        key = "assistant_launcher_on_one" if launcher.starts == 1 else "assistant_launcher_on_many"
        shown.append((strings[key].format(since=_day_time(launcher.since) if launcher.since else "?", n=launcher.starts), None))
    else:
        shown.append((strings["assistant_launcher_off"], None))
    if state.stopped:
        shown.append((strings["assistant_stop"], "stopped"))
    if launcher.given_up:
        shown.append((strings["assistant_given_up"], "given_up"))
    shown.append((f"{strings['settings_trigger']}: {_trigger_text(settings, strings, DAY_FORM)}", None))
    if state.mailbox.lapsed is not None:
        shown.append((strings["assistant_lapsed"].format(since=_day_time(state.mailbox.lapsed)), "lapsed"))
    service = aid_status.waits_for(state.reader, strings)          # the exploration service that reads, or None
    kind = "copilot_down" if state.copilot is not None else "copilot_refused" if service is None else "service_wait"
    shown.append((_reader_text(state, lines, now, strings), kind))
    waiting = sorted((line for line in lines if line.state == "copilot_wait"), key=lambda line: (line.opened_at, line.case_id))
    if waiting:
        orders = ", ".join(dict.fromkeys(line.po_number or strings["unknown_po"] for line in waiting))
        shown.append((strings["assistant_waiting_service"].format(service=service, orders=orders) if service is not None
                       else strings["assistant_waiting_copilot"].format(orders=orders), None))
    if state.store_refused:
        shown.append((strings["assistant_store"], "store"))
    if state.damaged:                                    # case folders the runner could not read, with their names (aid/runner.py, _look_through)
        names = ", ".join(hand_list._markdown(case_id) for case_id, _ in state.damaged[:10]) + (" ..." if len(state.damaged) > 10 else "")
        shown.append((strings["assistant_damaged"].format(ids=names), "damaged"))
    return "\n\n".join(f"**{text}**" if kind in told else text for text, kind in shown)


def _account_text(account: MicrosoftAccount | None, strings: dict[str, str]) -> str:
    """The signed-in account in words, read from the token cache only: opening the tab asks Microsoft nothing, so that a network
    that does not answer cannot hold the tab. Whether the sign-in still gives a token shows when the connection is tested or the
    folders are loaded (_no_token_text)."""
    try:
        name = account.account() if account is not None else None
    except Exception:
        name = None
    return strings["settings_signed_in"].format(account=name) if name else strings["settings_not_signed_in"]


def _no_token_text(account: MicrosoftAccount, strings: dict[str, str]) -> str:
    """The note when no token was to be had (SignInNeeded): the sign-in of the account in the cache has lapsed, or none is signed
    in."""
    try:
        name = account.account()
    except Exception:
        name = None
    return strings["settings_lapsed"].format(account=name) if name else strings["settings_not_signed_in"]


def _trigger_text(settings: Settings, strings: dict[str, str], form: str = WHEN_FORM) -> str:
    """The state of the trigger for the settings, from mailbox_state.json (aid/sources/microsoft_mail.py), its times in `form`: that
    of the tab "Postvak en AI" (_when), or DAY_FORM in the section "Stand van de assistent", whose other lines show a day so. While a
    folder for orders is set (orders_on), the sentence of that folder follows (_orders_text); without one the text is that of before,
    byte for byte."""
    if not trigger_on(settings):
        return strings["settings_trigger_off"]
    state = connection_of(settings)
    if state is None:
        text = strings["settings_trigger_pending"]
    elif not state["last_sync"]:
        text = strings["settings_trigger_unread"].format(since=_when(state["connected_at"], form))
    else:
        text = strings["settings_trigger_on"].format(since=_when(state["connected_at"], form), last=_when(state["last_sync"], form),
                                                     saved=state["saved"])
    return f"{text} {_orders_text(settings, strings, form)}" if orders_on(settings) else text


def _orders_text(settings: Settings, strings: dict[str, str], form: str = WHEN_FORM) -> str:
    """The state of the folder for orders, from mailbox_orders_state.json (aid/sources/microsoft_mail.py), its times in `form`: not
    connected yet, connected and not read yet, or connected since, last read and the number of purchase orders it fetched; never its
    delta link, a subject or a sender."""
    state = orders_connection_of(settings)
    if state is None:
        return strings["settings_order_pending"]
    if not state["last_sync"]:
        return strings["settings_order_unread"].format(since=_when(state["connected_at"], form))
    return strings["settings_order_on"].format(since=_when(state["connected_at"], form), last=_when(state["last_sync"], form),
                                               saved=state["saved"])


def _order_choices(strings: dict[str, str], folders: Mapping[str, str]) -> list[tuple[str, str]]:
    """The choices of "Map voor inkooporders": "Geen map voor inkooporders" (the value "", saved as null), then the folders listed as
    (display name, id), in their order."""
    return [(strings["settings_order_folder_none"], ""), *((name, folder) for folder, name in folders.items())]


def _via_choices(strings: dict[str, str]) -> list[tuple[str, str]]:
    return [(strings[f"settings_via:{value}"], value) for value in SEND_VIA]


def _labels(fields: list[str], strings: dict[str, str]) -> str:
    """The refused fields by their labels on the tab (FIELD_LABELS), each once; a field the tab does not write by its name."""
    shown = [strings[FIELD_LABELS[name]] if (name := field.split(".")[0]) in FIELD_LABELS else field for field in fields]
    return ", ".join(dict.fromkeys(shown))


def _digest_choices(strings: dict[str, str]) -> list[tuple[str, str]]:
    return [(strings[f"settings_digest:{value}"], value) for value in ("daily", "per_case")]


def _language_choices(strings: dict[str, str]) -> list[tuple[str, str]]:
    return [(strings[f"settings_language:{value}"], value) for value in ("nl", "en")]


def _reader_choices(strings: dict[str, str]) -> list[tuple[str, str]]:
    """The choices of "Documenten lezen met": each value of reader (READERS) by its label, the parser last, without AI."""
    return [(strings[f"settings_reader:{value}"], value) for value in sorted(READERS, key=lambda value: value == "parser")]


def _when(moment: datetime | str, form: str = WHEN_FORM) -> str:
    """A time of the mailbox as the tab shows it, in the local time of this PC: "12-11-2026 09:00", or in another form; a time
    without a zone is UTC."""
    moment = datetime.fromisoformat(moment) if isinstance(moment, str) else moment
    moment = moment.replace(tzinfo=timezone.utc) if moment.utcoffset() is None else moment
    return moment.astimezone().strftime(form)
