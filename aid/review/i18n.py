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
Package P32 (aid/linked.py): "files_outcome:reply_case", "files_outcome:reply_guess" and "files_outcome:replaced" label the new lines of
the intake file; "reason:already asked in case *", "reason:older than a confirmation handled already: *" and "reason:document names more
than one order: *" label the reasons of the points that take the place of a question, of an older confirmation and of a document of more
than one order, where reason_label fills "{case}", "{day}", "{other}" (the first and the second date of the rest, as dd-mm-yyyy) and
"{rest}"; "settings_field:" and "settings_help:" of linked_confirmations and several_orders_to_buyer label the two settings.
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
the row of the undo of an article price whose price before it the aid never read, "hand_row:po_line_add" the row of a standard charge to add as a new
line (aid/charges.py) and "hand_row:po_line_add_back" the row that removes it again, "hand_copy:description" the button of its description; "hand_tab_unread" is the tab's label while the list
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
(aid/review/pricelist_page.py): "pricelist_refused:<reason>" a refusal of the export of articles or of a price list given there (an
export with more than one sheet with data has the export reader's sentence, "exact_export_refused:several_sheets"; a price list has
its own, "pricelist_refused:sheets", which names the field where its sheet is chosen), "pricelist_column:<column>" the field of a
column of the price list, "pricelist_header:<column>" a column of its table and "pricelist_outcome:<outcome>" what became of a row of the list, by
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


# The words of the figures of the tab "Overzicht", in one block of their own (aid/review/activity.py, supplier_figures.py and habits.py), which STRINGS
# takes in at the head of each language. "figures_by:<by>" names a way to count (week or month), "figures_col:<column>" a column of the table of what
# the assistant did, "figures_help:<column>" what a column counts, "figures_why" and "figures_fail" head the two lists under it, with {last}, the
# periods they count ("figures_last:<by>_one" and "_many"), and "figures_none" and the keys that end in "_none" stand in the place of a table or a list
# that has nothing; "figures_skipped_one" and "_many" say under a table what could not be read. "figures_months" are the twelve months, parted by
# commas, and "figures_decimal" the mark between a whole number and its decimals, by which the figures are written in the language. The keys
# "figures_sup:<column>" head the columns of the figures per supplier, "figures_csv:<column>" those of the file for Excel and "figures_fig:<figure>"
# name a figure in it; "figures_few" is the word beside the number of orders of a supplier with fewer than five, "figures_few_note" and
# "figures_middle_note" the line under the table that says what it means and what a number of days is, and "figures_not_held" the sentence
# about what the figures do not hold. "figures_habit:<kind>" is the sentence of a rule that the aid suggests
# (aid/review/habits.py), "figures_habit_yes:<kind>" the button that sets it and "figures_habit_no" the button that refuses it for six months. The keys
# "figures_file:*" make the name of a file for Excel and "figures_file_failed" says what to do when it could not be saved.
_FIGURES = {
    "nl": {
        # --- what the assistant did, per week and per month (aid/review/activity.py) ---
        "figures_title": "Wat de assistent deed",
        "figures_by:week": "Per week",
        "figures_by:month": "Per maand",
        "figures_col:week": "Week van",
        "figures_col:month": "Maand",
        "figures_col:came_in": "Binnen",
        "figures_col:closed_by_assistant": "Vanzelf afgesloten",
        "figures_col:closed_by_buyer": "Door u afgesloten",
        "figures_col:waiting_supplier": "Wacht op leverancier",
        "figures_col:with_buyer": "Nog bij u",
        "figures_col:failed": "Mislukt",
        "figures_col:in_progress": "Nog in behandeling",
        "figures_col:entered": "In Exact ingevoerd",
        "figures_help:in_progress": "Wordt gelezen, wacht op de AI-dienst of wacht op de inkooporder.",
        "figures_help:failed": "Het lezen is mislukt. Ook de zaken die u zelf hebt afgehandeld staan hier.",
        "figures_help:entered": "Wijzigingen die u op In Exact invoeren hebt afgevinkt, geteld in de periode van het afvinken.",
        "figures_why": "Waarom kwamen zaken naar u? ({last})",
        "figures_why_none": "In deze tijd kwam geen zaak naar u.",
        "figures_fail": "Waarom mislukte het lezen? ({last})",
        "figures_fail_none": "In deze tijd mislukte het lezen niet.",
        "figures_last:week_one": "laatste week",
        "figures_last:week_many": "laatste {n} weken",
        "figures_last:month_one": "laatste maand",
        "figures_last:month_many": "laatste {n} maanden",
        "figures_none": "Er is nog geen zaak binnengekomen.",
        "figures_skipped_one": "1 map of bestand kon niet worden gelezen en telt niet mee.",
        "figures_skipped_many": "{n} mappen of bestanden konden niet worden gelezen en tellen niet mee.",
        "figures_months": "januari,februari,maart,april,mei,juni,juli,augustus,september,oktober,november,december",
        "figures_decimal": ",",
        "figures_file:activity": "overzicht",
        "figures_file:suppliers": "leveranciers",
        "figures_file:week": "week",
        "figures_file:month": "maand",
        "figures_file_failed": "Het bestand kon niet worden opgeslagen. Staat een bestand met deze naam open in Excel? Sluit het dan en probeer het opnieuw.",

        # --- the figures per supplier, for the yearly talk (aid/review/supplier_figures.py) ---
        "figures_sup_title": "Cijfers per leverancier",
        "figures_sup_none": "In deze periode is geen order naar een leverancier gegaan.",
        "figures_period": "Orders verstuurd van {first} tot en met {last}",
        "figures_sup:supplier": "Leverancier",
        "figures_sup:orders": "Orders",
        "figures_sup:confirmed": "Bevestigd",
        "figures_sup:differed": "Afwijkend van de order",
        "figures_sup:prices": "Prijsverschillen overgenomen",
        "figures_sup:late": "Later dan gevraagd",
        "figures_sup:questions": "Vragen aan de leverancier",
        "figures_supplier_none": "Leverancier onbekend",
        "figures_zero": "geen",
        "figures_of": "{n} van {m}",
        "figures_after_one": "Na 1 werkdag",
        "figures_after_many": "Na {days} werkdagen",
        "figures_not_yet": "Nog wachtend: {n}",
        "figures_left_out": "Weggelaten: {n}",
        "figures_unconfirmed": "Niet bevestigd: {n}",
        "figures_differ:price": "prijs {n}",
        "figures_differ:date": "datum {n}",
        "figures_differ:quantity": "aantal {n}",
        "figures_differ:lines": "regels {n}",
        "figures_not_compared": "Niet vergeleken: {n}",
        "figures_price_lines_one": "Op 1 regel",
        "figures_price_lines_many": "Op {n} regels",
        "figures_price_unvalued": "Zonder aantal, niet geteld: {n}",
        "figures_lines_one": "1 regel",
        "figures_lines_many": "{n} regels",
        "figures_later_one": "1 dag later",
        "figures_later_many": "{days} dagen later",
        "figures_asked": "{m} van {n} beantwoord",
        "figures_few": "weinig",
        "figures_few_note": "Weinig: minder dan {n} orders in deze periode, dus één order telt zwaar.",
        "figures_middle_note": "Bij dagen staat de middelste waarde.",
        "figures_not_held": "De cijfers laten niet zien of de goederen op de bevestigde dag kwamen: de assistent ziet geen ontvangsten.",
        "figures_fig:confirmed": "Bevestigd",
        "figures_fig:confirm_days": "Werkdagen tot bevestiging",
        "figures_fig:differed": "Afwijkend van de order",
        "figures_fig:prices": "Prijsverschillen overgenomen",
        "figures_fig:late": "Later dan gevraagd",
        "figures_fig:asked": "Vragen gesteld",
        "figures_fig:answers": "Werkdagen tot antwoord",
        "figures_csv:supplier": "Leverancier",
        "figures_csv:orders": "Orders verstuurd",
        "figures_csv:confirmed": "Bevestigd",
        "figures_csv:not_yet": "Nog binnen de wachttijd",
        "figures_csv:left_out": "Door u buiten beschouwing gelaten",
        "figures_csv:confirm_days": "Werkdagen tot bevestiging (middelste waarde)",
        "figures_csv:confirmations": "Bevestigingen",
        "figures_csv:compared": "Vergeleken met de order",
        "figures_csv:differed": "Afwijkend van de order",
        "figures_csv:in_price": "Afwijkend in prijs",
        "figures_csv:in_date": "Afwijkend in datum",
        "figures_csv:in_quantity": "Afwijkend in hoeveelheid of eenheid",
        "figures_csv:in_lines": "Afwijkend in regels",
        "figures_csv:price_sum": "Prijsverschillen overgenomen ({currency})",
        "figures_csv:price_sum_bare": "Prijsverschillen overgenomen",
        "figures_csv:price_lines": "Regels met een overgenomen prijs",
        "figures_csv:price_unvalued": "Regels met een prijs zonder aantal",
        "figures_csv:late_lines": "Regels later dan gevraagd",
        "figures_csv:late_days": "Dagen later dan gevraagd (middelste waarde)",
        "figures_csv:questions": "Vragen gesteld",
        "figures_csv:answered": "Vragen beantwoord",
        "figures_csv:answer_days": "Werkdagen tot antwoord (middelste waarde)",
        "figures_csv:few": "Cijfers op minder dan 5 orders",

        # --- the rules that the aid suggests from what the buyer keeps deciding the same way (aid/review/habits.py) ---
        "figures_habits_title": "Voorstellen voor een vaste regel",
        "figures_habits_none": "Er zijn nu geen voorstellen.",
        "figures_habit:price": ("U nam het prijsverschil van {supplier} de laatste {times} keer over, tussen {first} en {last} (grootste verschil: "
                                "{largest}). Als de assistent het voortaan zelf overneemt, geldt dat voor elk verschil, hoe groot ook."),
        "figures_habit:price_plain": ("U nam het prijsverschil van {supplier} de laatste {times} keer over, tussen {first} en {last}. Als de assistent "
                                      "het voortaan zelf overneemt, geldt dat voor elk verschil, hoe groot ook."),
        "figures_habit:incoterm": ("Bij {supplier} liet u een ontbrekende leveringsconditie (Incoterm) de laatste {times} keer zo, tussen {first} en "
                                   "{last}. Als de assistent die voortaan niet meer vraagt, geldt dat voor elke bevestiging van deze leverancier "
                                   "waarop de Incoterm ontbreekt."),
        "figures_habit_yes:price": "Ja, voor {supplier} altijd overnemen",
        "figures_habit_yes:incoterm": "Ja, bij {supplier} niet meer vragen",
        "figures_habit_no": "Nee, blijf het vragen",
        "figures_habit_declined": "De assistent blijft het u vragen. Dit voorstel komt de komende zes maanden niet terug.",
    },
    "en": {
        # --- what the assistant did, per week and per month (aid/review/activity.py) ---
        "figures_title": "What the assistant did",
        "figures_by:week": "Per week",
        "figures_by:month": "Per month",
        "figures_col:week": "Week of",
        "figures_col:month": "Month",
        "figures_col:came_in": "Received",
        "figures_col:closed_by_assistant": "Closed by the assistant",
        "figures_col:closed_by_buyer": "Closed by you",
        "figures_col:waiting_supplier": "Waiting for supplier",
        "figures_col:with_buyer": "Still with you",
        "figures_col:failed": "Failed",
        "figures_col:in_progress": "Still in progress",
        "figures_col:entered": "Entered in Exact",
        "figures_help:in_progress": "Being read, waiting for the AI service or waiting for the purchase order.",
        "figures_help:failed": "Reading failed. The cases you handled yourself are here too.",
        "figures_help:entered": "Changes you ticked on Enter in Exact, counted in the period of the tick.",
        "figures_why": "Why did cases come to you? ({last})",
        "figures_why_none": "No case came to you in this time.",
        "figures_fail": "Why did reading fail? ({last})",
        "figures_fail_none": "Reading did not fail in this time.",
        "figures_last:week_one": "last week",
        "figures_last:week_many": "last {n} weeks",
        "figures_last:month_one": "last month",
        "figures_last:month_many": "last {n} months",
        "figures_none": "No case has come in yet.",
        "figures_skipped_one": "1 folder or file could not be read and is not counted.",
        "figures_skipped_many": "{n} folders or files could not be read and are not counted.",
        "figures_months": "January,February,March,April,May,June,July,August,September,October,November,December",
        "figures_decimal": ".",
        "figures_file:activity": "overview",
        "figures_file:suppliers": "suppliers",
        "figures_file:week": "week",
        "figures_file:month": "month",
        "figures_file_failed": "The file could not be saved. Is a file of this name open in Excel? Close it and try again.",

        # --- the figures per supplier, for the yearly talk (aid/review/supplier_figures.py) ---
        "figures_sup_title": "Figures per supplier",
        "figures_sup_none": "No order was sent to a supplier in this period.",
        "figures_period": "Orders sent from {first} to {last}",
        "figures_sup:supplier": "Supplier",
        "figures_sup:orders": "Orders",
        "figures_sup:confirmed": "Confirmed",
        "figures_sup:differed": "Different from the order",
        "figures_sup:prices": "Price differences taken over",
        "figures_sup:late": "Later than asked",
        "figures_sup:questions": "Questions to the supplier",
        "figures_supplier_none": "Supplier unknown",
        "figures_zero": "none",
        "figures_of": "{n} of {m}",
        "figures_after_one": "After 1 working day",
        "figures_after_many": "After {days} working days",
        "figures_not_yet": "Still waiting: {n}",
        "figures_left_out": "Left out: {n}",
        "figures_unconfirmed": "Never confirmed: {n}",
        "figures_differ:price": "price {n}",
        "figures_differ:date": "date {n}",
        "figures_differ:quantity": "quantity {n}",
        "figures_differ:lines": "lines {n}",
        "figures_not_compared": "Not compared: {n}",
        "figures_price_lines_one": "On 1 line",
        "figures_price_lines_many": "On {n} lines",
        "figures_price_unvalued": "No quantity, not counted: {n}",
        "figures_lines_one": "1 line",
        "figures_lines_many": "{n} lines",
        "figures_later_one": "1 day later",
        "figures_later_many": "{days} days later",
        "figures_asked": "{m} of {n} answered",
        "figures_few": "few",
        "figures_few_note": "Few: fewer than {n} orders in this period, so one order weighs heavily.",
        "figures_middle_note": "For days the middle value is shown.",
        "figures_not_held": "The figures do not show whether the goods came on the confirmed day: the assistant does not see receipts.",
        "figures_fig:confirmed": "Confirmed",
        "figures_fig:confirm_days": "Working days to confirmation",
        "figures_fig:differed": "Different from the order",
        "figures_fig:prices": "Price differences taken over",
        "figures_fig:late": "Later than asked",
        "figures_fig:asked": "Questions asked",
        "figures_fig:answers": "Working days to an answer",
        "figures_csv:supplier": "Supplier",
        "figures_csv:orders": "Orders sent",
        "figures_csv:confirmed": "Confirmed",
        "figures_csv:not_yet": "Still within the wait",
        "figures_csv:left_out": "Left out by you",
        "figures_csv:confirm_days": "Working days to confirmation (middle value)",
        "figures_csv:confirmations": "Confirmations",
        "figures_csv:compared": "Compared with the order",
        "figures_csv:differed": "Different from the order",
        "figures_csv:in_price": "Different in price",
        "figures_csv:in_date": "Different in date",
        "figures_csv:in_quantity": "Different in quantity or unit",
        "figures_csv:in_lines": "Different in lines",
        "figures_csv:price_sum": "Price differences taken over ({currency})",
        "figures_csv:price_sum_bare": "Price differences taken over",
        "figures_csv:price_lines": "Lines with a price taken over",
        "figures_csv:price_unvalued": "Lines with a price and no quantity",
        "figures_csv:late_lines": "Lines later than asked",
        "figures_csv:late_days": "Days later than asked (middle value)",
        "figures_csv:questions": "Questions asked",
        "figures_csv:answered": "Questions answered",
        "figures_csv:answer_days": "Working days to an answer (middle value)",
        "figures_csv:few": "Figures resting on fewer than 5 orders",

        # --- the rules that the aid suggests from what the buyer keeps deciding the same way (aid/review/habits.py) ---
        "figures_habits_title": "Suggestions for a fixed rule",
        "figures_habits_none": "There are no suggestions now.",
        "figures_habit:price": ("You took over the price difference of {supplier} the last {times} times, between {first} and {last} (largest "
                                "difference: {largest}). If the assistant takes it over by itself from now on, that holds for every difference, "
                                "however large."),
        "figures_habit:price_plain": ("You took over the price difference of {supplier} the last {times} times, between {first} and {last}. If the "
                                      "assistant takes it over by itself from now on, that holds for every difference, however large."),
        "figures_habit:incoterm": ("With {supplier} you left a missing delivery term (Incoterm) as it was the last {times} times, between {first} "
                                   "and {last}. If the assistant stops asking about it from now on, that holds for every confirmation of this "
                                   "supplier that has no Incoterm."),
        "figures_habit_yes:price": "Yes, always take over for {supplier}",
        "figures_habit_yes:incoterm": "Yes, stop asking about it for {supplier}",
        "figures_habit_no": "No, keep asking me",
        "figures_habit_declined": "The assistant keeps asking you. This suggestion does not come back for six months.",
    },
}


