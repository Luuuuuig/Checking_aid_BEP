"""The pipeline: one case from its supplier document to its result, through every step of the aid, with its audit record.

run_case takes a case (aid/case.py) and the dependencies of the run (Deps) and goes through these steps in this order. Each step
writes its output to the case folder as steps/<nn>_<name>.json and records it in the audit record (aid/audit.py) with its seconds:

    01_po_versions    what the store gives the case's PO to be matched against (PoStore.candidates of aid/po_store.py): its PDF
                      versions, or the PO as it stands alone when that is a look from an ERP export and the case is a cart or the PO
                      has no PDF version; none when the PO number is unknown
    02_template_first written only when the option template_first applies (see "Known layouts first" below): which reader read
                      the document, the template that was tried and why its reading was dropped
    02_template_after_failure written only when the setting templates_after_service_failure applies (see "Templates after a
                      failure of the service" below): the failure of the AI service, the template that was tried and who read the document
    02_completeness   written only when a reading by an AI service left out lines that stand on the document (see "An incomplete
                      reading" below): the readings of the document, with what each left out and its tokens
    02_cut_off        written only when the setting scan_reading is on and the page of a scan is cut off at its bottom edge (see "A scan
                      cut off at its edge" below): the lowest item line of the page and the room under it
    02_read_badly     written only when the setting scan_reading is on and a page of a scan is read badly (see "More nets of a scan"
                      below): the page, its lines, those read below the confidence threshold and the lowest confidence
    02_total_disagrees written only when the setting scan_reading is on and the lines of a scan do not add up to the total it prints
                      (see "More nets of a scan"): the sum, the tax, the difference, the amount of each line and each total
    02_not_upright    written only when the setting scan_reading is on and a photo cannot be turned upright (see "More nets of a scan"):
                      the page, how it was turned and how its rows slope
    02_read_document  the supplier's document, the first input file of the case, as deps.reader reads it, the price basis of each
                      line of a confirmation settled (see "The price basis" below) and, with the setting pack_size_conversion on, its
                      pack sizes (see "The pack size" below)
    03_version        the version the document answers (aid/versioning.py), among those of step 01. A cart is checked against the PO
                      as it stands: the last of step 01, the latest PDF version or the look from the export
    03_entered        written only when it has something to say: the values entered in Exact that took the place of the selected
                      version's own (see "Entered values" below), or that the list of them could not be read
    04_combined       written only when the setting combined_lines is on and a line of the confirmation states the sum of the quantities of
                      several lines of the selected version for one article, which is then split into one part for each of those lines
                      (see "Two order lines confirmed as one line" below): each such line and its parts with the order lines they answer
    04_match          the line pairs (aid/matching.py), with the selected version as Exact holds it by step 03_entered
                      and, for a confirmation, with each free-text PO line that those rules left unanswered paired with the
                      document line that the decider says answers it in the supplier's own words (aid/own_words.py)
    05_po_basis       written only when it has something to say: the lines of the selected version that state no price basis, which
                      the comparison of a confirmation reads as per one (see "The price basis" below)
    05_pack_size      written only when it has something to say: the lines of a confirmation in packs that the comparison read in the
                      unit of their purchase order line, and the lines with a pack size that it could not (see "The pack size" below)
    05_amounts        written only when the setting proven_by_amounts is on and it has something to say: the lines that print a line total
                      and no unit price, and the transport charges, that were looked at before the comparison (see "A price proven by
                      its line total, and a transport charge" below)
    05_compare        the findings (aid/comparison.py), with the selected version as their version
    06_route          the context of the case and the actions (aid/routing.py), each action also a decision in the audit
    07_execute        the actions carried out, in their order
    08_result         the CaseResult

A case is run once. run_case refuses a case folder that holds its result already (ValueError "case already run"), because a second
run would apply its writes again, and with a mailer send its messages again, unless it is called with rerun=True. A folder without a
result whose run was cut off before its first write or message is run as a new case. One cut off after it, whose write_log.jsonl
holds an entry or whose messages/sent.jsonl exists, is not run again, since that would repeat the writes and the messages: it is
finished as review with one review item "run cut off after writes: check the write log", the entries of its write log in the
result and the audit, no write and no message, and its audit record saved.

The pipeline calls the modules and records what they give; it compares, routes and writes nothing by itself. Without a selected
version nothing is matched or compared: steps 04 and 05 hold {"skipped": "no version selected"}, the result has no findings (which
is not "no difference") and the routing hands the case to the buyer. The decider is asked through a wrapper that records each of its
answers as a call in the audit, for the version and for the lines alike, and a model decider (LlmDecider) is named as the decider's
model of the audit. A reader that returns its model's response with the Document has the call recorded, and a reading by the LLM
reader names the reader's model, with the version and the hash of its prompt. Each decision of the audit cites the settings its rule
read (RULE_SETTINGS of aid/routing.py; for R10 also those of the rule it took its writes from; and the setting of package P26 that
decided the action, when one did) and the findings the action covers, by the ids the routing gives them.

A case whose PO number was found otherwise than as the one number of the PO number pattern (case.json's po_found_by: a held number
chosen among the pattern's numbers, a held number when the pattern found none, the quick read by lines, or the runner's check again of
a case without a number; aid/sources/mailbox.py) is the aid's guess, so it goes to the buyer. Like R11, but outside the routing, one
REVIEW action of the pipeline's own rule GUESSED_RULE, "G01", covers the whole case, with the reason GUESSED_PO and every finding in the order
the routing gives them, and takes the place of the routing's actions: nothing is written or asked, and the case is in review. When
no version was selected, an action of R09 with the reason "no version selected" (NO_VERSION), as the routing makes it, follows it, so
that the buyer sees that nothing was compared and decides that item as any other. So it is for a cart whose order the pre-check
could only guess by the cart's items (aid/sources/capture.py: an order the aid is not sure of, or one that was sent already): its
action has the reason GUESSED_CART, by which the review page and the digest name that guess in its own words.

The check with the order in hand. On 7 December 2026 the owner decided to turn the reading around (aid/readers/order_check.py): a
run with a checker (Deps.checker, which the runner gives a run with an AI service) first asks the model one free question, the
order and the confirmation in hand, and then asks it to put its own answer into a form; the Document and the pairs of step 04 come
from that form. It applies to a confirmation in a PDF whose PO has exactly one stored version, which the requests give the model, but
not to the searchable copy of a scan (a first file with the record of the text recognition beside it, ocr_record of
aid/readers/ocr_text.py): a scan is read by the AI service from its picture and every value is checked by text recognition on the PC, as the
owner chose on 7 December 2026, so it is read as described below, by the reader with its values proven (package P31, the setting
scan_reading), and every other PDF goes to the checker. Step 02_order_check is then written and recorded in the audit: {"used": true, "prompt_version", "question": the text that went
out, "free_answer": the model's answer in its own words, "answer": that answer in the form}; the audit holds the two calls, and
its model of the reader is that of the check. The question and the model's own answer are also written as plain text to
order_check.txt in the case's folder, for the owner to read. When the checker raises (the service refuses a request, the form does not follow
its schema or holds no line, or anything else stops the check), the step holds {"used": false, "reason"}, and the confirmation
is read as described below, as it is
for a PO with several versions, a scan's copy, a file that is no PDF, a cart and a run without a checker, which write no such step. A
document of the check is not read again and its price basis is not settled: the model reports in the terms of the order. Nor is its pack
size settled, and the split of two order lines confirmed as one line (below) is not made on it, since the model converts packs and divides
a combined line over its order lines itself and the ids of its lines are those its pairs name; its pairs are not paired again in the
supplier's own words (pair_own_words) either. The steps after the pairs, the conversion by the pack size and the check of a line total and
of a transport charge (below), are the same for it as for any reading: they find the lines of its pairs by their ids, and the first finds
nothing to convert on lines that are already in the unit of the order.

A scan cut off at its edge (package P31, Task 15; the setting scan_reading of aid/settings.py). A scan can end where its picture ends and
not where its table does: a sheet that the scanner cut short, a photo whose frame stopped in the middle of the table. The lines under the
edge are then not on the document, and the comparison would find the order lines for them unmatched and the rules would ask the supplier
about "a line missing" that the supplier did confirm (rule R07). With the setting on, and the first file of a confirmation's case the
searchable copy of a scan (aid/readers/ocr_text.py, with its record beside it), cut_off of aid/readers/cut_off.py judges the copy once the
document is read: on a page, the lowest line that holds an item code, of the PO's versions of step 01 or of the reading, stands so near the
bottom edge that the next line of the table, at the table's own pitch, would not fit under it (its docstring says exactly when, and what it
cannot tell). Then one REVIEW action of the pipeline's own rule SCAN_CUT_RULE, "C01", with the reason SCAN_CUT_OFF, covers the whole case as
INCOMPLETE_RULE does (below), after an action of I01 and before one of G01 or L01: nothing is written or asked, nothing leaves the list
"In Exact invoeren", and the buyer checks the confirmation himself. Step 02_cut_off, {"page", "line", "text", "bottom", "height", "gap",
"pitch", "limit"}, is written and recorded in the audit only when the page is judged cut off: the lowest item line of the page, its place and
the room under it in points, and the room the next line would need; a step file that an earlier attempt of the case left is removed when the
run writes none. With the setting off, for a PDF with text, for a scan that has no copy, for a cart and for a page whose item lines end
with room under them nothing of this happens.

More nets of a scan (package P31, Task 16; section 6.4 of the design). Three more judges of aid/readers/scan_nets.py read the searchable copy of a
scan, or its record, once the document is read, and send the whole case to the buyer as C01 does, each under a rule and a reason of its own: C02 with
the reason SCAN_DARK when read_badly finds a page that holds item lines (the item codes of the PO's versions and of the reading) of which more than half
of the lines text recognition read at a confidence below MIN_CONFIDENCE (step 02_read_badly.json); C03 with the reason SCAN_TOTAL when
total_disagrees finds that the confirmation prints the amount of every line and a total and the amounts of the lines found, added up to the cent, are no
total it prints and not the sum and the tax it prints (step 02_total_disagrees.json: the sum, the tax, the difference from the last total, each line's
amount and each total with its row); C04 with the reason SCAN_UPRIGHT when not_upright finds, in the record of the copy, a page that text recognition
could not turn upright: no box read from any page, or boxes still on their side after the turns, or rows that slope by more than MAX_SLANT (step
02_not_upright.json). Each is an action of its own, in the order C01, C02, C03, C04, as I01 and C01 are: the first of the rules that hold the whole case
takes every finding and each other stands alone, so that every reason has its review item, and nothing is written or asked, nothing leaves the list "In
Exact invoeren", and the buyer checks the confirmation himself. Each step file is written, and recorded in the audit, only when its judge finds
something, and removed when a run writes none. They run only with the setting scan_reading on, for a confirmation whose first file is the searchable
copy of a scan with its record; a PDF with text, a scan without a copy and a cart are never judged.

An incomplete reading. An AI service may answer with a valid reading that holds fewer lines than the document (MU04 on 2 December
2026: 5 of its 32 lines, an answer not cut off). A reading by the LLM reader (its reader "llm:...") of a document with a text layer
is checked against the item codes of the lines of the PO's versions of step 01 (of a cart, the last): a code that stands in the text
layer as a word of its own, while no line of the reading carries it in its item code or its description, is a line the reading left
out. A code that stands nowhere in the text is a line that is really not on the document, and leaves nothing out; a scan, a picture
and a reading of the template parser or the cart reader are not checked. A reading that leaves out a line is read once more, and the
reading that leaves out fewer is used, the first on a tie; a second reading that fails with a ReaderError leaves the first. Step
02_completeness, {"used": 1 or 2, "complete": bool, "readings": [{"lines", "left_out", "input_tokens", "output_tokens", "request_id"}
and "document" for the reading not used, or {"error", ...} for a second reading that failed]}, and the audit's calls keep both. When
the reading used still leaves lines out, one REVIEW action of the pipeline's own rule INCOMPLETE_RULE, "I01", with the reason
incomplete_reason(<the number of lines left out>), covers the whole case as GUESSED_RULE does (below) and comes before an action of
G01 or L01: nothing is written or asked, nothing leaves the list "In Exact invoeren", and the buyer checks the confirmation himself.

Lines asked for once more (package P31, the setting reread_missing_lines, row 4.2 of the table of its design; off by default). With the
setting on and a reader of lines in the Deps (Deps.lines_reader: the runner gives one for each AI reader), a reading used that still
leaves lines out is followed, before the case comes to the buyer, by one more request to the service of the reader, for those lines
only: the item codes the reading used left out are named in the request, and what the service gives is added to the reading used
(read_missing_lines of aid/readers/supplier_llm.py), each value of the lines worked out and proven as any value is, for a scan on the
lines of its searchable copy. The merged reading is used when it leaves nothing out and every line the service gave carries one of the
codes asked for; the case then goes on as one whose reading was whole, with no rule I01. It changes nothing when the service gave a
line that carries none of the codes asked for, when it still leaves one of them out, and when its request failed with a ReaderError (any
other failure of the service is raised, as at the second reading): the reading used stays as it was, with the count of lines it
left out, and the case goes to the buyer by rule I01 as it does without the setting. Step 02_completeness then also holds
"lines_asked": {"codes": the codes asked for, "merged": bool, "added": the lines added (when merged), "refused": why the answer was
not used and "lines": the lines it gave (when it was refused), "error": the error of a request that failed, "input_tokens",
"output_tokens", "request_id"}; its "complete" says whether the reading used is whole, and the audit's calls count the request. With
the setting off, or without a reader of lines (the parser, a recorded reader), nothing of this happens and every record is what it was.
With the setting pack_size_conversion on as well, the request also asks for the pack size of each line, as the reading does (see "The pack
size" below), and the pack sizes of the merged reading are settled over the whole document.
The audit's record of the reader's model names the hash of the system prompt the request carried (LlmResponse.system), which for the
searchable copy of a scan is the plain prompt for a route that takes no pictures and the prompt for a scan for one that does.

Known layouts first. With the setting template_first on and an AI reader in the settings ("llm", "azure_openai", "foundry"), a
confirmation PDF with a text layer is first offered to the layout templates (detect_template and read_with_template of
aid/readers/supplier_parser.py), before any call to the service. The template's reading is used when it is whole: the template reader
raised nothing, it gave lines, each line has a quantity and a unit price that could be read (a value that could not be read is a
DocValue whose value is None), and no item code of the PO's versions of step 01 stands in the text layer while no read line carries
it (the check of "An incomplete reading"). Such a reading is the document of step 02, its reader "parser:<template>", with no call and
no tokens in the audit. When no template fits, or its reading is not whole, the reader of deps reads the document as without the
option, with the check of an incomplete reading on that reading. Step 02_template_first, {"read_by": "template" or "service",
"template": the name of the template that fitted or null, "reason": null or why the service read, in plain words}, is written and
recorded in the audit in both cases; a step file that an earlier attempt of the case left is removed when this run writes none. A cart
page, a file that is no PDF, a PDF without a text layer, a document of another kind and a run with reader "parser" go as without the
option, and write no such step. With the option off nothing of this happens, and the records are those of a run without it.

Templates after a failure of the service (package P31, row 2.3 of the table of its design; the setting templates_after_service_failure
of aid/settings.py, off by default). A case whose reading failed because the AI service could not read the document does not fail at
once when a layout template can read it: with the setting on, a confirmation PDF with a text layer is offered to the templates
(detect_template and read_with_template, as under "Known layouts first") and the template's reading is used when it is whole, by the
same test: the template reader raised nothing, it gave lines, each line has a quantity and a unit price that could be read, and no
item code of the PO's versions of step 01 stands in the text layer while no read line carries it. The reading is the document of step
02, its reader "parser:<template>", with no call and no tokens in the audit, and the case goes on as any case: it is compared and
routed. The failure that offers the templates is a ReaderError whose text begins SERVICE_COULD_NOT_READ ("Copilot could not read this
document"), which the review page calls "fail:copilot": the error that the runner's reader gives a case it gives up after the failures
of the AI service (_finish of aid/runner.py), and the refusal of a document by the guard of an exploration reader (aid/readers/
stand_in.py, aid/readers/exploration.py). Any other failure of a reader is no failure of the service for this setting: not the
CopilotError that the runner carries past a case so that a later pass reads it again, nor an answer that was unusable twice, nor a PDF
the reader does not take. A scan, a PDF without a text layer, a PDF with a page that is a picture (a template would read the text
pages only, and a line on the picture would read as a line the confirmation leaves out), a cart page, a file that is no PDF and a
document of another kind go as without the setting, and so does a document whose templates "Known layouts first" has offered
already: the same look would find the same. Step 02_template_after_failure, {"service_failure": the reader's error, "read_by":
"template" or "none", "template": the name of the template that fitted or null, "reason": null or why its reading is not used, in
plain words}, is written and recorded in the audit whenever the templates were offered after such a failure; when no template reads
the document the case fails with the reader's own error, as without the setting, and a step file that an earlier attempt of the case
left is removed when this run writes none. With the setting off nothing of this happens, and the records are those of a run without
it.

Entered values. The aid changes nothing in Exact: the buyer enters each change from the list "In Exact invoeren" and ticks it off,
or the aid sees it in a newer print of the order (aid/execution/by_hand.py). Which version is selected never rests on those marks:
select_version gets what the store gives, as step 01 holds it. Once the version is selected, the values that the marks say Exact
holds are laid over it (as_entered of that module: an entered or seen change counts for a version that the store was last given
before its mark, and a version or a look given after the mark is taken as it is, PoStore.given_at: a print that shows nothing new
is a look at the order at the time it was given; in a case made from a try-out, tryout_case of aid/tryout_mark.py, the
marks of the try-outs' changes count as well, and in no other case), and everything after it works with that version: the lines are
matched and compared with it, so that a second confirmation with the price the buyer entered has no price flag and one that returns
to the old price is flagged against the entered one; the old value of a change that the rules prepare, the PO's total and whether it
is above the authorization, the request to the approver and the values the review page and the pre-check show as the order's are its
values. Step 01 keeps the versions as the store gave them. Step 03_entered, {"version": n, "replaced": [{"line_id", "field", "was",
"entered", "marked_at", "by"}]}, is written and recorded in the audit only when a value was replaced: without a mark that counts, a
case has the steps, the result and the audit record it had before entered values existed; a step file that an earlier attempt of
the case left is removed when the run writes none. Before the values are laid over the version, the list is brought in line with
the PO as it stands (reconcile of that module, for this PO): a change that the newest print shows is marked as seen, and a tick that
a print given after it contradicts is ended, also one in which the tick's line cannot be found, so that no case closes as confirmed
on such a tick. While the list cannot be read
(another program holds prepared_changes.csv or marks.jsonl, or the first cannot be understood), the case is compared with the
version as it is, and step 03_entered says so: {"version": n, "replaced": [], "unread": true}; the review page names either above
its lists. The aid then does not know what Exact holds, and a change prepared or requested twice is worse than a case the buyer
looks at: like a guessed PO (above), one REVIEW action of the pipeline's own rule UNREAD_RULE, with the reason UNREAD_LIST, covers
the whole case and takes the place of the routing's actions, so that nothing is prepared, requested or sent and every difference
is the buyer's to decide; with a guessed PO as well, the action of GUESSED_RULE covers the findings and one of UNREAD_RULE follows
it. After the comparison, when the document names again the value that the marks say Exact holds for a line, the open changes of
that line and field leave the list (withdraw of that module): a later document asked another value, and the supplier returns to
the entered one. A case whose PO is a guess, or that ran without the list, takes nothing off it.

The price basis. A supplier states the number of units a price is for (per 1, per 100) on a line, once for many lines (the title of
the price column, or words for the whole document), or not at all. Step 02 holds a confirmation with the price basis of each line
settled (settle of aid/readers/price_basis.py, with the text rows of its PDF; none for a scan or a picture): the basis stated on the
line, else in the title of the price column or in words, else the one the line's own amount proves, else per one as assumed, with
where it came from (DocValue.origin), and a basis in doubt marked uncertain (DocValue.doubt; see "A price basis in doubt" below).
The LLM reader settles its own reading (aid/readers/supplier_llm.py); the pipeline settles any other reading of a confirmation, the
parser's and that of a known layout. The comparison of a confirmation reads each line of the selected version that states no price
basis as per one (compared_po, fill_po_basis of that module), as the code counts such a line everywhere else, so that the basis a
line of the confirmation was settled to, such as per 100, is converted to it; the version itself stays as it is for the list "In
Exact invoeren", the context and the questions. Step 05_po_basis, {"version": n, "filled": [the ids of those lines]}, is written and
recorded in the audit only when the comparison read a line so; a step file that an earlier attempt of the case left is removed when
the run writes none. A cart is not settled, and is compared with the version as it stands: a cart line and a PO line that both
state no basis are compared as they are.

A price basis in doubt. When the document gives a line another basis than the one it keeps (the line's own amount proves another,
or the title of the price column, as the aid reads it, states another than the reader gave), the basis is in doubt: it is marked
uncertain, so that the comparison leaves the price uncompared, "unreadable or unverified source" (UNVERIFIED_SOURCE), which the
routing gives to R09. So that the buyer sees why, the pipeline's own rule BASIS_RULE, "K01", takes those items out of R09's REVIEW
action with that reason into a REVIEW action of its own right after it, with the reason BASIS_DOUBT ("price basis in doubt"): R09
keeps its other items, and is left out only when K01 took all of them (its item "no version selected" names no finding and stays).
No other action changes, so that R01 stays last. Where the whole case goes to the buyer (a rule above, or R11 of the routing), its
one action keeps every finding and K01 makes none; the review page names the doubt by the line. The decision of K01 in the audit
also holds the price basis of each line in doubt, as step 02 holds it.

Two order lines confirmed as one line (package P31, Task 13; the setting combined_lines of aid/settings.py, off by default). A supplier may
confirm the order lines 1 and 2 of one article on one line, with the sum of their quantities ("verdicht"): the frozen matching reads such a
line as one uncertain pair with both order lines, "match uncertain", and the case goes to the buyer though everything agrees. With the setting
off nothing below happens and every record is what it was before the setting existed. With it on, a line of a confirmation (never of a cart)
that states the sum of the quantities of two or more lines of the selected version, as Exact holds it by step 03_entered, for one article,
in the same unit and at the same price per the same price basis, is split before the matching into one part for each of those order lines
(split_combined of aid/combined_lines.py, whose docstring says exactly when a line is split, and when it is not: a part of the quantity,
order lines at different prices, a second line of the confirmation with the same article, an article on one order line only). Each part
is the line as the reader gave it, with the quantity of its order line, and its id is that of the line and the number of the part, "1.1"
and "1.2" for line 1. The comparison then reads the split document: each part is paired with its order line by the step (match_parts), as
rule 1 of the matching pairs a line by a quantity, and compared with it as any pair is, so that a price, a unit and a day that agree are
matches, a price that differs from both order lines is a difference on each, and a day that is too late for one of them is a difference on
that order line alone; the lines left, that are no part and answer no part, are matched by the frozen matching as always. The prepared
changes and the questions of a part are those of its own order line. Step 04_combined, {"combined": [{"line_id", "item_code", "quantity",
"unit", "parts": [{"line_id", "po_line_id", "quantity"}]}]}, is written, and recorded in the audit before the match, only when a line was
split; a step file that an earlier attempt of the case left is removed when the run splits nothing. Step 02 holds the reading as it was
read, so the ids of the parts stand in the steps from 04 on and in the findings, and the review page says of each split "regel 1 en 2
samen bevestigd op één regel". The lines of the document by id (the price bases that K01 reads) are those of the split document. No line is
split when the check with the order in hand gave the document and the pairs (above).

The pack size (package P31, part 5 of its design; the setting pack_size_conversion of aid/settings.py, off by default). A supplier may state
a line in packs ("4 box at 50,00") while the purchase order states it in pieces ("100 st at 2,00") and print the pack size beside it ("1 BOX =
25 PCS"); the comparison compares a price and a quantity only in one unit, so such a line went to the buyer. With the setting on the reader built
from the settings asks the model for the pack size of each line (build_deps of aid/runner.py; read_supplier_document of
aid/readers/supplier_llm.py, with pack_size), and step 02 holds the document with the pack size of each line settled (settle_file of
aid/readers/pack_size.py: the model's, proven where it is printed, else the one the text rows print, in doubt where the document gives two or
an amount disagrees; DocLine.pack). The LLM reader settles its own reading when it was asked, and the pipeline settles every reading of a
confirmation once more when the setting is on, which changes nothing in a reading that is settled and settles the reading of the parser, of a
template and of a model that was not asked, as it does the price basis of a reading that is not the model's. After the lines are matched and
before they are compared, the line of each matched or split pair that its pack size converts to the unit of its purchase order line (in_pieces of
aid/readers/pack_size.py: the quantity times the pack size, the price divided by it, exact at the precision of the order's price, never rounded)
is given to the comparison in the order's unit: the comparison then compares pieces with pieces, and a converted price that differs is a flag with
both prices (the flag's value of the confirmation keeps the text and the source of the price as printed). The other steps keep the document as
read. A pair that is not compared by value (merged, uncertain), a line without a pack size or with one in doubt, a quantity that is no whole
number of pieces and a price that does not divide exactly are compared as printed, "unknown unit conversion" as before. Step 05_pack_size,
{"version": n, "converted": [{"line_id", "po_line_id", "places", "printed", "converted"}], "left": [{"line_id", "po_line_id", "reason", "pack"}]},
is written and recorded in the audit only when it has something to say: for each line converted, the line as printed with its pack size (the line
of step 02) beside the line as the comparison read it, so that the page can say "4 doos x 25 = 100 st", and for each line with a pack size that
did not convert, why in words; a step file that an earlier attempt of the case left is removed when the run writes none. With the setting off
nothing of this happens and every record is what it was.

A price proven by its line total, and a transport charge (package P31, Task 14; the setting proven_by_amounts of aid/settings.py, off by
default; the reviewer's sweep of 7 December 2026). Two causes of a case that goes to the buyer can move without a frozen file, each by a check
of a sum between the matching and the comparison (aid/proven_amounts.py, whose docstring says exactly when each applies): a confirmation line
that prints a line total and no unit price, which the comparison leaves as "total only", gets the price of its order line when its quantity
times that price, per the order's price basis, is the printed total to the cent and the total stands on the line's own row of the document
(on a scan, a row that text recognition read at 0.90 or more); and a transport charge that the matching paired with the order's free-text line
for transport, and that states no quantity and no unit, gets that order line's quantity and unit when its quantity is 1, so that its price is
compared as any price. With the setting off nothing below happens and every record is what it was before the setting existed. With it on, for
a confirmation of a case whose version is selected, the step runs at the start of the comparison, after the version as the comparison reads it
(step 05_po_basis) and before the comparison itself, which then reads the document the step gives (the other steps keep the document as read,
and step 02 has no price for such a line). The step never takes a price from a total that is not exactly that sum and never gives a price that
differs from the order's, so no difference is made a match, and a line it leaves goes to the buyer as it did: the review item of a line that
kept "total only" shows the order's price times the quantity (6 x 27.90 = 167.40) as the order's value and the amounts printed on the line's
row as the document's, with that row as their source. Step 05_amounts, {"version": n, "totals": [{"line_id", "po_line_id", "quantity", "price",
"basis", "expected", "printed", "given", "text", "source", "why"}], "charges": [{"line_id", "po_line_id", "item_code", "quantity", "unit",
"given", "why"}]}, is written and recorded in the audit before the comparison, only when a line or a charge was looked at, and says for each
whether it was given something and, if not, why in words; a step file that an earlier attempt of the case left is removed when the run writes
none. A cart, a case without a selected version and a document that is no confirmation are not looked at.

The context of the routing. The supplier is the PO's: that of the selected version, else of the latest stored version (a PO keeps its
supplier), else the name the document prints, as for a cart whose export names no supplier; but for a try-out cart (aid/tryout.py),
whose heading names the try-out shop and no supplier, there is none then. Its lead time is the one the settings
give it, and cases_seen_for_supplier counts the other cases under cases_root whose steps/08_result.json is closed for that supplier.
Whether the PO is above the authorization comes from the selected version as the case is compared with it, the delivery dates, price
bases and item codes from its lines, and the document to attach is the input file the reader read.

Execution carries out the actions in their order, so that R01, the routing's last action, comes last.
- An AUTO action applies each of its operations through deps.writer, with the action's finding ids and its flags, values and sources
  included, as the evidence. Each entry the writer returns goes into the result and the audit first and then into the case's write
  log (aid/execution/writer.py), so that a change is never left without a record, even when the log cannot be written. A change made,
  or prepared because the aid has no write route (the prepared writer as the writer), is done with. A change the writer could only
  prepare after the write route failed, which the entry's error says (as the fallback of RetryingWriter gives it), is a review item
  "prepared change: apply by hand", and a change it could not make at all (status "failed") a review item "write failed: <why>":
  a failed call becomes a prepared change and a review item (design specification, section 6). A change the system accepted that
  no attempt could check (status "done" with an error, as RetryingWriter returns the entry of an UnverifiedWrite) is logged as
  made and is a review item "write made, not verified: check in Exact": it is never prepared. Neither is a change whose write got
  no answer, or no clear one, and that no read settled (the entry of an UnknownWrite, outcome_not_known): it is logged the same
  way and is a review item "write outcome not known: check in Exact". Once a write waits for the buyer so,
  no later operation of the case goes to the writer: each is a review item "not applied: an earlier write failed (<the write>)",
  or, behind one of the two that ask the buyer to look in Exact, where no write failed, "not applied: an earlier change waits for
  a look in Exact (<the write>)",
  without an entry and without a line in the write log, so that a PO is never confirmed (R01's set_status) over a correction that
  was not made. An R10 action then sends its request to the approver to approve the PO again (template "reapproval",
  render_reapproval of aid/messaging) for the changes it made before such a failure, and no request when it made none.
- An ASK action sends its question to the supplier (render of aid/messaging), to the address settings.supplier_emails gives the PO's
  supplier, or, with sender_as_supplier_address and none there, to the sender the case kept (supplier_address; its record then
  holds "address_from": "sender"), the buyer in copy; its table shows each item's PO lines as the routing joins them ("1, 2"), with the item code and the
  description of the first of them in the selected version.
- Each finding of a REVIEW action is a review item, and an action about the whole case (no version, a new supplier without findings)
  is one item without a finding. Review items are numbered RI1, RI2, ... in the order they arise.
A message goes through deps.mailer and is recorded in the result and the audit: the rule, the template, the items as the routing
gives them, the finding ids, the status and the time. A message sent has the status "sent" and the message id, addressees, subject,
time and refused copies (refused_cc, the buyer's copy that the server refused, which needs no review item) of the mailer's record,
which then goes to the case's messages/sent.jsonl. Without a mailer each message is "not sent (no mailer)". A message that nothing
can send is not asked (ruling C12 of the clean-up of Task 44): when the mailer, or for send_via "auto" the mailer it gives for this
message, is the file mailer given for want of a way to send (its `unrouted`, mailer_of of aid/messaging/microsoft_mailer.py: no
mailbox connected, or the mail server's password not set), nothing is written as a file and nothing counts as asked; the message
is "not sent (no mailbox connected)" or "not sent (mail server password not set)", with that "cause" (UNROUTED_WORDS). With
send_via "file" the file mailer writes by choice, and its message counts as sent. In the test mode the mailer's guard keeps a message
back whose To or Cc holds an address that is not one of the owner's own (NotOwnAddress of aid/messaging): it is "not sent (test mode:
not your own address)", with the cause "test_mode" and no error text, nothing is sent or written, and each of its findings is a
review item "message not sent", as for a message that nothing can send; the mark of a missing way to send is read first, and wins. A
question to a supplier the settings give no address is "not sent (no address for the supplier)", and a message the mailer cannot
send, whatever it raises, is "not sent (<the error's class>)", the audit keeping the error's text: each finding of the message is
then a review item, "no address for the supplier" or "message not sent" (also for a message nothing can send), and the run goes on,
so that the case comes to the buyer, who chooses "Leverancier vragen" on the item once a way to send is there. A mailer that could
not confirm the hand-over of a message (HandOverUnconfirmed of aid/messaging: the failure came at or after it) leaves it unknown
whether the message left: the message is recorded as sent, with "unconfirmed" true and the id it would carry, and its record goes to
sent.jsonl, so that a reply or a bounce that names it is filed with the case and belongs to its question, the case waits, and nothing
is sent a second time under another id. No message about a case made from a try-out document is sent (tryout_case of
aid/tryout_mark.py: its document's first row is the try-out's): without asking the mailer, each is recorded as "not sent (try-out
document: nothing is sent)", and each finding of the message is a review item with the reason "try-out document: nothing is sent", so
that the case comes to the buyer instead of waiting for an answer. Such a case writes through the prepared writer only, never through
the Exact writer (tryout_writer), and it is not counted among a supplier's closed cases.

The status: review when the case has a review item, from a REVIEW action, a write or a message not sent (a question of the same case
is sent all the same, but the buyer has to act), else waiting when an action is ASK, else closed; a request for re-approval does not
change it. An exception at any step makes the case failed: the steps after it do not run, what was done stays done, and the error is
in the result and in the audit. Its text names the write it failed at, if any: its rule, operation and line. In the audit it carries
its traceback as well, unless it is a ReaderError or a WriterError of its own, the failures a run expects; one that wraps another
error (the ValueError behind "no template", which may be a pydantic ValidationError) keeps the traceback of that error. On every
path the result is written as step 08 and the audit record is saved, so that run_case never returns with a case left without them.

The digest line names the PO, the supplier and the status, and counts the writes made, the changes prepared and the writes failed,
each on its own. The line of a cart begins with the word for the pre-check ("voorcontrole", in English "pre-check").

escalate_pending ends the wait for the suppliers' answers, when the batch or the runner calls it. Of a waiting case, each question
that a bounce belongs to and no reply, and the latest question without a reply or a bounce of its own once
settings.ask_wait_working_days working days have passed since it was sent (ended_waits of aid/messaging), gets a review item in the
case's saved result and the escalation in its audit record, once per question. A reply belongs to the question it names, so the
reply to one question ends no other question's wait, and an escalation covers the question it names and the earlier ones whose
own wait had ended by then. Only the messages of the cases that wait are read. A waiting case whose files cannot be read is named,
and the others go on. end_empty_waits, which the runner calls after it, brings a case back to the buyer that waits while no
question of it is out, so that no case waits for good.

Follow-up (package P31, rows 4.39 to 4.41 of the table of its design; the setting follow_up_messages of aid/settings.py, off by
default). With the setting off nothing below happens and every record is what it was before the setting existed. With it on, the
runner sets Deps.follows_up for the cases it runs, and calls follow_up at each pass, after it has run the new cases and before
escalate_pending, so that the case of a bounce that was sent once more is not brought to the buyer as bounced. The batch, the capture
server and every other caller run as without the setting. No message of the follow-up goes around a check that keeps a message from a
supplier: each goes through the mailer of the Deps, so through the guard of the test mode, and not about a document that bears the
try-out mark or whose mark cannot be read (mark_for_sending of aid/tryout_mark.py), and not through a mailer that has no way to send,
and no message to a supplier on messages_off_suppliers, to whom the aid sends nothing by itself (a message to the approver is none).
- A message that could not be sent. When the mailer raises (anything but the guard's refusal) or nothing can send the message (no
  mailbox connected, no password), and nothing else brings the case to the buyer (no REVIEW action, no review item, no failure), the
  run records the message as not sent, as before, but makes no review item of it. The message is kept as it was made, in the result
  (CaseResult.unsent, UnsentMessage), and the case waits: its status is waiting, also when only a request for re-approval waits, so
  that no case is closed whose request was not sent. follow_up sends each such message again at the next pass of the runner, not at
  the pass that ran the case, and tries again at most FOLLOW_UP_RETRIES (3) times in all, so that a message is given to the mailer
  four times at most. A message sent then becomes, in the result, the record of a message sent, and is in messages/sent.jsonl, so that
  its wait runs from then; the case is as it would have been had the message gone at once, waiting for the answer, or closed when it was
  a request and nothing else waits. When the third try fails, the case comes to the buyer with the review item "message not sent" on
  each finding of the message, as it would have at once; so it does at the first try that meets the guard of the test mode, a try-out
  document or a document that cannot be judged, which is not tried again. A message the guard refused at the run, one about a try-out
  document, a question without an address and a case without a mailer are not kept at all: they are what they were. A case that
  comes to the buyer in another way while a message waits (a reply is filed, a wait ends, a question bounces, the run fails) takes
  that message with it, as the item "message not sent", so that nothing waits for a pass that no longer follows the case up.
  end_empty_waits leaves a case that waits for such a message alone while the setting is on; with it off the case is brought back,
  with the message among its items.
- A bounce. A question that bounced (ended_waits) and whose case keeps a sender, the address of the e-mail its confirmation came in
  (Case.sender, kept with sender_as_supplier_address on, aid/sources/mailbox.py), that is another address than the one the question
  went to (compared without regard to capitals), is sent once more to that sender, with the same template and items, before the case
  comes to the buyer. The new question is a line of sent.jsonl that names the question it asks again (SentRecord.resends), which it
  settles (aid/messaging), and a record of the result's messages with "address_from": "sender" and "after_bounce_of"; its wait is its
  own. A question that went to the sender itself, or a case that keeps no sender, is not sent again; so a question that bounces again
  comes to the buyer with "message bounced" as it always did. A question is sent once more at most once: the new question went to the
  sender, which is no other address.
- A reminder. When the latest question of a waiting case that has no answer has passed half its wait (halfway of aid/messaging) and
  not its deadline, one reminder goes to the address of that question, with the template "reminder" (render_reminder), about all the
  questions of the case that wait. It is a line of sent.jsonl that names them (SentRecord.reminds) and is no question, and the case
  comes to the buyer at the end of the wait as it does without the setting. A reminder is tried once for a question, also when it
  could not be sent (due_reminders).
Each try again, each question sent once more and each reminder, sent or not, is one line of messages/follow_up.jsonl and of the list
"follow_ups" of the case's audit.json, with its time, its status and what the mailer said (_note_follow_up). follow_up returns the
cases it brought to the buyer, as escalate_pending does.

waits_for_po tells from a saved result whether its case waits for its PO: in review with no version selected because version
selection had no candidate, no version of the PO stored ("po"), or no stored version that the document quotes ("version <n>"). The
runner checks such a case again once the PO, or that version, is filed (aid/runner.py); checked_again of aid/review/close.py adds
what the case folder must hold for that, and waiting_for_po that the case has a PO number of its own, without which it waits for
nothing.

file_answer files an e-mail that answers a question of the aid into its case: the mailbox (aid/sources/mailbox.py) calls it for each
e-mail in the watched folder. The e-mail answers a question when it names one (named_ids of aid/messaging): its In-Reply-To or
References header, or for a delivery report in the standard form the Message-ID of the message it returns, names a Message-ID whose
part before the "@" is the message id of a record in a case's messages/sent.jsonl that is not a re-approval request (the approver's
answer to one is handled as any other e-mail). Of the ids an e-mail names, the first that is a question of a case decides which
case it belongs to, whichever folder comes first. file_reply of aid/messaging files it under replies/, bounces/, auto/ or own/, and
the case's audit record lists it under "answers", with the question it names. A real reply gives the case's saved result a review
item "supplier answered: read the reply" (one per reply) and the status review (a failed case keeps its status), so that the buyer
reads it; it answers the question it names and no other question of the case (aid/messaging). A bounce is left to
escalate_pending, an automatic reply changes nothing, and neither does an e-mail of the aid's own side (the buyer's own reply to
all, by its sender), which is no supplier's answer.

record_dispositions writes the aid's own decisions on a case to its disposition log (evaluation protocol v2, section 6.4).
"""
import csv
import json
import re
import time
import traceback
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable
from datetime import datetime
from email.utils import getaddresses, parseaddr
from pathlib import Path
from typing import Literal, NamedTuple

