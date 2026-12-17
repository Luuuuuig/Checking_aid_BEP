"""The strings of the review page, in Dutch (the default) and in English, with the same keys in both languages.

A key with a prefix labels a value of the aid: "field:<field>" a field of the comparison, "pair:<kind>" the kind of a matched pair
("pair:combined" is the line the page says of order lines that the supplier confirmed together on one line, package P31, Task 13:
"{lines}" stands for the numbers of those order lines, joined by a comma, and by "combined_and" before the last),
"kind:<kind>" a write operation, "status:<status>" the status of a case, and "reason:<text>" a reason of a row (the reason of a
review item, the detail of a flag or the reason of an uncompared item). A reason key that ends in " *" labels every reason that
begins with the text before the asterisk, for the reasons that name a write or a number of days; in such a label "{count}" stands
for the first number of the rest of the reason (the lines that a reading left out). The page shows these labels and
never the texts themselves, so that no rule code and no setting value reaches it. reason_label gives the label of a reason, for
the page and for the digest (aid/notify.py), which imports these strings and not gradio. "message_not_sent" is what the page says
after a close whose message could not be sent, followed by "not_sent:<cause>", the kind of its cause and what to do about it
(the causes of aid/review/close.py: the sign-in, a mailbox or server not reached or refusing, no mailbox connected, the mail
server's password, the settings file, the case's document, no address for the supplier, the store of the sign-in that the PC
refuses, "not_sent:store", and the guard of the test mode, "not_sent:test_mode", for an address that is not one of the owner's
own); "message_filed" after one whose
message was written as a file because the settings say so, into {folder}; "message_unconfirmed" after one whose hand-over was not confirmed; and "reply_unread" after a
close that did nothing because a reply filed with the case could not be read at that moment. "state:<state>" is what a case is now
(STATES of aid/review/status.py), and "state:look" and "state:looked" what a document is that the intake left to the buyer, before
and after he noted it as handled; "fail:<reason>" says why a failed case failed and "look:<reason>" why the intake left a document
to the buyer, each by its kind (REASONS and LOOK_REASONS of aid/review/status.py: "look:unsure" and "look:supplier" are those of a
scan read with OCR, whose one number has no item code of its order beside it and whose order is of another supplier than its sender's,
"look:unfirm" that of a scan whose number was read below the confidence or has another order one digit away with an item code of the
page too, "look:pages" that of a document of more scanned pages than are read, and "look:stuck" that of a file that stays in the watched folder as an error for three passes in a row),
never by the error or the scan's own reason.
"review_tab_count" is the label of the tab "Beoordelen" while cases wait for the buyer. On the strip at the top of that tab,
"chip:<state>" counts the cases of a state, "problem:<kind>" names a problem of the assistant (PROBLEMS of aid/review/status.py, a key
that ends in "_one" for a count of one beside the one that ends in "_many") and "act:<place>" labels the button that opens the place
that handles it ("assistant" for the runner and its launcher, "connections" for the sign-in, the mailbox and Copilot); the keys that
begin with "strip_" are its last line. "review_all" labels the fold of every case of the last 7 days under it, "all_column:<column>"
the columns of its table and "todo:<state>" what the buyer does for a case of that state ("todo:closed_changes" for a closed case
whose changes stand on the list In Exact invoeren, "todo:nothing" for one with nothing left to do). While an exploration service
reads (Azure OpenAI or Foundry), a case that waits for the AI service ("copilot_wait") is told by the keys that end in
"service_wait" in place of those that end in "copilot_wait" ("chip:", "state:", "todo:", "files_now:", and
"assistant_waiting_service" for "assistant_waiting_copilot"), which name the service by its label "settings_reader:<reader>", and
the strip and the section "Stand van de assistent" name the problem "problem:service_wait", by the number of the documents that
wait, with the save of the service's block, which tests it again; "reader_state:no_key" follows the line of what reads while the
service that reads has no key in the store; while Copilot or the parser reads, the keys of Copilot stay. "review_pick" and
"review_pick_none" are the line under the field "Zaak" while no case is chosen, "review_open_oldest" its button, "review_open_next"
the button beside the answer of a close that opens the oldest waiting case with "review_next_preview" naming that case, and "review_gone"
the line of a case on screen that left the list ("review_gone_handled" for a failed case noted as handled meanwhile). A failed case
reads "case_failed_look" in the case list ("case_failed_handled" once it is noted as handled while it is on screen),
"failed_notice" above its documents, with its "fail:<reason>" and, in the place of its {step}, when the audit record of the case names
the step it failed at, the sentence "failed_step" with the step in words, "fail_step:<step>" (STEPS of aid/review/status.py), and
"handled_go" on its
button, whose press says "handled_done". A document the intake left to
the buyer reads "item_label" in the case list ("item_label_handled" once it is noted as handled while it is on screen) and
"item_name" in the fold, where "todo:look" says what the buyer does, and "chip:look" counts the documents that wait for him on the
strip; chosen, it shows "item_notice", with its "look:<reason>" and "item_missing" behind it when its file is no longer on this PC,
and the press of "handled_go" says "item_handled_done"; "item_gone" is the line of such a document on screen that left the list. Beside
it stands the field "place_choice" (with its hint "place_info"), whose choices read "place_option" ("place_option_bare" for an order
without a supplier), short, and under which the reason of each order stands in a block of its own ("place_reasons_title" and a line "place_reason_line" for
each order) with the reason of the order, "place_why:<why>" (WHY of aid/review/placing.py; "place_why:number_codes" when item
codes of the order stand on the document as well, "place_why:sender_one" and "place_why:sender_two" when one or both figures of the
page agree with the order), the warnings "place_warn:<kind>" of the doubts of that module, the button "place_go", and its answers:
"place_done", "place_none" for no choice, "place_unknown" for an order the assistant does not hold and "place_scan_failed" for a scan whose text
recognition failed (package P31, Task 8: with scan_reading on a scan is opened with its searchable copy).
A case chosen on that tab has the headings "documents" and "record" above its documents and its lists, "undo_title" above the part
to undo a write, and "empty:<list>" in the place of a list without a row. A decision row of it says where its values were read,
"source_po" and "source_doc" with "source_place", and of a price whose basis its line did not state where the basis came from
("basis:title", "basis:amount" or "basis:assumed", with "basis:converted" when the price was converted to the basis of the purchase
order), or that the line amount or the column title gives another basis than the one the reading gave ("basis:doubt_amount",
"basis:doubt_title"), which the column Reden of the lists says after the reason; under the points, "basis:elsewhere_one" or
"basis:elsewhere_many" counts the prices compared under a basis from elsewhere that have no point; beside the values of a row the page says
(package P31, Task 8; aid/review/row_notes.py) that a value was read from a scan ("scan:read", and for a value that the proof of the scan refused
"scan:refused" with the two readings, "scan:both" or "scan:both_line", or "scan:unproven" where both read the same text, and "scan:unsure" when OCR was
not sure of the line, the value named by
"scan_value:<name>" where a row holds several), how a line was converted by its pack size ("pack:converted", "pack:left" with its reason in words,
which "pack_reason:<form>" puts in the language for each form of reason that aid/readers/pack_size.py gives and "pack_word:<pack>" and
"pack_decimals_<one|many>" complete; a doubt of the pack size, "pack_reason:doubt", is led by its sentence and then said reason by reason, each
reason of aid/readers/pack_size.py by "pack_doubt:<form>", the same forms in both languages, with the document's own words, its places and its codes
as they stand), and that a price was proven by a line total ("total:proven"); and its note says "row_saved" once the decision is
saved, then for "Leverancier vragen" where the question goes ("row_asks", "row_asks_sender", "row_asks_no_address" or "row_asks_as_file"), or why it
would not go, when the close would have no way to send it ("row_asks_unrouted:<cause>", by the cause of a mailer without a route:
"no_mailbox", "no_password" or "settings"; or, after the supplier's address, "test_mode" for an address of the question that the
guard of the test mode would keep back, and after that "sign_in" for the work mailbox with nobody signed in and "store" for a refused
store of the sign-in), and for "Onopgelost laten" "row_open", and last what is left to decide ("row_left_one", "row_left_many" or
"row_all_decided").
The keys that begin with "settings" are the
strings of the settings tab, "settings_via:<value>" labelling a value of the setting send_via and "settings_reader:<value>" a value of
the setting reader; "mail_step:<step>" heads a numbered step of its part "Postvak en AI" (MAIL_STEPS of aid/review/page.py), and
"settings_store_refused_git" and "settings_store_refused_kind" say why no sign-in can be made, with the folders of a store of the
sign-in that the PC refuses and what to do, "settings_store_refused" any other failure to make the account, and
"settings_store_refused_see" points the buttons of the other steps to the line under the sign-in buttons that says so;
"settings_order_*" are the strings of the folder for purchase orders of step 3 (the field, its sentence, its empty choice, the two
refusals of a save, the lines of "Verbinding testen" and the sentences of its state), whose purchase orders the tab "Bestanden" marks
with "files_from_orders";
"reader_state:<state>" says what reads the documents now, "copilot_cause:<cause>" why Copilot fails (a status code, a sign-in, a
Copilot not reached or no usable answer, never its own words), "copilot_hint:<code>" what the buyer can do about a choice of Copilot
that "Copilot testen" refused, by its status code, and "settings_ai_switched" and "settings_ai_switch_refused" answer that choice,
the latter with the reader that reads on: "settings_ai_kept:parser" for the parser, else "settings_ai_kept" with its label.
The two exploration services of that step, Azure OpenAI and Foundry for the made-up documents, are labelled by "settings_reader:<value>"
in the choice and above their blocks, with "settings_ai_service_help" under it, "settings_ai_field:<setting>" labelling a field of a
block ("settings_ai_field:key" its key box), "settings_ai_save:<value>" its named save and "settings_ai_key:<state>" the line that says
whether the key is stored; "settings_ai_service_switched" answers a choice of a service, "settings_service_refused" a refusal with the
sentence "service_why:<kind>" that names the field of the tab, and "settings_service_failed" a service that did not answer the test,
with "service_hint:<kind>"; "settings_key_refused", "settings_key_refused_git" and "settings_key_refused_kind" say why the store of the
keys is refused, as the three of the sign-in do; "settings_ai_key_removed" and "settings_ai_key_removed_reader" answer "Sleutel
verwijderen", "settings_ai_key_kept" a removal that removed nothing, as the parser could not be written in the place of the
service that reads, and "settings_ai_key_still_stored" stands before the failure of a removal after the parser was written.
"settings_template_first" labels the tick box of the setting template_first under the choice of the reader, with
"settings_template_first_help" under it; its save answers "settings_buyer_saved" on the line of the choice.
"settings_ai_named:<control>" is the name for a screen reader of a control that both blocks show with the same text (PAGE_JS of
aid/review/look.py).
"settings_section:<section>"
labels a section of that tab ("Uw regels", "Leveranciers", "Stand van de assistent"; "Postvak en AI" is "settings_connections" and
"Koppeling met Exact" "exact_title"), and the keys that begin with "assistant" are the strings of its section "Stand van de assistent":
the lines of the runner's last pass, the launcher, a STOP file, the sign-in of the mailbox, the purchase orders that wait for Copilot
and a refused store, and the box of the last lines of runner.log. Of the buyer's part of
that tab, "settings_field:<setting>" is the label of a field and "settings_help:<setting>"
its help, which says what the rule does and no more, in the words the review tab and the banner use ("de drempel", "de marge",
"naar u"); "settings_problem:<kind>" is what a refused field takes; "settings_file_unreadable" is the one line of a settings file
that cannot be read, with "settings_file_fields" for the fields it names, and "settings_file_write_route" the line of a settings
file in which exact_base_url is set, which no command uses. The help of the suppliers says what the tick for no
questions does and does not do: the aid's own questions come to the buyer, and a question the buyer chooses on the review tab is
still sent; a review item that comes from that tick has the tick's own words as its reason ("De assistent stuurt deze leverancier
uit zichzelf geen vragen"). A save on the settings tab that the runner takes over at its next pass says so in one note,
"settings_buyer_saved", whichever part of the tab saved, but for the blocks of Azure OpenAI and Foundry, whose own notes say whether
the service was tested ("settings_ai_saved_tested", while it reads, and "settings_ai_saved_tested_later" when a new key can only
be taken at the next start) or is tested once it is chosen ("settings_ai_saved_untested"),
and for the layout of the block "Koppeling met Exact", whose own note
"exact_saved" says the same and what becomes of the purchase orders that wait in the watched folder; the number recognition of that
block says "settings_buyer_saved", "settings_buyer_unchanged" and "settings_buyer_refused" as the buyer's part does, and its own
"exact_number_changed" when the pattern was changed elsewhere. "settings_extension_code", with its help, labels the code the browser
extension sends, which the connections show. "waiting_hint:po" and "waiting_hint:version" are the hint of the review tab on a case
that waits for its purchase order, {number}, or for the version {version} of it that the confirmation quotes; it sends the buyer to the
tab "Bestanden" when that order stays away. "entered_values" is the line above the lists of the review tab on a case that was
compared with values entered in Exact, {changes} being those values, each as "entered:<field>" names it by its line and its value;
"entered_unread" stands in its place on a case that ran while the list of them could not be read. The keys that begin with "replies"
are the block above the decisions of a case whose supplier replied (aid/review/replies.py, replies_html of aid/review/page.py):
"replies_title_one" and "replies_title_many" (with the {n} replies it counts) head it, "replies_from" and "replies_from_unknown" name
the sender before the time, "replies_attachments" heads the names of the attachments, "replies_no_text" stands for a reply that holds
no text and "replies_unreadable" for a file of the replies that cannot be read, naming its {file} and nothing else of it. The keys
that begin with "earlier" and "help" are the help beside a point of the decision panel (aid/review/point_help.py): "earlier_title" (with
the {n} prices it counts) heads the closed fold of the other prices of the article of a point "price above threshold", "earlier:<source>"
words one price (the SOURCE of an Earlier of that module: "order" and "look" for a version of the purchase order and a look from an
export, "ticked", "seen", "seen_export" and "written" for an article price of the list "In Exact invoeren" by how the aid knows it, "list"
and "list_now" for the supplier's purchase price of the tab "Prijslijst", stored and as the aid knows it now), with {price}, {day} (", "
and the day, or nothing), {version}, {file} and the names of the two tabs, {tab} and {list_tab}, and "earlier_more" says how many older
prices are left out. "help_lead_*" and "help_address_*" are the line above, the button, the answer to an empty field and the answer to a
save of the field under a point "no lead time known for the supplier" and one "no address for the supplier"
("help_address_text_sender" when the field holds the sender of the e-mail the confirmation came in, which it names as its value), and
"help_lead_conflict" and "help_address_conflict" the answer when the settings hold another value than the one the row was offered with (saved
meanwhile elsewhere), which says that nothing was changed; "help_unavailable" the answer when the press cannot be saved at all; a refused value and a save that changes nothing are answered with
the settings tab's own sentences ("settings_buyer_refused" with the label of its field, "settings_buyer_unchanged"). The reason of a
run that was cut off, "reason:run cut off after writes: check the write log", has a label of its own. The keys
that begin with "files" are the strings of the tab "Bestanden"
(aid/review/intake.py): "files_refused:<reason>" the note of a file it refuses ("type_export" the one of a type while the export's
columns are set, and "type_pictures" and "type_export_pictures" those while scan_reading is on, which names the picture kinds the scan
then reads, as "files_intro_pictures", "files_intro_export_pictures" and "other_drop_types_pictures" with
"other_drop_types_export_pictures" do for the intro and the words of the drop zone), "files_column:<column>" a column of its table, "files_empty" the sentence in the place of that table while it has
no line, "files_outcome:<outcome>" the label of an outcome of the intake file
("export_one" for an export of one purchase order, "case_unknown" for a case without one, "set_aside" with the {n} days a file stayed,
"unread" for a case opened from a scan that failed at reading, by which the digest names that case too), "files_from_orders" the
mark behind the label of a purchase order that the folder for orders of the work mailbox gave, "files_now" what the case
of a line that opened one is now, behind its label, with "files_now:<state>" for its state (STATES of aid/review/status.py; a case in
review has none, and keeps its label alone), "files_skipped:<key>" the label of a reason of a skip (intake.SKIPPED; "other" for a
reason it does not know; "scan_number" and "scan_supplier" for the two reasons of a scan read with OCR that the buyer looks at;
"class" for a document skipped by its class, "class_ocr" and "class_decider" when OCR or the decider gave the class, each with the
{kind} that "files_class:<class>" names),
"files_error" the label of
an error the scan does not tell apart and "files_error:<key>" that of an export refused (intake.EXPORT_REFUSED) and of a version the
store holds from another file ("version"), each by intake.ERRORS. The keys that begin with "hand" are the strings of the
tab "In Exact invoeren" (aid/review/hand_list.py), "hand_row:<kind>" the row of a change of that kind and "hand_row:article_price_back"
the row of the undo of an article price whose price before it the aid never read; "hand_tab_unread" is the tab's label while the list
cannot be read, "hand_new_rows_one" and "hand_new_rows_many" the line under its intro of the changes that came in since the list was
read, and "hand_nothing_noted" the note of a press that noted nothing. Under the list: "hand_put_back_row" is a row that puts
a change back in Exact and "hand_exact_shows" the note of an open row whose order Exact printed with a third value;
"hand_copy" is the words on a copy button behind a row ("Kopieer 250108": the words are the text it copies), "hand_copy:<part>" the
name a screen reader reads for the button of that part (order, article, value; hand_list.copy_parts), which begins with the words on
the button, "hand_copied" the line that says what a press copied and "hand_copy_failed" the line of a press that could not copy, and
"hand_copy_done" and "hand_copy_not_done" the word the pressed button itself shows for a moment;
"hand_tick_ended" and "hand_tick_ended_unfound" are the note of a row whose tick a newer print of its order ended, and
"hand_tick_ended_exact" and "hand_tick_ended_unfound_exact" that note when the tick was the aid's own, made through a route, and
"hand_list_changed" what the tab says of a list whose file was changed outside the aid; "hand_done*" are
the section of the changes handled in the last 14 days and how the aid knows each, "hand_reopen*" and "hand_put_back*" its two buttons
and what they say ("hand_reopen_not", "hand_reopen_put_back", "hand_put_back_newer_open", "hand_put_back_newer_entered",
"hand_put_back_newer_never", "hand_put_back_not_needed", "hand_put_back_lost", "hand_put_back_not_entered" and
"hand_put_back_cannot" say why a press did nothing, "hand_done_choose_first" that nothing was chosen; "hand_put_back_other" is the
sentence behind the note of a put-back when the aid knows another value from before the change, {source} one of
"hand_put_back_source:marks" and "hand_put_back_source:look"), and
"hand_confirmation*" and "hand_attach_only" the section of the confirmations to attach in Exact, "hand_confirmations" its heading and
"hand_confirmations_one" and "hand_confirmations_many" the line that counts them, the supplier's own confirmations alone,
"hand_confirmations_tryouts_only" that line when only try-out documents are listed, and "hand_confirmation_tryout" the mark behind the
line of a try-out, which is not attached. "hand_exact" is the button that puts the ticked changes into Exact, which the tab has only
on a page built with a route into Exact (aid/execution/exact_route.py, none in this version): "hand_intro_route" is the intro in the
place of "hand_intro" then, the keys that begin with "hand_exact_" and end in "_one" or "_many" count what a press did (put into Exact,
in Exact but not ticked off, not put in, not sure, handed over, passed over), "hand_exact_stop:<cause>" says why a press sent nothing
more (the settings, the test mode, a route to the live Exact, a route not available, the route's log), "hand_exact_unsure_row" and
"hand_exact_handed_over_row" are the note of a row whose write is in doubt, "hand_done_written" how the handled changes name a change
the aid put into Exact, and "hand_reopen_written" why such a change is not put on the list again; "hand_exact_stop:error" says that a
press stopped at an error nobody foresaw, "hand_exact_replaced_one" and "hand_exact_replaced_many" count the changes put into Exact
while a newer change of their line or article came on the list, "hand_exact_unticked_row" is the note of a row whose change is in
Exact but was not ticked off, "hand_exact_put_back_hand_row" the note of a put-back, which the button never writes, and
"hand_exact_put_back_other_row" (with {value}), "hand_exact_put_back_empty_row" and "hand_exact_put_back_unread_row" that note when
the route read in Exact before its write another value, an empty field or nothing; "hand_put_back_source:route",
"hand_put_back_other_route_empty" and "hand_put_back_other_route_unread" are what the note of "Oude waarde op de lijst zetten" says of what the
route read there. The keys that begin with "exact" are
the strings of the block "Koppeling met Exact" of the settings tab (aid/review/exact_settings.py), one block in each language:
"exact_save", "exact_export_save" and "exact_articles_save" the saves of its parts 1, 2 and 3, each named after what it saves,
"exact_field:<field>" the label of a field of its form and "exact_help:<field>" its help, "exact_meaning:<meaning>" what a column of
the title row holds, "exact_problem:<kind>" a problem that refuses a save, "exact_place:<kind>" the lines or pages of the sample that a
problem names, and "exact_warning:<kind>" what the reader of the sample passes by. Of its part 2, the export of order lines,
"exact_export_field:<field>" is the label of a field of the form and "exact_export_help:<field>" its help (the other dropdowns are
labelled as part 1 names what a column holds), "exact_export_problem:<kind>" a problem of the form or of the sample, and
"exact_export_refused:<reason>" the sentence of each reason for which the export reader refuses a file (REFUSALS of
aid/readers/po_export.py), "unreadable_row" the one with the row of a cell that cannot be read. A key of part 2 that ends in "_one" is
the sentence for a count of one, in the singular, beside the key without it for any other count ("exact_export_unread_one",
"exact_export_unread"), or, for the parts of the count line, beside the key that ends in "_many" ("exact_export_lines_one",
"exact_export_lines_many"); the count line "exact_export_read" is put together from those parts: the orders, the lines, the rows passed
over and the order or orders shown below it. The keys that begin with "tryout" are the strings of the part "Proefdraaien" at the end of
that block and of the switch of the test mode (aid/tryout.py), "tryout_switch_help" the line under that switch, which says that
switching the test mode off lifts its guard on the mail, "tryout_change:<change>" the label of a change of a try-out and
"tryout_reason:<reason>" why a purchase order gives none, and "tryout_nothing_sent" the answer of the review tab to "Leverancier vragen"
on a case made from a try-out (aid/tryout_mark.py); "tryout_cart_change:<change>" is the label of a change of a try-out cart, under a
question of its own ("tryout_cart_change", so that the page says which choice is the cart's), "tryout_cart_make" its button and
"tryout_cart_made" its note, with the link to the page on the capture server. They stand in one block of their own after the block's strings, with the state line
of the changes still to enter ("exact_state_to_enter"), the line of the test mode on the tab In Exact invoeren ("hand_test_mode") and
the mark of a change from try-out documents on that tab ("hand_tryout"), which also marks a try-out in the case dropdown of the tab
"Beoordelen" and among the confirmations under the list. The keys that begin with "pricelist" are the strings of the tab "Prijslijst"
(aid/review/pricelist_page.py): "pricelist_refused:<reason>" a refusal of the export of articles or of a price list given there (a
workbook with more than one sheet with data has the export reader's sentence, "exact_export_refused:several_sheets", wherever a
workbook is given), "pricelist_column:<column>" the field of a column of the
price list, "pricelist_header:<column>" a column of its table and "pricelist_outcome:<outcome>" what became of a row of the list, by
its label and never by the import's own reason; a count line is put together from parts, each with a form for a count of one
("pricelist_articles_one", "pricelist_articles_many"); "pricelist_remove_ask" and "pricelist_remove_ask_one" are the question
that the press "pricelist_remove" asks under the supplier's field, with its two answers "pricelist_remove_yes" and
"pricelist_remove_no". The keys that begin with "pricelist_record" are the block above the supplier that says which price lists
still have prices to enter, which suppliers sent no price list this year and which comparisons were saved last, and
"pricelist_record_lost" the note of a press whose comparison could not be saved; "pricelist_tier" and "pricelist_tier_none" the line
under the column fields that names the price column kept for the supplier. The keys that begin with "exact_articles" are part 3 of the block
"Koppeling met Exact", the columns of the export of articles ("exact_part_articles" its title): "exact_articles_field:<field>" a field,
"exact_articles_left:<reason>" why the trial read left a row out, and "exact_articles_read" its count line, put together from the same
parts. "hand_pricelist" and "hand_pricelist_entered" are the one press of the tab "In Exact invoeren" for the article prices of one
price list.
"""
import re