STRINGS: dict[str, dict[str, str]] = {
    "nl": {
        **_FIGURES["nl"],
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
        "reply_question": "Onze vraag van {date}",
        "outgoing_summary": "Bericht dat bij afsluiten naar {supplier} gaat",
        "outgoing_subject": "Onderwerp",
        "overtaken": "Zaak {case}, een nieuwere bevestiging, noemt voor deze regel {value}.",
        "message_changed": "Het bericht is veranderd sinds u het zag. Lees het bericht nog eens en sluit de zaak dan af.",
        "ai_write": "Laat de AI-dienst dit bericht schrijven",
        "ai_writing": "De AI-dienst schrijft het bericht...",
        "ai_standard": "Toch de standaardtekst",
        "ai_note": "De vragen en de getallen schrijft de assistent zelf. De AI-dienst schreef de gemarkeerde zinnen: lees die.",
        "ai_part_start": "Door de AI-dienst:",
        "ai_part_end": "(einde)",
        "ai_refused": "De AI-dienst gaf geen tekst die klopt; dit is de standaardtekst.",
        "ai_stale": "De punten zijn veranderd nadat de AI-dienst dit bericht schreef; er gaat de standaardtekst mee. U kunt het bericht opnieuw laten schrijven.",
        "ai_declined": "U koos de standaardtekst; die gaat mee.",
        "replies_from_unknown": "Van een onbekende afzender",
        "replies_attachments": "Bijlagen",
        "replies_no_text": "Dit antwoord bevat geen tekst.",
        "replies_unreadable": "Een antwoord van de leverancier kan niet worden gelezen ({file}). Kijk in uw postvak.",
        "choose_write": "Kies eerst een schrijfactie.",
        "review_tab": "Beoordelen",
        "hand_tab": "In Exact invoeren",
        "hand_tab_count": "In Exact invoeren ({n})",
        "hand_tab_unread": "In Exact invoeren (?)",
        "hand_intro": ("Er is nog geen verbinding met Exact. Voer de wijzigingen zelf in Exact in, selecteer ze hier en klik op In Exact "
                       "invoeren."),
        "hand_nothing": "Er is niets in te voeren. Nieuwe wijzigingen komen hier vanzelf na een controle of een besluit op Beoordelen.",
        # --- what a press did not note (aid/review/hand_missed.py) ---
        "hand_was": "(was {value}, vandaag gewijzigd)",
        "hand_missed_line": "Order {number}, regel {line}",
        "hand_missed_article": "Artikel {code}",
        "hand_missed_charge": "Order {number}, {text}",
        "hand_missed_unknown": "Een aangevinkte regel",
        "hand_missed_entered": "niet afgevinkt",
        "hand_missed_dropped": "niet van de lijst gehaald",
        "hand_missed_replaced": "{field} is intussen {now} (u zag {seen}).",
        "hand_missed_replaced_handled": "{field} is intussen {now} (u zag {seen}), en die regel is al afgehandeld.",
        "hand_missed_do": "Pas Exact aan en vink de regel dan af.",
        "hand_missed_elsewhere": "Deze regel was al in een ander venster afgehandeld.",
        "hand_missed_seen": "De assistent had de waarde al op de inkooporder gezien.",
        "hand_missed_withdrawn": "De nieuwste bevestiging vraagt deze wijziging niet meer (u zag {seen}). Staat die al in Exact, zet dan de oude waarde terug.",
        "hand_missed_gone": "Deze regel staat niet meer op de lijst.",
        "hand_missed_step:attach": "Order {number}, bevestiging bijvoegen",
        "hand_missed_step:status": "Order {number}, status op Bevestigd",
        "hand_missed_step_elsewhere": "Deze stap was al in een ander venster afgevinkt.",
        "hand_missed_step_newer": "Er is intussen een nieuwere bevestiging: bekijk de stap in de lijst en vink die af.",
        "hand_missed_field:po_line_price": "De prijs",
        "hand_missed_field:po_line_date": "De leverdatum",
        "hand_missed_field:po_line_quantity": "Het aantal",
        "hand_missed_field:article_price": "De inkoopprijs",
        "hand_missed_field:po_line_add": "Het bedrag",
        # --- the tab In Exact invoeren, work of 22 December 2026 (aid/review/exact_work.py, order_blocks.py) ---
        "hand_nothing_attach_one": ("Er zijn geen wijzigingen om in te voeren. Wel wacht er 1 bevestiging: voeg haar in Exact bij en zet de "
                                    "status op Bevestigd."),
        "hand_nothing_attach_many": ("Er zijn geen wijzigingen om in te voeren. Wel wachten er {n} bevestigingen: voeg ze in Exact bij en zet "
                                     "de status op Bevestigd."),
        "todo:closed_attach": "Voeg de bevestiging in Exact bij en zet de status op Bevestigd: tabblad In Exact invoeren.",
        "todo:closed_changes_attach": "Voer de wijzigingen in Exact in en voeg de bevestiging bij: tabblad In Exact invoeren.",
        "todo:closed_status": "Zet de status in Exact op Bevestigd: tabblad In Exact invoeren.",
        "todo:closed_changes_status": "Voer de wijzigingen in Exact in en zet de status op Bevestigd: tabblad In Exact invoeren.",
        "hand_left": "In Exact nog te doen voor deze order: {todo}.",
        "hand_left_changes_one": "1 wijziging invoeren",
        "hand_left_changes_many": "{n} wijzigingen invoeren",
        "hand_left_attach": "de bevestiging bijvoegen",
        "hand_left_status": "de status op Bevestigd zetten",
        "hand_left_and": "en",
        "hand_left_go": "Naar In Exact invoeren",
        "hand_row:article_price_entered": "artikel {item}: inkoopprijs {old} (door u ingevoerd op {day}) → {new}",
        "hand_done_ticked_unchecked": "(door u afgevinkt op {date}, nog niet gecontroleerd)",
        "hand_unchecked_one": ("1 wijziging door u ingevoerd en nog niet gecontroleerd: de assistent controleert die zodra hij een nieuwe "
                               "afdruk van de inkooporder of een export uit Exact krijgt."),
        "hand_unchecked_many": ("{n} wijzigingen door u ingevoerd en nog niet gecontroleerd: de assistent controleert ze zodra hij een nieuwe "
                                "afdruk van de inkooporder of een export uit Exact krijgt."),
        # --- end of the work of 22 December 2026 ---
        # --- the blocks of the switch hand_helpers (aid/review/order_blocks.py) ---
        "hand_intro_helpers": ("Voer de wijzigingen zelf in Exact in. Per inkooporder staat hier alles bij elkaar: vink af wat klaar is en klik op "
                               "Klaar in Exact."),
        "hand_entered_helpers": "Klaar in Exact",
        "hand_entered_helpers_count": "Klaar in Exact ({n})",
        "blk_order": "Inkooporder",
        "blk_line": "Regel {n}",
        "blk_article": "Artikelprijs",
        "blk_attach": "Bevestiging bijvoegen:",
        "blk_status": "Status op Bevestigd zetten",
        "blk_then": "Daarna in Exact: Verrichten.",
        "blk_confirmed_on": "bevestigd op {date}",
        "blk_pricelist": "Prijslijst {label}",
        "blk_all_of": "Alles van {title} aanvinken",
        "blk_cleared_hidden": "Ook {n} vinkje(s) gewist in regels die u niet zag.",
        "blk_total_orders_one": "1 inkooporder",
        "blk_total_orders_many": "{n} inkooporders",
        "blk_total_lists_one": "1 prijslijst",
        "blk_total_lists_many": "{n} prijslijsten",
        "blk_total_steps_one": "1 stap",
        "blk_total_steps_many": "{n} stappen",
        "blk_more_below": "nog {what} hieronder",
        "blk_more_some": "meer hieronder",
        "blk_more_and": " en ",
        "blk_list_name": "Lijst met inkooporders",
        "blk_search": "Zoek op inkoopordernummer",
        "blk_hidden_ticked": "en {n} aangevinkt maar niet zichtbaar",
        "blk_none_found": "Geen order gevonden met deze zoekterm.",
        "blk_empty": "Er is niets in te voeren of bij te voegen.",
        "blk_folder": "Map met de bevestigingen om bij te voegen:",
        "blk_copy_path": "Kopieer pad",
        "blk_copy_path_of": "Kopieer pad van {file}",
        "blk_open_folder": "Map openen",
        "blk_folder_opened": "De map is geopend.",
        "blk_folder_not_opened": "De map is niet geopend. Pad: {path}",
        "blk_folder_held_one": "1 afgevinkte bevestiging staat nog in de map, want het bestand is open. Sluit het, dan haalt de assistent het weg.",
        "blk_folder_held_many": "{n} afgevinkte bevestigingen staan nog in de map, want de bestanden zijn open. Sluit ze, dan haalt de assistent ze weg.",
        "blk_folder_failed_one": "1 bevestiging kon niet in de map worden gezet: zoek die zelf in de map van de zaak.",
        "blk_folder_failed_many": "{n} bevestigingen konden niet in de map worden gezet: zoek die zelf in de map van de zaak.",
        "blk_expired_one": "1 bevestiging is na 45 dagen van de lijst gegaan zonder te zijn afgevinkt.",
        "blk_expired_many": "{n} bevestigingen zijn na 45 dagen van de lijst gegaan zonder te zijn afgevinkt.",
        "blk_chip_first": "Kopieer {date}, eerste dag",
        "blk_chip_last": "Kopieer {date}, laatste dag",
        "blk_chip_first_week": "Kopieer {date}, eerste dag van week {week}",
        "blk_chip_last_week": "Kopieer {date}, laatste dag van week {week}",
        "blk_steps_done_one": "1 stap afgevinkt.",
        "blk_steps_done_many": "{n} stappen afgevinkt.",
        "blk_steps_not_dropped": "Een bevestiging of status kunt u niet overslaan: vink die af als ze klaar zijn.",
        "blk_done_head": "Bevestiging inkooporder {number} ({supplier}), bestand {file}",
        "blk_done_head_alone": "Bevestiging inkooporder {number}, bestand {file}",
        "blk_done_both": "(bijgevoegd en status gezet door u op {date})",
        "blk_done_both_days": "(bijgevoegd door u op {attach}, status gezet op {status})",
        "blk_done_attach": "(bijgevoegd door u op {date})",
        "blk_done_status": "(status gezet door u op {date})",
        "blk_step_not_put_back": "Dit is een bevestiging of een status: er is geen oude waarde om terug te zetten. Gebruik Weer op de lijst zetten.",
        "blk_undo_last": "Laatste keer terugnemen",
        "blk_undone_one": "1 regel staat weer op de lijst.",
        "blk_undone_many": "{n} regels staan weer op de lijst.",
        "blk_undo_none": "Er is niets om terug te nemen.",
        # --- end of the blocks ---
        "hand_block_po": "Inkooporder {number} ({supplier})",
        "hand_block_po_alone": "Inkooporder {number}",
        "hand_block_articles": "Artikelprijzen",
        "hand_row:po_line_price": "regel {line} ({item}): prijs {old} → {new}",
        "hand_row:po_line_date": "regel {line} ({item}): leverdatum {old} → {new}",
        "hand_row:po_line_quantity": "regel {line} ({item}): aantal {old} → {new}",
        "hand_row:article_price": "artikel {item}: inkoopprijs {old} → {new}",
        "hand_row:article_price_unrecorded": "artikel {item}: nieuwe inkoopprijs {new} (geen vorige prijs in deze wijziging)",
        "hand_row:article_price_back": "artikel {item}: inkoopprijs {old} terugzetten naar de prijs van daarvoor",
        "hand_row:po_line_add": "Regel toevoegen: {description}, {new} (artikel {article}, aantal 1)",
        "hand_row:po_line_add_back": "Regel verwijderen: {description}, {old} (artikel {article}, aantal 1)",
        "hand_unknown": "onbekend",
        "hand_empty": "leeg",
        "hand_copy": "Kopieer {text}",
        "hand_copy:order": "Kopieer {text}, inkoopordernummer",
        "hand_copy:article": "Kopieer {text}, artikelcode",
        "hand_copy:description": "Kopieer {text}, omschrijving van de nieuwe regel",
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
        "hand_entered": "In Exact invoeren",
        "hand_entered_count": "In Exact invoeren ({n})",
        "hand_dropped": "Niet invoeren",
        "hand_dropped_count": "Niet invoeren ({n})",
        "hand_block": "Inkooporder of artikelprijzen",
        "hand_block_entered": "Groep invoeren",
        "hand_pricelist": "Prijslijst",
        "hand_pricelist_entered": "Prijslijst invoeren",
        "hand_tick_first": "Selecteer eerst één of meer regels.",
        "hand_tick_all": "Alles selecteren",
        "hand_tick_none": "Selectie wissen",
        "hand_choose_first": "Kies eerst een groep of prijslijst.",
        "hand_entered_one": "1 wijziging verwerkt in de werklijst.",
        "hand_entered_many": "{n} wijzigingen verwerkt in de werklijst.",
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
        "hand_done_empty": "Nog geen wijzigingen verwerkt in de laatste 14 dagen.",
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
        "hand_attach_alone": "alleen bijvoegen",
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
        "problem:damaged_one": ("Zaak {ids} is onleesbaar: geef het document nog eens aan de assistent (het staat in inbox/processed). "
                                "De assistent controleert het dan vanaf het begin, ook als de zaak al was afgehandeld."),
        "problem:damaged_many": ("{n} zaken zijn onleesbaar ({ids}): geef de documenten nog eens aan de assistent (ze staan in "
                                 "inbox/processed). De assistent controleert ze dan vanaf het begin, ook al afgehandelde zaken."),
        "alert:disk_low": ("De schijf van deze pc is bijna vol: de assistent kan dan niet meer opslaan. Maak ruimte vrij op de pc."),
        "alert:mailbox_error": ("De assistent kan het postvak niet lezen: er komen geen nieuwe bevestigingen binnen. Open de "
                                "beoordelingspagina en kijk onder Instellingen, Stand van de assistent."),
        "alert:settings_unreadable": ("Het instellingenbestand heeft een fout. Open de beoordelingspagina: onder Instellingen, Stand van de "
                                      "assistent staat waar."),
        "alert:given_up": ("De assistent staat stil: de starter start hem niet meer na herhaalde fouten. Open de beoordelingspagina "
                           "en kijk onder Instellingen, Stand van de assistent."),
        "alert:no_pass": ("De assistent staat stil: er is al een tijd geen ronde gemaakt. Open de beoordelingspagina en kijk onder "
                          "Instellingen, Stand van de assistent."),
        "alert:lapsed": ("De assistent kan de postbus niet meer lezen: de aanmelding bij Microsoft is verlopen. Meld u opnieuw aan op het "
                         "tabblad Instellingen van de beoordelingspagina."),
        "alert:copilot_down": ("De AI-dienst werkt niet: documenten blijven liggen. Open de beoordelingspagina en kijk onder "
                               "Instellingen, Postvak en AI."),
        "alert:service_wait": ("De AI-dienst werkt niet: documenten blijven liggen. Open de beoordelingspagina en kijk onder "
                               "Instellingen, Postvak en AI."),
        "alert:store": ("Aanmelden kan niet: de beveiligde opslag van de aanmelding is geweigerd. Open de beoordelingspagina en kijk onder "
                        "Instellingen, Postvak en AI."),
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
        "row_address_left": "Een vraag is nog niet verstuurd: sla het e-mailadres van de leverancier op, of kies iets anders bij het punt.",
        "row_open": "Dit punt blijft open: bij afsluiten blijft de zaak ter beoordeling.",
        "row_asks": "Bij afsluiten gaat er een vraag naar {supplier}.",
        "row_asks_sender": "Bij afsluiten gaat er een vraag naar {supplier}, aan de afzender van de e-mail met de bevestiging.",
        "row_asks_no_address": ("Van {supplier} is geen e-mailadres bekend: vul het in onder Instellingen, Leveranciers, anders gaat de "
                                "vraag niet weg."),
        "row_asks_as_file": "Verzenden staat op Bestanden: de vraag wordt als bestand bewaard en niet verzonden.",
        "row_asks_writes:de": "Deze leverancier schrijft Duits: kies onder Instellingen, Leveranciers, de taal van de berichten.",
        "row_asks_writes:en": "Deze leverancier schrijft Engels: kies onder Instellingen, Leveranciers, de taal van de berichten.",
        "row_write_yourself": "Hierover kan de assistent geen vraag opstellen: mail de leverancier zelf, of kies Onopgelost.",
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
        "files_outcome:reply_case": "Bijlage van een antwoord gelezen als nieuwe bevestiging: zaak geopend voor inkooporder {number}",
        "files_outcome:reply_guess": ("Bijlage van een antwoord gelezen als nieuwe bevestiging: zaak geopend op de inkooporder van de vraag "
                                      "({number}); kijk na of dat klopt"),
        "files_outcome:replaced": ("Nieuwere bevestiging voor inkooporder {number} is binnen: deze zaak is vervangen en afgesloten, "
                                   "u hoeft er niets mee"),
        "files_outcome:older": "Een nieuwere bevestiging was al verwerkt (zaak {case}). U hoeft met deze niets te doen.",
        "files_outcome:withdrawn": ("Inkooporder {number}: {n} voorbereide wijziging(en) is van de lijst In Exact invoeren gehaald, want deze "
                                    "bevestiging noemt de oude waarde weer"),
        "files_outcome:withdrawn_other": ("Inkooporder {number}: {n} voorbereide wijziging(en) is van de lijst In Exact invoeren gehaald, want "
                                          "een nieuwere bevestiging noemt een andere waarde"),
        "files_outcome:withdrawn_charge": ("Inkooporder {number}: {n} voorbereide wijziging(en) is van de lijst In Exact invoeren gehaald, want "
                                           "een nieuwere bevestiging noemt deze kosten niet, of een ander bedrag"),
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
        "files_skipped:small_picture": "Een kleine afbeelding naast een document, zoals een logo: niet gelezen",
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
        "pricelist_list": "Prijslijst (Excel, csv, pdf of scan)",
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
                           "gezet. Heeft een lijst meer prijskolommen, zoals per klantniveau, dan vraagt de assistent boven de tabel welke voor u "
                           "geldt. Bij deze kolom staat dan vorige keer."),
        "pricelist_tier_none": ("Heeft de lijst meer prijskolommen, zoals per klantniveau, dan vraagt de assistent boven de tabel welke voor u "
                                "geldt. De assistent onthoudt uw antwoord voor deze leverancier zodra u de lijst op de lijst In Exact invoeren zet."),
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
                               "Inkoopassistent opnieuw, of geef dit door aan de onderzoeker. Is de schijf vol? Maak dan ruimte vrij."),
        "assistant_pass_none": ("De assistent heeft nog geen ronde gemaakt. Start de Inkoopassistent, of geef dit door aan de onderzoeker. "
                                "Is de schijf vol? Maak dan ruimte vrij."),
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
        "assistant_damaged": ("Onleesbare zaken: {ids}. Geef het document nog eens aan de assistent: het staat in inbox/processed. De "
                              "assistent controleert het dan vanaf het begin, ook als de zaak al was afgehandeld. De oude map van de "
                              "zaak mag daarna weg."),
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
        "settings_ai_test:403": "Controleer de machtigingen en de beheerderstoestemming en test de verbinding opnieuw.",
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
        "settings_field:linked_confirmations": "Een nieuwere bevestiging bij dezelfde order volgen",
        "settings_help:linked_confirmations": ("Een bevestiging in het antwoord van een leverancier wordt ook gelezen. Een nieuwere "
                                               "bevestiging vervangt een oudere zaak van dezelfde order, een vraag gaat niet twee keer weg "
                                               "en een regel die een ander document bevestigt, wordt niet gevraagd."),
        "settings_field:several_orders_to_buyer": "Een document met meer dan één order aan u voorleggen",
        "settings_help:several_orders_to_buyer": ("Noemt een bevestiging ook een andere order die de assistent kent, dan komt de hele zaak "
                                                  "naar u, voordat er iets wordt gevraagd of voorbereid."),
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
        "settings_field:parallel_readings": "Aantal documenten dat de assistent tegelijk leest",
        "settings_help:parallel_readings": ("Een getal van 1 tot 4. Bij 1 leest de assistent de documenten een voor een. Een hoger getal "
                                            "maakt een grote stapel sneller klaar; de uitkomsten blijven gelijk."),
        "settings_field:non_working_days": "Dagen die niet meetellen als werkdag",
        "settings_help:non_working_days": ("Eén dag of periode per regel, bijvoorbeeld 25-12-2026 of 28-12-2026 t/m 1-1-2027. Zaterdag en "
                                           "zondag tellen nooit mee. Deze dagen tellen niet mee in de wachttijd op een antwoord."),
        "settings_field:desktop_alerts": "Melding op het scherm als de assistent stilvalt",
        "settings_help:desktop_alerts": ("Aan: de starter toont een melding op uw scherm als de assistent niet meer werkt, bijvoorbeeld "
                                         "als de aanmelding verlopen is. Hooguit een melding per dag per soort."),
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
        "settings_problem:supplier_language": "Standaard, Nederlands, English of Deutsch",
        "settings_supplier_column:language": "Taal van berichten",
        "settings_supplier_language": "Taal van berichten",
        "settings_supplier_language_info": "De taal van de vragen en herinneringen aan deze leverancier. Standaard is de taal van de instellingen.",
        "language_choice:": "Standaard", "language_choice:nl": "Nederlands", "language_choice:en": "English", "language_choice:de": "Deutsch",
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
        "s03_nothing_asked": "Deze regel staat nergens op de bevestiging: daarover vraagt u de leverancier niets.",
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
        "kind:po_line_add": "Regel toegevoegd aan de order",
        "reason_decimal": ",",
        "reason:standard charge to check: amount": "Vracht- of verpakkingskosten: bedrag controleren",
        "reason_help:standard charge to check: amount": "Vracht- of verpakkingskosten, maar het bedrag is niet zeker gelezen. Kijk op de bevestiging en voeg de regel zelf toe in Exact.",
        "reason:standard charge to check: quantity": "Vracht- of verpakkingskosten: aantal is niet 1",
        "reason_help:standard charge to check: quantity": "Vracht- of verpakkingskosten, maar het aantal op de regel is niet 1. Kijk op de bevestiging en voeg de regel zelf toe in Exact.",
        "reason:standard charge to check: negative": "Vracht- of verpakkingskosten: negatief bedrag",
        "reason_help:standard charge to check: negative": "Vracht- of verpakkingskosten met een negatief bedrag, een korting of een creditnota. Kijk op de bevestiging en pas de order zelf aan in Exact.",
        "reason:standard charge to check: currency": "Vracht- of verpakkingskosten: andere valuta",
        "reason_help:standard charge to check: currency": "Vracht- of verpakkingskosten in een andere valuta dan de order. Kijk op de bevestiging en voeg de regel zelf toe in Exact.",
        "reason:standard charge to check: order line": "Vracht- of verpakkingskosten: de order heeft al zo'n regel",
        "reason_help:standard charge to check: order line": "De order heeft al een regel voor dit soort kosten, dus de assistent voegt er niet zelf een tweede aan toe. Kies Overnemen om de regel toch op de lijst In Exact invoeren te zetten, of Houden om niets toe te voegen.",
        "reason:standard charge to check: list": "Vracht- of verpakkingskosten: lijst niet te lezen",
        "reason_help:standard charge to check: list": "De assistent kon de lijst In Exact invoeren niet lezen en weet dus niet of de regel al is toegevoegd. Kijk in Exact en voeg de regel zelf toe als hij er nog niet staat.",
        "reason:standard charge not taken over": "Vracht- of verpakkingskosten niet vanzelf overgenomen",
        "reason_help:standard charge not taken over": ("De assistent kon de regel niet zelf toevoegen bij het afsluiten. Kijk op de bevestiging en voeg "
                                                       "de regel zelf toe in Exact, of kies Houden."),
        "charges_reopened": "Een regel met vracht- of verpakkingskosten kon niet worden overgenomen: beslis er nog over.",
        "reason:standard charge above the highest amount": "Vracht- of verpakkingskosten boven het hoogste bedrag dat is ingesteld",
        "reason:standard charge already on the order: *": ("Deze order kreeg al een regel {text} van {amount} (zaak {case}). "
                                                           "Kijk of er een tweede regel bij moet."),
        "reason:standard charge taken over already in case *": "Kostenregel stond al op de lijst (zaak {case})",
        "reason:standard charge taken over when the case closes: *": "Kostenregel: wordt overgenomen bij afsluiten: {amount}",
        "reason:standard charge taken over: *": "Standaard kostenregel overgenomen: {amount}",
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
        "reason:value not on the row of the confirmation: *": "Regel {1} ({2}): {3} {4} staat niet op de regel van de bevestiging.",
        "reason:row not found on the confirmation: *": "Regel {1} ({2}): de regel van de bevestiging is niet te vinden, dus {3} {4} is niet te controleren.",
        "reason:value read other than printed: *": "Regel {1} ({2}): {3}: de bevestiging drukt {4}; de assistent had {5} gelezen.",
        "reason:value disagrees with the print: *": "Regel {1} ({2}): de assistent las {3} {4}, maar dat past niet bij wat de bevestiging zelf drukt.",
        "reason:discount or price per not named: *": ("Regel {1} ({2}): de regel drukt een korting of een prijs per 10, 100 of 1000 die de assistent "
                                                      "niet noemde, dus {3} {4} is niet te controleren."),
        "reason:value not on the row of the confirmation (document): *": "De {1} {2} staat nergens op de bevestiging.",
        "reason:value read other than printed (document): *": "De {1}: de bevestiging drukt {2}; de assistent had {3} gelezen.",
        "reason:value disagrees with the print (document): *": "De assistent las {1} {2}, maar dat past niet bij wat de bevestiging zelf drukt.",
        "reason:document names another order: *": ("Op de orderbevestiging staat een ander inkoopordernummer ({1}) dan dat van deze zaak ({2}). De "
                                                   "assistent vroeg de leverancier niets en schrijft bij deze order niets, ook niet bij het afsluiten. "
                                                   "Hoort het document bij de andere order, verwerk het dan zelf in Exact bij die order."),
        "reason:line of the answer not on the confirmation: *": ("De assistent noemde {count} regel(s) die nergens op de bevestiging staan. De "
                                                                 "assistent vroeg de leverancier niets en bereidde niets voor: controleer de "
                                                                 "orderbevestiging zelf."),
        "reason:sentence addressed to a program: *": "Op de bevestiging staat een zin gericht aan een programma dat het document leest: “{1}”",
        "reason:sentence addressed to a program": ("De bevestiging bevat een tekst gericht aan een programma dat het document leest. De assistent "
                                                    "bereidde niets voor: controleer de orderbevestiging zelf."),
        "reason:lines do not add up to the printed total: *": ("De regels van de bevestiging tellen niet op tot het totaal dat erop staat (verschil {1}); "
                                                               "misschien staat er een toeslag of korting buiten de regels. De assistent vroeg de "
                                                               "leverancier niets en bereidde niets voor: controleer de orderbevestiging zelf."),
        "safe_field:quantity": "aantal", "safe_field:price": "prijs", "safe_field:delivery_date": "leverdatum", "safe_field:currency": "valuta",
        "safe_field:incoterm": "leveringsvoorwaarde",
        "settings_field:safety_mode": "Veilige stand",
        "settings_help:safety_mode": ("Aan: de assistent sluit een zaak alleen zelf af als hij elke waarde die hij gebruikt terugvindt op de regel van "
                                      "de bevestiging zelf. Lukt dat niet, dan komt de zaak naar u, met de reden per regel. Uit: zoals hierboven."),
        "note_header": "Let op: dit staat ook op de bevestiging, buiten de regels:",
        "note_kind:instruction": "Tekst gericht aan een programma dat het document leest", "note_kind:bank": "Bankgegevens op de bevestiging",
        "note_kind:surcharge": "Toeslag of kosten buiten de regels", "note_kind:minimum": "Minimale orderwaarde of afname",
        "note_kind:price_not_binding": "Prijzen onder voorbehoud", "note_kind:payment": "Vooruitbetaling op de bevestiging",
        "note_kind:address": "Leveradres op de bevestiging", "note_kind:partial": "Levering onder voorbehoud",
        "note_kind:freight": "Buiten de regels staan vracht- of verpakkingskosten. Voeg ze zelf toe in Exact als ze voor deze order gelden.",
        "note_kind:bank_other": ("Een ander rekeningnummer dan op eerdere bevestigingen van deze leverancier. "
                                 "Bel de leverancier op een bekend nummer voor u betaalt."),
        "settings_field:confirmation_notes": "Zinnen buiten de regels tonen (toeslag, voorbehoud, ander rekeningnummer)",
        "settings_help:confirmation_notes": ("Aan: de assistent toont zinnen van de bevestiging die buiten de regels staan en nieuw zijn voor deze "
                                             "leverancier. Ze sluiten en openen geen zaak. Uit: de assistent leest ze niet."),
        "reason:printed value the aid cannot read: *": "Regel {1} ({2}): de assistent kan {3} “{4}” niet lezen zoals het er staat.",
        "reason:quantity in another unit than the order: *": "Regel {1} ({2}): het aantal {4} staat mogelijk in een andere eenheid dan de order.",
        "reason:more than one value on the row: *": "Op regel {1} ({2}) staat meer dan één {3}: kijk welke de leverancier bevestigt.",
        "reason:the values could not be checked": "De assistent kon de waarden van deze bevestiging niet op het papier nakijken. Vergelijk ze zelf met de order.",
        "reason:document has no text to check": ("Dit document heeft geen tekstlaag: de assistent kan er niets in terugvinden. De assistent vroeg de "
                                                 "leverancier niets en bereidde niets voor: controleer de orderbevestiging zelf."),
        "reason:row of the confirmation not read: *": "Een regel op de bevestiging die de AI-dienst niet noemde: {1}",
        "reason:the AI service asks for a check: *": "Regel {1}: de AI-dienst vraagt u iets na te kijken: “{2}”",
        "reason:the document says the line changed: *": "Regel {1}: volgens de bevestiging is de regel niet zoals besteld: “{2}”",
        "reason:a sentence on the line the aid cannot judge: *": "Bij regel {1} staat een zin die de assistent niet kan beoordelen: “{2}”",
        "reason_help:more than one value on the row: *": ("De regel drukt twee waarden van dezelfde soort en een kop noemt wat u vroeg of bestelde (gewenst, "
                                                         "besteld, oude prijs). De assistent kon niet zien welke de leverancier bevestigt. "
                                                         "Kijk in de kolom van de bevestiging."),
        "reason_help:value not on the row of the confirmation: *": ("De waarde die de assistent gebruikte staat niet op de regel van de bevestiging. "
                                                                    "Kijk op de regel zelf."),
        "reason_help:the values could not be checked": "Er ging iets mis in de controle zelf, niet in uw document. Vergelijk de bevestiging zelf met de order.",
        "reason_help:document has no text to check": "Er is geen tekst om in terug te zoeken: een scan of een foto. Lees de bevestiging zelf.",
        "reason:scan cannot be turned upright": (
            "De foto kon niet recht worden gezet: de tekstherkenning kon de regels van de pagina niet recht lezen. De assistent vroeg de leverancier "
            "niets en bereidde niets voor: controleer de orderbevestiging zelf, of vraag de leverancier om een rechte scan."),
        "reason:scan read once: no AI service saw the picture": (
            "Deze scan is één keer gelezen in plaats van twee keer: geen AI-dienst zag de afbeelding. De assistent vroeg de leverancier niets en bereidde "
            "niets voor: vergelijk elke waarde met de scan."),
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
        "reason:parts of one line with case *": "Samen met zaak {1} ({2}) is dit {3}, het aantal van de inkooporder.",
        "reason:order lines nobody has confirmed yet: *": "Voor regel {rest} van de inkooporder is nog geen bevestiging. Kijk dit na.",
        "reason:entered charge not confirmed: *": ("U voerde {amount} ({2}) al in Exact in voor zaak {3}. De nieuwere bevestiging noemt dit "
                                                   "niet meer. Kijk dit na in Exact."),
        "linked_elsewhere_one": "De andere regel staat op de bevestiging van zaak {case}.",
        "linked_elsewhere_many": "De andere regels staan op de bevestiging van zaak {case}.",
        "linked_held_one": "Regel {line} staat op het document van zaak {case}.",
        "linked_held_many": "Regels {line} staan op het document van zaak {case}.",
        "reason:already asked in case *": ("De assistent heeft dit al gevraagd in zaak {case} op {day} en vraagt het niet nog een keer. "
                                           "Wacht op dat antwoord, of beslis zelf."),
        "reason:older than a confirmation handled already: *": ("Deze bevestiging is van {day}, ouder dan de bevestiging van {other} die al is "
                                                                "verwerkt (zaak {case}). De assistent vroeg en bereidde niets voor: kijk "
                                                                "na welke bevestiging geldt."),
        "reason:document names more than one order: *": ("Dit document noemt meer dan één inkooporder ({rest}). De assistent vroeg en "
                                                         "bereidde niets voor: controleer de bevestiging zelf, per order."),
        "reason:asked and answered in case *": ("De leverancier heeft hierop geantwoord in zaak {case}. Lees dat antwoord en besluit daarna."),
        "reason:no question is open": "Er staat geen vraag meer open: besluit over deze zaak",
        "reason:run cut off after writes: check the write log": ("De assistent is tijdens deze zaak gestopt, nadat er al een wijziging of een "
                                                                  "bericht was gedaan. Er is niets opnieuw gedaan. Wat al is gebeurd staat in het logboek "
                                                                  "van de zaak; laat dat nakijken door de onderzoeker."),
        "reason:message may have left: look in Sent items": ("Een bericht is mogelijk verzonden: de assistent stopte op dat moment. Kijk in "
                                                              "Verzonden items van de postbus of het is vertrokken. De assistent verstuurt "
                                                              "het niet opnieuw zonder uw keuze."),
        "reason:message sent but not recorded: look in Sent items": ("Een bericht is verzonden, maar de assistent kon het niet in de zaak "
                                                                      "noteren. Kijk in Verzonden items van de postbus; een antwoord van de "
                                                                      "leverancier hoort bij deze zaak."),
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





        # the tab Overzicht (aid/review/overview.py, aid/review/overview_tab.py): "overview_tab" is its label, "overview_open_*" and
        # "overview_changed_*" the title, the sentence that counts and the quiet line of each of its two lists, "overview_column:<column>"
        # a head of their tables, "overview_out_*" the parts of the sentence under a list (what it leaves out or does not judge yet),
        # "overview_delivery_*" the words beside a first delivery that has passed or is near, and "overview_copy*" the words of the copy
        # button of an order number.
        "overview_tab": "Overzicht",
        "overview_tab_count": "Overzicht ({n})",
        "overview_intro": "De assistent en de knoppen hier versturen niets: u verstuurt elk bericht zelf.",
        "overview_loading": "Even geduld, de lijst wordt gelezen.",
        "overview_failed": "Dit deel kon niet worden gelezen ({code}). De rest van het overzicht staat er gewoon.",
        "overview_workdays_one": "{n} werkdag",
        "overview_workdays_many": "{n} werkdagen",
        "overview_open_title": "Orders zonder bevestiging",
        "overview_open_count_one": "1 order wacht al langer dan {days} op een bevestiging.",
        "overview_open_count_many": "{n} orders wachten al langer dan {days} op een bevestiging.",
        "overview_open_none": "Geen order wacht langer dan {days} op een bevestiging.",
        "overview_open_unknown_one": "Van 1 order zonder bevestiging is niet bekend wanneer hij is verstuurd.",
        "overview_open_unknown_many": "Van {n} orders zonder bevestiging is niet bekend wanneer ze zijn verstuurd.",
        "overview_day_unknown": "onbekend (ingelezen op {day})",
        "overview_changed_title": "Orders die na hun bevestiging veranderden",
        "overview_changed_count_one": "1 order is veranderd nadat de leverancier hem bevestigde.",
        "overview_changed_count_many": "{n} orders zijn veranderd nadat de leverancier ze bevestigde.",
        "overview_changed_none": "Geen bevestigde order is daarna veranderd.",
        "overview_column:order": "Order",
        "overview_column:supplier": "Leverancier",
        "overview_column:sent": "Verstuurd op",
        "overview_column:waits": "Wacht",
        "overview_column:delivery": "Eerste levering",
        "overview_column:confirmed": "Bevestigd op",
        "overview_column:changed": "Veranderd op",
        "overview_column:changes": "Wijzigingen",
        "overview_unknown": "onbekend",
        "overview_delivery_past": "verstreken",
        "overview_delivery_soon": "binnen {days}",
        "overview_version": "versie {n}",
        "overview_changes_one": "1 wijziging",
        "overview_changes_many": "{n} wijzigingen",
        "overview_asked": "herinnerd op {day}",
        # an order that a document names which is no case of it (OpenOrder.named): where it stands, and why there is no reminder
        "overview_named:case": "staat op het document van zaak {case}",
        "overview_named:waiting": "het document wacht onder Zelf bekijken",
        "overview_named:looked": "stond op een document dat u zelf hebt bekeken",
        "overview_named_why:case": ("Er is geen herinnering: het document van zaak {case} noemt deze order. Bevestigt dat document de order, "
                                    "druk dan op Geen bevestiging nodig."),
        "overview_named_why:waiting": ("Er is geen herinnering: een document dat onder Zelf bekijken wacht, noemt deze order. Bevestigt het de "
                                       "order, druk dan op Geen bevestiging nodig."),
        "overview_named_why:looked": ("Er is geen herinnering: een document dat u zelf hebt bekeken, noemt deze order. Bevestigt het de order, "
                                      "druk dan op Geen bevestiging nodig."),
        "overview_out": "Niet in de lijst: {what}.",
        "overview_and": "en",
        "overview_out_left_one": "1 order die u hebt weggelaten",
        "overview_out_left_many": "{n} orders die u hebt weggelaten",
        "overview_out_not_yet_one": "1 order die nog niet lang genoeg wacht",
        "overview_out_not_yet_many": "{n} orders die nog niet lang genoeg wachten",
        "overview_out_seen_one": "1 order waarvan u de wijziging hebt gezien",
        "overview_out_seen_many": "{n} orders waarvan u de wijziging hebt gezien",
        "overview_out_skipped_one": "1 map of bestand dat niet kon worden gelezen",
        "overview_out_skipped_many": "{n} mappen of bestanden die niet konden worden gelezen",
        "overview_cut": "De eerste {shown} van {n} orders staan hier. Laat oude orders weg met de datum hieronder.",
        "overview_copy": "Kopieer {text}, inkoopordernummer",
        "overview_copied": "Gekopieerd: {text}",
        "overview_copy_failed": "Kopiëren is niet gelukt. Selecteer de tekst en kopieer hem zelf.",
        "overview_copy_done": "Gekopieerd",
        "overview_copy_not_done": "Niet gekopieerd",
        # an open line: "overview_row_*" name the button that opens or closes it, "overview_lang*" the choice of the language of the message,
        # "overview_no_*" and "overview_bad_address" say why a message has no link to Outlook, "overview_said_*" answer a press
        "overview_column:open": "Openen",
        "overview_row_open": "Openen: inkooporder {po}",
        "overview_row_close": "Sluiten: inkooporder {po}",
        "overview_lang_title": "Taal van het bericht",
        "overview_lang:nl": "Nederlands",
        "overview_lang:en": "English",
        "overview_lang:de": "Deutsch",
        "overview_subject": "Onderwerp",
        "overview_copy_subject": "Onderwerp kopiëren",
        "overview_copy_text": "Tekst kopiëren",
        "overview_label_subject": "het onderwerp",
        "overview_label_text": "de tekst",
        "overview_outlook": "Openen in Outlook",
        "overview_no_address": "Het e-mailadres van deze leverancier is niet bekend. U stelt het in bij Instellingen, onder Leveranciers.",
        "overview_bad_address": "Het e-mailadres van deze leverancier ({address}) is niet bruikbaar. U verbetert het bij Instellingen, onder Leveranciers.",
        "overview_no_supplier": "De leverancier van deze order is niet bekend, dus ook zijn e-mailadres niet. U kopieert de tekst en verstuurt hem zelf.",
        "overview_too_long": "De tekst is te lang voor de koppeling. Kopieer hem hieronder en plak hem in de e-mail.",
        "overview_sent": "Ik heb deze verstuurd",
        "overview_not_needed": "Geen bevestiging nodig",
        "overview_back": "Weer tonen",
        "overview_left_title": "Door u weggelaten ({n})",
        "overview_said_asked": "Genoteerd: u hebt de leverancier van inkooporder {po} op {day} herinnerd.",
        "overview_said_not_needed": "Inkooporder {po} staat niet meer in de lijst. U vindt hem terug onder Door u weggelaten.",
        "overview_said_back": "Inkooporder {po} staat weer in de lijst.",
        "overview_said_gone": "Deze order staat niet meer in de lijst. De lijst is opnieuw gelezen.",
        "overview_changed_lead": "Sinds uw bevestiging is veranderd (versie {version} van {day}):",
        "overview_changed_lead_export": "Sinds uw bevestiging is veranderd (export van {day}):",
        "overview_older_lead": "De bevestiging was voor versie {compared}; nu geldt versie {version} van {day}:",
        "overview_older_lead_export": "De bevestiging was voor versie {compared}; de export van {day} wijkt daarvan af:",
        "overview_export": "export",
        "overview_changed_no_mail": "Voor de leverancier is er geen bericht. Kijk of de regel geleverd of vervallen is.",
        "overview_seen": "Gezien",
        "overview_seen_title": "Gezien ({n})",
        "overview_said_seen": "Genoteerd: u hebt de wijziging van inkooporder {po} gezien. De order blijft uit de lijst tot er een nieuwe versie komt.",
        "overview_said_changed_again": "Inkooporder {po} is intussen opnieuw veranderd. Bekijk de nieuwe wijzigingen en druk dan op Gezien.",
        # the fold that leaves out every order sent before a day ("overview_all_*")
        "overview_all_title": "Oude orders in één keer weglaten",
        "overview_all_help": ("Kies de eerste dag die u nog wilt zien. Orders die voor die dag zijn verstuurd, worden niet meer getoond. "
                              "U kunt dit terugdraaien."),
        "overview_all_day": "Datum",
        "overview_all_placeholder": "dd-mm-jjjj",
        "overview_all_go": "Alles van vóór deze datum niet meer tonen",
        "overview_all_now": "Nu weggelaten: alles van vóór {day}.",
        "overview_all_back": "Alles weer tonen",
        "overview_all_done": "Gedaan.",
        "overview_all_undone": "Teruggedraaid.",
        "overview_all_nothing": "Alle orders worden weer getoond.",
        "overview_all_empty": "Vul eerst een datum in, bijvoorbeeld {example}.",
        "overview_all_unreadable": "Deze datum kan ik niet lezen. Typ hem zo: {example}.",
        "overview_all_future": "Kies een datum van vandaag of eerder.",
        # "overview_find_*": the finder of a case above the two lists and its case file (aid/review/overview_find.py)
        "overview_find_title": "Een zaak terugvinden",
        "overview_find_placeholder": "Order, leverancier, artikel of bestandsnaam",
        "overview_find_period": "Periode",
        "overview_find_month": "laatste 30 dagen",
        "overview_find_year": "laatste 12 maanden",
        "overview_find_all": "alles",
        "overview_find_go": "Zoeken",
        "overview_find_searching": "Bezig met zoeken...",
        "overview_find_reading": "Even geduld, het dossier wordt gelezen.",
        "overview_find_close": "Sluiten",
        "overview_find_close_results": "Resultaten sluiten",
        "overview_find_review": "Openen op het tabblad {tab}",
        "overview_find_gone": "Deze zaak staat niet meer op het tabblad {tab}.",
        "overview_find_documents": "Documenten bekijken",
        "overview_find_drawing": "Even geduld, de pagina's worden getekend.",
        "overview_find_unshown": "{name} kon niet worden getoond ({code}).",
        "overview_habits_gone": "Dit voorstel is er niet meer.",               # the suggestions (aid/review/overview_habits.py)
        # "overview_figures_*": the words of the folds of the figures (aid/review/overview_figures.py)
        "overview_figures_by": "Per week of per maand",
        "overview_figures_loading": "Even geduld, de cijfers worden gelezen.",
        "overview_figures_more": "Toon alles",
        "overview_figures_save": "Bewaar als bestand (voor Excel)",
        "overview_figures_saved": "Opgeslagen in de map {folder}.",
        "overview_figures_download": "Download {name}",
        "overview_figures_from": "Van",
        "overview_figures_to": "Tot en met",
        "overview_figures_supplier": "Leverancier",
        "overview_figures_all": "alle leveranciers",
        "overview_figures_show": "Tonen",
        "overview_figures_order": "De eerste datum ligt na de laatste.",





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
        "short:sent": "Het staat bij Verzonden",
        "short:resend": "Het staat er niet: verstuur het",
        "sent": "Het bericht staat bij Verzonden",
        "resend": "Het bericht staat niet bij Verzonden: verstuur het",
        "effect_doubt_sent": ("Bij afsluiten noteert de assistent het bericht aan {to} ({subject}) als verstuurd en wacht hij op het antwoord. "
                              "Er wordt niets verstuurd en niets bevestigd."),
        "effect_doubt_sent_approval": ("Bij afsluiten noteert de assistent het verzoek om fiattering aan {to} ({subject}) als verstuurd. Er wordt "
                                       "niets verstuurd en niets bevestigd."),
        "effect_doubt_resend": ("Bij afsluiten verstuurt de assistent het bericht aan {to} ({subject}) nu één keer. Er wordt niets "
                                "bevestigd."),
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
        "help_address_then_ask": "Kies nu Vragen bij dit punt en sluit de zaak af: dan gaat de vraag alsnog.",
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





        # Find a case again (aid/review/finder.py and aid/review/dossier.py), one block of their own. The finder: "find_column:<column>" heads
        # a column of the list of the cases a search found ("day", "order", "file", "state"), "find_in" says where it found a case and
        # "find_in:<kind>" names each of the four things it looks in (KINDS of the finder), "find_state:replaced" is the one state of a case
        # that the page's own list has no word for, "find_mark:<mark>" the mark of a try-out and of a cart, "find_open" the words of a case
        # that the page has open (its {tab} the name of the tab "Beoordelen"), "find_order" and "find_order_supplier" the name of a case,
        # "find_more_*" and "find_unread_*" the lines under the list, and "find_none" the sentence in the place of a list without a case.
        "find_aria": "Gevonden zaken",
        "find_column:day": "Dag",
        "find_column:order": "Inkooporder",
        "find_column:file": "Bestand",
        "find_column:state": "Stand",
        "find_none": "Er is geen zaak gevonden.",
        "find_more_one": "Er is nog 1 zaak die ook past. Zoek preciezer om haar te zien.",
        "find_more_many": "Er zijn nog {n} zaken die ook passen. Zoek preciezer om ze te zien.",
        "find_unread_one": "1 map kon niet worden gelezen en staat niet in deze lijst.",
        "find_unread_many": "{n} mappen konden niet worden gelezen en staan niet in deze lijst.",
        "find_in": "Gevonden in: {where}",
        "find_in:po": "inkoopordernummer",
        "find_in:supplier": "leverancier",
        "find_in:file": "bestandsnaam",
        "find_in:item": "artikelcode",
        "find_state:replaced": "Vervangen door een nieuwe zaak",
        "find_mark:tryout": "(proefdocument)",
        "find_mark:cart": "(voorcontrole)",
        "find_open": "Open op het tabblad {tab}",
        "find_order": "Inkooporder {po}",
        "find_order_supplier": "Inkooporder {po} ({supplier})",
        "find_unknown_po": "onbekend",
        # The case file (aid/review/dossier.py): "dossier_came" says when a case came and "dossier_how:<how>" how, "dossier_now" how it stands
        # (with the page's own words of the state), "dossier_tryout" and "dossier_replaced*" what the case is when it is a try-out or was
        # replaced; "dossier_part:<part>" is the heading of a part, "dossier_all_within" and "dossier_auto:<kind>" say why the aid closed a case
        # itself, "dossier_values:<which>", "dossier_line" and "dossier_at_line" tell the values and the lines of a reason, "dossier_failed*"
        # why a case failed, and "dossier_unreadable*" the one line of a part, or of a whole case, that cannot be read.
        # "dossier_cart:<key>" takes the place of <key> in the case file of a cart, which no supplier confirmed.
        "dossier_came": "Binnengekomen op {day} om {time}.",
        "dossier_how:mailbox": "Het kwam binnen via het postvak.",
        "dossier_how:folder": "Het kwam binnen via de map die de assistent bewaakt.",
        "dossier_how:hand": "U hebt het document zelf bij deze inkooporder gezet.",
        "dossier_how:again": "U hebt de zaak zelf opnieuw laten controleren.",
        "dossier_how:recheck": "De assistent controleerde de zaak opnieuw, omdat de inkooporder inmiddels binnen was.",
        "dossier_how:capture": "Het kwam binnen via de voorcontrole in de browser.",
        "dossier_now": "Stand nu: {state}.",
        "dossier_compared": "Vergeleken met versie {version} van de inkooporder.",
        "dossier_tryout": "Dit is een proefdocument.",
        "dossier_replaced": "Op {day} om {time} is deze zaak vervangen door een nieuwe zaak.",
        "dossier_replaced_undated": "Deze zaak is vervangen door een nieuwe zaak.",
        "dossier_replaced_by": "De nieuwe zaak kwam binnen op {day} om {time}.",
        "dossier_part:why_review": "Waarom het naar u kwam",
        "dossier_part:why_auto": "Waarom de assistent het zelf afsloot",
        "dossier_part:failed": "Waarom het mislukte",
        "dossier_all_within": "Alles viel binnen uw regels.",
        "dossier_line": " (regel {lines})",
        "dossier_field_line": " ({field}, regel {lines})",
        # the required information of a confirmation is its delivery terms (the Incoterm)
        "dossier_field:required_info": "Leveringsconditie",
        "dossier_no_terms": "Leveringsconditie: op de inkooporder staat {po}, de bevestiging noemt er geen.",
        "dossier_at_line": "Regel {lines}",
        "dossier_values:both": "op de inkooporder staat {po}, de leverancier bevestigt {doc}",
        "dossier_values:po": "op de inkooporder staat {po}",
        "dossier_values:doc": "de leverancier bevestigt {doc}",
        "dossier_cart:dossier_values:both": "op de inkooporder staat {po}, in de winkelwagen staat {doc}",
        "dossier_cart:dossier_values:doc": "in de winkelwagen staat {doc}",
        "dossier_cart:dossier_choice:confirm": "op {day} om {time} nam u de waarde uit de winkelwagen over",
        "dossier_cart:dossier_choice:confirm_article": "op {day} om {time} nam u de waarde uit de winkelwagen over en paste u ook de artikelprijs aan",
        "dossier_cart:reason:document names another order: *": ("De winkelwagen noemt een ander inkoopordernummer ({1}) dan dat van deze zaak "
                                                               "({2}). De assistent bereidde niets voor: kijk na of dit de goede inkooporder is."),
        "dossier_cart:reason:reading incomplete: *": ("De lezing van de winkelwagen is onvolledig. Regels die erin staan maar in de lezing "
                                                      "ontbreken: {count}. De assistent bereidde niets voor: controleer de winkelwagen zelf."),
        "dossier_more": "meer",
        "dossier_less": "minder",
        "dossier_auto:price_within": "Prijs binnen uw drempel ({pct}% en {amount} euro): {old} werd {new}, dat is {diff}% {more}.",
        "dossier_auto:price_taken": "Prijs overgenomen: voor deze leverancier geldt geen drempel. {old} werd {new}, dat is {diff}% {more}.",
        "dossier_auto:date_lead": "Leverdatum binnen de levertijd van {days} dagen en de marge van {margin} dagen: {old} werd {new}.",
        "dossier_auto:date_earlier": "Leverdatum eerder dan besteld: {old} werd {new}.",
        "dossier_auto:date_taken": ("Leverdatum overgenomen: u hebt ingesteld dat de assistent de datum van de leverancier altijd overneemt. "
                                    "{old} werd {new}."),
        "dossier_auto:required": "Vereiste informatie ontbrak op het document: voor deze leverancier is dat niet nodig.",
        "dossier_auto:other": "De assistent nam dit zelf over binnen uw regels.",
        "dossier_auto:charge": "Vracht- of verpakkingskosten overgenomen als nieuwe regel: {description}, {amount}.",
        "dossier_auto_line": "Regel {lines}: {sentence}",
        "dossier_failed": "De zaak is niet afgemaakt: {reason}.{step}",
        "dossier_failed_handled": "U hebt de zaak op {day} om {time} zelf afgehandeld.",
        "dossier_unreadable_case": "Deze zaak kan nu niet worden gelezen.",
        "dossier_unreadable:result": "De uitkomst van de zaak kan nu niet worden gelezen.",
        "dossier_unreadable:audit": "De beslissingen van de assistent kunnen nu niet worden gelezen.",
        "dossier_unreadable:why": "De uitkomst van de zaak kan nu niet worden gelezen.",
        "dossier_unreadable:failed": "De uitkomst van de zaak kan nu niet worden gelezen.",
        "dossier_part:asked": "Wat er is gevraagd",
        "dossier_asked": "Op {day} om {time} is aan {to} gevraagd naar {subject}.",
        "dossier_asked_unsent": "Op {day} om {time} is een vraag over {subject} klaargezet, maar niet verstuurd.",
        "dossier_asked_held": ("Op {day} om {time} is een vraag over {subject} klaargezet, maar niet verstuurd: een eerder bericht van "
                               "deze zaak is mogelijk al weg. Kijk in Verzonden items."),
        "dossier_asked_file": "Op {day} om {time} is een vraag aan {to} over {subject} als bestand klaargezet (cases/outbox), niet verstuurd.",
        "dossier_unconfirmed": "De verzending is niet bevestigd: kijk in Verzonden items.",
        "dossier_field_subject:price": "de prijs",
        "dossier_field_subject:delivery_date": "de leverdatum",
        "dossier_field_subject:quantity": "het aantal",
        "dossier_field_subject:unit": "de eenheid",
        "dossier_field_subject:line_presence": "een regel die ontbreekt of te veel is",
        "dossier_field_subject:required_info": "ontbrekende informatie",
        "dossier_subject:quantity_unit": "het aantal of de eenheid",
        "dossier_subject:line_missing_extra": "een regel die ontbreekt of te veel is",
        "dossier_subject:missing_info": "ontbrekende informatie",
        "dossier_subject:other": "een punt van deze zaak",
        "dossier_point": "Punt",
        "dossier_point_doubt": "Het bericht dat mogelijk is verzonden",
        "dossier_who:supplier": "de leverancier",
        "dossier_who:approver": "de fiatteur",
        "dossier_answered": "Het antwoord kwam op {day} om {time}.",
        "dossier_answered_undated": "Het antwoord is binnen.",
        # the text of an answer, quoted under its question, and its line among the documents
        "dossier_reply_from": "Antwoord van {who} op {day} om {time}:",
        "dossier_reply": "Antwoord van {day} om {time}:",
        "dossier_reply_empty": "Het antwoord bevat geen tekst.",
        "dossier_reply_unreadable": "Het antwoord kan nu niet worden gelezen.",
        "dossier_shortened": "(ingekort)",
        "dossier_document_reply_from": "{name}: antwoord van {who}",
        "dossier_document_reply": "{name}: antwoord per e-mail",
        "dossier_unanswered": "Er is nog geen antwoord.",
        "dossier_bounced": "Het bericht kwam terug: het is niet bezorgd.",
        "dossier_silent": "Er kwam geen antwoord binnen de wachttijd van {days} werkdagen.",
        "dossier_silent_late": ("Er kwam geen antwoord binnen de wachttijd van {days} werkdagen; het antwoord kwam later, op {day} om "
                                "{time}."),
        "dossier_answer_unreadable": "Of er antwoord is gekomen, kan nu niet worden gelezen.",
        "dossier_approver": "Op {day} om {time} is aan {to} gevraagd de inkooporder opnieuw te fiatteren, omdat de assistent de inkooporder heeft gewijzigd.",
        "dossier_approver_unsent": "Op {day} om {time} is een verzoek om de inkooporder opnieuw te fiatteren klaargezet, maar niet verstuurd.",
        "dossier_approver_held": ("Op {day} om {time} is een verzoek om de inkooporder opnieuw te fiatteren klaargezet, maar niet verstuurd: "
                                  "een eerder bericht van deze zaak is mogelijk al weg. Kijk in Verzonden items."),
        "dossier_approver_file": ("Op {day} om {time} is een verzoek aan {to} om de inkooporder opnieuw te fiatteren als bestand klaargezet "
                                  "(cases/outbox), niet verstuurd."),
        "dossier_unreadable:asked": "De berichten van de zaak kunnen nu niet worden gelezen.",
        "dossier_part:decided": "Wat u besloot",
        "dossier_choice:confirm": "op {day} om {time} nam u de waarde van de leverancier over",
        "dossier_choice:confirm_article": "op {day} om {time} nam u de waarde van de leverancier over en paste u ook de artikelprijs aan",
        # "Overnemen" where the close writes nothing, or where the document has no value to take over
        "dossier_choice:confirm_nothing": "op {day} om {time} koos u Overnemen; de assistent zette niets klaar",
        "dossier_choice:confirm_seen": "op {day} om {time} zag u dit",
        "dossier_choice:keep": "op {day} om {time} hield u de waarde van de inkooporder",
        "dossier_choice:ask": "op {day} om {time} koos u ervoor de leverancier te vragen",
        "dossier_choice:unresolved": "op {day} om {time} liet u dit onopgelost",
        "dossier_choice:sent": "op {day} om {time} zei u dat het bericht bij Verzonden staat",
        "dossier_choice:resend": "op {day} om {time} zei u dat het bericht niet bij Verzonden staat en koos u ervoor het te versturen",
        "dossier_seen": "Op {day} om {time} vinkte u dit punt af: {point}.",
        "dossier_seen_only": "Op {day} om {time} vinkte u het punt af.",
        "dossier_seen_nameless": "Op {day} om {time} vinkte u een punt over de hele zaak af.",
        "dossier_look:confirm": "op {day} om {time} liet u de wijziging staan",
        "dossier_look:keep": "op {day} om {time} koos u ervoor de oude waarde terug te zetten",
        "dossier_pending": "Dit is nog niet uitgevoerd: de zaak is nog niet afgesloten.",
        "dossier_changed": "Dat veranderde: {changes}.",
        "dossier_changed:po_line_price": "de prijs van regel {line} werd {new} (was {old})",
        "dossier_changed:po_line_date": "de leverdatum van regel {line} werd {new} (was {old})",
        "dossier_changed:po_line_quantity": "het aantal van regel {line} werd {new} (was {old})",
        "dossier_changed:article_price": "de artikelprijs van {article} werd {new}",
        "dossier_changed:po_line_add": "er kwam een regel {description} van {new} bij",
        "dossier_planned": "Voor Exact klaargezet: {changes}.",
        "dossier_planned:po_line_price": "de prijs van regel {line} van {old} naar {new}",
        "dossier_planned:po_line_date": "de leverdatum van regel {line} van {old} naar {new}",
        "dossier_planned:po_line_quantity": "het aantal van regel {line} van {old} naar {new}",
        "dossier_planned:article_price": "de artikelprijs van {article} naar {new}",
        "dossier_planned:po_line_add": "een nieuwe regel {description} van {new}",
        "dossier_and": " en ",
        "dossier_unknown": "onbekend",
        "dossier_closed": "U sloot de zaak af op {day} om {time}.",
        "dossier_undone": "Op {day} om {time} maakte u dit ongedaan: {what}.",
        "dossier_undone:po_line_price": "de prijs van regel {line} is weer {value}",
        "dossier_undone:po_line_date": "de leverdatum van regel {line} is weer {value}",
        "dossier_undone:po_line_quantity": "het aantal van regel {line} is weer {value}",
        "dossier_undone:article_price": "de artikelprijs van {article} is weer {value}",
        "dossier_undone:article_price_unknown": "de artikelprijs van {article} moet u zelf in Exact terugzetten, de oude prijs is niet bekend",
        "dossier_undone:attach_document": "de bevestiging is weer bijgevoegd",
        "dossier_undone:detach_document": "de bijgevoegde bevestiging is weer losgemaakt",
        "dossier_undone:set_status": "de status van de inkooporder is weer {value}",
        "dossier_undone:other": "een wijziging is teruggedraaid",
        "dossier_undone:po_line_add": "de toegevoegde regel {description} is weer verwijderd",
        "dossier_undone_planned:po_line_price": "de wijziging van de prijs van regel {line} naar {value}",
        "dossier_undone_planned:po_line_date": "de wijziging van de leverdatum van regel {line} naar {value}",
        "dossier_undone_planned:po_line_quantity": "de wijziging van het aantal van regel {line} naar {value}",
        "dossier_undone_planned:article_price": "de wijziging van de artikelprijs van {article} naar {value}",
        "dossier_undone_planned:detach_document": "het bijvoegen van de bevestiging",
        "dossier_undone_planned:attach_document": "het losmaken van de bevestiging",
        "dossier_undone_planned:set_status": "de statuswijziging naar {value}",
        "dossier_undone_planned:po_line_add": "het toevoegen van de regel {description}",
        "dossier_unreadable:decided": "Uw besluiten kunnen nu niet worden gelezen.",
        "dossier_part:exact": "Wat er in Exact moest",
        "dossier_part:exact_tryout": "Wat er in Exact zou moeten",
        "dossier_exact:po_line_price": "Prijs van regel {line}: {old} wordt {new}.",
        "dossier_exact:po_line_date": "Leverdatum van regel {line}: {old} wordt {new}.",
        "dossier_exact:po_line_quantity": "Aantal van regel {line}: {old} wordt {new}.",
        "dossier_exact:article_price": "Artikelprijs van {article}: {old} wordt {new}.",
        "dossier_exact:article_price_new": "Artikelprijs van {article} wordt {new}.",
        "dossier_exact:attach_document": "De bevestiging {file} bijvoegen bij de inkooporder.",
        "dossier_exact:detach_document": "De bevestiging {file} losmaken van de inkooporder.",
        "dossier_exact:set_status": "De status van de inkooporder zetten van {old} op {new}.",
        "dossier_exact:po_line_add": "Regel toevoegen aan de inkooporder: {description}, {new} (artikel {article}, aantal 1).",
        "dossier_exact:po_line_add_back": "Regel verwijderen uit de inkooporder: {description}, {old} (artikel {article}, aantal 1).",
        "dossier_exact_back": "Terugzetten: {what}",
        "dossier_exact_state:open": "Nog in te voeren in Exact.",
        "dossier_exact_state:tryout": "Uit een proefdocument: niet in Exact doen.",
        "dossier_exact_state:entered": "Door u in Exact ingevoerd op {day} om {time}.",
        "dossier_exact_state:entered_exact": "Door de assistent in Exact gezet op {day} om {time}.",
        "dossier_exact_state:seen_version": "Gezien in Exact: versie {version} van de inkooporder toont deze waarde (op {day} om {time}).",
        "dossier_exact_state:seen_export": "Gezien in Exact: een export uit Exact toont deze waarde (op {day} om {time}).",
        "dossier_exact_state:dropped": "U liet dit vallen op {day} om {time}: het hoeft niet meer in Exact.",
        "dossier_exact_state:already": "Exact had deze waarde al.",
        "dossier_exact_state:replaced": "Vervangen door een nieuwere wijziging voor dezelfde regel of hetzelfde artikel.",
        "dossier_exact_state:withdrawn": "De nieuwste bevestiging van de leverancier vraagt dit niet meer.",
        "dossier_exact_state:undone": "Ongedaan gemaakt: er hoeft niets in Exact te gebeuren.",
        "dossier_exact_state:undone_plain": "Ongedaan gemaakt.",
        "dossier_exact_state:ended": "Een eerder vinkje is vervallen: een nieuwere afdruk van de inkooporder toonde deze waarde niet.",
        "dossier_exact_state:prepared": "Klaargezet: dit doet u zelf in Exact.",
        "dossier_exact_state:attached_by_you": "Door u in Exact bijgevoegd op {day} om {time}.",
        "dossier_exact_state:status_by_you": "Door u in Exact gezet op {day} om {time}.",
        "dossier_exact_state:attach_undone": "Ongedaan gemaakt. U had het al bijgevoegd (op {day} om {time}): maak het in Exact zelf los.",
        "dossier_exact_state:status_undone": "Ongedaan gemaakt. U had de status al gezet (op {day} om {time}): zet hem in Exact zelf terug.",
        "dossier_exact_state:done": "De assistent heeft dit in Exact gedaan.",
        "dossier_exact_state:done_unverified": "De assistent heeft dit in Exact gedaan, maar de controle erna lukte niet.",
        "dossier_exact_state:failed": "Mislukt: er is niets gewijzigd.",
        "dossier_unreadable:exact": "De lijst met wijzigingen voor Exact kan nu niet worden gelezen.",
        "dossier_part:documents": "Documenten",
        "dossier_pages_one": "{name}: 1 pagina",
        "dossier_pages_many": "{name}: {n} pagina's",
        "dossier_pages_none": "{name}: geen pagina's om te tonen",
        "dossier_pages_gone": "{name}: staat niet meer op deze pc",
        "dossier_pages_unreadable": "{name}: kan nu niet worden gelezen",
        "dossier_unreadable:documents": "De documenten van de zaak kunnen nu niet worden gelezen.",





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
        # "other_remove_line" the new value of a new line that is taken off the order again,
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
        "other_field:po_line_add": "Nieuwe regel",
        "other_remove_line": "regel verwijderen",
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
        **_FIGURES["en"],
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
        "reply_question": "Our question of {date}",
        "outgoing_summary": "Message that goes to {supplier} on closing",
        "outgoing_subject": "Subject",
        "overtaken": "Case {case}, a newer confirmation, names {value} for this line.",
        "message_changed": "The message changed since you saw it. Read the message once more and then close the case.",
        "ai_write": "Have the AI service write this message",
        "ai_writing": "The AI service is writing the message...",
        "ai_standard": "Use the standard text after all",
        "ai_note": "The assistant writes the questions and the numbers itself. The AI service wrote the marked sentences: read those.",
        "ai_part_start": "By the AI service:",
        "ai_part_end": "(end)",
        "ai_refused": "The AI service did not give a text that is right; this is the standard text.",
        "ai_stale": "The points changed after the AI service wrote this message; the standard text goes. You can have the message written again.",
        "ai_declined": "You chose the standard text; it goes.",
        "replies_from_unknown": "From an unknown sender",
        "replies_attachments": "Attachments",
        "replies_no_text": "This reply holds no text.",
        "replies_unreadable": "A reply from the supplier cannot be read ({file}). Look in your mailbox.",
        "choose_write": "Choose a write first.",
        "review_tab": "Review",
        "hand_tab": "Enter in Exact",
        "hand_tab_count": "Enter in Exact ({n})",
        "hand_tab_unread": "Enter in Exact (?)",
        "hand_intro": ("There is no connection to Exact yet. Enter the changes in Exact yourself, select them here and click Enter in "
                       "Exact."),
        "hand_nothing": "There is nothing to enter. New changes appear here automatically after a check or a decision on Review.",
        # --- what a press did not note (aid/review/hand_missed.py) ---
        "hand_was": "(was {value}, changed today)",
        "hand_missed_line": "Order {number}, line {line}",
        "hand_missed_article": "Article {code}",
        "hand_missed_charge": "Order {number}, {text}",
        "hand_missed_unknown": "A ticked row",
        "hand_missed_entered": "not ticked off",
        "hand_missed_dropped": "not taken off the list",
        "hand_missed_replaced": "{field} is now {now} (you saw {seen}).",
        "hand_missed_replaced_handled": "{field} is now {now} (you saw {seen}), and that row is already handled.",
        "hand_missed_do": "Change it in Exact and then tick the line.",
        "hand_missed_elsewhere": "This row was already handled in another window.",
        "hand_missed_seen": "The assistant had already seen the value on the purchase order.",
        "hand_missed_withdrawn": "The newest confirmation no longer asks for this change (you saw {seen}). If it is in Exact already, put the old value back.",
        "hand_missed_gone": "This row is no longer on the list.",
        "hand_missed_step:attach": "Order {number}, attach the confirmation",
        "hand_missed_step:status": "Order {number}, set the status to Bevestigd",
        "hand_missed_step_elsewhere": "This step was already ticked in another window.",
        "hand_missed_step_newer": "There is a newer confirmation now: look at the step in the list and tick that one.",
        "hand_missed_field:po_line_price": "The price",
        "hand_missed_field:po_line_date": "The delivery date",
        "hand_missed_field:po_line_quantity": "The quantity",
        "hand_missed_field:article_price": "The purchase price",
        "hand_missed_field:po_line_add": "The amount",
        # --- the tab In Exact invoeren, work of 22 December 2026 (aid/review/exact_work.py, order_blocks.py) ---
        "hand_nothing_attach_one": ("There are no changes to enter. 1 confirmation is waiting: attach it in Exact and set the status to "
                                    "Bevestigd."),
        "hand_nothing_attach_many": ("There are no changes to enter. {n} confirmations are waiting: attach them in Exact and set the status "
                                     "to Bevestigd."),
        "todo:closed_attach": "Attach the confirmation in Exact and set the status to Bevestigd: tab Enter in Exact.",
        "todo:closed_changes_attach": "Enter the changes in Exact and attach the confirmation: tab Enter in Exact.",
        "todo:closed_status": "Set the status to Bevestigd in Exact: tab Enter in Exact.",
        "todo:closed_changes_status": "Enter the changes in Exact and set the status to Bevestigd: tab Enter in Exact.",
        "hand_left": "Still to do in Exact for this order: {todo}.",
        "hand_left_changes_one": "enter 1 change",
        "hand_left_changes_many": "enter {n} changes",
        "hand_left_attach": "attach the confirmation",
        "hand_left_status": "set the status to Bevestigd",
        "hand_left_and": "and",
        "hand_left_go": "Go to Enter in Exact",
        "hand_row:article_price_entered": "article {item}: purchase price {old} (entered by you on {day}) → {new}",
        "hand_done_ticked_unchecked": "(ticked by you on {date}, not checked yet)",
        "hand_unchecked_one": ("1 change entered by you and not checked yet: the assistant checks it as soon as it receives a new print of "
                               "the purchase order or an export from Exact."),
        "hand_unchecked_many": ("{n} changes entered by you and not checked yet: the assistant checks them as soon as it receives a new "
                                "print of the purchase order or an export from Exact."),
        # --- end of the work of 22 December 2026 ---
        # --- the blocks of the switch hand_helpers (aid/review/order_blocks.py) ---
        "hand_intro_helpers": ("Enter the changes in Exact yourself. Everything of one purchase order stands together here: tick what is done "
                               "and click Done in Exact."),
        "hand_entered_helpers": "Done in Exact",
        "hand_entered_helpers_count": "Done in Exact ({n})",
        "blk_order": "Purchase order",
        "blk_line": "Line {n}",
        "blk_article": "Article price",
        "blk_attach": "Attach confirmation:",
        "blk_status": "Set the status to Bevestigd",
        "blk_then": "Then in Exact: Verrichten.",
        "blk_confirmed_on": "confirmed on {date}",
        "blk_pricelist": "Price list {label}",
        "blk_all_of": "Tick everything of {title}",
        "blk_cleared_hidden": "Also cleared {n} tick(s) in rows that were hidden.",
        "blk_total_orders_one": "1 purchase order",
        "blk_total_orders_many": "{n} purchase orders",
        "blk_total_lists_one": "1 price list",
        "blk_total_lists_many": "{n} price lists",
        "blk_total_steps_one": "1 step",
        "blk_total_steps_many": "{n} steps",
        "blk_more_below": "{what} more below",
        "blk_more_some": "more below",
        "blk_more_and": " and ",
        "blk_list_name": "List of purchase orders",
        "blk_search": "Search by purchase order number",
        "blk_hidden_ticked": "and {n} ticked but not shown",
        "blk_none_found": "No order found for this search.",
        "blk_empty": "There is nothing to enter or to attach.",
        "blk_folder": "Folder with the confirmations to attach:",
        "blk_copy_path": "Copy path",
        "blk_copy_path_of": "Copy path of {file}",
        "blk_open_folder": "Open folder",
        "blk_folder_opened": "The folder is open.",
        "blk_folder_not_opened": "The folder was not opened. Path: {path}",
        "blk_folder_held_one": "1 ticked confirmation is still in the folder, because the file is open. Close it and the assistant takes it away.",
        "blk_folder_held_many": "{n} ticked confirmations are still in the folder, because the files are open. Close them and the assistant takes them away.",
        "blk_folder_failed_one": "1 confirmation could not be put in the folder: find it yourself in the folder of the case.",
        "blk_folder_failed_many": "{n} confirmations could not be put in the folder: find them yourself in the folders of the cases.",
        "blk_expired_one": "1 confirmation left the list after 45 days without being ticked.",
        "blk_expired_many": "{n} confirmations left the list after 45 days without being ticked.",
        "blk_chip_first": "Copy {date}, first day",
        "blk_chip_last": "Copy {date}, last day",
        "blk_chip_first_week": "Copy {date}, first day of week {week}",
        "blk_chip_last_week": "Copy {date}, last day of week {week}",
        "blk_steps_done_one": "1 step ticked.",
        "blk_steps_done_many": "{n} steps ticked.",
        "blk_steps_not_dropped": "You cannot skip a confirmation or a status: tick it when it is done.",
        "blk_done_head": "Confirmation purchase order {number} ({supplier}), file {file}",
        "blk_done_head_alone": "Confirmation purchase order {number}, file {file}",
        "blk_done_both": "(attached and status set by you on {date})",
        "blk_done_both_days": "(attached by you on {attach}, status set on {status})",
        "blk_done_attach": "(attached by you on {date})",
        "blk_done_status": "(status set by you on {date})",
        "blk_step_not_put_back": "This is a confirmation or a status: there is no old value to put back. Use Put on the list again.",
        "blk_undo_last": "Take back the last press",
        "blk_undone_one": "1 row is back on the list.",
        "blk_undone_many": "{n} rows are back on the list.",
        "blk_undo_none": "There is nothing to take back.",
        # --- end of the blocks ---
        "hand_block_po": "Purchase order {number} ({supplier})",
        "hand_block_po_alone": "Purchase order {number}",
        "hand_block_articles": "Article prices",
        "hand_row:po_line_price": "line {line} ({item}): price {old} → {new}",
        "hand_row:po_line_date": "line {line} ({item}): delivery date {old} → {new}",
        "hand_row:po_line_quantity": "line {line} ({item}): quantity {old} → {new}",
        "hand_row:article_price": "article {item}: purchase price {old} → {new}",
        "hand_row:article_price_unrecorded": "article {item}: new purchase price {new} (no previous price recorded for this change)",
        "hand_row:article_price_back": "article {item}: purchase price {old} back to the price before it",
        "hand_row:po_line_add": "Add line: {description}, {new} (article {article}, quantity 1)",
        "hand_row:po_line_add_back": "Remove line: {description}, {old} (article {article}, quantity 1)",
        "hand_unknown": "unknown",
        "hand_empty": "empty",
        "hand_copy": "Copy {text}",
        "hand_copy:order": "Copy {text}, purchase order number",
        "hand_copy:article": "Copy {text}, item code",
        "hand_copy:description": "Copy {text}, description of the new line",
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
        "hand_entered": "Enter in Exact",
        "hand_entered_count": "Enter in Exact ({n})",
        "hand_dropped": "Do not enter",
        "hand_dropped_count": "Do not enter ({n})",
        "hand_block": "Purchase order or article prices",
        "hand_block_entered": "Enter group",
        "hand_pricelist": "Price list",
        "hand_pricelist_entered": "Enter price list",
        "hand_tick_first": "Select one or more rows first.",
        "hand_tick_all": "Select all",
        "hand_tick_none": "Clear selection",
        "hand_choose_first": "Choose a group or price list first.",
        "hand_entered_one": "1 change processed in the worklist.",
        "hand_entered_many": "{n} changes processed in the worklist.",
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
        "hand_done_empty": "No changes processed in the last 14 days yet.",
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
        "hand_attach_alone": "attach only",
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
        "problem:damaged_one": ("Case {ids} cannot be read: give its document to the assistant again (it is in inbox/processed). The "
                                "assistant then checks it from the start, also when the case was already closed."),
        "problem:damaged_many": ("{n} cases cannot be read ({ids}): give their documents to the assistant again (they are in "
                                 "inbox/processed). The assistant then checks them from the start, also cases already closed."),
        "alert:disk_low": ("The disk of this PC is nearly full: the assistant cannot save then. Free some space on the PC."),
        "alert:mailbox_error": ("The assistant cannot read the mailbox: no new confirmations come in. Open the review page and look under "
                                "Settings, The assistant's state."),
        "alert:settings_unreadable": ("The settings file has a mistake. Open the review page: under Settings, The assistant's state says where."),
        "alert:given_up": ("The assistant stands still: the launcher no longer starts it after repeated errors. Open the review page and "
                           "look under Settings, The assistant's state."),
        "alert:no_pass": ("The assistant stands still: it has made no pass for a while. Open the review page and look under Settings, "
                          "The assistant's state."),
        "alert:lapsed": ("The assistant can no longer read the mailbox: the Microsoft sign-in has lapsed. Sign in again on the Settings "
                         "tab of the review page."),
        "alert:copilot_down": ("The AI service does not work: documents are left waiting. Open the review page and look under Settings, "
                               "Mailbox and AI."),
        "alert:service_wait": ("The AI service does not work: documents are left waiting. Open the review page and look under Settings, "
                               "Mailbox and AI."),
        "alert:store": ("Signing in is not possible: the protected store of the sign-in was refused. Open the review page and look under "
                        "Settings, Mailbox and AI."),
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
        "row_address_left": "A question has not been sent yet: save the e-mail address of the supplier, or choose something else at the item.",
        "row_open": "This item stays open: when you close, the case stays for review.",
        "row_asks": "When you close, a question goes to {supplier}.",
        "row_asks_sender": "When you close, a question goes to {supplier}, to the sender of the e-mail with the confirmation.",
        "row_asks_no_address": "There is no e-mail address for {supplier}: fill it in under Settings, Suppliers, or the question will not go.",
        "row_asks_as_file": "Sending is set to Files: the question is kept as a file and not sent.",
        "row_asks_writes:de": "This supplier writes German: choose the message language under Settings, Suppliers.",
        "row_asks_writes:en": "This supplier writes English: choose the message language under Settings, Suppliers.",
        "row_write_yourself": "The assistant cannot word a question about this: e-mail the supplier yourself, or choose Unresolved.",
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
        "files_outcome:reply_case": "Attachment of an answer read as a new confirmation: case opened for purchase order {number}",
        "files_outcome:reply_guess": ("Attachment of an answer read as a new confirmation: case opened on the purchase order of the question "
                                      "({number}); check that this is right"),
        "files_outcome:replaced": ("A newer confirmation for purchase order {number} is in: this case was replaced and closed, you need not "
                                   "do anything with it"),
        "files_outcome:older": "A newer confirmation was handled already (case {case}). You need not do anything with this one.",
        "files_outcome:withdrawn": ("Purchase order {number}: {n} prepared change(s) taken off the list In Exact invoeren, because this "
                                    "confirmation names the old value again"),
        "files_outcome:withdrawn_other": ("Purchase order {number}: {n} prepared change(s) taken off the list In Exact invoeren, because a "
                                          "newer confirmation names another value"),
        "files_outcome:withdrawn_charge": ("Purchase order {number}: {n} prepared change(s) taken off the list In Exact invoeren, because a "
                                           "newer confirmation does not name these costs, or names another amount"),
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
        "files_skipped:small_picture": "A small picture beside a document, such as a logo: not read",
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
        "pricelist_list": "Price list (Excel, CSV, PDF or scan)",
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
                           "has several price columns, such as one per customer tier, the assistant asks above the table which one applies to you. "
                           "This column then says last time."),
        "pricelist_tier_none": ("When the list has several price columns, such as one per customer tier, the assistant asks above the table which "
                                "one applies to you. The assistant keeps your answer for this supplier once you put the list on the list "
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
                               "Inkoopassistent again, or pass this on to the researcher. Is the disk full? Then free some space."),
        "assistant_pass_none": ("The assistant has not made a pass yet. Start the Inkoopassistent, or pass this on to the researcher. "
                                "Is the disk full? Then free some space."),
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
        "assistant_damaged": ("Unreadable cases: {ids}. Give the document to the assistant again: it is in inbox/processed. The "
                              "assistant then checks it from the start, also when the case was already closed. The old folder of the "
                              "case may be moved away after that."),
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
        "settings_ai_test:403": "Check the permissions and the administrator consent and test the connection again.",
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
        "settings_field:linked_confirmations": "Follow a newer confirmation of the same order",
        "settings_help:linked_confirmations": ("A confirmation in a supplier's answer is read as well. A newer confirmation replaces an "
                                               "older case of the same order, a question is not sent twice and a line that another "
                                               "document confirms is not asked."),
        "settings_field:several_orders_to_buyer": "Put a document with more than one order to you",
        "settings_help:several_orders_to_buyer": ("When a confirmation also names another order that the assistant knows, the whole case "
                                                  "comes to you, before anything is asked or prepared."),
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
        "settings_field:parallel_readings": "Number of documents the assistant reads at the same time",
        "settings_help:parallel_readings": ("A number from 1 to 4. With 1 the assistant reads the documents one by one. A higher number "
                                            "finishes a large pile sooner; the outcomes stay the same."),
        "settings_field:non_working_days": "Days that do not count as working days",
        "settings_help:non_working_days": ("One day or period per line, for example 25-12-2026 or 28-12-2026 t/m 1-1-2027. Saturday and "
                                           "Sunday never count. These days do not count in the wait for an answer."),
        "settings_field:desktop_alerts": "Message on the screen when the assistant stands still",
        "settings_help:desktop_alerts": ("On: the launcher shows a message on your screen when the assistant no longer works, for example "
                                         "when the sign-in has lapsed. At most one message a day for each kind."),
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
        "settings_problem:supplier_language": "Default, Dutch, English or German",
        "settings_supplier_column:language": "Message language",
        "settings_supplier_language": "Message language",
        "settings_supplier_language_info": "The language of the questions and reminders to this supplier. Default is the language of the settings.",
        "language_choice:": "Default", "language_choice:nl": "Dutch", "language_choice:en": "English", "language_choice:de": "German",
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
        "s03_nothing_asked": "This line stands nowhere on the confirmation, so there is nothing to ask the supplier about it.",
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
        "kind:po_line_add": "Line added to the order",
        "reason_decimal": ".",
        "reason:standard charge to check: amount": "Freight or packing costs: check the amount",
        "reason_help:standard charge to check: amount": "Freight or packing costs, but the amount was not read with certainty. Look at the confirmation and add the line yourself in Exact.",
        "reason:standard charge to check: quantity": "Freight or packing costs: quantity is not 1",
        "reason_help:standard charge to check: quantity": "Freight or packing costs, but the quantity on the line is not 1. Look at the confirmation and add the line yourself in Exact.",
        "reason:standard charge to check: negative": "Freight or packing costs: negative amount",
        "reason_help:standard charge to check: negative": "Freight or packing costs with a negative amount, a discount or a credit note. Look at the confirmation and change the order yourself in Exact.",
        "reason:standard charge to check: currency": "Freight or packing costs: another currency",
        "reason_help:standard charge to check: currency": "Freight or packing costs in another currency than the order. Look at the confirmation and add the line yourself in Exact.",
        "reason:standard charge to check: order line": "Freight or packing costs: the order has such a line already",
        "reason_help:standard charge to check: order line": "The order has a line for this kind of costs already, so the assistant does not add a second one itself. Choose Take over to put the line on the list Enter in Exact all the same, or Keep to add nothing.",
        "reason:standard charge to check: list": "Freight or packing costs: list cannot be read",
        "reason_help:standard charge to check: list": "The assistant could not read the list Enter in Exact, so it does not know whether the line was added already. Look in Exact and add the line yourself if it is not there.",
        "reason:standard charge not taken over": "Freight or packing costs not taken over by themselves",
        "reason_help:standard charge not taken over": ("The assistant could not add the line itself when closing. Look at the confirmation and add the "
                                                       "line yourself in Exact, or choose Keep."),
        "charges_reopened": "A line with freight or packing costs could not be taken over: decide it below.",
        "reason:standard charge above the highest amount": "Freight or packing costs above the highest amount that is set",
        "reason:standard charge already on the order: *": ("This order already got a line {text} of {amount} (case {case}). "
                                                           "Check whether a second line is needed."),
        "reason:standard charge taken over already in case *": "Charge line was already on the list (case {case})",
        "reason:standard charge taken over when the case closes: *": "Charge: taken over when you close: {amount}",
        "reason:standard charge taken over: *": "Standard charge taken over: {amount}",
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
        "reason:value not on the row of the confirmation: *": "Line {1} ({2}): the {3} {4} is not on the confirmation's line.",
        "reason:row not found on the confirmation: *": "Line {1} ({2}): the line of the confirmation cannot be found, so the {3} {4} cannot be checked.",
        "reason:value read other than printed: *": "Line {1} ({2}): {3}: the confirmation prints {4}; the assistant had read {5}.",
        "reason:value disagrees with the print: *": "Line {1} ({2}): the assistant read the {3} {4}, which does not fit what the confirmation itself prints.",
        "reason:discount or price per not named: *": ("Line {1} ({2}): the line prints a discount or a price per 10, 100 or 1000 that the assistant "
                                                      "did not name, so the {3} {4} cannot be checked."),
        "reason:value not on the row of the confirmation (document): *": "The {1} {2} is nowhere on the confirmation.",
        "reason:value read other than printed (document): *": "The {1}: the confirmation prints {2}; the assistant had read {3}.",
        "reason:value disagrees with the print (document): *": "The assistant read the {1} {2}, which does not fit what the confirmation itself prints.",
        "reason:document names another order: *": ("The confirmation names another purchase order ({1}) than the one of this case ({2}). The assistant "
                                                   "asked the supplier nothing and writes nothing for this order, also not at the close. If the document "
                                                   "belongs to the other order, enter it in Exact for that order yourself."),
        "reason:line of the answer not on the confirmation: *": ("The assistant named {count} line(s) that stand nowhere on the confirmation. The "
                                                                 "assistant asked the supplier nothing and prepared nothing: check the "
                                                                 "confirmation yourself."),
        "reason:sentence addressed to a program: *": "The confirmation holds a sentence addressed to a program that reads it: “{1}”",
        "reason:sentence addressed to a program": ("The confirmation holds a sentence addressed to a program that reads the document. The assistant "
                                                    "prepared nothing: check the confirmation yourself."),
        "reason:lines do not add up to the printed total: *": ("The lines of the confirmation do not add up to the total printed on it (difference "
                                                               "{1}); there may be a surcharge or discount outside the lines. The assistant asked "
                                                               "the supplier nothing and prepared nothing: check the confirmation yourself."),
        "safe_field:quantity": "quantity", "safe_field:price": "price", "safe_field:delivery_date": "delivery date", "safe_field:currency": "currency",
        "safe_field:incoterm": "delivery terms",
        "settings_field:safety_mode": "Safe mode",
        "settings_help:safety_mode": ("On: the assistant closes a case by itself only when it finds every value it relies on on the confirmation's "
                                      "own line. When it cannot, the case comes to you, with the reason for each line. Off: as above."),
        "note_header": "Note: the confirmation also says, outside the lines:",
        "note_kind:instruction": "Text addressed to a program that reads the document", "note_kind:bank": "Bank details on the confirmation",
        "note_kind:surcharge": "Surcharge or costs outside the lines", "note_kind:minimum": "Minimum order value or quantity",
        "note_kind:price_not_binding": "Prices not binding", "note_kind:payment": "Prepayment on the confirmation",
        "note_kind:address": "Delivery address on the confirmation", "note_kind:partial": "Delivery with reservations",
        "note_kind:freight": "Freight or packing costs stand outside the lines. Add them in Exact yourself if they apply to this order.",
        "note_kind:bank_other": ("Another bank account number than on earlier confirmations of this supplier. "
                                 "Call the supplier on a number you know before you pay."),
        "settings_field:confirmation_notes": "Show sentences outside the lines (surcharge, reservation, another bank account)",
        "settings_help:confirmation_notes": ("On: the assistant shows sentences of the confirmation that stand outside the lines and are new for this "
                                             "supplier. They close and open no case. Off: the assistant does not read them."),
        "reason:printed value the aid cannot read: *": "Line {1} ({2}): the assistant cannot read the {3} “{4}” as printed.",
        "reason:quantity in another unit than the order: *": "Line {1} ({2}): the quantity {4} may be counted in another unit than the order.",
        "reason:more than one value on the row: *": "On line {1} ({2}) there is more than one {3}: check which one the supplier confirms.",
        "reason:the values could not be checked": "The assistant could not check the values of this confirmation on the paper. Compare them with the order yourself.",
        "reason:document has no text to check": ("This document has no text layer: the assistant cannot find anything in it. The assistant asked the "
                                                 "supplier nothing and prepared nothing: check the confirmation yourself."),
        "reason:row of the confirmation not read: *": "A line on the confirmation that the AI service did not name: {1}",
        "reason:the AI service asks for a check: *": "Line {1}: the AI service asks you to check something: “{2}”",
        "reason:the document says the line changed: *": "Line {1}: the confirmation says the line is not as ordered: “{2}”",
        "reason:a sentence on the line the aid cannot judge: *": "Line {1}: a sentence here that the assistant cannot judge: “{2}”",
        "reason_help:more than one value on the row: *": ("The line prints two values of the same kind and a heading names what you asked or ordered "
                                                         "(requested, "
                                                         "ordered, old price). The assistant could not see which one the supplier confirms. "
                                                         "Look in the column of the confirmation."),
        "reason_help:value not on the row of the confirmation: *": ("The value the assistant used is not on the line of the confirmation. "
                                                                    "Look at the line itself."),
        "reason_help:the values could not be checked": "Something went wrong in the check itself, not in your document. Compare the confirmation with the order yourself.",
        "reason_help:document has no text to check": "There is no text to look the values up in: a scan or a photo. Read the confirmation yourself.",
        "reason:scan cannot be turned upright": (
            "The photo could not be turned upright: text recognition could not read the rows of the page level. The assistant asked the supplier "
            "nothing and prepared nothing: check the confirmation yourself, or ask the supplier for an upright scan."),
        "reason:scan read once: no AI service saw the picture": (
            "This scan was read once instead of twice: no AI service saw the picture. The assistant asked the supplier nothing and "
            "prepared nothing: compare each value with the scan."),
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
        "reason:parts of one line with case *": "With case {1} ({2}) this is {3}, the quantity of the purchase order.",
        "reason:order lines nobody has confirmed yet: *": "Line {rest} of the purchase order has no confirmation yet. Check this.",
        "reason:entered charge not confirmed: *": ("You entered {amount} ({2}) in Exact for case {3} already. The newer confirmation does not "
                                                   "name it any more. Check this in Exact."),
        "linked_elsewhere_one": "The other line is on the confirmation of case {case}.",
        "linked_elsewhere_many": "The other lines are on the confirmation of case {case}.",
        "linked_held_one": "Line {line} is on the document of case {case}.",
        "linked_held_many": "Lines {line} are on the document of case {case}.",
        "reason:already asked in case *": ("The assistant already asked this in case {case} on {day} and does not ask it again. Wait for "
                                           "that answer, or decide yourself."),
        "reason:older than a confirmation handled already: *": ("This confirmation is dated {day}, older than the confirmation of {other} "
                                                                "that was handled already (case {case}). The assistant asked and prepared "
                                                                "nothing: check which confirmation counts."),
        "reason:document names more than one order: *": ("This document names more than one purchase order ({rest}). The assistant asked and "
                                                         "prepared nothing: check the confirmation yourself, order by order."),
        "reason:asked and answered in case *": "The supplier answered this in case {case}. Read that answer and decide after that.",
        "reason:no question is open": "No question is open any more: decide on this case",
        "reason:run cut off after writes: check the write log": ("The assistant stopped during this case, after it had already made a change "
                                                                  "or sent a message. Nothing was done again. The case's log says what already happened; "
                                                                  "have it checked by the researcher."),
        "reason:message may have left: look in Sent items": ("A message may have been sent: the assistant stopped at that moment. Look in "
                                                              "Sent items of the mailbox to see whether it left. The assistant does not "
                                                              "send it again without your choice."),
        "reason:message sent but not recorded: look in Sent items": ("A message was sent, but the assistant could not note it in the case. "
                                                                      "Look in Sent items of the mailbox; the supplier's reply belongs to "
                                                                      "this case."),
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





        # the tab Overview (aid/review/overview.py, aid/review/overview_tab.py), as in the Dutch block above
        "overview_tab": "Overview",
        "overview_tab_count": "Overview ({n})",
        "overview_intro": "The assistant and the buttons here send nothing: you send each message yourself.",
        "overview_loading": "One moment, the list is being read.",
        "overview_failed": "This part could not be read ({code}). The rest of the overview is as it was.",
        "overview_workdays_one": "{n} working day",
        "overview_workdays_many": "{n} working days",
        "overview_open_title": "Orders without a confirmation",
        "overview_open_count_one": "1 order has been waiting for a confirmation for more than {days}.",
        "overview_open_count_many": "{n} orders have been waiting for a confirmation for more than {days}.",
        "overview_open_none": "No order has been waiting for a confirmation for more than {days}.",
        "overview_open_unknown_one": "1 order without a confirmation has no known day of sending.",
        "overview_open_unknown_many": "{n} orders without a confirmation have no known day of sending.",
        "overview_day_unknown": "unknown (read on {day})",
        "overview_changed_title": "Orders that changed after their confirmation",
        "overview_changed_count_one": "1 order changed after the supplier confirmed it.",
        "overview_changed_count_many": "{n} orders changed after the supplier confirmed them.",
        "overview_changed_none": "No confirmed order has changed since.",
        "overview_column:order": "Order",
        "overview_column:supplier": "Supplier",
        "overview_column:sent": "Sent on",
        "overview_column:waits": "Waiting",
        "overview_column:delivery": "First delivery",
        "overview_column:confirmed": "Confirmed on",
        "overview_column:changed": "Changed on",
        "overview_column:changes": "Changes",
        "overview_unknown": "unknown",
        "overview_delivery_past": "passed",
        "overview_delivery_soon": "within {days}",
        "overview_version": "version {n}",
        "overview_changes_one": "1 change",
        "overview_changes_many": "{n} changes",
        "overview_asked": "reminded on {day}",
        "overview_named:case": "named on the document of case {case}",
        "overview_named:waiting": "the document waits under To look at",
        "overview_named:looked": "was on a document you looked at yourself",
        "overview_named_why:case": ("There is no reminder: the document of case {case} names this order. If that document confirms it, press "
                                    "No confirmation needed."),
        "overview_named_why:waiting": ("There is no reminder: a document that waits under To look at names this order. If it confirms the order, "
                                       "press No confirmation needed."),
        "overview_named_why:looked": ("There is no reminder: a document you looked at yourself names this order. If it confirms the order, press "
                                      "No confirmation needed."),
        "overview_out": "Not in the list: {what}.",
        "overview_and": "and",
        "overview_out_left_one": "1 order that you left out",
        "overview_out_left_many": "{n} orders that you left out",
        "overview_out_not_yet_one": "1 order that has not waited long enough",
        "overview_out_not_yet_many": "{n} orders that have not waited long enough",
        "overview_out_seen_one": "1 order whose change you have seen",
        "overview_out_seen_many": "{n} orders whose change you have seen",
        "overview_out_skipped_one": "1 folder or file that could not be read",
        "overview_out_skipped_many": "{n} folders or files that could not be read",
        "overview_cut": "The first {shown} of {n} orders are shown here. Leave out old orders with the date below.",
        "overview_copy": "Copy {text}, purchase order number",
        "overview_copied": "Copied: {text}",
        "overview_copy_failed": "Copying did not work. Select the text and copy it yourself.",
        "overview_copy_done": "Copied",
        "overview_copy_not_done": "Not copied",
        "overview_column:open": "Open",
        "overview_row_open": "Open: purchase order {po}",
        "overview_row_close": "Close: purchase order {po}",
        "overview_lang_title": "Language of the message",
        "overview_lang:nl": "Nederlands",
        "overview_lang:en": "English",
        "overview_lang:de": "Deutsch",
        "overview_subject": "Subject",
        "overview_copy_subject": "Copy the subject",
        "overview_copy_text": "Copy the text",
        "overview_label_subject": "the subject",
        "overview_label_text": "the text",
        "overview_outlook": "Open in Outlook",
        "overview_no_address": "The e-mail address of this supplier is not known. Set it under Settings, Suppliers.",
        "overview_bad_address": "The e-mail address of this supplier ({address}) cannot be used. Correct it under Settings, Suppliers.",
        "overview_no_supplier": "The supplier of this order is not known, so neither is its e-mail address. Copy the text and send it yourself.",
        "overview_too_long": "The text is too long for the link. Copy it below and paste it into the e-mail.",
        "overview_sent": "I have sent this",
        "overview_not_needed": "No confirmation needed",
        "overview_back": "Show again",
        "overview_left_title": "Left out by you ({n})",
        "overview_said_asked": "Noted: on {day} you reminded the supplier of purchase order {po}.",
        "overview_said_not_needed": "Purchase order {po} is no longer in the list. You can find it again under Left out by you.",
        "overview_said_back": "Purchase order {po} is back in the list.",
        "overview_said_gone": "This order is no longer in the list. The list has been read again.",
        "overview_changed_lead": "Changed since that confirmation (version {version} of {day}):",
        "overview_changed_lead_export": "Changed since that confirmation (export of {day}):",
        "overview_older_lead": "The confirmation was for version {compared}; version {version} of {day} holds now:",
        "overview_older_lead_export": "The confirmation was for version {compared}; the export of {day} differs from it:",
        "overview_export": "export",
        "overview_changed_no_mail": "There is no message for the supplier. Check whether the line was delivered or cancelled.",
        "overview_seen": "Seen",
        "overview_seen_title": "Seen ({n})",
        "overview_said_seen": "Noted: you have seen the change of purchase order {po}. It stays out of the list until a new version comes in.",
        "overview_said_changed_again": "Purchase order {po} has changed again meanwhile. Look at the new changes, then press Seen.",
        "overview_all_title": "Leave out old orders in one go",
        "overview_all_help": ("Choose the first day that you still want to see. Orders that were sent before that day are no longer shown. "
                              "You can take this back."),
        "overview_all_day": "Date",
        "overview_all_placeholder": "dd-mm-yyyy",
        "overview_all_go": "Stop showing everything from before this date",
        "overview_all_now": "Left out now: everything from before {day}.",
        "overview_all_back": "Show everything again",
        "overview_all_done": "Done.",
        "overview_all_undone": "Taken back.",
        "overview_all_nothing": "All orders are shown again.",
        "overview_all_empty": "Fill in a date first, for example {example}.",
        "overview_all_unreadable": "I cannot read this date. Type it like this: {example}.",
        "overview_all_future": "Choose today's date or an earlier one.",
        # "overview_find_*": the finder of a case above the two lists and its case file (aid/review/overview_find.py)
        "overview_find_title": "Find a case again",
        "overview_find_placeholder": "Order, supplier, article or file name",
        "overview_find_period": "Period",
        "overview_find_month": "last 30 days",
        "overview_find_year": "last 12 months",
        "overview_find_all": "any time",
        "overview_find_go": "Search",
        "overview_find_searching": "Searching...",
        "overview_find_reading": "One moment, the case file is being read.",
        "overview_find_close": "Close",
        "overview_find_close_results": "Close the results",
        "overview_find_review": "Open on the tab {tab}",
        "overview_find_gone": "This case is no longer on the tab {tab}.",
        "overview_find_documents": "View documents",
        "overview_find_drawing": "One moment, the pages are being drawn.",
        "overview_find_unshown": "{name} could not be shown ({code}).",
        "overview_habits_gone": "This suggestion is no longer there.",               # the suggestions (aid/review/overview_habits.py)
        # "overview_figures_*": the words of the folds of the figures (aid/review/overview_figures.py)
        "overview_figures_by": "Per week or per month",
        "overview_figures_loading": "One moment, the figures are being read.",
        "overview_figures_more": "Show all",
        "overview_figures_save": "Save as a file (for Excel)",
        "overview_figures_saved": "Saved in the folder {folder}.",
        "overview_figures_download": "Download {name}",
        "overview_figures_from": "From",
        "overview_figures_to": "To",
        "overview_figures_supplier": "Supplier",
        "overview_figures_all": "all suppliers",
        "overview_figures_show": "Show",
        "overview_figures_order": "The first date is after the last.",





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
        "short:sent": "It is in Sent items",
        "short:resend": "It is not there: send it",
        "sent": "The message is in Sent items",
        "resend": "The message is not in Sent items: send it",
        "effect_doubt_sent": "At closing, the assistant notes the message to {to} ({subject}) as sent and waits for the reply. Nothing is sent or confirmed.",
        "effect_doubt_sent_approval": "At closing, the assistant notes the approval request to {to} ({subject}) as sent. Nothing is sent or confirmed.",
        "effect_doubt_resend": "At closing, the assistant sends the message to {to} ({subject}) once now. Nothing is confirmed.",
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
        "help_address_then_ask": "Now choose Ask at this item and close the case: the question is sent then.",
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





        # Find a case again (aid/review/finder.py and aid/review/dossier.py), one block of their own; the keys are those of the Dutch block.
        "find_aria": "Cases found",
        "find_column:day": "Day",
        "find_column:order": "Purchase order",
        "find_column:file": "File",
        "find_column:state": "Status",
        "find_none": "No case was found.",
        "find_more_one": "1 more case matches. Search more closely to see it.",
        "find_more_many": "{n} more cases match. Search more closely to see them.",
        "find_unread_one": "1 folder could not be read and is not in this list.",
        "find_unread_many": "{n} folders could not be read and are not in this list.",
        "find_in": "Found in: {where}",
        "find_in:po": "order number",
        "find_in:supplier": "supplier",
        "find_in:file": "file name",
        "find_in:item": "item code",
        "find_state:replaced": "Replaced by a new case",
        "find_mark:tryout": "(try-out document)",
        "find_mark:cart": "(pre-check)",
        "find_open": "Open on the {tab} tab",
        "find_order": "Purchase order {po}",
        "find_order_supplier": "Purchase order {po} ({supplier})",
        "find_unknown_po": "unknown",
        "dossier_came": "Came in on {day} at {time}.",
        "dossier_how:mailbox": "It came in through the mailbox.",
        "dossier_how:folder": "It came in through the folder the assistant watches.",
        "dossier_how:hand": "You placed the document on this purchase order yourself.",
        "dossier_how:again": "You had the case checked again yourself.",
        "dossier_how:recheck": "The assistant checked the case again, because the purchase order had come in by then.",
        "dossier_how:capture": "It came in through the pre-check in the browser.",
        "dossier_now": "Now: {state}.",
        "dossier_compared": "Compared with version {version} of the purchase order.",
        "dossier_tryout": "This is a try-out document.",
        "dossier_replaced": "On {day} at {time} this case was replaced by a new case.",
        "dossier_replaced_undated": "This case was replaced by a new case.",
        "dossier_replaced_by": "The new case came in on {day} at {time}.",
        "dossier_part:why_review": "Why it came to you",
        "dossier_part:why_auto": "Why the assistant closed it itself",
        "dossier_part:failed": "Why it failed",
        "dossier_all_within": "Everything was within your rules.",
        "dossier_line": " (line {lines})",
        "dossier_field_line": " ({field}, line {lines})",
        "dossier_field:required_info": "Delivery terms",
        "dossier_no_terms": "Delivery terms: the purchase order says {po}, the confirmation names none.",
        "dossier_at_line": "Line {lines}",
        "dossier_values:both": "the purchase order says {po}, the supplier confirms {doc}",
        "dossier_values:po": "the purchase order says {po}",
        "dossier_values:doc": "the supplier confirms {doc}",
        "dossier_cart:dossier_values:both": "the purchase order says {po}, the cart holds {doc}",
        "dossier_cart:dossier_values:doc": "the cart holds {doc}",
        "dossier_cart:dossier_choice:confirm": "on {day} at {time} you took over the value of the cart",
        "dossier_cart:dossier_choice:confirm_article": "on {day} at {time} you took over the value of the cart and also updated the article price",
        "dossier_cart:reason:document names another order: *": ("The cart names another purchase order ({1}) than the one of this case ({2}). "
                                                               "The assistant prepared nothing: check that this is the right purchase order."),
        "dossier_cart:reason:reading incomplete: *": ("The reading of the cart is incomplete. Lines that stand in it but are missing in the "
                                                      "reading: {count}. The assistant prepared nothing: check the cart yourself."),
        "dossier_more": "more",
        "dossier_less": "less",
        "dossier_auto:price_within": "Price within your threshold ({pct}% and {amount} euro): {old} became {new}, which is {diff}% {more}.",
        "dossier_auto:price_taken": "Price taken over: there is no threshold for this supplier. {old} became {new}, which is {diff}% {more}.",
        "dossier_auto:date_lead": "Delivery date within the lead time of {days} days and the margin of {margin} days: {old} became {new}.",
        "dossier_auto:date_earlier": "Delivery date earlier than ordered: {old} became {new}.",
        "dossier_auto:date_taken": ("Delivery date taken over: you set the assistant to always take over the supplier's date. "
                                    "{old} became {new}."),
        "dossier_auto:required": "Required information was missing on the document: this is not needed for this supplier.",
        "dossier_auto:other": "The assistant took this over by itself, within your rules.",
        "dossier_auto:charge": "Freight or packing costs taken over as a new line: {description}, {amount}.",
        "dossier_auto_line": "Line {lines}: {sentence}",
        "dossier_failed": "The case was not finished: {reason}.{step}",
        "dossier_failed_handled": "You handled the case yourself on {day} at {time}.",
        "dossier_unreadable_case": "This case cannot be read now.",
        "dossier_unreadable:result": "The outcome of the case cannot be read now.",
        "dossier_unreadable:audit": "The decisions of the assistant cannot be read now.",
        "dossier_unreadable:why": "The outcome of the case cannot be read now.",
        "dossier_unreadable:failed": "The outcome of the case cannot be read now.",
        "dossier_part:asked": "What was asked",
        "dossier_asked": "On {day} at {time} {to} was asked about {subject}.",
        "dossier_asked_unsent": "On {day} at {time} a question about {subject} was prepared but not sent.",
        "dossier_asked_held": ("On {day} at {time} a question about {subject} was prepared but not sent: an earlier message of this "
                               "case may already have gone. Look in Sent items."),
        "dossier_asked_file": "On {day} at {time} a question to {to} about {subject} was written as a file (cases/outbox) and not sent.",
        "dossier_unconfirmed": "The sending was not confirmed: look in Sent items.",
        "dossier_field_subject:price": "the price",
        "dossier_field_subject:delivery_date": "the delivery date",
        "dossier_field_subject:quantity": "the quantity",
        "dossier_field_subject:unit": "the unit",
        "dossier_field_subject:line_presence": "a line that is missing or extra",
        "dossier_field_subject:required_info": "missing information",
        "dossier_subject:quantity_unit": "the quantity or unit",
        "dossier_subject:line_missing_extra": "a line that is missing or extra",
        "dossier_subject:missing_info": "missing information",
        "dossier_subject:other": "a point of this case",
        "dossier_point": "Point",
        "dossier_point_doubt": "The message that may have been sent",
        "dossier_who:supplier": "the supplier",
        "dossier_who:approver": "the approver",
        "dossier_answered": "The answer came on {day} at {time}.",
        "dossier_answered_undated": "The answer has come in.",
        "dossier_reply_from": "Answer from {who} on {day} at {time}:",
        "dossier_reply": "Answer of {day} at {time}:",
        "dossier_reply_empty": "The answer holds no text.",
        "dossier_reply_unreadable": "The answer cannot be read now.",
        "dossier_shortened": "(shortened)",
        "dossier_document_reply_from": "{name}: answer from {who}",
        "dossier_document_reply": "{name}: answer by e-mail",
        "dossier_unanswered": "There is no answer yet.",
        "dossier_bounced": "The message came back: it was not delivered.",
        "dossier_silent": "No answer came within the wait of {days} working days.",
        "dossier_silent_late": "No answer came within the wait of {days} working days; the answer came later, on {day} at {time}.",
        "dossier_answer_unreadable": "Whether an answer came cannot be read now.",
        "dossier_approver": "On {day} at {time} {to} was asked to approve the purchase order again, because the assistant changed the purchase order.",
        "dossier_approver_unsent": "On {day} at {time} a request to approve the purchase order again was prepared but not sent.",
        "dossier_approver_held": ("On {day} at {time} a request to approve the purchase order again was prepared but not sent: an earlier "
                                  "message of this case may already have gone. Look in Sent items."),
        "dossier_approver_file": ("On {day} at {time} a request to {to} to approve the purchase order again was written as a file "
                                  "(cases/outbox) and not sent."),
        "dossier_unreadable:asked": "The messages of the case cannot be read now.",
        "dossier_part:decided": "What you decided",
        "dossier_choice:confirm": "on {day} at {time} you took over the supplier's value",
        "dossier_choice:confirm_article": "on {day} at {time} you took over the supplier's value and also updated the article price",
        "dossier_choice:confirm_nothing": "on {day} at {time} you chose Take over; the assistant prepared nothing",
        "dossier_choice:confirm_seen": "on {day} at {time} you saw this",
        "dossier_choice:keep": "on {day} at {time} you kept the value of the purchase order",
        "dossier_choice:ask": "on {day} at {time} you chose to ask the supplier",
        "dossier_choice:unresolved": "on {day} at {time} you left this open",
        "dossier_choice:sent": "on {day} at {time} you said that the message is in Sent items",
        "dossier_choice:resend": "on {day} at {time} you said that the message is not in Sent items and chose to send it",
        "dossier_seen": "On {day} at {time} you ticked this point off: {point}.",
        "dossier_seen_only": "On {day} at {time} you ticked the point off.",
        "dossier_seen_nameless": "On {day} at {time} you ticked off a point about the whole case.",
        "dossier_look:confirm": "on {day} at {time} you let the change stand",
        "dossier_look:keep": "on {day} at {time} you chose to put the old value back",
        "dossier_pending": "This has not been carried out yet: the case has not been closed.",
        "dossier_changed": "That changed: {changes}.",
        "dossier_changed:po_line_price": "the price of line {line} became {new} (was {old})",
        "dossier_changed:po_line_date": "the delivery date of line {line} became {new} (was {old})",
        "dossier_changed:po_line_quantity": "the quantity of line {line} became {new} (was {old})",
        "dossier_changed:article_price": "the article price of {article} became {new}",
        "dossier_changed:po_line_add": "a line {description} of {new} was added",
        "dossier_planned": "Prepared for Exact: {changes}.",
        "dossier_planned:po_line_price": "the price of line {line} from {old} to {new}",
        "dossier_planned:po_line_date": "the delivery date of line {line} from {old} to {new}",
        "dossier_planned:po_line_quantity": "the quantity of line {line} from {old} to {new}",
        "dossier_planned:article_price": "the article price of {article} to {new}",
        "dossier_planned:po_line_add": "a new line {description} of {new}",
        "dossier_and": " and ",
        "dossier_unknown": "unknown",
        "dossier_closed": "You closed the case on {day} at {time}.",
        "dossier_undone": "On {day} at {time} you undid this: {what}.",
        "dossier_undone:po_line_price": "the price of line {line} is {value} again",
        "dossier_undone:po_line_date": "the delivery date of line {line} is {value} again",
        "dossier_undone:po_line_quantity": "the quantity of line {line} is {value} again",
        "dossier_undone:article_price": "the article price of {article} is {value} again",
        "dossier_undone:article_price_unknown": "the article price of {article} has to be put back in Exact by yourself, the old price is not known",
        "dossier_undone:attach_document": "the confirmation is attached again",
        "dossier_undone:detach_document": "the attached confirmation is detached again",
        "dossier_undone:set_status": "the status of the purchase order is {value} again",
        "dossier_undone:other": "a change was reversed",
        "dossier_undone:po_line_add": "the added line {description} is removed again",
        "dossier_undone_planned:po_line_price": "the change of the price of line {line} to {value}",
        "dossier_undone_planned:po_line_date": "the change of the delivery date of line {line} to {value}",
        "dossier_undone_planned:po_line_quantity": "the change of the quantity of line {line} to {value}",
        "dossier_undone_planned:article_price": "the change of the article price of {article} to {value}",
        "dossier_undone_planned:detach_document": "attaching the confirmation",
        "dossier_undone_planned:attach_document": "detaching the confirmation",
        "dossier_undone_planned:set_status": "the change of the status to {value}",
        "dossier_undone_planned:po_line_add": "adding the line {description}",
        "dossier_unreadable:decided": "Your decisions cannot be read now.",
        "dossier_part:exact": "What had to be done in Exact",
        "dossier_part:exact_tryout": "What would have to be done in Exact",
        "dossier_exact:po_line_price": "Price of line {line}: {old} becomes {new}.",
        "dossier_exact:po_line_date": "Delivery date of line {line}: {old} becomes {new}.",
        "dossier_exact:po_line_quantity": "Quantity of line {line}: {old} becomes {new}.",
        "dossier_exact:article_price": "Article price of {article}: {old} becomes {new}.",
        "dossier_exact:article_price_new": "Article price of {article} becomes {new}.",
        "dossier_exact:attach_document": "Attach the confirmation {file} to the purchase order.",
        "dossier_exact:detach_document": "Detach the confirmation {file} from the purchase order.",
        "dossier_exact:set_status": "Set the status of the purchase order from {old} to {new}.",
        "dossier_exact:po_line_add": "Add a line to the purchase order: {description}, {new} (article {article}, quantity 1).",
        "dossier_exact:po_line_add_back": "Remove a line from the purchase order: {description}, {old} (article {article}, quantity 1).",
        "dossier_exact_back": "Put back: {what}",
        "dossier_exact_state:open": "Still to be entered in Exact.",
        "dossier_exact_state:tryout": "From a try-out document: do not do this in Exact.",
        "dossier_exact_state:entered": "Entered in Exact by you on {day} at {time}.",
        "dossier_exact_state:entered_exact": "Put into Exact by the assistant on {day} at {time}.",
        "dossier_exact_state:seen_version": "Seen in Exact: version {version} of the purchase order shows this value (on {day} at {time}).",
        "dossier_exact_state:seen_export": "Seen in Exact: an export from Exact shows this value (on {day} at {time}).",
        "dossier_exact_state:dropped": "You dropped this on {day} at {time}: it no longer has to be done in Exact.",
        "dossier_exact_state:already": "Exact already held this value.",
        "dossier_exact_state:replaced": "Replaced by a newer change for the same line or article.",
        "dossier_exact_state:withdrawn": "The supplier's newest confirmation no longer asks for this.",
        "dossier_exact_state:undone": "Undone: nothing has to be done in Exact.",
        "dossier_exact_state:undone_plain": "Undone.",
        "dossier_exact_state:ended": "An earlier tick no longer counts: a newer print of the purchase order did not show this value.",
        "dossier_exact_state:prepared": "Prepared: you do this yourself in Exact.",
        "dossier_exact_state:attached_by_you": "Attached in Exact by you on {day} at {time}.",
        "dossier_exact_state:status_by_you": "Set in Exact by you on {day} at {time}.",
        "dossier_exact_state:attach_undone": "Undone. You had attached it already (on {day} at {time}): detach it in Exact yourself.",
        "dossier_exact_state:status_undone": "Undone. You had set the status already (on {day} at {time}): put it back in Exact yourself.",
        "dossier_exact_state:done": "The assistant did this in Exact.",
        "dossier_exact_state:done_unverified": "The assistant did this in Exact, but the check afterwards failed.",
        "dossier_exact_state:failed": "Failed: nothing was changed.",
        "dossier_unreadable:exact": "The list of changes for Exact cannot be read now.",
        "dossier_part:documents": "Documents",
        "dossier_pages_one": "{name}: 1 page",
        "dossier_pages_many": "{name}: {n} pages",
        "dossier_pages_none": "{name}: no pages to show",
        "dossier_pages_gone": "{name}: is no longer on this PC",
        "dossier_pages_unreadable": "{name}: cannot be read now",
        "dossier_unreadable:documents": "The documents of the case cannot be read now.",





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
        "other_field:po_line_add": "New line",
        "other_remove_line": "remove the line",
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