import pydantic
from pydantic import BaseModel, SkipValidation

from aid.audit import AUDIT_FILE, Audit
from aid.case import Case, _write_json, load_case        # _write_json: the audit record is rewritten whole or not at all, as audit.py does
from aid.combined_lines import Combined, match_parts, split_combined
from aid.comparison import Field, Findings, Flag, Uncompared, compare
from aid.decider import Decider, Decision, DecisionAnswer, LlmDecider, decision_request
from aid.execution.by_hand import FIELDS as LIST_FIELDS
from aid.execution.by_hand import FOLDER as LIST_FOLDER
from aid.execution.by_hand import as_entered, filed_of, reconcile, withdraw
from aid.execution.ops import WriteOp
from aid.execution.writer import LOG_FILE, WriteLog, WriteLogEntry, Writer, WriterError, outcome_not_known
from aid.matching import MatchResult, match_lines
from aid.own_words import pair_own_words
from aid.messaging import (MESSAGES, QUESTIONS, REAPPROVAL, REPLIES, SENT_FILE, TEST_MODE, EndedWait, HandOverUnconfirmed, Mailer, Message,
                           NotOwnAddress, SentRecord, decision_lines, due_reminders, ended_waits, escalation_line, file_reply, kind_of,
                           named_ids, outstanding_questions, record_escalation, record_follow_up, record_sent, render, render_question,
                           render_reapproval, render_reminder, sent_questions)