STRINGS: dict[str, dict[str, str]] = {
    "nl": {
        "title": "Inkoopassistent",
        "language": "Taal",
        "case": "Zaak",
        "refresh": "Lijst vernieuwen",
        "no_case": "Kies eerst een zaak.",
        "document": "Document van de leverancier",
        "po_document": "Inkooporder",
        "flags": "Afwijkingen",
        "matches": "Overeenkomsten",
        "uncompared": "Niet te vergelijken",
        "decisions": "Besluiten",
        "decision": "Besluit",
        "confirm": "Waarde van de leverancier overnemen",
        "keep": "Waarde van de inkooporder houden",
        "ask": "Leverancier vragen",
        "unresolved": "Onopgelost laten",
        "article_update": "Ook de artikelprijs bijwerken",
        "banner": "Deze wijziging stuurt de inkooporder opnieuw door de fiattering",
        "close": "Zaak afsluiten",
        "undo": "Ongedaan maken",
        "undo_choice": "Schrijfactie",
        "item": "Punt",
        "field": "Veld",
        "line": "Regel",
        "po_value": "Inkooporder",
        "doc_value": "Leverancier",
        "reason": "Reden",
        "po_source": "Bron inkooporder",
        "doc_source": "Bron leverancier",
        "saved": "Besluit over {item} opgeslagen.",
        "refused": "Dit besluit kan hier niet worden genomen.",
        "case_closed": "Deze zaak is al afgesloten: er is geen besluit opgeslagen.",
        "case_unreadable": "Deze zaak kan nu niet worden gelezen: vernieuw de lijst en probeer het zo opnieuw.",
        "new_status": "De zaak is nu: {status}.",
        "write_stopped": "Een schrijfactie is niet gelukt ({write}): {error}. De zaak blijft ter beoordeling.",
        "not_closed": "Deze zaak kan niet worden afgesloten: zij is niet meer ter beoordeling.",
        "undone": "Ongedaan gemaakt: {write}.",
        "not_undone": "Niets ongedaan gemaakt: deze schrijfactie is al ongedaan gemaakt of kan niet ongedaan worden gemaakt.",
        "undo_failed": "Ongedaan maken is mislukt.",
        "write_refused": "De schrijfactie is geweigerd",
        "message_not_sent": "Een bericht is niet verzonden; de zaak blijft ter beoordeling.",
        "message_filed": ("Het bericht is niet verstuurd maar als bestand klaargezet ({folder}): de instellingen laten berichten als "
                          "bestand schrijven."),
        "not_sent:sign_in": ("De aanmelding bij Microsoft is verlopen: meld u opnieuw aan onder Instellingen, Postvak en AI, en sluit de "
                             "zaak opnieuw af."),
        "not_sent:unreachable": "Het postvak of de mailserver was niet bereikbaar: sluit de zaak later opnieuw af.",
        "not_sent:refused": "Het postvak of de mailserver weigerde het bericht: geef dit door aan de onderzoeker.",
        "not_sent:no_mailbox": ("Er is geen postvak verbonden: verbind een postvak onder Instellingen, Postvak en AI, en sluit de zaak "
                                "opnieuw af."),
        "not_sent:no_password": "Het wachtwoord van de mailserver is niet ingesteld: geef dit door aan de onderzoeker.",
        "not_sent:settings": "De instellingen kunnen nu niet worden gelezen: er is niets verstuurd. Geef dit door aan de onderzoeker.",
        "not_sent:document": "Het document van de zaak kan nu niet worden gelezen: er is niets verstuurd.",
        "not_sent:no_address": ("Er is geen e-mailadres van de leverancier: vul het in onder Instellingen, Leveranciers, en sluit de zaak "
                                "opnieuw af."),
        "not_sent:test_mode": ("Proefstand: een adres van het bericht staat niet bij uw eigen adressen, dus is er niets verzonden. Is het uw "
                               "eigen adres, vul het dan in bij \"Uw eigen adressen in de proefstand\" onder Instellingen, Uw regels, en "
                               "sluit de zaak opnieuw af."),
        "message_unconfirmed": ("Niet zeker of het bericht is verstuurd: het postvak gaf geen bevestiging. Kijk bij Verzonden items. Staat het "
                                "er niet, dan komt de zaak na de wachttijd bij u terug en stelt u de vraag opnieuw."),
        "reply_unread": "Een antwoord bij deze zaak kan nu niet worden gelezen: sluit de zaak zo opnieuw af.",
        "question_open": "Vraag aan de leverancier staat open",
        "decisions_damaged": "De besluiten van deze zaak kunnen niet worden gelezen ({file}).",
        "waiting_hint:po": ("Inkooporder {number} kent de assistent nog niet. Komt die inkooporder uit Exact binnen, dan controleert de "
                            "assistent deze bevestiging vanzelf opnieuw; u hoeft hier niets te besluiten. Blijft zij weg, geef dan de pdf "
                            "van de inkooporder of de e-mail van Exact op het tabblad Bestanden. Is {number} niet een van uw "
                            "inkoopordernummers, besluit dan zelf over deze zaak."),
        "waiting_hint:version": ("Versie {version} van inkooporder {number} kent de assistent nog niet. Komt die versie uit Exact binnen, dan "
                                 "controleert de assistent deze bevestiging vanzelf opnieuw; u hoeft hier niets te besluiten. Blijft zij "
                                 "weg, geef dan de pdf van die versie of de e-mail van Exact op het tabblad Bestanden."),
        "entered_values": ("Sinds deze inkooporder is opgenomen, is in Exact ingevoerd: {changes}. De assistent vergelijkt met deze "
                           "waarden."),
        "entered:price": "regel {line}: prijs {value}",
        "entered:delivery_date": "regel {line}: leverdatum {value}",
        "entered:quantity": "regel {line}: aantal {value}",
        "entered_unread": ("De lijst In Exact invoeren kon niet worden gelezen: de assistent vergelijkt met de inkooporder zoals zij is "
                           "opgenomen."),
        # The reply of a supplier above the decisions (P31, Task 9): the heading, the sender, the attachments, the lines for a reply
        # with no text and for a reply that cannot be read.
        "replies_title_one": "Antwoord van de leverancier",
        "replies_title_many": "{n} antwoorden van de leverancier, het nieuwste eerst",
        "replies_from": "Van",
        "replies_from_unknown": "Van een onbekende afzender",
        "replies_attachments": "Bijlagen",
        "replies_no_text": "Dit antwoord bevat geen tekst.",
        "replies_unreadable": "Een antwoord van de leverancier kan niet worden gelezen ({file}). Kijk in uw postvak.",
        "choose_write": "Kies eerst een schrijfactie.",
        "review_tab": "Beoordelen",
        "hand_tab": "In Exact invoeren",
        "hand_tab_count": "In Exact invoeren ({n})",
        "hand_tab_unread": "In Exact invoeren (?)",
        "hand_intro": "Er is nog geen verbinding met Exact. Voer deze wijzigingen zelf in Exact in en vink aan wat u hebt ingevoerd.",
        "hand_nothing": "Er is niets in te voeren. Nieuwe wijzigingen komen hier vanzelf na een controle of een besluit op Beoordelen.",
        "hand_block_po": "Inkooporder {number} ({supplier})",
        "hand_block_po_alone": "Inkooporder {number}",
        "hand_block_articles": "Artikelprijzen",
        "hand_row:po_line_price": "regel {line} ({item}): prijs {old} → {new}",
        "hand_row:po_line_date": "regel {line} ({item}): leverdatum {old} → {new}",
        "hand_row:po_line_quantity": "regel {line} ({item}): aantal {old} → {new}",
        "hand_row:article_price": "artikel {item}: inkoopprijs {old} → {new}",
        "hand_row:article_price_unrecorded": "artikel {item}: nieuwe inkoopprijs {new} (geen vorige prijs in deze wijziging)",
        "hand_row:article_price_back": "artikel {item}: inkoopprijs {old} terugzetten naar de prijs van daarvoor",
        "hand_unknown": "onbekend",
        "hand_empty": "leeg",
        "hand_copy": "Kopieer {text}",
        "hand_copy:order": "Kopieer {text}, inkoopordernummer",
        "hand_copy:article": "Kopieer {text}, artikelcode",
        "hand_copy:value": "Kopieer {text}, nieuwe waarde",
        "hand_copied": "Gekopieerd: {text}",
        "hand_copy_failed": "Kopiëren is niet gelukt. Typ {text} over in Exact.",
        "hand_copy_done": "Gekopieerd",
        "hand_copy_not_done": "Niet gekopieerd",
        "hand_week": "week {week} ({year}): {first} t/m {last}",
        "hand_week_name": "week {week} ({year})",
        "date_check:in": "{po} valt in {doc}.",
        "date_check:before": "{po} valt niet in {doc}: {days} ervoor.",
        "date_check:after": "{po} valt niet in {doc}: {days} erna.",
        "date_check:day": "{n} dag",
        "date_check:days": "{n} dagen",
        "hand_hint": "Let op: na deze wijziging moet de inkooporder opnieuw gefiatteerd worden.",
        "hand_entered": "Aangevinkte regels zijn ingevoerd",
        "hand_entered_count": "Aangevinkte regels zijn ingevoerd ({n})",
        "hand_dropped": "Aangevinkte regels niet invoeren",
        "hand_dropped_count": "Aangevinkte regels niet invoeren ({n})",
        "hand_block": "Inkooporder of artikelprijzen",
        "hand_block_entered": "Alles hiervan is ingevoerd",
        "hand_pricelist": "Prijslijst",
        "hand_pricelist_entered": "Alle artikelprijzen van deze prijslijst zijn ingevoerd",
        "hand_tick_first": "Vink eerst aan wat u bedoelt.",
        "hand_choose_first": "Kies eerst wat u bedoelt.",
        "hand_entered_one": "1 wijziging genoteerd als ingevoerd in Exact.",
        "hand_entered_many": "{n} wijzigingen genoteerd als ingevoerd in Exact.",
        "hand_dropped_one": "1 wijziging vervalt: de assistent vraagt er niet meer om.",
        "hand_dropped_many": "{n} wijzigingen vervallen: de assistent vraagt er niet meer om.",
        "hand_nothing_noted": ("Er is niets genoteerd: de aangevinkte regels staan niet meer open (al afgehandeld, of vervangen door een "
                               "nieuwere waarde). De lijst is bijgewerkt."),
        "hand_unreadable_one": "1 regel van de lijst kon niet worden gelezen; vernieuw de lijst over een minuut.",
        "hand_unreadable_many": "{n} regels van de lijst konden niet worden gelezen; vernieuw de lijst over een minuut.",
        "hand_put_back_row": "Terugzetten: {row}",
        "hand_exact_shows": "Exact toont nu {value}.",
        "hand_tick_ended": ("U vinkte dit af, maar de inkooporder die daarna binnenkwam toont {value}. Voer de wijziging in Exact in, of "
                            "vink opnieuw af als zij er al in staat."),
        "hand_tick_ended_unfound": ("U vinkte dit af, maar in de inkooporder die daarna binnenkwam is deze regel niet terug te vinden. "
                                    "Kijk in Exact of de wijziging er staat en vink dan opnieuw af, of haal de regel van de lijst."),
        "hand_tick_ended_exact": ("De assistent zette dit in Exact, maar de inkooporder die daarna binnenkwam toont {value}. Voer de "
                                  "wijziging in Exact in, of vink de regel af als zij er al in staat."),
        "hand_tick_ended_unfound_exact": ("De assistent zette dit in Exact, maar in de inkooporder die daarna binnenkwam is deze regel niet "
                                          "terug te vinden. Kijk in Exact of de wijziging er staat en vink de regel dan af, of haal de "
                                          "regel van de lijst."),
        "hand_list_changed": ("De lijst In Exact invoeren kan niet worden gelezen: het bestand is buiten de assistent gewijzigd. Geef dit "
                              "door aan de onderzoeker."),
        "hand_done": "Afgehandeld in de laatste 14 dagen",
        "hand_done_empty": "Nog geen afgehandelde wijzigingen in de laatste 14 dagen. Wijzigingen die u afvinkt of laat vallen, verschijnen hier.",
        "hand_done_ticked": "(door u afgevinkt op {date})",
        "hand_done_seen": "(gezien in versie {n} van de inkooporder)",
        "hand_done_dropped": "(niet ingevoerd, op {date})",
        "hand_done_choice": "Afgehandelde wijziging",
        "hand_reopen": "Weer op de lijst zetten",
        "hand_put_back": "Oude waarde op de lijst zetten",
        "hand_reopened": "De regel staat weer op de lijst.",
        "hand_reopen_seen": ("Deze wijziging heeft de assistent zelf in Exact gezien. Kies Oude waarde op de lijst zetten als de oude waarde "
                             "terug moet."),
        "hand_reopen_not": ("De wijziging komt niet terug op de lijst: er is intussen een andere wijziging voor dezelfde regel of hetzelfde "
                            "artikel."),
        "hand_put_back_listed": ("Nog niet teruggedraaid in Exact. Op de lijst staat nu: {row}. Voer de oude waarde in Exact in en vink de "
                                 "regel af."),
        "hand_put_back_other": ("Let op: {old} is de waarde van de inkooporder zoals de assistent die las; volgens {source} stond er "
                                "{value}. Kijk in Exact welke waarde terug moet."),
        "hand_put_back_source:marks": "de lijst (een eerdere wijziging die is ingevoerd)",
        "hand_put_back_source:look": "de inkooporder zoals de assistent haar het laatst zag",
        "hand_put_back_listed_empty": ("Nog niet teruggedraaid in Exact. Op de lijst staat nu: {row}. Maak het veld in Exact leeg en vink de "
                                       "regel af."),
        "hand_put_back_on_list": "Het terugzetten staat al op de lijst.",
        "hand_put_back_done": "Deze wijziging is al teruggedraaid.",
        "hand_put_back_unknown": "Van dit artikel kent de assistent de oude prijs niet; zet die zelf terug in Exact.",
        "hand_put_back_not_entered": "Deze wijziging is niet ingevoerd; in Exact is er niets terug te draaien.",
        "hand_put_back_cannot": "De assistent kan deze wijziging niet terugdraaien; zet de oude waarde zelf terug in Exact.",
        "hand_confirmations": "Bevestigingen om bij te voegen",
        "hand_confirmation": "{date}: inkooporder {number} ({supplier}), bestand {file}",
        "hand_confirmation_alone": "{date}: inkooporder {number}, bestand {file}",
        "hand_attach_only": "alleen bijvoegen: er staat nog iets open",
        "hand_put_back_newer_open": ("Terugdraaien kan nu niet: er staat een nieuwere wijziging op de lijst, {row}. Laat die eerst vallen; "
                                     "daarna kunt u deze wijziging terugdraaien."),
        "hand_put_back_newer_entered": ("Terugdraaien kan nu niet: er is een nieuwere wijziging ingevoerd, {row}. Draai die eerst terug en "
                                        "vink het terugzetten af; daarna kunt u deze wijziging terugdraaien."),
        "hand_put_back_lost": ("Terugdraaien kan nu niet: het terugzetten zou niet op de lijst komen. Er is niets geschreven; geef dit door "
                               "aan de onderzoeker."),
        "hand_put_back_not_needed": ("Terugdraaien is niet nodig: op de lijst staat al een wijziging naar de oude waarde, {row}. Voer die in "
                                     "Exact in en vink die af."),
        "hand_put_back_newer_never": ("Terugdraaien kan nu niet: er is een nieuwere wijziging ingevoerd, {row}, die de assistent niet kan "
                                      "terugdraaien. Zet de oude waarde zelf terug in Exact."),
        "hand_reopen_put_back": "Deze wijziging is teruggedraaid; zij komt niet terug op de lijst.",
        "hand_done_choose_first": "Kies eerst een wijziging bij Afgehandelde wijziging.",
        "hand_done_seen_export": "(gezien in een export uit Exact)",
        "hand_exact": "Aangevinkte regels in Exact zetten",
        "hand_intro_route": ("De assistent zet alleen iets in Exact als u daarom vraagt. Vink de regels aan en druk op Aangevinkte regels "
                             "in Exact zetten, of voer de wijzigingen zelf in Exact in en vink aan wat u hebt ingevoerd."),
        "hand_exact_written_one": "1 wijziging in Exact gezet.",
        "hand_exact_written_many": "{n} wijzigingen in Exact gezet.",
        "hand_exact_unmarked_one": ("1 wijziging staat in Exact, maar de regel is niet afgevinkt: hij stond niet meer open, of de lijst "
                                    "kon niet worden bijgewerkt. Staat de regel nog op de lijst, vink hem dan zelf af."),
        "hand_exact_unmarked_many": ("{n} wijzigingen staan in Exact, maar de regels zijn niet afgevinkt: zij stonden niet meer open, of "
                                     "de lijst kon niet worden bijgewerkt. Staan de regels nog op de lijst, vink ze dan zelf af."),
        "hand_exact_not_made_one": "1 wijziging is niet in Exact gezet.",
        "hand_exact_not_made_many": "{n} wijzigingen zijn niet in Exact gezet.",
        "hand_exact_unsure_one": "Van 1 wijziging is niet zeker of zij in Exact staat: kijk in Exact en vink de regel af als zij er staat.",
        "hand_exact_unsure_many": "Van {n} wijzigingen is niet zeker of zij in Exact staan: kijk in Exact en vink af wat er staat.",
        "hand_exact_handed_over_one": ("1 wijziging is aan Exact doorgegeven en nog niet verwerkt: kijk later in Exact en vink de regel "
                                       "af als zij er staat."),
        "hand_exact_handed_over_many": ("{n} wijzigingen zijn aan Exact doorgegeven en nog niet verwerkt: kijk later in Exact en vink af "
                                        "wat er staat."),
        "hand_exact_passed_one": ("1 aangevinkte regel is overgeslagen: de assistent zet die niet zelf in Exact. Staat de regel nog op de "
                                  "lijst, handel hem dan zelf af."),
        "hand_exact_passed_many": ("{n} aangevinkte regels zijn overgeslagen: de assistent zet die niet zelf in Exact. Staan de regels "
                                   "nog op de lijst, handel ze dan zelf af."),
        "hand_exact_stop:settings": ("De instellingen kunnen nu niet worden gelezen: de assistent zet niets in Exact. Geef dit door aan "
                                     "de onderzoeker."),
        "hand_exact_stop:test_mode": ("De assistent zet alleen in de proefstand iets in Exact, en dan alleen in het test-Exact; de "
                                      "proefstand staat uit."),
        "hand_exact_stop:live": "De koppeling leidt naar het echte Exact, en daarin zet de assistent niets.",
        "hand_exact_stop:unavailable": ("De koppeling met Exact is nu niet beschikbaar. Probeer het later opnieuw, of voer de wijzigingen "
                                        "zelf in Exact in."),
        "hand_exact_stop:log": ("Het logboek van de koppeling met Exact kan nu niet worden gelezen of geschreven: de assistent zet niets "
                                "in Exact. Geef dit door aan de onderzoeker."),
        "hand_exact_unsure_row": "Niet zeker of dit in Exact staat: kijk in Exact en vink de regel af als het er staat.",
        "hand_exact_handed_over_row": ("Aan Exact doorgegeven en nog niet verwerkt: kijk later in Exact en vink de regel af als het er "
                                       "staat."),
        "hand_done_written": "(door de assistent in Exact gezet op {date})",
        "hand_reopen_written": ("Deze wijziging heeft de assistent zelf in Exact gezet. Kies Oude waarde op de lijst zetten als de oude "
                                "waarde terug moet."),
        "hand_exact_stop:error": ("Er ging iets onverwachts mis: de assistent zet nu niets meer in Exact. Geef dit door aan de "
                                  "onderzoeker."),
        "hand_exact_replaced_one": ("1 wijziging is in Exact gezet, maar intussen staat er een nieuwere wijziging voor dezelfde regel of "
                                    "hetzelfde artikel op de lijst, met een andere waarde: voer die in Exact in of laat die vallen."),
        "hand_exact_replaced_many": ("{n} wijzigingen zijn in Exact gezet, maar intussen staan er nieuwere wijzigingen voor dezelfde "
                                     "regels of artikelen op de lijst, met andere waarden: voer die in Exact in of laat ze vallen."),
        "hand_exact_unticked_row": "De assistent heeft dit in Exact gezet, maar kon de regel niet afvinken: vink hem zelf af.",
        "hand_exact_put_back_hand_row": "Dit terugzetten voert de assistent niet zelf in Exact in: voer het zelf in en vink de regel af.",
        "hand_exact_put_back_other_row": ("Dit terugzetten voert de assistent niet zelf in Exact in. Voordat de assistent de wijziging in "
                                          "Exact zette, stond daar {value}. Kijk in Exact welke waarde terug moet, zet die zelf terug en "
                                          "vink de regel af."),
        "hand_put_back_source:route": "Exact zelf (gelezen voordat de assistent de wijziging erin zette)",
        "hand_exact_put_back_empty_row": ("Dit terugzetten voert de assistent niet zelf in Exact in. Voordat de assistent de wijziging in "
                                          "Exact zette, was dit veld in Exact leeg. Kijk in Exact welke waarde terug moet, zet die zelf "
                                          "terug en vink de regel af."),
        "hand_exact_put_back_unread_row": ("Dit terugzetten voert de assistent niet zelf in Exact in. De koppeling heeft niet gelezen wat "
                                           "er in Exact stond voordat de assistent de wijziging erin zette. Kijk in Exact welke waarde "
                                           "terug moet, zet die zelf terug en vink de regel af."),
        "hand_put_back_other_route_empty": ("Let op: voordat de assistent de wijziging in Exact zette, was dit veld in Exact leeg. Kijk in "
                                            "Exact welke waarde terug moet."),
        "hand_put_back_other_route_unread": ("Let op: de koppeling heeft niet gelezen wat er in Exact stond voordat de assistent de "
                                             "wijziging erin zette. Kijk in Exact welke waarde terug moet."),
        "files_tab": "Bestanden",
        "files_title": "Bestand toevoegen",
        "files_intro": "Kies een inkooporder of orderbevestiging en geef het bestand aan de assistent.",
        "files_intro_export": "Kies een inkooporder, orderbevestiging of export uit Exact en geef het bestand aan de assistent.",
        "files_intro_pictures": ("Geef hier een inkooporder uit Exact (pdf) of een orderbevestiging (pdf, e-mail, of een scan of foto als png, "
                                 "jpeg of tiff); de assistent verwerkt het binnen een minuut."),
        "files_intro_export_pictures": ("Geef hier een inkooporder uit Exact (pdf), een orderbevestiging (pdf, e-mail, of een scan of foto als "
                                        "png, jpeg of tiff) of een export uit Exact (Excel of csv); de assistent verwerkt het binnen een "
                                        "minuut."),
        "files_choose": "Kies een bestand",
        "files_give": "Aan de assistent geven",
        "files_recheck": "Opnieuw controleren",
        "files_duplicate_found": ("Deze bevestiging (inkooporder {number}) is al eerder gecontroleerd. Druk op Opnieuw controleren om een "
                                  "nieuwe zaak te openen zonder andere zaken of besluiten te wissen."),
        "files_duplicate_found_unknown": ("Deze bevestiging is al eerder gecontroleerd (inkoopordernummer onbekend). Druk op Opnieuw "
                                          "controleren om een nieuwe zaak te openen zonder andere zaken of besluiten te wissen."),
        "files_recheck_started": ("Inkooporder {number} wordt opnieuw gecontroleerd. De assistent verwerkt de nieuwe zaak bij de volgende "
                                  "ronde, binnen een minuut; andere zaken en besluiten blijven bewaard."),
        "files_recheck_started_unknown": ("Deze bevestiging wordt opnieuw gecontroleerd. De assistent verwerkt de nieuwe zaak bij de "
                                          "volgende ronde, binnen een minuut; andere zaken en besluiten blijven bewaard."),
        "files_recheck_none": "Kies eerst een bevestiging die al eerder is gecontroleerd.",
        "files_accepted": "{name} staat in de wachtrij. De uitkomst verschijnt na verwerking onder Laatst verwerkt.",
        "files_refused:type": "{name} is niet aangenomen: de assistent leest pdf, png en e-mail (.eml).",
        "files_refused:type_export": ("{name} is niet aangenomen: de assistent leest pdf, png, e-mail (.eml) en een export uit Exact (Excel "
                                      "of csv)."),
        "files_refused:type_pictures": "{name} is niet aangenomen: de assistent leest pdf, png, jpeg, tiff en e-mail (.eml).",
        "files_refused:type_export_pictures": ("{name} is niet aangenomen: de assistent leest pdf, png, jpeg, tiff, e-mail (.eml) en een "
                                               "export uit Exact (Excel of csv)."),
        "files_refused:empty": "{name} is niet aangenomen: het bestand is leeg.",
        "files_refused:export": ("{name} is niet aangenomen: de assistent leest een export uit Exact pas als de kolommen zijn ingesteld "
                                 "onder Instellingen, Koppeling met Exact."),
        "files_choose_first": "Kies eerst een bestand.",
        "files_done": "Laatst verwerkt",
        "files_column:time": "Tijd",
        "files_column:file": "Bestand",
        "files_column:what": "Wat de assistent deed",
        "review_tab_count": "Beoordelen ({n})",
        "chip:review": "Ter beoordeling: {n}",
        "chip:failed": "Mislukt: {n}",
        "chip:copilot_wait": "Wacht op Copilot: {n}",
        "chip:service_wait": "Wacht op {service}: {n}",
        "chip:waiting": "Wacht op leverancier: {n}",
        "chip:closed_itself": "Vanzelf afgesloten: {n}",
        "strip_pass": "Laatste ronde: {time}",
        "strip_mailbox:read": "Postvak gelezen om {last}",
        "strip_mailbox:unread": "Postvak verbonden sinds {since}, nog niet gelezen",
        "strip_mailbox:pending": "Postvak wordt bij de volgende ronde verbonden",
        "strip_mailbox:off": "Geen postvak: de assistent leest de bewaakte map",
        "strip_reader:parser": "Documenten lezen zonder AI",
        "strip_reader:llm": "Documenten lezen met Copilot",
        "strip_reader:azure_openai": "Documenten lezen met Azure OpenAI (verzonnen documenten)",
        "strip_reader:foundry": "Documenten lezen met Foundry (verzonnen documenten)",
        "strip_updated": "Bijgewerkt om {time}",
        "problem:no_pass": "Geen ronde van de assistent sinds {time}",
        "problem:no_pass_ever": "De assistent heeft nog geen ronde gemaakt",
        "problem:stopped": "De assistent staat stil: er staat een STOP-bestand",
        "problem:given_up": "De starter start de assistent niet meer na herhaalde fouten",
        "problem:store": "Aanmelden kan niet: de beveiligde opslag is geweigerd",
        "problem:lapsed": "Postvak niet verbonden: de aanmelding is verlopen",
        "problem:copilot_down_one": "Copilot werkt niet sinds {since}: 1 zaak wacht",
        "problem:copilot_down_many": "Copilot werkt niet sinds {since}: {n} zaken wachten",
        "problem:service_wait_one": ("1 document wacht op {service}: het lezen lukt nu niet. Controleer de sleutel en de velden bij "
                                     "{service} onder Postvak en AI en druk daar op {save}: de pagina test de dienst dan opnieuw en "
                                     "zegt wat er niet klopt. Lukt het daarna nog niet, geef dit dan door aan de onderzoeker."),
        "problem:service_wait_many": ("{n} documenten wachten op {service}: het lezen lukt nu niet. Controleer de sleutel en de velden "
                                      "bij {service} onder Postvak en AI en druk daar op {save}: de pagina test de dienst dan opnieuw "
                                      "en zegt wat er niet klopt. Lukt het daarna nog niet, geef dit dan door aan de onderzoeker."),
        "problem:copilot_refused_one": "Copilot weigerde het document van 1 zaak",
        "problem:copilot_refused_many": "Copilot weigerde de documenten van {n} zaken",
        "act:assistant": "Stand van de assistent openen",
        "act:connections": "Postvak en AI openen",
        "review_all": "Alle zaken van de laatste 7 dagen ({n})",
        "review_all_none": "De laatste 7 dagen is er geen zaak binnengekomen.",
        "all_column:time": "Binnengekomen",
        "all_column:case": "Zaak",
        "all_column:state": "Stand",
        "all_column:todo": "Wat u doet",
        "todo:review": "Kies de zaak in de lijst.",
        "todo:waiting_po": "Niets te doen: de assistent kijkt opnieuw zodra de inkooporder uit Exact binnen is.",
        "todo:failed": "Kies de zaak in de lijst en handel de bevestiging zelf af in Exact.",
        "todo:copilot_wait": "Niets te doen: de assistent probeert het bij de volgende ronde opnieuw.",
        "todo:service_wait": ("Controleer de sleutel en de velden bij {service} onder Postvak en AI; de assistent probeert het bij de "
                              "volgende ronde opnieuw."),
        "todo:reading": "Niets te doen: de assistent leest het document nu.",
        "todo:waiting": "Niets te doen: de zaak komt terug als de leverancier antwoordt of als de wachttijd om is.",
        "todo:closed_changes": "Voer de wijzigingen in Exact in: tabblad In Exact invoeren.",
        "todo:nothing": "Niets te doen.",
        "review_pick": "Kies een zaak in de lijst, of open de oudste.",
        "review_pick_none": "Er wachten geen zaken op uw besluit. Een nieuwe zaak verschijnt hier vanzelf.",
        "review_open_oldest": "Oudste zaak openen",
        "review_open_next": "Volgende zaak openen",
        "review_next_preview": "Volgende in de wachtrij: {case}",
        "review_recheck": "Opnieuw controleren",
        "review_recheck_pick": "Zaak opnieuw controleren",
        "review_recheck_started": ("Inkooporder {number} staat klaar om opnieuw gecontroleerd te worden. De assistent verwerkt de nieuwe zaak "
                                   "bij de volgende ronde, binnen een minuut."),
        "review_recheck_started_unknown": ("De zaak staat klaar om opnieuw gecontroleerd te worden. De assistent verwerkt de nieuwe zaak bij de "
                                           "volgende ronde, binnen een minuut."),
        "review_recheck_pick_first": "Kies eerst een zaak om opnieuw te controleren.",
        "review_recheck_failed": "Opnieuw controleren is niet gelukt: deze zaak kan niet opnieuw worden gecontroleerd.",
        "review_gone": "Inkooporder {po} staat niet meer op de lijst: de zaak is intussen afgesloten of vervangen. Kies een andere zaak.",
        "review_gone_handled": ("Inkooporder {po} staat niet meer op de lijst: de zaak is intussen als afgehandeld genoteerd. Kies een "
                                "andere zaak."),
        "case_failed_look": "mislukt, zelf bekijken",
        "case_failed_handled": "mislukt, door u afgehandeld",
        "failed_notice": ("**De assistent kon deze zaak niet afmaken:** {reason}.{step} Bekijk het document van de leverancier en handel de "
                          "bevestiging zelf af in Exact. Druk daarna op Als afgehandeld noteren; de zaak gaat dan van de lijst."),
        "failed_step": "Het ging mis tijdens {step}.",
        "handled_go": "Als afgehandeld noteren",
        "handled_done": "Inkooporder {po} staat als door u afgehandeld genoteerd en staat niet meer op de lijst.",
        "chip:look": "Zelf bekijken: {n}",
        "todo:look": "Kies het document in de lijst, bekijk het en handel het zelf af.",
        "item_name": "Document {file}",
        "item_label": "Document {file}: zelf bekijken, {time}",
        "item_label_handled": "Document {file}: door u afgehandeld, {time}",
        "item_notice": ("**De assistent kon dit document niet plaatsen:** {reason}. Bekijk het document en handel het zelf af in Exact. "
                        "Druk daarna op Als afgehandeld noteren; het document gaat dan van de lijst."),
        "item_missing": "Het document staat niet meer op deze pc: zoek het in uw postvak, in de e-mail van {time}.",
        "item_handled_done": "Het document {file} staat als door u afgehandeld genoteerd en staat niet meer op de lijst.",
        "item_gone": "Het document {file} staat niet meer op de lijst: het is intussen als afgehandeld genoteerd. Kies een andere zaak.",
        "place_choice": "Bij welke inkooporder hoort dit?",
        "place_info": ("De assistent zet de meest waarschijnlijke inkooporders bovenaan. U kunt ook het nummer typen van een "
                       "inkooporder die de assistent kent."),
        "place_go": "Als bevestiging bij deze inkooporder openen",
        "place_option": "Inkooporder {po} ({supplier})",
        "place_option_bare": "Inkooporder {po}",
        "place_reason_line": "{option}: {why}",
        "place_reasons_title": "Waarom de assistent deze inkooporders noemt:",
        "place_why:number": "het nummer van deze inkooporder staat in het document of de e-mail",
        "place_why:number_codes": ("het nummer van deze inkooporder staat in het document of de e-mail, en {count} van haar "
                                   "artikelcodes staan op het document"),
        "place_why:codes": "{count} van de {total} artikelcodes staan op het document",
        "place_why:sender": "de afzender is de leverancier van deze inkooporder",
        "place_why:sender_one": ("de afzender is de leverancier van deze inkooporder, en het totaal of het aantal regels komt overeen "
                                 "met het document"),
        "place_why:sender_two": ("de afzender is de leverancier van deze inkooporder, en het totaal en het aantal regels komen "
                                 "overeen met het document"),
        "place_warn:order": "**Let op:** het document noemt een andere inkooporder: {names}.",
        "place_warn:sender": "**Let op:** de afzender hoort bij leverancier {names}, deze inkooporder is van {supplier}.",
        "place_warn:document": "**Let op:** het document noemt leverancier {names}, deze inkooporder is van {supplier}.",
        "place_none": "Kies eerst een inkooporder, of typ het nummer van een inkooporder die de assistent kent.",
        "place_unknown": ("De assistent kent inkooporder {po} niet: kies een andere, of typ het nummer van een inkooporder die de "
                          "assistent kent."),
        "place_scan_failed": ("De tekstherkenning (OCR) van dit document is mislukt, dus het is niet geopend: de assistent zou een scan lezen "
                              "zonder te kunnen controleren wat hij leest. Probeer het later opnieuw, of bekijk het document zelf."),
        "place_done": ("Het document {file} is geopend als bevestiging bij inkooporder {po}. De assistent leest het bij de volgende "
                       "ronde en legt de zaak dan aan u voor. Het document staat niet meer op de lijst."),
        "files_now": "{label}. Nu: {state}.",
        "files_now:failed": "mislukt",
        "files_now:handled": "mislukt, door u afgehandeld",
        "files_now:waiting": "wacht op de leverancier",
        "files_now:closed_itself": "vanzelf afgesloten",
        "files_now:closed_by_you": "door u afgesloten",
        "files_now:copilot_wait": "wacht op Copilot",
        "files_now:service_wait": "wacht op {service}",
        "files_now:reading": "wordt gelezen",
        "documents": "Documenten",
        "record": "Vergelijking",
        "undo_title": "Een schrijfactie ongedaan maken",
        "empty:flags": "Geen afwijkingen in deze zaak.",
        "empty:uncompared": "Alles in deze zaak kon worden vergeleken.",
        "empty:matches": "Geen overeenkomsten in deze zaak.",
        "source_po": "Gelezen op de inkooporder",
        "source_doc": "Gelezen bij de leverancier",
        "source_place": "pagina {page}, tekstregel {line}",
        "basis:title": "Prijseenheid per {basis}{converted}, gelezen in een kolomtitel of de tekst van het document",
        "basis:amount": "Prijseenheid per {basis}{converted}, afgeleid uit het regelbedrag",
        "basis:assumed": "Prijseenheid aangenomen: per {basis}{converted}; de assistent vond er geen op de regel, in de kolomtitel of in het regelbedrag",
        "basis:doubt_amount": "Het regelbedrag past bij prijseenheid per {other}, maar de lezing gaf per {basis}",
        "basis:doubt_title": "De kolomtitel noemt prijseenheid per {other}, maar de lezing gaf per {basis}",
        "basis:converted": ", omgerekend naar per {po} zoals de inkooporder",
        "basis:elsewhere_one": ("1 prijs buiten de punten hierboven is vergeleken met een prijseenheid die niet op de regel stond (uit een "
                                "kolomtitel of de tekst, uit het regelbedrag of aangenomen per 1). De kolom Reden onder \"Vergelijking\" "
                                "zegt welke en hoe."),
        "basis:elsewhere_many": ("{n} prijzen buiten de punten hierboven zijn vergeleken met een prijseenheid die niet op hun regel stond "
                                 "(uit een kolomtitel of de tekst, uit het regelbedrag of aangenomen per 1). De kolom Reden onder "
                                 "\"Vergelijking\" zegt welke en hoe."),
        "scan:read": "De waarde van de leverancier is gelezen uit een scan",
        "scan:refused": "De waarde van de leverancier is gelezen uit een scan, maar niet bevestigd door tekstherkenning (OCR)",
        "scan:unproven": "De waarde van de leverancier is gelezen uit een scan, maar kon niet worden gecontroleerd",
        "scan:both": "OCR: {ocr}, gelezen: {read}",
        "scan:both_line": "OCR-regel: {line}; gelezen: {read}",
        "scan:unsure": "OCR was niet zeker van deze regel ({confidence}%)",
        "scan_value:unit_price": "Prijs",
        "scan_value:net_price": "Nettoprijs",
        "scan_value:discount_pct": "Korting",
        "scan_value:price_basis": "Prijseenheid",
        "scan_value:quantity": "Hoeveelheid",
        "scan_value:unit": "Eenheid",
        "scan_value:delivery_date": "Leverdatum",
        "scan_value:item_code": "Artikelcode",
        "pack:converted": "{printed} × {count} = {quantity} {unit}, omgerekend met de verpakking op regel {line} ({pack})",
        "pack:converted_bare": "{printed} × {count} = {quantity} {unit}, omgerekend met de verpakking ({pack})",
        "pack:left": "Niet omgerekend met de verpakking op regel {line} ({pack}): {reason}",
        "pack:left_bare": "Niet omgerekend met de verpakking ({pack}): {reason}",
        "pack_word:box": "doos",
        "pack_word:pack": "verpakking",
        "pack_decimals_one": "decimaal",
        "pack_decimals_many": "decimalen",
        "pack_reason:count": "het aantal van de verpakking, {count}, is geen heel getal boven nul",
        "pack_reason:per_piece": ("een prijs van de regel staat per stuk ({named}), dus delen door de verpakking zou de verpakking twee keer "
                                  "tellen"),
        "pack_reason:no_quantity": "de regel noemt geen hoeveelheid die kan worden omgerekend",
        "pack_reason:fraction": "{quantity} {pack} van {count} is {pieces} stuks, wat geen heel aantal stuks is",
        "pack_reason:inexact": ("de {label} {price} per {pack} gedeeld door {count} is geen exacte prijs per stuk met {places} {decimals}, de "
                                "precisie van de prijs op de inkooporder, en de assistent rondt nooit een prijs af"),
        "pack_reason:label_unit_price": "prijs per eenheid",
        "pack_reason:label_net_price": "nettoprijs",
        "pack_reason:doubt": "de verpakking is in twijfel: {doubt}",
        "pack_doubt:unread": "de verpakking {count} {pack} komt niet overeen met haar tekst {text}",
        "pack_doubt:no_source": "de verpakking heeft geen bron",
        "pack_doubt:no_text": "het document heeft geen tekst om de verpakking tegen te controleren",
        "pack_doubt:not_there": "de tekst van de verpakking {text} staat niet op de regel die haar bron noemt (pagina {page}, regel {line})",
        "pack_doubt:also": "de regel noemt ook {other}, niet {given}",
        "pack_doubt:two_on_line": "de regel noemt twee verpakkingen voor de {pack}: {first} en {second}",
        "pack_doubt:two_in_document": ("het document noemt twee verpakkingen voor de {pack}: {first} (pagina {page1}, regel {line1}) en {second} "
                                       "(pagina {page2}, regel {line2})"),
        "pack_doubt:recognition": ("de verpakking {text} staat op een regel die alleen de tekstherkenning heeft gelezen (pagina {page}, regel {line}), "
                                   "en de AI-dienst gaf haar niet voor deze regel"),
        "pack_doubt:line_against_document": "de regel noemt {given} en het document noemt {other} (pagina {page}, regel {line})",
        "pack_doubt:document_against_line": "het document noemt {other} (pagina {page}, regel {line}), maar regel {id} noemt {given}",
        "pack_doubt:two_for_article": "twee verpakkingen voor artikel {code}: {first} op regel {id1} en {second} op regel {id2}",
        "pack_doubt:amount": ("het regelbedrag {amount} is niet de hoeveelheid {quantity} maal de prijs {price} (dat is {expected}), dus de hoeveelheid "
                              "of de prijs staat misschien niet per {pack}"),
        "total:proven": "bewezen met het regelbedrag {amount}",
        "row_saved": "Opgeslagen.",
        "row_left_one": "Nog 1 punt te besluiten.",
        "row_left_many": "Nog {n} punten te besluiten.",
        "row_all_decided": "Alles is besloten: u kunt de zaak afsluiten.",
        "row_open": "Dit punt blijft open: bij afsluiten blijft de zaak ter beoordeling.",
        "row_asks": "Bij afsluiten gaat er een vraag naar {supplier}.",
        "row_asks_sender": "Bij afsluiten gaat er een vraag naar {supplier}, aan de afzender van de e-mail met de bevestiging.",
        "row_asks_no_address": ("Van {supplier} is geen e-mailadres bekend: vul het in onder Instellingen, Leveranciers, anders gaat de "
                                "vraag niet weg."),
        "row_asks_as_file": "Verzenden staat op Bestanden: de vraag wordt als bestand bewaard en niet verzonden.",
        "row_asks_unrouted:no_mailbox": ("Er is geen postvak verbonden: verbind een postvak onder Instellingen, Postvak en AI, anders gaat "
                                         "de vraag bij afsluiten niet weg."),
        "row_asks_unrouted:no_password": ("Het wachtwoord van de mailserver is niet ingesteld: de vraag gaat bij afsluiten niet weg. Geef "
                                          "dit door aan de onderzoeker."),
        "row_asks_unrouted:settings": ("De instellingen kunnen nu niet worden gelezen: de vraag gaat bij afsluiten niet weg. Geef dit door "
                                       "aan de onderzoeker."),
        "row_asks_unrouted:sign_in": ("U bent niet aangemeld bij Microsoft: meld u aan onder Instellingen, Postvak en AI, anders gaat de "
                                      "vraag bij afsluiten niet weg."),
        "row_asks_unrouted:store": ("De beveiligde opslag van de aanmelding op deze pc is geweigerd: de vraag gaat bij afsluiten niet weg. "
                                    "Onder Instellingen, Postvak en AI, staat waarom en wat u kunt doen."),
        "row_asks_unrouted:test_mode": ("Proefstand: een adres van deze vraag, van de leverancier of van de kopie aan u, staat niet bij uw "
                                        "eigen adressen: de vraag gaat bij afsluiten niet weg. Is het uw eigen adres, vul het dan in onder "
                                        "Instellingen, Uw regels."),
        "files_outcome:po": "Inkooporder {number} opgenomen (versie {version})",
        "files_from_orders": "(uit de map voor inkooporders)",
        "files_outcome:export": "Export uit Exact opgenomen: {n} inkooporders, waarvan {m} nieuw of gewijzigd",
        "files_outcome:export_one": "Export uit Exact opgenomen: 1 inkooporder, waarvan {m} nieuw of gewijzigd",
        "files_outcome:case": "Zaak geopend voor inkooporder {number}",
        "files_outcome:case_unknown": "Zaak geopend, inkooporder onbekend",
        "files_outcome:guess": "Zaak geopend voor inkooporder {number}, afgeleid: kijk de zaak na",
        "files_outcome:answer": "Antwoord van een leverancier bij de zaak gelegd",
        "files_outcome:bounce": "Een bericht van de assistent kwam terug als onbestelbaar: bij de zaak gelegd",
        "files_outcome:auto": "Automatisch antwoord (bijvoorbeeld een afwezigheidsmelding) bij de zaak gelegd",
        "files_outcome:own": "Uw eigen bericht bij de zaak gelegd; dit telt niet als antwoord van de leverancier",
        "files_outcome:set_aside": "Na {n} dagen nog niet gelezen: de assistent probeert dit bestand niet meer",
        "files_outcome:recheck": "Inkooporder {number} is binnen: de wachtende zaak is opnieuw gecontroleerd",
        "files_outcome:recheck_manual": "Opnieuw ter controle aangeboden voor inkooporder {number}",
        "files_outcome:recheck_manual_unknown": "Opnieuw ter controle aangeboden (inkoopordernummer onbekend)",
        "files_outcome:unread": "Scan zonder leesbare tekst: de assistent kon dit document niet lezen; bekijk het zelf",
        "files_skipped:duplicate": "Al eerder ontvangen: niets gedaan",
        "files_skipped:class": "Herkend als {kind}: geen inkooporder of orderbevestiging, niets gedaan",
        "files_skipped:class_ocr": ("Herkend als {kind}, aan de woorden die tekstherkenning (OCR) uit de scan las: geen inkooporder of "
                                    "orderbevestiging, niets gedaan"),
        "files_skipped:class_decider": "Door de assistent gekozen als {kind}: geen inkooporder of orderbevestiging, niets gedaan",
        "files_class:packing_slip": "een pakbon",
        "files_class:invoice": "een factuur",
        "files_class:quotation": "een offerte",
        "files_class:other": "een ander soort document",
        "files_skipped:type": "Dit soort bestand leest de assistent niet",
        "files_skipped:numbers": "Meer dan een inkoopordernummer gevonden: bekijk dit document zelf",
        "files_skipped:scan": "Scan zonder leesbare tekst: bekijk dit document zelf",
        "files_skipped:scan_number": "Scan met een inkoopordernummer zonder artikelcode van die order: bekijk dit document zelf",
        "files_skipped:scan_supplier": "Scan met een inkooporder van een andere leverancier dan de afzender: bekijk dit document zelf",
        "files_skipped:scan_unfirm": "Scan met een inkoopordernummer dat de assistent niet zeker kon lezen: bekijk dit document zelf",
        "files_skipped:scan_pages": "Te veel gescande pagina's om te lezen: bekijk dit document zelf",
        "files_skipped:no_attachment": "E-mail zonder bijlage: niets gedaan",
        "files_skipped:not_an_export": "Een rekenblad zonder de kolomtitels van de export: niets gedaan",
        "files_skipped:tryout": "Proefdocument buiten de proefstand: niets gedaan",
        "files_skipped:no_order_lines": "Export uit Exact zonder orderregels: niets gedaan",
        "files_skipped:other": "Overgeslagen: niets gedaan",
        "files_error": ("Kon niet worden gelezen. Is het een inkooporder uit Exact, controleer dan de opmaak onder Instellingen, Koppeling "
                        "met Exact."),
        "files_error:no_po_number": "Export uit Exact niet opgenomen: een rij heeft een artikelcode maar geen inkoopordernummer",
        "files_error:columns": "Export uit Exact niet opgenomen: de kolommen van dit bestand zijn anders dan ingesteld",
        "files_error:cells": ("Export uit Exact niet opgenomen: een rij heeft een ander aantal cellen dan de rij met kolomtitels. Sla het "
                              "bestand op als Excel-bestand (.xlsx) en geef het opnieuw."),
        "files_error:sheets": ("Export uit Exact niet opgenomen: het Excel-bestand heeft meer dan één werkblad met gegevens. Sla het werkblad "
                               "met de orderregels op als een eigen bestand en geef dat."),
        "files_error:hidden_sheet": ("Export uit Exact niet opgenomen: het Excel-bestand heeft alleen gegevens op een verborgen werkblad. Maak "
                                     "het werkblad zichtbaar en geef het bestand opnieuw."),
        "files_error:export": "Export uit Exact niet opgenomen: controleer de kolommen onder Instellingen, Koppeling met Exact.",
        "files_error:version": "Inkooporder niet opgenomen: de assistent heeft deze versie al uit een ander bestand",
        "pricelist_tab": "Prijslijst",
        "pricelist_unset": ("De kolommen van de export van de artikelen zijn nog niet ingesteld. Dat gebeurt bij de installatie: Instellingen, "
                            "Koppeling met Exact, deel 3."),
        "pricelist_intro": ("Vergelijk hier een prijslijst met uw inkoopprijzen uit Exact en zet de wijzigingen op de lijst In Exact invoeren; zolang "
                            "er geen verbinding met Exact is, verandert de assistent daar zelf niets."),
        "pricelist_supplier": "Leverancier",
        "pricelist_supplier_help": "Kies de leverancier, of typ de naam bij een nieuwe leverancier.",
        "pricelist_state": "Inkoopprijzen van {supplier} opgenomen op {time} uit {file}: {articles}.",
        "pricelist_state_none": ("Van {supplier} zijn nog geen inkoopprijzen opgenomen. Geef eerst de export van de artikelen van deze "
                                 "leverancier uit Exact."),
        "pricelist_choose_supplier": "Kies eerst een leverancier.",
        "pricelist_stored_unreadable": "De opgenomen inkoopprijzen kunnen niet worden gelezen. Geef de export van de artikelen opnieuw.",
        "pricelist_export": "Export van de artikelen uit Exact (Excel of csv)",
        "pricelist_file_prices": "Inkoopprijzen opnemen",
        "pricelist_remove": "Inkoopprijzen van deze leverancier weghalen",
        "pricelist_removed": ("De opgenomen inkoopprijzen van {supplier} zijn weggehaald. Wat al op de lijst In Exact invoeren staat, blijft "
                              "staan."),
        "pricelist_filed": "Inkoopprijzen van {supplier} opgenomen: {articles}; {passed}.",
        "pricelist_filed_suppliers": "Inkoopprijzen opgenomen van {m} leveranciers: {articles}; {passed}.",
        "pricelist_articles_one": "1 artikel",
        "pricelist_articles_many": "{n} artikelen",
        "pricelist_passed_one": "1 rij overgeslagen",
        "pricelist_passed_many": "{k} rijen overgeslagen",
        "pricelist_refused:type": "{name} is niet aangenomen: de assistent leest hier Excel (.xlsx) en csv.",
        "pricelist_refused:columns": ("De kolommen van dit bestand zijn anders dan ingesteld: controleer Instellingen, Koppeling met Exact, "
                                      "deel 3."),
        "pricelist_refused:supplier": "Kies eerst de leverancier van wie deze artikelen zijn.",
        "pricelist_refused:name": "De naam van de leverancier is te lang of bevat tekens die niet in een naam horen.",
        "pricelist_refused:name_row": ("In rij {row} van de export staat bij de leverancier een naam die te lang is of tekens bevat die niet "
                                       "in een naam horen. Er is niets opgenomen."),
        "pricelist_refused:no_article": ("Deze export gaf geen artikel: geen rij heeft een artikelcode en een prijs die te lezen is. Er is "
                                         "niets opgenomen."),
        "pricelist_refused:heading": ("De kolomtitels moeten in de eerste rij van het bestand staan: haal de regels erboven weg en geef het "
                                      "bestand opnieuw."),
        "pricelist_list": "Prijslijst (Excel, csv of pdf)",
        "pricelist_column:item_code": "Kolom met de artikelcode",
        "pricelist_column:price": "Kolom met de prijs",
        "pricelist_column:basis": "Kolom met de prijs per (mag leeg)",
        "pricelist_column:valid_from": "Geldig vanaf (mag leeg)",
        "pricelist_column:valid_to": "Geldig tot (mag leeg)",
        "pricelist_columns_hint": ("Heeft de lijst een kolom voor waar de prijs per geldt (per 100, per doos), wijs die dan aan: anders "
                                   "leest de assistent elke prijs als een prijs per stuk."),
        "pricelist_problem:price": "Kies de kolom met de prijs.",
        "pricelist_view": "Bekijken",
        "pricelist_table_empty": "Nog geen prijslijst bekeken. Kies een prijslijst, wijs de kolommen aan en druk op Bekijken.",
        "pricelist_carry_out": "Op de lijst In Exact invoeren zetten",
        "pricelist_header:article": "Artikel",
        "pricelist_header:current": "Inkoopprijs in Exact",
        "pricelist_header:list": "Prijs op de lijst",
        "pricelist_header:outcome": "Uitkomst",
        "pricelist_outcome:changes": "prijs verandert",
        "pricelist_outcome:unchanged": "ongewijzigd",
        "pricelist_outcome:unknown_article": "artikel niet bekend in Exact",
        "pricelist_outcome:unreadable_price": "prijs niet te lezen",
        "pricelist_outcome:other_basis": "prijs per ander aantal: niet vergeleken",
        "pricelist_outcome:not_yet_valid": "nog niet geldig",
        "pricelist_outcome:expired": "verlopen",
        "pricelist_outcome:duplicate": "dubbele rij",
        "pricelist_outcome:no_item_code": "geen artikelcode",
        "pricelist_outcome:unreadable_valid_from": "geldig vanaf niet te lezen",
        "pricelist_outcome:unreadable_valid_to": "geldig tot niet te lezen",
        "pricelist_outcome:failed": "niet gelukt",
        "pricelist_outcome:shared": "ook bij leverancier {name}: voer deze prijs zelf in Exact in",
        "pricelist_shared_more": "{names} en nog {n}",
        "pricelist_outcome:differs": "wijkt sterk af: controleer de kolom \"prijs per\"",
        "pricelist_outcome:ticked": "al afgevinkt op de lijst In Exact invoeren",
        "pricelist_outcome:dropped": "van de lijst gehaald: zet de regel daar terug als de prijs toch moet worden ingevoerd",
        "pricelist_row": "rij {n}",
        "pricelist_counts": "{changes}, {same}, {passed}.",
        "pricelist_changes_one": "1 prijs verandert",
        "pricelist_changes_many": "{a} prijzen veranderen",
        "pricelist_same_one": "1 blijft gelijk",
        "pricelist_same_many": "{b} blijven gelijk",
        "pricelist_carried_one": "1 prijswijziging staat op de lijst In Exact invoeren.",
        "pricelist_carried_many": "{n} prijswijzigingen staan op de lijst In Exact invoeren.",
        "pricelist_expired": "Sommige rijen zijn verlopen: vraag de leverancier om een actuele lijst.",
        "pricelist_changed": "De gegevens zijn veranderd sinds u de lijst bekeek. Bekijk de lijst opnieuw.",
        "pricelist_differs": ("Een prijs die meer dan drie keer zo hoog of zo laag is, zet de assistent niet op de lijst: controleer de "
                              "lijst, en voer een echte wijziging zelf in Exact in."),
        "pricelist_unknown_one": ("1 artikel van deze lijst is niet bekend in Exact: {articles}. Kijk in Exact of het er al staat, "
                                  "bijvoorbeeld bij een andere leverancier; is het nieuw, maak het dan zelf aan."),
        "pricelist_unknown_many": ("{n} artikelen van deze lijst zijn niet bekend in Exact: {articles}. Kijk in Exact of ze er al staan, "
                                   "bijvoorbeeld bij een andere leverancier; zijn ze nieuw, maak ze dan zelf aan."),
        "pricelist_unknown_more": "{articles} en nog {n}",
        "pricelist_older": ("Let op: voor {articles} staat op de lijst In Exact invoeren nog de prijs van een eerdere prijslijst van deze "
                            "leverancier. Deze lijst vraagt een andere prijs, die de assistent niet op de lijst zet: haal die regel daar van "
                            "de lijst en voer de goede prijs zelf in Exact in."),
        "pricelist_not_prepared": "Niet op de lijst gezet: {articles}. Bekijk de lijst opnieuw om het nog eens te proberen.",
        "pricelist_columns_lost": "De kolommen van deze lijst konden niet worden bewaard: wijs ze de volgende keer opnieuw aan.",
        "pricelist_log_lost": ("De assistent kon deze wijzigingen niet in zijn eigen logboek van de prijslijst schrijven en kan ze daardoor "
                               "later niet zelf terugzetten: geef dit door aan de onderzoeker."),
        "pricelist_record_lost": "De vergelijking kon niet worden bewaard; de wijzigingen staan wel op de lijst In Exact invoeren.",
        "pricelist_record_to_enter": ("**Nog in Exact in te voeren.** {lists}. Voer deze prijzen in Exact in en vink ze af op het tabblad In "
                                      "Exact invoeren."),
        "pricelist_record_list": "{supplier}, {file} ({time}): {prices}",
        "pricelist_record_list_unnamed": "{supplier} ({time}): {prices}",
        "pricelist_record_prices_one": "1 prijs",
        "pricelist_record_prices_many": "{n} prijzen",
        "pricelist_record_without": "**Geen nieuwe prijslijst in {year}.** {suppliers}.",
        "pricelist_record_last": "{supplier} (laatste op {day})",
        "pricelist_record_never": "{supplier} (nog geen prijslijst)",
        "pricelist_record_all": "**Prijslijsten in {year}.** Van elke leverancier met inkoopprijzen is dit jaar een prijslijst op de lijst gezet.",
        "pricelist_record_saved": "**Bewaarde vergelijkingen.** {comparisons}.",
        "pricelist_record_saved_one": "{time} {supplier}, {file}, prijskolom \"{column}\": {prices} op de lijst, bewaard als {table}",
        "pricelist_tier": ("Prijskolom van {supplier}: \"{column}\", gekozen bij de laatste prijslijst die op de lijst In Exact invoeren is "
                           "gezet. Heeft een lijst meer prijskolommen, zoals per klantniveau, dan vergelijkt de assistent alleen de kolom die bij "
                           "Kolom met de prijs staat."),
        "pricelist_tier_none": ("Heeft de lijst meer prijskolommen, zoals per klantniveau, kies dan bij Kolom met de prijs de kolom die voor u "
                                "geldt. De assistent onthoudt die keuze voor deze leverancier zodra u de lijst op de lijst In Exact invoeren zet."),
        "settings_tab": "Instellingen",
        "settings_share": "Niet beschikbaar op een openbare link",
        "settings_no_file": "Niet beschikbaar: de pagina is gestart zonder instellingenbestand",
        "settings_intro": ("Met een aanmelding bij Microsoft leest de assistent zelf een map van het postvak en verstuurt hij zijn e-mails "
                           "vanuit dat postvak. Zonder aanmelding werkt hij met de bewaakte map."),
        "settings_tenant": "Map-id (tenant)",
        "settings_client": "Toepassings-id (client)",
        "settings_sign_in": "Aanmelden bij Microsoft",
        "settings_sign_in_code": "Aanmelden met een code",
        "settings_browser_note": ("Aanmelden bij Microsoft opent een browservenster met de aanmeldpagina van Microsoft op de pc waar deze "
                                  "pagina draait. Opent er geen venster, kies dan Aanmelden met een code."),
        "settings_waiting": ("Er opent nu een venster van Microsoft: meld u daar aan. Deze pagina wacht er hoogstens vijf minuten op; "
                             "een tweede druk op de knop wacht tot dan."),
        "settings_browser_timeout": ("Er is binnen vijf minuten niet aangemeld. Opende er geen venster, kies dan Aanmelden met een "
                                     "code."),
        "settings_code": "Ga naar {address} en voer de code {code} in. Deze pagina wacht tot de aanmelding klaar is.",
        "settings_signed_in": "Aangemeld als {account}",
        "settings_not_signed_in": "Niet aangemeld",
        "settings_lapsed": "Aanmelding van {account} verlopen: meld u opnieuw aan",
        "settings_store_refused": "De beveiligde opslag op deze pc is geweigerd",
        "hand_new_rows_one": "Er is 1 nieuwe wijziging bijgekomen: druk op Lijst vernieuwen.",
        "hand_new_rows_many": "Er zijn {n} nieuwe wijzigingen bijgekomen: druk op Lijst vernieuwen.",
        "hand_confirmations_one": "1 bevestiging van de laatste 7 dagen: voeg haar in Exact bij en zet de status op Bevestigd.",
        "hand_confirmations_many": "{n} bevestigingen van de laatste 7 dagen: voeg ze in Exact bij en zet de status op Bevestigd.",
        "hand_confirmations_tryouts_only": "Er is niets om bij te voegen: hieronder staan alleen proefdocumenten.",
        "hand_confirmation_tryout": "(proefdocument: niet bijvoegen)",
        "pricelist_remove_ask": ("De {n} opgeslagen inkoopprijzen van {supplier} worden weggehaald. De lijst In Exact invoeren blijft zoals "
                                 "hij is."),
        "pricelist_remove_ask_one": ("De opgeslagen inkoopprijs van {supplier} wordt weggehaald. De lijst In Exact invoeren blijft zoals hij "
                                     "is."),
        "pricelist_remove_yes": "Ja, weghalen",
        "pricelist_remove_no": "Niet weghalen",
        "pricelist_remove_changed": "Er is niets weggehaald: de gekozen leverancier komt niet overeen met de vraag. Druk opnieuw op weghalen.",
        "files_empty": "Nog geen bestanden verwerkt. Wat de assistent met een bestand doet, komt hier vanzelf.",
        "mail_step:ids": "1. Gegevens van de app-registratie",
        "mail_step:sign_in": "2. Aanmelden bij Microsoft",
        "mail_step:mailbox": "3. Map van het postvak",
        "mail_step:send": "4. Verzenden",
        "mail_step:read": "5. Documenten lezen",
        "settings_store_refused_git": ("Aanmelden kan niet: de beveiligde opslag van de aanmelding ({store}) ligt binnen een map met "
                                       "versiebeheer, want in {work_tree} staat een map .git. Staat die map .git daar per ongeluk, "
                                       "verplaats hem dan naar een andere plek en druk opnieuw op Aanmelden bij Microsoft. Hebt u die "
                                       "map .git nodig, geef dit dan door aan de onderzoeker."),
        "settings_store_refused_kind": ("Aanmelden kan niet: de beveiligde opslag van de aanmelding ({store}) is gemaakt door een andere "
                                        "Windows-gebruiker of in een ander soort sessie. Start de pagina en de assistent als dezelfde "
                                        "gebruiker, of geef dit door aan de onderzoeker."),
        "settings_store_refused_see": "Aanmelden kan niet: onder stap 2, Aanmelden bij Microsoft, staat waarom.",
        "not_sent:store": ("De beveiligde opslag van de aanmelding op deze pc is geweigerd: er is niets verzonden. Onder Instellingen, "
                           "Postvak en AI, staat waarom en wat u kunt doen; sluit de zaak daarna opnieuw af."),
        "reader_state:parser": "De assistent leest documenten nu zonder AI.",
        "reader_state:llm": "De assistent leest documenten nu met Copilot.",
        "reader_state:azure_openai": "De assistent leest documenten nu met Azure OpenAI (verzonnen documenten).",
        "reader_state:foundry": "De assistent leest documenten nu met Foundry (verzonnen documenten).",
        "reader_state:no_key": ("Er is geen sleutel van {service} opgeslagen, en zonder sleutel kan de assistent er niet mee lezen. Typ "
                                "de sleutel in het veld \"{field}\" en druk op {save}, of kies \"{parser}\" onder {choice}."),
        "reader_state:down": ("De assistent leest documenten nu met Copilot, maar Copilot werkt niet sinds {since} ({cause}); wachtende "
                              "zaken: {n}."),
        "reader_state:refused": ("De assistent leest documenten nu met Copilot, maar Copilot weigert documenten. Mislukt in de laatste 7 "
                                 "dagen: {n}."),
        "reader_state:refused_none": "De assistent leest documenten nu met Copilot, maar Copilot weigert documenten.",
        "copilot_cause:code": "code {code}",
        "copilot_cause:sign_in": "aanmelding voor Copilot verlopen",
        "copilot_cause:unreachable": "niet bereikbaar",
        "copilot_cause:other": "geen bruikbaar antwoord",
        "settings_ai_switched": ("Opgeslagen. Copilot antwoordde op de test; de assistent leest documenten vanaf de volgende ronde met "
                                 "Copilot, binnen een minuut."),
        "settings_ai_switch_refused": "Niet opgeslagen: Copilot gaf geen antwoord op de test ({cause}). {kept} {hint}",
        "settings_ai_kept:parser": "De assistent blijft lezen zonder AI.",
        "settings_ai_kept": "De assistent blijft lezen met {reader}.",
        "copilot_hint:400": ("Een 400 komt meestal doordat het account geen licentie voor Microsoft 365 Copilot heeft, of doordat het een "
                             "persoonlijk Microsoft-account is. Copilot werkt alleen met een werkaccount met die licentie."),
        "copilot_hint:401": "Druk eerst op Aanmelden voor Copilot en kies daarna opnieuw Copilot.",
        "copilot_hint:403": ("De app-registratie mist een machtiging of de toestemming van een beheerder: zie wat Copilot nodig heeft, bij "
                             "deze stap."),
        "copilot_hint:other": "Probeer het later opnieuw.",
        "settings_section:rules": "Uw regels",
        "settings_section:suppliers": "Leveranciers",
        "settings_section:assistant": "Stand van de assistent",
        "assistant_pass": "Laatste ronde: {time}.",
        "assistant_pass_old": ("De assistent heeft sinds {time} geen ronde gemaakt. Zolang hij stilstaat, komt er niets binnen. Start de "
                               "Inkoopassistent opnieuw, of geef dit door aan de onderzoeker."),
        "assistant_pass_none": "De assistent heeft nog geen ronde gemaakt. Start de Inkoopassistent, of geef dit door aan de onderzoeker.",
        "assistant_launcher_on_one": "De starter draait sinds {since}; de assistent is 1 keer gestart.",
        "assistant_launcher_on_many": "De starter draait sinds {since}; de assistent is {n} keer gestart.",
        "assistant_launcher_off": "De starter draait niet: de assistent is met de hand gestart, of staat stil.",
        "assistant_stop": "Er staat een STOP-bestand: de assistent begint geen nieuwe ronde tot het weg is.",
        "assistant_given_up": ("De starter start de assistent niet meer: hij stopte na herhaalde fouten. Zie de laatste meldingen hieronder, "
                               "of geef dit door aan de onderzoeker."),
        "assistant_lapsed": "De aanmelding van het postvak is verlopen sinds {since}: meld u opnieuw aan onder Postvak en AI.",
        "assistant_waiting_copilot": "Wachten op Copilot: inkooporder {orders}.",
        "assistant_waiting_service": "Wachten op {service}: inkooporder {orders}.",
        "assistant_store": "Aanmelden kan niet: de beveiligde opslag is geweigerd. Onder Postvak en AI staat waarom.",
        "assistant_refresh": "Stand van de assistent vernieuwen",
        "assistant_refreshed": "Stand bijgewerkt om {time}.",
        "assistant_log": "Laatste meldingen van de assistent (runner.log), de nieuwste bovenaan",
        "assistant_log_none": "Er staan nog geen meldingen in runner.log.",
        "assistant_log_help": "Deze regels zijn voor de onderzoeker. Ze staan alleen op deze pc.",
        "settings_sign_out": "Afmelden",
        "settings_signed_out": "Afgemeld.",
        "settings_sign_in_failed": "Aanmelden is niet gelukt ({code}).",
        "settings_ids_needed": "Vul eerst een geldige map-id (tenant) en toepassings-id (client) in.",
        "settings_mailbox": "Postvak (leeg: uw eigen postvak)",
        "settings_folder": "Map",
        "settings_folders": "Mappen ophalen",
        "settings_folders_loaded": "Mappen opgehaald: {count}.",
        "settings_folder_needed": "Kies eerst een map.",
        "settings_folders_first": "Druk eerst op Mappen ophalen voor dit postvak en kies een map.",
        "settings_order_folder": "Map voor inkooporders",
        "settings_order_folder_help": "Kies Verzonden items als Exact de inkooporders via uw Outlook verstuurt: de assistent neemt uit deze map "
                                      "alleen inkooporders.",
        "settings_order_folder_none": "Geen map voor inkooporders",
        "settings_order_same": "Niet opgeslagen: bij Map voor inkooporders staat dezelfde map als bij Map. Kies een andere map, of Geen map voor "
                               "inkooporders.",
        "settings_order_alone": "Niet opgeslagen: Map voor inkooporders is een tweede map van het postvak. Kies eerst bij Map de map die de "
                                "assistent leest, of kies Geen map voor inkooporders.",
        "settings_test": "Verbinding testen",
        "settings_tested": "Berichten in de map: {count}; nieuwste ontvangen: {newest}.",
        "settings_tested_empty": "De map is leeg.",
        "settings_order_tested": "Berichten in de map voor inkooporders: {count}; nieuwste: {newest}.",
        "settings_order_tested_empty": "De map voor inkooporders is leeg.",
        "settings_order_failed": "Map voor inkooporders: Microsoft gaf geen bruikbaar antwoord ({code}).",
        "settings_graph_failed": "Microsoft gaf geen bruikbaar antwoord ({code}).",
        "settings_failed": "Dit is niet gelukt ({code}).",
        "settings_send_via": "Verzenden via",
        "settings_via:auto": ("Automatisch: het postvak als u bent aangemeld en een map is gekozen (is de aanmelding verlopen, dan "
                              "wordt niets verzonden), anders de SMTP-server als die is ingesteld; anders wordt niets verzonden"),
        "settings_via:file": "Bestanden: niets verzenden",
        "settings_via:smtp": "De SMTP-server van de instellingen",
        "settings_via:microsoft": "Het postvak van de aanmelding",
        "settings_save": "Postvak opslaan",
        "settings_not_saved": "Niet opgeslagen: controleer {fields}.",
        "settings_trigger": "Stand van het postvak",
        "settings_trigger_off": "De assistent leest geen postvak: hij werkt met de bewaakte map.",
        "settings_trigger_pending": "Nog niet verbonden: de assistent maakt de verbinding bij de volgende ronde.",
        "settings_trigger_on": "Verbonden sinds {since}; laatst gelezen: {last}; opgeslagen berichten: {saved}.",
        "settings_trigger_unread": "Verbonden sinds {since}; nog niet gelezen.",
        "settings_order_pending": "Map voor inkooporders: nog niet verbonden; de assistent maakt de verbinding bij de volgende ronde.",
        "settings_order_unread": "Map voor inkooporders: verbonden sinds {since}; nog niet gelezen.",
        "settings_order_on": "Map voor inkooporders: verbonden sinds {since}; laatst gelezen: {last}; opgehaalde inkooporders: {saved}.",
        "settings_ai": "Microsoft 365 Copilot",
        "settings_ai_needs": ("Copilot heeft een Microsoft 365 Copilot-licentie op het account nodig, zeven Graph-machtigingen op de "
                              "app-registratie en voor vier daarvan eenmalig beheerderstoestemming."),
        "settings_ai_sign_in": "Aanmelden voor Copilot",
        "settings_ai_signed_in": "Aangemeld voor het postvak en voor Copilot.",
        "settings_ai_test": "Copilot testen",
        "settings_ai_answer": "Copilot antwoordt: {answer}",
        "settings_ai_failed": "Copilot testen is niet gelukt: {error}",
        "settings_ai_test:sign_in": "Meld u opnieuw aan en voer de verbindingstest opnieuw uit.",
        "settings_ai_test:400": "Controleer of uw werkaccount de vereiste licentie heeft en test de verbinding opnieuw.",
        "settings_ai_test:403": "Controleer de machtigingen en de toestemming van uw beheerder en test de verbinding opnieuw.",
        "settings_ai_test:429": "De dienst heeft te veel verzoeken ontvangen, dus probeer het later opnieuw.",
        "settings_ai_test:refused": "Geef de weigering van de verbindingstest (code {code}) door aan de onderzoeker.",
        "settings_ai_test:unreachable": "Probeer het later opnieuw, want de dienst is niet bereikbaar.",
        "settings_ai_test:other": "De dienst gaf geen bruikbaar antwoord op de verbindingstest.",
        "settings_ai_test:local": "De verbindingstest is mislukt door een lokale fout.",
        "settings_ai_test:test_mode": "Schakel de proefstand in voordat u de demonstratiedienst test.",
        "settings_ai_test:missing_key": "Stel de sleutel voor de demonstratiedienst in voordat u deze test.",
        "settings_ai_test:missing_library": "Installeer de bibliotheek voor de demonstratiedienst voordat u deze test.",
        "settings_ai_test:key_refused": "Controleer de sleutel voor de demonstratiedienst en test de verbinding opnieuw.",
        "settings_ai_reader": "Documenten lezen met",
        "settings_reader:llm": "Copilot",
        "settings_reader:parser": "zonder AI (parser)",
        "settings_reader:azure_openai": "Azure OpenAI (verzonnen documenten)",
        "settings_reader:foundry": "Foundry (verzonnen documenten)",
        "settings_template_first": "Bekende indelingen eerst zonder AI lezen",
        "settings_template_first_help": ("Past een sjabloon op de orderbevestiging, dan leest de assistent die zonder de AI-dienst. "
                                         "De AI-dienst leest alleen als geen sjabloon past of als er iets ontbreekt."),
        "settings_ai_ids_needed": "Sla eerst de map-id en de toepassings-id op; daarna kan Copilot de documenten lezen.",
        "settings_ai_field:azure_openai_endpoint": "Endpoint van de resource",
        "settings_ai_field:azure_openai_deployment": "Deployment",
        "settings_ai_field:foundry_resource": "Naam van de resource",
        "settings_ai_field:foundry_base_url": "Volledig adres, in plaats van de naam",
        "settings_ai_field:foundry_deployment": "Deployment",
        "settings_ai_field:key": "Sleutel",
        "settings_ai_save:azure_openai": "Azure OpenAI opslaan",
        "settings_ai_save:foundry": "Foundry opslaan",
        "settings_ai_service_help": ("Alleen voor verzonnen documenten, in de proefstand (wat er wordt verstuurd: Engelstalige "
                                     "handleiding, paragraaf 3.15, \"The guard\"); de sleutel staat in de beveiligde opslag, nooit op "
                                     "deze pagina."),
        "settings_ai_key:stored": "Er is een sleutel opgeslagen in de beveiligde opslag van deze pc.",
        "settings_ai_key:stored_plain": ("Er is een sleutel opgeslagen op deze pc, maar niet versleuteld: deze pc heeft geen beveiligde "
                                         "opslag, en wie als deze gebruiker inlogt, kan de sleutel lezen. Gebruik hier alleen een "
                                         "sleutel voor de proef, of druk op Sleutel verwijderen."),
        "settings_ai_key_new_address": ("Niet opgeslagen: het adres van {service} is gewijzigd, en de opgeslagen sleutel gaat niet "
                                        "vanzelf naar een nieuw adres. Typ de sleutel voor dit adres in het veld \"{field}\" en druk "
                                        "opnieuw op {save}."),
        "settings_ai_key:none": "Er is geen sleutel opgeslagen.",
        "settings_ai_key_remove": "Sleutel verwijderen",
        "settings_ai_named:remove": "Sleutel verwijderen bij {service}",
        "settings_ai_named:key": "Sleutel bij {service}",
        "settings_ai_named:deployment": "Deployment bij {service}",
        "settings_ai_key_removed": "Sleutel verwijderd.",
        "settings_ai_key_retype": "De getypte sleutel is niet opgeslagen; typ hem opnieuw.",
        "settings_ai_key_not_undone": ("De opslag van de sleutel kon niet worden teruggedraaid: de beveiligde opslag van deze pc houdt "
                                       "nu de getypte sleutel."),
        "settings_ai_saved_tested": "Opgeslagen en getest. De assistent gebruikt dit vanaf de volgende ronde, binnen een minuut.",
        "settings_ai_saved_tested_later": ("Opgeslagen en getest. De assistent gebruikt de nieuwe sleutel pas na de volgende start van "
                                           "de assistent, of nadat u onder {choice} eerst \"{parser}\" en daarna deze dienst weer hebt "
                                           "gekozen."),
        "settings_ai_saved_untested": "Opgeslagen. De dienst wordt getest zodra u hem kiest onder {choice}.",
        "service_why:key_form": ("de sleutel in het veld \"{field}\" bij {service} mag geen spatie, regeleinde of ander teken bevatten "
                                 "dan letters, cijfers en leestekens zonder accent: typ hem opnieuw en druk op {save}."),
        "settings_ai_key_removed_reader": "Sleutel verwijderd. De assistent las met deze dienst en leest vanaf de volgende ronde zonder AI.",
        "settings_ai_key_kept": ("Er is niets verwijderd: {service} leest nog met deze sleutel, en de instellingen konden niet worden "
                                 "gewijzigd. {why}"),
        "settings_ai_key_still_stored": ("De assistent leest vanaf de volgende ronde zonder AI, maar de sleutel staat nog in de "
                                         "beveiligde opslag van deze pc."),
        "settings_ai_service_switched": ("Opgeslagen. {service} antwoordde op de test; de assistent leest documenten vanaf de volgende "
                                         "ronde met {service}, binnen een minuut."),
        "settings_service_refused": "Niet opgeslagen: {why}",
        "service_why:test_mode": ("{service} werkt alleen in de proefstand: zet onder Koppeling met Exact \"{switch}\" aan en kies "
                                  "daarna opnieuw."),
        "service_why:missing": "vul bij {service} het veld \"{field}\" in en druk op {save}.",
        "service_why:missing_place": "vul bij {service} het veld \"{field}\" of het veld \"{other}\" in en druk op {save}.",
        "service_why:key": "typ bij {service} de sleutel in het veld \"{field}\" en druk op {save}.",
        "service_why:endpoint_form": ("het veld \"{field}\" bij {service} neemt alleen het adres van de resource bij Microsoft, "
                                      "`https://<resource>.openai.azure.com` of `https://<resource>.services.ai.azure.com`, zonder pad, "
                                      "vraag, poort of gebruikersnaam. Toont Azure een adres op cognitiveservices.azure.com, typ dan "
                                      "`https://<resource>.openai.azure.com` met dezelfde naam van de resource. Verbeter het veld en druk "
                                      "op {save}."),
        "service_why:form": ("het veld \"{field}\" bij {service} neemt alleen een https-adres op services.ai.azure.com, zonder poort of "
                             "gebruikersnaam, zoals `{example}`: verbeter het en druk op {save}."),
        "service_why:both": "vul bij {service} het veld \"{field}\" of het veld \"{other}\" in, niet allebei, en druk op {save}.",
        "service_why:resource_form": ("het veld \"{field}\" bij {service} neemt alleen de naam van de resource, met letters, cijfers en "
                                      "streepjes, zonder punt, \"/\" of ander teken: zet een volledig adres in het veld \"{other}\" en "
                                      "druk op {save}."),
        "service_why:environment": ("het venster waaruit de assistent is gestart, heeft de variabele `{variable}`, die de "
                                    "Anthropic-bibliotheek naast het veld \"{field}\" leest: haal die variabele weg en start de assistent "
                                    "opnieuw, of vul bij {service} het veld \"{other}\" in, in plaats van \"{field}\"."),
        "service_why:library": ("deze Python heeft niet de client voor Foundry van de Anthropic-bibliotheek: installeer de versie uit "
                                "aid/requirements.txt."),
        "settings_service_failed": "Niet opgeslagen: {service} gaf geen antwoord op de test ({cause}). {hint}",
        "service_hint:key": "Controleer de sleutel, typ hem opnieuw in het veld \"{field}\" bij {service} en druk op {save}.",
        "service_hint:not_found": "Controleer de velden \"{field}\" en \"{deployment}\" bij {service}.",
        "service_hint:address": "Controleer het veld \"{field}\" bij {service} en de internetverbinding.",
        "service_hint:deployment": "Controleer het veld \"{deployment}\" bij {service}: de deployment moet een model zijn dat documenten leest.",
        "settings_key_refused": "De beveiligde opslag van de sleutels op deze pc is geweigerd.",
        "settings_key_refused_git": ("De beveiligde opslag van de sleutels ({store}) ligt binnen een map met versiebeheer, want in "
                                     "{work_tree} staat een map .git. Staat die map .git daar per ongeluk, verplaats hem dan naar een andere "
                                     "plek en probeer het opnieuw. Hebt u die map .git nodig, geef dit dan door aan de onderzoeker."),
        "settings_key_refused_kind": ("De beveiligde opslag van de sleutels ({store}) is gemaakt door een andere Windows-gebruiker of in een "
                                      "ander soort sessie. Start de pagina en de assistent als dezelfde gebruiker, of geef dit door aan "
                                      "de onderzoeker."),
        "settings_connections": "Postvak en AI",
        "settings_extension_code": "Code voor de uitbreiding in de browser",
        "settings_extension_code_help": "Plak deze code in de opties van de uitbreiding Inkoopassistent in Edge of Chrome.",
        "settings_file_unreadable": ("Het instellingenbestand kan niet worden gelezen{fields}. Hieronder staan de instellingen die de "
                                     "assistent nu gebruikt. Opslaan kan pas weer als het bestand is hersteld."),
        "settings_file_fields": ": controleer {fields}",
        "settings_file_write_route": ('exact_base_url staat ingesteld, maar deze versie van de assistent schrijft niets in Exact: elke '
                                      'wijziging wordt klaargezet op het tabblad "In Exact invoeren". Haal exact_base_url uit het '
                                      'instellingenbestand. Hieronder staan de instellingen die de assistent nu gebruikt. Opslaan kan pas '
                                      'weer als het bestand is hersteld.'),
        "settings_group:handled": "Wat de assistent zelf mag afhandelen",
        "settings_group:questions": "Vragen aan leveranciers",
        "settings_group:digest": "Dagoverzicht en taal",
        "settings_group:approval": "Fiattering",
        "settings_field:price_pct": "Prijsverschil: hoogstens dit percentage",
        "settings_help:price_pct": ("Drempel voor de prijs: blijft een verschil binnen dit percentage en het bedrag hieronder, dan past de "
                                    "assistent de orderprijs en de prijs van het artikel aan, bijvoorbeeld 2."),
        "settings_field:price_abs": "Prijsverschil: hoogstens dit bedrag per regel (euro)",
        "settings_help:price_abs": ("Het bedrag van de drempel: het verschil per stuk maal het aantal van de regel; is dat meer dan "
                                    "dit bedrag, dan komt het verschil naar u, ook als het binnen het percentage blijft."),
        "settings_field:lead_time_tolerance_days": "Leverdatum: dagen bovenop de levertijd",
        "settings_help:lead_time_tolerance_days": ("Marge in dagen boven op de levertijd van de leverancier: een latere leverdatum binnen deze "
                                                   "marge neemt de assistent over, bijvoorbeeld 3."),
        "settings_field:first_cases_review": "Eerste zaken van een leverancier",
        "settings_help:first_cases_review": ("Tot zoveel zaken van een leverancier zijn afgesloten, komt elke zaak van die leverancier naar u, "
                                             "wat er ook in staat; 0 zet dit uit. Op het tabblad \"Beoordelen\" heet de reden "
                                             "\"Nieuwe leverancier\"."),
        "settings_field:ask_wait_working_days": "Wachttijd op een antwoord (werkdagen)",
        "settings_help:ask_wait_working_days": ("Zoveel werkdagen wacht de assistent op het antwoord van een leverancier op een vraag; "
                                                "komt er geen antwoord, dan komt de zaak naar u."),
        "settings_field:buyer_name": "Uw naam onder de berichten",
        "settings_help:buyer_name": ("Uw naam onder \"Inkoop\" in vragen en fiatteringsverzoeken, bijvoorbeeld J. Jansen (leeg: alleen "
                                     "\"Inkoop\")."),
        "settings_field:digest": "Dagoverzicht",
        "settings_help:digest": "Eén overzicht per dag vanaf de tijd hieronder, of een overzicht na elke zaak.",
        "settings_digest:daily": "Elke dag op een vaste tijd",
        "settings_digest:per_case": "Na elke zaak",
        "settings_field:digest_time": "Tijd van het dagoverzicht (UU:MM)",
        "settings_help:digest_time": "Het dagoverzicht komt bij de eerste ronde van de assistent vanaf deze tijd.",
        "settings_field:buyer_email": "Uw e-mailadres",
        "settings_help:buyer_email": ("Hierheen gaat het dagoverzicht, en u staat in de kopie van elke vraag aan een leverancier en van "
                                      "het verzoek aan de fiatteur."),
        "settings_field:own_addresses": "Uw eigen adressen in de proefstand",
        "settings_help:own_addresses": ("Uw eigen e-mailadressen met een komma ertussen, bijvoorbeeld inkoper@example.com, test@example.com; "
                                        "in de proefstand stuurt de assistent berichten alleen hierheen."),
        "settings_field:language": "Taal van de assistent",
        "settings_help:language": ("De taal van het dagoverzicht, van de berichten aan leveranciers en aan de fiatteur, en van de balk in "
                                   "de webshop."),
        "settings_language:nl": "Nederlands",
        "settings_language:en": "English",
        "settings_field:approver_email": "E-mailadres van de fiatteur",
        "settings_help:approver_email": ("Verandert de assistent een inkooporder boven de fiatteringsgrens, dan vraagt de assistent deze "
                                         "persoon de order opnieuw te fiatteren."),
        "settings_limit": "De fiatteringsgrens zelf is bij de installatie ingesteld en staat niet op deze pagina.",
        "settings_buyer_save": "Regels opslaan",
        "settings_buyer_saved": "Opgeslagen. De assistent gebruikt dit vanaf de volgende ronde, binnen een minuut.",
        "settings_buyer_unchanged": "Er is niets gewijzigd; er is niets opgeslagen.",
        "settings_buyer_refilled": ("Niet opgeslagen: de pagina heeft het formulier opnieuw gevuld met de instellingen van nu. Vul uw "
                                    "wijziging opnieuw in en sla dan op."),
        "settings_buyer_refused": "Niet opgeslagen: {fields}.",
        "settings_suppliers": "Leveranciers",
        "settings_suppliers_help": ("Stel per leverancier (naam zoals op de inkooporder, bijvoorbeeld S01) het e-mailadres, de levertijd en "
                                    "de beoordelingskeuzes in."),
        "settings_suppliers_empty": ("Nog geen leveranciers ingesteld. Kies rechtsboven \"Leverancier toevoegen\" en vul het e-mailadres of de "
                                     "levertijd in."),
        "settings_supplier_column:name": "Leverancier",
        "settings_supplier_column:email": "E-mailadres",
        "settings_supplier_column:lead_time": "Levertijd (dagen)",
        "settings_supplier_column:review": "Altijd naar u",
        "settings_supplier_column:messages_off": "Geen vragen uit zichzelf",
        "settings_tick": "ja",
        "settings_supplier_choice": "Leverancier",
        "settings_supplier_new": "Leverancier toevoegen",
        "settings_supplier_name": "Naam (zoals op de inkooporder)",
        "settings_supplier_email": "E-mailadres voor vragen",
        "settings_supplier_lead_time": "Levertijd in dagen",
        "settings_supplier_review": "Elke zaak van deze leverancier komt naar u",
        "settings_supplier_messages_off": "De assistent stuurt deze leverancier uit zichzelf geen vragen",
        "settings_supplier_save": "Leverancier opslaan",
        "settings_supplier_remove": "Leverancier verwijderen",
        "settings_supplier_choose": "Kies eerst een leverancier.",
        "settings_supplier_listed": ("Niet opgeslagen: er staat al een leverancier met deze naam in de lijst. Kies die leverancier in de "
                                     "tabel om hem te wijzigen."),
        "settings_supplier_empty": "Niet opgeslagen: een leverancier heeft een e-mailadres, een levertijd of een vinkje nodig.",
        "settings_problem:percent": "een getal van 0 tot 100",
        "settings_problem:amount": "een getal van 0 of meer",
        "settings_problem:decimals": "hoogstens twee decimalen (schrijf duizend als 1000, zonder punt of komma)",
        "settings_problem:days": "een heel getal van 0 tot 365",
        "settings_problem:cases": "een heel getal van 0 tot 1000",
        "settings_problem:wait": "een heel getal van 1 tot 60",
        "settings_problem:digest": "elke dag of na elke zaak",
        "settings_problem:time": "een tijd van 00:00 tot 23:59",
        "settings_problem:address": "een e-mailadres",
        "settings_problem:addresses": "e-mailadressen met een komma ertussen",
        "settings_problem:name": "één regel van hoogstens 80 tekens",
        "settings_problem:supplier_name": "een naam van 1 tot 80 tekens",
        "settings_problem:language": "Nederlands of English",
        "exact_title": "Koppeling met Exact",
        "exact_intro": ("De assistent leest wat Exact zelf levert en verandert, zolang er geen verbinding is, zelf niets in Exact. Hier stelt u in hoe de documenten uit "
                        "Exact eruitzien. Uw voorbeeldbestanden blijven op deze pc."),
        "exact_part_po": "1. Inkooporders die Exact per e-mail stuurt (pdf)",
        "exact_layout": "Opmaak van de inkooporder",
        "exact_state_title": "Stand van de koppeling",
        "exact_refresh": "Stand vernieuwen",
        "exact_state_set": "Opmaak van de inkooporder: ingesteld.",
        "exact_state_unset": ("Opmaak van de inkooporder: nog niet ingesteld. Tot dan leest de assistent alleen de verzonnen "
                              "voorbeeldinkooporders."),
        "exact_state_known": "Inkooporders die de assistent kent: {count}. Laatst opgenomen: inkooporder {number}, versie {version}, {time}.",
        "exact_state_known_export": "Inkooporders die de assistent kent: {count}. Laatst opgenomen: inkooporder {number} uit een export, {time}.",
        "exact_state_none": "De assistent kent nog geen inkooporders.",
        "exact_state_unread": "Bestanden in de bewaakte map die de assistent niet kon lezen: {n}.",
        "exact_sample": "Voorbeeld: een inkooporder uit Exact als pdf",
        "exact_page": "De eerste pagina van het voorbeeld, regel voor regel",
        "exact_page_line": "Regel",
        "exact_page_text": "Tekst",
        "exact_page_more": "De tabel toont de eerste {n} regels van de eerste pagina.",
        "exact_field:po_label": "Tekst voor het inkoopordernummer",
        "exact_help:po_label": ("Het woord dat op de pdf direct voor het nummer staat. Neem het over uit de regels hierboven. Het mogen ook "
                                "meer woorden zijn, zoals \"Inkooporder nr.\": die zoekt de assistent samen, als één geheel."),
        "exact_help:label": ("De tekst die op de pdf direct voor de waarde staat; neem hem over uit de regels hierboven. Het mogen ook meer "
                             "woorden zijn, zoals \"Inkooporder nr.\": die zoekt de assistent samen, als één geheel."),
        "exact_field:date_label": "Tekst voor de datum (mag leeg)",
        "exact_field:supplier_label": "Tekst voor de leverancier",
        "exact_field:supplier_line": "Of: het nummer van de regel waarop alleen de leverancier staat",
        "exact_field:version_label": ("Tekst voor het versienummer (leeg: de pdf noemt geen versie; de assistent nummert dan in de volgorde "
                                      "van binnenkomst)"),
        "exact_field:currency_label": "Tekst voor de valuta (mag leeg)",
        "exact_field:incoterm_label": "Tekst voor de leveringsconditie (mag leeg)",
        "exact_field:title_word": "Een woord uit de kopregel boven de orderregels, bijvoorbeeld Artikel",
        "exact_find": "Kopregel zoeken",
        "exact_title_found": "Kopregel gevonden. Kies bij elk woord wat er in die kolom staat.",
        "exact_title_missing": "Op de eerste pagina staat geen regel met dit woord.",
        "exact_title_long": "De kopregel heeft meer dan 20 woorden; dat kan dit formulier niet aan.",
        "exact_title_saved_long": ("De opgeslagen kopregel heeft meer dan 20 woorden; dat kan dit formulier niet tonen. De opmaak blijft "
                                   "gelden tot u een nieuwe opslaat."),
        "exact_meaning:line_id": "Regelnummer",
        "exact_meaning:item_code": "Artikelcode",
        "exact_meaning:description": "Omschrijving",
        "exact_meaning:quantity": "Aantal",
        "exact_meaning:unit": "Eenheid",
        "exact_meaning:unit_price": "Prijs",
        "exact_meaning:price_basis": "Prijs per (aantal)",
        "exact_meaning:discount_pct": "Korting in procenten",
        "exact_meaning:net_price": "Nettoprijs",
        "exact_meaning:delivery_date": "Leverdatum",
        "exact_meaning:same": "Hoort bij de kolom links ervan",
        "exact_meaning:skip": "Niet nodig",
        "exact_field:table_end": "De tabel houdt op bij de regel met deze tekst (leeg: tot het eind)",
        "exact_help:table_end": ("Neem de hele tekst over van de regel direct onder de laatste orderregel, bijvoorbeeld de totaalregel. Een "
                                 "subtotaal per pagina met dezelfde tekst beëindigt de tabel op die pagina."),
        "exact_field:numbers": "Getallen op de pdf",
        "exact_numbers:comma": "1.234,50 (komma voor de decimalen)",
        "exact_numbers:point": "1,234.50 (punt voor de decimalen)",
        "exact_field:per_piece": "De pdf heeft geen kolom prijs per: elke prijs is per 1 stuk",
        "exact_field:senders": "Afzender van de e-mails met inkooporders uit Exact",
        "exact_help:senders": ("Afzenders waarvan Exact inkooporders stuurt, met een komma ertussen, bijvoorbeeld "
                               "exact@example.com, example.com; andere afzenders gelden als orderbevestiging."),
        "exact_test": "Testen",
        "exact_save": "Opmaak opslaan",
        "exact_export_save": "Exportkolommen opslaan",
        "exact_articles_save": "Artikelkolommen opslaan",
        "exact_reading": "Zo leest de assistent het voorbeeld",
        "exact_read": ("Het voorbeeld is gelezen: {n} orderregels; het totaal is te berekenen: {answer}. Vergelijk de tabel met de "
                       "inkooporder in Exact. Klopt alles, druk dan op Opmaak opslaan."),
        "exact_yes": "ja",
        "exact_no": "nee",
        "exact_read_what": "Wat",
        "exact_read_value": "Gelezen",
        "exact_header:po_reference": "Inkoopordernummer",
        "exact_header:version_hint": "Versie",
        "exact_header:document_date": "Datum",
        "exact_header:supplier": "Leverancier",
        "exact_header:currency": "Valuta",
        "exact_header:incoterm": "Leveringsconditie",
        "exact_problem:no_sample": "Kies eerst een voorbeeld.",
        "exact_problem:scan": "Dit pdf-bestand heeft geen tekst (een scan of een afbeelding); de assistent kan het niet lezen.",
        "exact_problem:unopenable": "Dit pdf-bestand kan niet worden geopend. Sla het opnieuw op uit de e-mail en kies het nog eens.",
        "exact_problem:not_pdf": ("Dit bestand is geen pdf-bestand: zijn naam eindigt niet op .pdf. Kies de pdf van een inkooporder zoals "
                                  "Exact die verstuurt."),
        "exact_problem:po_label": "Vul de tekst voor het inkoopordernummer in.",
        "exact_problem:supplier": "Vul de tekst voor de leverancier in of het regelnummer, niet allebei.",
        "exact_problem:supplier_line": "Het nummer van de regel van de leverancier is een heel getal vanaf 1.",
        "exact_problem:no_title": "Zoek eerst de kopregel: vul een woord eruit in en druk op Kopregel zoeken.",
        "exact_problem:short_title": "Deze kopregel heeft maar één woord; de kopregel boven de orderregels heeft er minstens twee.",
        "exact_problem:meanings": "Kies bij elk woord van de kopregel wat er in de kolom staat.",
        "exact_problem:first_same": "Het eerste woord van de kopregel kan niet bij de kolom links ervan horen.",
        "exact_problem:twice": "Twee kolommen hebben dezelfde betekenis: {meaning}.",
        "exact_problem:item_code": "Kies een kolom als Artikelcode.",
        "exact_problem:quantity": "Zonder kolom Regelnummer is een kolom Aantal nodig.",
        "exact_problem:title_differs": "De kopregel van het voorbeeld is anders dan de kopregel die u hebt ingevuld.",
        "exact_problem:no_number": "Geen inkoopordernummer gevonden: controleer de tekst voor het nummer.",
        "exact_problem:two_pos": ("Na de tekst voor het inkoopordernummer staan verschillende nummers, op {places}: zo zou de assistent "
                                  "deze pdf voor meer dan een inkooporder houden, en hij neemt hem niet op. Staat het inkoopordernummer "
                                  "maar op een van die regels, neem dan een langere tekst voor het nummer over die alleen daar staat, "
                                  "zoals \"Inkooporder:\"."),
        "exact_place:line": "regel {lines} van de eerste pagina",
        "exact_place:lines": "regels {lines} van de eerste pagina",
        "exact_place:page": "pagina {pages}",
        "exact_place:pages": "pagina's {pages}",
        "exact_and": "en",
        "exact_problem:folder": ("Het inkoopordernummer na de tekst voor het nummer kan niet de naam van een map zijn; de assistent kan deze "
                                 "inkooporder niet opnemen."),
        "exact_problem:confirmation": ("Regel {line} van de eerste pagina, boven de kopregel, bevat een woord van een orderbevestiging; "
                                       "de assistent zou deze pdf voor een orderbevestiging houden."),
        "exact_problem:no_lines": "Geen orderregels gevonden: controleer de kopregel en de kolommen.",
        "exact_problem:no_item_code": "Regel {line}: geen artikelcode gelezen.",
        "exact_problem:no_quantity": "Regel {line}: geen aantal gelezen.",
        "exact_problem:convention_comma": ("In de kolom {column} staan getallen met een komma voor de decimalen (zoals 12,50): kies "
                                           "\"1.234,50 (komma voor de decimalen)\"."),
        "exact_problem:convention_point": ("In de kolom {column} staan getallen met een punt voor de decimalen (zoals 12.50): kies "
                                           "\"1,234.50 (punt voor de decimalen)\"."),
        "exact_problem:refused": "De assistent kan dit voorbeeld met deze opmaak niet opnemen.",
        "exact_problem:sender": "Dit is geen e-mailadres en geen domein: {text}.",
        "exact_warning:passed": ("Regel {line} van de eerste pagina: na de tekst voor het inkoopordernummer staat geen woord met een cijfer; "
                                 "de assistent leest daar geen nummer."),
        "exact_warning:continued": ("Pagina {page}: de kopregel staat niet op deze pagina; de assistent leest haar regels met de kolommen van "
                                    "de kopregel op een eerdere pagina."),
        "exact_warning:ended": ("Pagina {page}: de kopregel staat niet op deze pagina en de tabel hield op een eerdere pagina al op; de "
                                "assistent leest deze pagina niet."),
        "exact_saved": ("Opgeslagen. De assistent leest inkooporders in deze opmaak vanaf de volgende ronde, binnen een minuut. "
                        "Inkooporders die nog in de bewaakte map liggen omdat de assistent ze niet kon lezen, worden dan opgenomen; "
                        "andere geeft u opnieuw."),
        "exact_not_saved": "Niet opgeslagen: {problems}",
        "exact_changed": ("Niet opgeslagen: de koppeling is intussen op een andere plek gewijzigd. Open het tabblad Instellingen opnieuw "
                          "en kijk de opmaak na."),
        "exact_field:po_words": "Woorden waar leveranciers uw inkoopordernummer achter zetten",
        "exact_help:po_words": "Met een komma ertussen, bijvoorbeeld: Inkooporder, Uw referentie, Uw ordernummer.",
        "exact_field:po_digits_least": "Een inkoopordernummer heeft minstens zoveel cijfers",
        "exact_field:po_digits_most": "en hoogstens zoveel cijfers",
        "exact_po_number_save": "Nummerherkenning opslaan",
        "exact_problem:po_words": "vul minstens een woord in",
        "exact_problem:po_digits": "een heel getal van 1 tot 20, en het kleinste niet groter dan het grootste",
        "exact_po_number_own": "eigen patroon (in het instellingenbestand)",
        "exact_numbers_title": "Hoe de assistent het inkoopordernummer op een orderbevestiging vindt",
        "exact_number_changed": ("Niet opgeslagen: de nummerherkenning is intussen op een andere plek gewijzigd. Open het tabblad Instellingen "
                                 "opnieuw en kijk de woorden en de cijfers na."),
        "exact_state_waiting": "Zaken die op hun inkooporder wachten: {n}.",
        "exact_part_export": "2. Inkooporders als export uit Exact (voor de controle voor het bestellen)",
        "exact_export_intro": ("Voor het bestellen bestaat de pdf van de inkooporder nog niet. Geef de assistent dan een export van de "
                               "orderregels uit Exact (Excel of csv). Hier stelt u een keer in welke kolom wat bevat."),
        "exact_export_columns": "Kolommen van de export",
        "exact_state_columns_set": "Kolommen van de export: ingesteld.",
        "exact_state_columns_unset": "Kolommen van de export: nog niet ingesteld.",
        "exact_state_export": "Laatste export opgenomen: {time}.",
        "exact_state_no_export": "Nog geen export opgenomen.",
        "exact_export_sample": "Voorbeeld: een export van orderregels uit Exact",
        "exact_export_head": "De eerste rijen van het voorbeeld",
        "exact_export_row": "Rij",
        "exact_export_header_row": "Rij met de kolomnamen",
        "exact_export_field:po_number": "Inkoopordernummer (verplicht)",
        "exact_export_field:item_code": "Artikelcode (verplicht)",
        "exact_export_no_column": "(staat niet in het bestand)",
        "exact_export_help:line_id": "Zonder kolom telt de assistent de regels van elke inkooporder in de volgorde van het bestand.",
        "exact_export_field:numbers": "Getallen die als tekst in het bestand staan",
        "exact_export_field:fill_down": "Het inkoopordernummer staat alleen op de eerste regel van elke inkooporder",
        "exact_export_read": "Gelezen: {orders}; {passed}. {below}",
        "exact_export_orders_one": "1 inkooporder met {lines}",
        "exact_export_orders_many": "{n} inkooporders met samen {lines}",
        "exact_export_lines_one": "1 regel",
        "exact_export_lines_many": "{m} regels",
        "exact_export_passed_one": "1 rij zonder artikelcode overgeslagen",
        "exact_export_passed_many": "{k} rijen zonder artikelcode overgeslagen",
        "exact_export_first": "Hieronder de eerste inkooporder: vergelijk haar met Exact.",
        "exact_export_first_and_last": "Hieronder de eerste en de laatste inkooporder: vergelijk ze met Exact.",
        "exact_export_no_quantity": ("{count} rijen met een artikelcode maar zonder aantal overgeslagen (eerste: rij {row}). Zijn dat orderregels, "
                                     "kies dan bij \"{field}\" de kolom met het bestelde aantal."),
        "exact_export_no_quantity_one": ("1 rij met een artikelcode maar zonder aantal overgeslagen (rij {row}). Is dat een orderregel, kies dan "
                                         "bij \"{field}\" de kolom met het bestelde aantal."),
        "exact_export_unread": ("Niet gelezen: {count} waarden in de kolom {column} (eerste: rij {row}). Die waarden vergelijkt de assistent "
                                "niet."),
        "exact_export_unread_one": "Niet gelezen: 1 waarde in de kolom {column} (rij {row}). Die waarde vergelijkt de assistent niet.",
        "exact_export_problem:po_number": "Kies de kolom met het inkoopordernummer.",
        "exact_export_problem:item_code": "Kies de kolom met de artikelcode.",
        "exact_export_problem:more_than_once": "De kolom {column} is meer dan een keer gekozen.",
        "exact_export_problem:no_lines": ("Het voorbeeld gaf geen orderregel: geen rij onder de kolomnamen heeft een artikelcode en, als u die "
                                          "kolom koos, een aantal. Controleer de gekozen kolommen."),
        "exact_export_problem:item_code_date": ("In {count} rijen is de artikelcode een datum, een tijd of een foutwaarde (eerste: rij {row}), "
                                                "zodat de assistent die rijen overslaat. Kies de kolom met de artikelcode; staat die goed, "
                                                "kijk die rijen dan na in het bestand: Excel kan een code in een datum omzetten."),
        "exact_export_problem:item_code_date_one": ("In 1 rij is de artikelcode een datum, een tijd of een foutwaarde (rij {row}), zodat de "
                                                    "assistent die rij overslaat. Kies de kolom met de artikelcode; staat die goed, kijk die "
                                                    "rij dan na in het bestand: Excel kan een code in een datum omzetten."),
        "exact_export_unopenable": "Het voorbeeld kan niet meer worden geopend. Kies het bestand nog eens.",
        "exact_export_refused:map": ("De gekozen kolommen zijn niet volledig: kies in elk geval de kolom met het inkoopordernummer en de kolom "
                                     "met de artikelcode."),
        "exact_export_refused:file_type": ("Dit bestand is geen Excel- of csv-bestand. Een oud Excel-bestand (.xls) slaat u eerst in Excel op "
                                           "als .xlsx."),
        "exact_export_refused:unreadable": ("De assistent kan dit bestand niet lezen: het is beschadigd, of een cel bevat een waarde die niet bij "
                                            "het soort cel past. Open het in Excel, sla het opnieuw op en kies het nog eens."),
        "exact_export_refused:unreadable_row": ("Rij {row}: de assistent kan een cel van dit bestand niet lezen. Open het in Excel, sla het "
                                                "opnieuw op en kies het nog eens."),
        "exact_export_refused:delimiter_or_encoding": ("De assistent kan dit csv-bestand niet in kolommen verdelen: het gebruikt een ander "
                                                       "scheidingsteken of een andere tekenset dan de assistent leest. Sla het in Excel op als "
                                                       ".xlsx en kies dat bestand."),
        "exact_export_refused:no_column": ("In dit bestand ontbreekt de kolom {column}. Kies bij dat veld een kolom uit dit bestand, of \"(staat "
                                           "niet in het bestand)\"."),
        "exact_export_refused:double_column": ("Rij {row}: de kolom {column} staat twee keer in de rij met de kolomnamen, zodat de assistent "
                                               "niet weet welke bedoeld is. Kies een kolom waarvan de naam maar een keer voorkomt."),
        "exact_export_refused:no_po_number": ("Rij {row}: een artikelcode zonder inkoopordernummer. Staat het nummer alleen op de eerste regel "
                                              "van elke inkooporder, vink dat dan aan."),
        "exact_export_refused:po_number_date": ("Rij {row}: het inkoopordernummer is een datum, een tijd of een foutwaarde. Kies de kolom met "
                                                "het inkoopordernummer; staat die goed, kijk die rij dan na in het bestand."),
        "exact_export_refused:po_number_no_digit": ("Rij {row}: het inkoopordernummer heeft geen cijfer. Kies de kolom met het "
                                                    "inkoopordernummer; staat die goed, kijk die rij dan na in het bestand."),
        "exact_export_refused:po_number_no_folder": ("Rij {row}: dit inkoopordernummer kan niet de naam van een map zijn, zodat de assistent "
                                                     "het niet kan opnemen. Kies de kolom met het inkoopordernummer; staat die goed, kijk "
                                                     "die rij dan na in het bestand."),
        "exact_export_refused:no_line_id": ("Rij {row}: een artikelcode zonder regelnummer. Kies de kolom met het regelnummer, of kies \"(staat "
                                            "niet in het bestand)\": dan telt de assistent de regels zelf."),
        "exact_export_refused:line_id_date": ("Rij {row}: het regelnummer is een datum, een tijd of een foutwaarde. Kies de kolom met het "
                                              "regelnummer, of kies \"(staat niet in het bestand)\": dan telt de assistent de regels zelf."),
        "exact_export_refused:double_line_id": ("Rij {row}: dit regelnummer staat al op een eerdere regel van dezelfde inkooporder. Kies de "
                                                "kolom met het regelnummer, of kies \"(staat niet in het bestand)\": dan telt de assistent de "
                                                "regels zelf."),
        "exact_export_refused:surplus_cells": ("Rij {row} van dit bestand heeft meer cellen dan de rij met kolomtitels. Meestal staat er dan "
                                               "een komma in een getal of in een omschrijving zonder aanhalingstekens. Sla het bestand op als "
                                               "Excel-bestand (.xlsx) of met puntkomma's als scheidingsteken, en geef het opnieuw."),
        "exact_export_refused:cell_count": ("Rij {row} van dit bestand heeft een ander aantal cellen dan de rij met kolomtitels. In een bestand "
                                            "met komma's als scheidingsteken staat er dan meestal een komma in een getal of in een "
                                            "omschrijving zonder aanhalingstekens. Sla het bestand op als Excel-bestand (.xlsx) of met "
                                            "puntkomma's als scheidingsteken, en geef het opnieuw."),
        "exact_export_refused:hidden_sheet": ("Dit Excel-bestand heeft alleen gegevens op een verborgen werkblad. De assistent leest geen "
                                              "verborgen werkbladen: maak het werkblad zichtbaar, of sla het op als een eigen bestand, en geef "
                                              "het opnieuw."),
        "exact_export_refused:several_sheets": ("Dit Excel-bestand heeft meer dan één werkblad met gegevens ({names}). De assistent leest één "
                                                "werkblad: sla het werkblad dat u bedoelt op als een eigen bestand en geef dat."),
        "exact_export_saved": "Opgeslagen.",
        "exact_export_changed": ("Niet opgeslagen: de koppeling is intussen op een andere plek gewijzigd. Open het tabblad Instellingen "
                                 "opnieuw en kijk de kolommen na."),
        "exact_part_articles": "3. Inkoopprijzen van artikelen als export uit Exact (voor de prijslijst)",
        "exact_articles_intro": ("Kies een voorbeeld van de artikelexport uit Exact en wijs de kolommen aan; ontbreekt een leverancierskolom, "
                                 "dan kiest u die op het tabblad Prijslijst."),
        "exact_articles_sample": "Voorbeeld: een export van artikelen uit Exact",
        "exact_articles_columns": "Kolommen van de export van de artikelen",
        "exact_articles_field:item_code": "Artikelcode (verplicht)",
        "exact_articles_field:price": "Inkoopprijs (verplicht)",
        "exact_articles_field:supplier": "Leverancier",
        "exact_articles_price": "Inkoopprijs",
        "exact_articles_problem:price": "Kies de kolom met de inkoopprijs.",
        "exact_articles_problem:none": ("Het voorbeeld gaf geen artikel: geen rij onder de kolomnamen heeft een artikelcode en een prijs die "
                                        "te lezen is."),
        "exact_articles_read": "{articles} gelezen; {passed}.",
        "exact_articles_read_reasons": "{articles} gelezen; {passed} ({reasons}).",
        "exact_articles_left:no_item_code": "zonder artikelcode",
        "exact_articles_left:no_supplier": "zonder leverancier",
        "exact_articles_left:no_price": "prijs niet te lezen",
        "exact_articles_left:twice": "artikel dubbel",
        "exact_state_to_enter": "Nog in te voeren in Exact: {n}.",
        "hand_test_mode": "Proefstand: voer deze wijzigingen alleen in het test-Exact in.",
        "hand_tryout": "(proefdocument)",
        "tryout_title": "Proefdraaien met een inkooporder uit Exact",
        "tryout_intro": ("Maak hier voor een bekende inkooporder een verzonnen bevestiging of winkelwagen met een gekozen afwijking; "
                         "het proefdocument blijft op deze pc."),
        "tryout_switch": "Proefstand: de assistent werkt met het test-Exact",
        "tryout_switch_help": ("In de proefstand verstuurt de assistent alleen berichten aan uw eigen adressen (Instellingen, Uw regels). "
                               "Zet u de proefstand uit, dan vervalt dat: elk bericht gaat dan naar het adres dat de instellingen geven."),
        "tryout_saved": "Opgeslagen.",
        "tryout_saved_reader": "Opgeslagen. {service} werkt alleen in de proefstand; de assistent leest vanaf de volgende ronde zonder AI.",
        "tryout_saved_open": ("Opgeslagen. Op de lijst In Exact invoeren staan nog {n} wijzigingen uit proefdocumenten. Voer die niet in het "
                              "echte Exact in; laat ze vallen."),
        "tryout_saved_open_one": ("Opgeslagen. Op de lijst In Exact invoeren staat nog 1 wijziging uit een proefdocument. Voer die niet in het "
                                  "echte Exact in; laat die vallen."),
        "tryout_switch_refilled": ("De proefstand is intussen op een andere plek gewijzigd; de schakelaar toont nu wat het instellingenbestand "
                                   "bevat."),
        "tryout_not_offered": "Proefdraaien kan alleen in de proefstand en zolang er geen fiatteringsgrens is ingesteld.",
        "tryout_po": "Inkooporder",
        "tryout_change": "Wat wijkt af?",
        "tryout_change:none": "Niets: alles komt overeen",
        "tryout_change:price_small": "De prijs van de eerste regel is 1 procent hoger",
        "tryout_change:price_large": "De prijs van de eerste regel is 10 procent hoger",
        "tryout_change:date_later": "De leverdatum van de eerste regel is drie dagen later",
        "tryout_change:date_much_later": "De leverdatum van de eerste regel is zestig dagen later",
        "tryout_make": "Proefbevestiging maken (pdf)",
        "tryout_give": "Proefbevestiging direct aan de assistent geven",
        "tryout_made": ("De proefbevestiging is gemaakt. Stuur haar als bijlage naar uw eigen postvak, naar de map die de assistent leest, "
                        "of geef haar direct aan de assistent."),
        "tryout_given": "De proefbevestiging ligt in de bewaakte map. De assistent opent de zaak bij de volgende ronde, binnen een minuut.",
        "tryout_cart_change": "Wat wijkt af in de proefwinkelwagen?",
        "tryout_cart_change:none": "Niets",
        "tryout_cart_change:price_small": "De prijs van de eerste regel is 1 procent hoger",
        "tryout_cart_make": "Proefwinkelwagen maken",
        "tryout_cart_made": ("De proefwinkelwagen staat klaar. Open {link} in de browser waarin de uitbreiding van de assistent staat: de "
                             "balk bovenaan de pagina laat de uitkomst zien."),
        "tryout_none_known": "De assistent kent nog geen inkooporders. Laat eerst een inkooporder uit Exact binnenkomen.",
        "tryout_refused": "Van deze inkooporder kan geen proefdocument worden gemaakt: {reason}.",
        "tryout_reason:no_lines": "zij heeft geen orderregels",
        "tryout_reason:no_price": "de eerste regels hebben geen prijs",
        "tryout_reason:no_date": "de eerste regels hebben geen leverdatum",
        "tryout_reason:character": "een tekst bevat een teken dat het proefdocument niet kan afdrukken",
        "tryout_reason:item_code": "een artikelcode is te lang",
        "tryout_reason:value": "een waarde past niet in het proefdocument",
        "tryout_reason:read_back": "het proefdocument zou niet precies zo worden gelezen als de inkooporder",
        "tryout_reason:not_found": "de assistent zou de inkooporder van het proefdocument niet vinden",
        "tryout_reason:version": "de assistent zou niet weten met welke versie van de inkooporder zij moet vergelijken",
        "tryout_nothing_sent": "Dit is een proefdocument: de assistent stuurt hierover niets naar een leverancier.",
        "item_one": "1 punt",
        "items_many": "{n} punten",
        "unknown_po": "onbekend",
        "line_word": "regel",
        "article_word": "artikel",
        "status:closed": "afgesloten",
        "status:review": "ter beoordeling",
        "status:waiting": "wacht op de leverancier",
        "status:failed": "mislukt",
        "state:review": "Ter beoordeling",
        "state:waiting_po": "Wacht op de inkooporder",
        "state:failed": "Mislukt",
        "state:handled": "Mislukt, door u afgehandeld",
        "state:copilot_wait": "Wacht op Copilot",
        "state:service_wait": "Wacht op {service}",
        "state:reading": "Wordt gelezen",
        "state:waiting": "Wacht op de leverancier",
        "state:closed_itself": "Vanzelf afgesloten",
        "state:closed_by_you": "Door u afgesloten",
        "state:look": "Zelf bekijken",
        "state:looked": "Door u afgehandeld",
        "fail:unread": "het document is een scan zonder leesbare tekst",
        "fail:parser": "de assistent herkent de opmaak van dit document niet",
        "fail:copilot": "Copilot kon het document niet lezen",
        "fail:other": "er ging iets mis bij het verwerken van de zaak",
        "fail_step:start": "het openen van de bestanden van de zaak",
        "fail_step:po_versions": "het ophalen van de inkooporder",
        "fail_step:read_document": "het lezen van het document",
        "fail_step:version": "het kiezen van de versie van de inkooporder",
        "fail_step:entered": "het meenemen van wat u in Exact invoerde",
        "fail_step:match": "het koppelen van de regels van het document aan die van de inkooporder",
        "fail_step:compare": "het vergelijken van het document met de inkooporder",
        "fail_step:route": "het bepalen wat er met de verschillen gebeurt",
        "fail_step:execute": "het klaarzetten van wijzigingen en het versturen van berichten",
        "fail_step:result": "het opslaan van het resultaat",
        "look:scan": "het is een scan zonder leesbare tekst, en de assistent kon niet zien wat voor document het is",
        "look:many": "het noemt meer dan één inkooporder, en de assistent kon niet kiezen bij welke het hoort",
        "look:unsure": "het is een scan, en het nummer van de inkooporder dat de assistent las staat er zonder een artikelcode van die order",
        "look:supplier": ("het is een scan, en de inkooporder die de assistent las is van een andere leverancier dan de leverancier van het "
                          "adres waarvandaan het is verstuurd"),
        "look:unfirm": ("het is een scan, en het nummer van de inkooporder dat de assistent las is niet zeker: de regel is slecht gelezen, of een andere "
                        "order waarvan het nummer één cijfer afwijkt heeft ook een artikelcode van deze pagina"),
        "look:pages": "te veel gescande pagina's om te lezen",
        "look:stuck": "het bestand kon drie rondes achter elkaar niet worden gelezen en staat nog in de map van de assistent",
        "look:other": "de assistent kon het niet plaatsen",
        "field:price": "Prijs",
        "field:quantity": "Aantal",
        "field:unit": "Eenheid",
        "unit:pc": "st",
        "field:delivery_date": "Leverdatum",
        "field:line_presence": "Regel aanwezig",
        "field:required_info": "Vereiste informatie",
        "pair:matched": "aanwezig",
        "pair:split": "gesplitst",
        "pair:merged": "samengevoegd",
        "pair:combined": "regel {lines} samen bevestigd op één regel",
        "combined_and": "en",
        "kind:po_line_price": "Prijs van de orderregel",
        "kind:po_line_date": "Leverdatum van de orderregel",
        "kind:po_line_quantity": "Aantal van de orderregel",
        "kind:article_price": "Artikelprijs",
        "kind:attach_document": "Bevestiging bijgevoegd",
        "kind:detach_document": "Bevestiging verwijderd",
        "kind:set_status": "Status van de inkooporder",
        "reason:different": "Verschil",
        "reason:missing on the document": "Ontbreekt op het document",
        "reason:missing line": "Regel ontbreekt",
        "reason:extra line": "Extra regel",
        "reason:not in cart": "Niet in de winkelwagen",
        "reason:later": "Later dan besteld",
        "reason:earlier": "Eerder dan besteld",
        "reason:different currency": "Andere valuta",
        "reason:currency missing": "Valuta ontbreekt op het document",
        "reason:unknown price basis": "Prijseenheid onbekend",
        "reason:unknown unit conversion": "Omrekening van de eenheid onbekend",
        "reason:total only": "Alleen een totaalbedrag",
        "reason:match uncertain": "Koppeling van de regels onzeker",
        "reason:unreadable or unverified source": "Bron onleesbaar of niet gecontroleerd",
        "reason:price basis in doubt": "Prijseenheid in twijfel",
        "reason:no PO date": "Geen leverdatum op de inkooporder",
        "reason:merged line": "Samengevoegde regel",
        "reason:no PO price": "Geen prijs op de inkooporder",
        "reason:no PO quantity": "Geen aantal op de inkooporder",
        "reason:no PO unit": "Geen eenheid op de inkooporder",
        "reason:new supplier": "Nieuwe leverancier",
        "reason:supplier marked for review": "Leverancier gemarkeerd voor beoordeling",
        "reason:no version selected": "Geen versie van de inkooporder gekozen",
        "reason:reading incomplete: *": ("De lezing van de orderbevestiging is onvolledig. Regels die op het document staan maar in de "
                                         "lezing ontbreken: {count}. De assistent vroeg de leverancier niets en bereidde niets voor: "
                                         "controleer de orderbevestiging zelf."),
        "reason:scan cut off: lines below the edge are not on it": ("De scan is afgesneden: regels onder de rand staan er niet op. De "
                                                                    "assistent vroeg de leverancier niets en bereidde niets voor: "
                                                                    "controleer de orderbevestiging zelf, of vraag de leverancier om "
                                                                    "een volledige scan."),
        "reason:scan read badly: most lines of a page are below the confidence threshold": (
            "De scan is slecht te lezen: de tekstherkenning las de meeste regels van een pagina met te weinig zekerheid. De assistent vroeg de "
            "leverancier niets en bereidde niets voor: controleer de orderbevestiging zelf, of vraag de leverancier om een scherpere scan."),
        "reason:scan lines do not add up to the printed total": (
            "De regels van de scan tellen niet op tot het totaal dat erop staat. De assistent vroeg de leverancier niets en bereidde niets voor: "
            "controleer de orderbevestiging zelf, of vraag de leverancier om een volledige scan."),
        "reason:scan cannot be turned upright": (
            "De foto kon niet recht worden gezet: de tekstherkenning kon de regels van de pagina niet recht lezen. De assistent vroeg de leverancier "
            "niets en bereidde niets voor: controleer de orderbevestiging zelf, of vraag de leverancier om een rechte scan."),
        "reason:PO found otherwise than by the number recognition": ("Kijk na of dit de goede inkooporder is: de assistent vond haar niet "
                                                                     "aan het nummer achter een van de woorden van de nummerherkenning."),
        "reason:the list of changes to enter in Exact could not be read": ("De lijst In Exact invoeren kon niet worden gelezen: de "
                                                                           "assistent vergelijkt met de inkooporder zoals zij is "
                                                                           "opgenomen."),
        "reason:PO chosen by the items in the cart": ("Kijk na of dit de goede inkooporder is: de assistent koos haar op de artikelen in de "
                                                      "winkelwagen."),
        "reason:split line: parts differ": "Gesplitste regel: de delen verschillen",
        "reason:no delivery date on the document": "Geen leverdatum op het document",
        "reason:no lead time known for the supplier": "Geen levertijd bekend voor de leverancier",
        "reason:delivery date beyond the lead time plus the tolerance": "Leverdatum later dan de levertijd plus de marge",
        "reason:no price on the document": "Geen prijs op het document",
        "reason:quantity unknown for the price rule": "Aantal onbekend voor de prijscontrole",
        "reason:price above threshold": "Prijsverschil boven de drempel",
        "reason:PO total unknown": "Totaalbedrag van de inkooporder onbekend",
        "reason:cart: for the buyer": "Winkelwagen: voor de inkoper",
        "reason:messages off for this supplier": "De assistent stuurt deze leverancier uit zichzelf geen vragen",
        "reason:could not be placed": "Kon niet in de winkelwagen worden geplaatst",
        "reason:not covered by a rule": "Voor dit verschil is geen vaste aanpak",
        "reason:prepared change: apply by hand": "Voorbereide wijziging: met de hand doorvoeren",
        "reason:write failed: *": "Schrijfactie mislukt",
        "reason:write made, not verified: check in Exact": ("Wijziging in Exact gemaakt, maar de controle erna lukte niet: kijk in Exact of "
                                                            "de waarde klopt"),
        "reason:write outcome not known: check in Exact": ("Niet zeker of de wijziging in Exact is gemaakt: kijk in Exact welke waarde er "
                                                           "staat"),
        "reason:not applied: an earlier write failed *": "Niet uitgevoerd: een eerdere schrijfactie is mislukt",
        "reason:not applied: an earlier change waits for a look in Exact *": "Niet uitgevoerd: kijk eerst in Exact naar de eerdere wijziging",
        "reason:no address for the supplier": "Geen e-mailadres van de leverancier",
        "reason:message not sent": "Bericht niet verzonden",
        "reason:try-out document: nothing is sent": "Dit is een proefdocument: de assistent stuurt hierover niets naar een leverancier.",
        "reason:message bounced": "Bericht kwam terug",
        "reason:no answer in *": "Geen antwoord binnen de wachttijd",
        "reason:supplier answered: read the reply": "De leverancier heeft geantwoord: lees het antwoord",
        "reason:no question is open": "Er staat geen vraag meer open: besluit over deze zaak",
        "reason:run cut off after writes: check the write log": ("De assistent is tijdens deze zaak gestopt, nadat er al een wijziging of een "
                                                                  "bericht was gedaan. Er is niets opnieuw gedaan: laat de onderzoeker in het "
                                                                  "logboek van de zaak nakijken wat er al is gebeurd."),
        "reason:other": "Andere reden",

        # The words of the settings redesign (plan of 3 December 2026): each lane of the build adds its own under its anchor.
        # settings redesign: looks
        "look_choice": "Uiterlijk",
        "look_choice_help": "Hoe deze pagina eruitziet. De keuze blijft in deze browser op deze pc en verandert geen instelling.",
        "look:standaard": "Standaard",
        "look:grootboek": "Grootboek",
        "look:glas": "Liquid Glass licht",
        "look:glas-donker": "Liquid Glass donker",





        # settings redesign: rail
        "rail_state:connected": "Verbonden",
        "rail_state:not_connected": "Niet verbonden",
        "rail_state:lapsed": "Aanmelding verlopen",
        "rail_state:watched_folder": "Bewaakte map",
        "rail_state:set": "Ingesteld",
        "rail_state:partly": "{set} van {total} ingesteld",
        "rail_state:not_set": "Nog niet ingesteld",
        "rail_state:running": "Loopt",
        "rail_state:stopped": "Staat stil",
        "rail_state:unknown": "Onbekend",
        "rail_group:daily": "Dagelijks",
        "rail_group:setup": "Inrichting",
        "rail_group:state": "Stand",
        "test_mode_chip": "Proefstand aan",





        # settings redesign: rules
        "settings_short:price_pct": "De assistent wijzigt de prijs binnen dit percentage en het bedrag hieronder.",
        "settings_short:price_abs": "Het verschil per stuk maal het aantal. Daarboven komt het naar u.",
        "settings_short:lead_time_tolerance_days": "Een latere leverdatum binnen deze marge neemt de assistent over.",
        "settings_short:first_cases_review": "Tot zoveel zaken zijn afgesloten, komt elke zaak naar u (0: uit).",
        "settings_short:ask_wait_working_days": "Zonder antwoord binnen deze tijd komt de zaak naar u.",
        "settings_short:buyer_name": "Staat onder \"Inkoop\" in vragen en fiatteringsverzoeken; leeg: alleen \"Inkoop\".",
        "settings_short:digest": "Eén overzicht per dag, of een overzicht na elke zaak.",
        "settings_short:digest_time": "Het dagoverzicht komt bij de eerste ronde vanaf deze tijd.",
        "settings_short:buyer_email": "Voor het dagoverzicht en de kopie van vragen en fiatteringsverzoeken.",
        "settings_short:own_addresses": "In de proefstand stuurt de assistent berichten alleen hierheen.",
        "settings_short:language": "Taal van het dagoverzicht, de berichten en de balk in de webshop.",
        "settings_short:approver_email": "Wie de inkooporder opnieuw fiatteert na een wijziging boven de fiatteringsgrens.",
        "rules_more": "Meer uitleg",
        "rules_undo": "Ongedaan maken",
        "rules_changed": "Gewijzigd, nog niet opgeslagen",
        "rules_refused": "Niet opgeslagen",
        "rules_count:one": "1 wijziging in Uw regels",
        "rules_count:many": "{count} wijzigingen in Uw regels",
        "rules_one_change": "{field}: {old} \u2192 {new}",
        "rules_empty": "leeg",
        "settings_field:always_take_delivery_date": "Leverdatum van de leverancier altijd overnemen",
        "settings_help:always_take_delivery_date": "Aan: een latere leverdatum neemt de assistent altijd over, ook voorbij de levertijd plus de marge en ook van een leverancier zonder bekende levertijd. Een bevestiging zonder leverdatum en een regel die in delen wordt geleverd komen nog naar u, en een order boven de fiatteringsgrens gaat nog naar de fiatteur. Uit: zoals hierboven.",
        "settings_short:always_take_delivery_date": "Aan: ook een latere datum buiten de marge neemt de assistent over.",
        "settings_field:sender_as_supplier_address": "Geen e-mailadres bij de leverancier? Vraag de afzender van de e-mail",
        "settings_help:sender_as_supplier_address": "Aan: heeft een leverancier geen e-mailadres onder Leveranciers, dan gaat een vraag naar het adres waar de e-mail met de bevestiging vandaan kwam (het antwoordadres van die e-mail, anders de afzender). Een adres onder Leveranciers gaat altijd voor. Een e-mail die u zelf hebt doorgestuurd telt niet, en een bevestiging die niet per e-mail kwam heeft geen afzender: dan komt de zaak naar u, zoals nu. Het adres geldt alleen voor die ene zaak.",
        "settings_short:sender_as_supplier_address": "Aan: zonder adres gaat de vraag naar de afzender van de e-mail.",
        "settings_supplier_incoterm": "Leveringsconditie (Incoterm) mag ontbreken: geen vraag",
        "settings_supplier_price": "Prijsverschil altijd overnemen (bijvoorbeeld een dienstverlener)",
        "settings_supplier_column:rules": "Niet naar u",
        "suppliers_rule:incoterm": "Incoterm",
        "suppliers_rule:price": "Prijs",
        "rules_on": "aan",
        "rules_off": "uit",
        "rules_unit:percent": "%",
        "rules_unit:euro": "euro",
        "rules_unit:days": "dagen",
        "rules_unit:cases": "zaken",
        "rules_unit:working-days": "werkdagen",





        # settings redesign: suppliers
        "suppliers_search": "Zoek leverancier",
        "suppliers_search_placeholder": "Naam of e-mailadres",
        "suppliers_count": "{n} leveranciers",
        "suppliers_count_one": "1 leverancier",
        "suppliers_found": "{shown} van {total} leveranciers",
        "suppliers_without_email": "{n} zonder e-mailadres",
        "suppliers_none_found": "Geen leverancier gevonden voor \"{query}\".",
        "suppliers_no_email": "geen e-mailadres",
        "suppliers_no_lead_time": "geen levertijd",
        "suppliers_day": "dag",
        "suppliers_days": "dagen",
        "suppliers_column:lead_time": "Levertijd",
        "suppliers_new_title": "Nieuwe leverancier",
        "suppliers_remove_question": "{name} verwijderen? Alles wat voor deze leverancier is ingesteld, vervalt. Dit kan niet ongedaan worden gemaakt.",
        "suppliers_remove_yes": "Verwijderen",
        "suppliers_keep": "Laten staan",





        # settings redesign: mailbox
        "mailbox_setup": "Inrichting",
        "mailbox_row:mailbox": "Postvak",
        "mailbox_row:send": "Verzenden",
        "mailbox_row:read": "Documenten lezen",
        "mailbox_send:auto": "Automatisch",
        "mailbox_send:file": "Niets verzenden",
        "mailbox_send:smtp": "Via de SMTP-server",
        "mailbox_send:microsoft": "Via het postvak van de aanmelding",
        "mailbox_read:parser": "Zonder AI",
        "mailbox_read:llm": "Met Copilot",
        "mailbox_read:azure_openai": "Met Azure OpenAI",
        "mailbox_read:foundry": "Met Foundry",
        "mailbox_go:change": "Wijzigen",
        "mailbox_go:change_send": "Verzenden wijzigen",
        "mailbox_go:change_read": "Documenten lezen wijzigen",
        "mail_step_label": "{step}: {result}",
        "mail_result:ids": "ingevuld",
        "mail_result:ids_missing": "nog niet ingevuld",
        "mail_result:ids_unsaved": "ingevuld, nog niet opgeslagen",
        "mail_result:ids_optional": "niet ingevuld, niet nodig voor de bewaakte map",
        "mail_result:sign_in_optional": "niet aangemeld, niet nodig voor de bewaakte map",
        "mail_result:folder_optional": "geen map, de assistent werkt met de bewaakte map",
        "mail_result:send_auto": "automatisch",
        "mail_result:send_file": "niets verzenden",
        "mail_result:send_smtp": "via de SMTP-server",
        "mail_result:send_microsoft": "via het postvak van de aanmelding",
        "mail_result:signed_in": "aangemeld als {account}",
        "mail_result:not_signed_in": "niet aangemeld",
        "mail_result:lapsed": "aanmelding van {account} verlopen",
        "mail_result:no_folder": "nog geen map gekozen",
        "mail_result:orders": "inkooporders uit {folder}",
        "mail_result:no_key": "geen sleutel opgeslagen",





        # settings redesign: exact
        "exactview:setup": "Inrichting",
        "exactview:row:po": "1. Inkooporders per e-mail (pdf)",
        "exactview:row:numbers": "Nummerherkenning",
        "exactview:row:export": "2. Export van orderregels",
        "exactview:row:articles": "3. Export van artikelen",
        "exactview:row:tryout": "Proefstand",
        "exactview:open:set": "Instellen",
        "exactview:open:change": "Wijzigen",
        "exactview:open:tryout": "Proefdraaien",
        "exactview:mode:on": "Aan",
        "exactview:mode:off": "Uit",
        "exactview:steps": "Stappen van dit deel",
        "exactview:step:1": "Voorbeeld kiezen",
        "exactview:step:2": "Kolommen aanwijzen",
        "exactview:step:3": "Testen en opslaan",
        "exactview:next": "Volgende stap",
        "exactview:previous": "Vorige stap",
        "exactview:short:label": "De tekst die op de pdf direct voor de waarde staat.",
        "exactview:short:table_end": "De hele tekst van de regel direct onder de laatste orderregel.",
        "exactview:short:senders": "Adressen of domeinen met een komma ertussen; andere afzenders gelden als orderbevestiging.",





        # settings redesign: state
        "assistant_lead": "Wat de assistent nu doet en of alles nog werkt. Hier stelt u niets in.",
        "assistant_row:pass": "Laatste ronde",
        "assistant_row:launcher": "De starter",
        "assistant_row:stop": "STOP-bestand",
        "assistant_row:waiting": "Wachten op {service}",
        "assistant_row:store": "Beveiligde opslag",
        "assistant_word:no_pass": "Nog geen ronde",
        "assistant_word:launcher_on": "Draait",
        "assistant_word:launcher_off": "Draait niet",
        "assistant_word:given_up": "Gestopt na fouten",
        "assistant_word:stop": "Aanwezig",
        "assistant_word:orders_one": "1 inkooporder",
        "assistant_word:orders_many": "{n} inkooporders",
        "assistant_word:store": "Geweigerd",
        "assistant_detail:launcher_one": "sinds {since} · de assistent is 1 keer gestart",
        "assistant_detail:launcher_many": "sinds {since} · de assistent is {n} keer gestart",
        "assistant_detail:launcher_off": "De assistent is met de hand gestart, of staat stil.",
        "assistant_detail:orders": "inkooporder {orders}",

        # The words of round 2 of the redesign (plan of 4 December 2026): each lane of round 2 adds its own under its anchor.
        # round 2: frame





        # round 2: review
        # Beoordelen in layout B (plan of 4 December 2026, Task 2): the heading of the case list, the short decision words (each with
        # today's full sentence, "confirm" to "unresolved", as its title), the fold of a point's two source lines, the state word of a
        # point, the second line of the case title in the decision panel, the second line of a case and of a document in the list, and
        # the heading in the list over a case on screen that left it; and (gate of round 2) the count of a document frame's pages.
        "review_cases": "Zaken",
        "review_pages_one": "1 pagina",
        "review_pages": "{n} pagina's",
        "short:confirm": "Overnemen",
        "short:keep": "Houden",
        "short:ask": "Vragen",
        "short:unresolved": "Onopgelost",
        "review_source": "Bron",
        "review_evidence": "Toon op documenten",
        "review_evidence_point": "Toon op documenten voor punt {n}",
        "review_return_point": "Terug naar punt {n}",
        "review_next_point": "Volgend open punt",
        "point_open": "Te besluiten",
        "point_decided": "Besloten",
        # package P31, part 12c: the help beside a point (aid/review/point_help.py)
        "earlier_title": "Andere prijzen van dit artikel ({n})",
        "earlier_more": "Nog {n} oudere prijzen staan hier niet.",
        "earlier:order": "{price} · inkooporder, versie {version}{day}",
        "earlier:look": "{price} · inkooporder, uit de export {file}{day}",
        "earlier:ticked": "{price} · lijst {tab}, door u afgevinkt{day}",
        "earlier:seen": "{price} · lijst {tab}, gezien in versie {version} van de inkooporder{day}",
        "earlier:seen_export": "{price} · lijst {tab}, gezien in een export uit Exact{day}",
        "earlier:written": "{price} · lijst {tab}, door de assistent in Exact gezet{day}",
        "earlier:list": "{price} · inkoopprijs op het tabblad {list_tab}, uit de export {file}{day}",
        "earlier:list_now": "{price} · inkoopprijs op het tabblad {list_tab} nu, met wat u sindsdien hebt ingevoerd",
        "help_lead_text": ("De assistent kent geen levertijd van {supplier}. Typ het aantal dagen en druk op de knop: de assistent bewaart "
                           "het bij de instellingen en gebruikt het bij de volgende zaken van deze leverancier."),
        "help_lead_save": "Levertijd opslaan",
        "help_lead_empty": "Vul eerst het aantal dagen in.",
        "help_lead_saved": ("Opgeslagen. Levertijd van {supplier} in dagen: {days}. De assistent gebruikt dit vanaf de volgende ronde, "
                            "binnen een minuut."),
        "help_address_text": ("Van {supplier} is geen e-mailadres bekend. Typ het adres en druk op de knop: de assistent bewaart het bij "
                              "de instellingen."),
        "help_address_text_sender": ("Van {supplier} is geen e-mailadres bekend. De bevestiging kwam binnen van het adres hieronder: druk op "
                                     "de knop om dat adres te bewaren, of typ een ander adres."),
        "help_address_save": "Adres opslaan",
        "help_address_empty": "Vul eerst een e-mailadres in.",
        "help_address_saved": "Opgeslagen. Het adres van {supplier} is {address}. Een vraag aan {supplier} gaat vanaf nu naar dit adres.",
        "help_lead_conflict": "Er is intussen een andere levertijd van {supplier} opgeslagen: {days} dagen; niets gewijzigd.",
        "help_address_conflict": "Er is intussen een ander adres van {supplier} opgeslagen: {address}; niets gewijzigd.",
        "help_unavailable": "Dit kan hier niet worden opgeslagen.",
        "review_case_line": "{items} · binnengekomen {time}",
        "review_list_line": "{items} · {time}",
        "review_list_gone": "Niet meer op de lijst",





        # round 2: p25
        "p25_unpaired:heading": "Regel {n}: niet gekoppeld",
        "p25_unpaired:unsure": "Regel {n} van de leverancier kon niet aan een regel van de inkooporder worden gekoppeld: de artikelcode kon niet zeker worden gelezen, dus is niets van deze regel vergeleken.",
        "p25_unpaired:missing": "Regel {n} van de leverancier kon niet aan een regel van de inkooporder worden gekoppeld: de artikelcode ontbreekt, dus is niets van deze regel vergeleken.",
        "p25_unpaired:other": "Regel {n} van de leverancier kon niet zeker aan een regel van de inkooporder worden gekoppeld, dus is niets van deze regel vergeleken.",
        "p25_unpaired:apart": "De onderdelen van dit punt zijn elk apart besloten.",





        # round 2: compact
        "compact_group:handle": "Wat de assistent zelf mag afhandelen",
        "compact_group:messages": "Vragen, berichten en fiattering",
        "compact_group:digest": "Dagoverzicht, taal en uiterlijk",
        "compact_from": "vanaf",
        "compact_close": "Sluiten",
        "compact_open": "Openen",
        "compact_state:done": "Klaar",
        "compact_state:attention": "Nog te doen",
        "compact_state:problem": "Probleem",
        "compact_state:info": "Niet nodig",
        "compact_mail_intro": "Met een Microsoft-aanmelding leest de assistent zelf een map van het postvak.",
        "compact_exact_intro": "De assistent leest wat Exact levert; zonder verbinding verandert hij niets.",
        "compact_look": "Alleen in deze browser.",
        "compact_time": "Komt met de eerste ronde van de assistent daarna.",





        # round 2: other
        # Task 5 of round 2, the other tabs: "other_column:<column>" a head of the table of "In Exact invoeren" (aid/review/hand_list.py,
        # table_rows), "other_field:<kind>" the field a change of that kind changes, "other_article" the order cell of an article price,
        # "other_back" the mark of a put-back, "other_back_before" the new value of an article price put back to the price before it,
        # "other_ticked" and "other_tick_all" the words of the tick-all, "other_drop" and "other_drop_types" (with
        # "other_drop_types_export" while the export's columns are set) the words of the drop zone of "Bestanden", "other_setup" the
        # button beside the notice of "Prijslijst" that opens part 3 of Koppeling met Exact.
        "other_column:tick": "Aanvinken",
        "other_column:order": "Inkooporder",
        "other_column:supplier": "Leverancier",
        "other_column:line": "Regel",
        "other_column:item": "Artikel",
        "other_column:field": "Veld",
        "other_column:old": "Oud",
        "other_column:new": "Nieuw",
        "other_field:po_line_price": "Prijs",
        "other_field:po_line_date": "Leverdatum",
        "other_field:po_line_quantity": "Aantal",
        "other_field:article_price": "Inkoopprijs",
        "other_article": "Artikelprijs",
        "other_back": "Terugzetten",
        "other_back_before": "prijs van daarvoor",
        "other_ticked": "{n} van {m} aangevinkt",
        "other_tick_all": "Alles aanvinken",
        "other_drop": "Sleep een bestand hierheen of klik om te kiezen",
        "other_drop_types": "pdf, png of e-mail (.eml), één bestand",
        "other_drop_types_export": "pdf, png, e-mail (.eml) of een export uit Exact (Excel of csv), één bestand",
        "other_drop_types_pictures": "pdf, png, jpeg, tiff of e-mail (.eml), één bestand",
        "other_drop_types_export_pictures": "pdf, png, jpeg, tiff, e-mail (.eml) of een export uit Exact (Excel of csv), één bestand",
        "other_setup": "Instellen",
        "other_column:date": "Datum",
        "other_column:file": "Bestand",
        "other_column:note": "Opmerking",
    },
    "en": {
        "title": "Inkoopassistent",
        "language": "Language",
        "case": "Case",
        "refresh": "Refresh the list",
        "no_case": "Choose a case first.",
        "document": "Supplier's document",
        "po_document": "Purchase order",
        "flags": "Differences",
        "matches": "Matches",
        "uncompared": "Could not compare",
        "decisions": "Decisions",
        "decision": "Decision",
        "confirm": "Take the supplier's value",
        "keep": "Keep the purchase order's value",
        "ask": "Ask the supplier",
        "unresolved": "Leave unresolved",
        "article_update": "Also update the article price",
        "banner": "This change sends the purchase order through approval again",
        "close": "Close the case",
        "undo": "Undo",
        "undo_choice": "Write",
        "item": "Item",
        "field": "Field",
        "line": "Line",
        "po_value": "Purchase order",
        "doc_value": "Supplier",
        "reason": "Reason",
        "po_source": "Purchase order source",
        "doc_source": "Supplier source",
        "saved": "Decision on {item} saved.",
        "refused": "This decision cannot be taken here.",
        "case_closed": "This case is already closed: no decision was saved.",
        "case_unreadable": "This case cannot be read now: refresh the list and try again in a moment.",
        "new_status": "The case is now: {status}.",
        "write_stopped": "A write did not go through ({write}): {error}. The case stays for review.",
        "not_closed": "This case cannot be closed: it is no longer for review.",
        "undone": "Undone: {write}.",
        "not_undone": "Nothing undone: this write was undone already or cannot be undone.",
        "undo_failed": "The undo failed.",
        "write_refused": "The write was refused",
        "message_not_sent": "A message was not sent; the case stays for review.",
        "message_filed": "The message was not sent but written as a file ({folder}): the settings have messages written as files.",
        "not_sent:sign_in": "The Microsoft sign-in has lapsed: sign in again under Settings, Mailbox and AI, and close the case again.",
        "not_sent:unreachable": "The mailbox or the mail server could not be reached: close the case again later.",
        "not_sent:refused": "The mailbox or the mail server refused the message: pass this on to the researcher.",
        "not_sent:no_mailbox": "No mailbox is connected: connect a mailbox under Settings, Mailbox and AI, and close the case again.",
        "not_sent:no_password": "The mail server's password is not set: pass this on to the researcher.",
        "not_sent:settings": "The settings cannot be read now: nothing was sent. Pass this on to the researcher.",
        "not_sent:document": "The case's document cannot be read now: nothing was sent.",
        "not_sent:no_address": "There is no e-mail address for the supplier: fill it in under Settings, Suppliers, and close the case again.",
        "not_sent:test_mode": ("Test mode: an address of the message is not among your own addresses, so nothing was sent. If it is your "
                               "own address, add it under \"Your own addresses in the test mode\" in Settings, Your rules, and close the "
                               "case again."),
        "message_unconfirmed": ("Not sure whether the message was sent: the mailbox gave no confirmation. Look in Sent items. If it is not "
                                "there, the case comes back to you after the wait and you ask the question again."),
        "reply_unread": "A reply filed with this case cannot be read now: close the case again in a moment.",
        "question_open": "A question to the supplier is open",
        "decisions_damaged": "The decisions of this case cannot be read ({file}).",
        "waiting_hint:po": ("The assistant does not know purchase order {number} yet. When that purchase order comes in from Exact, the "
                            "assistant checks this confirmation again by itself; you need not decide anything here. If it stays away, give "
                            "the PDF of the purchase order or the e-mail from Exact on the tab Files. If {number} is not one of your "
                            "purchase order numbers, decide on this case yourself."),
        "waiting_hint:version": ("The assistant does not know version {version} of purchase order {number} yet. When that version comes in "
                                 "from Exact, the assistant checks this confirmation again by itself; you need not decide anything here. If "
                                 "it stays away, give the PDF of that version or the e-mail from Exact on the tab Files."),
        "entered_values": ("Since this purchase order was filed, this was entered in Exact: {changes}. The assistant compares with these "
                           "values."),
        "entered:price": "line {line}: price {value}",
        "entered:delivery_date": "line {line}: delivery date {value}",
        "entered:quantity": "line {line}: quantity {value}",
        "entered_unread": ("The list Enter in Exact could not be read: the assistant compares with the purchase order as it was "
                           "filed."),
        # The reply of a supplier above the decisions (P31, Task 9): the heading, the sender, the attachments, the lines for a reply
        # with no text and for a reply that cannot be read.
        "replies_title_one": "Reply from the supplier",
        "replies_title_many": "{n} replies from the supplier, the newest first",
        "replies_from": "From",
        "replies_from_unknown": "From an unknown sender",
        "replies_attachments": "Attachments",
        "replies_no_text": "This reply holds no text.",
        "replies_unreadable": "A reply from the supplier cannot be read ({file}). Look in your mailbox.",
        "choose_write": "Choose a write first.",
        "review_tab": "Review",
        "hand_tab": "Enter in Exact",
        "hand_tab_count": "Enter in Exact ({n})",
        "hand_tab_unread": "Enter in Exact (?)",
        "hand_intro": "There is no connection to Exact yet. Enter these changes in Exact and tick what you have entered.",
        "hand_nothing": "There is nothing to enter. New changes appear here automatically after a check or a decision on Review.",
        "hand_block_po": "Purchase order {number} ({supplier})",
        "hand_block_po_alone": "Purchase order {number}",
        "hand_block_articles": "Article prices",
        "hand_row:po_line_price": "line {line} ({item}): price {old} → {new}",
        "hand_row:po_line_date": "line {line} ({item}): delivery date {old} → {new}",
        "hand_row:po_line_quantity": "line {line} ({item}): quantity {old} → {new}",
        "hand_row:article_price": "article {item}: purchase price {old} → {new}",
        "hand_row:article_price_unrecorded": "article {item}: new purchase price {new} (no previous price recorded for this change)",
        "hand_row:article_price_back": "article {item}: purchase price {old} back to the price before it",
        "hand_unknown": "unknown",
        "hand_empty": "empty",
        "hand_copy": "Copy {text}",
        "hand_copy:order": "Copy {text}, purchase order number",
        "hand_copy:article": "Copy {text}, item code",
        "hand_copy:value": "Copy {text}, new value",
        "hand_copied": "Copied: {text}",
        "hand_copy_failed": "Copying did not work. Type {text} into Exact.",
        "hand_copy_done": "Copied",
        "hand_copy_not_done": "Not copied",
        "hand_week": "week {week} ({year}): {first} to {last}",
        "hand_week_name": "week {week} ({year})",
        "date_check:in": "{po} falls in {doc}.",
        "date_check:before": "{po} does not fall in {doc}: {days} before.",
        "date_check:after": "{po} does not fall in {doc}: {days} after.",
        "date_check:day": "{n} day",
        "date_check:days": "{n} days",
        "hand_hint": "Note: after this change the purchase order must be approved again.",
        "hand_entered": "The ticked rows have been entered",
        "hand_entered_count": "The ticked rows have been entered ({n})",
        "hand_dropped": "Do not enter the ticked rows",
        "hand_dropped_count": "Do not enter the ticked rows ({n})",
        "hand_block": "Purchase order or article prices",
        "hand_block_entered": "All of this has been entered",
        "hand_pricelist": "Price list",
        "hand_pricelist_entered": "All article prices of this price list have been entered",
        "hand_tick_first": "Tick what you mean first.",
        "hand_choose_first": "Choose what you mean first.",
        "hand_entered_one": "1 change noted as entered in Exact.",
        "hand_entered_many": "{n} changes noted as entered in Exact.",
        "hand_dropped_one": "1 change is dropped: the assistant no longer asks for it.",
        "hand_dropped_many": "{n} changes are dropped: the assistant no longer asks for them.",
        "hand_nothing_noted": ("Nothing was noted: the ticked rows are no longer open (already handled, or replaced by a newer value). The "
                               "list has been updated."),
        "hand_unreadable_one": "1 line of the list could not be read; refresh the list in a minute.",
        "hand_unreadable_many": "{n} lines of the list could not be read; refresh the list in a minute.",
        "hand_put_back_row": "Put back: {row}",
        "hand_exact_shows": "Exact now shows {value}.",
        "hand_tick_ended": ("You ticked this, but the purchase order that came in afterwards shows {value}. Enter the change in Exact, or "
                            "tick again if it is already there."),
        "hand_tick_ended_unfound": ("You ticked this, but this line cannot be found in the purchase order that came in afterwards. Look in "
                                    "Exact whether the change is there and tick again, or take the row off the list."),
        "hand_tick_ended_exact": ("The assistant put this into Exact, but the purchase order that came in afterwards shows {value}. Enter "
                                  "the change in Exact, or tick the row off if it is already there."),
        "hand_tick_ended_unfound_exact": ("The assistant put this into Exact, but this line cannot be found in the purchase order that came "
                                          "in afterwards. Check in Exact whether the change is there and tick the row off, or take the row "
                                          "off the list."),
        "hand_list_changed": ("The list Enter in Exact cannot be read: the file was changed outside the assistant. Pass this on to the "
                              "researcher."),
        "hand_done": "Handled in the last 14 days",
        "hand_done_empty": "No handled changes in the last 14 days yet. Changes you tick off or drop appear here.",
        "hand_done_ticked": "(ticked by you on {date})",
        "hand_done_seen": "(seen in version {n} of the purchase order)",
        "hand_done_dropped": "(not entered, on {date})",
        "hand_done_choice": "Handled change",
        "hand_reopen": "Put on the list again",
        "hand_put_back": "Put old value on the list",
        "hand_reopened": "The row is on the list again.",
        "hand_reopen_seen": "The assistant saw this change in Exact itself. Choose Put old value on the list if the old value must return.",
        "hand_reopen_not": "The change does not return to the list: there is another change for the same line or article by now.",
        "hand_put_back_listed": "Not put back in Exact yet. The list now holds: {row}. Enter the old value in Exact and tick the row.",
        "hand_put_back_other": ("Note: {old} is the value of the purchase order as the assistant read it; {source} showed {value}. "
                                "Look in Exact which value goes back."),
        "hand_put_back_source:marks": "the list (an earlier change that was entered)",
        "hand_put_back_source:look": "the purchase order as the assistant last saw it",
        "hand_put_back_listed_empty": "Not put back in Exact yet. The list now holds: {row}. Empty the field in Exact and tick the row.",
        "hand_put_back_on_list": "The put-back is on the list already.",
        "hand_put_back_done": "This change was put back already.",
        "hand_put_back_unknown": "The assistant does not know the old price of this article; put it back in Exact yourself.",
        "hand_put_back_not_entered": "This change was not entered; there is nothing to put back in Exact.",
        "hand_put_back_cannot": "The assistant cannot put this change back; put the old value back in Exact yourself.",
        "hand_confirmations": "Confirmations to attach",
        "hand_confirmation": "{date}: purchase order {number} ({supplier}), file {file}",
        "hand_confirmation_alone": "{date}: purchase order {number}, file {file}",
        "hand_attach_only": "attach only: something is still open",
        "hand_put_back_newer_open": ("Cannot put back now: a newer change is on the list, {row}. Drop that one first; then you can put this "
                                     "change back."),
        "hand_put_back_newer_entered": ("Cannot put back now: a newer change was entered, {row}. Put that one back first and tick its put-back "
                                        "off; then you can put this change back."),
        "hand_put_back_lost": ("Cannot put back now: the put-back would not reach the list. Nothing was written; pass this on to the "
                               "researcher."),
        "hand_put_back_not_needed": ("No need to put back: the list already holds a change to the old value, {row}. Enter it in Exact and "
                                     "tick it off."),
        "hand_put_back_newer_never": ("Cannot put back now: a newer change was entered, {row}, which the assistant cannot put back. Put the "
                                      "old value back in Exact yourself."),
        "hand_reopen_put_back": "This change was put back; it does not come back on the list.",
        "hand_done_choose_first": "Choose a change under Handled change first.",
        "hand_done_seen_export": "(seen in an export from Exact)",
        "hand_exact": "Put the ticked rows into Exact",
        "hand_intro_route": ("The assistant puts something into Exact only when you ask it to. Tick the rows and press Put the ticked "
                             "rows into Exact, or enter the changes in Exact yourself and tick what you have entered."),
        "hand_exact_written_one": "1 change put into Exact.",
        "hand_exact_written_many": "{n} changes put into Exact.",
        "hand_exact_unmarked_one": ("1 change is in Exact, but its row was not ticked off: it was no longer open, or the list could not "
                                    "be updated. If the row is still on the list, tick it off yourself."),
        "hand_exact_unmarked_many": ("{n} changes are in Exact, but their rows were not ticked off: they were no longer open, or the list "
                                     "could not be updated. If the rows are still on the list, tick them off yourself."),
        "hand_exact_not_made_one": "1 change was not put into Exact.",
        "hand_exact_not_made_many": "{n} changes were not put into Exact.",
        "hand_exact_unsure_one": "It is not certain whether 1 change is in Exact: check in Exact and tick the row off if it is there.",
        "hand_exact_unsure_many": "It is not certain whether {n} changes are in Exact: check in Exact and tick off what is there.",
        "hand_exact_handed_over_one": ("1 change was handed over to Exact and has not been applied yet: check Exact later and tick the row "
                                       "off once it is there."),
        "hand_exact_handed_over_many": ("{n} changes were handed over to Exact and have not been applied yet: check Exact later and tick "
                                        "off what is there."),
        "hand_exact_passed_one": ("1 ticked row was passed over: the assistant does not put it into Exact itself. If the row is still on "
                                  "the list, handle it yourself."),
        "hand_exact_passed_many": ("{n} ticked rows were passed over: the assistant does not put them into Exact itself. If the rows are "
                                   "still on the list, handle them yourself."),
        "hand_exact_stop:settings": ("The settings cannot be read now: the assistant puts nothing into Exact. Pass this on to the "
                                     "researcher."),
        "hand_exact_stop:test_mode": ("The assistant puts changes into Exact in the test mode only, and then into the test Exact only; "
                                      "the test mode is off."),
        "hand_exact_stop:live": "The connection points to the live Exact; the assistant puts nothing into it.",
        "hand_exact_stop:unavailable": ("The connection to Exact is not available now. Try again later, or enter the changes in Exact "
                                        "yourself."),
        "hand_exact_stop:log": ("The log of the connection to Exact cannot be read or written now: the assistant puts nothing into Exact. "
                                "Pass this on to the researcher."),
        "hand_exact_unsure_row": "It is not certain whether this is in Exact: check in Exact and tick the row off if it is there.",
        "hand_exact_handed_over_row": ("Handed over to Exact but not applied yet: check Exact later and tick the row off once it is "
                                       "there."),
        "hand_done_written": "(put into Exact by the assistant on {date})",
        "hand_reopen_written": "The assistant put this change into Exact itself. Choose Put old value on the list if the old value must return.",
        "hand_exact_stop:error": ("Something unexpected went wrong: the assistant has stopped putting changes into Exact. Pass this on to "
                                  "the researcher."),
        "hand_exact_replaced_one": ("1 change was put into Exact, but by now a newer change for the same line or article is on the list, "
                                    "with another value: enter that one in Exact or drop it."),
        "hand_exact_replaced_many": ("{n} changes were put into Exact, but by now newer changes for the same lines or articles are on the "
                                     "list, with other values: enter those in Exact or drop them."),
        "hand_exact_unticked_row": "The assistant put this into Exact, but could not tick the row off: tick it off yourself.",
        "hand_exact_put_back_hand_row": ("The assistant does not enter this put-back in Exact itself: enter it yourself and tick the row "
                                         "off."),
        "hand_exact_put_back_other_row": ("The assistant does not enter this put-back in Exact itself. Before the assistant put the change "
                                          "into Exact, Exact showed {value}. Check in Exact which value should go back, put it back "
                                          "yourself and tick the row off."),
        "hand_put_back_source:route": "Exact itself (read before the assistant put the change in)",
        "hand_exact_put_back_empty_row": ("The assistant does not enter this put-back in Exact itself. Before the assistant put the change "
                                          "into Exact, this field in Exact was empty. Check in Exact which value should go back, put it "
                                          "back yourself and tick the row off."),
        "hand_exact_put_back_unread_row": ("The assistant does not enter this put-back in Exact itself. The connection did not read what "
                                           "Exact showed before the assistant put the change in. Check in Exact which value should go "
                                           "back, put it back yourself and tick the row off."),
        "hand_put_back_other_route_empty": ("Note: before the assistant put the change into Exact, this field in Exact was empty. Check in "
                                            "Exact which value should go back."),
        "hand_put_back_other_route_unread": ("Note: the connection did not read what Exact showed before the assistant put the change in. "
                                             "Check in Exact which value should go back."),
        "files_tab": "Files",
        "files_title": "Add a file",
        "files_intro": "Choose a purchase order or order confirmation, then give the file to the assistant.",
        "files_intro_export": "Choose a purchase order, order confirmation or Exact export, then give the file to the assistant.",
        "files_intro_pictures": ("Give a purchase order from Exact (PDF) or an order confirmation (PDF, e-mail, or a scan or photo as PNG, "
                                 "JPEG or TIFF) here; the assistant handles it within a minute."),
        "files_intro_export_pictures": ("Give a purchase order from Exact (PDF), an order confirmation (PDF, e-mail, or a scan or photo as "
                                        "PNG, JPEG or TIFF) or an export from Exact (Excel or CSV) here; the assistant handles it within a "
                                        "minute."),
        "files_choose": "Choose a file",
        "files_give": "Give to the assistant",
        "files_recheck": "Check again",
        "files_duplicate_found": ("This confirmation (purchase order {number}) was already checked before. Press Check again to open a new "
                                  "case without deleting other cases or decisions."),
        "files_duplicate_found_unknown": ("This confirmation was already checked before (purchase order number unknown). Press Check again to "
                                          "open a new case without deleting other cases or decisions."),
        "files_recheck_started": ("Purchase order {number} will be checked again. The assistant handles the new case at its next pass, within "
                                  "a minute; other cases and decisions stay as they were."),
        "files_recheck_started_unknown": ("This confirmation will be checked again. The assistant handles the new case at its next pass, within "
                                          "a minute; other cases and decisions stay as they were."),
        "files_recheck_none": "Choose a confirmation that was already checked before.",
        "files_accepted": "{name} is queued. The result appears under Handled last after processing.",
        "files_refused:type": "{name} was not accepted: the assistant reads PDF, PNG and e-mail (.eml).",
        "files_refused:type_export": "{name} was not accepted: the assistant reads PDF, PNG, e-mail (.eml) and an export from Exact (Excel or CSV).",
        "files_refused:type_pictures": "{name} was not accepted: the assistant reads PDF, PNG, JPEG, TIFF and e-mail (.eml).",
        "files_refused:type_export_pictures": ("{name} was not accepted: the assistant reads PDF, PNG, JPEG, TIFF, e-mail (.eml) and an export "
                                               "from Exact (Excel or CSV)."),
        "files_refused:empty": "{name} was not accepted: the file is empty.",
        "files_refused:export": ("{name} was not accepted: the assistant reads an export from Exact only once its columns are set under "
                                 "Settings, Connection to Exact."),
        "files_choose_first": "Choose a file first.",
        "files_done": "Handled last",
        "files_column:time": "Time",
        "files_column:file": "File",
        "files_column:what": "What the assistant did",
        "review_tab_count": "Review ({n})",
        "chip:review": "For review: {n}",
        "chip:failed": "Failed: {n}",
        "chip:copilot_wait": "Waiting for Copilot: {n}",
        "chip:service_wait": "Waiting for {service}: {n}",
        "chip:waiting": "Waiting for supplier: {n}",
        "chip:closed_itself": "Closed by itself: {n}",
        "strip_pass": "Last pass: {time}",
        "strip_mailbox:read": "Mailbox read at {last}",
        "strip_mailbox:unread": "Mailbox connected since {since}, not read yet",
        "strip_mailbox:pending": "Mailbox connects at the next pass",
        "strip_mailbox:off": "No mailbox: the assistant reads the watched folder",
        "strip_reader:parser": "Documents read without AI",
        "strip_reader:llm": "Documents read with Copilot",
        "strip_reader:azure_openai": "Documents read with Azure OpenAI (made-up documents)",
        "strip_reader:foundry": "Documents read with Foundry (made-up documents)",
        "strip_updated": "Updated at {time}",
        "problem:no_pass": "No pass of the assistant since {time}",
        "problem:no_pass_ever": "The assistant has not made a pass yet",
        "problem:stopped": "The assistant is stopped: a STOP file is there",
        "problem:given_up": "The launcher no longer starts the assistant after repeated errors",
        "problem:store": "Signing in is not possible: the protected store is refused",
        "problem:lapsed": "Mailbox not connected: the sign-in has lapsed",
        "problem:copilot_down_one": "Copilot is not working since {since}: 1 case waits",
        "problem:copilot_down_many": "Copilot is not working since {since}: {n} cases wait",
        "problem:service_wait_one": ("1 document waits for {service}: reading does not work now. Check the key and the fields of "
                                     "{service} under Mailbox and AI and press {save} there: the page then tests the service again "
                                     "and says what is wrong. If it still does not work, pass this on to the researcher."),
        "problem:service_wait_many": ("{n} documents wait for {service}: reading does not work now. Check the key and the fields of "
                                      "{service} under Mailbox and AI and press {save} there: the page then tests the service again "
                                      "and says what is wrong. If it still does not work, pass this on to the researcher."),
        "problem:copilot_refused_one": "Copilot refused the document of 1 case",
        "problem:copilot_refused_many": "Copilot refused the documents of {n} cases",
        "act:assistant": "Open the assistant's state",
        "act:connections": "Open Mailbox and AI",
        "review_all": "All cases of the last 7 days ({n})",
        "review_all_none": "No case came in during the last 7 days.",
        "all_column:time": "Came in",
        "all_column:case": "Case",
        "all_column:state": "State",
        "all_column:todo": "What you do",
        "todo:review": "Choose the case in the list.",
        "todo:waiting_po": "Nothing to do: the assistant looks again once the purchase order from Exact is in.",
        "todo:failed": "Choose the case in the list and handle the confirmation yourself in Exact.",
        "todo:copilot_wait": "Nothing to do: the assistant tries again at its next pass.",
        "todo:service_wait": "Check the key and the fields of {service} under Mailbox and AI; the assistant tries again at its next pass.",
        "todo:reading": "Nothing to do: the assistant is reading the document now.",
        "todo:waiting": "Nothing to do: the case comes back when the supplier answers or when the wait is over.",
        "todo:closed_changes": "Enter the changes in Exact: tab Enter in Exact.",
        "todo:nothing": "Nothing to do.",
        "review_pick": "Choose a case in the list, or open the oldest.",
        "review_pick_none": "No cases wait for your decision. A new case appears here by itself.",
        "review_open_oldest": "Open the oldest case",
        "review_open_next": "Open the next case",
        "review_next_preview": "Next in queue: {case}",
        "review_recheck": "Check again",
        "review_recheck_pick": "Check a case again",
        "review_recheck_started": ("Purchase order {number} is queued to be checked again. The assistant handles the new case at its next "
                                   "pass, within a minute."),
        "review_recheck_started_unknown": ("The case is queued to be checked again. The assistant handles the new case at its next pass, "
                                           "within a minute."),
        "review_recheck_pick_first": "Choose a case to check again first.",
        "review_recheck_failed": "Checking again did not succeed: this case cannot be checked again.",
        "review_gone": "Purchase order {po} is no longer on the list: the case was closed or replaced meanwhile. Choose another case.",
        "review_gone_handled": "Purchase order {po} is no longer on the list: it was noted as handled meanwhile. Choose another case.",
        "case_failed_look": "failed, look yourself",
        "case_failed_handled": "failed, handled by you",
        "failed_notice": ("**The assistant could not finish this case:** {reason}.{step} Look at the supplier's document and handle the confirmation "
                          "yourself in Exact. Then press Mark as handled; the case then leaves the list."),
        "failed_step": "It went wrong while {step}.",
        "handled_go": "Mark as handled",
        "handled_done": "Purchase order {po} is noted as handled by you and is no longer on the list.",
        "chip:look": "To look at: {n}",
        "todo:look": "Choose the document in the list, look at it and handle it yourself.",
        "item_name": "Document {file}",
        "item_label": "Document {file}: look yourself, {time}",
        "item_label_handled": "Document {file}: handled by you, {time}",
        "item_notice": ("**The assistant could not place this document:** {reason}. Look at the document and handle it yourself in Exact. "
                        "Then press Mark as handled; the document then leaves the list."),
        "item_missing": "The document is no longer on this PC: look for it in your mailbox, in the e-mail of {time}.",
        "item_handled_done": "The document {file} is noted as handled by you and is no longer on the list.",
        "item_gone": "The document {file} is no longer on the list: it was noted as handled meanwhile. Choose another case.",
        "place_choice": "Which purchase order does this belong to?",
        "place_info": ("The assistant puts the most likely purchase orders first. You can also type the number of a purchase order "
                       "the assistant knows."),
        "place_go": "Open as a confirmation of this purchase order",
        "place_option": "Purchase order {po} ({supplier})",
        "place_option_bare": "Purchase order {po}",
        "place_reason_line": "{option}: {why}",
        "place_reasons_title": "Why the assistant names these purchase orders:",
        "place_why:number": "the number of this purchase order is in the document or the e-mail",
        "place_why:number_codes": ("the number of this purchase order is in the document or the e-mail, and {count} of its item "
                                   "codes are on the document"),
        "place_why:codes": "{count} of the {total} item codes are on the document",
        "place_why:sender": "the sender is the supplier of this purchase order",
        "place_why:sender_one": ("the sender is the supplier of this purchase order, and the total or the number of lines matches "
                                 "the document"),
        "place_why:sender_two": ("the sender is the supplier of this purchase order, and the total and the number of lines match "
                                 "the document"),
        "place_warn:order": "**Note:** the document names another purchase order: {names}.",
        "place_warn:sender": "**Note:** the sender belongs to supplier {names}, this purchase order is from {supplier}.",
        "place_warn:document": "**Note:** the document names supplier {names}, this purchase order is from {supplier}.",
        "place_none": "Choose a purchase order first, or type the number of a purchase order the assistant knows.",
        "place_unknown": ("The assistant does not know purchase order {po}: choose another, or type the number of a purchase order "
                          "the assistant knows."),
        "place_scan_failed": ("Text recognition (OCR) of this document failed, so it was not opened: the assistant would read a scan without being "
                              "able to check what it reads. Try again later, or look at the document yourself."),
        "place_done": ("The document {file} is opened as a confirmation of purchase order {po}. The assistant reads it at the next "
                       "round and then puts the case to you. The document is no longer on the list."),
        "files_now": "{label}. Now: {state}.",
        "files_now:failed": "failed",
        "files_now:handled": "failed, handled by you",
        "files_now:waiting": "waits for the supplier",
        "files_now:closed_itself": "closed by itself",
        "files_now:closed_by_you": "closed by you",
        "files_now:copilot_wait": "waits for Copilot",
        "files_now:service_wait": "waits for {service}",
        "files_now:reading": "being read",
        "documents": "Documents",
        "record": "Comparison",
        "undo_title": "Undo a write",
        "empty:flags": "No differences in this case.",
        "empty:uncompared": "Everything in this case could be compared.",
        "empty:matches": "No matches in this case.",
        "source_po": "Read on the purchase order",
        "source_doc": "Read in the supplier's document",
        "source_place": "page {page}, text line {line}",
        "basis:title": "Price basis per {basis}{converted}, read in a column title or the text of the document",
        "basis:amount": "Price basis per {basis}{converted}, worked out from the line amount",
        "basis:assumed": "Price basis assumed: per {basis}{converted}; the assistant found none on the line, in the column title or in the line amount",
        "basis:doubt_amount": "The line amount fits a price basis of per {other}, but the reading gave per {basis}",
        "basis:doubt_title": "The column title states a price basis of per {other}, but the reading gave per {basis}",
        "basis:converted": ", converted to per {po} as on the purchase order",
        "basis:elsewhere_one": ("1 price outside the points above was compared under a price basis that was not on its line (from a "
                                "column title or the text, from the line amount, or assumed per 1). The column Reason under "
                                "\"Comparison\" says which and how."),
        "basis:elsewhere_many": ("{n} prices outside the points above were compared under a price basis that was not on their line (from "
                                 "a column title or the text, from the line amount, or assumed per 1). The column Reason under "
                                 "\"Comparison\" says which and how."),
        "scan:read": "The supplier's value was read from a scan",
        "scan:refused": "The supplier's value was read from a scan, but not confirmed by text recognition (OCR)",
        "scan:unproven": "The supplier's value was read from a scan, but could not be checked",
        "scan:both": "OCR: {ocr}, read: {read}",
        "scan:both_line": "OCR line: {line}; read: {read}",
        "scan:unsure": "OCR was not sure of this line ({confidence}%)",
        "scan_value:unit_price": "Price",
        "scan_value:net_price": "Net price",
        "scan_value:discount_pct": "Discount",
        "scan_value:price_basis": "Price basis",
        "scan_value:quantity": "Quantity",
        "scan_value:unit": "Unit",
        "scan_value:delivery_date": "Delivery date",
        "scan_value:item_code": "Item code",
        "pack:converted": "{printed} × {count} = {quantity} {unit}, converted with the pack size on line {line} ({pack})",
        "pack:converted_bare": "{printed} × {count} = {quantity} {unit}, converted with the pack size ({pack})",
        "pack:left": "Not converted with the pack size on line {line} ({pack}): {reason}",
        "pack:left_bare": "Not converted with the pack size ({pack}): {reason}",
        "pack_word:box": "box",
        "pack_word:pack": "pack",
        "pack_decimals_one": "decimal",
        "pack_decimals_many": "decimals",
        "pack_reason:count": "the count of the pack size, {count}, is no whole number above zero",
        "pack_reason:per_piece": ("a price of the line is stated per piece ({named}), so dividing it by the pack size would count the pack "
                                  "size twice"),
        "pack_reason:no_quantity": "the line states no quantity that can be converted",
        "pack_reason:fraction": "{quantity} {pack} of {count} is {pieces} pieces, which is no whole number of pieces",
        "pack_reason:inexact": ("the {label} {price} per {pack} divided by {count} is not an exact price per piece at {places} {decimals}, the "
                                "precision of the order's price, and the aid never rounds a price"),
        "pack_reason:label_unit_price": "unit price",
        "pack_reason:label_net_price": "net price",
        "pack_reason:doubt": "the pack size is in doubt: {doubt}",
        "pack_doubt:unread": "the pack size {count} {pack} does not read as its text {text}",
        "pack_doubt:no_source": "the pack size has no source",
        "pack_doubt:no_text": "the document has no text to prove the pack size against",
        "pack_doubt:not_there": "the pack size text {text} does not stand on the line its source names (page {page}, line {line})",
        "pack_doubt:also": "the line also states {other}, not {given}",
        "pack_doubt:two_on_line": "the line states two pack sizes for the {pack}: {first} and {second}",
        "pack_doubt:two_in_document": ("the document states two pack sizes for the {pack}: {first} (page {page1}, line {line1}) and {second} "
                                       "(page {page2}, line {line2})"),
        "pack_doubt:recognition": ("the pack size {text} stands on a line that only text recognition read (page {page}, line {line}), and the AI "
                                   "service did not give it for this line"),
        "pack_doubt:line_against_document": "the line states {given} and the document states {other} (page {page}, line {line})",
        "pack_doubt:document_against_line": "the document states {other} (page {page}, line {line}), but line {id} states {given}",
        "pack_doubt:two_for_article": "two pack sizes for article {code}: {first} on line {id1} and {second} on line {id2}",
        "pack_doubt:amount": ("the line amount {amount} is not the quantity {quantity} times the price {price} (that is {expected}), so the quantity "
                              "or the price may not be per {pack}"),
        "total:proven": "proven by the line total {amount}",
        "row_saved": "Saved.",
        "row_left_one": "1 item left to decide.",
        "row_left_many": "{n} items left to decide.",
        "row_all_decided": "Everything is decided: you can close the case.",
        "row_open": "This item stays open: when you close, the case stays for review.",
        "row_asks": "When you close, a question goes to {supplier}.",
        "row_asks_sender": "When you close, a question goes to {supplier}, to the sender of the e-mail with the confirmation.",
        "row_asks_no_address": "There is no e-mail address for {supplier}: fill it in under Settings, Suppliers, or the question will not go.",
        "row_asks_as_file": "Sending is set to Files: the question is kept as a file and not sent.",
        "row_asks_unrouted:no_mailbox": ("No mailbox is connected: connect a mailbox under Settings, Mailbox and AI, or the question will "
                                         "not go when you close."),
        "row_asks_unrouted:no_password": ("The mail server's password is not set: the question will not go when you close. Pass this on to "
                                          "the researcher."),
        "row_asks_unrouted:settings": ("The settings cannot be read now: the question will not go when you close. Pass this on to the "
                                       "researcher."),
        "row_asks_unrouted:sign_in": ("You are not signed in to Microsoft: sign in under Settings, Mailbox and AI, or the question will not "
                                      "go when you close."),
        "row_asks_unrouted:store": ("The protected store of the sign-in on this PC was refused: the question will not go when you close. "
                                    "Settings, Mailbox and AI, says why and what you can do."),
        "row_asks_unrouted:test_mode": ("Test mode: an address of this question, the supplier's or that of the copy to you, is not among "
                                        "your own addresses: the question will not go when you close. If it is your own address, fill it "
                                        "in under Settings, Your rules."),
        "files_outcome:po": "Purchase order {number} filed (version {version})",
        "files_from_orders": "(from the folder for purchase orders)",
        "files_outcome:export": "Export from Exact filed: {n} purchase orders, of which {m} new or changed",
        "files_outcome:export_one": "Export from Exact filed: 1 purchase order, of which {m} new or changed",
        "files_outcome:case": "Case opened for purchase order {number}",
        "files_outcome:case_unknown": "Case opened, purchase order unknown",
        "files_outcome:guess": "Case opened for purchase order {number}, a guess: check the case",
        "files_outcome:answer": "A supplier's answer filed with its case",
        "files_outcome:bounce": "A message of the assistant came back as undeliverable: filed with its case",
        "files_outcome:auto": "An automatic reply (an out-of-office notice, for example) filed with its case",
        "files_outcome:own": "Your own message filed with the case; this does not count as the supplier's answer",
        "files_outcome:set_aside": "Not read after {n} days: the assistant no longer tries this file",
        "files_outcome:recheck": "Purchase order {number} is in: the waiting case was checked again",
        "files_outcome:recheck_manual": "Submitted again for purchase order {number}",
        "files_outcome:recheck_manual_unknown": "Submitted again (purchase order number unknown)",
        "files_outcome:unread": "A scan without readable text: the assistant could not read this document; look at it yourself",
        "files_skipped:duplicate": "Received before: nothing done",
        "files_skipped:class": "Recognised as {kind}: no purchase order or order confirmation, nothing done",
        "files_skipped:class_ocr": ("Recognised as {kind}, by the words text recognition (OCR) read from the scan: no purchase order or "
                                    "order confirmation, nothing done"),
        "files_skipped:class_decider": "Chosen by the assistant as {kind}: no purchase order or order confirmation, nothing done",
        "files_class:packing_slip": "a packing slip",
        "files_class:invoice": "an invoice",
        "files_class:quotation": "a quotation",
        "files_class:other": "another kind of document",
        "files_skipped:type": "The assistant does not read this kind of file",
        "files_skipped:numbers": "More than one purchase order number found: look at this document yourself",
        "files_skipped:scan": "A scan without readable text: look at this document yourself",
        "files_skipped:scan_number": "A scan with a purchase order number without an item code of that order: look at this document yourself",
        "files_skipped:scan_supplier": "A scan with a purchase order of another supplier than the sender: look at this document yourself",
        "files_skipped:scan_unfirm": "A scan with a purchase order number the assistant could not read with certainty: look at this document yourself",
        "files_skipped:scan_pages": "Too many scanned pages to read: look at this document yourself",
        "files_skipped:no_attachment": "An e-mail without an attachment: nothing done",
        "files_skipped:not_an_export": "A spreadsheet without the export's column titles: nothing done",
        "files_skipped:tryout": "A try-out document outside the test mode: nothing done",
        "files_skipped:no_order_lines": "An export from Exact without order lines: nothing done",
        "files_skipped:other": "Skipped: nothing done",
        "files_error": "Could not be read. If it is a purchase order from Exact, check the layout under Settings, Connection to Exact.",
        "files_error:no_po_number": "Export from Exact not filed: a row has an item code but no purchase order number",
        "files_error:columns": "Export from Exact not filed: the columns of this file differ from those set",
        "files_error:cells": ("Export from Exact not filed: a row has another number of cells than the row of column titles. Save the file as "
                              "an Excel file (.xlsx) and give it again."),
        "files_error:sheets": ("Export from Exact not filed: the Excel file has more than one sheet with data. Save the sheet with the order "
                               "lines as a file of its own and give that."),
        "files_error:hidden_sheet": ("Export from Exact not filed: the Excel file holds data on a hidden sheet only. Unhide the sheet and give "
                                     "the file again."),
        "files_error:export": "Export from Exact not filed: check the columns under Settings, Connection to Exact.",
        "files_error:version": "Purchase order not filed: the assistant holds this version already from another file",
        "pricelist_tab": "Price list",
        "pricelist_unset": ("The columns of the export of the articles are not set yet. That is done at the installation: Settings, "
                            "Connection to Exact, part 3."),
        "pricelist_intro": ("Compare a supplier's price list with your Exact purchase prices and put the changes on the list Enter in Exact; until "
                            "there is a connection to Exact, the assistant changes nothing there itself."),
        "pricelist_supplier": "Supplier",
        "pricelist_supplier_help": "Choose the supplier, or type the name for a new supplier.",
        "pricelist_state": "Purchase prices of {supplier} filed on {time} from {file}: {articles}.",
        "pricelist_state_none": ("No purchase prices of {supplier} are filed yet. First give the export of this supplier's articles from "
                                 "Exact."),
        "pricelist_choose_supplier": "Choose a supplier first.",
        "pricelist_stored_unreadable": "The filed purchase prices cannot be read. Give the export of the articles again.",
        "pricelist_export": "Export of the articles from Exact (Excel or CSV)",
        "pricelist_file_prices": "File purchase prices",
        "pricelist_remove": "Remove this supplier's purchase prices",
        "pricelist_removed": "The stored purchase prices of {supplier} were removed. What already stands on the list Enter in Exact stays.",
        "pricelist_filed": "Purchase prices of {supplier} filed: {articles}; {passed}.",
        "pricelist_filed_suppliers": "Purchase prices filed of {m} suppliers: {articles}; {passed}.",
        "pricelist_articles_one": "1 article",
        "pricelist_articles_many": "{n} articles",
        "pricelist_passed_one": "1 row passed over",
        "pricelist_passed_many": "{k} rows passed over",
        "pricelist_refused:type": "{name} was not accepted: the assistant reads Excel (.xlsx) and CSV here.",
        "pricelist_refused:columns": "The columns of this file differ from those set: check Settings, Connection to Exact, part 3.",
        "pricelist_refused:supplier": "First choose the supplier whose articles these are.",
        "pricelist_refused:name": "The supplier's name is too long or holds characters that do not belong in a name.",
        "pricelist_refused:name_row": ("Row {row} of the export holds a supplier's name that is too long or holds characters that do not "
                                       "belong in a name. Nothing was filed."),
        "pricelist_refused:no_article": ("This export gave no article: no row has an item code and a price that can be read. Nothing was "
                                         "filed."),
        "pricelist_refused:heading": ("The column titles must stand in the first row of the file: remove the lines above them and give the "
                                      "file again."),
        "pricelist_list": "Price list (Excel, CSV or PDF)",
        "pricelist_column:item_code": "Column with the item code",
        "pricelist_column:price": "Column with the price",
        "pricelist_column:basis": "Column with the price per (may be empty)",
        "pricelist_column:valid_from": "Valid from (may be empty)",
        "pricelist_column:valid_to": "Valid to (may be empty)",
        "pricelist_columns_hint": ("If the list has a column for what a price is per (per 100, per box), point it out: otherwise the "
                                   "assistant reads every price as a price per piece."),
        "pricelist_problem:price": "Choose the column with the price.",
        "pricelist_view": "View",
        "pricelist_table_empty": "No price list viewed yet. Choose a price list, map the columns and press View.",
        "pricelist_carry_out": "Put on the list Enter in Exact",
        "pricelist_header:article": "Article",
        "pricelist_header:current": "Purchase price in Exact",
        "pricelist_header:list": "Price on the list",
        "pricelist_header:outcome": "Outcome",
        "pricelist_outcome:changes": "price changes",
        "pricelist_outcome:unchanged": "unchanged",
        "pricelist_outcome:unknown_article": "article not known in Exact",
        "pricelist_outcome:unreadable_price": "price cannot be read",
        "pricelist_outcome:other_basis": "price per another number: not compared",
        "pricelist_outcome:not_yet_valid": "not valid yet",
        "pricelist_outcome:expired": "expired",
        "pricelist_outcome:duplicate": "duplicate row",
        "pricelist_outcome:no_item_code": "no item code",
        "pricelist_outcome:unreadable_valid_from": "valid from cannot be read",
        "pricelist_outcome:unreadable_valid_to": "valid to cannot be read",
        "pricelist_outcome:failed": "failed",
        "pricelist_outcome:shared": "also with supplier {name}: enter this price in Exact yourself",
        "pricelist_shared_more": "{names} and {n} more",
        "pricelist_outcome:differs": "differs strongly: check the column \"price per\"",
        "pricelist_outcome:ticked": "already ticked on the list Enter in Exact",
        "pricelist_outcome:dropped": "taken off the list: put the row back there if the price must be entered after all",
        "pricelist_row": "row {n}",
        "pricelist_counts": "{changes}, {same}, {passed}.",
        "pricelist_changes_one": "1 price changes",
        "pricelist_changes_many": "{a} prices change",
        "pricelist_same_one": "1 stays the same",
        "pricelist_same_many": "{b} stay the same",
        "pricelist_carried_one": "1 price change is on the list Enter in Exact.",
        "pricelist_carried_many": "{n} price changes are on the list Enter in Exact.",
        "pricelist_expired": "Some rows are expired: ask the supplier for a current list.",
        "pricelist_changed": "The data changed since you viewed the list. View the list again.",
        "pricelist_differs": ("A price more than three times as high or as low is not put on the list by the assistant: check the list, "
                              "and enter a real change in Exact yourself."),
        "pricelist_unknown_one": ("1 article of this list is not known in Exact: {articles}. Check in Exact whether it is there already, "
                                  "for example with another supplier; if it is new, add it yourself."),
        "pricelist_unknown_many": ("{n} articles of this list are not known in Exact: {articles}. Check in Exact whether they are there "
                                   "already, for example with another supplier; if they are new, add them yourself."),
        "pricelist_unknown_more": "{articles} and {n} more",
        "pricelist_older": ("Note: for {articles} the list Enter in Exact still holds the price of an earlier price list of this supplier. "
                            "This list asks another price, which the assistant does not put on the list: take that row off the list there "
                            "and enter the right price in Exact yourself."),
        "pricelist_not_prepared": "Not put on the list: {articles}. View the list again to try once more.",
        "pricelist_columns_lost": "The columns of this list could not be kept: point them out again next time.",
        "pricelist_log_lost": ("The assistant could not write these changes into its own log of the price list, so it cannot put them back "
                               "itself later: pass this on to the researcher."),
        "pricelist_record_lost": "The comparison could not be saved; the changes are on the list Enter in Exact all the same.",
        "pricelist_record_to_enter": "**Still to enter in Exact.** {lists}. Enter these prices in Exact and tick them on the tab Enter in Exact.",
        "pricelist_record_list": "{supplier}, {file} ({time}): {prices}",
        "pricelist_record_list_unnamed": "{supplier} ({time}): {prices}",
        "pricelist_record_prices_one": "1 price",
        "pricelist_record_prices_many": "{n} prices",
        "pricelist_record_without": "**No new price list in {year}.** {suppliers}.",
        "pricelist_record_last": "{supplier} (last on {day})",
        "pricelist_record_never": "{supplier} (no price list yet)",
        "pricelist_record_all": "**Price lists in {year}.** A price list of every supplier with purchase prices was put on the list this year.",
        "pricelist_record_saved": "**Saved comparisons.** {comparisons}.",
        "pricelist_record_saved_one": "{time} {supplier}, {file}, price column \"{column}\": {prices} on the list, saved as {table}",
        "pricelist_tier": ("Price column of {supplier}: \"{column}\", chosen at the last price list put on the list Enter in Exact. When a list "
                           "has several price columns, such as one per customer tier, the assistant compares only the column chosen under Column "
                           "with the price."),
        "pricelist_tier_none": ("When the list has several price columns, such as one per customer tier, choose the one that applies to you under "
                                "Column with the price. The assistant keeps that choice for this supplier once you put the list on the list "
                                "Enter in Exact."),
        "settings_tab": "Settings",
        "settings_share": "Not available on a public link",
        "settings_no_file": "Not available: the page was started without a settings file",
        "settings_intro": ("With a Microsoft sign-in the assistant reads a folder of the mailbox itself and sends its e-mails from that "
                           "mailbox. Without a sign-in it works from the watched folder."),
        "settings_tenant": "Directory (tenant) ID",
        "settings_client": "Application (client) ID",
        "settings_sign_in": "Sign in with Microsoft",
        "settings_sign_in_code": "Sign in with a code",
        "settings_browser_note": ("Sign in with Microsoft opens a browser window with Microsoft's sign-in page on the PC where this page "
                                  "runs. If no window opens, choose Sign in with a code."),
        "settings_waiting": ("A window of Microsoft opens now: sign in there. This page waits for it for at most five minutes; a "
                             "second press of the button waits until then."),
        "settings_browser_timeout": "No sign-in within five minutes. If no window opened, choose Sign in with a code.",
        "settings_code": "Go to {address} and enter the code {code}. This page waits until the sign-in is done.",
        "settings_signed_in": "Signed in as {account}",
        "settings_not_signed_in": "Not signed in",
        "settings_lapsed": "The sign-in of {account} has lapsed: sign in again",
        "settings_store_refused": "The protected store on this PC was refused",
        "hand_new_rows_one": "1 new change came in: press Refresh the list.",
        "hand_new_rows_many": "{n} new changes came in: press Refresh the list.",
        "hand_confirmations_one": "1 confirmation of the last 7 days: attach it in Exact and set the status to Bevestigd.",
        "hand_confirmations_many": "{n} confirmations of the last 7 days: attach them in Exact and set the status to Bevestigd.",
        "hand_confirmations_tryouts_only": "There is nothing to attach: below are try-out documents only.",
        "hand_confirmation_tryout": "(try-out document: do not attach)",
        "pricelist_remove_ask": "The {n} stored purchase prices of {supplier} will be taken away. The list Enter in Exact stays as it is.",
        "pricelist_remove_ask_one": "The stored purchase price of {supplier} will be taken away. The list Enter in Exact stays as it is.",
        "pricelist_remove_yes": "Yes, take them away",
        "pricelist_remove_no": "Keep them",
        "pricelist_remove_changed": "Nothing was removed: the supplier in the field does not match the question. Press remove again.",
        "files_empty": "No files handled yet. What the assistant does with a file appears here by itself.",
        "mail_step:ids": "1. The app registration",
        "mail_step:sign_in": "2. Sign in with Microsoft",
        "mail_step:mailbox": "3. The mailbox folder",
        "mail_step:send": "4. Sending",
        "mail_step:read": "5. Reading documents",
        "settings_store_refused_git": ("Signing in is not possible: the protected store of the sign-in ({store}) lies inside a folder under "
                                       "version control, as {work_tree} holds a .git folder. If that .git folder is there by mistake, "
                                       "move it somewhere else and press Sign in with Microsoft again. If you need that .git folder, pass "
                                       "this on to the researcher."),
        "settings_store_refused_kind": ("Signing in is not possible: the protected store of the sign-in ({store}) was made by another "
                                        "Windows user or in another kind of session. Start the page and the assistant as the same user, "
                                        "or pass this on to the researcher."),
        "settings_store_refused_see": "Signing in is not possible: step 2, Sign in with Microsoft, says why.",
        "not_sent:store": ("The protected store of the sign-in on this PC was refused: nothing was sent. Settings, Mailbox and AI, says "
                           "why and what you can do; then close the case again."),
        "reader_state:parser": "The assistant now reads documents without AI.",
        "reader_state:llm": "The assistant now reads documents with Copilot.",
        "reader_state:azure_openai": "The assistant now reads documents with Azure OpenAI (made-up documents).",
        "reader_state:foundry": "The assistant now reads documents with Foundry (made-up documents).",
        "reader_state:no_key": ("No key of {service} is stored, and without a key the assistant cannot read with it. Type the key into "
                                "the field \"{field}\" and press {save}, or choose \"{parser}\" under {choice}."),
        "reader_state:down": ("The assistant now reads documents with Copilot, but Copilot is not working since {since} ({cause}); cases "
                              "waiting: {n}."),
        "reader_state:refused": ("The assistant now reads documents with Copilot, but Copilot refuses documents. Failed in the last 7 "
                                 "days: {n}."),
        "reader_state:refused_none": "The assistant now reads documents with Copilot, but Copilot refuses documents.",
        "copilot_cause:code": "code {code}",
        "copilot_cause:sign_in": "sign-in for Copilot lapsed",
        "copilot_cause:unreachable": "not reachable",
        "copilot_cause:other": "no usable answer",
        "settings_ai_switched": ("Saved. Copilot answered the test; from its next pass, within a minute, the assistant reads documents "
                                 "with Copilot."),
        "settings_ai_switch_refused": "Not saved: Copilot gave no answer to the test ({cause}). {kept} {hint}",
        "settings_ai_kept:parser": "The assistant keeps reading without AI.",
        "settings_ai_kept": "The assistant keeps reading with {reader}.",
        "copilot_hint:400": ("A 400 usually means that the account has no Microsoft 365 Copilot licence, or that it is a personal "
                             "Microsoft account. Copilot works only with a work account that has that licence."),
        "copilot_hint:401": "Press Sign in for Copilot first, then choose Copilot again.",
        "copilot_hint:403": ("The app registration lacks a permission or an administrator's consent: see what Copilot needs, at this "
                             "step."),
        "copilot_hint:other": "Try again later.",
        "settings_section:rules": "Your rules",
        "settings_section:suppliers": "Suppliers",
        "settings_section:assistant": "The assistant's state",
        "assistant_pass": "Last pass: {time}.",
        "assistant_pass_old": ("The assistant has made no pass since {time}. While it is stopped, nothing comes in. Start the "
                               "Inkoopassistent again, or pass this on to the researcher."),
        "assistant_pass_none": "The assistant has not made a pass yet. Start the Inkoopassistent, or pass this on to the researcher.",
        "assistant_launcher_on_one": "The launcher runs since {since}; the assistant was started once.",
        "assistant_launcher_on_many": "The launcher runs since {since}; the assistant was started {n} times.",
        "assistant_launcher_off": "The launcher does not run: the assistant was started by hand, or is stopped.",
        "assistant_stop": "A STOP file is there: the assistant starts no new pass until it is gone.",
        "assistant_given_up": ("The launcher no longer starts the assistant: it stopped after repeated errors. See the latest messages below, "
                               "or pass this on to the researcher."),
        "assistant_lapsed": "The mailbox sign-in has lapsed since {since}: sign in again under Mailbox and AI.",
        "assistant_waiting_copilot": "Waiting for Copilot: purchase order {orders}.",
        "assistant_waiting_service": "Waiting for {service}: purchase order {orders}.",
        "assistant_store": "Signing in is not possible: the protected store is refused. Mailbox and AI says why.",
        "assistant_refresh": "Refresh the assistant's state",
        "assistant_refreshed": "Status refreshed at {time}.",
        "assistant_log": "Latest messages of the assistant (runner.log), the newest first",
        "assistant_log_none": "There are no messages in runner.log yet.",
        "assistant_log_help": "These lines are for the researcher. They stay on this PC.",
        "settings_sign_out": "Sign out",
        "settings_signed_out": "Signed out.",
        "settings_sign_in_failed": "The sign-in did not succeed ({code}).",
        "settings_ids_needed": "Fill in a valid tenant ID and client ID first.",
        "settings_mailbox": "Mailbox (empty: your own)",
        "settings_folder": "Folder",
        "settings_folders": "Load the folders",
        "settings_folders_loaded": "Folders loaded: {count}.",
        "settings_folder_needed": "Choose a folder first.",
        "settings_folders_first": "Press Load the folders for this mailbox first and choose a folder.",
        "settings_order_folder": "Folder for purchase orders",
        "settings_order_folder_help": "Choose Sent Items when Exact sends the purchase orders through your Outlook: the assistant takes only "
                                      "purchase orders from this folder.",
        "settings_order_folder_none": "No folder for purchase orders",
        "settings_order_same": "Not saved: Folder for purchase orders holds the same folder as Folder. Choose another folder, or No folder for "
                               "purchase orders.",
        "settings_order_alone": "Not saved: Folder for purchase orders is a second folder of the mailbox. First choose the folder the assistant "
                                "reads under Folder, or choose No folder for purchase orders.",
        "settings_test": "Test the connection",
        "settings_tested": "Messages in the folder: {count}; newest received: {newest}.",
        "settings_tested_empty": "The folder is empty.",
        "settings_order_tested": "Messages in the folder for purchase orders: {count}; newest: {newest}.",
        "settings_order_tested_empty": "The folder for purchase orders is empty.",
        "settings_order_failed": "Folder for purchase orders: Microsoft gave no usable answer ({code}).",
        "settings_graph_failed": "Microsoft gave no usable answer ({code}).",
        "settings_failed": "This did not work ({code}).",
        "settings_send_via": "Send through",
        "settings_via:auto": ("Automatic: the mailbox when you are signed in and a folder is chosen (while the sign-in has lapsed, "
                              "nothing is sent), else the SMTP server when it is set up; else nothing is sent"),
        "settings_via:file": "Files: send nothing",
        "settings_via:smtp": "The SMTP server of the settings",
        "settings_via:microsoft": "The mailbox of the sign-in",
        "settings_save": "Save the mailbox",
        "settings_not_saved": "Not saved: check {fields}.",
        "settings_trigger": "State of the mailbox",
        "settings_trigger_off": "The assistant reads no mailbox: it works from the watched folder.",
        "settings_trigger_pending": "Not connected yet: the assistant connects at its next pass.",
        "settings_trigger_on": "Connected since {since}; last read: {last}; messages saved: {saved}.",
        "settings_trigger_unread": "Connected since {since}; not read yet.",
        "settings_order_pending": "Folder for purchase orders: not connected yet; the assistant connects at its next pass.",
        "settings_order_unread": "Folder for purchase orders: connected since {since}; not read yet.",
        "settings_order_on": "Folder for purchase orders: connected since {since}; last read: {last}; purchase orders fetched: {saved}.",
        "settings_ai": "Microsoft 365 Copilot",
        "settings_ai_needs": ("Copilot needs a Microsoft 365 Copilot licence on the account, seven Graph permissions on the app "
                              "registration, and one-time administrator consent for four of them."),
        "settings_ai_sign_in": "Sign in for Copilot",
        "settings_ai_signed_in": "Signed in for the mailbox and for Copilot.",
        "settings_ai_test": "Test Copilot",
        "settings_ai_answer": "Copilot answers: {answer}",
        "settings_ai_failed": "The test of Copilot did not succeed: {error}",
        "settings_ai_test:sign_in": "Sign in again and repeat the connection test.",
        "settings_ai_test:400": "Check that your work account has the required licence and test the connection again.",
        "settings_ai_test:403": "Check the permissions and your administrator's consent and test the connection again.",
        "settings_ai_test:429": "The service received too many requests, so try again later.",
        "settings_ai_test:refused": "Report the rejected connection test (code {code}) to the researcher.",
        "settings_ai_test:unreachable": "Try again later because the service is unreachable.",
        "settings_ai_test:other": "The service gave no usable answer to the connection test.",
        "settings_ai_test:local": "The connection test failed due to a local error.",
        "settings_ai_test:test_mode": "Turn on test mode before testing the demonstration service.",
        "settings_ai_test:missing_key": "Set the key for the demonstration service before testing it.",
        "settings_ai_test:missing_library": "Install the library for the demonstration service before testing it.",
        "settings_ai_test:key_refused": "Check the key for the demonstration service and test the connection again.",
        "settings_ai_reader": "Read documents with",
        "settings_reader:llm": "Copilot",
        "settings_reader:parser": "without AI (parser)",
        "settings_reader:azure_openai": "Azure OpenAI (made-up documents)",
        "settings_reader:foundry": "Foundry (made-up documents)",
        "settings_template_first": "Read known layouts without AI first",
        "settings_template_first_help": ("If a template fits the confirmation, the assistant reads it without the AI service. The AI "
                                         "service reads only when no template fits or something is missing."),
        "settings_ai_ids_needed": "Save the tenant ID and the client ID first; then Copilot can read the documents.",
        "settings_ai_field:azure_openai_endpoint": "Endpoint of the resource",
        "settings_ai_field:azure_openai_deployment": "Deployment",
        "settings_ai_field:foundry_resource": "Name of the resource",
        "settings_ai_field:foundry_base_url": "Full address, instead of the name",
        "settings_ai_field:foundry_deployment": "Deployment",
        "settings_ai_field:key": "Key",
        "settings_ai_save:azure_openai": "Save Azure OpenAI",
        "settings_ai_save:foundry": "Save Foundry",
        "settings_ai_service_help": ("For made-up documents only, in the test mode (what exactly goes out: the manual, section 3.15, under \"The guard\"); the "
                                     "key stays in the protected store of this PC and never stands on this page."),
        "settings_ai_key:stored": "A key is stored in the protected store of this PC.",
        "settings_ai_key:stored_plain": ("A key is stored on this PC, but not encrypted: this PC has no protected store, and anyone who "
                                         "signs in as this user can read the key. Use only a key for the trial here, or press Remove "
                                         "the key."),
        "settings_ai_key_new_address": ("Not saved: the address of {service} has changed, and the stored key does not go to a new "
                                        "address on its own. Type the key for this address into the field \"{field}\" and press "
                                        "{save} again."),
        "settings_ai_key:none": "No key is stored.",
        "settings_ai_key_remove": "Remove the key",
        "settings_ai_named:remove": "Remove the key of {service}",
        "settings_ai_named:key": "Key of {service}",
        "settings_ai_named:deployment": "Deployment of {service}",
        "settings_ai_key_removed": "Key removed.",
        "settings_ai_key_retype": "The key you typed was not saved; type it again.",
        "settings_ai_key_not_undone": "Keeping the key could not be undone: the protected store of this PC now holds the key typed.",
        "settings_ai_saved_tested": "Saved and tested. The assistant uses this from its next pass, within a minute.",
        "settings_ai_saved_tested_later": ("Saved and tested. The assistant uses the new key only after its next start, or after you "
                                           "have chosen \"{parser}\" and then this service again under {choice}."),
        "settings_ai_saved_untested": "Saved. The service is tested when you choose it under {choice}.",
        "service_why:key_form": ("the key in the field \"{field}\" under {service} may hold no space, line end or character other than "
                                 "letters, digits and punctuation without accents: type it again and press {save}."),
        "settings_ai_key_removed_reader": "Key removed. The assistant read with this service; from its next pass it reads without AI.",
        "settings_ai_key_kept": "Nothing was removed: {service} still reads with this key, and the settings could not be changed. {why}",
        "settings_ai_key_still_stored": ("The assistant reads without AI from its next pass, but the key is still in the protected "
                                         "store of this PC."),
        "settings_ai_service_switched": ("Saved. {service} answered the test; from its next pass, within a minute, the assistant reads "
                                         "documents with {service}."),
        "settings_service_refused": "Not saved: {why}",
        "service_why:test_mode": "{service} works in the test mode only: tick \"{switch}\" under Connection to Exact, then choose again.",
        "service_why:missing": "fill in the field \"{field}\" under {service} and press {save}.",
        "service_why:missing_place": "fill in the field \"{field}\" or the field \"{other}\" under {service} and press {save}.",
        "service_why:key": "type the key into the field \"{field}\" under {service} and press {save}.",
        "service_why:endpoint_form": ("the field \"{field}\" under {service} takes only the address of the resource at Microsoft, "
                                      "`https://<resource>.openai.azure.com` or `https://<resource>.services.ai.azure.com`, without a "
                                      "path, a query, a port or a user name. If Azure shows an address on cognitiveservices.azure.com, "
                                      "type `https://<resource>.openai.azure.com` with the same name of the resource. Correct the field "
                                      "and press {save}."),
        "service_why:form": ("the field \"{field}\" under {service} takes only an https address on services.ai.azure.com, without a "
                             "port or a user name, such as `{example}`: correct it and press {save}."),
        "service_why:both": "fill in the field \"{field}\" or the field \"{other}\" under {service}, not both, and press {save}.",
        "service_why:resource_form": ("the field \"{field}\" under {service} takes the name of the resource only, with letters, digits "
                                      "and hyphens, without a dot, \"/\" or any other sign: put a full address into the field "
                                      "\"{other}\" and press {save}."),
        "service_why:environment": ("the window the assistant was started from has the variable `{variable}`, which the Anthropic library "
                                    "reads beside the field \"{field}\": remove that variable and start the assistant again, or fill in "
                                    "the field \"{other}\" under {service} instead of \"{field}\"."),
        "service_why:library": "this Python lacks the Anthropic library's client for Foundry: install the version of aid/requirements.txt.",
        "settings_service_failed": "Not saved: {service} gave no answer to the test ({cause}). {hint}",
        "service_hint:key": "Check the key, type it again into the field \"{field}\" under {service} and press {save}.",
        "service_hint:not_found": "Check the fields \"{field}\" and \"{deployment}\" under {service}.",
        "service_hint:address": "Check the field \"{field}\" under {service} and the internet connection.",
        "service_hint:deployment": "Check the field \"{deployment}\" under {service}: the deployment must be a model that reads documents.",
        "settings_key_refused": "The protected store of the keys on this PC was refused.",
        "settings_key_refused_git": ("The protected store of the keys ({store}) lies inside a folder under version control, as {work_tree} "
                                     "holds a .git folder. If that .git folder is there by mistake, move it somewhere else and try again. "
                                     "If you need that .git folder, pass this on to the researcher."),
        "settings_key_refused_kind": ("The protected store of the keys ({store}) was made by another Windows user or in another kind of "
                                      "session. Start the page and the assistant as the same user, or pass this on to the researcher."),
        "settings_connections": "Mailbox and AI",
        "settings_extension_code": "Code for the browser extension",
        "settings_extension_code_help": "Paste this code into the options of the Inkoopassistent extension in Edge or Chrome.",
        "settings_file_unreadable": ("The settings file cannot be read{fields}. Below are the settings the aid uses now. Saving works "
                                     "again once the file is repaired."),
        "settings_file_fields": ": check {fields}",
        "settings_file_write_route": ('exact_base_url is set, but this version of the aid writes nothing in Exact: every change is '
                                      'prepared for the tab "In Exact invoeren". Remove exact_base_url from the settings file. Below are '
                                      'the settings the aid uses now. Saving works again once the file is repaired.'),
        "settings_group:handled": "What the aid may settle by itself",
        "settings_group:questions": "Questions to suppliers",
        "settings_group:digest": "Digest and language",
        "settings_group:approval": "Approval",
        "settings_field:price_pct": "Price difference: at most this percentage",
        "settings_help:price_pct": ("Threshold for the price: within this percentage and the amount below, the assistant updates the order "
                                    "price and the article's price, for example 2."),
        "settings_field:price_abs": "Price difference: at most this amount per line (euro)",
        "settings_help:price_abs": ("The amount of the threshold: the difference per piece times the quantity of the line; if that is "
                                    "more than this amount, the difference comes to you, even when it stays within the percentage."),
        "settings_field:lead_time_tolerance_days": "Delivery date: days on top of the lead time",
        "settings_help:lead_time_tolerance_days": ("Margin in days on top of the supplier's lead time: a later delivery date within this "
                                                   "margin is taken over, for example 3."),
        "settings_field:first_cases_review": "First cases of a supplier",
        "settings_help:first_cases_review": ("Until this many cases of a supplier are closed, every case of that supplier comes to you, "
                                             "whatever it holds; 0 turns this off. On the tab \"Review\" the reason reads \"New supplier\"."),
        "settings_field:ask_wait_working_days": "Wait for an answer (working days)",
        "settings_help:ask_wait_working_days": ("This many working days the aid waits for a supplier's answer to a question; without "
                                                "an answer the case comes to you."),
        "settings_field:buyer_name": "Your name under the messages",
        "settings_help:buyer_name": ("Your name under \"Purchasing\" in questions and approval requests, for example J. Jansen (empty: "
                                     "\"Purchasing\" alone)."),
        "settings_field:digest": "Digest",
        "settings_help:digest": "One digest a day from the time below, or a digest after every case.",
        "settings_digest:daily": "Every day at a set time",
        "settings_digest:per_case": "After every case",
        "settings_field:digest_time": "Time of the digest (HH:MM)",
        "settings_help:digest_time": "The digest comes at the aid's first pass from this time.",
        "settings_field:buyer_email": "Your e-mail address",
        "settings_help:buyer_email": ("The digest goes here, and you are in copy of every question to a supplier and of the request to "
                                      "the approver."),
        "settings_field:own_addresses": "Your own addresses in the test mode",
        "settings_help:own_addresses": ("Your own e-mail addresses separated by commas, for example buyer@example.com, test@example.com; in "
                                        "the test mode the assistant sends messages here only."),
        "settings_field:language": "Language of the aid",
        "settings_help:language": ("The language of the digest, of the messages to suppliers and to the approver, and of the banner in the "
                                   "webshop."),
        "settings_language:nl": "Nederlands",
        "settings_language:en": "English",
        "settings_field:approver_email": "The approver's e-mail address",
        "settings_help:approver_email": ("When the aid changes a purchase order above the authorization limit, it asks this person to "
                                         "approve the order again."),
        "settings_limit": "The authorization limit itself is set at the installation and is not shown on this page.",
        "settings_buyer_save": "Save the rules",
        "settings_buyer_saved": "Saved. The aid uses this from its next pass, within a minute.",
        "settings_buyer_unchanged": "Nothing was changed; nothing was saved.",
        "settings_buyer_refilled": ("Not saved: the page has filled the form again with the settings as they are now. Enter your change "
                                    "again and then save."),
        "settings_buyer_refused": "Not saved: {fields}.",
        "settings_suppliers": "Suppliers",
        "settings_suppliers_help": ("Set per supplier (name as on the purchase order, for example S01) the e-mail address, lead time and "
                                    "review choices."),
        "settings_suppliers_empty": ("No suppliers set yet. Choose \"Add a supplier\" at the top right and enter the e-mail address or lead time."),
        "settings_supplier_column:name": "Supplier",
        "settings_supplier_column:email": "E-mail address",
        "settings_supplier_column:lead_time": "Lead time (days)",
        "settings_supplier_column:review": "Always to you",
        "settings_supplier_column:messages_off": "No questions by itself",
        "settings_tick": "yes",
        "settings_supplier_choice": "Supplier",
        "settings_supplier_new": "Add a supplier",
        "settings_supplier_name": "Name (as on the purchase order)",
        "settings_supplier_email": "E-mail address for questions",
        "settings_supplier_lead_time": "Lead time in days",
        "settings_supplier_review": "Every case of this supplier comes to you",
        "settings_supplier_messages_off": "The aid sends this supplier no questions by itself",
        "settings_supplier_save": "Save the supplier",
        "settings_supplier_remove": "Remove the supplier",
        "settings_supplier_choose": "Choose a supplier first.",
        "settings_supplier_listed": ("Not saved: a supplier with this name is already listed. Choose that supplier in the table to "
                                     "change it."),
        "settings_supplier_empty": "Not saved: a supplier needs an e-mail address, a lead time or a tick.",
        "settings_problem:percent": "a number from 0 to 100",
        "settings_problem:amount": "a number of 0 or more",
        "settings_problem:decimals": "at most two decimals (write a thousand as 1000, without a point or a comma)",
        "settings_problem:days": "a whole number from 0 to 365",
        "settings_problem:cases": "a whole number from 0 to 1000",
        "settings_problem:wait": "a whole number from 1 to 60",
        "settings_problem:digest": "every day or after every case",
        "settings_problem:time": "a time from 00:00 to 23:59",
        "settings_problem:address": "an e-mail address",
        "settings_problem:addresses": "e-mail addresses with a comma between them",
        "settings_problem:name": "one line of at most 80 characters",
        "settings_problem:supplier_name": "a name of 1 to 80 characters",
        "settings_problem:language": "Nederlands or English",
        "exact_title": "Connection to Exact",
        "exact_intro": ("The assistant reads what Exact itself delivers and, until there is a connection, changes nothing in Exact. Here you set what the documents from "
                        "Exact look like. Your sample files stay on this PC."),
        "exact_part_po": "1. Purchase orders that Exact sends by e-mail (PDF)",
        "exact_layout": "Layout of the purchase order",
        "exact_state_title": "State of the connection",
        "exact_refresh": "Refresh the state",
        "exact_state_set": "Layout of the purchase order: set.",
        "exact_state_unset": "Layout of the purchase order: not set yet. Until then the assistant reads the made-up sample purchase orders only.",
        "exact_state_known": "Purchase orders the assistant knows: {count}. Filed last: purchase order {number}, version {version}, {time}.",
        "exact_state_known_export": "Purchase orders the assistant knows: {count}. Filed last: purchase order {number} from an export, {time}.",
        "exact_state_none": "The assistant knows no purchase orders yet.",
        "exact_state_unread": "Files in the watched folder that the assistant could not read: {n}.",
        "exact_sample": "Sample: a purchase order from Exact as a PDF",
        "exact_page": "The first page of the sample, line by line",
        "exact_page_line": "Line",
        "exact_page_text": "Text",
        "exact_page_more": "The table shows the first {n} lines of the first page.",
        "exact_field:po_label": "Text before the purchase order number",
        "exact_help:po_label": ("The word that stands right before the number on the PDF. Copy it from the lines above. It may also be several "
                                "words, such as \"Inkooporder nr.\": the assistant looks for them together, as a whole."),
        "exact_help:label": ("The text that stands right before the value on the PDF; copy it from the lines above. It may also be several "
                             "words, such as \"Inkooporder nr.\": the assistant looks for them together, as a whole."),
        "exact_field:date_label": "Text before the date (may be empty)",
        "exact_field:supplier_label": "Text before the supplier",
        "exact_field:supplier_line": "Or: the number of the line that holds the supplier alone",
        "exact_field:version_label": ("Text before the version number (empty: the PDF names no version; the assistant then numbers in the order "
                                      "of arrival)"),
        "exact_field:currency_label": "Text before the currency (may be empty)",
        "exact_field:incoterm_label": "Text before the delivery terms (may be empty)",
        "exact_field:title_word": "A word from the title row above the order lines, for example Artikel",
        "exact_find": "Find title row",
        "exact_title_found": "Title row found. Choose for each word what its column holds.",
        "exact_title_missing": "No line of the first page holds this word.",
        "exact_title_long": "The title row has more than 20 words, which this form cannot take.",
        "exact_title_saved_long": ("The saved title row has more than 20 words, which this form cannot show. The layout stays in force "
                                   "until you save a new one."),
        "exact_meaning:line_id": "Line number",
        "exact_meaning:item_code": "Item code",
        "exact_meaning:description": "Description",
        "exact_meaning:quantity": "Quantity",
        "exact_meaning:unit": "Unit",
        "exact_meaning:unit_price": "Price",
        "exact_meaning:price_basis": "Price per (number)",
        "exact_meaning:discount_pct": "Discount in percent",
        "exact_meaning:net_price": "Net price",
        "exact_meaning:delivery_date": "Delivery date",
        "exact_meaning:same": "Belongs to the column on its left",
        "exact_meaning:skip": "Not needed",
        "exact_field:table_end": "The table ends at the row with this text (empty: to the end)",
        "exact_help:table_end": ("Copy the whole text of the row right under the last order line, for example the total row. A subtotal per "
                                 "page with the same text ends the table on that page."),
        "exact_field:numbers": "Numbers on the PDF",
        "exact_numbers:comma": "1.234,50 (decimal comma)",
        "exact_numbers:point": "1,234.50 (decimal point)",
        "exact_field:per_piece": "The PDF has no price-per column: every price is per one unit",
        "exact_field:senders": "Sender of the e-mails with purchase orders from Exact",
        "exact_help:senders": ("Senders from which Exact mails purchase orders, separated by commas, for example "
                               "exact@example.com, example.com; other senders are handled as order confirmations."),
        "exact_test": "Test",
        "exact_save": "Save the layout",
        "exact_export_save": "Save the export columns",
        "exact_articles_save": "Save the article columns",
        "exact_reading": "This is how the assistant reads the sample",
        "exact_read": ("The sample was read: {n} order lines; the total can be worked out: {answer}. Compare the table with the purchase "
                       "order in Exact. If all is right, press Save the layout."),
        "exact_yes": "yes",
        "exact_no": "no",
        "exact_read_what": "What",
        "exact_read_value": "Value read",
        "exact_header:po_reference": "Purchase order number",
        "exact_header:version_hint": "Version",
        "exact_header:document_date": "Date",
        "exact_header:supplier": "Supplier",
        "exact_header:currency": "Currency",
        "exact_header:incoterm": "Delivery terms",
        "exact_problem:no_sample": "Choose a sample first.",
        "exact_problem:scan": "This PDF has no text (a scan or a picture); the assistant cannot read it.",
        "exact_problem:unopenable": "This PDF cannot be opened. Save it again from the e-mail and choose it once more.",
        "exact_problem:not_pdf": ("This file is no PDF: its name does not end in .pdf. Choose the PDF of a purchase order as Exact "
                                  "sends it."),
        "exact_problem:po_label": "Fill in the text before the purchase order number.",
        "exact_problem:supplier": "Fill in the text before the supplier or the line number, not both.",
        "exact_problem:supplier_line": "The number of the supplier's line is a whole number from 1.",
        "exact_problem:no_title": "Find the title row first: fill in a word of it and press Find title row.",
        "exact_problem:short_title": "This title row has one word only; the title row above the order lines has two at least.",
        "exact_problem:meanings": "Choose for each word of the title row what its column holds.",
        "exact_problem:first_same": "The first word of the title row cannot belong to the column on its left.",
        "exact_problem:twice": "Two columns have the same meaning: {meaning}.",
        "exact_problem:item_code": "Choose one column as Item code.",
        "exact_problem:quantity": "Without a Line number column a Quantity column is needed.",
        "exact_problem:title_differs": "The title row of the sample differs from the one you filled in.",
        "exact_problem:no_number": "No purchase order number found: check the text before the number.",
        "exact_problem:two_pos": ("The text before the purchase order number is followed by different numbers, on {places}: so the assistant "
                                  "would take this PDF for more than one purchase order, and it does not file it. If only one of those lines "
                                  "holds the purchase order number, copy a longer text before the number that stands only there, such as "
                                  "\"Inkooporder:\"."),
        "exact_place:line": "line {lines} of the first page",
        "exact_place:lines": "lines {lines} of the first page",
        "exact_place:page": "page {pages}",
        "exact_place:pages": "pages {pages}",
        "exact_and": "and",
        "exact_problem:folder": ("The purchase order number after the text before the number cannot be the name of a folder; the assistant "
                                 "cannot file this purchase order."),
        "exact_problem:confirmation": ("Line {line} of the first page, above the title row, holds a word of an order confirmation; the "
                                       "assistant would take this PDF for an order confirmation."),
        "exact_problem:no_lines": "No order lines found: check the title row and the columns.",
        "exact_problem:no_item_code": "Line {line}: no item code read.",
        "exact_problem:no_quantity": "Line {line}: no quantity read.",
        "exact_problem:convention_comma": ("The column {column} holds numbers with a decimal comma (such as 12,50): choose "
                                           "\"1.234,50 (decimal comma)\"."),
        "exact_problem:convention_point": ("The column {column} holds numbers with a decimal point (such as 12.50): choose "
                                           "\"1,234.50 (decimal point)\"."),
        "exact_problem:refused": "The assistant cannot file this sample with this layout.",
        "exact_problem:sender": "This is neither an e-mail address nor a domain: {text}.",
        "exact_warning:passed": ("Line {line} of the first page: the text before the purchase order number is followed by no word with a "
                                 "digit; the assistant reads no number there."),
        "exact_warning:continued": ("Page {page}: the title row is not on this page; the assistant reads its rows with the columns of the title "
                                    "row on an earlier page."),
        "exact_warning:ended": ("Page {page}: the title row is not on this page and the table ended on an earlier page; the assistant does "
                                "not read this page."),
        "exact_saved": ("Saved. The assistant reads purchase orders in this layout from its next pass, within a minute. Purchase orders "
                        "that still lie in the watched folder because it could not read them are then filed; give any others again."),
        "exact_not_saved": "Not saved: {problems}",
        "exact_changed": "Not saved: the connection was changed elsewhere meanwhile. Open the tab Settings again and check the layout.",
        "exact_field:po_words": "Words after which suppliers print your purchase order number",
        "exact_help:po_words": "With a comma between them, for example: Inkooporder, Uw referentie, Uw ordernummer.",
        "exact_field:po_digits_least": "A purchase order number has at least this many digits",
        "exact_field:po_digits_most": "and at most this many digits",
        "exact_po_number_save": "Save number recognition",
        "exact_problem:po_words": "fill in at least one word",
        "exact_problem:po_digits": "a whole number from 1 to 20, the smallest not above the largest",
        "exact_po_number_own": "own pattern (in the settings file)",
        "exact_numbers_title": "How the assistant finds the purchase order number on an order confirmation",
        "exact_number_changed": ("Not saved: the number recognition was changed elsewhere meanwhile. Open the tab Settings again and check "
                                 "the words and the digits."),
        "exact_state_waiting": "Cases that wait for their purchase order: {n}.",
        "exact_part_export": "2. Purchase orders as an export from Exact (for the check before ordering)",
        "exact_export_intro": ("Before ordering the PDF of the purchase order does not exist yet. Then give the assistant an export of the "
                               "order lines from Exact (Excel or CSV). Here you set once which column holds what."),
        "exact_export_columns": "Columns of the export",
        "exact_state_columns_set": "Columns of the export: set.",
        "exact_state_columns_unset": "Columns of the export: not set yet.",
        "exact_state_export": "Last export filed: {time}.",
        "exact_state_no_export": "No export filed yet.",
        "exact_export_sample": "Sample: an export of order lines from Exact",
        "exact_export_head": "The first rows of the sample",
        "exact_export_row": "Row",
        "exact_export_header_row": "Row with the column titles",
        "exact_export_field:po_number": "Purchase order number (required)",
        "exact_export_field:item_code": "Item code (required)",
        "exact_export_no_column": "(not in the file)",
        "exact_export_help:line_id": "Without a column the assistant counts the lines of each purchase order in the order of the file.",
        "exact_export_field:numbers": "Numbers that stand in the file as text",
        "exact_export_field:fill_down": "The purchase order number stands on the first line of each purchase order only",
        "exact_export_read": "Read: {orders}; {passed}. {below}",
        "exact_export_orders_one": "1 purchase order with {lines}",
        "exact_export_orders_many": "{n} purchase orders with {lines} in all",
        "exact_export_lines_one": "1 line",
        "exact_export_lines_many": "{m} lines",
        "exact_export_passed_one": "1 row without an item code passed over",
        "exact_export_passed_many": "{k} rows without an item code passed over",
        "exact_export_first": "Below is the first purchase order: compare it with Exact.",
        "exact_export_first_and_last": "Below are the first and the last purchase order: compare them with Exact.",
        "exact_export_no_quantity": ("{count} rows with an item code but no quantity passed over (first: row {row}). If they are order lines, "
                                     "choose the column with the ordered quantity for \"{field}\"."),
        "exact_export_no_quantity_one": ("1 row with an item code but no quantity passed over (row {row}). If it is an order line, choose the "
                                         "column with the ordered quantity for \"{field}\"."),
        "exact_export_unread": "Not read: {count} values in the column {column} (first: row {row}). The assistant does not compare those values.",
        "exact_export_unread_one": "Not read: 1 value in the column {column} (row {row}). The assistant does not compare that value.",
        "exact_export_problem:po_number": "Choose the column with the purchase order number.",
        "exact_export_problem:item_code": "Choose the column with the item code.",
        "exact_export_problem:more_than_once": "The column {column} was chosen more than once.",
        "exact_export_problem:no_lines": ("The sample gave no order line: no row below the column titles has an item code and, if you chose "
                                          "that column, a quantity. Check the columns chosen."),
        "exact_export_problem:item_code_date": ("In {count} rows the item code is a date, a time or an error value (first: row {row}), so the "
                                                "assistant passes those rows over. Choose the column with the item code; if it is right, check "
                                                "those rows in the file: Excel can turn a code into a date."),
        "exact_export_problem:item_code_date_one": ("In 1 row the item code is a date, a time or an error value (row {row}), so the assistant "
                                                    "passes that row over. Choose the column with the item code; if it is right, check that row "
                                                    "in the file: Excel can turn a code into a date."),
        "exact_export_unopenable": "The sample can no longer be opened. Choose the file once more.",
        "exact_export_refused:map": ("The columns chosen are not complete: choose at least the column with the purchase order number and the "
                                     "column with the item code."),
        "exact_export_refused:file_type": "This file is no Excel or CSV file. Save an old Excel file (.xls) as .xlsx in Excel first.",
        "exact_export_refused:unreadable": ("The assistant cannot read this file: it is damaged, or a cell holds what its type does not allow. "
                                            "Open it in Excel, save it again and choose it once more."),
        "exact_export_refused:unreadable_row": ("Row {row}: the assistant cannot read a cell of this file. Open it in Excel, save it again and "
                                                "choose it once more."),
        "exact_export_refused:delimiter_or_encoding": ("The assistant cannot cut this CSV file into columns: it uses another separator or "
                                                       "another character set than the assistant reads. Save it as .xlsx in Excel and choose "
                                                       "that file."),
        "exact_export_refused:no_column": ("This file lacks the column {column}. Choose a column of this file for that field, or \"(not in the "
                                           "file)\"."),
        "exact_export_refused:double_column": ("Row {row}: the column {column} stands twice in the row with the column titles, so the assistant "
                                               "does not know which one is meant. Choose a column whose title stands there once."),
        "exact_export_refused:no_po_number": ("Row {row}: an item code without a purchase order number. If the number stands on the first line "
                                              "of each purchase order only, tick that."),
        "exact_export_refused:po_number_date": ("Row {row}: the purchase order number is a date, a time or an error value. Choose the column "
                                                "with the purchase order number; if that is right, check that row in the file."),
        "exact_export_refused:po_number_no_digit": ("Row {row}: the purchase order number holds no digit. Choose the column with the purchase "
                                                    "order number; if that is right, check that row in the file."),
        "exact_export_refused:po_number_no_folder": ("Row {row}: this purchase order number cannot be the name of a folder, so the assistant "
                                                     "cannot file it. Choose the column with the purchase order number; if that is right, "
                                                     "check that row in the file."),
        "exact_export_refused:no_line_id": ("Row {row}: an item code without a line number. Choose the column with the line number, or choose "
                                            "\"(not in the file)\": the assistant then counts the lines itself."),
        "exact_export_refused:line_id_date": ("Row {row}: the line number is a date, a time or an error value. Choose the column with the line "
                                              "number, or choose \"(not in the file)\": the assistant then counts the lines itself."),
        "exact_export_refused:double_line_id": ("Row {row}: this line number stands on an earlier line of the same purchase order already. "
                                                "Choose the column with the line number, or choose \"(not in the file)\": the assistant then "
                                                "counts the lines itself."),
        "exact_export_refused:surplus_cells": ("Row {row} of this file has more cells than the row of column titles. Usually a number or a "
                                               "description then holds a comma without quotation marks. Save the file as an Excel file (.xlsx) "
                                               "or with semicolons as the separator, and give it again."),
        "exact_export_refused:cell_count": ("Row {row} of this file has another number of cells than the row of column titles. In a file with "
                                            "commas as the separator a number or a description then usually holds a comma without quotation "
                                            "marks. Save the file as an Excel file (.xlsx) or with semicolons as the separator, and give it "
                                            "again."),
        "exact_export_refused:hidden_sheet": ("This Excel file holds data on a hidden sheet only. The assistant reads no hidden sheets: unhide the "
                                              "sheet, or save it as a file of its own, and give it again."),
        "exact_export_refused:several_sheets": ("This Excel file has more than one sheet with data ({names}). The assistant reads one sheet: "
                                                "save the sheet you mean as a file of its own and give that."),
        "exact_export_saved": "Saved.",
        "exact_export_changed": "Not saved: the connection was changed elsewhere meanwhile. Open the tab Settings again and check the columns.",
        "exact_part_articles": "3. Purchase prices of articles as an export from Exact (for the price list)",
        "exact_articles_intro": ("Choose a sample of the Exact article export and map the columns; without a supplier column, you choose the "
                                 "supplier on the tab Price list."),
        "exact_articles_sample": "Sample: an export of articles from Exact",
        "exact_articles_columns": "Columns of the export of the articles",
        "exact_articles_field:item_code": "Item code (required)",
        "exact_articles_field:price": "Purchase price (required)",
        "exact_articles_field:supplier": "Supplier",
        "exact_articles_price": "Purchase price",
        "exact_articles_problem:price": "Choose the column with the purchase price.",
        "exact_articles_problem:none": ("The sample gave no article: no row below the column titles has an item code and a price that can be "
                                        "read."),
        "exact_articles_read": "{articles} read; {passed}.",
        "exact_articles_read_reasons": "{articles} read; {passed} ({reasons}).",
        "exact_articles_left:no_item_code": "no item code",
        "exact_articles_left:no_supplier": "no supplier",
        "exact_articles_left:no_price": "price cannot be read",
        "exact_articles_left:twice": "article twice",
        "exact_state_to_enter": "Still to enter in Exact: {n}.",
        "hand_test_mode": "Test mode: enter these changes in the test Exact only.",
        "hand_tryout": "(try-out document)",
        "tryout_title": "Trying out with a purchase order from Exact",
        "tryout_intro": ("Make a made-up confirmation or cart with a chosen difference for a known purchase order here; the try-out "
                         "document stays on this PC."),
        "tryout_switch": "Test mode: the assistant works with the test Exact",
        "tryout_switch_help": ("In the test mode the assistant sends messages to your own addresses only (Settings, Your rules). Switching "
                               "the test mode off ends that: every message then goes to the address the settings give."),
        "tryout_saved": "Saved.",
        "tryout_saved_reader": "Saved. {service} works in the test mode only; from its next pass the assistant reads without AI.",
        "tryout_saved_open": ("Saved. The list Enter in Exact still holds {n} changes from try-out documents. Do not enter them in the real "
                              "Exact; drop them."),
        "tryout_saved_open_one": "Saved. The list Enter in Exact still holds 1 change from a try-out document. Do not enter it in the real Exact; drop it.",
        "tryout_switch_refilled": "The test mode was changed elsewhere meanwhile; the switch now shows what the settings file holds.",
        "tryout_not_offered": "Trying out is possible only in the test mode and while no authorization limit is set.",
        "tryout_po": "Purchase order",
        "tryout_change": "What differs?",
        "tryout_change:none": "Nothing: everything agrees",
        "tryout_change:price_small": "The price of the first line is 1 percent higher",
        "tryout_change:price_large": "The price of the first line is 10 percent higher",
        "tryout_change:date_later": "The delivery date of the first line is three days later",
        "tryout_change:date_much_later": "The delivery date of the first line is sixty days later",
        "tryout_make": "Make try-out confirmation (PDF)",
        "tryout_give": "Give the try-out confirmation to the assistant directly",
        "tryout_made": ("The try-out confirmation was made. Send it as an attachment to your own mailbox, to the folder the assistant reads, "
                        "or give it to the assistant directly."),
        "tryout_given": "The try-out confirmation lies in the watched folder. The assistant opens the case at its next pass, within a minute.",
        "tryout_cart_change": "What differs in the try-out cart?",
        "tryout_cart_change:none": "Nothing",
        "tryout_cart_change:price_small": "The price of the first line is 1 percent higher",
        "tryout_cart_make": "Make try-out cart",
        "tryout_cart_made": ("The try-out cart is ready. Open {link} in the browser that holds the assistant's extension: the bar at the top "
                             "of the page shows the outcome."),
        "tryout_none_known": "The assistant knows no purchase orders yet. Let a purchase order from Exact come in first.",
        "tryout_refused": "No try-out document can be made of this purchase order: {reason}.",
        "tryout_reason:no_lines": "it has no order lines",
        "tryout_reason:no_price": "the first lines have no price",
        "tryout_reason:no_date": "the first lines have no delivery date",
        "tryout_reason:character": "a text holds a character the try-out document cannot print",
        "tryout_reason:item_code": "an item code is too long",
        "tryout_reason:value": "a value does not fit the try-out document",
        "tryout_reason:read_back": "the try-out document would not read back exactly as the purchase order",
        "tryout_reason:not_found": "the assistant would not find the purchase order of the try-out document",
        "tryout_reason:version": "the assistant would not know which version of the purchase order to compare with",
        "tryout_nothing_sent": "This is a try-out document: the assistant sends nothing about it to a supplier.",
        "item_one": "1 item",
        "items_many": "{n} items",
        "unknown_po": "unknown",
        "line_word": "line",
        "article_word": "article",
        "status:closed": "closed",
        "status:review": "for review",
        "status:waiting": "waiting for the supplier",
        "status:failed": "failed",
        "state:review": "For review",
        "state:waiting_po": "Waits for its purchase order",
        "state:failed": "Failed",
        "state:handled": "Failed, handled by you",
        "state:copilot_wait": "Waits for Copilot",
        "state:service_wait": "Waits for {service}",
        "state:reading": "Being read",
        "state:waiting": "Waits for the supplier",
        "state:closed_itself": "Closed by itself",
        "state:closed_by_you": "Closed by you",
        "state:look": "To look at yourself",
        "state:looked": "Handled by you",
        "fail:unread": "the document is a scan without readable text",
        "fail:parser": "the assistant does not recognise the layout of this document",
        "fail:copilot": "Copilot could not read the document",
        "fail:other": "something went wrong while the case was processed",
        "fail_step:start": "opening the files of the case",
        "fail_step:po_versions": "fetching the purchase order",
        "fail_step:read_document": "reading the document",
        "fail_step:version": "choosing the version of the purchase order",
        "fail_step:entered": "taking over what you entered in Exact",
        "fail_step:match": "pairing the lines of the document with those of the purchase order",
        "fail_step:compare": "comparing the document with the purchase order",
        "fail_step:route": "deciding what happens with the differences",
        "fail_step:execute": "preparing the changes and sending the messages",
        "fail_step:result": "saving the result",
        "look:scan": "it is a scan without readable text, and the assistant could not tell what kind of document it is",
        "look:many": "it names more than one purchase order, and the assistant could not choose which one it belongs to",
        "look:unsure": "it is a scan, and the purchase order number the assistant read stands there without an item code of that order",
        "look:supplier": ("it is a scan, and the purchase order the assistant read is of another supplier than the supplier of the address "
                          "it was sent from"),
        "look:unfirm": ("it is a scan, and the purchase order number the assistant read is not certain: its line was read badly, or another order whose "
                        "number differs by one digit has an item code of this page too"),
        "look:pages": "too many scanned pages to read",
        "look:stuck": "the file could not be read in three passes in a row and is still in the folder of the assistant",
        "look:other": "the assistant could not place it",
        "field:price": "Price",
        "field:quantity": "Quantity",
        "field:unit": "Unit",
        "unit:pc": "pc",
        "field:delivery_date": "Delivery date",
        "field:line_presence": "Line present",
        "field:required_info": "Required information",
        "pair:matched": "present",
        "pair:split": "split",
        "pair:merged": "merged",
        "pair:combined": "lines {lines} confirmed together on one line",
        "combined_and": "and",
        "kind:po_line_price": "Price of the PO line",
        "kind:po_line_date": "Delivery date of the PO line",
        "kind:po_line_quantity": "Quantity of the PO line",
        "kind:article_price": "Article price",
        "kind:attach_document": "Confirmation attached",
        "kind:detach_document": "Confirmation removed",
        "kind:set_status": "Status of the purchase order",
        "reason:different": "Different",
        "reason:missing on the document": "Missing on the document",
        "reason:missing line": "Line missing",
        "reason:extra line": "Extra line",
        "reason:not in cart": "Not in the cart",
        "reason:later": "Later than ordered",
        "reason:earlier": "Earlier than ordered",
        "reason:different currency": "Another currency",
        "reason:currency missing": "Currency missing on the document",
        "reason:unknown price basis": "Price basis unknown",
        "reason:unknown unit conversion": "Unit conversion unknown",
        "reason:total only": "A total amount only",
        "reason:match uncertain": "Line match uncertain",
        "reason:unreadable or unverified source": "Source unreadable or not verified",
        "reason:price basis in doubt": "Price basis in doubt",
        "reason:no PO date": "No delivery date on the purchase order",
        "reason:merged line": "Merged line",
        "reason:no PO price": "No price on the purchase order",
        "reason:no PO quantity": "No quantity on the purchase order",
        "reason:no PO unit": "No unit on the purchase order",
        "reason:new supplier": "New supplier",
        "reason:supplier marked for review": "Supplier marked for review",
        "reason:no version selected": "No version of the purchase order chosen",
        "reason:reading incomplete: *": ("The reading of the confirmation is incomplete. Lines that stand on the document but are "
                                         "missing in the reading: {count}. The assistant asked the supplier nothing and prepared "
                                         "nothing: check the confirmation yourself."),
        "reason:scan cut off: lines below the edge are not on it": ("The scan is cut off: lines below the edge are not on it. The "
                                                                    "assistant asked the supplier nothing and prepared nothing: check "
                                                                    "the confirmation yourself, or ask the supplier for a complete "
                                                                    "scan."),
        "reason:scan read badly: most lines of a page are below the confidence threshold": (
            "The scan is hard to read: text recognition read most lines of a page with too little certainty. The assistant asked the supplier "
            "nothing and prepared nothing: check the confirmation yourself, or ask the supplier for a sharper scan."),
        "reason:scan lines do not add up to the printed total": (
            "The lines of the scan do not add up to the total printed on it. The assistant asked the supplier nothing and prepared nothing: "
            "check the confirmation yourself, or ask the supplier for a complete scan."),
        "reason:scan cannot be turned upright": (
            "The photo could not be turned upright: text recognition could not read the rows of the page level. The assistant asked the supplier "
            "nothing and prepared nothing: check the confirmation yourself, or ask the supplier for an upright scan."),
        "reason:PO found otherwise than by the number recognition": ("Check that this is the right purchase order: the assistant did not "
                                                                     "find it by the number after a word of the number recognition."),
        "reason:the list of changes to enter in Exact could not be read": ("The list Enter in Exact could not be read: the assistant "
                                                                           "compares with the purchase order as it was filed."),
        "reason:PO chosen by the items in the cart": "Check that this is the right purchase order: the assistant chose it by the items in the cart.",
        "reason:split line: parts differ": "Split line: the parts differ",
        "reason:no delivery date on the document": "No delivery date on the document",
        "reason:no lead time known for the supplier": "No lead time known for the supplier",
        "reason:delivery date beyond the lead time plus the tolerance": "Delivery date later than the lead time plus the margin",
        "reason:no price on the document": "No price on the document",
        "reason:quantity unknown for the price rule": "Quantity unknown for the price check",
        "reason:price above threshold": "Price difference above the threshold",
        "reason:PO total unknown": "Purchase order total unknown",
        "reason:cart: for the buyer": "Cart: for the buyer",
        "reason:messages off for this supplier": "The aid sends this supplier no questions by itself",
        "reason:could not be placed": "Could not be placed in the cart",
        "reason:not covered by a rule": "No set way of handling this difference",
        "reason:prepared change: apply by hand": "Prepared change: apply it by hand",
        "reason:write failed: *": "Write failed",
        "reason:write made, not verified: check in Exact": ("Change made in Exact, but the check after it failed: look in Exact whether "
                                                            "the value is right"),
        "reason:write outcome not known: check in Exact": ("Not sure whether the change was made in Exact: look in Exact which value is "
                                                           "there"),
        "reason:not applied: an earlier write failed *": "Not applied: an earlier write failed",
        "reason:not applied: an earlier change waits for a look in Exact *": "Not applied: look in Exact at the earlier change first",
        "reason:no address for the supplier": "No e-mail address of the supplier",
        "reason:message not sent": "Message not sent",
        "reason:try-out document: nothing is sent": "This is a try-out document: the assistant sends nothing about it to a supplier.",
        "reason:message bounced": "Message bounced",
        "reason:no answer in *": "No answer within the wait",
        "reason:supplier answered: read the reply": "The supplier answered: read the reply",
        "reason:no question is open": "No question is open any more: decide on this case",
        "reason:run cut off after writes: check the write log": ("The assistant stopped during this case, after it had already made a change "
                                                                  "or sent a message. Nothing was done again: ask the researcher to check in "
                                                                  "the case's log what already happened."),
        "reason:other": "Another reason",

        # The words of the settings redesign (plan of 3 December 2026): each lane of the build adds its own under its anchor.
        # settings redesign: looks
        "look_choice": "Look",
        "look_choice_help": "How this page looks. The choice stays in this browser on this PC and changes no setting.",
        "look:standaard": "Standard",
        "look:grootboek": "Ledger",
        "look:glas": "Liquid Glass light",
        "look:glas-donker": "Liquid Glass dark",





        # settings redesign: rail
        "rail_state:connected": "Connected",
        "rail_state:not_connected": "Not connected",
        "rail_state:lapsed": "Sign-in lapsed",
        "rail_state:watched_folder": "Watched folder",
        "rail_state:set": "Set",
        "rail_state:partly": "{set} of {total} set",
        "rail_state:not_set": "Not set yet",
        "rail_state:running": "Running",
        "rail_state:stopped": "Stopped",
        "rail_state:unknown": "Unknown",
        "rail_group:daily": "Daily",
        "rail_group:setup": "Set-up",
        "rail_group:state": "State",
        "test_mode_chip": "Test mode on",





        # settings redesign: rules
        "settings_short:price_pct": "The assistant changes the price within this percentage and the amount below.",
        "settings_short:price_abs": "Difference per piece times quantity; above this amount it comes to you.",
        "settings_short:lead_time_tolerance_days": "The assistant takes over a later delivery date within this margin.",
        "settings_short:first_cases_review": "Until this many are closed, each case comes to you (0: off).",
        "settings_short:ask_wait_working_days": "Without an answer within this time, the case comes to you.",
        "settings_short:buyer_name": "Stands under \"Purchasing\" in questions and approval requests; empty: \"Purchasing\" alone.",
        "settings_short:digest": "One digest a day, or a digest after every case.",
        "settings_short:digest_time": "The digest comes at the first pass from this time.",
        "settings_short:buyer_email": "For the digest and the copy of questions and approval requests.",
        "settings_short:own_addresses": "In the test mode the assistant sends messages here only.",
        "settings_short:language": "Language of the digest, the messages and the banner in the webshop.",
        "settings_short:approver_email": "Who approves the order again after a change above the authorization limit.",
        "rules_more": "More explanation",
        "rules_undo": "Undo",
        "rules_changed": "Changed, not saved yet",
        "rules_refused": "Not saved",
        "rules_count:one": "1 change in Your rules",
        "rules_count:many": "{count} changes in Your rules",
        "rules_one_change": "{field}: {old} \u2192 {new}",
        "rules_empty": "empty",
        "settings_field:always_take_delivery_date": "Always take over the supplier's delivery date",
        "settings_help:always_take_delivery_date": "On: the aid always takes over a later delivery date, also beyond the lead time plus the margin and also of a supplier without a known lead time. A confirmation without a delivery date and a line delivered in parts still come to you, and an order above the authorization limit still goes to the approver. Off: as above.",
        "settings_short:always_take_delivery_date": "On: the assistant also takes over a later date beyond the margin.",
        "settings_field:sender_as_supplier_address": "No address for the supplier? Ask the sender of the e-mail",
        "settings_help:sender_as_supplier_address": "On: when a supplier has no e-mail address under Suppliers, a question goes to the address the e-mail with the confirmation came from (the reply address of that e-mail, else its sender). An address under Suppliers always comes first. An e-mail you forwarded yourself does not count, and a confirmation that did not come by e-mail has no sender: then the case comes to you, as now. The address counts for that one case only.",
        "settings_short:sender_as_supplier_address": "On: without an address, the question goes to the e-mail's sender.",
        "settings_supplier_incoterm": "The Incoterm may be missing: no question",
        "settings_supplier_price": "Always take over a price difference (a service supplier, for example)",
        "settings_supplier_column:rules": "Not to you",
        "suppliers_rule:incoterm": "Incoterm",
        "suppliers_rule:price": "Price",
        "rules_on": "on",
        "rules_off": "off",
        "rules_unit:percent": "%",
        "rules_unit:euro": "euro",
        "rules_unit:days": "days",
        "rules_unit:cases": "cases",
        "rules_unit:working-days": "working days",





        # settings redesign: suppliers
        "suppliers_search": "Search suppliers",
        "suppliers_search_placeholder": "Name or e-mail address",
        "suppliers_count": "{n} suppliers",
        "suppliers_count_one": "1 supplier",
        "suppliers_found": "{shown} of {total} suppliers",
        "suppliers_without_email": "{n} without an e-mail address",
        "suppliers_none_found": "No supplier found for \"{query}\".",
        "suppliers_no_email": "no e-mail address",
        "suppliers_no_lead_time": "no lead time",
        "suppliers_day": "day",
        "suppliers_days": "days",
        "suppliers_column:lead_time": "Lead time",
        "suppliers_new_title": "New supplier",
        "suppliers_remove_question": "Remove {name}? Everything set for this supplier is removed. This cannot be undone.",
        "suppliers_remove_yes": "Remove",
        "suppliers_keep": "Keep it",





        # settings redesign: mailbox
        "mailbox_setup": "Set-up",
        "mailbox_row:mailbox": "Mailbox",
        "mailbox_row:send": "Sending",
        "mailbox_row:read": "Reading documents",
        "mailbox_send:auto": "Automatic",
        "mailbox_send:file": "Send nothing",
        "mailbox_send:smtp": "Through the SMTP server",
        "mailbox_send:microsoft": "Through the mailbox of the sign-in",
        "mailbox_read:parser": "Without AI",
        "mailbox_read:llm": "With Copilot",
        "mailbox_read:azure_openai": "With Azure OpenAI",
        "mailbox_read:foundry": "With Foundry",
        "mailbox_go:change": "Change",
        "mailbox_go:change_send": "Change sending",
        "mailbox_go:change_read": "Change reading documents",
        "mail_step_label": "{step}: {result}",
        "mail_result:ids": "filled in",
        "mail_result:ids_missing": "not filled in yet",
        "mail_result:ids_unsaved": "filled in, not saved yet",
        "mail_result:ids_optional": "not filled in, not needed for the watched folder",
        "mail_result:sign_in_optional": "not signed in, not needed for the watched folder",
        "mail_result:folder_optional": "no folder, the assistant works from the watched folder",
        "mail_result:send_auto": "automatic",
        "mail_result:send_file": "send nothing",
        "mail_result:send_smtp": "through the SMTP server",
        "mail_result:send_microsoft": "through the mailbox of the sign-in",
        "mail_result:signed_in": "signed in as {account}",
        "mail_result:not_signed_in": "not signed in",
        "mail_result:lapsed": "sign-in of {account} lapsed",
        "mail_result:no_folder": "no folder chosen yet",
        "mail_result:orders": "purchase orders from {folder}",
        "mail_result:no_key": "no key stored",





        # settings redesign: exact
        "exactview:setup": "Set-up",
        "exactview:row:po": "1. Purchase orders by e-mail (PDF)",
        "exactview:row:numbers": "Number recognition",
        "exactview:row:export": "2. Export of order lines",
        "exactview:row:articles": "3. Export of articles",
        "exactview:row:tryout": "Test mode",
        "exactview:open:set": "Set up",
        "exactview:open:change": "Change",
        "exactview:open:tryout": "Try out",
        "exactview:mode:on": "On",
        "exactview:mode:off": "Off",
        "exactview:steps": "Steps of this part",
        "exactview:step:1": "Choose a sample",
        "exactview:step:2": "Point out the columns",
        "exactview:step:3": "Test and save",
        "exactview:next": "Next step",
        "exactview:previous": "Previous step",
        "exactview:short:label": "The text that stands right before the value on the PDF.",
        "exactview:short:table_end": "The whole text of the row right under the last order line.",
        "exactview:short:senders": "Addresses or domains separated by commas; other senders count as order confirmations.",





        # settings redesign: state
        "assistant_lead": "What the assistant is doing now and whether everything still works. Nothing is set here.",
        "assistant_row:pass": "Last pass",
        "assistant_row:launcher": "The launcher",
        "assistant_row:stop": "STOP file",
        "assistant_row:waiting": "Waiting for {service}",
        "assistant_row:store": "Protected store",
        "assistant_word:no_pass": "No pass yet",
        "assistant_word:launcher_on": "Running",
        "assistant_word:launcher_off": "Not running",
        "assistant_word:given_up": "Stopped after errors",
        "assistant_word:stop": "Present",
        "assistant_word:orders_one": "1 purchase order",
        "assistant_word:orders_many": "{n} purchase orders",
        "assistant_word:store": "Refused",
        "assistant_detail:launcher_one": "since {since} · the assistant was started once",
        "assistant_detail:launcher_many": "since {since} · the assistant was started {n} times",
        "assistant_detail:launcher_off": "The assistant was started by hand, or is stopped.",
        "assistant_detail:orders": "purchase order {orders}",

        # The words of round 2 of the redesign (plan of 4 December 2026): each lane of round 2 adds its own under its anchor.
        # round 2: frame





        # round 2: review
        # Beoordelen in layout B (plan of 4 December 2026, Task 2): the heading of the case list, the short decision words (each with
        # today's full sentence, "confirm" to "unresolved", as its title), the fold of a point's two source lines, the state word of a
        # point, the second line of the case title in the decision panel, the second line of a case and of a document in the list, and
        # the heading in the list over a case on screen that left it.
        "review_cases": "Cases",
        "review_pages_one": "1 page",
        "review_pages": "{n} pages",
        "short:confirm": "Take over",
        "short:keep": "Keep",
        "short:ask": "Ask",
        "short:unresolved": "Unresolved",
        "review_source": "Source",
        "review_evidence": "Show in documents",
        "review_evidence_point": "Show in documents for point {n}",
        "review_return_point": "Back to point {n}",
        "review_next_point": "Next open point",
        "point_open": "To decide",
        "point_decided": "Decided",
        # package P31, part 12c: the help beside a point (aid/review/point_help.py)
        "earlier_title": "Other prices of this article ({n})",
        "earlier_more": "{n} older prices are not shown.",
        "earlier:order": "{price} · purchase order, version {version}{day}",
        "earlier:look": "{price} · purchase order, from the export {file}{day}",
        "earlier:ticked": "{price} · list {tab}, ticked by you{day}",
        "earlier:seen": "{price} · list {tab}, seen in version {version} of the purchase order{day}",
        "earlier:seen_export": "{price} · list {tab}, seen in an export from Exact{day}",
        "earlier:written": "{price} · list {tab}, put into Exact by the assistant{day}",
        "earlier:list": "{price} · purchase price on the tab {list_tab}, from the export {file}{day}",
        "earlier:list_now": "{price} · purchase price on the tab {list_tab} now, with what you entered since",
        "help_lead_text": ("The assistant knows no lead time for {supplier}. Type the number of days and press the button: the assistant "
                           "keeps it with the settings and uses it for the next cases of this supplier."),
        "help_lead_save": "Save lead time",
        "help_lead_empty": "Fill in the number of days first.",
        "help_lead_saved": ("Saved. Lead time of {supplier} in days: {days}. The assistant uses this from its next pass, within a minute."),
        "help_address_text": ("No e-mail address of {supplier} is known. Type the address and press the button: the assistant keeps it "
                              "with the settings."),
        "help_address_text_sender": ("No e-mail address of {supplier} is known. The confirmation came in from the address below: press the "
                                     "button to keep that address, or type another address."),
        "help_address_save": "Save address",
        "help_address_empty": "Fill in an e-mail address first.",
        "help_address_saved": "Saved. The address of {supplier} is {address}. A question to {supplier} now goes to this address.",
        "help_lead_conflict": "Another lead time of {supplier} was saved in the meantime: {days} days; nothing was changed.",
        "help_address_conflict": "Another address of {supplier} was saved in the meantime: {address}; nothing was changed.",
        "help_unavailable": "This cannot be saved here.",
        "review_case_line": "{items} · came in {time}",
        "review_list_line": "{items} · {time}",
        "review_list_gone": "No longer on the list",





        # round 2: p25
        "p25_unpaired:heading": "Line {n}: not paired",
        "p25_unpaired:unsure": "Line {n} of the supplier could not be paired with a line of the purchase order: its item code could not be read with certainty, so nothing of this line was compared.",
        "p25_unpaired:missing": "Line {n} of the supplier could not be paired with a line of the purchase order: its item code is missing, so nothing of this line was compared.",
        "p25_unpaired:other": "Line {n} of the supplier could not be paired with certainty with a line of the purchase order, so nothing of this line was compared.",
        "p25_unpaired:apart": "The items of this point were each decided on their own.",





        # round 2: compact
        "compact_group:handle": "What the assistant may handle itself",
        "compact_group:messages": "Questions, messages and approval",
        "compact_group:digest": "Digest, language and look",
        "compact_from": "from",
        "compact_close": "Close",
        "compact_open": "Open",
        "compact_state:done": "Done",
        "compact_state:attention": "To do",
        "compact_state:problem": "Problem",
        "compact_state:info": "Not needed",
        "compact_mail_intro": "With a Microsoft sign-in the assistant reads a mailbox folder itself.",
        "compact_exact_intro": "The assistant reads what Exact delivers; without a connection it changes nothing.",
        "compact_look": "In this browser only.",
        "compact_time": "Comes with the assistant's first round after it.",





        # round 2: other
        "other_column:tick": "Tick",
        "other_column:order": "Purchase order",
        "other_column:supplier": "Supplier",
        "other_column:line": "Line",
        "other_column:item": "Item",
        "other_column:field": "Field",
        "other_column:old": "Old",
        "other_column:new": "New",
        "other_field:po_line_price": "Price",
        "other_field:po_line_date": "Delivery date",
        "other_field:po_line_quantity": "Quantity",
        "other_field:article_price": "Purchase price",
        "other_article": "Article price",
        "other_back": "Put back",
        "other_back_before": "the price before it",
        "other_ticked": "{n} of {m} ticked",
        "other_tick_all": "Tick all",
        "other_drop": "Drop a file here or click to choose",
        "other_drop_types": "pdf, png or e-mail (.eml), one file",
        "other_drop_types_export": "pdf, png, e-mail (.eml) or an export from Exact (Excel or CSV), one file",
        "other_drop_types_pictures": "pdf, png, jpeg, tiff or e-mail (.eml), one file",
        "other_drop_types_export_pictures": "pdf, png, jpeg, tiff, e-mail (.eml) or an export from Exact (Excel or CSV), one file",
        "other_setup": "Set up",
        "other_column:date": "Date",
        "other_column:file": "File",
        "other_column:note": "Note",
    },
}


def reason_label(reason: str, strings: dict[str, str]) -> str | None:
    """The label of a reason among the strings of a language (STRINGS["nl"] or STRINGS["en"]): that of "reason:<reason>", else that
    of the first key ending in " *" whose text the reason begins with, its "{count}" the first number of the rest of the reason; None
    for a reason without a label."""
    if (label := strings.get(f"reason:{reason}")) is not None:
        return label
    for key, label in strings.items():
        prefix = key[len("reason:"):-1]
        if key.startswith("reason:") and key.endswith(" *") and reason.startswith(prefix):
            number = re.search(r"\d+", reason[len(prefix):])
            return label.replace("{count}", number[0] if number else "?")
    return None