# --- the tab "Prijslijst" for real supplier files (price lists of real suppliers; its texts together, in both languages) ---
PRICES_NL: dict[str, str] = {
    "pricelist_title_row_hint": " U kunt ook bij Kolomtitels staan in rij het rijnummer van de titels invullen, zoals Excel het telt.",
    "pricelist_refused:title_row": ("De kolomtitels staan niet in de eerste rij. Ik denk dat ze in rij {row} staan en heb dat nummer ingevuld bij "
                                    "Kolomtitels staan in rij. Controleer het en klik op Bekijken, of vul een ander rijnummer in."),
    "pricelist_refused:title_row_none": ("Rij {row} bevat geen kolomtitels. Vul bij Kolomtitels staan in rij het rijnummer in van de rij met de "
                                         "titels, zoals Excel het telt."),
    'pricelist_refused:password': '{name} heeft een wachtwoord (of is een oud .xls-bestand met een andere naam). Sla het in Excel zonder wachtwoord op als .xlsx en geef het opnieuw.',
    "pricelist_refused:old_excel": ("{name} is een oud Excel-formaat (.xls of .xlsb) en wordt niet gelezen. Open het bestand in Excel, kies "
                                    "Opslaan als, kies Excel-werkmap (*.xlsx) en geef dat bestand."),
}
PRICES_EN: dict[str, str] = {
    "pricelist_title_row_hint": " You can also enter the row number of the titles in Column titles are in row, as Excel counts it.",
    "pricelist_refused:title_row": ("The column titles are not in the first row. I think they are in row {row} and have entered that number in "
                                    "Column titles are in row. Check it and click View, or enter another row number."),
    "pricelist_refused:title_row_none": ("Row {row} holds no column titles. Enter the row number of the row with the titles in Column titles "
                                         "are in row, as Excel counts it."),
    'pricelist_refused:password': '{name} has a password (or is an old .xls file under another name). Save it in Excel without the password as .xlsx and give it again.',
    "pricelist_refused:old_excel": ("{name} is an old Excel format (.xls or .xlsb) and is not read. Open the file in Excel, choose Save as, "
                                    "choose Excel Workbook (*.xlsx) and give that file."),
}
PRICES_NL.update({
    "pricelist_export_kind:vendor": "code van de leverancier",
    "pricelist_export_kind:currency": "valuta",
    "pricelist_export_kind:unit": "eenheid",
    "pricelist_export_found": "Gevonden in de export: {found}.",
    "pricelist_export_missing": "Niet gevonden in de export: {missing}.",
    "pricelist_export_two": "Twee kolommen voor de {name} ({a}, {b}): geen van beide gebruikt.",
})
PRICES_EN.update({
    "pricelist_export_kind:vendor": "supplier's code",
    "pricelist_export_kind:currency": "currency",
    "pricelist_export_kind:unit": "unit",
    "pricelist_export_found": "Found in the export: {found}.",
    "pricelist_export_missing": "Not found in the export: {missing}.",
    "pricelist_export_two": "Two columns for the {name} ({a}, {b}): neither is used.",
})
PRICES_NL.update({
    "pricelist_discount_column_missing": "De kolom met de korting staat niet (precies één keer) in de titels. Kies een kolom van de lijst of maak het veld leeg.",
    "pricelist_discount_wrong": ("Een korting is een getal van 0 tot 100, in procenten. Controleer Vaste korting op deze lijst (%) en de kolom "
                                 "met de korting (%), of maak het veld leeg."),
    "pricelist_day_wrong": "Vergelijken per: vul een datum in zoals 01-01-2027, of maak het veld leeg voor vandaag.",
    "pricelist_from_one": "**{n} prijs geldt pas vanaf {days}.** Kies Vergelijken per die dag om het verschil nu te zien, of Onthoud deze lijst.",
    "pricelist_from_many": "**{n} prijzen gelden pas vanaf {days}.** Kies Vergelijken per die dag om de verschillen nu te zien, of Onthoud deze lijst.",
    "pricelist_expired_one": "**{n} rij is verlopen: tot {days}.** Vraag de leverancier om een actuele lijst.",
    "pricelist_expired_many": "**{n} rijen zijn verlopen: tot {days}.** Vraag de leverancier om een actuele lijst.",
    "pricelist_compared_on": ("**Vergeleken per {day}.** Wat vandaag nog niet geldt kan pas op die dag op de lijst worden gezet; kom die dag "
                              "terug met Onthoud deze lijst."),
})
PRICES_EN.update({
    "pricelist_discount_column_missing": "The column with the discount is not (exactly once) among the titles. Choose a column of the list or empty the field.",
    "pricelist_discount_wrong": ("A discount is a number from 0 to 100, in per cent. Check Fixed discount on this list (%) and the column with the "
                                 "discount (%), or empty the field."),
    "pricelist_day_wrong": "Compare on: enter a date such as 01-01-2027, or empty the field for today.",
    "pricelist_from_one": "**{n} price only applies from {days}.** Choose Compare on that day to see the difference now, or Remember this list.",
    "pricelist_from_many": "**{n} prices only apply from {days}.** Choose Compare on that day to see the differences now, or Remember this list.",
    "pricelist_expired_one": "**{n} row has expired: until {days}.** Ask the supplier for a current list.",
    "pricelist_expired_many": "**{n} rows have expired: until {days}.** Ask the supplier for a current list.",
    "pricelist_compared_on": ("**Compared on {day}.** What does not hold today can only be put on the list on that day; come back then "
                              "with Remember this list."),
})
PRICES_NL.update({
    "pricelist_check_supplier": ("**Controleer de leverancier.** Van de {a} artikelen van deze leverancier staan er {k} op deze lijst ({p}%), en "
                                 "{k} van de {r} regels van de lijst kent Exact bij deze leverancier ({q}%). Is dit de prijslijst van deze leverancier?"),
    "pricelist_check_range": "**Dit lijkt het hele assortiment van de leverancier.** {k} artikelen van de lijst staan niet in Exact.",
    "pricelist_check_changes_only": "**Dit lijkt een lijst met alleen wijzigingen.** Artikelen die er niet op staan zijn niet gewijzigd.",
    "pricelist_check_same_file": "**Dit bestand is al op de lijst gezet** op {when} ({n} prijswijzigingen).",
    "pricelist_check_older": ("**Mogelijk een oudere lijst.** Voor {k} van de {m} prijswijzigingen vraagt deze lijst de prijs terug die de "
                              "prijslijst van {day} verving."),
    "pricelist_check_shift_up": ("**Alle prijzen liggen hoger.** {k} van de {m} prijswijzigingen gaan omhoog, de middelste wijziging is {x}%. "
                                 "Bruto- of lijstprijzen, of een andere eenheid? Controleer de kolom."),
    "pricelist_check_shift_down": ("**Alle prijzen liggen lager.** {k} van de {m} prijswijzigingen gaan omlaag, de middelste wijziging is {x}%. "
                                   "Bruto- of lijstprijzen, of een andere eenheid? Controleer de kolom."),
    "pricelist_check_column": "Vergeleken kolom: **{title}**.",
    "pricelist_check_quantity": "De prijs bij een afname van **{n}**.",
    "pricelist_check_kept": "(zoals bij uw vorige lijst van deze leverancier)",
    'pricelist_check_prices': 'Andere kolommen met een prijs: {titles}.',
    'pricelist_discount_column_done': 'De korting uit de kolom {title} is afgetrokken.',
    'pricelist_discount_fixed_done': 'De vaste korting van {p} % is afgetrokken.',
    'pricelist_discount_net_done': 'U koos: de prijs is al netto.',
    'pricelist_twice_one': '**1 artikel staat meer dan eens op de lijst, met andere prijzen of voorwaarden,** en wordt niet aangeboden. Zijn het '
        'staffelprijzen, kies dan onder Meer keuzes de kolom met het aantal.',
    'pricelist_twice_many': '**{n} artikelen staan meer dan eens op de lijst, met andere prijzen of voorwaarden,** en worden niet aangeboden. Zijn '
        'het staffelprijzen, kies dan onder Meer keuzes de kolom met het aantal.',
    "pricelist_check_others": "Andere kolommen met een prijs of korting: {titles}. Geldt de gekozen prijs vóór of na korting?",
    "pricelist_check_later_year": ("**Let op: de kolom {title} lijkt van een later jaar** dan de gekozen kolom {chosen}. Kies de kolom van het "
                                  "jaar dat u wilt vergelijken."),
    "pricelist_check_discount": ("**Er staat een kolom met korting op de lijst: {title}.** Het aan de ene kant genoemde prijsverschil is voor "
                                 "korting, tenzij u de kolom met de korting kiest. De assistent past een korting nooit zelf toe."),
    "pricelist_check_count_one": " Let op: 1 waarschuwing boven de tabel.",
    "pricelist_check_count_many": " Let op: {n} waarschuwingen boven de tabel.",
})
PRICES_EN.update({
    "pricelist_check_supplier": ("**Check the supplier.** Of this supplier's {a} articles, {k} are on this list ({p}%), and Exact knows {k} of the "
                                 "list's {r} rows for this supplier ({q}%). Is this the price list of this supplier?"),
    "pricelist_check_range": "**This looks like the supplier's whole range.** {k} articles of the list are not in Exact.",
    "pricelist_check_changes_only": "**This looks like a list of changes only.** Articles that are not on it have not changed.",
    "pricelist_check_same_file": "**This file was put on the list before** on {when} ({n} price changes).",
    "pricelist_check_older": ("**Possibly an older list.** For {k} of the {m} price changes this list asks for the price that the list of {day} "
                              "replaced."),
    "pricelist_check_shift_up": ("**All prices are higher.** {k} of the {m} price changes go up, the middle change is {x}%. Gross or list prices, "
                                 "or another unit? Check the column."),
    "pricelist_check_shift_down": ("**All prices are lower.** {k} of the {m} price changes go down, the middle change is {x}%. Gross or list prices, "
                                   "or another unit? Check the column."),
    "pricelist_check_column": "Compared column: **{title}**.",
    "pricelist_check_quantity": "The price at a quantity of **{n}**.",
    "pricelist_check_kept": "(as with your previous list of this supplier)",
    'pricelist_check_prices': 'Other columns with a price: {titles}.',
    'pricelist_discount_column_done': 'The discount in the column {title} is taken off.',
    'pricelist_discount_fixed_done': 'The fixed discount of {p} % is taken off.',
    'pricelist_discount_net_done': 'You chose: the price is already net.',
    'pricelist_twice_one': '**1 article stands more than once on the list, with other prices or terms,** and is not offered. If these are price '
        'breaks, choose the column with the quantity under More choices.',
    'pricelist_twice_many': '**{n} articles stand more than once on the list, with other prices or terms,** and are not offered. If these are price '
        'breaks, choose the column with the quantity under More choices.',
    "pricelist_check_others": "Other columns with a price or discount: {titles}. Does the chosen price apply before or after discount?",
    "pricelist_check_later_year": ("**Note: the column {title} seems to be of a later year** than the column chosen, {chosen}. Choose the column "
                                   "of the year you want to compare."),
    "pricelist_check_discount": ("**The list has a column with a discount: {title}.** The differences shown are before discount unless you choose "
                                 "the column with the discount. The assistant never applies a discount by itself."),
    "pricelist_check_count_one": " Note: 1 warning above the table.",
    "pricelist_check_count_many": " Note: {n} warnings above the table.",
})
PRICES_NL["pricelist_pdf_limit"] = ("Deze pdf heeft meer dan 150 pagina's of is groter dan 32 MB: splits het bestand, of vraag de leverancier "
                                    "om Excel.")