from aid.messaging import _past      # whether a moment is past another, a time without a zone being local time, as the waits compare them
from aid.po_store import PoStore, PoVersion
from aid.proven_amounts import prove_by_total, settle_transport, unproven_values
from aid.readers import pack_size
from aid.readers.cart import is_cart_page, read_cart_html
from aid.readers.cut_off import CutOff, cut_off
from aid.readers.llm_client import LlmResponse, ReaderError
from aid.readers.ocr_text import ocr_record
from aid.readers.order_check import VERSION as CHECK_VERSION
from aid.readers.order_check import question_request
from aid.readers.pdf_text import extract_lines, extract_rows
from aid.readers.price_basis import fill_po_basis, settle
from aid.readers.scan_nets import NotUpright, ReadBadly, TotalDisagrees, not_upright, read_badly, total_disagrees
from aid.readers.supplier_llm import reading_request
from aid.readers.supplier_parser import detect_template, load_templates, read_with_template
from aid.routing import (NO_VERSION, RULE_SETTINGS, Action, CaseContext, MessageSpec, findings_by_id, route,
                         _shown)                 # _shown: a value as the routing's questions show it
from aid.routing import _id_order, _uncompared_ids    # the order of the finding ids in an action, as the routing gives it
from aid.schema import DocLine, DocValue, Document
from aid.settings import Settings
from aid.tryout_mark import NOTHING_SENT, TRYOUT_NOT_SENT, case_is_tryout, mark_for_sending, tryout_case, tryout_writer
from aid.versioning import VersionChoice, select_version

Status = Literal["closed", "review", "waiting", "failed"]
RESULT_FILE = "08_result.json"                   # the result in steps/, which a case that was run holds
NOT_SENT = "not sent (no mailer)"                # the status of a message recorded without a mailer
# What a message is "not sent (...)" for when no mailer may send it: by the `unrouted` of the mailer given for want of a way to send
# (aid/messaging), the review page's mailer of a settings file it cannot read, or the guard of the test mode (NotOwnAddress): the
# words of its status, its "cause" the key.
UNROUTED_WORDS = {"no_mailbox": "no mailbox connected", "no_password": "mail server password not set", "settings": "settings cannot be read",
                  TEST_MODE: "test mode: not your own address"}
SENT = "sent"                                    # the status of a message the mailer sent
UNADDRESSED = "no address for the supplier"      # why a question was not sent; with UNSENT, the reasons of their review items
SENDER_ADDRESS = "sender"                        # address_from of a message sent to the sender a case kept (P26, supplier_address)
UNSENT = "message not sent"
BOUNCED = "message bounced"                      # the reason of the review item of a question that bounced
UNREADABLE = "unreadable"                        # escalate_pending's reason for a case whose files it cannot read
PREPARED_BY_HAND = "prepared change: apply by hand"
NOT_VERIFIED = "write made, not verified: check in Exact"     # the review item of a change the system accepted whose check failed
NOT_SURE = "write outcome not known: check in Exact"          # the review item of a change whose write got no clear answer
LOOKS = (NOT_VERIFIED, NOT_SURE)                 # the reasons of an item that asks the buyer to look in Exact
NOT_APPLIED = "not applied: an earlier write failed"
NOT_APPLIED_LOOK = "not applied: an earlier change waits for a look in Exact"      # the same behind an item of LOOKS: no write failed
CUT_OFF = "run cut off after writes: check the write log"     # the review item of a case whose run was cut off after a write or a message
ANSWERED = "supplier answered: read the reply"   # the review item of a case whose supplier replied
NO_QUESTION = "no question is open"              # the review item of a case that waited while no question of it was out (end_empty_waits)
BUYER_RULE = "B01"                               # the rule id of the buyer's decisions on the review page (aid/review/close.py)
# The reasons of version selection (aid/versioning.py) when it had no candidate: no version of the PO stored, and a quoted version
# that is not stored ("quotes version 2, which is not stored").
NO_STORED_VERSION, QUOTES_VERSION = "no stored version", "quotes version "
GUESSED_PO = "PO found otherwise than by the number recognition"     # the reason of a case whose PO was guessed (case.json's po_found_by)
GUESSED_CART = "PO chosen by the items in the cart"                   # that reason for a cart, whose order was guessed by its items
PLACED_BY_BUYER = "buyer"                        # case.json's po_found_by of a document the buyer placed on an order (aid/review/placing.py):
                                                 # no guess, so the case is compared and routed as any case and G01 never takes it whole
GUESSED_RULE = "G01"                             # the pipeline's own rule of that reason: one REVIEW action for the whole case, as R11;
                                                 # an id of its own: P01 is the price list's rule (aid/pricelist.py)
UNREAD_LIST = "the list of changes to enter in Exact could not be read"     # the reason of a case that ran while it could not
UNREAD_RULE = "L01"                              # the pipeline's own rule of that reason: one REVIEW action for the whole case, as G01
INCOMPLETE_RULE = "I01"                          # the pipeline's own rule of a reading that left out lines: one REVIEW action, as G01
INCOMPLETE = "reading incomplete: "              # the reason of that rule begins so (incomplete_reason), and its label is of "<this>*"
SCAN_CUT_RULE = "C01"                            # the pipeline's own rule of a scan whose page is cut off at its bottom edge: one REVIEW action, as G01
SCAN_CUT_OFF = "scan cut off: lines below the edge are not on it"     # the reason of that rule, which the review page and the digest label
SCAN_CUT_STEP = "02_cut_off.json"                # the step file of a scan judged cut off, under a case's steps
SCAN_DARK_RULE, SCAN_DARK, SCAN_DARK_STEP = "C02", "scan read badly: most lines of a page are below the confidence threshold", "02_read_badly.json"
SCAN_TOTAL_RULE, SCAN_TOTAL, SCAN_TOTAL_STEP = "C03", "scan lines do not add up to the printed total", "02_total_disagrees.json"
SCAN_UPRIGHT_RULE, SCAN_UPRIGHT, SCAN_UPRIGHT_STEP = "C04", "scan cannot be turned upright", "02_not_upright.json"
BASIS_RULE = "K01"                               # the pipeline's own rule of a price basis in doubt: the price items R09 had for it
BASIS_DOUBT = "price basis in doubt"             # the reason of that rule, which the review page and the digest label
UNVERIFIED_SOURCE = "unreadable or unverified source"     # the comparison's reason of a value marked uncertain, as a basis in doubt is
ENTERED_STEP = "03_entered.json"                 # the step file of the values entered in Exact, under a case's steps
PO_BASIS_STEP = "05_po_basis.json"               # the step file of the PO lines the comparison read as per one, under a case's steps
PACK_SIZE_STEP = "05_pack_size.json"             # the step file of the lines the comparison read in pieces by their pack size
AMOUNTS_STEP = "05_amounts.json"                 # the step file of the lines whose total, or whose quantity and unit, were looked at before the comparison
COMPLETENESS_STEP = "02_completeness.json"       # the step file of a reading that left out lines, under a case's steps
COMBINED_STEP = "04_combined.json"               # the step file of the lines of a confirmation that were split, under a case's steps
ORDER_CHECK_STEP = "02_order_check.json"         # the step file of the check with the order in hand, under a case's steps
ORDER_CHECK_TEXT = "order_check.txt"              # the question and the model's own answer as plain text, in the case's folder
TEMPLATE_FIRST_STEP = "02_template_first.json"   # the step file of the option template_first, under a case's steps
TEMPLATE_AFTER_FAILURE_STEP = "02_template_after_failure.json"   # that of the setting templates_after_service_failure, likewise
# How the error of a reader begins when the AI service could not read the document: COULD_NOT_READ of aid/runner.py, which the runner's
# reader gives a case it gives up, and the refusals of the exploration readers (aid/readers/stand_in.py, exploration.py), which begin
# so. The review page calls such a case "fail:copilot" (aid/review/status.py).
SERVICE_COULD_NOT_READ = "Copilot could not read this document"
AI_READERS = ("llm", "azure_openai", "foundry")  # the readers of the settings that send a document to an AI service
NO_TEMPLATE = "no template fits the document"    # why the service read a document with the option template_first on
TEMPLATE_FAILED = "the template reader failed: "
NO_LINES = "the template reading has no lines"
FOLLOW_UP_RETRIES = 3                            # the tries again of a message that could not be sent, one at each of the next passes
MESSAGES_OFF = "messages off for this supplier"  # the routing's reason of a question left to the buyer; here why a follow-up is not sent
DISPOSITION_FILE = "dispositions.csv"
DISPOSITION_COLUMNS = ("case_id", "version_selected", "line_id", "field", "decision", "source", "note")   # evaluation/templates/dispositions.csv



def _guessed(case) -> bool:
    """Whether the PO of a case was guessed: found otherwise than as the one number of the PO number pattern (case.json's
    po_found_by), and not chosen by the buyer on the review page (PLACED_BY_BUYER), which is no guess."""
    return case.po_found_by is not None and case.po_found_by != PLACED_BY_BUYER

def supplier_address(settings: Settings, supplier: str, case: Case) -> tuple[str | None, bool]:
    """The address a question to the supplier goes to, and whether it is the sender of the e-mail the case's confirmation came in
    (package P26): the supplier's address in supplier_emails first; else, with sender_as_supplier_address, the sender the case
    kept (Case.sender, aid/sources/mailbox.py); else none (None, False), and the question is not sent for want of an address. The
    pipeline, the close (aid/review/close.py) and the review page's line on "Leverancier vragen" take the address from here."""
    if address := settings.supplier_emails.get(supplier):
        return address, False
    if settings.sender_as_supplier_address and case.sender:
        return case.sender, True
    return None, False


def incomplete_reason(count: int) -> str:
    """The reason of rule I01 for a reading that leaves out `count` lines that stand on the document."""
    if count == 1:
        return f"{INCOMPLETE}1 line that stands on the document is missing in the reading"
    return f"{INCOMPLETE}{count} lines that stand on the document are missing in the reading"


class Deps(BaseModel, arbitrary_types_allowed=True):
    """What a run needs besides its case. The reader takes the path of the document and the kind of the case and returns the
    Document, or the Document and its model's response when a model read it. The clock gives the time of every record. pydantic
    cannot check an object against a Protocol, so the decider, the writer and the mailer are taken as they are given."""
    settings: Settings
    store: PoStore
    reader: Callable[[Path, str], Document | tuple[Document, LlmResponse]]
    scan_text: Callable[[Path], str] | None = None  # first-page transcription for the intake of a scan
    # The check with the order in hand (order_checker of aid/readers/order_check.py): the Document, the pairs, the model's response and
    # its answer for a confirmation and the PO it answers. None for a run that reads the confirmation alone.
    checker: Callable[[Path, Document], tuple[Document, MatchResult, list[LlmResponse], dict]] | None = None
    decider: SkipValidation[Decider]
    writer: SkipValidation[Writer]
    mailer: SkipValidation[Mailer | None]        # None records each message as not sent
    clock: Callable[[], datetime]
    aid_version: str = "0.1"
    # True when the host that runs the cases goes on with later passes that call follow_up (the runner does, for its cases, with the
    # setting follow_up_messages on): only then may a message that could not be sent wait for the next pass instead of coming to the
    # buyer at once (see "Follow-up" in the module docstring). False for the batch, the capture server and every other caller.
    follows_up: bool = False
    # Asks the AI service of `reader` once more for some lines of a document, with the setting reread_missing_lines on (see "Lines asked
    # for once more" in the module docstring): (the path of the document, the kind of the case, the answer of the reading the lines are
    # added to, the item codes of the lines) gives that reading with the lines added, and the service's response to the request; while the
    # setting pack_size_conversion is on the pipeline also gives the keyword pack_size=True, so that the request asks for the pack size of
    # each line as the reading did, and it calls the reader exactly as before while the setting is off. The runner gives one for each AI
    # reader (llm_lines_reader of aid/runner.py). None for a reader that asks no service (the parser, the cart reader, a recorded
    # reader): nothing is asked then, whatever the setting says.
    lines_reader: Callable[..., tuple[Document, LlmResponse]] | None = None


class ReviewItem(BaseModel):
    """One item the buyer decides on the review page."""
    item_id: str                                 # "RI1", "RI2", ... in the order the items arise
    finding_id: str | None                       # the flag ("F1") or the uncompared item ("U1"); None for an item about the whole case
    reason: str                                  # the reason of the REVIEW action, or why a write waits for the buyer
    field: Field | None                          # the field of the finding
    # the values of a flag; for an uncompared item "total only" that the step of proven_by_amounts looked at, the order's price times the
    # quantity and the amounts printed on the line's row; None for any other uncompared item and for the whole case
    po_value: DocValue | None
    doc_value: DocValue | None
    entry_id: str | None = None                  # the write-log entry of a write that waits for the buyer
    # The question whose bounce or silence the item reports (escalate_pending), by its message id: on the item of a question the
    # run asked itself the buyer can ask again (asked_by_the_run). None otherwise, and then left out of the JSON.
    question: str | None = pydantic.Field(default=None, exclude_if=lambda value: value is None)
    # True once the message the item reports as not sent was sent after all, or no item asks it any more (aid/review/close.py,
    # ruling C7 of the clean-up of Task 44): the item is done, and the review page and the digest leave it out. Left out of the
    # JSON while false.
    settled: bool = pydantic.Field(default=False, exclude_if=lambda value: not value)


class UnsentMessage(BaseModel):
    """A message of a run that could not be sent and waits for a later pass (the setting follow_up_messages, see "Follow-up" in the
    module docstring): what the run recorded of it, and the message as it was made, so that it is sent again as it was."""
    rule_id: str                                 # the rule of the action it came from
    template: str                                # a template of QUESTIONS, or REAPPROVAL
    items: list[dict]                            # the items of a question, as the routing gives them and the message record keeps them
    finding_ids: list[str]                       # the findings of its action, which become review items if it is never sent
    message: Message                             # the message as it was made, to the address it was made for
    whence: dict[str, str] = {}                  # {"address_from": "sender"} when that address was the sender the case kept (P26)
    attempts: int = 0                            # the tries again made so far
    at: str                                      # when it was last tried, in ISO form: it is tried again at a pass that comes after that
    index: int                                   # the place of its record among the messages of the result


class CaseResult(BaseModel):
    case_id: str
    status: Status
    version: VersionChoice | None                # None when the run failed before the version was selected
    findings: Findings | None                    # None when nothing was compared: no version, or a failure before the comparison
    actions: list[Action]
    write_entries: list[WriteLogEntry]
    messages: list[dict]                         # one record per message: rule_id, template, items, finding_ids, status, timestamp
    review_items: list[ReviewItem]
    digest_line: str
    error: str | None = None                     # the type and text of the exception that failed the case, and the write it failed at
    supplier: str | None = None                  # the PO's supplier, by which later cases count the closed cases of their supplier
    # The messages that could not be sent and wait for the next pass (follow_up_messages): the case waits for them. Left out of the JSON
    # while there are none, so that a result is what it was before the setting existed. The last field: status stays the second.
    unsent: list[UnsentMessage] = pydantic.Field(default_factory=list, exclude_if=lambda value: not value)


def run_case(case: Case, deps: Deps, rerun: bool = False) -> CaseResult:
    """Run the steps of the module docstring on the case and return its result, which is also step 08 of the case folder. The failure
    of a step is the status "failed" of the result, not an exception. run_case raises ValueError ("case already run") for a case that
    holds its result already, unless rerun is True, which runs it again: it applies its writes again and, with a mailer, sends every
    message again. Otherwise it raises only when it is interrupted or when the result or the audit record cannot be written."""
    if not rerun and (case.root / "steps" / RESULT_FILE).exists():
        raise ValueError(f"case already run: {case.case_id} holds steps/{RESULT_FILE}; rerun=True runs it again and applies its writes again")
    if not rerun and _cut_off_after_writes(case):
        return _Run(case, deps).finish_cut_off()
    return _Run(case, deps).result()


def _cut_off_after_writes(case: Case) -> bool:
    """Whether an earlier run of the case wrote or sent something: its write log holds a line, or messages/sent.jsonl exists."""
    log = case.root / LOG_FILE
    return (case.root / MESSAGES / SENT_FILE).exists() or (log.is_file() and bool(log.read_bytes().strip()))


class _Run:
    """One run of the pipeline on one case. It keeps what the steps have given so far, so that a failure at any step has a result."""

    def __init__(self, case: Case, deps: Deps):
        self.case, self.deps, self.settings = case, deps, deps.settings
        self.audit = Audit(case, deps.settings, started_at=deps.clock(), aid_version=deps.aid_version)
        self.decider = _RecordedDecider(deps.decider, self.audit)
        self.step, self.started = "start", time.monotonic()
        self.writing: str | None = None          # the write in progress, which the error of a failure at it names
        self.version: VersionChoice | None = None
        self.findings: Findings | None = None
        self.by_id: dict[str, Flag | Uncompared] = {}
        self.supplier: str | None = None
        self.po_lines: dict[str, DocLine] = {}   # the lines of the selected version by line id, which a question's table shows
        # the lines of the document by line id, the last of an id that repeats as the comparison takes them, whose price bases K01 reads
        self.doc_lines: dict[str, DocLine] = {}
        self.listed = False                          # the list "In Exact invoeren" was read for the selected version (entered)
        self.unread = False                          # that list could not be read: the case goes to the buyer (UNREAD_RULE)
        self.incomplete = 0                          # the lines the reading used leaves out: the case goes to the buyer (INCOMPLETE_RULE)
        self.scan_cut: CutOff | None = None          # the page of a scan is cut off at its bottom edge: the case goes to the buyer (SCAN_CUT_RULE)
        self.scan_dark: ReadBadly | None = None      # a page of a scan is read badly: the case goes to the buyer (SCAN_DARK_RULE)
        self.scan_total: TotalDisagrees | None = None    # the lines of a scan do not reach its printed total: the case goes to the buyer (SCAN_TOTAL_RULE)
        self.scan_turned: NotUpright | None = None   # a photo cannot be turned upright: the case goes to the buyer (SCAN_UPRIGHT_RULE)
        self.combined: list[Combined] = []           # the lines of the confirmation that were split into one part for each order line
        # the values a review item of a line that kept "total only" shows, by the line's id and its order line's (proven_by_amounts)
        self.unproven: dict[tuple[str, str], tuple[DocValue, DocValue]] = {}
        self.order_match: MatchResult | None = None  # the pairs of the check with the order in hand, when it gave the document
        self.ctx: CaseContext | None = None
        self.actions: list[Action] = []
        self.entries: list[WriteLogEntry] = []
        self.messages: list[dict] = []
        self.review_items: list[ReviewItem] = []
        # Follow-up (see the module docstring): the host follows up the cases it runs and the setting is on, so that a message that
        # could not be sent may wait for the next pass. `deferred` holds such messages until the run ends; `pending` those it keeps.
        self.defers = deps.follows_up and deps.settings.follow_up_messages
        self.deferred: list[UnsentMessage] = []
        self.pending: list[UnsentMessage] = []
        self.templates_tried = False                 # known_layout offered the document to the templates: the same look finds the same

    def result(self) -> CaseResult:
        """Run the steps and return the result, written and recorded, with the audit record saved."""
        try:
            self.steps()
            self.settle_unsent(failed=False)
            status, error = self.status(), None
        except Exception as exc:
            self.settle_unsent(failed=True)
            status, error = "failed", f"{type(exc).__name__}: {exc}" + (f" (write: {self.writing})" if self.writing else "")
            traced = not isinstance(exc, (ReaderError, WriterError)) or exc.__cause__ is not None
            self.audit.error(self.step, f"{error}\n{''.join(traceback.format_exception(exc)).rstrip()}" if traced else error)
        self.begin("result")
        result = CaseResult(case_id=self.case.case_id, status=status, version=self.version, findings=self.findings, actions=self.actions,
                            write_entries=self.entries, messages=self.messages, review_items=self.review_items,
                            digest_line=_digest_line(self.case.po_number, self.supplier, status, self.entries, self.settings.language,
                                                     self.case.kind),
                            error=error, supplier=self.supplier, unsent=self.pending)
        try:
            self.end(8, result)
        finally:
            self.audit.save(finished_at=self.deps.clock())
        return result

    def finish_cut_off(self) -> CaseResult:
        """The result of a case whose run was cut off after a write or a message (see the module docstring): review, one item, the
        entries of the write log, nothing written or sent. A write log that cannot be read is recorded as an error in the audit, and
        the item still sends the buyer to it."""
        self.begin("cut_off")
        for path in self.case.input_files:
            if path.is_file():
                self.audit.input(path)
        try:
            self.entries = WriteLog(self.case.root).entries()
        except ValueError as error:
            self.audit.error(self.step, f"{type(error).__name__}: {error}")
        for entry in self.entries:
            self.audit.write(entry)
        try:
            self.supplier = self.case.read_step("route")["context"]["supplier"] or None
        except (OSError, ValueError, KeyError, TypeError):
            self.supplier = None
        self.review(CUT_OFF, None)
        self.begin("result")
        result = CaseResult(case_id=self.case.case_id, status="review", version=None, findings=None, actions=[], write_entries=self.entries,
                            messages=[], review_items=self.review_items,
                            digest_line=_digest_line(self.case.po_number, self.supplier, "review", self.entries, self.settings.language,
                                                     self.case.kind),
                            supplier=self.supplier)
        try:
            self.end(8, result)
        finally:
            self.audit.save(finished_at=self.deps.clock())
        return result

    def steps(self) -> None:
        """Steps 01 to 07 of the module docstring."""
        for path in self.case.input_files:
            self.audit.input(path)
        if isinstance(self.deps.decider, LlmDecider):
            self.audit.model(*_decider_model(self.deps.decider), role="decider")

        self.begin("po_versions")
        versions = self.deps.store.candidates(self.case.po_number, self.case.kind) if self.case.po_number else []
        self.supplier = versions[-1].supplier if versions else None
        self.end(1, {"po_number": self.case.po_number, "versions": [version.model_dump(mode="json") for version in versions]})

        self.begin("read_document")
        checked = self.checked(versions)             # the check with the order in hand, when the run has a checker and it applies
        if checked is not None:
            doc, self.order_match = checked          # the model reports in the terms of the order: its price basis and its pack size are not settled
        else:
            doc = _settled(self.read(versions[-1:] if self.case.kind == "cart" else versions), self.case.input_files[0])
            doc = _packed(doc, self.case.input_files[0], self.settings)
        self.doc_lines = {line.line_id: line for line in doc.lines}
        self.end(2, doc)
        self.scan_cut = self.cut_scan(versions, doc)    # a scan whose item lines stop at the edge of its page is left to the buyer (SCAN_CUT_RULE)
        self.scan_dark = self.dark_scan(versions, doc)  # so is one whose page is read badly (SCAN_DARK_RULE),
        self.scan_total = self.total_scan(doc)          # one whose lines do not reach its printed total (SCAN_TOTAL_RULE)
        self.scan_turned = self.turned_scan()           # and a photo that cannot be turned upright (SCAN_UPRIGHT_RULE)

        self.begin("version")
        self.version = select_version(doc, versions[-1:] if self.case.kind == "cart" else versions, self.decider)
        po = next((version for version in versions if version.version == self.version.version), None)
        # the name the document prints, but never the heading of a try-out cart, which names the try-out shop and no supplier
        printed = None if self.case.kind == "cart" and tryout_case(self.case) else doc.supplier.value
        self.supplier = (po.supplier if po is not None else None) or self.supplier or printed
        self.end(3, self.version)

        self.begin("entered")
        po = self.entered(po)                        # from here on the version as Exact holds it by the marks of the list
        self.po_lines = {line.line_id: line for line in po.document.lines} if po is not None else {}

        self.begin("match")
        doc, self.combined = self.combine(doc, po)   # a line that states the sum of several order lines is split (step 04_combined)
        if po is None:
            match = None
        elif self.order_match is not None:
            match = self.order_match                 # the pairs the model gave with the order in hand: its lines are not split, nor paired again
        elif self.combined:
            match = match_parts(doc, po.document, self.combined, self.decider)
        else:
            match = match_lines(doc, po.document, self.decider)
        if match is not None and self.case.kind == "confirmation" and self.order_match is None:   # a free-text PO line and its answer in the supplier's own words
            match = pair_own_words(match, doc, po.document, self.decider)
        self.end(4, match if match is not None else {"skipped": NO_VERSION})

        self.begin("compare")
        compared = self.po_basis(po)                 # the version as the comparison reads it, `po` itself as it is for the rest
        in_pieces = self.in_pieces(doc, match, compared, po)    # the document as the comparison reads it, `doc` itself as it is for the rest
        read = self.proven(in_pieces, match, compared, po)      # and with a price proven by its total and a transport charge's quantity and unit
        if po is not None:
            self.findings = compare(match, read, compared, self.case.kind).model_copy(update={"version": self.version.version})
        self.end(5, self.findings if self.findings is not None else {"skipped": NO_VERSION})
        self.withdrawn(po)

        self.begin("route")
        nothing = Findings(version=None, flags=[], matches=[], uncompared=[])                     # nothing compared: R09 reviews the case
        findings = self.findings if self.findings is not None else nothing
        self.ctx = ctx = self.context(po)
        self.actions = route(findings, ctx, self.settings)
        guessed = GUESSED_CART if self.case.kind == "cart" else GUESSED_PO
        whole = [(INCOMPLETE_RULE, incomplete_reason(self.incomplete))] if self.incomplete else []   # lines left out: the buyer reads it
        whole += [(SCAN_CUT_RULE, SCAN_CUT_OFF)] if self.scan_cut else []                        # a scan cut off: lines are not on it
        whole += [(SCAN_DARK_RULE, SCAN_DARK)] if self.scan_dark else []                         # a page read badly: it cannot be trusted
        whole += [(SCAN_TOTAL_RULE, SCAN_TOTAL)] if self.scan_total else []                      # the lines found do not reach the printed total
        whole += [(SCAN_UPRIGHT_RULE, SCAN_UPRIGHT)] if self.scan_turned else []                 # a photo that cannot be turned upright
        whole += [(GUESSED_RULE, guessed)] if _guessed(self.case) else []                         # a guessed PO: the buyer checks it
        whole += [(UNREAD_RULE, UNREAD_LIST)] if self.unread else []                              # no list: the aid does not know what Exact holds
        if whole:                                    # the whole case goes to the buyer (see the module docstring)
            finding_ids = [flag.flag_id for flag in sorted(findings.flags, key=_id_order)] + _uncompared_ids(findings)
            unversioned = [Action(route="REVIEW", rule_id="R09", finding_ids=[], reason=NO_VERSION)] if findings.version is None else []
            self.actions = [Action(route="REVIEW", rule_id=whole[0][0], finding_ids=finding_ids, reason=whole[0][1]),
                            *(Action(route="REVIEW", rule_id=rule_id, finding_ids=[], reason=reason) for rule_id, reason in whole[1:]),
                            *unversioned]
        else:                                        # a price basis in doubt goes to the buyer under K01 (see the module docstring)
            self.actions = _basis_in_doubt(self.actions, findings, self.doc_lines)
        self.by_id = findings_by_id(findings)
        for action in self.actions:
            self.audit.decision(action.rule_id, _thresholds(action, ctx, self.settings), self.inputs(action, ctx), action.route)
        self.end(6, {"context": ctx.model_dump(mode="json"), "actions": [action.model_dump(mode="json") for action in self.actions]})

        self.begin("execute")
        self.execute()
        self.end(7, {"write_entries": [entry.model_dump(mode="json") for entry in self.entries], "messages": self.messages,
                     "review_items": [item.model_dump(mode="json") for item in self.review_items]})

    def begin(self, step: str) -> None:
        self.step, self.started = step, time.monotonic()

    def end(self, number: int, payload: BaseModel | dict) -> None:
        """Write the output of the step begun last to the case folder and record it in the audit, with the seconds since it began."""
        seconds = time.monotonic() - self.started
        self.case.write_step(number, self.step, payload)
        self.audit.step(self.step, payload, seconds)

    def entered(self, po: PoVersion | None) -> PoVersion | None:
        """The selected version with the values that the marks of the list "In Exact invoeren" say Exact holds laid over it (as_entered
        of aid/execution/by_hand.py; see the module docstring), for a case made from a try-out with the marks of the try-outs' changes
        too. The list is first brought in line with the PO as it stands (reconcile of that module, for this PO), so that a tick that a
        newer print contradicts counts no more. Step 03_entered is written, and recorded in the audit, only when a value was replaced,
        or when the list cannot be read and the version is therefore taken as it is (unread); a step file that an earlier attempt of
        the case left is removed when this run writes none. Without a selected version, and when the store cannot say when it was
        last given the version, nothing is laid over it."""
        written = False
        try:
            filed = filed_of(self.deps.store, po) if po is not None else None
            if filed is None:
                return po
            prepared = Path(self.settings.cases_root) / LIST_FOLDER
            try:
                reconcile(prepared, self.deps.store, Path(self.settings.cases_root), self.deps.clock(), po.po_number)
                laid, replaced = as_entered(po, prepared, filed, self.settings.authorization_limit, tryout_case(self.case))
            except OSError:                          # another program holds a file of the list, or it cannot be understood
                self.unread = written = True
                self.end(3, {"version": po.version, "replaced": [], "unread": True})
                return po
            self.listed = True
            if replaced:
                written = True
                self.end(3, {"version": po.version, "replaced": replaced})
            return laid
        finally:
            if not written:
                (self.case.root / "steps" / ENTERED_STEP).unlink(missing_ok=True)

    def combine(self, doc: Document, po: PoVersion | None) -> tuple[Document, list[Combined]]:
        """The confirmation with each line split that states the sum of the quantities of several lines of the selected version for one
        article (split_combined of aid/combined_lines.py; see "Two order lines confirmed as one line" in the module docstring), and the
        record of each split; the document as it is, and no record, with the setting combined_lines off, for a cart (split_combined
        splits a confirmation only), without a selected version, when the check with the order in hand gave the pairs (its model divides
        a combined line over its order lines itself, and the ids of its lines are the ids its pairs name), and when no line is split.
        When a line is split the lines of the document by id (doc_lines) are those of the split document. Step 04_combined is written,
        and recorded in the audit, only when a line was split; a step file that an earlier attempt of the case left is removed when the
        run splits nothing."""
        written = False
        try:
            if po is None or not self.settings.combined_lines or self.order_match is not None:
                return doc, []
            started = time.monotonic()
            split, combined = split_combined(doc, po.document)
            if combined:
                payload = {"combined": [record.model_dump(mode="json") for record in combined]}
                self.case.write_step(4, "combined", payload)
                self.audit.step("combined", payload, time.monotonic() - started)
                written = True
                self.doc_lines = {line.line_id: line for line in split.lines}
            return split, combined
        finally:
            if not written:
                (self.case.root / "steps" / COMBINED_STEP).unlink(missing_ok=True)

    def po_basis(self, po: PoVersion | None) -> Document | None:
        """The selected version's document as the comparison reads it (compared_po; see "The price basis" in the module docstring),
        None without a selected version. Step 05_po_basis is written, and recorded in the audit, only when the comparison reads a
        line otherwise than the version states it; a step file that an earlier attempt of the case left is removed when this run
        writes none."""
        written = False
        try:
            if po is None:
                return None
            started = time.monotonic()
            document, filled = compared_po(po.document, self.case.kind)
            if filled:
                payload = {"version": po.version, "filled": filled}
                written = True
                self.case.write_step(5, "po_basis", payload)
                self.audit.step("po_basis", payload, time.monotonic() - started)
            return document
        finally:
            if not written:
                (self.case.root / "steps" / PO_BASIS_STEP).unlink(missing_ok=True)

    def in_pieces(self, doc: Document, match: MatchResult | None, compared: Document | None, po: PoVersion | None) -> Document:
        """The document as the comparison reads it (see "The pack size" in the module docstring): with the setting pack_size_conversion on, for a
        confirmation, the line of each matched or split pair that its pack size converts is that line in the unit of its purchase order line (in_pieces of
        aid/readers/pack_size.py, with `compared`, the version as the comparison reads it); else `doc` as it is. Step 05_pack_size is written, and
        recorded in the audit, only when something was converted or a line with a pack size was left, and a step file that an earlier attempt of the case
        left is removed when this run writes none."""
        written = False
        try:
            if not self.settings.pack_size_conversion or self.case.kind != "confirmation" or match is None or compared is None or po is None:
                return doc
            started = time.monotonic()
            in_pieces, notes = pack_size.in_pieces(doc, match, compared)
            if notes["converted"] or notes["left"]:
                payload = {"version": po.version, **notes}
                written = True
                self.case.write_step(5, "pack_size", payload)
                self.audit.step("pack_size", payload, time.monotonic() - started)
            return in_pieces
        finally:
            if not written:
                (self.case.root / "steps" / PACK_SIZE_STEP).unlink(missing_ok=True)

    def proven(self, doc: Document, match: MatchResult | None, compared: Document | None, po: PoVersion | None) -> Document:
        """The document as the comparison reads it, given `doc`, which is the document as the step of the pack size gave it (in_pieces: a line
        in packs that converts stands in the order's unit and at its price per piece, so that a total is proven by the quantity in pieces; see
        "A price proven by its line total, and a transport charge" in the module docstring):
        with the setting proven_by_amounts on, for a confirmation, a transport charge given the quantity and the unit of its order line
        (settle_transport of aid/proven_amounts.py) and a line that prints a line total and no price given the price of its order line
        (prove_by_total, which reads the text lines of the case's first file when a line needs them), both with `compared`, the version as
        the comparison reads it; else `doc` as it is. A transport charge that pair_own_words paired (a pair of basis "model") is a pair of
        `match` like any other. Step 05_amounts is written, and recorded in the audit, only when a line or a charge
        was looked at, and the values that the review item of each line that kept "total only" shows are kept (unproven_values); a step
        file that an earlier attempt of the case left is removed when this run writes none."""
        written = False
        self.unproven = {}
        try:
            if not self.settings.proven_by_amounts or self.case.kind != "confirmation" or match is None or compared is None or po is None:
                return doc
            started = time.monotonic()
            read, charges = settle_transport(doc, compared, match)
            parts = {part.line_id for record in self.combined for part in record.parts}      # their printed total is that of all the parts
            read, totals = prove_by_total(read, compared, match, Path(self.case.input_files[0]), parts)
            if totals or charges:
                payload = {"version": po.version, "totals": [total.model_dump(mode="json") for total in totals],
                           "charges": [charge.model_dump(mode="json") for charge in charges]}
                written = True
                self.case.write_step(5, "amounts", payload)
                self.audit.step("amounts", payload, time.monotonic() - started)
                self.unproven = {(total.line_id, total.po_line_id): shown for total in totals if (shown := unproven_values(total)) is not None}
            return read
        finally:
            if not written:
                (self.case.root / "steps" / AMOUNTS_STEP).unlink(missing_ok=True)

    def withdrawn(self, po: PoVersion | None) -> None:
        """Take off the list the open changes of the lines whose value this case's document names again as the marks say Exact holds
        it (withdraw of aid/execution/by_hand.py): a later document asked another value, and the supplier returns to the entered one.
        Only for a case that was compared with the list read, whose PO is no guess, whose reading left out no line and whose scan is not
        cut off, read badly or turned too far, and whose lines reach the total it prints; a list that cannot be written just then keeps
        its rows."""
        if (po is None or self.findings is None or not self.listed or _guessed(self.case) or self.incomplete
                or self.scan_cut or self.scan_dark or self.scan_total or self.scan_turned):
            return
        confirmed = {(match.po_line_ids[0], match.field) for match in self.findings.matches
                     if match.field in LIST_FIELDS.values() and len(match.po_line_ids) == 1}
        try:
            if confirmed:
                withdraw(po, Path(self.settings.cases_root) / LIST_FOLDER, confirmed, self.deps.clock(), f"case {self.case.case_id}",
                         tryout_case(self.case))
        except OSError:
            pass

    def net(self, name: str, step_file: str, judge: Callable[[], BaseModel | None]) -> BaseModel | None:
        """The evidence of a judge of a scan (see "A scan cut off at its edge" and "More nets of a scan" in the module docstring), or None. Only
        with the setting scan_reading on and for a confirmation: `judge` is called, and judges the first file of the case, which is the
        searchable copy of a scan (a PDF that is no copy gives None at once). The step `name` (file `step_file`) is written, and recorded in
        the audit, only when the judge finds something; a step file that an earlier attempt of the case left is removed when this run writes
        none."""
        written = False
        try:
            if not self.settings.scan_reading or self.case.kind != "confirmation":
                return None
            started = time.monotonic()
            found = judge()
            if found is not None:
                written = True
                self.case.write_step(2, name, found)
                self.audit.step(name, found, time.monotonic() - started)
            return found
        finally:
            if not written:
                (self.case.root / "steps" / step_file).unlink(missing_ok=True)

    def cut_scan(self, versions: list[PoVersion], doc: Document) -> CutOff | None:
        """The evidence that the page of a scan is cut off at its bottom edge (cut_off of aid/readers/cut_off.py; see "A scan cut off at
        its edge" in the module docstring), or None. A line is an item line when it holds, as a word of its own, an item code of the PO's
        versions or of a line of the reading. Step 02_cut_off is written as net says."""
        return self.net("cut_off", SCAN_CUT_STEP, lambda: cut_off(self.case.input_files[0], _item_codes(versions, doc)))

    def dark_scan(self, versions: list[PoVersion], doc: Document) -> ReadBadly | None:
        """The evidence that a page of a scan is read badly (read_badly of aid/readers/scan_nets.py; see "More nets of a scan"), or None.
        Step 02_read_badly is written as net says."""
        return self.net("read_badly", SCAN_DARK_STEP, lambda: read_badly(self.case.input_files[0], _item_codes(versions, doc)))

    def total_scan(self, doc: Document) -> TotalDisagrees | None:
        """The evidence that the lines of a scan do not add up to the total it prints (total_disagrees of aid/readers/scan_nets.py, given the
        reading), or None. Step 02_total_disagrees is written as net says."""
        return self.net("total_disagrees", SCAN_TOTAL_STEP, lambda: total_disagrees(self.case.input_files[0], doc))

    def turned_scan(self) -> NotUpright | None:
        """The evidence that a photo cannot be turned upright (not_upright of aid/readers/scan_nets.py), or None. Step 02_not_upright is
        written as net says."""
        return self.net("not_upright", SCAN_UPRIGHT_STEP, lambda: not_upright(self.case.input_files[0]))

    def is_copy_of_a_scan(self, path: Path) -> bool:
        """Whether the PDF is the searchable copy of a scan, for the check with the order in hand, which does not apply to one: a file
        with the record of the text recognition beside it (ocr_record of aid/readers/ocr_text.py). Only with the setting scan_reading on
        (the caller asks only then): a record beside a PDF means nothing while it is off, and is never read, so that a file with a
        `<name>.ocr.json` next to it is checked as any PDF was before package P31. A record that cannot be read (ocr_record raises
        ValueError) makes the file a copy whose record is unreadable, and that counts as a copy: the check is not asked, since the
        model's reading of such a file could not be proven against the record that it must be proven against, and the case does not
        fail on it here: the reader, which reads the record again, says what to do with it."""
        try:
            return ocr_record(path) is not None
        except ValueError:
            return True

    def checked(self, versions: list[PoVersion]) -> tuple[Document, MatchResult] | None:
        """Step 02 by the check with the order in hand (see that paragraph of the module docstring): the Document and the pairs of
        the checker's answer for a confirmation in a PDF whose PO has exactly one stored version; None when the run has no
        checker, when the check does not apply, and when the checker raises, so that the confirmation is then read as before.
        The check does not apply to the searchable copy of a scan (package P31): a file with the record of the text recognition
        beside it (ocr_record of aid/readers/ocr_text.py; only with the setting scan_reading on, never otherwise, so that with it off the
        check is what it was; a record that cannot be read makes the file a copy whose record is unreadable, left to the reader as a
        copy is, see is_copy_of_a_scan) is left to the reader, which proves each value of a scan against that
        text, as the owner chose on 7 December 2026. Step 02_order_check is written, and recorded in the audit, whenever the
        checker was asked; a step file that an earlier attempt of the case left is removed when this run writes none."""
        record, started = None, time.monotonic()
        try:
            checker = self.deps.checker
            if checker is None or self.case.kind != "confirmation" or len(versions) != 1 or not self.case.input_files:
                return None
            path, ordered = self.case.input_files[0], versions[0].document
            if path.suffix.lower() != ".pdf":
                return None
            if self.settings.scan_reading and self.is_copy_of_a_scan(path):
                return None                          # the searchable copy of a scan: the reader reads it, its values proven by the text recognition
            try:
                doc, match, responses, check = checker(path, ordered)
            except ReaderError as error:             # refused, or an answer that cannot be used: the confirmation is read as before
                if error.response is not None:
                    self.audit.call("reader", error.response)
                record = {"used": False, "reason": f"{type(error).__name__}: {error}"}
                return None
            except Exception as error:               # whatever else stops the check, the confirmation is read as before
                record = {"used": False, "reason": f"{type(error).__name__}: {error}"}
                return None
            for response in responses:               # the question and the form
                self.audit.call("reader", response)
            self.audit.model(responses[-1].model, f"check_order:{CHECK_VERSION}", question_request(path, ordered).system, role="reader")
            record = {"used": True, "prompt_version": CHECK_VERSION, **check}
            return doc, match
        finally:
            if record is None:
                (self.case.root / "steps" / ORDER_CHECK_STEP).unlink(missing_ok=True)
            else:
                self.case.write_step(2, "order_check", record)
                self.audit.step("order_check", record, time.monotonic() - started)
            if record is not None and record["used"]:    # for the owner to read: what went out and what the model said, as plain text
                (self.case.root / ORDER_CHECK_TEXT).write_text(
                    f"The question that was sent, with the confirmation as its document:\n\n{record['question']}\n\n"
                    f"The answer, in the model's own words:\n\n{record['free_answer']}\n", encoding="utf-8")
            else:
                (self.case.root / ORDER_CHECK_TEXT).unlink(missing_ok=True)

    def read(self, versions: list[PoVersion]) -> Document:
        """Step 02: the case's first input file, read by deps.reader (read_once), and once more when a reading by an AI service left
        out lines that stand on the document (see "An incomplete reading" in the module docstring): `versions` are the PO's versions
        the document may answer, whose item codes are looked for. Step 02_completeness is written, and recorded in the audit, only
        when the first reading left out a line; a step file that an earlier attempt of the case left is removed when this run writes
        none."""
        if not self.case.input_files:
            raise ValueError(f"case {self.case.case_id} has no document to read")
        path = self.case.input_files[0]
        written = False
        (self.case.root / "steps" / TEMPLATE_AFTER_FAILURE_STEP).unlink(missing_ok=True)    # this run writes it only when the service fails
        try:
            if (known := self.known_layout(path, versions)) is not None:
                return known
            try:
                doc, response = self.read_once(path)
            except ReaderError as error:             # the AI service could not read the document: the templates may (module docstring)
                if (after := self.after_service_failure(path, versions, error)) is None:
                    raise
                return after
            codes = _po_codes(versions) if _llm_prompt_version(doc) is not None else []
            text = _text_layer(path) if codes else ""
            left_out = _left_out(doc, codes, text)
            if not left_out:
                return doc
            started = time.monotonic()
            readings = [(doc, response, left_out, None)]
            try:
                second, again = self.read_once(path)
                readings.append((second, again, _left_out(second, codes, text), None))
            except ReaderError as error:             # no second reading: the first one stays, with what it leaves out
                readings.append((None, error.response, None, f"{type(error).__name__}: {error}"))
            usable = [number for number, (reading, _, _, _) in enumerate(readings) if reading is not None]
            used = min(usable, key=lambda number: len(readings[number][2]))     # the fewest lines left out, the first on a tie
            doc, self.incomplete = readings[used][0], len(readings[used][2])
            asked = None
            if self.incomplete and self.settings.reread_missing_lines and self.deps.lines_reader is not None and readings[used][1] is not None:
                doc, self.incomplete, asked = self.ask_for_lines(path, doc, readings[used][1], readings[used][2], codes, text)
            payload = {"used": used + 1, "complete": not self.incomplete,
                       "readings": [_reading_record(*reading, used=number == used) for number, reading in enumerate(readings)]}
            if asked is not None:
                payload["lines_asked"] = asked
            written = True
            self.case.write_step(2, "completeness", payload)
            self.audit.step("completeness", payload, time.monotonic() - started)
            return doc
        finally:
            if not written:
                (self.case.root / "steps" / COMPLETENESS_STEP).unlink(missing_ok=True)

    def ask_for_lines(self, path: Path, doc: Document, answer: LlmResponse, left_out: list[str], codes: list[str],
                      text: str) -> tuple[Document, int, dict]:
        """The one more request for the lines the reading used left out (see "Lines asked for once more" in the module docstring): the
        item codes `left_out` are asked of the service of the reader (Deps.lines_reader), with the answer of the reading `doc` came
        from, and the call is recorded in the audit. Returns the reading to use, the number of lines it leaves out, and the record of
        the request for step 02_completeness. The merged reading is the one to use when every line the service gave carries one of
        the codes asked for and the check against the text layer `text`, with all the codes of the PO's versions (`codes`), finds
        nothing left out; otherwise `doc` stays, with the count it had, and the record says why. A ReaderError of the request leaves
        `doc` too, with the error in the record; any other failure is raised. With the setting pack_size_conversion on the request also
        asks for the pack size of each line (pack_size=True), as the reading did, and the pack sizes of the merged reading are settled
        over the whole document."""
        asked = {"pack_size": True} if self.settings.pack_size_conversion else {}     # P31: as the reader is asked, and as before when off
        try:
            merged, response = self.deps.lines_reader(path, self.case.kind, answer, left_out, **asked)
        except ReaderError as error:
            if error.response is not None:
                self.audit.call("reader", error.response)
            return doc, len(left_out), {"codes": left_out, "merged": False, "error": f"{type(error).__name__}: {error}", **_tokens(error.response)}
        self.audit.call("reader", response)
        added = merged.lines[len(doc.lines):]
        if foreign := [line for line in added if not _carries(line, left_out)]:
            refused = _foreign_lines(foreign)
        elif still := _left_out(merged, codes, text):
            refused = _still_left_out(still)
        else:
            return merged, 0, {"codes": left_out, "merged": True, "added": len(added), **_tokens(response)}
        return doc, len(left_out), {"codes": left_out, "merged": False, "refused": refused,
                                    "lines": [line.model_dump(mode="json") for line in added], **_tokens(response)}

    def known_layout(self, path: Path, versions: list[PoVersion]) -> Document | None:
        """The reading of a layout template when the option template_first applies and that reading is whole, else None (see
        "Known layouts first" in the module docstring). Step 02_template_first is written, and recorded in the audit, whenever the
        option applies; a step file that an earlier attempt of the case left is removed when this run writes none."""
        record = None
        try:
            if not _template_first(self.settings, path, self.case.kind):
                return None
            started = time.monotonic()
            self.templates_tried = True
            name, doc, reason = self.try_templates(path, versions)
            record = {"read_by": "service" if reason else "template", "template": name, "reason": reason}
            self.case.write_step(2, "template_first", record)
            self.audit.step("template_first", record, time.monotonic() - started)
            return None if reason else doc
        finally:
            if record is None:
                (self.case.root / "steps" / TEMPLATE_FIRST_STEP).unlink(missing_ok=True)

    def try_templates(self, path: Path, versions: list[PoVersion]) -> tuple[str | None, Document | None, str | None]:
        """The document offered to the layout templates: the name of the template that fitted, or None; its reading, when it was read;
        and why that reading is not used, in plain words, or None when it is whole (_not_whole) and so is used. Whatever stops the
        template reader is a reason, never an error of the run."""
        template, doc = None, None
        try:
            template = detect_template(path, load_templates())
            reason = NO_TEMPLATE
            if template is not None:
                doc = read_with_template(path, template)
                reason = _not_whole(doc, _po_codes(versions), path)
        except Exception as error:
            reason = f"{TEMPLATE_FAILED}{type(error).__name__}: {error}"
        return template.name if template else None, doc, reason

    def after_service_failure(self, path: Path, versions: list[PoVersion], error: ReaderError) -> Document | None:
        """The reading of a layout template when the reader failed because the AI service could not read the document, the setting
        templates_after_service_failure applies and that reading is whole (see "Templates after a failure of the service" in the
        module docstring); else None, and the caller raises the reader's own error. Step 02_template_after_failure is written, and
        recorded in the audit, whenever the templates were offered."""
        if (not _templates_after_failure(self.settings, path, self.case.kind) or not _service_could_not_read(error)
                or self.templates_tried):
            return None
        started = time.monotonic()
        name, doc, reason = self.try_templates(path, versions)
        record = {"service_failure": str(error), "read_by": "none" if reason else "template", "template": name, "reason": reason}
        self.case.write_step(2, "template_after_failure", record)
        self.audit.step("template_after_failure", record, time.monotonic() - started)
        return None if reason else doc

    def read_once(self, path: Path) -> tuple[Document, LlmResponse | None]:
        """One reading of the document by deps.reader, and the model's response when the reader returns it. The call is then
        recorded, and for a reading by the LLM reader its model too; a ReaderError that carries the model's last answer has that call
        recorded before it is raised."""
        try:
            read = self.deps.reader(path, self.case.kind)
        except ReaderError as error:
            if error.response is not None:
                self.audit.call("reader", error.response)
            raise
        if not isinstance(read, tuple):
            return read, None
        doc, response = read
        self.audit.call("reader", response)
        if (prompt_version := _llm_prompt_version(doc)) is not None:
            # the prompt the request carried, which the reader that built the request names on the response; for an answer that names none
            # (a reader that is no read_supplier_document) the prompt of the request as reading_request makes it for a route with pictures,
            # and with the pack size when the setting asks for it
            system = (response.system if getattr(response, "system", None) is not None
                      else reading_request(path, self.case.kind, prompt_version, pack_size=self.settings.pack_size_conversion).system)
            self.audit.model(response.model, prompt_version, system, role="reader")
        return doc, response

    def context(self, po: PoVersion | None) -> CaseContext:
        """The context of the routing (see the module docstring)."""
        lines = po.document.lines if po is not None else []
        supplier = self.supplier or ""
        return CaseContext(supplier=supplier, po_number=self.case.po_number or "", version=self.version.version,
                           po_date=_by_line(lines, "delivery_date"), po_basis=_by_line(lines, "price_basis"),
                           po_item_code=_by_line(lines, "item_code"), po_above_authorization=po.above_authorization if po is not None else None,
                           supplier_lead_time_days=self.settings.supplier_lead_times.get(supplier),
                           cases_seen_for_supplier=_closed_cases(self.settings.cases_root, supplier, self.case.case_id),
                           document_path=str(self.case.input_files[0]), kind=self.case.kind)

    def covered(self, action: Action) -> list[dict]:
        """The findings an action covers, with their values, as JSON."""
        return [self.by_id[finding_id].model_dump(mode="json") for finding_id in action.finding_ids if finding_id in self.by_id]

    def inputs(self, action: Action, ctx: CaseContext) -> dict:
        """What the action's rule was applied to: the findings it covers, with their values, and the facts of the case the rules read;
        for K01 also the price basis of each document line in doubt that its findings name, by line id, as step 02 holds it."""
        inputs = {"finding_ids": action.finding_ids, "findings": self.covered(action),
                  "context": {"supplier": ctx.supplier, "kind": ctx.kind, "version": ctx.version, "cases_seen_for_supplier": ctx.cases_seen_for_supplier,
                              "supplier_lead_time_days": ctx.supplier_lead_time_days, "po_above_authorization": ctx.po_above_authorization}}
        if action.rule_id == BASIS_RULE:
            lines = [self.doc_lines[line_id] for finding_id in action.finding_ids for line_id in self.by_id[finding_id].doc_line_ids]
            inputs["price_basis"] = {line.line_id: line.price_basis.model_dump(mode="json") for line in lines
                                     if line.price_basis.doubt is not None}
        return inputs

    def execute(self) -> None:
        """Step 07: the actions in their order (see the module docstring). A case made from a try-out writes through the prepared writer
        only (tryout_writer of aid/tryout_mark.py)."""
        log = WriteLog(self.case.root)
        writer = tryout_writer(self.deps.writer, self.settings) if tryout_case(self.case) else self.deps.writer
        stopped = None                               # why no later operation goes to the writer, once a write waits for the buyer
        for action in self.actions:
            if action.route == "AUTO":
                evidence = {"finding_ids": action.finding_ids, "findings": self.covered(action)}
                finding_id = action.finding_ids[0] if action.finding_ids else None
                made = []                                # the operations of the action that were made, or prepared by design
                for op in action.ops:
                    if stopped is not None:
                        self.review(f"{stopped} ({_write_name(action.rule_id, op)})", finding_id)
                        continue
                    self.writing = _write_name(action.rule_id, op)
                    entry = writer.apply(op, self.case.case_id, action.rule_id, evidence, self.deps.clock())
                    self.entries.append(entry)       # recorded before the log is written, so that no change is without a record
                    self.audit.write(entry)
                    if (reason := _waits_for_the_buyer(entry)) is not None:
                        self.review(reason, finding_id, entry.entry_id)
                        stopped = NOT_APPLIED_LOOK if reason in LOOKS else NOT_APPLIED
                    else:
                        made.append(op)
                    log.append(entry)
                    self.writing = None
                if action.rule_id == "R10" and made:
                    self.message(action, REAPPROVAL, [_change(op) for op in made], made)
            elif action.route == "ASK":
                self.message(action, action.message.template, action.message.items)
            else:
                self.review_findings(action.reason, action.finding_ids)

    def review(self, reason: str, finding_id: str | None, entry_id: str | None = None) -> None:
        """Add a review item about the finding, with its field and, for a flag, its values (for a line that kept "total only", what
        unproven_values says); entry_id names the write it is about."""
        finding = self.by_id.get(finding_id) if finding_id is not None else None
        flag = finding if isinstance(finding, Flag) else None
        po_value, doc_value = (flag.po_value, flag.doc_value) if flag else self.unproven_values(finding)
        self.review_items.append(ReviewItem(item_id=f"RI{len(self.review_items) + 1}", finding_id=finding_id, reason=reason,
                                            field=finding.field if finding is not None else None, po_value=po_value, doc_value=doc_value,
                                            entry_id=entry_id))

    def unproven_values(self, finding: Flag | Uncompared | None) -> tuple[DocValue | None, DocValue | None]:
        """The values the review item of a line that kept "total only" shows, when the step of proven_by_amounts looked at the line: the
        order's price times the quantity and the amounts printed on the line's row. None and None for any other finding."""
        if isinstance(finding, Uncompared) and finding.reason == "total only" and len(finding.po_line_ids) == 1 and len(finding.doc_line_ids) == 1:
            return self.unproven.get((finding.doc_line_ids[0], finding.po_line_ids[0]), (None, None))
        return None, None

    def review_findings(self, reason: str, finding_ids: list[str]) -> None:
        """A review item for each of the findings, or one item without a finding when there are none (an action about the whole case)."""
        for finding_id in finding_ids or [None]:
            self.review(reason, finding_id)

    def message(self, action: Action, template: str, items: list[dict], made: list[WriteOp] | None = None) -> None:
        """Send a message of the action through the mailer and record it (see the module docstring): the question of an ASK action to
        the supplier, or, given the changes it made, the request of an R10 action to the approver. Nothing about a case made from a
        try-out is sent (aid/tryout_mark.py)."""
        if tryout_case(self.case):
            self.record(action, template, items, TRYOUT_NOT_SENT)
            self.review_findings(NOTHING_SENT, action.finding_ids)
            return
        if self.deps.mailer is None:
            self.record(action, template, items, NOT_SENT)
            return
        mailer = self.deps.mailer
        route = mailer.current() if hasattr(mailer, "current") else mailer     # the mailer of send_via "auto" judges once per message
        if (cause := getattr(route, "unrouted", None)) is not None:              # nothing can send it: no file, nothing counts as asked
            self.record(action, template, items, f"not sent ({UNROUTED_WORDS.get(cause, cause)})", cause=cause)
            self.unsent(action, template, items, made)
            return
        message, from_sender = self.compose(template, items, made)
        if message is None:
            self.record(action, template, items, f"not sent ({UNADDRESSED})")
            self.review_findings(UNADDRESSED, action.finding_ids)
            return
        unconfirmed, whence = {}, ({"address_from": SENDER_ADDRESS} if from_sender else {})     # the sender's address: said so (P26)
        try:
            sent = route.send(message)
        except NotOwnAddress:                        # the test mode: an address of the message is none of the owner's own
            self.record(action, template, items, f"not sent ({UNROUTED_WORDS[TEST_MODE]})", cause=TEST_MODE, **whence)
            self.review_findings(UNSENT, action.finding_ids)
            return
        except HandOverUnconfirmed as doubt:         # it may have left: recorded as sent, so that a reply finds its case, and not sent again
            sent, unconfirmed = doubt.record, {"unconfirmed": True}
        except Exception as error:                   # whatever stops the mailer, the run goes on and the buyer sends the message
            self.record(action, template, items, f"not sent ({type(error).__name__})", error=f"{type(error).__name__}: {error}", **whence)
            self.unsent(action, template, items, made, message, whence)
            return
        self.record(action, template, items, SENT, message_id=sent.message_id, to=sent.to, subject=sent.subject, sent_at=sent.sent_at,
                    refused_cc=sent.refused_cc, **unconfirmed, **whence)
        record_sent(self.case, sent)                 # after the result and the audit, so that a message sent is never without a record

    def compose(self, template: str, items: list[dict], made: list[WriteOp] | None) -> tuple[Message | None, bool]:
        """The message of a question to the supplier, or, given the changes made, of the request to the approver; and whether its
        address is the sender the case kept (supplier_address). None for a question without an address."""
        if made is not None:
            return render_reapproval(made, self.ctx, self.settings).model_copy(update={"case_id": self.case.case_id}), False
        address, from_sender = supplier_address(self.settings, self.ctx.supplier, self.case)
        if address is None:
            return None, False
        spec = MessageSpec(template=template, items=[self.with_po_line(item) for item in items])
        return render(spec, self.case, self.ctx, self.settings, address), from_sender

    def unsent(self, action: Action, template: str, items: list[dict], made: list[WriteOp] | None, message: Message | None = None,
               whence: dict[str, str] | None = None) -> None:
        """A message that could not be sent, though the mailer may send it at a later try (it raised, or nothing can send it just
        now), after its record was made. Without follow-up, each finding of its action is a review item at once. With follow-up (the
        host follows up and the setting is on) it is kept for the next pass (see "Follow-up" in the module docstring) as long as
        nothing else brings the case to the buyer: no REVIEW action and no review item so far, and settle_unsent decides again at the
        end of the run. `message` is the message as it was made, and `whence` where its address came from; a message not made yet
        (nothing can send it) is made now, and one that cannot be made is a review item as without follow-up."""
        if self.defers and not self.review_items and not any(other.route == "REVIEW" for other in self.actions):
            if message is None:
                try:
                    message, from_sender = self.compose(template, items, made)
                except Exception:
                    message, from_sender = None, False
                whence = {"address_from": SENDER_ADDRESS} if from_sender else {}
            if message is not None:
                self.deferred.append(UnsentMessage(rule_id=action.rule_id, template=template, items=items, finding_ids=action.finding_ids,
                                                   message=message, whence=whence or {}, at=self.deps.clock().isoformat(),
                                                   index=len(self.messages) - 1))
                return
        self.review_findings(UNSENT, action.finding_ids)

    def settle_unsent(self, failed: bool) -> None:
        """At the end of the run, the messages kept for the next pass: they stay kept (`pending`, which the result holds) when nothing
        brings the case to the buyer, so that it waits for them. When the case comes to the buyer all the same (a review item came
        after they were kept, or the run failed) they become review items now, as without follow-up: the buyer sends them."""
        deferred, self.deferred = self.deferred, []
        if deferred and not failed and not self.review_items:
            self.pending = deferred
            return
        for entry in deferred:
            self.review_findings(UNSENT, entry.finding_ids)

    def record(self, action: Action, template: str, items: list[dict], status: str, error: str | None = None,
               **sent: str | list[str] | int) -> None:
        """Record a message in the result and the audit; the audit also keeps the error of a message the mailer could not send."""
        record = {"rule_id": action.rule_id, "template": template, "items": items, "finding_ids": action.finding_ids, "status": status,
                  "timestamp": self.deps.clock().isoformat()} | sent
        self.messages.append(record)
        self.audit.message(record if error is None else record | {"error": error})

    def with_po_line(self, item: dict) -> dict:
        """An item of a question for the message to show, the routing's keys kept: its line is its po_line_ids as the routing joins them
        ("1, 2"), with the item code and the description of the first of them in the selected version. An item without such a line (an
        extra line) stays as it is."""
        return _with_po_line(item, self.po_lines)

    def status(self) -> Status:
        if self.review_items:
            return "review"
        return "waiting" if self.pending or any(action.route == "ASK" for action in self.actions) else "closed"