PRICES_EN["pricelist_pdf_limit"] = "This PDF has more than 150 pages or is larger than 32 MB: split the file, or ask the supplier for Excel."
PRICES_NL["hand_per"] = " · per {day}"
PRICES_EN["hand_per"] = " · from {day}"
PRICES_NL.update({"pricelist_chosen": "Gekozen", "pricelist_chosen_yes": "ja", "pricelist_chosen_no": "nee",
                  "pricelist_waiting": ("**{supplier}: een prijslijst die vanaf {day} geldt staat klaar** ({file}). Klik op Open de lijst die "
                                        "klaarstaat en daarna op Bekijken.")})
PRICES_EN.update({"pricelist_chosen": "Chosen", "pricelist_chosen_yes": "yes", "pricelist_chosen_no": "no",
                  "pricelist_waiting": ("**{supplier}: a price list that applies from {day} is waiting** ({file}). Click Open the list that is "
                                        "waiting and then View.")})
PRICES_NL.update({
    "pricelist_not_entered": "Prijslijst niet invoeren",
    "pricelist_dropped_note": "De {n} prijzen van deze lijst zijn van de lijst gehaald. De assistent vraagt er niet meer om.",
    "pricelist_download": "Prijzen downloaden (csv voor Excel)",
    "pricelist_download_note": "Het bestand staat ook in {folder}. Typ de prijzen over, of geef het bestand aan wie ze in Exact kan laden.",
})
PRICES_EN.update({
    "pricelist_not_entered": "Do not enter price list",
    "pricelist_dropped_note": "The {n} prices of this list were taken off the list. The assistant does not ask for them again.",
    "pricelist_download": "Download prices (csv for Excel)",
    "pricelist_download_note": "The file is also in {folder}. Type the prices from it, or give it to whoever can load it into Exact.",
})
PRICES_NL.update({
    "pricelist_more": "Meer keuzes (titels in een andere rij, werkblad, staffel, korting, datum)",
    "pricelist_o:header": "Kolomtitels staan in rij",
    "pricelist_o:sheet": "Werkblad",
    "pricelist_o:quantity": "Kolom met het aantal (staffel)",
    "pricelist_o:at_quantity": "Prijs bij een afname van",
    "pricelist_o:discount": "Kolom met de korting (%)",
    "pricelist_o:fixed": "Vaste korting op deze lijst (%)",
    "pricelist_o:compare_on": "Vergelijken per",
    "pricelist_header_wrong": "Kolomtitels staan in rij: vul een rijnummer in zoals Excel het telt (1, 2, 3 ...), of maak het veld leeg.",
    "pricelist_quantity_wrong": "Vul bij Prijs bij een afname van een aantal in, zoals 100.",
    "pricelist_view_late": "De lijst, de leverancier of een keuze veranderde tijdens het vergelijken. Klik opnieuw op Bekijken.",
    "pricelist_compare_day": "Vergelijk per {day}",
    "pricelist_remember": "Onthoud deze lijst",
    "pricelist_remembered": ("De lijst is bewaard in de map van de assistent. Vanaf {day} staat boven het veld van de leverancier dat de lijst klaarstaat; "
                             "met één klik opent u de lijst weer."),
    "pricelist_open_waiting": "Open de lijst die klaarstaat",
})
PRICES_EN.update({
    "pricelist_more": "More choices (titles in another row, sheet, price breaks, discount, date)",
    "pricelist_o:header": "Column titles are in row",
    "pricelist_o:sheet": "Sheet",
    "pricelist_o:quantity": "Column with the quantity (price breaks)",
    "pricelist_o:at_quantity": "Price at a quantity of",
    "pricelist_o:discount": "Column with the discount (%)",
    "pricelist_o:fixed": "Fixed discount on this list (%)",
    "pricelist_o:compare_on": "Compare on",
    "pricelist_header_wrong": "Column titles are in row: enter a row number as Excel counts it (1, 2, 3 ...), or empty the field.",
    "pricelist_quantity_wrong": "Enter a quantity under Price at a quantity of, such as 100.",
    "pricelist_view_late": "The list, the supplier or a choice changed during the comparison. Click View again.",
    "pricelist_compare_day": "Compare on {day}",
    "pricelist_remember": "Remember this list",
    "pricelist_remembered": ("The list was kept in the assistant's folder. From {day} the block above the supplier says that it is waiting, "
                             "and one click opens it again."),
    "pricelist_open_waiting": "Open the list that is waiting",
})
PRICES_NL.update({                               # the question of a list with more than one price (aid/review/price_tiers.py)
    "pricelist_tier:ask": "Deze lijst heeft {n} prijskolommen. Welke geldt voor u?",
    "pricelist_tier:ask_alone": "Naast de prijs staat een kolom met getallen zonder leesbare titel. Klopt de prijskolom?",
    "pricelist_tier:ask_quantity": "Deze lijst heeft prijzen per aantal. Welke afname geldt voor u?",
    "pricelist_tier:higher": "{name}: {p}% hoger dan in Exact",
    "pricelist_tier:lower": "{name}: {p}% lager dan in Exact",
    "pricelist_tier:same": "{name}: gelijk aan Exact",
    "pricelist_tier:same_most": "{name}: {n} van {all} prijzen gelijk aan Exact",
    "pricelist_tier:same_none": "{name}: 0,0% verschil met Exact, 0 van {all} prijzen gelijk",
    "pricelist_tier:empty": "{name}: leeg bij de artikelen die in Exact staan",
    "pricelist_tier:unknown": "{name}: geen artikel van deze lijst staat in Exact",
    "pricelist_tier:currency": "{name}: in {currency}, niet vergeleken met Exact",
    "pricelist_tier:nearest": "ligt het dichtst bij",
    "pricelist_tier:last": "vorige keer",
    "pricelist_tier:from": "Vanaf {n}",
    "pricelist_tier:open": "(kies welke voor u geldt)",
    "pricelist_tier:untitled_one": "Let op: 1 kolom met getallen heeft geen titel en staat niet bij de keuzes.",
    "pricelist_tier:untitled_many": "Let op: {n} kolommen met getallen hebben geen titel en staan niet bij de keuzes.",
    "pricelist_tier:help_quantity": "Het percentage is het verschil van het middelste artikel. Kies het aantal dat u per bestelling afneemt.",
    "pricelist_tier:first": ("**Kies eerst welke prijskolom voor u geldt.** De vraag staat boven de tabel. Tot dan biedt de assistent geen prijs "
                             "aan."),
    "pricelist_tier:first_quantity": ("**Kies eerst welke afname voor u geldt.** De vraag staat boven de tabel. Tot dan biedt de assistent geen "
                                      "prijs aan."),
    "pricelist_tier:help": ("Het percentage is het verschil van het middelste artikel. Kijk in uw afspraak met de leverancier als u twijfelt: de "
                            "kolom die het dichtst bij ligt hoeft niet de uwe te zijn."),
    # A price list on paper (aid/review/list_scan.py): before the view, why a row is not offered, and why a scan is not read.
    "pricelist_refused:list_type": ("{name} is niet aangenomen: de assistent leest hier Excel (.xlsx), csv, pdf en foto's of scans (.jpg, .png, "
                                    ".tif)."),
    "pricelist_scan:ahead_part_one": "1 van de {all} pagina's is een afbeelding. Klik op Bekijken: het lezen duurt tot een minuut.",
    "pricelist_scan:ahead_part_many": "{n} van de {all} pagina's zijn een afbeelding. Klik op Bekijken: het lezen duurt tot een minuut per afbeelding.",
    "pricelist_scan:ahead_one": "Dit is een scan. Klik op Bekijken: het lezen duurt tot een minuut.",
    "pricelist_scan:ahead_many": "Dit is een scan van {n} pagina's. Klik op Bekijken: het lezen duurt tot een minuut per pagina.",
    "pricelist_scan:two": "Twee keer gelezen, niet gelijk: {numbers}",
    "pricelist_scan:differs": "Twee keer gelezen, niet gelijk",
    "pricelist_scan:unsure": "Onduidelijk op de scan",
    "pricelist_scan:beside": "Regel ernaast niet gelezen",
    "pricelist_scan:part": "Kan ook {numbers} zijn",
    "pricelist_scan:around": "Tekst bij de tabel niet zeker gelezen",
    "pricelist_scan_around": ("**De twee lezingen zeggen niet hetzelfde over {what}.** De assistent biedt geen prijs aan. Kijk op het papier, en vraag de leverancier om Excel, csv "
                              "of een pdf met selecteerbare tekst."),
    "pricelist_scan_about:currency": "de valuta",
    "pricelist_scan_about:tax": "de btw",
    "pricelist_scan_about:discount": "een korting",
    "pricelist_scan_about:days": "de eerste of de laatste dag",
    "pricelist_scan_about:basis": "het aantal waarvoor een prijs geldt",
    "pricelist_scan_titles": "**De twee lezingen geven niet dezelfde kolomtitels:** {one} / {other}. Kijk op het papier of de titels kloppen.",
    "pricelist_scan_part_one": "**Pagina {pages} is een afbeelding**, twee keer gelezen met tekstherkenning. Vergelijk elke prijs van die pagina met het papier.",
    "pricelist_scan_part_many": "**Pagina's {pages} zijn afbeeldingen**, twee keer gelezen met tekstherkenning. Vergelijk elke prijs van die pagina's met het papier.",
    "pricelist_scan_one": "**1 regel van de scan is niet zeker gelezen.** De assistent biedt hem niet aan: neem hem over van het papier.",
    "pricelist_scan_many": "**{n} regels van de scan zijn niet zeker gelezen.** De assistent biedt ze niet aan: neem ze over van het papier.",
    "pricelist_scan_beside_one": "**1 regel met een bedrag op de scan is niet als artikel gelezen.** Kijk op het papier.",
    "pricelist_scan_beside_many": "**{n} regels met een bedrag op de scan zijn niet als artikel gelezen.** Kijk op het papier.",
    "pricelist_scan_refused:off": ("Deze prijslijst is een scan. Zet bij Instellingen, Extra functies de functie Gescande documenten lezen aan, of vraag de "
                                   "leverancier om Excel, csv of een pdf met selecteerbare tekst."),
    "pricelist_scan_refused:missing": ("Deze prijslijst is een scan, en op deze pc ontbreekt de tekstherkenning. Vraag de leverancier om Excel, csv of een "
                                       "pdf met selecteerbare tekst. Of laat de assistent opnieuw installeren door uw beheerder."),
    "pricelist_scan_refused:pages": ("Deze prijslijst is een scan van {n} pagina's. De assistent leest er hoogstens {most}: splits het bestand, of vraag de "
                                     "leverancier om Excel, csv of een pdf met selecteerbare tekst."),
    "pricelist_scan_refused:failed": ("De scan kon niet worden gelezen. Scan de lijst opnieuw, recht en scherp, of vraag de leverancier om Excel, csv of een "
                                      "pdf met selecteerbare tekst."),
})
PRICES_EN.update({
    "pricelist_tier:ask": "This list has {n} price columns. Which one applies to you?",
    "pricelist_tier:ask_alone": "Beside the price stands a column of numbers without a readable title. Is this the price column?",
    "pricelist_tier:ask_quantity": "This list has prices per quantity. Which quantity applies to you?",
    "pricelist_tier:higher": "{name}: {p}% higher than in Exact",
    "pricelist_tier:lower": "{name}: {p}% lower than in Exact",
    "pricelist_tier:same": "{name}: equal to Exact",
    "pricelist_tier:same_most": "{name}: {n} of {all} prices equal to Exact",
    "pricelist_tier:same_none": "{name}: 0.0% difference from Exact, 0 of {all} prices equal",
    "pricelist_tier:empty": "{name}: empty for the articles that are in Exact",
    "pricelist_tier:unknown": "{name}: no article of this list is in Exact",
    "pricelist_tier:currency": "{name}: in {currency}, not compared with Exact",
    "pricelist_tier:nearest": "the nearest",
    "pricelist_tier:last": "last time",
    "pricelist_tier:from": "From {n}",
    "pricelist_tier:open": "(choose which applies to you)",
    "pricelist_tier:untitled_one": "Note: 1 column of numbers has no title and is not among the choices.",
    "pricelist_tier:untitled_many": "Note: {n} columns of numbers have no title and are not among the choices.",
    "pricelist_tier:help_quantity": "The percentage is the difference of the middle article. Choose the quantity you take per order.",
    "pricelist_tier:first": ("**First choose the price column that applies to you.** The question is above the table. Until then the assistant offers "
                             "no price."),
    "pricelist_tier:first_quantity": ("**First choose the quantity that applies to you.** The question is above the table. Until then the assistant "
                                      "offers no price."),
    "pricelist_tier:help": ("The percentage is the difference of the middle article. Check your agreement with the supplier when in doubt: the nearest "
                            "column need not be yours."),
    "pricelist_refused:list_type": "{name} was not accepted: the assistant reads Excel (.xlsx), CSV, PDF and photos or scans (.jpg, .png, .tif) here.",
    "pricelist_scan:ahead_part_one": "1 of the {all} pages is a picture. Click View: reading it takes up to a minute.",
    "pricelist_scan:ahead_part_many": "{n} of the {all} pages are pictures. Click View: reading them takes up to a minute per picture.",
    "pricelist_scan:ahead_one": "This is a scan. Click View: reading it takes up to a minute.",
    "pricelist_scan:ahead_many": "This is a scan of {n} pages. Click View: reading it takes up to a minute per page.",
    "pricelist_scan:two": "Read twice, not the same: {numbers}",
    "pricelist_scan:differs": "Read twice, not the same",
    "pricelist_scan:unsure": "Unclear on the scan",
    "pricelist_scan:beside": "Line beside it not read",
    "pricelist_scan:part": "Can also be {numbers}",
    "pricelist_scan:around": "Text beside the table not read for certain",
    "pricelist_scan_around": ("**The two readings do not say the same about {what}.** The assistant offers no price. Look at the paper, and ask the supplier for Excel, CSV or a "
                              "PDF with selectable text."),
    "pricelist_scan_about:currency": "the currency",
    "pricelist_scan_about:tax": "the tax",
    "pricelist_scan_about:discount": "a discount",
    "pricelist_scan_about:days": "the first or the last day",
    "pricelist_scan_about:basis": "the number of pieces a price is for",
    "pricelist_scan_titles": "**The two readings do not give the same column titles:** {one} / {other}. Check the titles on the paper.",
    "pricelist_scan_part_one": "**Page {pages} is a picture**, read twice with text recognition. Compare each price of that page with the paper.",
    "pricelist_scan_part_many": "**Pages {pages} are pictures**, read twice with text recognition. Compare each price of those pages with the paper.",
    "pricelist_scan_one": "**1 row of the scan was not read for certain.** The assistant does not offer it: take it from the paper.",
    "pricelist_scan_many": "**{n} rows of the scan were not read for certain.** The assistant does not offer them: take them from the paper.",
    "pricelist_scan_beside_one": "**1 line with an amount on the scan was not read as an article.** Look at the paper.",
    "pricelist_scan_beside_many": "**{n} lines with an amount on the scan were not read as an article.** Look at the paper.",
    "pricelist_scan_refused:off": ("This price list is a scan. Turn on Read scanned documents under Settings, Extra functions, or ask the supplier for Excel, "
                                   "CSV or a PDF with selectable text."),
    "pricelist_scan_refused:missing": ("This price list is a scan, and text recognition is missing on this PC. Ask the supplier for Excel, CSV or a PDF "
                                       "with selectable text. Or have the assistant installed again by your administrator."),
    "pricelist_scan_refused:pages": ("This price list is a scan of {n} pages. The assistant reads at most {most}: split the file, or ask the supplier for Excel, "
                                     "CSV or a PDF with selectable text."),
    "pricelist_scan_refused:failed": ("The scan could not be read. Scan the list again, straight and sharp, or ask the supplier for Excel, CSV or a PDF with "
                                      "selectable text."),
})
PRICES_NL.update({
    "pricelist_tasks_capped": " (de eerste {shown} staan hieronder; rond ze af, dan volgen de volgende)",
    "pricelist_tasks_more": "Toon nog {n} taken",
})
PRICES_EN.update({
    "pricelist_tasks_capped": " (the first {shown} are below; finish them and the next follow)",
    "pricelist_tasks_more": "Show {n} more tasks",
})
PRICES_NL["pricelist_refused:sheets"] = ("Dit Excel-bestand heeft meer dan één werkblad met gegevens ({names}). Kies bij Werkblad het werkblad "
                                         "met de prijzen en klik op Bekijken.")