def _with_po_line(item: dict, po_lines: dict[str, DocLine]) -> dict:
    """An item of a question as the message shows it: its line is its po_line_ids as the routing joins them ("1, 2"), with the item
    code and the description of the first of them among `po_lines`, the lines of the selected version by line id. An item without
    such a line (an extra line) stays as it is."""
    line = po_lines.get(item["po_line_ids"].partition(", ")[0])
    if line is None:
        return item
    return item | {"line_id": item["po_line_ids"], "item_code": _shown(line.item_code), "description": _shown(line.description)}


class _RecordedDecider:
    """The run's decider, recording each of its answers as a call in the audit."""

    def __init__(self, decider: Decider, audit: Audit):
        self.decider, self.audit, self.name = decider, audit, decider.name

    def decide(self, d: Decision) -> DecisionAnswer:
        answer = self.decider.decide(d)
        self.audit.call("decider", answer)
        return answer


# --- the readers ---

def read_with_parser(path: Path, kind: str) -> Document:
    """The reader of a run that needs no model. A PDF confirmation is read by the parser baseline (aid/readers/supplier_parser.py): the
    first layout template that detect_template finds reads the PDF. A cart page saved as HTML (is_cart_page: .html or .htm) is read by
    the cart reader (read_cart_html of aid/readers/cart.py), whose ReaderError "no cart table in <file name>" fails a page without a cart
    table. What else it cannot read raises ReaderError, whose text begins "no template for <file name>", so that the case fails as
    unreadable: a cart screenshot (the LLM reader's) or any other file, a PDF no template fits (a scan has no text, so none does) and a
    PDF its template does not fit after all (the ValueError of read_with_template, whose text follows and which stays the ReaderError's
    cause)."""
    path = Path(path)
    if is_cart_page(path, kind):
        return read_cart_html(path)
    if kind != "confirmation" or path.suffix.lower() != ".pdf":
        raise ReaderError(f"no template for {path.name}: the parser reads PDF confirmations and HTML cart pages only")
    template = detect_template(path, load_templates())
    if template is None:
        raise ReaderError(f"no template for {path.name}")
    try:
        return read_with_template(path, template)
    except ValueError as error:
        raise ReaderError(f"no template for {path.name}: {error}") from error


def compared_po(po: Document, kind: str) -> tuple[Document, list[str]]:
    """The PO as the comparison reads it for a document of `kind`, and the ids of the lines it reads otherwise than the PO states
    them (see "The price basis" in the module docstring): for a confirmation, whose price bases are settled, a copy in which each
    line that states no price basis is per one (fill_po_basis of aid/readers/price_basis.py); for a cart, whose lines are not
    settled, the PO as it stands, so that a cart line and a PO line that both state no basis are compared as they are."""
    return fill_po_basis(po) if kind == "confirmation" else (po, [])


def _settled(doc: Document, path: Path) -> Document:
    """A reading of a confirmation with the price basis of each line settled (settle of aid/readers/price_basis.py) with the text rows
    of its PDF, none for a scan or a picture; a reading by the LLM reader as it is, since that reader settles its own
    (aid/readers/supplier_llm.py), and a document of another kind as it is."""
    if doc.kind != "confirmation" or doc.reader.startswith("llm:"):
        return doc
    return settle(doc, extract_rows(path) if Path(path).suffix.lower() == ".pdf" else [])


def _packed(doc: Document, path: Path, settings: Settings) -> Document:
    """A reading of a confirmation with the pack size of each line settled (settle_file of aid/readers/pack_size.py, with the text rows of its PDF, and
    for a searchable copy of a scan the lines text recognition read) when the setting pack_size_conversion is on; the reading as it is otherwise, and a
    document of another kind. A reading the LLM reader settled with the pack sizes is settled to itself."""
    if not settings.pack_size_conversion or doc.kind != "confirmation":
        return doc
    return pack_size.settle_file(doc, path)


def _template_first(settings: Settings, path: Path, kind: str) -> bool:
    """Whether the option template_first applies to the document (see "Known layouts first" in the module docstring): the option is
    on, the settings name an AI reader, and the document is a confirmation PDF with a text layer. A PDF whose text cannot be read
    goes as without the option."""
    if not (settings.template_first and settings.reader in AI_READERS and kind == "confirmation"):
        return False
    return _text_pdf(path, kind)


def _templates_after_failure(settings: Settings, path: Path, kind: str) -> bool:
    """Whether the setting templates_after_service_failure applies to the document (see "Templates after a failure of the service" in
    the module docstring): the setting is on and the document is a confirmation PDF with a text layer, as for template_first, none of
    whose pages is a picture (picture_pages of aid/readers/ocr_text.py: a scanned page, a picture under a head of text). A template
    reads the text and leaves such a page out, and a line that stands on it would then read as a line the confirmation leaves out,
    which no check of the text can tell. A PDF whose pages cannot be judged goes as without the setting. The reader of the settings is
    not asked here: the failure itself says that a service was asked, or refused."""
    if not (settings.templates_after_service_failure and kind == "confirmation" and _text_pdf(path, kind)):
        return False
    from aid.readers.ocr_text import picture_pages      # here: only a document the service failed gets this look, and no run needs the module
    try:
        return not picture_pages(path)
    except Exception:
        return False


def _text_pdf(path: Path, kind: str) -> bool:
    """Whether the document is a PDF with a text layer that is no cart page, which is what a layout template reads. A PDF whose text
    cannot be read is not."""
    path = Path(path)
    if is_cart_page(path, kind) or path.suffix.lower() != ".pdf":
        return False
    try:
        return bool(extract_lines(path))
    except Exception:
        return False


def _service_could_not_read(error: Exception) -> bool:
    """Whether the error of a reader says that the AI service could not read the document: a ReaderError whose text begins
    SERVICE_COULD_NOT_READ (see "Templates after a failure of the service" in the module docstring)."""
    return isinstance(error, ReaderError) and str(error).startswith(SERVICE_COULD_NOT_READ)


def _not_whole(doc: Document, codes: list[str], path: Path) -> str | None:
    """Why a template's reading is not whole, in plain words, or None when it is: it has no lines, a line has no quantity or no unit
    price that could be read (a DocValue whose value is None), or item codes of the PO (`codes`) stand in the text layer of the
    document while no read line carries them (_left_out, the check of an incomplete reading)."""
    if not doc.lines:
        return NO_LINES
    for line in doc.lines:
        if line.quantity.value is None:
            return f"line {line.line_id} has no quantity that could be read"
        if line.unit_price.value is None:
            return f"line {line.line_id} has no price that could be read"
    left_out = _left_out(doc, codes, _text_layer(path)) if codes else []
    if len(left_out) == 1:
        return f"1 item code of the order stands in the document but in no line of the template reading: {left_out[0]}"
    if left_out:
        return (f"{len(left_out)} item codes of the order stand in the document but in no line of the template reading: "
                f"{', '.join(left_out)}")
    return None


def _llm_prompt_version(doc: Document) -> str | None:
    """The prompt version of a reading by the LLM reader, which names its reader "llm:<client name>:<prompt version>"; None for any
    other reader."""
    return doc.reader.rpartition(":")[2] if doc.reader.startswith("llm:") else None


def _po_codes(versions: list[PoVersion]) -> list[str]:
    """The item codes of the lines of the PO's versions, each once, the latest version's first, in the order of its lines."""
    codes = {}
    for version in reversed(versions):
        for line in version.document.lines:
            if (code := line.item_code.value) and _squashed(code):
                codes.setdefault(_squashed(code), code.strip())
    return list(codes.values())


def _item_codes(versions: list[PoVersion], doc: Document) -> list[str]:
    """The item codes by which an item line of a scan is told: those of the PO's versions and those of the lines of the reading."""
    return [*_po_codes(versions), *(line.item_code.value for line in doc.lines if line.item_code.value)]


def _text_layer(path: Path) -> str:
    """The text layer of a PDF document as one text in the form _squashed gives it; "" for a scan, a picture or any other file."""
    if Path(path).suffix.lower() != ".pdf":
        return ""
    return " ".join(_squashed(line.text) for line in extract_lines(path))


def _left_out(doc: Document, codes: list[str], text: str) -> list[str]:
    """The item codes among `codes` that stand in the text layer `text` while no line of the reading carries them, in their order: a
    line carries a code that stands, as a word of its own, in its item code or its description, so that a merged line ("KM-1901 /
    KM-1902") carries both. A document without a text layer leaves out nothing that can be told."""
    if not text:
        return []
    carried = _carried(doc.lines)
    return [code for code in codes if _stands(code, text) and not _stands(code, carried)]


def _carried(lines: list[DocLine]) -> str:
    """The text in which the lines of a reading carry their item codes: the value and the text of each line's item code and of its
    description, in the form _squashed gives."""
    return " ".join(_squashed(part) for line in lines for value in (line.item_code, line.description) for part in (value.value, value.text) if part)


def _carries(line: DocLine, codes: list[str]) -> bool:
    """Whether the line carries one of the item codes `codes`, as _left_out counts a code carried."""
    carried = _carried([line])
    return any(_stands(code, carried) for code in codes)


def _tokens(response: LlmResponse | None) -> dict:
    """What the record of a request for lines keeps of its response: the tokens of its request and its id; None for a request that
    got no answer."""
    return {name: getattr(response, name, None) for name in ("input_tokens", "output_tokens", "request_id")}


def _foreign_lines(lines: list[DocLine]) -> str:
    """Why an answer to the request for some lines is not used: `lines` of it carry none of the codes asked for, each named by its item
    code as printed, or as "no item code"."""
    names = ", ".join(line.item_code.text or line.item_code.value or "no item code" for line in lines)
    who = "a line of the answer carries" if len(lines) == 1 else f"{len(lines)} lines of the answer carry"
    return f"{who} none of the codes asked for: {names}"


def _still_left_out(codes: list[str]) -> str:
    """Why an answer to the request for some lines is not used: the item codes `codes` are still left out."""
    return f"{len(codes)} item {'code' if len(codes) == 1 else 'codes'} still left out: {', '.join(codes)}"


def _stands(code: str, text: str) -> bool:
    """Whether the code stands in the text as a word of its own: no letter or digit right before or after it (KM-1 is not in KM-12)."""
    return re.search(rf"(?<![^\W_]){re.escape(_squashed(code))}(?![^\W_])", text) is not None


def _squashed(text: str) -> str:
    """The text with runs of white space as one space, accented letters in one composed form and no case. Unlike find_source, which
    drops all white space, it keeps one space between words, so that _stands can tell a code that stands as a word of its own."""
    return " ".join(unicodedata.normalize("NFC", text).split()).casefold()


def _reading_record(doc: Document | None, response: LlmResponse | None, left_out: list[str] | None, error: str | None,
                    used: bool) -> dict:
    """A reading as step 02_completeness records it: its lines, the item codes it left out and the tokens of its request; the whole
    reading when it is not the one used (the one used is step 02), and the error of a second reading that failed."""
    record = {"lines": len(doc.lines), "left_out": left_out} if doc is not None else {"error": error}
    record |= {name: getattr(response, name, None) for name in ("input_tokens", "output_tokens", "request_id")}
    if doc is not None and not used:
        record["document"] = doc.model_dump(mode="json")
    return record


_PROMPT_VERSION = re.compile(r"<!--\s*\w+\s+(v\d+)\s*-->")      # the first line of a prompt file: "<!-- decide v1 -->"


def _decider_model(decider: LlmDecider) -> tuple[str, str, str]:
    """The model, the prompt version and the system prompt of a model decider: its client's name and the decision prompt, the same
    for every decision, whose first line names its version."""
    system = decision_request(Decision(kind="version", options=[], context={})).system
    found = _PROMPT_VERSION.fullmatch(system.partition("\n")[0].strip())
    return decider.client.name, found[1] if found else "unknown", system


# --- the context, the decisions and the writes ---

def _by_line(lines: list[DocLine], field: str) -> dict[str, str]:
    """A field of the PO lines by line id, for the lines that state it."""
    return {line.line_id: getattr(line, field).value for line in lines if getattr(line, field).value is not None}


def _closed_cases(cases_root: Path, supplier: str, this_case: str) -> int:
    """The number of the other cases under cases_root whose steps/08_result.json is closed for this supplier; 0 for an unknown
    supplier. A result that cannot be read is not counted, and neither is a case made from a try-out (aid/tryout_mark.py), which is
    no supplier's first case, nor a case finished as replaced, which has no supplier (finish_replaced of aid/review/close.py)."""
    if not supplier:
        return 0
    count = 0
    for path in Path(cases_root).glob(f"*/steps/{RESULT_FILE}"):
        if path.parents[1].name == this_case:
            continue
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (isinstance(result, dict) and result.get("status") == "closed" and result.get("supplier") == supplier
                and not case_is_tryout(cases_root, path.parents[1].name)):
            count += 1
    return count