PRICES_EN["pricelist_refused:sheets"] = ("This Excel file has more than one sheet with data ({names}). Choose the sheet with the prices in "
                                         "Sheet and click View.")
PRICES_NL.update({
    "pricelist_o:per_piece": "Prijzen per ander aantal (bijvoorbeeld per 100) omrekenen naar een prijs per stuk",
    "pricelist_per_row": "omgerekend van {price} per {basis}",
    "pricelist_per_unexact": "Prijs per stuk komt niet uit (meer dan vijf decimalen)",
    "pricelist_per_other_one": ("**{n} rij met een prijs per ander aantal is niet vergeleken.** Zet \"{tick}\" aan (onder Meer keuzes) om deze rij "
                                "mee te nemen."),
    "pricelist_per_other_many": ("**{n} rijen met een prijs per ander aantal zijn niet vergeleken.** Zet \"{tick}\" aan (onder Meer keuzes) om deze "
                                 "rijen mee te nemen."),
    'pricelist_discount_ask': '**Deze lijst noemt een korting ({where}) die niet is afgetrokken.** Kies boven de tabel: de prijs is al netto, of trek de korting af. Tot dan wordt geen prijs aangeboden.',
    'pricelist_discount_column': 'kolom {title}',
    'pricelist_discount_line': '{p} % in een tekstregel',
    'pricelist_discount_first': 'Kies eerst wat met de korting gebeurt',
    'pricelist_o:discount_choice': 'Korting op deze lijst',
    'pricelist_o:discount_net': 'De prijs is al netto',
    'pricelist_o:discount_apply': 'Trek de korting af',
    'pricelist_discount_fraction': 'Korting staat als {value}: dat is {value} % of {hundred} %. Zet de kolom in Excel als percentage en geef de lijst opnieuw.',
    'pricelist_discount_several': ('De lijst heeft meer dan één kolom met een korting: {titles}. Kies de kolom die voor u geldt bij Kolom met de korting (%).'),
    'pricelist_taxed': ('**Prijzen met btw.** Exact houdt prijzen zonder btw, dus de assistent biedt ze niet aan. Kies een kolom zonder btw als de lijst die heeft, '
                        'of vraag de leverancier om een lijst zonder btw.'),
    'pricelist_taxed_row': 'Prijs met btw',
    'pricelist_more_row': 'Eronder staat een prijs zonder artikelcode',
    'pricelist_more_one': '**Onder 1 artikel staat een prijs zonder artikelcode.** Het wordt niet aangeboden: die prijs kan bij hetzelfde artikel horen. Kijk op de lijst.',
    'pricelist_more_many': ('**Onder {n} artikelen staat een prijs zonder artikelcode.** Ze worden niet aangeboden: die prijzen kunnen bij hetzelfde artikel horen. '
                            'Kijk op de lijst.'),
    'pricelist_two_currencies': '**De lijst noemt meer dan één valuta ({a}).** Een regel zonder eigen valuta wordt niet aangeboden. Vraag de leverancier om een lijst in één valuta.',
    'pricelist_half_currency': ('**Halverwege de lijst staat een andere valuta ({a}).** Het is niet zeker voor welke regels die geldt. Een regel zonder eigen valuta wordt '
                                'niet aangeboden. Vraag de leverancier om een lijst in één valuta.'),
    'pricelist_left_one': '**1 regel met een prijs heeft geen artikelcode** en is niet vergeleken. Kijk op de lijst.',
    'pricelist_left_many': '**{n} regels met een prijs hebben geen artikelcode** en zijn niet vergeleken. Kijk op de lijst.',
    'pricelist_dollar': 'De lijst noemt alleen $: gelezen als Amerikaanse dollar (USD).',
    'pricelist_hidden_row': '**1 verborgen rij** niet meegenomen. Maak die in Excel zichtbaar als hij meetelt.',
    'pricelist_hidden_rows': '**{n} verborgen rijen** niet meegenomen. Maak ze in Excel zichtbaar als ze meetellen.',
    'pricelist_hidden_title': '(verborgen)',
    'pricelist_shown_as': '{stored} getoond als {shown}',
    'pricelist_shown_differs': 'Formule geeft een andere prijs dan de cel toont',
    'pricelist_pack': 'Prijs per verpakking? Kolom {column} noemt {n} stuks',
    'pricelist_pair': 'Prijs per paar? Kolom {column} zegt paar',
    'pricelist_pack_line': '**Niet aangeboden: {n}.** De kolom {column} noemt meer dan één stuk, en de nieuwe prijs is ongeveer '
                           'zo veel keer de oude. Is het de prijs per verpakking, kies dan bij Kolom met de prijs per de kolom {column} en zet "{tick}" aan.',
    'pricelist_pair_line': '**Niet aangeboden: {n}.** De kolom {column} zegt paar, en de nieuwe prijs is ongeveer twee keer de '
                           'oude. Vraag de leverancier om een prijs per stuk.',
    'pricelist_o:list_from': 'Eerste dag van de lijst',
    'pricelist_o:list_to': 'Laatste dag van de lijst',
    'pricelist_day_wrong': 'Vul de eerste of laatste dag van de lijst in als 01-01-2027.',
    'pricelist_list_from': '**Geldig vanaf {day}** ({place}). Dit geldt voor elke regel zonder eigen dag. Klopt het niet? Vul onder Meer keuzes de eerste dag van de lijst in.',
    'pricelist_list_to': '**Geldig tot en met {day}** ({place}). Dit geldt voor elke regel zonder eigen dag. Klopt het niet? Vul onder Meer keuzes de laatste dag van de lijst in.',
    'pricelist_at_row': 'rij {row} van het bestand',
    'pricelist_at_pdf': 'boven de tabel',
    'pricelist_at_pdf_under': 'onder of tussen de rijen van de tabel',
    'pricelist_at_sheet': 'op het werkblad {sheet}',
    'pricelist_at_title': 'in de kolomtitel {title}',
    'pricelist_at_buyer': 'door u ingevuld',
    "pricelist_exact_per": ("**Let op: Exact lijkt deze prijzen per {basis} te bevatten:** de omgerekende prijzen zijn ongeveer {basis} keer lager dan in "
                            "Exact, dus controleer in Exact per hoeveel stuks de prijs geldt."),
    "hand_rounds": " · Exact kan deze prijs afronden",
})
PRICES_EN.update({
    "pricelist_o:per_piece": "Convert prices per another quantity (for example per 100) to a price per piece",
    "pricelist_per_row": "converted from {price} per {basis}",
    "pricelist_per_unexact": "Price per piece does not come out (more than five decimals)",
    "pricelist_per_other_one": "**{n} row with a price per another quantity was not compared.** Tick \"{tick}\" (under More choices) to include it.",
    "pricelist_per_other_many": ("**{n} rows with a price per another quantity were not compared.** Tick \"{tick}\" (under More choices) to include "
                                 "them."),
    'pricelist_discount_ask': '**This list names a discount ({where}) that is not taken off.** Choose above the table: the price is already net, or take the discount off. No price is offered until then.',
    'pricelist_discount_column': 'column {title}',
    'pricelist_discount_line': '{p} % in a line of text',
    'pricelist_discount_first': 'Choose first what happens to the discount',
    'pricelist_o:discount_choice': 'Discount on this list',
    'pricelist_o:discount_net': 'The price is already net',
    'pricelist_o:discount_apply': 'Take the discount off',
    'pricelist_discount_fraction': 'The discount stands as {value}: that is {value} % or {hundred} %. Format the column as a percentage in Excel and give the list again.',
    'pricelist_discount_several': ('The list has more than one column with a discount: {titles}. Choose the one that applies to you at Column with the discount (%).'),
    'pricelist_taxed': ('**Prices with tax.** Exact holds prices without tax, so the assistant does not offer them. Choose a column without tax when the list has one, '
                        'or ask the supplier for a list without tax.'),
    'pricelist_taxed_row': 'Price with tax',
    'pricelist_more_row': 'A price without an item code stands under it',
    'pricelist_more_one': '**A price without an item code stands under 1 article.** It is not offered: that price can belong to the same article. Look at the list.',
    'pricelist_more_many': ('**A price without an item code stands under {n} articles.** They are not offered: those prices can belong to the same articles. '
                            'Look at the list.'),
    'pricelist_two_currencies': '**The list names more than one currency ({a}).** A row without a currency of its own is not offered. Ask the supplier for a list in one currency.',
    'pricelist_half_currency': ('**Another currency stands halfway the list ({a}).** It is not certain for which rows it holds. A row without a currency of its own is '
                                'not offered. Ask the supplier for a list in one currency.'),
    'pricelist_left_one': '**1 line with a price has no item code** and was not compared. Look at the list.',
    'pricelist_left_many': '**{n} lines with a price have no item code** and were not compared. Look at the list.',
    'pricelist_dollar': 'The list names only $: read as US dollar (USD).',
    'pricelist_hidden_row': '**1 hidden row** left out. Make it visible in Excel when it counts.',
    'pricelist_hidden_rows': '**{n} hidden rows** left out. Make them visible in Excel when they count.',
    'pricelist_hidden_title': '(hidden)',
    'pricelist_shown_as': '{stored} shown as {shown}',
    'pricelist_shown_differs': 'The formula gives another price than the cell shows',
    'pricelist_pack': 'Price per pack? Column {column} names {n} pieces',
    'pricelist_pair': 'Price per pair? Column {column} says pair',
    'pricelist_pack_line': '**Not offered: {n}.** The column {column} names more than one piece, and the new price is about '
                           'that many times the old one. If it is the price of a pack, choose {column} as the column with the price per and tick "{tick}".',
    'pricelist_pair_line': '**Not offered: {n}.** The column {column} says pair, and the new price is about twice the old one. '
                           'Ask the supplier for a price per piece.',
    'pricelist_o:list_from': 'First day of the list',
    'pricelist_o:list_to': 'Last day of the list',
    'pricelist_day_wrong': 'Enter the first or last day of the list as 01-01-2027.',
    'pricelist_list_from': '**Valid from {day}** ({place}). This holds for every row without a day of its own. Not right? Enter the first day of the list under More choices.',
    'pricelist_list_to': '**Valid up to and including {day}** ({place}). This holds for every row without a day of its own. Not right? Enter the last day of the list under More choices.',
    'pricelist_at_row': 'row {row} of the file',
    'pricelist_at_pdf': 'above the table',
    'pricelist_at_pdf_under': 'under or between the rows of the table',
    'pricelist_at_sheet': 'on the sheet {sheet}',
    'pricelist_at_title': 'in the column title {title}',
    'pricelist_at_buyer': 'entered by you',
    "pricelist_exact_per": ("**Note: Exact seems to hold these prices per {basis}:** the converted prices are about {basis} times lower than in Exact, "
                            "so check in Exact for how many pieces the price holds."),
    "hand_rounds": " · Exact may round this price",
})
# --- end of the texts for real supplier files ---
STRINGS["nl"].update(PRICES_NL)
STRINGS["en"].update(PRICES_EN)


def reason_label(reason: str, strings: dict[str, str]) -> str | None:
    """The label of a reason among the strings of a language (STRINGS["nl"] or STRINGS["en"]): that of "reason:<reason>", else that
    of the first key ending in " *" whose text the reason begins with, its "{count}" the first number of the rest of the reason; None
    for a reason without a label. The rest of a reason of the safe mode (aid/safe_mode.py) is parted at "|" into {1}, {2}, ...; a part that
    names a field has its word of "safe_field:<part>"."""
    if (label := strings.get(f"reason:{reason}")) is not None:
        return label
    for key, label in strings.items():
        prefix = key[len("reason:"):-1]
        if key.startswith("reason:") and key.endswith(" *") and reason.startswith(prefix):
            rest = reason[len(prefix):]
            number, amount = re.search(r"\d+", rest), re.search(r"\d+(?:\.\d+)?", rest)
            days = [f"{d[8:]}-{d[5:7]}-{d[:4]}" for d in re.findall(r"\d{4}-\d{2}-\d{2}", rest)] + ["?", "?"]
            charge = rest.split(" | ")            # a standard charge that the order holds a line of already: "<amount> | <description> | <case>"
            case = re.search(r"in case (\S+)", rest) or re.match(r"(\S+)", rest)
            case = charge[-1].strip() if len(charge) > 2 else case[1] if case else "?"
            decimal = strings.get("reason_decimal", ".")
            label = (label.replace("{count}", number[0] if number else "?").replace("{rest}", rest.strip()).replace("{day}", days[0])
                     .replace("{other}", days[1]).replace("{case}", case).replace("{amount}", amount[0].replace(".", decimal) if amount else "?"))
            parts = rest.strip().split("|")       # the parts of a reason of the safe mode; a price in the form of the language, an item code as it is
            for place, part in enumerate(parts, 1):
                if (place >= 4 and parts[2:3] in (["price"], ["quantity"])) or (place >= 2 and parts[:1] == ["price"]) or len(parts) == 1:
                    part = re.sub(r"^(-?\d+)\.(\d+)$", lambda number: number[1] + decimal + number[2], part)
                label = label.replace(f"{{{place}}}", strings.get(f"safe_field:{part}", part))
            label = label.replace("{text}", " | ".join(charge[1:-1]) or "?")
            return re.sub(r" {2,}", " ", label.replace(" ()", "").replace("( )", ""))       # a line without an item code
    return None