def _thresholds(action: Action, ctx: CaseContext, settings: Settings) -> dict:
    """The settings the action's rule read (RULE_SETTINGS), and for an R10 action those of the rule it took its writes from, by name,
    as JSON values, and the setting of P26 that decided the action, when one did (Action.setting of aid/routing.py). The
    authorization limit is "set" or "unset", never its amount, and supplier_lead_times holds the entry of the case's supplier
    alone."""
    values = settings.model_dump(mode="json", exclude={"authorization_limit"})
    thresholds = {}
    for name in (*RULE_SETTINGS.get(action.rule_id, ()), *RULE_SETTINGS.get(action.base_rule_id, ()), *filter(None, [action.setting])):
        if name == "authorization_limit":
            thresholds[name] = "unset" if settings.authorization_limit is None else "set"
        elif name == "supplier_lead_times":
            thresholds[name] = {ctx.supplier: values[name][ctx.supplier]} if ctx.supplier in values[name] else {}
        else:
            thresholds[name] = values[name]
    return thresholds


def _basis_in_doubt(actions: list[Action], findings: Findings, lines: dict[str, DocLine]) -> list[Action]:
    """The actions with K01's (see "A price basis in doubt" in the module docstring): the ids of the price items left uncompared as
    UNVERIFIED_SOURCE whose document line has its price basis in doubt (`lines`, by line id) are taken out of each REVIEW action of R09
    with that reason, which keeps its other ids and is left out only when none is left, into a REVIEW action of K01 right after it.
    Every other action stays as it is, so that R01 stays last."""
    doubted = {finding_id for finding_id, item in zip(_uncompared_ids(findings), findings.uncompared)
               if item.field == "price" and item.reason == UNVERIFIED_SOURCE
               and any(line_id in lines and lines[line_id].price_basis.doubt is not None for line_id in item.doc_line_ids)}
    split = []
    for action in actions:
        moved = [finding_id for finding_id in action.finding_ids if finding_id in doubted]
        if not moved or action.route != "REVIEW" or action.rule_id != "R09" or action.reason != UNVERIFIED_SOURCE:
            split.append(action)
            continue
        if kept := [finding_id for finding_id in action.finding_ids if finding_id not in doubted]:
            split.append(action.model_copy(update={"finding_ids": kept}))
        split.append(Action(route="REVIEW", rule_id=BASIS_RULE, finding_ids=moved, reason=BASIS_DOUBT))
    return split


def _write_name(rule_id: str, op: WriteOp) -> str:
    """A write as the error of a failure at it names it: its rule, its operation and the line or the article it changes."""
    return ", ".join([f"rule {rule_id}", op.kind] + ([f"line {op.line_id}"] if op.line_id else [])
                     + ([f"article {op.article_code}"] if op.article_code else []))


def _waits_for_the_buyer(entry: WriteLogEntry) -> str | None:
    """Why a write waits for the buyer: a change the writer could not make, one it could only prepare after the write route failed,
    one the system accepted whose check failed, or one whose write got no clear answer (the entry's error says so, on a prepared
    entry and on one logged as made; the note of outcome_not_known tells the last two apart); None for a change made and checked,
    or prepared because the aid has no write route."""
    if entry.status == "failed":
        return f"write failed: {entry.error or 'the writer made no change'}"
    if entry.status == "prepared" and entry.error is not None:
        return PREPARED_BY_HAND
    if entry.status == "done" and entry.error is not None:
        return NOT_SURE if outcome_not_known(entry) else NOT_VERIFIED
    return None


def _change(op: WriteOp) -> dict[str, str]:
    """A change an R10 action sends for re-approval, as its request lists it, in plain strings."""
    return {"kind": op.kind, "line_id": op.line_id or "", "article_code": op.article_code or "", "old_value": op.old_value or "",
            "new_value": op.new_value or ""}


# --- the digest line ---

_WORDS = {"nl": {"status": {"closed": "afgesloten", "review": "ter beoordeling", "waiting": "wacht op de leverancier", "failed": "mislukt"},
                 "unknown": "onbekend", "none": "geen schrijfacties", "cart": "voorcontrole",
                 "entries": {"done": ("schrijfactie", "schrijfacties"), "prepared": ("voorbereide wijziging", "voorbereide wijzigingen"),
                             "failed": ("mislukte schrijfactie", "mislukte schrijfacties")}},
          "en": {"status": {"closed": "closed", "review": "for review", "waiting": "waiting for the supplier", "failed": "failed"},
                 "unknown": "unknown", "none": "no writes", "cart": "pre-check",
                 "entries": {"done": ("write", "writes"), "prepared": ("prepared change", "prepared changes"),
                             "failed": ("failed write", "failed writes")}}}


def _digest_line(po_number: str | None, supplier: str | None, status: Status, entries: list[WriteLogEntry], language: str,
                 case_kind: str) -> str:
    """The case in one line, in the language of the settings: "PO 250101 (S01): afgesloten, 2 schrijfacties", in English "PO 250101
    (S01): closed, 2 writes". The writes made, the changes prepared and the writes failed are counted each on their own ("1
    schrijfactie, 2 voorbereide wijzigingen"). An unknown supplier is left out and an unknown PO is called so. The line of a cart, the
    pre-check, begins with "voorcontrole", in English "pre-check": "voorcontrole PO 250202 (S22): ter beoordeling, geen schrijfacties"."""
    words = _WORDS[language]
    counts = Counter(entry.status for entry in entries)
    parts = [f"{counts[kind]} {words['entries'][kind][counts[kind] != 1]}" for kind in ("done", "prepared", "failed") if counts[kind]]
    precheck = f"{words['cart']} " if case_kind == "cart" else ""
    return (f"{precheck}PO {po_number or words['unknown']}{f' ({supplier})' if supplier else ''}: {words['status'][status]}, "
            f"{', '.join(parts) or words['none']}")


# --- the wait for the suppliers' answers ---

def escalate_pending(cases_root: Path, now: datetime, settings: Settings) -> list[tuple[str, str]]:
    """End the wait of each question of ended_waits (aid/messaging) under cases_root at now, with the wait of the settings, and return
    (case id, reason) pairs in the order of the case folders, those of one case in the order its questions were sent.

    Only a case whose saved result (steps/08_result.json) is waiting is escalated, and only of such a case are the messages read
    (_may_wait): the result gets a review item without a finding for each of its questions whose wait ended, "message bounced" or
    "no answer in <n> working days" ("1 working day"), the status review and the digest line to match; the case's audit.json gets
    the line of each (escalation_line of aid/messaging: {"case_id", "message_id", "reason", "at", "covers", "decisions"}, the
    questions it covers named with the wait of the settings) in its list "escalations", rewritten whole; and
    messages/escalated.jsonl notes the same line, so that each question is escalated once while any other question waits on its
    own, and a later change of the wait changes no cover. A result that is closed, in
    review or failed is left alone, and a case whose run was cut off before its result is left until it has one. A waiting case
    whose files cannot be read (its messages, a filed reply at that moment, its case.json, its result or its audit record) is
    returned as (case id, "unreadable: <the class of the error>"), and the others go on."""
    days, root = settings.ask_wait_working_days, Path(cases_root)
    silent = f"no answer in {days} working {'day' if days == 1 else 'days'}"
    ended, unreadable = ended_waits(root, now, days, waiting=lambda case_id: _may_wait(root / case_id / "steps" / RESULT_FILE))
    outcome = [(case_id, f"{UNREADABLE}: {error}") for case_id, error in unreadable]
    by_case: dict[str, list[EndedWait]] = {}
    for wait in ended:
        by_case.setdefault(wait.case_id, []).append(wait)
    for case_id, waits in by_case.items():
        try:
            case = load_case(cases_root, case_id)
            path, audit_path = case.root / "steps" / RESULT_FILE, case.root / AUDIT_FILE
            if not path.exists():
                continue
            result = CaseResult.model_validate_json(path.read_text(encoding="utf-8"))
            if result.status != "waiting":
                continue
            record = json.loads(audit_path.read_text(encoding="utf-8"))
            if not isinstance(record, dict):
                raise ValueError(f"{audit_path} holds no audit record")
        except (OSError, ValueError) as error:
            outcome.append((case_id, f"{UNREADABLE}: {type(error).__name__}"))
            continue
        reasons = [BOUNCED if wait.bounced else silent for wait in waits]
        try:
            escalations = [escalation_line(case, reason, now, wait.message_id, days) for wait, reason in zip(waits, reasons)]
        except (OSError, ValueError) as error:
            outcome.append((case_id, f"{UNREADABLE}: {type(error).__name__}"))
            continue
        _back_to_the_buyer(case, result, reasons, settings.language, [wait.message_id for wait in waits])
        _write_json(audit_path, record | {"escalations": [*record.get("escalations", []), *escalations]})
        for line in escalations:                         # last: a case whose result is in review is not escalated again anyway
            record_escalation(case, line["reason"], now, line=line)
        outcome += [(case_id, reason) for reason in reasons]
    return sorted(outcome, key=lambda pair: pair[0])


def end_empty_waits(cases_root: Path, now: datetime, settings: Settings) -> list[tuple[str, str]]:
    """Bring each case under cases_root back to the buyer that waits while no question of it is out, and return (case id, reason)
    pairs in the order of the case folders: the net under every path to a case that would wait for good. The runner calls it at
    each pass, after escalate_pending.

    A case whose saved result is waiting and whose messages hold no question that is still out (outstanding_questions of
    aid/messaging: none that waits for an answer, none that bounced and was not shown yet; a case that sent nothing has none) gets
    a review item without a finding, the status review and the digest line to match: "supplier answered: read the reply" when its
    replies/ folder holds more replies than the result has such items (a reply put there by hand, or one whose item was lost), else
    "no question is open". Its audit.json gets {"case_id", "message_id": None, "reason", "at"} in its list "escalations";
    messages/escalated.jsonl is left as it is, since no question is concerned. A case whose question is out, and a result that is
    closed, in review or failed, is left alone. A case whose files cannot be read is passed over: escalate_pending names it. A case
    with a message that waits for the next pass (CaseResult.unsent, see "Follow-up") is left alone while follow_up_messages is on."""
    days, outcome = settings.ask_wait_working_days, []
    for path in sorted(Path(cases_root).glob(f"*/steps/{RESULT_FILE}")):
        if not _may_wait(path):
            continue
        case_id, folder = path.parents[1].name, path.parents[1] / MESSAGES
        try:
            if (folder / SENT_FILE).exists() and outstanding_questions(folder, days):
                continue
            case = load_case(cases_root, case_id)
            result = CaseResult.model_validate_json(path.read_text(encoding="utf-8"))
            if result.status != "waiting" or (result.unsent and settings.follow_up_messages):     # a message waits for the next pass
                continue
            audit_path = case.root / AUDIT_FILE
            record = json.loads(audit_path.read_text(encoding="utf-8"))
            if not isinstance(record, dict):
                raise ValueError(f"{audit_path} holds no audit record")
            replies = sum(reply.is_file() for reply in (folder / REPLIES).iterdir()) if (folder / REPLIES).is_dir() else 0
        except (OSError, ValueError):
            continue
        reason = ANSWERED if replies > sum(item.reason == ANSWERED for item in result.review_items) else NO_QUESTION
        _back_to_the_buyer(case, result, [reason], settings.language)
        ended = {"case_id": case_id, "message_id": None, "reason": reason, "at": now.isoformat()}
        _write_json(audit_path, record | {"escalations": [*record.get("escalations", []), ended]})
        outcome.append((case_id, reason))
    return outcome


def _back_to_the_buyer(case: Case, result: CaseResult, reasons: list[str], language: str, questions: list[str] | None = None) -> None:
    """Write the saved result of a waiting case back as one in review, with a review item without a finding for each reason, which
    names the question it reports when `questions` gives one for it. The messages of the case that waited for the next pass
    (CaseResult.unsent) come to the buyer with it, as the items "message not sent" of their findings (_unsent_items)."""
    named = questions or [None] * len(reasons)
    items = [ReviewItem(item_id=f"RI{len(result.review_items) + number}", finding_id=None, reason=reason, field=None, po_value=None,
                        doc_value=None, question=question) for number, (reason, question) in enumerate(zip(reasons, named), 1)]
    held = _unsent_items(result, len(result.review_items) + len(items))
    case.write_step(8, "result", result.model_copy(update={
        "review_items": [*result.review_items, *items, *held], "status": "review", "unsent": [],
        "digest_line": _digest_line(case.po_number, result.supplier, "review", result.write_entries, language, case.kind)}))


def _unsent_items(result: CaseResult, after: int) -> list[ReviewItem]:
    """The review items of the messages that waited for the next pass (CaseResult.unsent) when their case comes to the buyer: the item
    "message not sent" on each finding of each message, as _Run.review makes it (one item without a finding for a message that has
    none), numbered after the `after` items the result holds."""
    findings = findings_by_id(result.findings) if result.findings is not None else {}
    items: list[ReviewItem] = []
    for entry in result.unsent:
        for finding_id in entry.finding_ids or [None]:
            finding = findings.get(finding_id) if finding_id is not None else None
            flag = finding if isinstance(finding, Flag) else None
            items.append(ReviewItem(item_id=f"RI{after + len(items) + 1}", finding_id=finding_id, reason=UNSENT,
                                    field=finding.field if finding is not None else None, po_value=flag.po_value if flag else None,
                                    doc_value=flag.doc_value if flag else None))
    return items


_STATUS = re.compile(rb'"status":\s*"(\w+)"')    # the status of a saved result, which is its second field


def asked_by_the_run(result: CaseResult, item: ReviewItem) -> dict | None:
    """The message record of the question that the run asked itself and whose bounce or silence the review item reports (the
    item's question, escalate_pending), when it is one: a question of the result's messages that was sent and that no close of the
    review page sent (its rule is the routing's, not the buyer's B01). On such an item the buyer can ask again: the close sends that
    question again, with its template and items, as a new question (ruling C4 of the clean-up of Task 44). None for any other
    item, the item of a question asked on the page among them: there the buyer asks again on the item the question was about."""
    if item.question is None:
        return None
    return next((message for message in result.messages if message.get("message_id") == item.question and message.get("status") == SENT
                 and message.get("template") in QUESTIONS and message.get("rule_id") != BUYER_RULE), None)


def _may_wait(result: Path) -> bool:
    """Whether the saved result at this path can be a waiting one, told from its first bytes without parsing it: False for a
    result whose status reads otherwise, True for a waiting one and for a file whose status cannot be told so (missing, unreadable,
    damaged), which its caller then reads whole and reports. A pass over many cases asks this before it reads anything else of a
    case, so that closed cases and cases in review cost one short read each."""
    try:
        with open(result, "rb") as f:
            status = _STATUS.search(f.read(512))
    except OSError:
        return True
    return status is None or status.group(1) == b"waiting"


def waits_for_po(result: CaseResult) -> str | None:
    """What the saved result of a case waits for (see the module docstring): "po" when it is in review with no version selected because
    no version of its PO was stored; "version <n>" when it is in review with no version selected because the document quotes version n,
    a whole number, that was not stored; None for any other result, a quoted version that is no whole number among them, which no PO
    PDF can be filed as."""
    choice = result.version
    if result.status != "review" or choice is None or choice.version is not None:
        return None
    if choice.reason == NO_STORED_VERSION:
        return "po"
    quoted = choice.reason.removeprefix(QUOTES_VERSION).partition(",")[0] if choice.reason.startswith(QUOTES_VERSION) else ""
    return f"version {int(quoted)}" if quoted.isdecimal() else None


# --- following the messages up (the setting follow_up_messages) ---

def follow_up(cases_root: Path, deps: Deps, now: datetime) -> list[tuple[str, str]]:
    """Follow up the messages of the cases under cases_root at now (see "Follow-up" in the module docstring) and return (case id,
    reason) pairs, in the order of the case folders, for the cases that came to the buyer by it: the reason is UNSENT for a case whose
    message could not be sent after all its tries. Without the setting follow_up_messages in deps.settings it does nothing and returns
    nothing. In this order, so that a question is not brought to the buyer as bounced when it can be sent once more:
    - each message that waits for a pass (CaseResult.unsent) of a waiting case is tried again, when its last try lies before now,
      at most FOLLOW_UP_RETRIES times (_send_again);
    - each question that bounced (ended_waits of aid/messaging) is sent once more to the sender its case kept (_send_bounced_again);
    - each case whose latest question without an answer has passed half its wait gets one reminder (_remind).
    A case whose files cannot be read is passed over, and the others go on; escalate_pending names the cases it cannot read."""
    if not deps.settings.follow_up_messages:
        return []
    root = Path(cases_root)
    reached = _send_again(root, deps, now)
    _send_bounced_again(root, deps, now)
    _remind(root, deps, now)
    return reached


class _Delivery(NamedTuple):
    """How one hand-over of a message to the mailer ended (_deliver)."""
    status: str                                  # SENT, or "not sent (...)" as the run records it
    sent: SentRecord | None                      # the mailer's record of a message sent, also of one whose hand-over was not confirmed
    error: str | None                            # "<class>: <text>" of the error the mailer raised; None for any other failure
    cause: str | None                            # why it was not sent: "test_mode", the mark of a missing way to send, the mailer's own kind
    unconfirmed: dict                            # {"unconfirmed": True} for a message whose hand-over was not confirmed, else {}
    retry: bool                                  # another try may send it: the mailer raised, or nothing could send it just then


def _deliver(deps: Deps, case: Case, message: Message, supplier: str | None) -> _Delivery:
    """Give a message of the follow-up to the mailer as the run gives its messages (_Run.message): through the route the mailer of
    deps judges, which is not sent through when it has no way to send (its `unrouted`), and through the guard of the test mode that the
    mailer carries, whose refusal (NotOwnAddress) is final. Nothing is given to the mailer about a document that bears the try-out
    mark, or whose mark cannot be judged at this moment (mark_for_sending of aid/tryout_mark.py: nothing is guessed), and nothing to
    a supplier on messages_off_suppliers, to whom the aid sends nothing by itself (`supplier` is the supplier the message is for, None
    for a message to the approver). A message whose hand-over was not confirmed counts as sent, as in the run. Only a failure of the
    mailer itself and a missing way to send can be mended by another try (`retry`)."""
    if supplier is not None and supplier in deps.settings.messages_off_suppliers:
        return _Delivery(f"not sent ({MESSAGES_OFF})", None, None, "messages_off", {}, False)
    if (marked := mark_for_sending(case)) is not False:
        return _Delivery(f"not sent ({NOTHING_SENT if marked else 'document cannot be read'})", None, None, None if marked else "document", {}, False)
    mailer = deps.mailer
    if mailer is None:
        return _Delivery(NOT_SENT, None, None, None, {}, True)
    route = mailer.current() if hasattr(mailer, "current") else mailer
    if (cause := getattr(route, "unrouted", None)) is not None:
        return _Delivery(f"not sent ({UNROUTED_WORDS.get(cause, cause)})", None, None, cause, {}, True)
    try:
        sent = route.send(message)
    except NotOwnAddress:
        return _Delivery(f"not sent ({UNROUTED_WORDS[TEST_MODE]})", None, None, TEST_MODE, {}, False)
    except HandOverUnconfirmed as doubt:
        return _Delivery(SENT, doubt.record, None, None, {"unconfirmed": True}, False)
    except Exception as error:
        return _Delivery(f"not sent ({type(error).__name__})", None, f"{type(error).__name__}: {error}", getattr(error, "kind", None), {}, True)
    return _Delivery(SENT, sent, None, None, {}, False)