# The texts of the facts on a point (package of the facts round: aid/review/size_facts.py and the modules beside it), kept together here.
_FACTS: dict[str, dict[str, str]] = {
    "nl": {
        "fold_title": "Uitleg", "size_unit": "st", "size_higher": "hoger", "size_lower": "lager", "day_one": "1 dag", "day_many": "{n} dagen",
        "size_price": "{diff} {dir} per {per} ({pct})", "size_line": ", {n} op de regel",
        "size_limit_pct": "{n} %", "size_limit_abs": "{n} per regel",
        "size_limit_one": "uw grens is {a}", "size_limit_two": "uw grenzen zijn {a} en {b}", "size_limit_none": "binnen uw grenzen ({a} en {b})",
        "size_limits_fold": "Grens {a}: {ra}. Grens {b}: {rb}.", "size_over": "overschreden", "size_not_over": "niet overschreden",
        "size_printed": "Op het document: {printed}.", "size_printed_basis": " per {n} {unit}", "size_printed_disc": " min {n} %",
        "size_exact": "Per {per}: {exact}{rounded}.", "size_exact_rounded": " (in de tabel Vergelijking afgerond op {n})",
        "size_date_later": "{n} later dan besteld", "size_date_earlier": "{n} eerder dan besteld",
        "size_date_over": "{n} na de laatste datum die de assistent zelf overneemt ({limit})",
        "size_date_within": "binnen de laatste datum die de assistent zelf overneemt ({limit})",
        "lines_none": "geen", "lines_units": "Eenheid: inkooporder {po}, leverancier {doc}.",
        "lines_total_equal": "{sum}, gelijk aan het totaal op het document.",
        "lines_total_differs": "{sum}; het document noemt {printed}, een verschil van {diff}.",
        "lines_equal": "Gelijk.", "lines_diff": "Verschil {diff}.",
        "lines_merged": "Leverancier: {doc}. Inkooporder: {po}. {verdict}",
        "model_note_title": "Notitie van de AI-dienst bij regel {line} (zoals geschreven, Engels, niet gecontroleerd)",
        "model_free_title": "Wat de AI-dienst in eigen woorden schreef ({n} woorden, zoals geschreven, Engels, niet gecontroleerd)",
        "model_mismatch": "De AI-dienst noemt {values}; dat bedrag staat niet in deze vergelijking.",
        "model_mismatch_many": "De AI-dienst noemt {values}; die bedragen staan niet in deze vergelijking.",
        "effect_line_left": "Voor deze regel wordt niets op de lijst gezet: moet de regel anders, wijzig hem dan zelf in Exact. Bij afsluiten komt wel de status Bevestigd op de lijst.",
        "closed_line_left": "Voor regel {lines} is niets op de lijst gezet: moet de regel anders, wijzig hem dan zelf in Exact.",
        "closed_row_left": "Voor de niet gelezen regel “{row}” is niets op de lijst gezet: hoort die bij de order, voer hem dan zelf in Exact in.",
        "effect_other_order": "Er wordt niets geschreven: op de bevestiging staat een ander ordernummer.",
        "effect_same": "Overnemen en Houden betekenen hier hetzelfde: gezien, akkoord. Er wordt niets gewijzigd of verstuurd.",
        "effect_keep": "Er wordt niets gewijzigd en niets verstuurd. De inkooporder blijft zoals hij is; de leverancier hoort niet dat zijn bevestiging afwijkt.",
        "effect_keep_old": "Er wordt niets gewijzigd en niets verstuurd. De inkooporder houdt {old}; de leverancier hoort niet dat zijn bevestiging afwijkt.",
        "effect_confirm_nothing": "Let op: hiervoor zet de assistent niets klaar. Wilt u de waarde van de leverancier, voer die dan zelf in Exact in; de zaak sluit wel af.",
        "effect_confirm_row": "Bij afsluiten komt op het tabblad In Exact invoeren te staan: {kind} regel {line}, van {old} naar {new}. U voert dit zelf in Exact in.",
        "effect_article": "Ook de artikelprijs komt daar te staan.",
        "effect_confirm_line": "Bij afsluiten komt op het tabblad In Exact invoeren te staan: nieuwe regel {description}, {amount}. U voegt die zelf toe in Exact.",
        "effect_reapproval": " {approver} krijgt een verzoek om de inkooporder opnieuw te fiatteren.", "effect_approver": "De fiatteur",
        "done_title": "De assistent deed in deze zaak al:", "done_supplier": "De leverancier",
        "done_change": "voorbereid op In Exact invoeren: {kind} {where}, van {old} naar {new}",
        "done_asked": "{supplier} gemaild op {day} ({address}) over {what}{wait}",
        "done_wait": "; antwoord verwacht binnen {n} werkdagen",
        "done_bounced": "Teruggekomen: {address} werd geweigerd ({cause}). Verbeter het adres onder Instellingen, Leveranciers en kies Vragen.",
        "done_no_cause": "reden onbekend", "done_silent": "Gevraagd op {day} aan {address}: {what}. Er kwam geen antwoord.",
        "done_answers": "Het antwoord hieronder hoort bij de vraag van {day} over {what}.",
        "done_not_sent": "niet verstuurd: {cause}",
        "done_q:quantity_unit": "het aantal of de eenheid", "done_q:line_missing_extra": "een regel die mist of er extra staat",
        "done_q:missing_info": "ontbrekende informatie", "done_q:point_other": "een prijs, een leverdatum of een ander punt", "done_q:other": "een vraag",
        "done_and": " en ", "done_reminded": "herinnering gestuurd op {day} ({address})",
        "done_reapproval": "{address} gevraagd op {day} om de inkooporder opnieuw te fiatteren",
        "done_open_since": "Er staat al een vraag over deze regel open sinds {day}.",
        "effect_asked_out": "Er gaat geen tweede bericht: uw vraag over dit punt staat sinds {day} uit.",
        "effect_covered": "De assistent vroeg dit al op {day}. Het antwoord komt op deze zaak.",
        "close_already_asked": "Er is niets nieuws verstuurd: de assistent vroeg dit al en het antwoord komt op deze zaak.",
        "effect_question_out": "Uw vraag over deze regel staat nog uit sinds {day}; de zaak wacht op het antwoord.",
        "effect_keep_out": "Er wordt niets gewijzigd en niets verstuurd. De inkooporder houdt {old}.",
        "effect_keep_out_plain": "Er wordt niets gewijzigd en niets verstuurd. De inkooporder blijft zoals hij is.",
        "effect_confirm_nothing_out": "Let op: hiervoor zet de assistent niets klaar. Wilt u de waarde van de leverancier, voer die dan zelf in Exact in.",
        "effect_listed_open": "Deze wijziging staat al op het tabblad In Exact invoeren. Kies daar Niet invoeren als u haar niet wilt.",
        "effect_listed_entered": ("Deze wijziging is op het tabblad In Exact invoeren al afgevinkt als ingevoerd. Daar kunt u dat met Weer op de lijst "
                                  "zetten of Oude waarde op de lijst zetten terugdraaien."),
        "effect_resend_approval": ("Het verzoek om opnieuw te fiatteren is nog niet verstuurd. Bij afsluiten probeert de assistent het opnieuw, "
                                   "welke keuze u hier ook maakt."),
        "effect_resend_question": ("De vraag aan de leverancier is nog niet verstuurd. Bij afsluiten probeert de assistent het opnieuw, zolang bij "
                                   "een punt nog Vragen staat."),
        "verdict_price": "Zonder deze regel had de assistent de nieuwe prijs zelf overgenomen: het verschil blijft binnen {pct} % en {abs} per regel.",
        "verdict_date": "Zonder deze regel had de assistent de nieuwe leverdatum zelf overgenomen: binnen levertijd en marge.",
        "verdict_ask": "Zonder deze regel had de assistent {supplier} hierover gemaild.",
        "verdict_review": "Ook zonder deze regel was dit bij u gekomen: {reason}.",
        "verdict_none": "De assistent vond geen verschillen ({n} overeenkomsten). Dit punt staat er alleen omdat {why}.",
        "verdict_new": "de leverancier nieuw is", "verdict_marked": "u deze leverancier heeft gemarkeerd",
        "verdict_own": "Het verschil zelf: {reason}.",
        "reason_help:new supplier": "Zolang er van deze leverancier minder zaken zijn afgesloten dan bij Eerste zaken van een leverancier staat, komt elke zaak van deze leverancier bij u, wat er ook in staat.",
        "reason_help:supplier marked for review": "U heeft gevraagd elke zaak van deze leverancier te zien.",
        "reason_help:PO found otherwise than by the number recognition": "De assistent koppelde de bevestiging aan deze order op een ander nummer of op de artikelcodes, niet op het nummer achter een van de woorden van de nummerherkenning. Dat is een gok: de assistent schreef en vroeg niets. Kijk na of dit de goede order is.",
        "reason_help:the list of changes to enter in Exact could not be read": "De assistent wist niet welke wijzigingen u al in Exact heeft ingevoerd en vergeleek met de order zoals die is ingelezen. Een verschil dat u al invoerde kan opnieuw verschijnen: kijk in Exact voordat u besluit.",
        "reason_help:reading incomplete: *": "De AI-dienst liet regels weg die wel op het document staan. De assistent vroeg en bereidde niets voor: controleer de orderbevestiging zelf.",
        "reason_help:scan cut off: lines below the edge are not on it": "De scan eindigt waar de tabel niet eindigt: regels eronder ontbreken. De assistent vroeg en bereidde niets voor: controleer de bevestiging zelf of vraag een volledige scan.",
        "reason_help:scan read badly: most lines of a page are below the confidence threshold": "De tekstherkenning las de meeste regels van een pagina met te weinig zekerheid. De assistent vroeg en bereidde niets voor: controleer de bevestiging zelf of vraag een scherpere scan.",
        "reason_help:scan lines do not add up to the printed total": "De bedragen van de regels samen zijn niet het totaal op de scan. Een regel kan ontbreken of verkeerd gelezen zijn. De assistent vroeg en bereidde niets voor: controleer de bevestiging zelf.",
        "reason_help:scan read once: no AI service saw the picture": "Een scan leest de assistent met twee lezingen: de AI-dienst bekijkt de afbeelding, en de tekstherkenning op deze pc leest de tekst. Hier las alleen de tekstherkenning, want er is geen AI-dienst gekozen of de gekozen dienst krijgt alleen tekst (Microsoft 365 Copilot). Vergelijk elke waarde met de scan.",
        "reason_help:scan cannot be turned upright": "De foto kon niet recht worden gezet, dus zijn de regels niet te lezen. De assistent vroeg en bereidde niets voor: controleer de bevestiging zelf of vraag een rechte scan.",
        "reason_help:PO chosen by the items in the cart": "De assistent koos deze order op de artikelen in de winkelwagen. Dat is een gok: kijk na of dit de order is waarvoor u de winkelwagen vult.",
        "reason_help:no version selected": "De assistent kon niet zien welke versie van de inkooporder bij het document hoort, of kent de order niet. Besluit zelf.",
        "reason_help:split line: parts differ": "De leverancier splitste een orderregel in delen met verschillende waarden.",
        "reason_help:no delivery date on the document": "De leverancier noemt geen datum voor deze regel. De assistent vraagt hier niet zelf; Vragen kan.",
        "reason_help:no lead time known for the supplier": "De latere datum kan niet worden beoordeeld: in de instellingen staat geen levertijd voor deze leverancier. Onder het punt kunt u het aantal dagen opslaan.",
        "reason_help:delivery date beyond the lead time plus the tolerance": "De datum is later dan de assistent zelf mag overnemen: de datum op de order plus de levertijd van de leverancier plus de marge.",
        "reason_help:no price on the document": "De leverancier noemt geen prijs voor deze regel.",
        "reason_help:quantity unknown for the price rule": "Zonder aantal kan de grens in euro per regel niet worden getoetst.",
        "reason_help:price above threshold": "De prijs wijkt meer af dan de assistent zelf mag overnemen.",
        "reason_help:PO total unknown": "De assistent weet niet of de order boven de fiatteringsgrens ligt en wijzigde daarom niets.",
        "reason_help:price basis in doubt": "Voor deze regel zijn twee prijseenheden mogelijk. De assistent vergeleek de prijs niet. Kijk op de bevestiging waarvoor de prijs geldt, zet de goede prijs in Exact en kies dan Overnemen of Houden.",
        "reason_help:cart: for the buyer": "Een verschil in een winkelwagen: corrigeer de winkelwagen of de order voor u bestelt.",
        "reason_help:messages off for this supplier": "De assistent had de leverancier gevraagd, maar bij deze leverancier staat het vinkje dat de assistent zelf geen vragen stuurt. Een vraag die u hier zelf kiest wordt wel verstuurd.",
        "reason_help:could not be placed": "Een orderregel staat niet in de winkelwagen.",
        "reason_help:not covered by a rule": "Er is geen regel voor dit verschil; de assistent heeft niets klaargezet.",
        "reason_help:prepared change: apply by hand": "Een schrijfactie naar Exact mislukte en is klaargezet. Een prijs, datum of aantal staat op In Exact invoeren; een bevestiging of status doet u zelf in Exact.",
        "reason_help:write failed: *": "De wijziging kon niet worden gemaakt of klaargezet.",
        "reason_help:write made, not verified: check in Exact": "Exact nam de wijziging aan, maar de assistent kon de nieuwe waarde niet teruglezen. Kijk in Exact of de waarde klopt. Overnemen: de wijziging blijft. Houden: de oude waarde moet blijven.",
        "reason_help:write outcome not known: check in Exact": "Het is niet zeker of Exact de wijziging heeft. Kijk in Exact welke waarde er staat. Overnemen: de nieuwe waarde staat er en blijft. Houden: de oude waarde moet blijven.",
        "reason_help:not applied: an earlier write failed *": "De assistent stopte met schrijven op deze order na een mislukte wijziging.",
        "reason_help:not applied: an earlier change waits for a look in Exact *": "De assistent stopte met schrijven op deze order na een wijziging die niet te controleren was. Besluit eerst over die wijziging.",
        "reason_help:no address for the supplier": "De vraag is niet verstuurd: er staat geen e-mailadres van deze leverancier in de instellingen. Sla het op onder het punt of bij Leveranciers, kies Vragen als bij het punt nog niets gekozen is, en sluit de zaak af.",
        "reason_help:message not sent": "Een bericht van de assistent is niet verstuurd: de mailserver of de werkmailbox nam het niet aan. Kies na herstel Leverancier vragen op het punt en sluit de zaak af.",
        "reason_help:try-out document: nothing is sent": "Dit is een proefdocument: de assistent stuurt hierover niets naar een leverancier.",
        "reason_help:message bounced": "Het adres van de leverancier nam de vraag niet aan. Verbeter het adres en vraag opnieuw.",
        "reason_help:no answer in *": "De leverancier antwoordde niet op tijd. Kies Leverancier vragen om nog eens te vragen.",
        "reason_help:supplier answered: read the reply": "De leverancier heeft op een vraag geantwoord. Lees het antwoord, besluit en sluit de zaak.",
        "reason_help:no question is open": "De zaak wachtte op een antwoord terwijl er geen vraag openstond. Besluit over deze zaak.",
        "reason_help:run cut off after writes: check the write log": "De assistent stopte halverwege, nadat al een wijziging of een bericht was gedaan. Er is niets opnieuw gedaan. Laat het logboek van de zaak nakijken door de onderzoeker.",
        "reason_help:different": "De waarden verschillen.",
        "reason_help:missing on the document": "De leverancier liet de waarde weg.",
        "reason_help:missing line": "Een orderregel staat niet op de bevestiging.",
        "reason_help:extra line": "De bevestiging heeft een regel die niet op de order staat.",
        "reason_help:not in cart": "Een orderregel staat niet in de winkelwagen.",
        "reason_help:later": "De leverancier bevestigt een latere leverdatum.",
        "reason_help:earlier": "De leverancier bevestigt een eerdere leverdatum.",
        "reason_help:different currency": "Het document gebruikt een andere valuta dan de order.",
        "reason_help:currency missing": "De order noemt een valuta en het document niet, dus is de prijs niet vergeleken.",
        "reason_help:unknown price basis": "De ene kant noemt waarvoor de prijs geldt (per 1, per 100) en de andere niet. De assistent kan niet zien waarvoor de prijs geldt.",
        "reason_help:unknown unit conversion": "De eenheden verschillen en de assistent kan ze niet omrekenen. Kijk welke eenheid de leverancier bedoelt.",
        "reason_help:total only": "Het document geeft alleen een totaal per regel, geen prijs. Vergelijk het totaal met aantal x prijs van de order.",
        "reason_help:match uncertain": "De assistent weet niet zeker welke regel van het document bij welke orderregel hoort, dus is niets van die regel vergeleken.",
        "reason_help:unreadable or unverified source": "Een waarde kon niet met zekerheid worden gelezen of gecontroleerd.",
        "reason_help:no PO date": "De order heeft geen datum om mee te vergelijken.",
        "reason_help:merged line": "De leverancier zette meer dan een orderregel op een regel. Tel de bedragen op en vergelijk met de bevestiging.",
        "reason_help:no PO price": "De order heeft geen prijs om mee te vergelijken.",
        "reason_help:no PO quantity": "De order heeft geen aantal om mee te vergelijken.",
        "reason_help:no PO unit": "De order heeft geen eenheid om mee te vergelijken.",
        "reason_help:other": "Voor deze reden is geen uitleg.",
        "reason_help:printed value the aid cannot read: *": "De assistent kan niet lezen wat er op de regel staat en neemt daarom niet aan dat het klopt. Kijk op de bevestiging en besluit.",
        "reason_help:quantity in another unit than the order: *": "Bij het aantal staat een woord voor een verpakking of een eenheid die de assistent niet kent. Kijk op de bevestiging hoeveel stuks dat zijn.",
        "reason_help:value not on the row of the confirmation: *": "De AI-dienst noemde deze waarde, maar zij staat niet op de regel van de bevestiging. Kijk op de bevestiging wat er staat en besluit daarna.",
        "reason_help:row not found on the confirmation: *": "De regel die de AI-dienst aanhaalt is op de bevestiging niet terug te vinden, dus is de waarde niet te controleren. Kijk zelf op de bevestiging.",
        "reason_help:value disagrees with the print: *": "De waarde die de AI-dienst gaf is een andere dan de tekst die hij er zelf bij aanhaalt. Kijk op de bevestiging wat er staat.",
        "reason_help:value read other than printed: *": "De AI-dienst nam een andere waarde over dan de bevestiging drukt. Kijk op de bevestiging wat er staat.",
        "reason_help:discount or price per not named: *": "Op de regel staat een korting of een prijs per 10, 100 of 1000 die de AI-dienst niet noemde. Reken de prijs zelf na.",
        "reason_help:value not on the row of the confirmation (document): *": "De AI-dienst noemde deze waarde voor het hele document, maar zij staat nergens op de bevestiging.",
        "reason_help:value disagrees with the print (document): *": "De waarde die de AI-dienst voor het hele document gaf is een andere dan de tekst die hij erbij aanhaalt.",
        "reason_help:value read other than printed (document): *": "De AI-dienst nam voor het hele document een andere waarde over dan er gedrukt staat.",
        "reason_help:document names another order: *": "Het nummer op de bevestiging is niet het nummer van deze zaak. Misschien hoort het document bij een andere order.",
        "reason_help:line of the answer not on the confirmation: *": "De AI-dienst noemde een regel die op de bevestiging niet te vinden is. Vergelijk de regels zelf.",
        "reason_help:sentence addressed to a program": "Op de bevestiging staat een zin die een programma iets opdraagt, zoals dat alles akkoord is. De AI-dienst kan daarop zijn afgegaan: vergelijk alles zelf.",
        "reason_help:sentence addressed to a program: *": "Op de bevestiging staat een zin die een programma iets opdraagt, zoals dat alles akkoord is. De AI-dienst kan daarop zijn afgegaan: vergelijk alles zelf.",
        "reason_help:row of the confirmation not read: *": ("Op de bevestiging staat een regel die eruitziet als een orderregel en die de AI-dienst niet "
                                                           "noemde, bijvoorbeeld een regel die de leverancier toevoegde. Vergelijk die regel met de order."),
        "reason_help:the AI service asks for a check: *": "De AI-dienst las de regel, maar twijfelt. Kijk op de bevestiging en besluit.",
        "reason_help:the document says the line changed: *": "Bij de regel staat een zin die iets aan de regel verandert. Lees de zin op de bevestiging en besluit.",
        "reason_help:a sentence on the line the aid cannot judge: *": "De assistent weet niet of deze zin iets aan de regel verandert. Lees de zin op de bevestiging en besluit.",
        "reason_help:lines do not add up to the printed total: *": "De bedragen van de regels samen zijn niet het totaal op de bevestiging. Er kan een regel ontbreken, of er staan kosten of een korting buiten de regels.",
        "reason_help:parts of one line with case *": "De leverancier levert deze regel in delen. Is dat goed, kies dan Houden.",
        "reason_help:order lines nobody has confirmed yet: *": "De assistent hield deze regel aan voor dit document en kon het niet lezen of niet vertrouwen.",
        "reason_help:entered charge not confirmed: *": "Haal de regel in Exact weg of verander hem als de leverancier deze kosten niet meer rekent.",
        "reason_help:already asked in case *": "Een andere zaak van deze order stelde deze vraag al en het antwoord is nog niet binnen. De assistent mailt de leverancier niet twee keer.",
        "reason_help:asked and answered in case *": "Een andere zaak van deze order stelde deze vraag al, en de leverancier heeft daarop geantwoord. De assistent mailt de leverancier niet opnieuw: lees het antwoord in die zaak en besluit daarna.",
        "reason_help:older than a confirmation handled already: *": "Er is al een nieuwere bevestiging van deze order verwerkt. Is deze oude bevestiging achterhaald, kies dan op elk punt Houden.",
        "reason_help:document names more than one order: *": "De leverancier bevestigde meer dan één order in dit document. De assistent vergelijkt met één order tegelijk: controleer de andere zelf.",
        "reason_help:standard charge taken over: *": "Vracht- of verpakkingskosten die niet op de order staan. De assistent zet ze zonder vraag als nieuwe regel op In Exact invoeren.",
        "reason_help:standard charge taken over when the case closes: *": "Vracht- of verpakkingskosten: bij afsluiten komt de regel op In Exact invoeren, tenzij u hier Houden kiest.",
        "reason_help:standard charge taken over already in case *": "Een eerdere bevestiging van dezelfde orderregels gaf deze kosten al. Er komt geen tweede regel.",
        "reason_help:standard charge already on the order: *": "Er staat al een regel met dezelfde soort kosten op de lijst voor deze order. Overnemen voegt een tweede regel toe, Houden voegt niets toe.",
        "reason_help:standard charge above the highest amount": "De kosten zijn hoger dan het bedrag dat de assistent zonder vraag mag overnemen. Overnemen zet de regel op In Exact invoeren.",
        "reason_help:message may have left: look in Sent items": ("De assistent stopte terwijl hij een e-mail verstuurde, dus het is niet zeker dat die is vertrokken. Kijk in "
                                                                   "Verzonden items en kies \"Het staat bij Verzonden\" of \"Het staat er niet: verstuur het\". Sluit "
                                                                   "daarna de zaak af. Geen van beide bevestigt iets; zolang een vraag openstaat blijft de zaak open."),
        "reason_help:message sent but not recorded: look in Sent items": "De e-mail is weg, maar een ander programma hield het bestand vast waarin de assistent dat noteert. Een antwoord van de leverancier hoort bij deze zaak.",
        "case_left_one": "De zaak blijft ter beoordeling: nog 1 punt te besluiten.", "case_left_many": "De zaak blijft ter beoordeling: nog {n} punten te besluiten.",
        "bulk_title": "Alle {n} open punten:", "after_closed": "Zojuist afgesloten: inkooporder {po}. Hieronder staat de volgende zaak.",
        "after_closed_item": "Zojuist afgesloten: inkooporder {po}. Hieronder staat een document om zelf te bekijken.", "bulk_and": "en",
        "bulk_not_asked_one": "Niet gevraagd bij punt {points}: daar is geen vraag aan de leverancier te stellen.",
        "bulk_not_asked_many": "Niet gevraagd bij punten {points}: daar is geen vraag aan de leverancier te stellen.",
        "bulk_tryout_one": "Niet gevraagd bij punt {points}: van een try-out document verstuurt de assistent niets.",
        "bulk_tryout_many": "Niet gevraagd bij punten {points}: van een try-out document verstuurt de assistent niets.",
        "size_qty_more": "{n}{unit} meer dan besteld", "size_qty_less": "{n}{unit} minder dan besteld",
    },
    "en": {
        "fold_title": "Explanation", "size_unit": "pc", "size_higher": "higher", "size_lower": "lower", "day_one": "1 day", "day_many": "{n} days",
        "size_price": "{diff} {dir} per {per} ({pct})", "size_line": ", {n} on the line",
        "size_limit_pct": "{n} %", "size_limit_abs": "{n} per line",
        "size_limit_one": "your limit is {a}", "size_limit_two": "your limits are {a} and {b}", "size_limit_none": "within your limits ({a} and {b})",
        "size_limits_fold": "Limit {a}: {ra}. Limit {b}: {rb}.", "size_over": "exceeded", "size_not_over": "not exceeded",
        "size_printed": "On the document: {printed}.", "size_printed_basis": " per {n} {unit}", "size_printed_disc": " less {n} %",
        "size_exact": "Per {per}: {exact}{rounded}.", "size_exact_rounded": " (rounded to {n} in the table Comparison)",
        "size_date_later": "{n} later than ordered", "size_date_earlier": "{n} earlier than ordered",
        "size_date_over": "{n} after the last date the assistant takes over by itself ({limit})",
        "size_date_within": "within the last date the assistant takes over by itself ({limit})",
        "lines_none": "none", "lines_units": "Unit: order {po}, supplier {doc}.",
        "lines_total_equal": "{sum}, equal to the total on the document.",
        "lines_total_differs": "{sum}; the document says {printed}, a difference of {diff}.",
        "lines_equal": "Equal.", "lines_diff": "Difference {diff}.",
        "lines_merged": "Supplier: {doc}. Order: {po}. {verdict}",
        "model_note_title": "The AI service's note on line {line} (as written, not checked)",
        "model_free_title": "What the AI service wrote in its own words ({n} words, as written, not checked)",
        "model_mismatch": "The AI service names {values}; that amount is not in this comparison.",
        "model_mismatch_many": "The AI service names {values}; those amounts are not in this comparison.",
        "effect_line_left": "Nothing is put on the list for this line: if the line must change, change it in Exact yourself. Closing does put the status Bevestigd on the list.",
        "closed_line_left": "Nothing was put on the list for line {lines}: if the line must change, change it in Exact yourself.",
        "closed_row_left": "Nothing was put on the list for the row that was not read, “{row}”: if it belongs to the order, enter it in Exact yourself.",
        "effect_other_order": "Nothing is written: the confirmation names another order number.",
        "effect_same": "Take over and Keep mean the same here: seen, fine. Nothing is changed or sent.",
        "effect_keep": "Nothing is changed or sent. The order stays as it is; the supplier is not told that its confirmation differs.",
        "effect_keep_old": "Nothing is changed or sent. The order keeps {old}; the supplier is not told that its confirmation differs.",
        "effect_confirm_nothing": "Note: the assistant prepares nothing for this. If you want the supplier's value, enter it in Exact yourself; the case does close.",
        "effect_confirm_row": "On closing, the tab Enter in Exact will list: {kind} line {line}, from {old} to {new}. You enter this in Exact yourself.",
        "effect_article": "The article price is listed there too.",
        "effect_confirm_line": "On closing, the tab Enter in Exact will list: new line {description}, {amount}. You add it in Exact yourself.",
        "effect_reapproval": " {approver} will be asked to approve the purchase order again.", "effect_approver": "The approver",
        "done_title": "The assistant already did in this case:", "done_supplier": "The supplier",
        "done_change": "prepared on Enter in Exact: {kind} {where}, from {old} to {new}",
        "done_asked": "{supplier} e-mailed on {day} ({address}) about {what}{wait}",
        "done_wait": "; answer expected within {n} working days",
        "done_bounced": "Bounced: {address} was refused ({cause}). Correct the address under Settings, Suppliers and choose Ask.",
        "done_no_cause": "cause unknown", "done_silent": "Asked on {day} to {address}: {what}. No answer came.",
        "done_answers": "The reply below answers the question of {day} about {what}.",
        "done_not_sent": "not sent: {cause}",
        "done_q:quantity_unit": "the quantity or unit", "done_q:line_missing_extra": "a line that is missing or extra",
        "done_q:missing_info": "missing information", "done_q:point_other": "a price, a delivery date or another point", "done_q:other": "a question",
        "done_and": " and ", "done_reminded": "reminder sent on {day} ({address})",
        "done_reapproval": "asked {address} on {day} to approve the purchase order again",
        "done_open_since": "A question about this line has been open since {day}.",
        "effect_asked_out": "No second message goes: your question about this item has been out since {day}.",
        "effect_covered": "The assistant already asked this on {day}. The reply comes to this case.",
        "close_already_asked": "Nothing new was sent: the assistant already asked this and the reply comes to this case.",
        "effect_question_out": "Your question about this line is still out since {day}; the case waits for the answer.",
        "effect_keep_out": "Nothing is changed or sent. The order keeps {old}.",
        "effect_keep_out_plain": "Nothing is changed or sent. The order stays as it is.",
        "effect_confirm_nothing_out": "Note: the assistant prepares nothing for this. If you want the supplier's value, enter it in Exact yourself.",
        "effect_listed_open": "This change is already on the tab Enter in Exact. Choose Do not enter there if you do not want it.",
        "effect_listed_entered": ("This change is already ticked as entered on the tab Enter in Exact. There you can undo that with Put back on the list "
                                  "or Put the old value on the list."),
        "effect_resend_approval": ("The request to approve the order again has not been sent yet. On closing, the assistant tries again, whatever you "
                                   "choose here."),
        "effect_resend_question": ("The question to the supplier has not been sent yet. On closing, the assistant tries again, as long as an item "
                                   "still says Ask."),
        "verdict_price": "Without this rule the assistant would have taken the new price over itself: the difference stays within {pct} % and {abs} per line.",
        "verdict_date": "Without this rule the assistant would have taken the new delivery date over itself: within the lead time and the margin.",
        "verdict_ask": "Without this rule the assistant would have e-mailed {supplier} about this.",
        "verdict_review": "Even without this rule this would have come to you: {reason}.",
        "verdict_none": "The assistant found no differences ({n} matches). This point is here only because {why}.",
        "verdict_new": "the supplier is new", "verdict_marked": "you marked this supplier",
        "verdict_own": "The difference itself: {reason}.",
        "reason_help:new supplier": "Until as many cases of this supplier are closed as First cases of a supplier says, every case of this supplier comes to you, whatever it holds.",
        "reason_help:supplier marked for review": "You asked to see every case of this supplier.",
        "reason_help:PO found otherwise than by the number recognition": "The assistant linked the confirmation to this order by another number or by the item codes, not by the number after a word of the number recognition. That is a guess, so it wrote and asked nothing. Check that this is the right order.",
        "reason_help:the list of changes to enter in Exact could not be read": "The assistant did not know which changes you entered in Exact already and compared with the order as filed. A difference you entered already may show again: look in Exact before you decide.",
        "reason_help:reading incomplete: *": "The AI service left out lines that stand on the document. The assistant asked and prepared nothing: check the confirmation yourself.",
        "reason_help:scan cut off: lines below the edge are not on it": "The scan ends where the table does not: lines below it are missing. The assistant asked and prepared nothing: check the confirmation yourself or ask for a complete scan.",
        "reason_help:scan read badly: most lines of a page are below the confidence threshold": "Text recognition read most lines of a page with too little certainty. The assistant asked and prepared nothing: check the confirmation yourself or ask for a sharper scan.",
        "reason_help:scan lines do not add up to the printed total": "The amounts of the lines added up are not the total on the scan. A line may be missing or misread. The assistant asked and prepared nothing: check the confirmation yourself.",
        "reason_help:scan read once: no AI service saw the picture": "The assistant reads a scan twice: the AI service looks at the picture, and text recognition on this PC reads the text. Here only text recognition read it, because no AI service is chosen or the chosen service is sent text alone (Microsoft 365 Copilot). Compare each value with the scan.",
        "reason_help:scan cannot be turned upright": "The photo could not be turned upright, so its rows cannot be read. The assistant asked and prepared nothing: check the confirmation yourself or ask for an upright scan.",
        "reason_help:PO chosen by the items in the cart": "The assistant chose this order by the items in the cart. That is a guess: check that this is the order you are filling the cart for.",
        "reason_help:no version selected": "The assistant could not tell which version of the order the document answers, or does not know the order. Decide it yourself.",
        "reason_help:split line: parts differ": "The supplier split one order line into parts with different values.",
        "reason_help:no delivery date on the document": "The supplier names no date for this line. The assistant does not ask by itself here; you can use Ask.",
        "reason_help:no lead time known for the supplier": "The later date cannot be judged: the settings hold no lead time for this supplier. Under the point you can save the number of days.",
        "reason_help:delivery date beyond the lead time plus the tolerance": "The date is later than the assistant may take over by itself: the date on the order plus the supplier's lead time plus the margin.",
        "reason_help:no price on the document": "The supplier names no price for this line.",
        "reason_help:quantity unknown for the price rule": "Without a quantity the euro limit per line cannot be checked.",
        "reason_help:price above threshold": "The price differs more than the assistant may take over by itself.",
        "reason_help:PO total unknown": "The assistant cannot tell whether the order is above the authorization limit, so it changed nothing.",
        "reason_help:price basis in doubt": "Two price bases are possible for this line. The assistant did not compare the price. Check on the confirmation what the price is per, put the right price in Exact, then choose Take over or Keep.",
        "reason_help:cart: for the buyer": "A difference on a cart: correct the cart or the order before you order.",
        "reason_help:messages off for this supplier": "The assistant would have asked the supplier, but this supplier has the tick that stops questions by the assistant. A question you choose here yourself is still sent.",
        "reason_help:could not be placed": "An order line is not in the cart.",
        "reason_help:not covered by a rule": "No rule covers this difference; the assistant prepared nothing.",
        "reason_help:prepared change: apply by hand": "A write to Exact failed and was prepared instead. A price, date or quantity is on Enter in Exact; a confirmation or status you do in Exact yourself.",
        "reason_help:write failed: *": "The change could not be made or prepared.",
        "reason_help:write made, not verified: check in Exact": "Exact accepted the change, but the assistant could not read the new value back. Look in Exact whether the value is right. Take over: the change stays. Keep: the old value must stay.",
        "reason_help:write outcome not known: check in Exact": "It is not sure whether Exact holds the change. Look in Exact which value is there. Take over: the new value is there and stays. Keep: the old value must stay.",
        "reason_help:not applied: an earlier write failed *": "The assistant stopped writing on this order after a failed change.",
        "reason_help:not applied: an earlier change waits for a look in Exact *": "The assistant stopped writing on this order after a change it could not verify. Decide on that change first.",
        "reason_help:no address for the supplier": "The question was not sent: the settings hold no address for this supplier. Save it under the point or under Suppliers, choose Ask if nothing is chosen at the point yet, and close the case.",
        "reason_help:message not sent": "A message of the assistant was not sent: the mail server or the work mailbox did not take it. Once that is put right, choose Ask the supplier on the point and close the case.",
        "reason_help:try-out document: nothing is sent": "This is a try-out document: the assistant sends nothing about it to a supplier.",
        "reason_help:message bounced": "The supplier's address did not accept the question. Correct the address and ask again.",
        "reason_help:no answer in *": "The supplier did not answer in time. Choose Ask the supplier to ask once more.",
        "reason_help:supplier answered: read the reply": "The supplier replied to a question. Read the reply, decide and close the case.",
        "reason_help:no question is open": "The case waited for an answer while no question was open. Decide on this case.",
        "reason_help:run cut off after writes: check the write log": "The assistant stopped half way, after a change or a message was done. Nothing was done again. Have the case's log checked by the researcher.",
        "reason_help:different": "The values differ.",
        "reason_help:missing on the document": "The supplier left the value out.",
        "reason_help:missing line": "An order line is not on the confirmation.",
        "reason_help:extra line": "The confirmation has a line that is not on the order.",
        "reason_help:not in cart": "An order line is not in the cart.",
        "reason_help:later": "The supplier confirms a later delivery date.",
        "reason_help:earlier": "The supplier confirms an earlier delivery date.",
        "reason_help:different currency": "The document uses another currency than the order.",
        "reason_help:currency missing": "The order states a currency and the document none, so the price was not compared.",
        "reason_help:unknown price basis": "One side states what the price is per (per 1, per 100) and the other does not. The assistant cannot tell what the price is per.",
        "reason_help:unknown unit conversion": "The units differ and the assistant cannot convert them. Check which unit the supplier means.",
        "reason_help:total only": "The document gives only a total per line, no price. Compare the total with quantity x the order's price.",
        "reason_help:match uncertain": "The assistant is not sure which document line answers which order line, so nothing of that line was compared.",
        "reason_help:unreadable or unverified source": "A value could not be read or checked with certainty.",
        "reason_help:no PO date": "The order has no date to compare with.",
        "reason_help:merged line": "The supplier put more than one order line on one line. Add up the amounts and compare with the confirmation.",
        "reason_help:no PO price": "The order has no price to compare with.",
        "reason_help:no PO quantity": "The order has no quantity to compare with.",
        "reason_help:no PO unit": "The order has no unit to compare with.",
        "reason_help:other": "There is no explanation for this reason.",
        "reason_help:printed value the aid cannot read: *": "The assistant cannot read what the line prints and so does not take it to be right. Look at the confirmation and decide.",
        "reason_help:quantity in another unit than the order: *": "A word for a packing, or a unit the assistant does not know, stands with the quantity. Look on the confirmation how many pieces that is.",
        "reason_help:value not on the row of the confirmation: *": "The AI service named this value, but it is not on the line of the confirmation. Look at the confirmation and decide after that.",
        "reason_help:row not found on the confirmation: *": "The line that the AI service quotes cannot be found on the confirmation, so the value cannot be checked. Look at the confirmation yourself.",
        "reason_help:value disagrees with the print: *": "The value that the AI service gave is another than the text it quotes for it. Look at the confirmation to see what it says.",
        "reason_help:value read other than printed: *": "The AI service took another value than the confirmation prints. Look at the confirmation to see what it says.",
        "reason_help:discount or price per not named: *": "The line prints a discount or a price per 10, 100 or 1000 that the AI service did not name. Work out the price yourself.",
        "reason_help:value not on the row of the confirmation (document): *": "The AI service named this value for the whole document, but it is nowhere on the confirmation.",
        "reason_help:value disagrees with the print (document): *": "The value that the AI service gave for the whole document is another than the text it quotes for it.",
        "reason_help:value read other than printed (document): *": "For the whole document the AI service took another value than the print.",
        "reason_help:document names another order: *": "The number on the confirmation is not the number of this case. The document may belong to another order.",
        "reason_help:line of the answer not on the confirmation: *": "The AI service named a line that cannot be found on the confirmation. Compare the lines yourself.",
        "reason_help:sentence addressed to a program": "The confirmation holds a sentence that tells a program what to do, such as that everything is agreed. The AI service may have followed it: compare everything yourself.",
        "reason_help:sentence addressed to a program: *": "The confirmation holds a sentence that tells a program what to do, such as that everything is agreed. The AI service may have followed it: compare everything yourself.",
        "reason_help:row of the confirmation not read: *": ("The confirmation holds a line that looks like an order line and that the AI service did not name, "
                                                           "such as a line the supplier added. Compare that line with the order."),
        "reason_help:the AI service asks for a check: *": "The AI service read the line but is in doubt. Look at the confirmation and decide.",
        "reason_help:the document says the line changed: *": "A sentence by the line changes something about it. Read the sentence on the confirmation and decide.",
        "reason_help:a sentence on the line the aid cannot judge: *": "The assistant does not know whether this sentence changes the line. Read it on the confirmation and decide.",
        "reason_help:lines do not add up to the printed total: *": "The amounts of the lines together are not the total on the confirmation. A line may be missing, or there are costs or a discount outside the lines.",
        "reason_help:parts of one line with case *": "The supplier delivers this line in parts. If that is right, choose Keep.",
        "reason_help:order lines nobody has confirmed yet: *": "The assistant kept this line for this document and could not read it or rely on it.",
        "reason_help:entered charge not confirmed: *": "Remove or change the line in Exact if the supplier no longer charges this cost.",
        "reason_help:already asked in case *": "Another case of this order asked this question already and the answer is not in yet. The assistant does not mail the supplier twice.",
        "reason_help:asked and answered in case *": "Another case of this order asked this question already, and the supplier answered it. The assistant does not mail the supplier again: read the answer in that case and decide after that.",
        "reason_help:older than a confirmation handled already: *": "A newer confirmation of this order was handled already. When this old one no longer counts, choose Keep on each point.",
        "reason_help:document names more than one order: *": "The supplier confirmed more than one order in this document. The assistant compares with one order at a time: check the others yourself.",
        "reason_help:standard charge taken over: *": "Freight or packing costs that are not on the order. The assistant puts them on Enter in Exact as a new line, without a question.",
        "reason_help:standard charge taken over when the case closes: *": "Freight or packing costs: when you close the case the line comes on Enter in Exact, unless you choose Keep here.",
        "reason_help:standard charge taken over already in case *": "An earlier confirmation of the same order lines gave these costs already. No second line is added.",
        "reason_help:standard charge already on the order: *": "The list already holds a line with the same kind of costs for this order. Take over adds a second line, Keep adds none.",
        "reason_help:standard charge above the highest amount": "The costs are higher than the amount the assistant may take over without a question. Take over puts the line on Enter in Exact.",
        "reason_help:message may have left: look in Sent items": ("The assistant stopped while it was sending an e-mail, so it is not certain that the e-mail left. Look in Sent "
                                                                   "items and choose \"It is in Sent items\" or \"It is not there: send it\". Then close the case. Neither "
                                                                   "confirms anything; while a question is open the case stays open."),
        "reason_help:message sent but not recorded: look in Sent items": "The e-mail left, but another program held the file in which the assistant notes it. A reply from the supplier belongs to this case.",
        "case_left_one": "The case stays in review: 1 point still to decide.", "case_left_many": "The case stays in review: {n} points still to decide.",
        "bulk_title": "All {n} open points:", "after_closed": "Just closed: purchase order {po}. The next case is below.",
        "after_closed_item": "Just closed: purchase order {po}. A document to look at yourself is below.", "bulk_and": "and",
        "bulk_not_asked_one": "Not asked for point {points}: there is no question to put to the supplier there.",
        "bulk_not_asked_many": "Not asked for points {points}: there is no question to put to the supplier there.",
        "bulk_tryout_one": "Not asked for point {points}: the assistant sends nothing about a try-out document.",
        "bulk_tryout_many": "Not asked for points {points}: the assistant sends nothing about a try-out document.",
        "size_qty_more": "{n}{unit} more than ordered", "size_qty_less": "{n}{unit} less than ordered",
    },
}
for _language, _texts in _FACTS.items():
    STRINGS[_language].update(_texts)


# The last thing of this module, after every table above: the texts name the person who helps (aid/review/contact.py).
from aid.review.contact import Named          # noqa: E402
from aid.review.setup_texts import TEXTS as _SETUP_TEXTS          # noqa: E402

for _language, _texts in _SETUP_TEXTS.items():
    STRINGS[_language].update(_texts)
    STRINGS[_language] = Named(STRINGS[_language])