def _follow_up_line(kind: str, now: datetime, delivery: _Delivery, **fields) -> dict:
    """A line of the record of the follow-up: its kind ("retry", "bounce" or "reminder"), the time, what the kind names (`fields`),
    the status, and what the mailer gave: the record of a message sent, else the cause of a message not sent and the text of the
    error the mailer raised."""
    line = {"kind": kind, "at": now.isoformat(), **fields, "status": delivery.status}
    if delivery.sent is not None:
        sent = delivery.sent
        return line | {"message_id": sent.message_id, "to": sent.to, "subject": sent.subject, "sent_at": sent.sent_at,
                       "refused_cc": sent.refused_cc, **delivery.unconfirmed}
    failure = {"cause": delivery.cause} if delivery.cause is not None else {}
    return line | failure | ({"error": delivery.error} if delivery.error is not None else {})


def _note_follow_up(case: Case, line: dict) -> None:
    """Add the line to messages/follow_up.jsonl and to the list "follow_ups" of the case's audit.json, rewritten whole; a case without
    a readable audit record is left as it is, since the line is in messages/ all the same."""
    record_follow_up(case, line)
    path = case.root / AUDIT_FILE
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if isinstance(record, dict):
        _write_json(path, record | {"follow_ups": [*record.get("follow_ups", []), line]})


def _waiting_result(root: Path, case_id: str) -> tuple[Case, CaseResult] | None:
    """The case and its saved result when the result says that the case waits; None for any other. A file that cannot be read raises
    OSError or ValueError."""
    path = root / case_id / "steps" / RESULT_FILE
    if not _may_wait(path):
        return None
    result = CaseResult.model_validate_json(path.read_text(encoding="utf-8"))
    return (load_case(root, case_id), result) if result.status == "waiting" else None


def _send_again(root: Path, deps: Deps, now: datetime) -> list[tuple[str, str]]:
    """Try again the messages that wait for a pass (CaseResult.unsent) of each waiting case under root, in the order of the case
    folders (see "Follow-up" in the module docstring); the cases that came to the buyer by it as (case id, UNSENT)."""
    reached = []
    for path in sorted(root.glob(f"*/steps/{RESULT_FILE}")):
        try:
            if not _may_wait(path):
                continue
            text = path.read_text(encoding="utf-8")
            if '"unsent"' not in text:           # the key stands in a result only while it holds a message that waits
                continue
            result = CaseResult.model_validate_json(text)
            if result.status == "waiting" and result.unsent and _try_again(load_case(root, path.parents[1].name), result, deps, now):
                reached.append((path.parents[1].name, UNSENT))
        except (OSError, ValueError):
            continue
    return reached


def _try_again(case: Case, result: CaseResult, deps: Deps, now: datetime) -> bool:
    """Try again each message of the result that waits and was last tried before now: a message sent becomes the record of a message
    sent, in the result and in messages/sent.jsonl; one that fails stays, with its tries counted, until the third try again fails
    (FOLLOW_UP_RETRIES), or a try that no other can mend (the guard of the test mode, a try-out document). Then the case comes to the
    buyer: the item "message not sent" on each finding of each message that did not go, those that were not tried yet included, so
    that nothing waits for a pass that no longer follows the case up. The result is written after each message, so that a message
    that was sent is never sent again by a pass after one that was cut off. True when the case came to the buyer."""
    messages, waiting, given_up = list(result.messages), list(result.unsent), []
    for entry in result.unsent:
        if not _past(now, datetime.fromisoformat(entry.at)):                  # tried at this pass or later: the next pass tries it
            continue
        delivery = _deliver(deps, case, entry.message, result.supplier if entry.template in QUESTIONS else None)
        attempt = entry.attempts + 1
        line = _follow_up_line("retry", now, delivery, attempt=attempt, rule_id=entry.rule_id, template=entry.template, finding_ids=entry.finding_ids)
        record = {"rule_id": entry.rule_id, "template": entry.template, "items": entry.items, "finding_ids": entry.finding_ids,
                  "status": delivery.status, "timestamp": now.isoformat()}
        if delivery.sent is not None:
            sent = delivery.sent
            record_sent(case, sent)
            messages[entry.index] = record | {"message_id": sent.message_id, "to": sent.to, "subject": sent.subject, "sent_at": sent.sent_at,
                                              "refused_cc": sent.refused_cc, **delivery.unconfirmed, **entry.whence}
            waiting.remove(entry)
        else:
            tried = entry.model_copy(update={"attempts": attempt, "at": now.isoformat()})
            messages[entry.index] = record | ({"cause": delivery.cause} if delivery.cause is not None else {}) | entry.whence
            waiting[waiting.index(entry)] = tried
            if not delivery.retry or attempt >= FOLLOW_UP_RETRIES:             # no other try can send it: the buyer takes it
                waiting.remove(tried)
                given_up.append(tried)
                line["gave_up"] = True
        _write_unsent(case, result, deps, now, messages, waiting, given_up)
        _note_follow_up(case, line)
        if given_up:
            return True
    return False


def _write_unsent(case: Case, result: CaseResult, deps: Deps, now: datetime, messages: list[dict], waiting: list[UnsentMessage],
                  given_up: list[UnsentMessage]) -> None:
    """Write the result of a case after a message of it was tried again, with the message records as they are now. When a message
    was given up the case comes to the buyer, with the item "message not sent" for the messages given up and for those still
    waiting; else it waits for the messages still waiting, and when none waits it is the case it would have been had its messages
    gone at once: waiting for the answer to a question, else closed."""
    items = _unsent_items(result.model_copy(update={"unsent": [*given_up, *waiting]}), len(result.review_items)) if given_up else []
    review_items = [*result.review_items, *items]
    status = "review" if review_items else "waiting" if waiting or any(action.route == "ASK" for action in result.actions) else "closed"
    case.write_step(8, "result", result.model_copy(update={
        "messages": messages, "review_items": review_items, "status": status, "unsent": [] if given_up else waiting,
        "digest_line": _digest_line(case.po_number, result.supplier, status, result.write_entries, deps.settings.language, case.kind)}))


def _send_bounced_again(root: Path, deps: Deps, now: datetime) -> None:
    """Send each question that bounced once more to the sender its case kept, as "Follow-up" in the module docstring says (the
    questions that bounced are those of ended_waits, whose waiting cases are the waiting ones by _may_wait)."""
    waiting = lambda case_id: _may_wait(root / case_id / "steps" / RESULT_FILE)      # noqa: E731  (only a waiting case is asked about)
    ended, _ = ended_waits(root, now, deps.settings.ask_wait_working_days, waiting=waiting)
    for wait in ended:
        if wait.bounced:
            try:
                _ask_the_sender(root, deps, now, wait)
            except (OSError, ValueError):
                continue


def _ask_the_sender(root: Path, deps: Deps, now: datetime, wait: EndedWait) -> None:
    """Send the question of `wait`, which bounced, once more to the sender of the e-mail its case's confirmation came in, when the
    case waits, keeps a sender that no question of the case went to yet (so that none is sent to the same address twice, however
    often a question bounces), and the result holds the record of the question (its template and items). The new question is a line
    of sent.jsonl that names the one it asks again, which settles it; the result gets its record, and the audit record and
    messages/follow_up.jsonl the line of the bounce. A question that cannot be sent, the guard of the test mode among the reasons,
    is recorded as such and not tried again: it is brought to the buyer as bounced. Nothing is sent while the setting
    sender_as_supplier_address is off (second reading of package P31): the sender was kept only because it was on, and the aid writes to
    a sender only while it is."""
    if not deps.settings.sender_as_supplier_address:
        return                                   # the setting that lets the aid write to the sender is off now, whatever it was when the case was opened
    found = _waiting_result(root, wait.case_id)
    if found is None:
        return
    case, result = found
    sender = parseaddr(case.sender or "")[1].strip()
    asked = sent_questions(case.root / MESSAGES)
    question = next((record for record in asked if record.message_id == wait.message_id), None)
    record = next((message for message in result.messages
                   if message.get("message_id") == wait.message_id and message.get("template") in QUESTIONS), None)
    if not sender or question is None or record is None or any(sender.lower() in _addresses(earlier.to) for earlier in asked):
        return                                   # no sender, or nothing to ask again, or the sender was asked already: no other address
    items = [_with_po_line(item, _po_lines(deps, case, result)) for item in record["items"]]
    message = render_question(record["template"], items, case.po_number or "", case, deps.settings, sender)
    delivery = _deliver(deps, case, message, result.supplier)
    line = _follow_up_line("bounce", now, delivery, question=wait.message_id)
    if delivery.sent is not None:
        sent = delivery.sent
        record_sent(case, sent.model_copy(update={"resends": wait.message_id, "item_ids": record.get("item_ids", [])}))
        again = {"rule_id": record["rule_id"], "template": record["template"], "items": record["items"], "finding_ids": record["finding_ids"],
                 **({"item_ids": record["item_ids"]} if record.get("item_ids") else {}), "status": SENT, "timestamp": now.isoformat(),
                 "message_id": sent.message_id, "to": sent.to, "subject": sent.subject, "sent_at": sent.sent_at, "refused_cc": sent.refused_cc,
                 **delivery.unconfirmed, "address_from": SENDER_ADDRESS, "after_bounce_of": wait.message_id}
        case.write_step(8, "result", result.model_copy(update={"messages": [*result.messages, again]}))
    _note_follow_up(case, line)


def _addresses(entries: list[str]) -> set[str]:
    """The addresses of the entries of a To, in lower case, with the names around them left out: an entry may hold two addresses."""
    return {address.strip().lower() for _, address in getaddresses(entries)}


def _po_lines(deps: Deps, case: Case, result: CaseResult) -> dict[str, DocLine]:
    """The lines of the version of the case's PO that its run selected, by line id, as the store gives it now; none when there is no
    such version, or the store cannot be read: the question then shows no item code and description, as for an extra line."""
    try:
        versions = deps.store.candidates(case.po_number, case.kind) if case.po_number else []
    except Exception:
        return {}
    number = result.version.version if result.version is not None else None
    version = next((version for version in versions if version.version == number), None)
    return {line.line_id: line for line in version.document.lines} if version is not None else {}


def _remind(root: Path, deps: Deps, now: datetime) -> None:
    """Send the reminder of each case that is due one (due_reminders of aid/messaging, with the wait of the settings): about the
    questions of the case that wait, to the address of the latest. A reminder sent is a line of sent.jsonl that names the questions;
    sent or not it is a line of the follow-up record, by which it is not tried again."""
    waiting = lambda case_id: _may_wait(root / case_id / "steps" / RESULT_FILE)      # noqa: E731  (only a waiting case is reminded)
    for due in due_reminders(root, now, deps.settings.ask_wait_working_days, waiting=waiting):
        try:
            found = _waiting_result(root, due.case_id)
            if found is None:
                continue
            case, result = found
            asked = [question.message_id for question in due.questions]
            delivery = _deliver(deps, case, render_reminder(due.questions, case, deps.settings), result.supplier)
            if delivery.sent is not None:
                record_sent(case, delivery.sent.model_copy(update={"reminds": asked}))
            _note_follow_up(case, _follow_up_line("reminder", now, delivery, questions=asked))
        except (OSError, ValueError):
            continue


# --- the answers of the suppliers ---

def file_answer(cases_root: Path, eml: Path, now: datetime, language: str = "nl", own: Iterable[str | None] = ()) -> str | None:
    """File the e-mail into the case whose sent question it answers (see the module docstring) and return the case id; None when it
    answers no question of the aid (a re-approval request is none), and then nothing is filed. A real reply puts the case's saved
    result in review with the item ANSWERED, one item per reply, and the digest line in `language` (the settings' language, which
    the mailbox passes); a failed result keeps its status, and a case without a result yet keeps the reply until its run ends. A
    bounce, an automatic message and a message of the aid's own side (its sender is one of `own`: the buyer's address, the aid's
    and the mailbox's, kind_of of aid/messaging) leave the result as it is. The saved result is read and the new one built before
    the e-mail is copied, and the copy is removed when the result cannot be written, so that an e-mail tried again leaves one copy:
    a result that cannot be read raises ValueError with nothing filed. A case whose sent.jsonl cannot be read is passed over, line
    by line. The case's audit.json, when it has one, gets {"file", "filed_under", "at", "message_id", "decisions"} in its list
    "answers", at now: the message id is the question that the e-mail names first, the one it belongs to, and "decisions" the
    number of the last line of the buyer's decisions file at that moment (decision_lines of aid/messaging; left out when that
    file cannot be read), so that a choice recorded while the question was out is over with it (aid/review/close.py)."""
    own = tuple(own)
    named = named_ids(eml)
    found = _case_of(Path(cases_root), named) if named else None
    if found is None:
        return None
    case_id, question = found
    case = load_case(cases_root, case_id)
    path = case.root / "steps" / RESULT_FILE
    answered = None                                  # the result with the reply's review item, when there is one to write
    if is_real_reply(eml, own) and path.exists():
        result = CaseResult.model_validate_json(path.read_text(encoding="utf-8"))
        status = "failed" if result.status == "failed" else "review"
        item = ReviewItem(item_id=f"RI{len(result.review_items) + 1}", finding_id=None, reason=ANSWERED, field=None, po_value=None, doc_value=None)
        held = _unsent_items(result, len(result.review_items) + 1)           # messages that waited for the next pass come with it
        answered = result.model_copy(update={
            "review_items": [*result.review_items, item, *held], "status": status, "unsent": [],
            "digest_line": _digest_line(case.po_number, result.supplier, status, result.write_entries, language, case.kind)})
    filed = file_reply(case, eml, own)
    if answered is not None:
        try:
            case.write_step(8, "result", answered)
        except BaseException:
            filed.unlink(missing_ok=True)
            raise
    _note_answer(case, filed, now, question)
    return case_id


def is_real_reply(eml: Path, own: Iterable[str | None] = ()) -> bool:
    """Whether file_reply files the e-mail under replies/: no bounce, no automatic message and no message of the aid's own side."""
    return kind_of(eml, own) == "reply"


def _note_answer(case: Case, filed: Path, now: datetime, question: str) -> None:
    """Add the filed answer, with the message id of the question it names, to the list "answers" of the case's audit.json, rewritten
    whole; a case without a readable audit record is left as it is, since the answer is filed in messages/ all the same."""
    path = case.root / AUDIT_FILE
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if isinstance(record, dict):
        answer = {"file": filed.name, "filed_under": filed.parent.name, "at": now.isoformat(), "message_id": question}
        if (decisions := decision_lines(case.root)) is not None:     # how far the buyer's decisions went when it came (ruling C1)
            answer["decisions"] = decisions
        _write_json(path, record | {"answers": [*record.get("answers", []), answer]})


def _case_of(cases_root: Path, message_ids: list[str]) -> tuple[str, str] | None:
    """The case an e-mail that names these message ids belongs to, and the question of it that the e-mail names: of the ids, in the
    order in which an e-mail's names count (named_ids of aid/messaging), the first that is a question (any template but the
    re-approval request) in the messages/sent.jsonl of a case decides, whichever folder comes first. None when no case holds one.
    A line that cannot be read is passed over, and so is a file."""
    order = {name: number for number, name in reversed(list(enumerate(message_ids)))}
    best: tuple[int, str, str] | None = None         # (the place of the id among message_ids, the case id, the id)
    for path in sorted(cases_root.glob(f"*/{MESSAGES}/{SENT_FILE}")):
        try:
            lines = path.read_bytes().split(b"\n")
        except OSError:
            continue
        for line in lines:
            try:
                record = json.loads(line) if line.strip() else None
            except ValueError:
                continue
            if not isinstance(record, dict) or record.get("template") == REAPPROVAL:
                continue
            place = order.get(record.get("message_id")) if isinstance(record.get("message_id"), str) else None
            if place is not None and (best is None or place < best[0]):
                best = (place, path.parents[1].name, record["message_id"])
        if best is not None and best[0] == 0:        # the id that counts first: no other case can come before it
            break
    return best[1:] if best is not None else None


# --- the disposition log ---

_WRITTEN = {"done": "Exact update executed", "prepared": "prepared", "failed": "write failed"}
_LINE_FIELDS = {"po_line_price": "price", "po_line_date": "delivery_date", "po_line_quantity": "quantity"}


def record_dispositions(case: Case, result: CaseResult, case_id: str | None = None) -> Path:
    """Append the aid's own decisions on the case to <case root>/dispositions.csv, the disposition log of evaluation protocol v2
    (section 6.4), with the header of evaluation/templates/dispositions.csv (DISPOSITION_COLUMNS), and return its path. The header
    is written once, on a file that is new or empty.

    case_id is the evaluation's id of the case when the caller gives one (the batch gives the case_id of cases.csv), else the aid's
    folder id; version_selected is the version the aid selected. One row per write entry, in the order of the writes: decision "Exact
    update executed (<rule>)" for a change made in the system, "prepared (<rule>)" for a change prepared for the buyer and "write
    failed (<rule>)" for an entry that wrote nothing, the rule being that of the action. Its field is what was written (price,
    delivery_date or quantity on a PO line, else the kind of the write: article_price, attach_document or set_status) and its line the
    PO line written, if any. Then one row per item of each question to the supplier, decision "ask the supplier (<rule>)", with the
    item's field and PO line, or the document's line where the PO has none (an extra line); a request to approve a PO again is no
    disposition and has no row. The source of a row is the page and line of the document's value of its finding ("page 1, line 8"),
    else its rule, and its note says where it comes from: "folder 250108_20261112T090000; rule R04; finding F1" (no finding for a
    write about the whole case, such as R01's). The items that wait for the buyer get their rows when the buyer decides them."""
    flags = {flag.flag_id: flag for flag in result.findings.flags} if result.findings is not None else {}
    common = {"case_id": case_id or result.case_id, "version_selected": result.version.version if result.version is not None else None}
    rows = []
    for entry in result.write_entries:
        finding_ids = entry.evidence.get("finding_ids", [])
        rows.append(common | {"line_id": entry.op.line_id, "field": _LINE_FIELDS.get(entry.op.kind, entry.op.kind),
                              "decision": f"{_WRITTEN[entry.status]} ({entry.rule_id})", "source": _source(flags, finding_ids, entry.rule_id),
                              "note": _note(result.case_id, entry.rule_id, finding_ids)})
    for message in result.messages:
        if message["template"] == REAPPROVAL:
            continue
        for finding_id, item in zip(message["finding_ids"], message["items"]):
            rows.append(common | {"line_id": item["po_line_ids"] or item["doc_line_ids"], "field": item["field"],
                                  "decision": f"ask the supplier ({message['rule_id']})",
                                  "source": _source(flags, [finding_id], message["rule_id"]), "note": _note(result.case_id, message["rule_id"], [finding_id])})
    path = case.root / DISPOSITION_FILE
    with open(path, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=DISPOSITION_COLUMNS, lineterminator="\n")
        if f.tell() == 0:                        # a file opened for appending starts at its end, so 0 means new or empty
            writer.writeheader()
        writer.writerows(rows)
    return path


def _source(flags: dict[str, Flag], finding_ids: list[str], rule_id: str) -> str:
    """Where the document states the value of the first of the findings that has one, as "page 1, line 8"; else the rule."""
    for finding_id in finding_ids:
        flag = flags.get(finding_id)
        if flag is not None and flag.doc_value is not None and flag.doc_value.source is not None:
            return f"page {flag.doc_value.source.page}, line {flag.doc_value.source.line}"
    return rule_id


def _note(folder: str, rule_id: str, finding_ids: list[str]) -> str:
    """Where a row of the disposition log comes from: "folder 250108_20261112T090000; rule R04; finding F1"."""
    return f"folder {folder}; rule {rule_id}" + (f"; finding {', '.join(finding_ids)}" if finding_ids else "")
