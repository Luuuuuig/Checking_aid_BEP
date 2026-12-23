"""The watched folder: the files that the buyer's mailbox rule saves for the aid, found, classified and filed.

scan_folder looks at the files that lie directly in the folder, in the order of their names. It does not look at the folders in
it, so it never touches processed/. It runs no pipeline: it reads the first page of a document and, for a confirmation without a
PO number, the quick parser read that the PO store needs, and it opens the case or files the PO. A configured scan reader can
recognize a confirmation that otherwise has no class or text layer. A PO linked using its transcription is presented for review.

Unpacking. An .eml file is opened with the standard library's email package (extract_eml). Its text is the subject and the body,
and each attachment, at whatever depth the e-mail packs it, is handled as a file of its own, with the text of the e-mail as context.
An attached e-mail is one attachment and is not opened. A .pdf or .png file is handled as it is, and with the setting scan_reading
on so is a .jpg, .jpeg, .tif or .tiff file (PICTURE_DOCUMENTS; see "Scans" below). A .csv or .xlsx file is an export of the ERP when the setting
export_columns is not empty and one of its rows holds every column title of that map (is_export of aid/readers/po_export.py; see
"Exports" below). While export_columns is set, any other .csv or .xlsx file is skipped as
"spreadsheet without the export's column titles" (NOT_AN_EXPORT): no row of it holds every title of the map, a price list for one,
or it cannot be read as a table at all, a damaged workbook or a CSV file in an encoding the export reader does not read; so the
digest says why the file was not read. With export_columns empty every spreadsheet is a file of another type. A file or an
attachment of another type is skipped as an unsupported file type, and an e-mail without attachments as "no attachment". In the
list of skipped items an attachment is named "<e-mail>/<attachment>", and a file that is not in an e-mail by its own name; the list
is by file, and an e-mail's attachments are in their order in the e-mail. With the setting body_as_confirmation on, an e-mail without an
attachment may be read as the confirmation itself (see "The body of an e-mail" below). The attachments are written into a folder of the scan's
own under <cases_root>/tmp/work (work_copy_folder of aid/case.py), made when the scan has an e-mail and removed when the scan is
done, and never into the system's temporary folder, outside the aid's folders.

Answers. An .eml that answers a question of the aid, by the Message-ID that its In-Reply-To or References header names (the
message id of a record in a case's messages/sent.jsonl other than a re-approval request), is filed into that case with file_answer of aid/pipeline.py, which
sorts a reply, a bounce, an automatic reply and a message of the aid's own side with file_reply of aid/messaging; a real reply puts
the case in review, so that the wait of its question ends and the buyer reads it. An e-mail whose sender is the buyer's address,
the aid's or the mailbox's of the settings, or one that scan_folder is given besides (the signed-in account's), is of the aid's
own side: the buyer is in copy of every question, so his own reply to all names it, and it is no supplier's answer. Such an e-mail
is handled: it moves to processed/, its attachments open no case, and it is listed
in ScanResult.replies as (file, case id), and its case in ScanResult.answered when it is a real reply. An e-mail that answers no
question of the aid is unpacked as any other. A case whose saved result cannot be read leaves the e-mail in the folder as an error,
with no copy filed.

The sender (package P26). With the setting sender_as_supplier_address, the case of a confirmation that came in an e-mail keeps the
address a reply to that e-mail goes to (reply_address: the Reply-To address, else the From address, in lower case) as the sender
in its case.json, so that a question to a supplier without an address in supplier_emails goes to it (supplier_address of
aid/pipeline.py). No sender is kept with the setting off, for a file that lies in the folder by itself, for an e-mail whose From
address or reply address is one of the aid's own side (the buyer's, the aid's, the mailbox's, the signed-in account's: the buyer
forwarded it) or of po_senders, or whose reply address is not one address with nothing around it (is_own_address of
aid/settings.py) or cannot be written as UTF-8 (a header in raw 8-bit bytes); the case then opens without a sender.

Duplicates. A document whose sha256 is already an input file of a case is skipped as "duplicate", whatever it would have been. The
cases are searched for it once for each file, before the classification (and before a scan is read with OCR), so that a file that is
sent again costs no decision and no reading and is a duplicate also when the decider cannot be reached. A copy of a confirmation in
the same scan, which has no case yet when it is classed, is found when its turn comes, by the hashes of the confirmations that this
scan has opened a case for. Three kinds of document are not searched for: an export of the ERP, which is told apart before the
search, a PDF that the layout of the settings makes a PO PDF (see "A PO layout in the settings" below), and a purchase order of the
folder for orders, a PO PDF by its name (see "A purchase order of the folder for orders" below).

Exports. An export of the ERP, the order lines saved from an overview, gives a cart pre-check its PO side (aid/readers/po_export.py).
It is filed with PoStore.from_export and the three export settings: each of its POs whose rows differ from those of the PO's latest
look gets the next look, beside the PO's PDF versions (aid/po_store.py), and a PO whose rows are the same files nothing. An export
file is filed once: the same file given again, also after a newer export of its POs, and a file or an e-mail that stays in the
folder and is handled again at every pass, files nothing more (the store knows the file by its sha256), so an older export never
comes back on top of a newer one. An export or a PO PDF that files nothing because the store holds the PO so already is still a
look at the order at the time it was given (PoStore.given_at, aid/po_store.py): the scan tells the store when the file came to
the folder (_arrived), so that a file put there anew counts as given again, and one that stays there as given once. The exports are filed before the PO PDFs and the confirmations of the same scan, and among
themselves in the order of the modification times of their files in the folder, an attachment by the time of its e-mail file, the
name breaking a tie only: of two exports of one PO that wait for the same pass the newer stands, whatever their names. Each is
listed in ScanResult.stored_exports with the PO numbers of the file and those whose look it filed (none when it is given again). An
export that the store refuses is an error, as a refused PO PDF is: it stays in the folder, or its e-mail does, and the reason names
the file with the column or the row, never what a cell holds. Such a refusal comes after is_export took the file: a title of the
map that stands twice in the title row, or a row the reader refuses (a row with an item code and no PO number without fill-down, a
PO number that is a date, holds no digit or cannot be a folder name, a line id that is blank or stands twice).

Classes. classify_attachment gives a document one of the classes of DocClass by the keywords of KEYWORDS, looked for as whole words
on the first page, in lower case and without accents ("Factuuradres" is not "factuur"), in three steps.
1. A keyword of a confirmation anywhere on the page makes the document a confirmation. A confirmation names the PO (the made-up ones
   have "Uw inkooporder 250101" on row 3) and may begin a line with the words of a PO ("Purchase order confirmation"), so it is told
   first.
2. Otherwise the first of the first TITLE_LINES (three) lines of the page that begins with a keyword, of any class, decides. A PO
   gives its title there ("Inkooporder 250101", "Purchase order: 4500123") and may say "Invoice address" or "Delivery note must
   accompany the goods" further down. A line that only mentions the PO ("Uw inkooporder 250101") does not begin with the word, and a
   document that opens with "Factuur" is an invoice although its next line says "Purchase order: 250102". The keywords of po_pdf
   (TITLE_CLASSES) count nowhere else, "bestellung" being an everyday word. A line that does begin with the word, such as the label
   "Inkooporder: 250101" of a reference field, still counts as a title when no earlier title line begins with a keyword.
3. Otherwise the keywords of the other classes count anywhere on the page, class by class in the order of KEYWORDS: packing_slip,
   invoice, quotation.
When no keyword is found the decider is asked, if there is one: a "document_type" decision with the classes as options and the file
name, the first page and the text of the e-mail as context, and, for a scan read with OCR, the picture of its first page (see "Scans"
below). Its choice counts when its confidence is at least MIN_CONFIDENCE.
Otherwise the class is "other". A document without a text layer (a scan, a PNG) has no first page to read, so only the decider can
class it, unless scan_reading is on (see "Scans" below). When it cannot, the document is skipped as "no text layer; class unknown" and a
review item is written. When it classes the document as "other" with confidence, the document is skipped as "other" and no review item
is written: the aid then knows that it is not a document it handles, a signature image for one.

A PO layout in the settings. With settings.po_layout set, the layout of the PO PDF that the ERP e-mails, the first page of every PDF
is first held against that layout, as the layout reader reads it (layout_first_page and fits of aid/readers/po_pdf.py: the whole
title row, word for word, and the PO label with a value after it), before the cases are searched for a duplicate and before any
keyword counts. A PDF that fits is a PO PDF whatever else its first page says below its column titles, so a PO that asks its
supplier for an "orderbevestiging" under its lines is filed and not taken for a confirmation, and it is filed also when a case
already holds its bytes, as when it opened a case before the layout was set. Two exceptions keep a supplier's document out of the PO
store:
- a PDF whose header, the lines of its first page above its first title row (header_lines of aid/readers/po_pdf.py), holds a
  keyword of a confirmation as a whole word or phrase anywhere (titled_confirmation) is classed by the keywords, as without a layout,
  although it fits: a supplier's confirmation may repeat the PO's own label and title row, with its title under a letterhead. A PO
  of the company whose header holds such a keyword is taken for a confirmation in the same way;
- when settings.po_senders is not empty, a PDF that fits and came in an e-mail whose From address (sender_of) is not one of those
  senders, an address of the list or an address on a domain of the list, is a confirmation, also when the keywords alone would
  call it a PO: a supplier may answer with the PO itself. Such a PDF is searched for as a duplicate as any confirmation is. An
  e-mail without a From address is from nobody on the list. A file that lies in the folder by itself has no sender and passes.
A PDF that does not fit is classed as without a layout. The store reads every PO PDF with the layout and with nothing else, so a
PDF that the keywords class as a PO and that does not fit the layout is refused by the store and stays in the folder as an error.

A purchase order of the folder for orders. The folder for purchase orders of the work mailbox (sync_orders of
aid/sources/microsoft_mail.py) gives the watched folder each PDF attachment of a new e-mail that is_po_pdf takes for a purchase order,
as a bare file named <time>_<mark>_<code>.order.pdf (order_file_name): the receive time of the e-mail, the mark of Microsoft's id of it
and the first 8 hex digits of the sha256 of the PDF, a name that holds nothing of the e-mail. A bare file whose name has that form
(is_order_file) is a PO PDF whatever its page says: it is not searched as a duplicate of a case, as a PDF that fits the layout is not,
it is never classed again and never given to the decider, and it is filed as any PO PDF, read with the layout of the settings or,
without one, with the made-up template. One that the store refuses stays in the folder as an error, as a refused PO PDF does, and
opens no case. So a later change of the settings (a layout removed) cannot turn such a file into a confirmation. An attachment of an
e-mail under such a name gets nothing of this: it came in a message and is judged as any attachment, the senders of the PO e-mails
included. Only the folder for orders makes such a name: drop of aid/sources/dropin.py gives a file given on the review page under such
a name another name, and a mailbox rule that saves an attachment so named into the folder is the one other way in; no supplier names
a file with a time and two codes of hex digits. is_po_pdf classes the bytes of a PDF from memory and writes nothing: with
settings.po_layout, a first page that fits the layout and whose header names no confirmation (fits, titled_confirmation); without
one, the keywords (_by_keywords gives po_pdf: a title line among the first three that begins with a word of a PO, and no word of a
confirmation on the page). It never asks the decider. It reads the first page alone, so that a long PDF holds the folder for a moment
only; a purchase order whose later page cannot be read is therefore taken, and the scan, whose reading of the first page reads the
whole PDF, cannot read it, so that it stays in the folder as an error. A scan, a PDF without text, a PDF whose first page cannot be
read and a PDF whose list of pages cannot be read (a broken page object on any page) are none, as before, and nothing of such a PDF is
said: the exception of the reading is not kept, and while it reads, the loggers of the PDF reader, whose lines can quote
a PDF's own objects, hold their lines back (_pdf_logs_held). The reading of every other PDF logs as before.

What happens to a document, by class:
- an export: filed in the PO store as looks (stored_exports; see "Exports" above).
- po_pdf: filed in the PO store (stored_pos), read with the layout of the settings when they hold one. A PDF that the store holds
  already is filed as the version it is, and listed all the same. A PDF that the store refuses is an error.
- confirmation: the PO numbers in the text of the e-mail and on the first page (find_po_numbers with the PO number pattern of the
  settings) decide:
    two or more different ones: those count that the PO store holds (a PO it knows a PDF version or a look of) and that have one of
          the item codes of their PO as it stands on the first page as a word of its own, as held_numbers (below) requires of a held
          number; when exactly one counts, the case is opened for that one. Otherwise, when none counts or more than one, the document
          is skipped as "more than one PO number", and a review item is written;
    exactly one: a case is opened for that PO, whether the store holds it or not;
    none: the PO numbers that the store holds and that stand in the text of the e-mail or on the first page with an item code of their
          own PO on the first page (held_numbers, below) decide: exactly one gives the case its PO. Otherwise the confirmation is read
          quickly with the layout template that fits it, and the PO store is asked which POs have at least two of its item codes
          (po_by_lines, PoStore.find_by_lines). If that is exactly one PO, the case is opened for it. Otherwise (no template fits, the
          template does not fit the PDF, no PO or several) the case is opened with no PO number, which the routing sends to review
          because no version can be chosen. The pipeline's own reader may still read the file in full. po_without_number gives this
          PO of a document, so that the runner links a case without a number as the scan would link its document.
  The case is opened with the document as its only input file (a scan read with OCR: the searchable copy, then the document; see
  "Scans" below). Cases of one PO opened in the same second would get one case id, so a
  later case is opened one second after the earlier one, and so on, until its id is free (open_free). A PO found otherwise than as the
  pattern's one number, a held number among several numbers of the pattern, a held number or the lines, is the aid's guess: its case
  is opened with po_found_by in its case.json saying how (FOUND_AMONG_NUMBERS, FOUND_HELD_NUMBER, FOUND_BY_LINES), and the pipeline
  sends it to the buyer (aid/pipeline.py).
  A case whose PO the store does not hold yet waits in review for that PO, and the runner checks it again as a new case once the PO
  is filed; a case opened without a PO number waits for nothing and stays in review for the buyer, and the runner links it only when
  a PO it files is the one po_without_number gives its document (aid/runner.py, _recheck_waiting).
- any other class: skipped with the name of the class.
A try-out document of the review page (aid/tryout.py), whose first page begins with the made-up supplier's row "Proefleverancier
(verzonnen document)", is taken only while the settings offer try-outs (offers_tryouts of aid/tryout_mark.py: test_mode true and no
authorization limit set); otherwise it is skipped as "try-out document outside the test mode", whatever its class, and moves to
processed/, so that the digest says why and no case of it can ask the approver or a supplier anything.
The exports are filed first, then the PO PDFs, and only then are the confirmations matched, so that a PO and its confirmation that
arrive together find each other.

The PO numbers the store holds. held_pos gives the PO numbers of the store, those it knows a PDF version or a look of, and
held_numbers those of them that a confirmation names under a word the pattern does not know: a PO number of at least HELD_CHARS
characters that stands in the text as a token of its own, and only when one of the item codes of that PO as it stands
(PoStore.as_it_stands) stands on the first page as a word of its own, so that a number that happens to be on the page links no
document to another supplier's PO. A token of its own has no letter, digit or underscore touching it, and is not joined to one by
a run of the marks of JOINERS ("-", ".", "/" and ",") on either side: so the year of a date ("21-10-2026"), the digits of an article
code ("KM-1001") and those of an amount ("1250,00") never count, while a number before a full stop or a comma that a space or the
end follows does ("Uw referentie 250101.", "250101, 250102"). The colon is no joiner: a number that a label and a colon stand before
counts ("Ref:250101"), as a time never gives four digits on one side of its colon. Words are compared as the keywords are: without
regard to case and accents, with no letter, digit or underscore touching them. The first page is the text the scan reads (the lines
of page 1 of extract_lines of aid/readers/pdf_text.py, as _first_page_text joins them), and a PO number holds a digit in both readers
of the store.

The body of an e-mail (package P31, Task 12a, row 1.6 of the table of the design). With the setting body_as_confirmation on, an e-mail
that has no attachment is not skipped at once as "no attachment" but its body is looked at (body_of: the plain-text part, else the HTML
part with its tags taken off, a line to each line of text, without the subject). When that text names exactly one PO number that the
store holds, as a token of its own, with an item code of that PO standing in the same text (held_numbers, as for a number the pattern
does not find), and its words are no other kind of document's (the keywords class it as a confirmation or as nothing: a body that says
"factuur" or "pakbon", or that begins with the title of a purchase order, is none, and a purchase order is never filed from a body), the
aid writes the text as a PDF with a text layer (_write_body_pdf: reportlab in its invariant mode, a standard font, A4, a text line of
the PDF for each line of the body, a line wider than the page broken after a word, as many pages as it takes) in a folder of the scan's
own work folder, <cases_root>/tmp/work, named <the e-mail's name without .eml>.body.pdf (_body_pdf), and handles it as a document that
came as an attachment of that e-mail: listed as "<e-mail>/<e-mail>.body.pdf", searched for as a duplicate by its sha256 (the same body
gives the same bytes, so the same text sent twice is a duplicate), a confirmation without being classed (the decider is not asked)
and never read with OCR, and placed by the PO numbers of the e-mail and of the text as any confirmation is: a case whose po_found_by
says how the PO was found when not as the pattern's one number, which the pipeline then sends to the buyer. The e-mail moves to
processed/ as any file that was handled. An e-mail whose body names no held order, or no item code of it, or two held orders each
with an item code (nobody can say which it confirms), or whose words are another kind of document's, and an e-mail with an attachment
of any type, is handled as before: skipped as "no attachment", or by its attachments. With the setting off the body is never looked at.

Scans (package P31). With the setting scan_reading on, a page that is a picture is read with text recognition on the PC (OCR;
aid/readers/ocr_text.py), and the scan takes .jpg, .jpeg, .tif and .tiff files as documents as well, which a phone saves a photo as and
a scanner a document of several pages (a TIFF file has a page for each frame). A picture that is too small to be a page (SMALLEST_PAGE),
such as a logo, is skipped (SMALL_PICTURE) when another attachment can be the document: a PDF, or a picture that is not too small.
When there is none, a confirmation may stand on it, as a screenshot in the e-mail: it is read, but for a picture under SMALLEST_SHOT
pixels beside a larger one, which is the logo of the signature. A picture of SMALLEST_SHOT pixels or more waits until the other attachments are
classed: when none of them is a confirmation (terms, the wide banner of a signature) it is read after all, and skipped only when it is no
confirmation and holds fewer than SHOT_WORDS words. The setting is on by default; with it off
nothing of what follows happens: no document is looked at for pictures, no page is read and a .jpg file is a file of a
type that is not read. A document has a picture page when picture_pages says so of one of its pages (a PNG, JPEG or TIFF file; a PDF page
whose pictures cover at least half of it and that holds at most five visible words over them, so that a scanner's own invisible text
counts for nothing, and no more does a line that a scanner adds at the top or the foot of the page), and it is a scan when its first page is one. A PDF with text on every page, with a small logo on it or not, is
never read with OCR, and neither is a PO PDF that is known by now: an order file, or a PDF that fits the PO layout of the settings.
A document with a picture page is handled as its searchable copy. unpack has the copy made (searchable_copy), after the search for a
duplicate and before the first page is read, in a folder of the scan's own under <cases_root>/tmp/work, aid_copies_<mark>/<the first 16
hex digits of the sha256 of the document>/<the name without its extension>.searchable.pdf, with its record beside it
(<the copy without .pdf>.ocr.json); two files with the same bytes in one scan share one copy, and the folder goes with what it holds when
the scan is done, so that the only copy that stays is the one a case holds. The copy is then the document for everything that reads a
first page: the class (the keywords; and the decider, which is given the name the file came with and the first page of the copy), the PO
numbers of the e-mail and of the page, the PO numbers the store holds with an item code of their PO on the page, and the quick read by
lines. The sha256 of the document stays that of the file as it came: the search for a duplicate, the confirmations this scan has opened a
case for and the sha256 of a review item all hold it, so that a scan that is sent again costs no reading. A case from such a document
opens with two input files, the copy first, since every step reads the first, and the document as it came second; open_case of
aid/case.py copies the record beside the copy, so that input/ of the case holds the copy, its record and the document side by side
(a reader finds the record by the copy's name and the document by the name the record gives, and a copy without its record would
pass for a PDF with a text layer of its own), and a case opened again from its files, as the runner does for a case that waited for
its PO, keeps all three. A document whose first page has text and that has a picture page behind it (a text page and a scanned page) is
classed and placed by the text of its first page as any PDF with text is, and gets a copy for its later pages.
The decider is shown the scan. When no keyword classes a scan and a decider is asked, the decision carries the picture of the first
page of the copy as its images (Decision.images of aid/decider.py; _first_page_picture: a PNG of the page as the copy draws it, at
150 dpi, or at the first of 100, 70 and 50 at which it is no larger than PICTURE_BYTES), beside the text of the copy and the name the
file came with. An LlmDecider sends the picture only over a route that takes pictures, which its client says (takes_images of
aid/readers/llm_client.py): Azure OpenAI and Foundry do, and Copilot, which refuses a request with an image, does not, so that a
decider over Copilot gets the text of the copy only, as it gets that of any PDF. Only a scan carries a picture: the question about a
document whose first page has text, a PDF with a picture page behind it included, holds that text and no picture, and with scan_reading
off no question holds one.
A scan, a document whose first page is a picture, has a text that is a reading, so it is held to five rules that a PDF with text is not:
- Its one PO number, whether the page or the e-mail gives it, counts only when _coded holds for it: the store holds that PO, and one of
  its item codes stands on the page as a word of its own, as a number among several must have one. Otherwise the scan is skipped as
  SCAN_NUMBER, "scan: PO number without an item code of its order", and a review item is written: a digit read wrong would place the scan
  on another order, and the rules would prepare its changes and could write to that order's supplier. An item code is not enough, since
  one supplier gets many orders for one article (250101 and 250102 may both hold KM-0501, and a 1 misread as a 2 would pass). However the
  number was found, it places a scan only when _number_firm holds for it (package P31, fix A, finding 1 of the second reader): (a) every
  line of the copy that holds the number was read by OCR at a confidence of at least MIN_CONFIDENCE of aid/readers/ocr_text.py (0.90);
  and (b) no other order that the store holds, whose number differs from it in one digit (one digit replaced, dropped or added), has an
  item code that stands on the page as well. A number that stands in the text of the e-mail is typed, not read, and needs neither. A scan
  that fails is skipped as SCAN_NUMBER_UNFIRM, "scan: PO number read without enough certainty", a review item is written, and the review
  page shows the likely orders of the page,
  the candidates, with the other order of the pair beside the first (aid/review/placing.py). A PDF with a text layer is held to neither
  rule: its number is exact.
- Its PO, however it was found, is not of another supplier than the e-mail names (amendment 5 of the plan of P31). The supplier of an
  e-mail is the one whose address in supplier_emails is the address of its From header or of its Reply-To header (the whole address,
  without regard to case, as the sender of P26 is kept). When the store holds the PO as the order of another supplier, the scan is
  skipped as SCAN_SUPPLIER, "scan: order of another supplier than the sender's", and a review item is written. Nothing is known, and
  nothing is held against the scan, for a file that is no e-mail, for an address that no supplier has or two suppliers have, for a
  header that cannot be read and for a PO that names no supplier.
- It is read only when it has at most MAX_PICTURE_PAGES (20) picture pages: a page takes seconds, and the intake waits for it. A document with
  more is not read with OCR at all, and is skipped as TOO_MANY_PAGES, "scan: too many scanned pages to read", with a review item (package P31,
  fix A, finding 3 of the second reader), and nothing else about the document changes.
- It is never filed as a PO. A scan whose class comes out as po_pdf, by the keywords or by the decider, is skipped as "no text layer;
  class unknown" and a review item is written: what OCR read proves nothing, and every confirmation is held against the PO store.
- A scan that nobody could class (no keyword in its copy, and the decider none or not sure) is skipped as "no text layer; class
  unknown" and a review item is written, as before, though its copy has text, where a PDF with text that nobody could class is
  skipped as "other".
A file that raises while it is read, the OCR models missing from the package or a fault of the engine for one, is an error like any
other: it stays in the folder, listed as "error: <message>", and the next pass tries it again.

Filing. A file that was handled, whatever came of it, moves to processed/ in the folder under its own name, or with _2, _3 and so on
before the extension when processed/ holds that name already (to_processed). A file that raised an exception (a PDF that cannot be
read, an export that the store refuses, a decider that cannot be reached) stays where it is and is skipped as "error: <message>"; the
next scan tries it again, and so classes it again, which asks the decider again when no keyword settles the class. So does a file that
was handled and cannot be moved (another program holds it), skipped as an error as well. An e-mail stays when any of
its attachments raised, and the attachments that were handled are then handled again: a case for a confirmation is not opened twice
(the duplicate check), the PO store files a PDF once, and an export given again files nothing.

Review items. cases_root/review_items.jsonl has one JSON line for each item that the buyer must look at, appended:
{"time": <the scan's time>, "file": <the name used in the list of skipped items>, "reason": <the reason>, "sha256": <the sha256 of
the document's bytes: of the file, or of the attachment as extract_eml writes it, never of a searchable copy>}. The reasons are "no text
layer; class unknown", "more than one PO number" and, of a scan read with OCR, SCAN_NUMBER, SCAN_NUMBER_UNFIRM, SCAN_SUPPLIER and TOO_MANY_PAGES; and STUCK, which the
runner writes (write_review_item, called from aid/runner.py) for a file that stays in the folder as an error for three passes in a row.
The review page offers each to the buyer and shows its document from processed/, an attachment from its e-mail there by attachment_of,
which gives the attachment that extract_eml writes under a name: of the files of that name there, the one whose bytes have that sha256,
so that a later document of the same name is never shown in its place, whatever the times of the files. The document of a file that
stays as an error (STUCK) lies in the watched folder under its own name, and in processed/ once the runner has set it aside.

Events. ScanResult.events says what became of each document, for the tab "Bestanden" of the review page (aid/review/intake.py, where
the runner appends them to <cases_root>/intake.jsonl): (the name as the list of skipped items names it, the outcome, the detail), by
file and an e-mail's attachments in their order, as the skipped list is. The outcomes:
- "po": a PO PDF filed in the store, with "<PO number> v<version>";
- "export": an export of the ERP filed, with "<the number of its POs> <the number of those whose look was new or changed>";
- "case": a case opened for a confirmation, with the case id; "guess" when its PO was found otherwise than as the pattern's one
  number (po_found_by);
- "answer": an e-mail filed as the answer to a question of the aid, with the id of its case; "bounce" for a bounce of a message of
  the aid, "auto" for an automatic reply and "own" for a message of the aid's own side (the buyer's own reply to all, which is no
  supplier's answer), as file_reply of aid/messaging sorts them (answer_outcome);
- "skipped": a document left alone, with the reason of the list of skipped items; of a document skipped by its class (a packing slip, an
  invoice, a quotation, anything else) the class, with ":ocr" behind it when the keywords found it in the text that OCR read from a scan,
  and ":decider" when the decider chose it, both only with scan_reading on (package P31, Task 12a, row 1.4; with it off the detail is the
  class alone, as before P31): the keywords of a text layer give the class alone, as does a
  document that nobody could class (the class "other" by default), and the list of skipped items, which the digest shows, holds the
  class alone in every case. A file the scan filed before is "skipped" with the
  reason "duplicate" as well: a confirmation by the duplicate search, a PO PDF that the store holds already (PoStore.add files it as
  the version it is, which files nothing) and an export file that the store has taken before (it files nothing more). Those two are
  listed in stored_pos and stored_exports all the same, and not in the list of skipped items. An export that holds the column titles
  and no order line files nothing and is skipped as NO_ORDER_LINES, and listed in stored_exports with no PO;
- "error": a document or a file that raised and stays in the folder, with the detail of error_detail: "export: <reason>" for an export
  that the store refused (ExportRefused.reason, one of REFUSALS of aid/readers/po_export.py), "version" for a PO PDF whose version
  number the store holds from another file (VersionHeld), and "" for any other error: the text of an error is never an event's. A
  file that was handled and cannot be moved has no event of an error: the event of what it became stays its event, and the skipped
  list names the failure of the move.
"""
import hashlib
import io
import json
import logging
import mimetypes
import os
import re
import unicodedata
from collections.abc import Callable, Iterable, Iterator
from contextlib import ExitStack, contextmanager
from functools import partial
from dataclasses import dataclass
from datetime import datetime, timedelta
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, Literal, get_args

from pydantic import BaseModel
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from aid import linked
from aid.case import TEMPORARY, WORK, Case, find_case_by_hash, find_cases_by_hash, open_case, sha256_file, work_copy_folder
from aid.decider import MIN_CONFIDENCE, Decider, Decision
from aid.messaging import kind_of
from aid.pipeline import file_answer
from aid.po_store import PoStore, VersionHeld
from aid.po_store import _item_codes            # the item codes of a PO's Document, as find_by_lines takes them
from aid.readers.ocr_text import MAX_PICTURE_PAGES, PICTURE_SUFFIXES, TooManyPicturePages, ocr_record, picture_pages, reads_scans, searchable_copy
from aid.readers.ocr_text import MIN_CONFIDENCE as OCR_CONFIDENCE
from aid.readers.ocr_text import _writable as _font_text      # the text a standard PDF font can write, which the PDF of a body is written in
from aid.readers.pdf_text import extract_lines, extract_rows, render_page
from aid.readers.po_export import EXPORT_SUFFIXES, ExportRefused, _DEVICES, is_export, is_folder_name
from aid.readers.po_layout import PoLayout
from aid.readers.po_pdf import fits, header_lines, layout_first_page
from aid.readers.supplier_parser import LayoutTemplate, detect_template, load_templates, read_with_template
from aid.schema import Document
from aid.settings import Settings, is_own_address
from aid.tryout_mark import TRYOUT_OUTSIDE, is_tryout_text, offers_tryouts

DocClass = Literal["po_pdf", "confirmation", "packing_slip", "invoice", "quotation", "other"]
# Who gave a document its class (see "Events" in the module docstring): the keywords in its text layer ("text"), the keywords in the text
# OCR read from a scan ("ocr"; scan_reading on, a document whose first page is a picture) or the decider ("decider").
Given = Literal["text", "ocr", "decider"]
EXPORT = "export"                                # the kind of an export of the ERP: told apart before the classes, and none of them
# Why a .csv or .xlsx file is skipped while export_columns is set: is_export does not take it, because no row of it holds every column
# title of the map or it cannot be read as a table (see the module docstring).
NOT_AN_EXPORT = "spreadsheet without the export's column titles"
SMALL_PICTURE = "picture too small to be a page"
# Why an export is skipped that holds the column titles of the map and no order line (an overview exported with a filter that matches
# nothing): it files nothing.
NO_ORDER_LINES = "export without order lines"

# The keywords of each class; the order of the classes matters (see the module docstring). Compared as whole words after lower-casing
# and removing accents, so "auftragsbestätigung" also finds "AUFTRAGSBESTÄTIGUNG" and "Auftragsbestatigung", and "factuur" does not
# find "Factuuradres".
KEYWORDS: dict[DocClass, list[str]] = {
    "confirmation": ["orderbevestiging", "opdrachtbevestiging", "auftragsbestätigung", "bestellbestätigung", "order confirmation",
                     "order acknowledgement", "order acknowledgment", "acknowledgement of order"],
    "po_pdf": ["inkooporder", "purchase order", "bestellung"],
    "packing_slip": ["pakbon", "lieferschein", "packing slip", "delivery note"],
    "invoice": ["factuur", "rechnung", "invoice"],
    "quotation": ["offerte", "angebot", "quotation", "quote"],
}
TITLE_LINES = 3                                  # the lines at the top of the first page that give a document its title
TITLE_CLASSES = ("po_pdf",)                      # the classes whose keywords count only where one of those lines begins with them

REVIEW_ITEMS_FILE = "review_items.jsonl"
PROCESSED_FOLDER = "processed"
DOCUMENT_SUFFIXES = (".pdf", ".png")             # the types of file that are classified; an .eml is opened for its attachments
# The types of file that are classified while scan_reading is on: those above and the picture files that OCR reads (a phone saves a photo
# as a JPEG).
PICTURE_DOCUMENTS = (*DOCUMENT_SUFFIXES, *(suffix for suffix in PICTURE_SUFFIXES if suffix not in DOCUMENT_SUFFIXES))
SMALLEST_PAGE = 800                              # the longer side, in pixels, of the smallest picture that may be a page: A4 at under 70 dpi
SHOT_WORDS = 30                                  # a screenshot that is no confirmation and holds fewer words than this is a logo
SMALLEST_SHOT = 400                              # and of the smallest picture on which a confirmation may stand as a screenshot, beside another picture
COPY_SUFFIX = ".searchable.pdf"                  # the end of the name of a searchable copy: <the name without its extension>.searchable.pdf
BODY_SUFFIX = ".body.pdf"                        # the end of the name of the PDF of the body of an e-mail: <the e-mail's name without .eml>.body.pdf
BODY_FONT, BODY_SIZE, BODY_LEADING, BODY_MARGIN = "Helvetica", 10, 14, 40     # the PDF of a body: a standard font, in points; the page is A4
# The picture of the first page of a scan that a decider is shown: the first of these resolutions at which its PNG is no larger than
# PICTURE_BYTES, so that a big photo does not outgrow what a service takes of an image.
PICTURE_DPI = (150, 100, 70, 50)
PICTURE_BYTES = 3_500_000
# The reasons of two review items that only a scan read with OCR gives (see "Scans" in the module docstring); aid/review/status.py knows
# each by its kind (LOOK_REASONS) and aid/review/intake.py by its label (SKIPPED).
SCAN_NUMBER = "scan: PO number without an item code of its order"
SCAN_SUPPLIER = "scan: order of another supplier than the sender's"
SCAN_NUMBER_UNFIRM = "scan: PO number read without enough certainty"   # a number that may be a misreading (_number_firm): see the rules of a scan
TOO_MANY_PAGES = "scan: too many scanned pages to read"          # a document of more than MAX_PICTURE_PAGES picture pages is not read with OCR
# The reason of a review item that the runner writes, not the scan (aid/runner.py, _intake): a file that stays in the watched folder as an
# error for STUCK_PASSES passes in a row. aid/review/status.py knows it by its kind (LOOK_REASONS).
STUCK = "file stays as an error for three passes"
STUCK_PASSES = 3
CONTEXT_CHARS = 4000                             # the most of the e-mail text, and of the first page, that a decision is given
CASE_ID_TRIES = 1000                             # how many seconds after the time of the scan a free case id is looked for
HELD_CHARS = 4                                   # the fewest characters of a PO number that held_numbers looks for
JOINERS = "-./,"                                 # the marks that join a number to the letters or digits beside it (held_numbers)
_DIGIT = re.compile(r"\d")                       # a digit right after a number found: the number was cut short (find_po_numbers)
# How the PO of a case was found when not by the one number the pattern found (case.json's po_found_by; ruling N18): a held number
# chosen among several numbers of the pattern, a held number when the pattern found none, the quick read by lines.
FOUND_AMONG_NUMBERS, FOUND_HELD_NUMBER, FOUND_BY_LINES = "held number among the pattern's numbers", "held number", "lines"
FOUND_IN_SCAN = "scan text"
NAME_BYTES = 200                                 # the longest name, in UTF-8 bytes, that an attachment is written under
RESOURCE_TYPES = ("image", "text", "audio", "video", "font")      # what a multipart/related holds besides its body: its pictures and styles
ORDER_SUFFIX = ".order.pdf"                      # the end of the name of a purchase order of the folder for orders (order_file_name)
# The name of such a purchase order: the receive time of its e-mail, the mark of Microsoft's id of the e-mail and the code of the PDF.
_ORDER_FILE = re.compile(r"[0-9]{8}T[0-9]{6}_[0-9a-f]{12}_[0-9a-f]{8}\.order\.pdf")
_PDF_LOGGERS = ("pdfminer", "pdfplumber")         # the loggers of the PDF reader, whose lines can quote a PDF's own objects

_OPTIONS_MEAN = {
    "po_pdf": "a purchase order of the buyer's company, as it is sent to a supplier",
    "confirmation": "a supplier's confirmation of a purchase order",
    "packing_slip": "a packing slip or delivery note that comes with goods",
    "invoice": "an invoice",
    "quotation": "a quotation or offer",
    "other": "anything else, such as a logo, a signature image, general terms or a data sheet",
}


class ScanResult(BaseModel):
    new_cases: list[str] = []                    # the ids of the cases opened, in the order of the files
    stored_pos: list[str] = []                   # the PO number of each PO PDF filed in the store
    skipped: list[tuple[str, str]] = []          # (name, reason) of each item left alone: by file, and an e-mail's attachments in their order
    replies: list[tuple[str, str]] = []          # (file, case id) of each e-mail filed as an answer to a question of the aid
    answered: list[str] = []                     # the case id of each of those that is a real reply (no bounce, no automatic reply)
    # (the name as the skipped list names it, the PO numbers of the file, and those of them that were new or changed, whose look it
    # filed) of each export of the ERP filed in the store, in the order of filing
    stored_exports: list[tuple[str, list[str], list[str]]] = []
    # (the name as the skipped list names it, the outcome, the detail) of each document, by file and an e-mail's attachments in their
    # order: what the tab "Bestanden" of the review page shows of it (see "Events" in the module docstring)
    events: list[tuple[str, str, str]] = []


# --- classes ---

def classify_attachment(path: Path, text: str | None, decider: Decider | None = None, email_text: str | None = None) -> DocClass:
    """The class of the document (see the module docstring): the class that the keywords give, whole words on the first page, a
    confirmation first, then the first of the title lines that begins with a keyword, then the other classes in the order of KEYWORDS;
    else the class the decider chooses with a confidence of at least MIN_CONFIDENCE, else "other".

    `text` is the text of the first page; None reads it from the file, which is "" for a file that is not a PDF and for a scan.
    `email_text` is the text of the e-mail that carried the file, if any; only the decider's question holds it. The decider is not
    asked when a keyword settles the class, and it is asked at most once."""
    return _classify(Path(path), text, decider, email_text)[0] or "other"


def _classify(path: Path, text: str | None, decider: Decider | None, email_text: str | None,
              picture: Callable[[], bytes] | None = None) -> tuple[DocClass | None, Given | None]:
    """classify_attachment, but with None where it would say "other" for want of an answer, so that a scan that the decider
    could not class differs from one that it classed as "other", and with who gave the class: "text" when the keywords found it in the
    text, "decider" when the decider chose it, None when there is no class. `picture` makes the PNG of the first page of a scan, which
    the question to the decider carries; it is called only when the decider is asked."""
    if text is None:
        text = _first_page_text(path)
    doc_class = _by_keywords(text)
    if doc_class is not None:
        return doc_class, "text"
    if decider is not None and (doc_class := _ask(decider, path, text, email_text, picture)) is not None:
        return doc_class, "decider"
    return None, None


def _by_keywords(text: str) -> DocClass | None:
    """The class that the keywords of KEYWORDS give the text, by the rules of the module docstring, or None."""
    page = _fold(text)
    titles = [_fold(line) for line in [line for line in text.splitlines() if line.strip()][:TITLE_LINES]]
    if any(_has_word(page, _fold(word)) for word in KEYWORDS["confirmation"]):
        return "confirmation"
    for title in titles:                                             # the first title line that begins with a keyword decides
        for doc_class, words in KEYWORDS.items():
            if any(_begins_with(title, _fold(word)) for word in words):
                return doc_class
    for doc_class, words in KEYWORDS.items():                        # then the classes whose keywords count anywhere on the page
        if doc_class not in TITLE_CLASSES and any(_has_word(page, _fold(word)) for word in words):
            return doc_class
    return None


def titled_confirmation(text: str, layout: PoLayout) -> bool:
    """Whether a first page that fits the PO layout says in its header that it is a confirmation: a line above its first title row
    (header_lines of aid/readers/po_pdf.py) holds a keyword of a confirmation as a whole word or phrase, anywhere on the line, in any
    case and with or without its accents. A keyword below the title row is no title."""
    return any(_has_word(_fold(line), _fold(word)) for line in header_lines(text, layout) for word in KEYWORDS["confirmation"])


def _ask(decider: Decider, path: Path, text: str, email_text: str | None, picture: Callable[[], bytes] | None = None) -> DocClass | None:
    """The class that the decider chooses with enough confidence, or None. The decision carries the picture of the first page, the
    PNG that `picture` makes, when there is one (a scan read with OCR; see "Scans" in the module docstring)."""
    options = list(get_args(DocClass))
    context: dict = {"file_name": path.name, "what_the_options_mean": _OPTIONS_MEAN}
    if email_text and email_text.strip():
        context["email_text"] = email_text[:CONTEXT_CHARS]
    if text.strip():
        context["first_page"] = text[:CONTEXT_CHARS]
    answer = decider.decide(Decision(kind="document_type", options=options, context=context, images=[] if picture is None else [picture()]))
    return answer.choice if answer.choice in options and answer.confidence >= MIN_CONFIDENCE else None


def _picture_side(path: Path) -> int:
    """The longer side of a picture in pixels; SMALLEST_PAGE for a file that is no picture, or that no program can open: neither is too small."""
    if path.suffix.lower() not in PICTURE_SUFFIXES:
        return SMALLEST_PAGE
    from PIL import Image
    try:
        with Image.open(path) as picture:
            return max(picture.size)
    except Exception:
        return SMALLEST_PAGE


def _small_picture(path: Path, others: Iterable[Path]) -> Literal["logo", "shot"] | None:
    """What a picture too small to be a page is beside another document of the same e-mail (`others`, of the types that are read) that can be the one
    the e-mail is about, a PDF or a larger picture: a "logo", or a "shot" when it is large enough for a screenshot (SMALLEST_SHOT) and that document
    can be anything. None for any other file. See "Scans" in the module docstring."""
    if (side := _picture_side(path)) >= SMALLEST_PAGE:
        return None
    best = max((_picture_side(other) for other in others), default=0)
    if side < SMALLEST_SHOT <= best:
        return "logo"
    return "shot" if best >= SMALLEST_PAGE else None


def _first_page_text(path: Path) -> str:
    """The text of the first page of a PDF, a line to each text line; "" for a scan and for a file that is not a PDF. A .pdf
    that cannot be read raises."""
    if path.suffix.lower() != ".pdf":
        return ""
    return "\n".join(line.text for line in extract_lines(path) if line.page == 1)


def _first_page_picture(copy: Path) -> bytes:
    """The picture of the first page of a searchable copy as the bytes of a PNG, which the decider is shown: the page as the copy draws
    it, the scan turned upright and without the invisible text, at the first of PICTURE_DPI whose PNG is no larger than PICTURE_BYTES,
    the last of them when none is."""
    for dpi in PICTURE_DPI:
        picture = render_page(copy, 1, dpi)
        if len(picture) <= PICTURE_BYTES:
            break
    return picture


def body_of(eml: Path) -> str:
    """The text of the body of the e-mail file as extract_eml reads it (the plain-text part, else the HTML part with its tags taken
    off, a line to each line of text, without the subject), "" for an e-mail with no text. An e-mail that cannot be parsed raises."""
    return _body_text(BytesParser(policy=policy.default).parsebytes(Path(eml).read_bytes()))


def _write_body_pdf(text: str, dest: Path) -> None:
    """Write the text as a PDF with a text layer at `dest` (reportlab, a standard font, A4, as aid/practice/make.py writes text): a text
    line of the PDF for each line of the text, a line that is wider than the page broken after a word, as many pages as it takes. The
    text is written as the standard font can write it (_writable of aid/readers/ocr_text.py: a letter it lacks comes out as the letter
    without its mark). The PDF is written in reportlab's invariant mode, so that the same text gives the same bytes at every pass."""
    width, height = A4
    room, per_page = width - 2 * BODY_MARGIN, int((height - 2 * BODY_MARGIN) // BODY_LEADING)
    rows = [row for line in text.splitlines() for row in _wrapped(_font_text(line), room)]
    canvas = Canvas(str(dest), pagesize=A4, invariant=1)
    for number, row in enumerate(rows):
        place = number % per_page
        if number and place == 0:
            canvas.showPage()
        canvas.setFont(BODY_FONT, BODY_SIZE)
        canvas.drawString(BODY_MARGIN, height - BODY_MARGIN - BODY_SIZE - place * BODY_LEADING, row)
    canvas.save()


def _wrapped(line: str, room: float) -> list[str]:
    """The line as rows no wider than `room` points in the font of the body's PDF, broken after a word; a word wider than a row is cut
    into rows of full width (_chunks). An empty line gives no row."""
    rows, current = [], ""
    for word in line.split():
        if stringWidth(word, BODY_FONT, BODY_SIZE) > room:           # a word that fills a row by itself: its full rows, then what is left
            if current:
                rows.append(current)
            *full, word = _chunks(word, room)
            rows.extend(full)
            current = ""
        candidate = f"{current} {word}" if current else word
        if stringWidth(candidate, BODY_FONT, BODY_SIZE) <= room:
            current = candidate
        else:
            rows.append(current)
            current = word
    return rows + ([current] if current else [])


def _chunks(word: str, room: float) -> list[str]:
    """The word cut into pieces, each as wide as fits `room` points in the font of the body's PDF (at least one letter), in one pass over
    its letters, so that a very long word (a link, an encoded blob) costs no more than its length."""
    pieces, start, used = [], 0, 0.0
    for place, letter in enumerate(word):
        width = stringWidth(letter, BODY_FONT, BODY_SIZE)
        if used + width > room and place > start:
            pieces.append(word[start:place])
            start, used = place, 0.0
        used += width
    return pieces + [word[start:]]


# --- the purchase orders of the folder for orders ---

def is_order_file(name: str) -> bool:
    """Whether a name is that of a purchase order that the folder for orders gave the watched folder (sync_orders of
    aid/sources/microsoft_mail.py): <time>_<mark>_<code>.order.pdf, made by the aid from the receive time of the e-mail, the mark of
    Microsoft's id of it and the first 8 hex digits of the sha256 of the PDF (order_file_name). It holds nothing of the e-mail. A name
    with a folder in it is none."""
    return _ORDER_FILE.fullmatch(name) is not None


def order_file_name(stem: str, data: bytes) -> str:
    """The name of the order file of a PDF of the folder for orders: <stem>_<the first 8 hex digits of the sha256 of its bytes>.order.pdf,
    the stem being <the receive time of the e-mail as YYYYmmddTHHMMSS>_<the mark of Microsoft's id of it>. Two attachments with the same
    bytes give one name."""
    return f"{stem}_{hashlib.sha256(data).hexdigest()[:8]}{ORDER_SUFFIX}"


def is_po_pdf(data: bytes, settings: Settings) -> bool:
    """Whether the bytes of a PDF are a purchase order by the aid's own classification, without a sender and without the decider:
    with settings.po_layout, a first page that fits the layout and whose header names no confirmation (fits, titled_confirmation);
    without one, the keywords (_by_keywords gives po_pdf: a title line among the first three that begins with a word of a PO, and no
    word of a confirmation on the page). The first page is read as the scan reads it from a file, with the cells cut apart for the
    layout (extract_rows of a binary stream of the bytes), so the PDF is read from memory and nothing is written. Only that page is
    read (pages=[1]), so that a long PDF (a price list, a catalogue) holds the folder for a moment only. A scan, a PDF without text and
    a PDF whose first page cannot be read (any exception of the reading) are none, and so is a PDF whose list of pages cannot be read (a
    broken page object on any page). A purchase order whose first page reads and a later page does not is taken, and the scan, whose
    reading of the first page reads the whole PDF, cannot read it, so that it stays in the watched folder as an error. Nothing of a
    PDF that is none is said anywhere: the exception is not kept, and while it reads, the loggers of the PDF reader hold their lines
    back (_pdf_logs_held)."""
    layout = settings.po_layout
    try:
        with _pdf_logs_held():
            rows = extract_rows(io.BytesIO(data), cut_cells=layout is not None, pages=[1])
        page = "\n".join(row.line.text for row in rows if row.line.page == 1)
        if layout is not None:
            return fits(page, layout) and not titled_confirmation(page, layout)
        return _by_keywords(page) == "po_pdf"
    except Exception:                                # the PDF's own: it is no purchase order, and its text is not kept
        return False


@contextmanager
def _pdf_logs_held() -> Iterator[None]:
    """For the time of the block, the loggers of the PDF reader (_PDF_LOGGERS) hold their lines back: each gets a handler that drops
    them and stops passing them up, so that the lines of their child loggers ("pdfminer.pdfinterp" and the like), at every level, stop
    there and never reach the console, runner.out or a log. Disabling a logger, or setting its level, would not hold the lines of its
    children. Afterwards each has its handlers and its propagation as before, so that the reading of every other PDF logs as it did.
    The runner reads one PDF at a time in one thread, so no other reading sees the change."""
    held = []
    for name in _PDF_LOGGERS:
        logger, handler = logging.getLogger(name), logging.NullHandler()
        held.append((logger, handler, logger.propagate))
        logger.addHandler(handler)
        logger.propagate = False
    try:
        yield
    finally:
        for logger, handler, propagate in held:
            logger.removeHandler(handler)
            logger.propagate = propagate


def _fold(text: str) -> str:
    """The text as keywords are looked for in it: without accents, in lower case, with single spaces."""
    bare = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return " ".join(bare.casefold().split())


def _has_word(folded: str, word: str) -> bool:
    """Whether the folded text holds the folded word or words as whole words, that is, with no letter, digit or underscore touching them.
    Lookarounds and not \\b, so that a word that starts or ends with punctuation ("c.o.d.") is found too."""
    return re.search(rf"(?<!\w){re.escape(word)}(?!\w)", folded) is not None


def _begins_with(folded: str, word: str) -> bool:
    """Whether the folded line begins with the folded word or words, as a whole word."""
    return re.match(rf"{re.escape(word)}(?!\w)", folded) is not None


# --- PO numbers ---

def find_po_numbers(text: str, pattern: str) -> list[str]:
    """The PO numbers in the text, each once, in the order in which they first appear. `pattern` is a regular expression whose
    first group is the number (the PO number pattern of the settings); it is matched without regard to case. A pattern without a
    group gives the whole match. A number that a digit follows directly in the text, at the end of the group, is passed over whatever
    the pattern, since a number cut short is never a PO number. So under the default pattern and the pattern of the fields
    (aid/review/exact_settings.py), whose match starts after a word, a longer number is taken whole or not at all; a pattern of another
    form whose match can start inside a number may still take the tail of a longer one. A number must work as a folder name."""
    numbers: list[str] = []
    for found in re.finditer(pattern, text, re.IGNORECASE):
        group = 1 if found.re.groups else 0
        number = found.group(group)
        if is_folder_name(number) and _DIGIT.match(text, found.end(group)) is None and number not in numbers:
            numbers.append(number)
    return numbers


def held_pos(store: PoStore) -> list[str]:
    """The PO numbers the store holds: those it knows a PDF version or a look of (PoStore.as_it_stands), in the order in which
    find_by_lines takes them, the shorter number first and then by its text; [] for a store without a folder. A PO whose files cannot
    be read is passed over."""
    held = []
    for number in _store_numbers(store):
        try:
            if store.as_it_stands(number) is not None:
                held.append(number)
        except (OSError, ValueError):
            continue
    return held


def held_numbers(text: str, first_page: str, store: PoStore) -> list[str]:
    """The PO numbers the store holds (held_pos) of at least HELD_CHARS characters that stand in `text` as a token of their own, each
    only when one of the item codes of that PO as it stands stands on `first_page` as a word of its own, in the order of held_pos (see
    the module docstring). `text` is what the number may stand in, the e-mail's text and the first page for the scan; `first_page` is
    the first page as the scan reads it."""
    text, page = _fold(text), _fold(first_page)
    return [number for number in _store_numbers(store)
            if len(number) >= HELD_CHARS and _stands_apart(text, _fold(number)) and _coded(store, number, page)]


def _stands_apart(folded: str, number: str) -> bool:
    """Whether the folded text holds the folded number as a token of its own: no letter, digit or underscore touching it, and not
    joined to one by a run of the marks of JOINERS on either side (see the module docstring)."""
    marks = re.escape(JOINERS)
    for found in re.finditer(rf"(?<!\w){re.escape(number)}(?![{marks}]*\w)", folded):
        if re.search(rf"\w[{marks}]+\Z", folded[:found.start()]) is None:
            return True
    return False


def _coded(store: PoStore, number: str, page: str) -> bool:
    """Whether the store holds the PO `number` and one of the item codes of that PO as it stands stands on the folded first page as a
    word of its own."""
    standing = store.as_it_stands(number)
    return standing is not None and any(_has_word(page, _fold(code)) for code in _item_codes(standing.document))


def near_numbers(number: str, held: Iterable[str]) -> list[str]:
    """The numbers of `held` that differ from `number` in one digit: one character replaced (the same length), dropped or added."""
    return [other for other in held if other != number and _one_edit(number, other)]


def _one_edit(a: str, b: str) -> bool:
    """Whether the two different texts differ by one character replaced, or by one character dropped from the longer."""
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    short, long = sorted((a, b), key=len)
    return len(long) - len(short) == 1 and any(long[:at] + long[at + 1:] == short for at in range(len(long)))


def po_without_number(path: Path, text: str, first_page: str, store: PoStore,
                      templates: Callable[[], list[LayoutTemplate]]) -> tuple[str | None, str | None]:
    """The PO of a confirmation in which the pattern finds no number, as the scan gives it (see the module docstring), and how it was
    found: the one number held_numbers finds in `text` with an item code of its PO on `first_page` (FOUND_HELD_NUMBER), else the one PO
    that a quick read of its lines points to (po_by_lines, FOUND_BY_LINES), else (None, None). `path` is the document, and `templates`
    gives the layout templates, read only when they are needed."""
    held = held_numbers(text, first_page, store)
    if len(held) == 1:
        return held[0], FOUND_HELD_NUMBER
    found = po_by_lines(path, first_page, store, templates)
    return (found, FOUND_BY_LINES) if found is not None else (None, None)


def po_by_lines(path: Path, first_page: str, store: PoStore, templates: Callable[[], list[LayoutTemplate]]) -> str | None:
    """The one PO that the lines of a quick read of the confirmation at `path` point to (quick_read, PoStore.find_by_lines), or None."""
    reading = quick_read(path, first_page, templates)
    found = store.find_by_lines(reading) if reading is not None else []
    return found[0] if len(found) == 1 else None


def quick_read(path: Path, first_page: str, templates: Callable[[], list[LayoutTemplate]]) -> Document | None:
    """The quick read of the confirmation at `path` with the layout template that fits it, whose lines po_by_lines holds against the
    store; None for a file that has no text layer to read (an empty first page), a document that no template fits and a template that
    does not fit. That is no error, because the pipeline's reader may still read the file."""
    if not first_page.strip():
        return None
    template = detect_template(path, templates())
    if template is None:
        return None
    try:
        return read_with_template(path, template)
    except ValueError:
        return None


def could_be_po(numbers: Iterable[str], first_page: str, reading: Document | None, store: PoStore) -> bool:
    """Whether one of the PO numbers can be what po_without_number gives a document with this first page and this quick read: the
    number stands on the page as held_numbers requires (at least HELD_CHARS characters, a token of its own, and an item code of its PO
    on the page), or its PO as it stands holds two of the item codes of the reading, as PoStore.find_by_lines requires. When none can,
    po_without_number gives none of them, so a caller may pass over the document for them."""
    page = _fold(first_page)
    codes = _item_codes(reading) if reading is not None else set()
    for number in numbers:
        if len(number) >= HELD_CHARS and _stands_apart(page, _fold(number)) and _coded(store, number, page):
            return True
        if len(codes) >= 2 and (standing := store.as_it_stands(number)) is not None and len(codes & _item_codes(standing.document)) >= 2:
            return True
    return False


def _store_numbers(store: PoStore) -> list[str]:
    """The names of the folders of the store, a PO number each when the store holds it, in the order of held_pos."""
    if not store.root.is_dir():
        return []
    return [path.name for path in sorted(store.root.iterdir(), key=lambda path: (len(path.name), path.name)) if path.is_dir()]


def open_free(cases_root: Path, kind: str, files: list[Path], po_number: str | None, now: datetime, found_by: str | None = None,
              sender: str | None = None, answers: str | None = None) -> Case:
    """open_case (aid/case.py) at `now`, or at the first second after it that gives the case an id no case has, trying CASE_ID_TRIES
    seconds; the last FileExistsError when none is free. Cases of one PO opened in the same second would get one case id. found_by is
    how the PO number was found when not as the pattern's one number (case.json's po_found_by)."""
    for seconds in range(CASE_ID_TRIES):
        try:
            return open_case(cases_root, kind, files, po_number, now + timedelta(seconds=seconds), found_by, sender,
                             **({} if answers is None else {"answers": answers}))
        except FileExistsError as error:
            taken = error
    raise taken


# --- e-mails ---

def extract_eml(path: Path, out_dir: Path) -> tuple[str, list[Path]]:
    """Open the e-mail file with the standard library and return (text, attachments).

    The text is the subject and then the body, a line to each line of text. The body is the plain-text part; an e-mail that has only
    an HTML part (or a plain-text part with nothing in it) gives the HTML part with its tags stripped, its entities turned into
    characters and its scripts and styles left out.

    The attachments are the leaf parts of the e-mail that are not its body, at any depth. Every multipart is searched, those that make
    the body too (an alternative, a related), so a PDF in the HTML branch of an alternative, beside the pictures of a related or in a
    multipart inside a signed message is found (a signature part is an attachment as well). A multipart/related holds the body and its
    resources: its pictures, styles and other media (image, text, audio, video, font) are no attachments unless they say so, and its
    other parts, a PDF for one, are. A text part with no file name that does not say it is an attachment is body text, however many
    there are. A forwarded message is one attachment and is not opened.

    The attachments are written to out_dir/<the first 12 hex digits of the sha256 of the e-mail file>/ under their own names, made
    safe to write: no folders, none of the characters that file systems refuse, no dots or spaces at the ends, at most NAME_BYTES
    bytes. A name without an extension takes the extension of the type of its part (application/pdf, image/png, message/rfc822 and the
    types the system knows), and an attachment without a name is called attachment_<n>. A name that an earlier attachment of the same
    e-mail has taken gets _2, _3 and so on before its extension. Windows device names get a leading underscore without taking a
    name that another attachment had before that rule. The attachments are returned in the order of the e-mail."""
    data = Path(path).read_bytes()
    message = BytesParser(policy=policy.default).parsebytes(data)
    subject = " ".join(str(message["subject"] or "").split())
    text = "\n".join(part for part in (subject, _body_text(message)) if part)
    folder = Path(out_dir) / hashlib.sha256(data).hexdigest()[:12]
    attachments: list[Path] = []
    for name, part in _named_attachments(message):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(_payload(part))
        attachments.append(folder / name)
    return text, attachments


def attachment_of(eml: Path, name: str) -> bytes | None:
    """The bytes of the attachment of the e-mail file that extract_eml writes under `name`, the name that follows the e-mail's own
    in the list of skipped items ("PO.eml/<name>"). A review item from before device names got an underscore can still refer to the
    old name. Nothing is written: the review page shows the attachment from the e-mail in processed/."""
    message = BytesParser(policy=policy.default).parsebytes(Path(eml).read_bytes())
    return next((_payload(part) for named, part in _named_attachments(message, include_old_names=True) if named == name), None)


def _named_attachments(message: EmailMessage, *, include_old_names: bool = False) -> Iterator[tuple[str, EmailMessage]]:
    """Each attachment in e-mail order with its safe name. Reserve previous names before adding prefixes. Include old names
    as aliases for looking up earlier review items when requested."""
    old_attachments: list[tuple[str, EmailMessage]] = []
    taken: set[str] = set()

    def is_taken(candidate: str) -> bool:
        return candidate.casefold() in taken

    for number, part in enumerate(_attachments(message), 1):
        old_name = _free_name(_attachment_name(part, number), is_taken)
        taken.add(old_name.casefold())
        old_attachments.append((old_name, part))

    for old_name, part in old_attachments:
        name = old_name
        if _is_device_name(old_name):
            name = _free_name(safe_name(old_name, ""), is_taken)
            taken.add(name.casefold())
        yield name, part
        if include_old_names and name != old_name:
            yield old_name, part


def sender_of(eml: Path) -> str | None:
    """The address of the From header of the e-mail file, in lower case: of several addresses the first. None for an e-mail without
    a From header, and for one whose From header holds no address with a name before the at sign and a domain after it."""
    message = BytesParser(policy=policy.default).parsebytes(Path(eml).read_bytes(), headersonly=True)
    return _address_in(message, "From")


def reply_address(eml: Path) -> str | None:
    """The address a reply to the e-mail file goes to, in lower case: that of its Reply-To header, read as sender_of reads the From
    header, else that of its From header; None when neither holds one, and when the parser cannot read the headers (P26: the
    sender as the supplier's address; sender_of itself raises then, as it did before)."""
    try:
        message = BytesParser(policy=policy.default).parsebytes(Path(eml).read_bytes(), headersonly=True)
        return _address_in(message, "Reply-To") or _address_in(message, "From")
    except (AttributeError, ValueError, IndexError, LookupError):
        return None


def _address_in(message: EmailMessage, header: str) -> str | None:
    """The first address of the header with a name before the at sign and a domain after it, in lower case; None without one."""
    found = message[header]
    addresses = found.addresses if found is not None else ()
    return next((f"{address.username}@{address.domain}".lower() for address in addresses if address.username and address.domain), None)


def _writable(text: str) -> bool:
    """Whether the text can be written as UTF-8, as case.json is: a header in raw 8-bit bytes is read with escape characters that
    cannot."""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _sent_by(sender: str, senders: list[str]) -> bool:
    """Whether the address is one of the senders: an address of the list, or an address on a domain of the list, which is an entry
    without a name before the at sign, written with or without the at sign. Case and outer spaces do not count. A domain under a
    listed domain is another domain."""
    domain = sender.rpartition("@")[2]
    return any(entry == sender or entry.removeprefix("@") == domain for entry in (entry.strip().lower() for entry in senders))


def _body_text(message: EmailMessage) -> str:
    """The text of the body (see extract_eml): the plain-text part, else the HTML part, and "" when neither has text."""
    for kind in ("plain", "html"):
        part = message.get_body(preferencelist=(kind,))
        if part is not None:
            text = _text_of(part)
            text = _clean(_strip_tags(text) if kind == "html" else text)
            if text:
                return text
    return ""


def _text_of(part: EmailMessage) -> str:
    """The text of a text part. A character set that Python does not know is read as UTF-8, so that one e-mail cannot stop a scan."""
    try:
        return part.get_content()
    except (LookupError, UnicodeError):
        return part.get_payload(decode=True).decode("utf-8", errors="replace")


def _clean(text: str) -> str:
    """The text with single spaces, without indentation and without empty lines."""
    return "\n".join(line for line in (" ".join(line.split()) for line in text.splitlines()) if line)


class _TextFromHtml(HTMLParser):
    """The text of an HTML page: no tags, no scripts or styles, a line break where a block ends and a space between table cells."""
    BREAKS = {"br", "p", "div", "tr", "li", "ul", "ol", "table", "blockquote", "pre", "hr", "h1", "h2", "h3", "h4", "h5", "h6"}
    CELLS = {"td", "th"}
    HIDDEN = {"script", "style"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden = 0                          # how deep inside a script or style the parser is

    def handle_starttag(self, tag, attrs):
        if tag in self.HIDDEN:
            self.hidden += 1
        elif tag in self.BREAKS:
            self.parts.append("\n")
        elif tag in self.CELLS:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in self.HIDDEN:
            self.hidden = max(self.hidden - 1, 0)
        elif tag in self.BREAKS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def _strip_tags(markup: str) -> str:
    parser = _TextFromHtml()
    parser.feed(markup)
    parser.close()
    return "".join(parser.parts)


def _attachments(message: EmailMessage) -> Iterator[EmailMessage]:
    """The parts of the e-mail that are attachments, however deep they lie (see extract_eml)."""
    if message.get_content_maintype() != "multipart":
        # One part is the whole message. It is the text to read, or a file that was sent without anything around it (a scanned PDF).
        if message.is_attachment() or message.get_content_type() not in ("text/plain", "text/html"):
            yield message
        return
    yield from _attachments_in(message)


def _attachments_in(container: EmailMessage) -> Iterator[EmailMessage]:
    """The attachments in a multipart, however deep. Every part that is itself a multipart is searched in its turn, those that make the
    body too (an alternative, a related): a PDF can lie in the HTML branch of an alternative, or beside the pictures of a related. The
    other parts are decided here. A related holds the body and its resources, so a part of it counts when it is not media (image, text,
    audio, video, font) or says it is an attachment: its pictures are left out and its PDF is kept. In any other multipart the library
    decides with iter_attachments(): it leaves out the first text/plain and the first text/html, and everything in an alternative, whose
    parts are versions of the body. A text part for reading is no attachment in either."""
    related = container.get_content_subtype() == "related"
    listed = set() if related else {id(part) for part in container.iter_attachments()}
    for part in container.iter_parts():
        if part.get_content_maintype() == "multipart":
            yield from _attachments_in(part)
        elif related and not _is_resource(part):
            yield part
        elif not related and id(part) in listed and not _is_body_text(part):
            yield part


def _is_resource(part: EmailMessage) -> bool:
    """Whether a part is a picture, style sheet or other medium of a body, one that does not say it is an attachment."""
    return part.get_content_maintype() in RESOURCE_TYPES and not part.is_attachment()


def _is_body_text(part: EmailMessage) -> bool:
    """Whether a part is text for reading: text/plain or text/html with no file name that does not say it is an attachment. The
    library leaves out the first of each only; Apple Mail writes the text after an inline PDF as a second text/plain."""
    return part.get_content_type() in ("text/plain", "text/html") and part.get_filename() is None and not part.is_attachment()


_EXTENSIONS = {"application/pdf": ".pdf", "image/png": ".png", "message/rfc822": ".eml"}       # fixed here: the system's table may differ


def _attachment_name(part: EmailMessage, number: int) -> str:
    """The name an attachment used before device names got a prefix, before a name that is taken gets a number."""
    content_type = part.get_content_type()
    extension = _EXTENSIONS.get(content_type) or mimetypes.guess_extension(content_type) or ""
    return _safe_name(part.get_filename() or "", f"attachment_{number}", extension, prefix_devices=False)


def safe_name(name: str, fallback: str, extension: str = "") -> str:
    """A name made safe to write a file under, as an attachment's name is (see extract_eml): its last part after any folder, each
    character that file systems refuse made "_", no dots or spaces at its ends, `fallback` when nothing is left, `extension` added when
    it has none, an underscore before a Windows device name, and at most NAME_BYTES bytes, cut on a character boundary before
    its extension of at most 16 characters.
    aid/sources/dropin.py names a file given to the watched folder by this rule as well."""
    return _safe_name(name, fallback, extension, prefix_devices=True)


def _is_device_name(name: str) -> bool:
    return name.split(".", 1)[0].rstrip(" ").upper() in _DEVICES


def _safe_name(name: str, fallback: str, extension: str, *, prefix_devices: bool) -> str:
    last = re.split(r"[\\/]", name or "")[-1]                                         # a path in the name leaves only its last part
    name = re.sub(r"[\x00-\x1f\x7f:*?\"<>|]", "_", last).strip(" .") or fallback
    if not os.path.splitext(name)[1]:
        name += extension
    stem, suffix = os.path.splitext(name)
    suffix = suffix[:16]
    stem_bytes = stem.encode()
    limit = NAME_BYTES - len(suffix.encode())
    stem = stem_bytes[:limit].decode(errors="ignore")                # cut on a character boundary
    if prefix_devices and _is_device_name(stem + suffix):
        stem = "_" + stem_bytes[:limit - 1].decode(errors="ignore")
    return stem + suffix


def _free_name(name: str, is_taken: Callable[[str], bool]) -> str:
    """The name, or the name with _2, _3 and so on before its extension when `is_taken` says that the name is taken."""
    stem, suffix = os.path.splitext(name)
    chosen, number = name, 2
    while is_taken(chosen):
        chosen, number = f"{stem}_{number}{suffix}", number + 1
    return chosen


def _payload(part: EmailMessage) -> bytes:
    """The bytes of an attachment as the sender attached them. A forwarded message holds a message and not bytes: its own text."""
    data = part.get_payload(decode=True)
    if data is None:
        data = b"".join(inner.as_bytes() for inner in part.iter_parts())
    return data


# --- the folder ---

@contextmanager
def _unpacking(cases_root: Path, files: list[Path]) -> Iterator[Path | None]:
    """The folder for the attachments of the e-mails among the files: one of the scan's own under <cases_root>/tmp/work (aid/case.py),
    made only when there is an e-mail and removed when the scan is done, never in the system's temporary folder; None without an
    e-mail, which unpack then never needs."""
    if not any(path.suffix.lower() == ".eml" for path in files):
        yield None
        return
    with work_copy_folder(cases_root / TEMPORARY / WORK, "aid_mailbox_") as folder:
        yield folder


def scan_folder(folder: Path, store: PoStore, cases_root: Path, settings: Settings, now: datetime,
                decider: Decider | None = None, own: Iterable[str | None] = (), *,
                scan_text: Callable[[Path], str] | None = None, gone: Callable[[Case], bool] | None = None) -> ScanResult:
    """Handle every file in the folder as the module docstring says, and return what came of it.

    Exports and PO PDFs go into `store`, cases are opened under `cases_root`, `settings` gives the PO number pattern and the export
    settings, and `now` is the time of the scan: the time in the id of each case and in each review item. `own` gives addresses of
    the aid's own side besides those of the settings (the signed-in account's, which the runner knows): an e-mail from one of them
    that names a question is the buyer's own message and no supplier's answer. A file whose name starts with a dot (".DS_Store")
    is neither read, skipped nor moved, and so is a folder. A case that `gone` names does not count as holding its document, so that
    the document of a case that cannot be read is taken again (aid/runner.py, _gone). Raises FileNotFoundError if the folder does not exist."""
    folder = Path(folder)
    files = sorted(
        (path for path in folder.iterdir() if path.is_file() and not path.name.startswith(".")),
        key=lambda path: path.name,
    )
    modified = {path: _modified(path) for path in files}
    scan = _Scan(folder, store, Path(cases_root), settings, now, decider, own, scan_text, gone)
    with _unpacking(Path(cases_root), files) as scratch, scan.closing:      # the attachments and the copies, until the scan is done
        documents = [document for number, path in enumerate(files) for document in scan.unpack(number, path, scratch)]
        # The exports first, by the time of their file (of its e-mail for an attachment), then the PO PDFs, then the rest; within
        # each the order of the files, which also breaks a tie of times.
        for document in sorted(documents, key=lambda d: (d.kind != EXPORT, d.kind != "po_pdf", modified[d.origin] if d.kind == EXPORT else 0,
                                                         d.place)):
            scan.handle(document)
    scan.file_away(files)
    return scan.finish()


def _modified(path: Path) -> int:
    """The modification time of a file of the folder in nanoseconds, by which the exports of a pass are filed; 0 for a file that
    cannot be looked at, which its own handling then reports."""
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return 0


def _arrived(path: Path) -> datetime | None:
    """When a file of the folder came to it, as the PO store asks (PoStore.add and from_export): the later of its modification
    time and the time it was made there (its creation time where the system gives one, else the time its entry last changed),
    so that a file that stays in the folder and is handled again at every pass counts as given once, and a file put there anew
    as given again. None for a file that cannot be looked at."""
    try:
        stat = path.stat()
    except OSError:
        return None
    return datetime.fromtimestamp(max(stat.st_mtime, getattr(stat, "st_birthtime", stat.st_ctime)))


def _copy_name(file: Path) -> str:
    """The name of the searchable copy of a document: the name of the file without its extension, cut where it must be so that the
    whole stays within NAME_BYTES bytes, and COPY_SUFFIX. It is never the name of the file itself, whose extension is not COPY_SUFFIX,
    so a case can hold both."""
    return file.stem.encode()[:NAME_BYTES - len(COPY_SUFFIX.encode())].decode(errors="ignore") + COPY_SUFFIX


Place = tuple[int, int]                          # (the number of the file in the folder's order, the number of the attachment in its e-mail)


@dataclass
class _Document:
    place: Place                                 # the attachment number is 0 for a file that is not an e-mail
    origin: Path                                 # the file in the folder: the document itself, or the e-mail that carried it
    label: str                                   # the name used in the list of skipped items
    path: Path                                   # where it is read from
    sha256: str
    email_text: str                              # "" for a file that is not an e-mail
    text: str                                    # its first page; "" for an export; with a copy, the first page of the copy
    kind: DocClass | Literal["export"] | None    # EXPORT: an export of the ERP; None: nobody could class it
    copy: Path | None = None                     # its searchable copy, when scan_reading is on and it has a page that is a picture
    scan: bool = False                           # its first page is a picture, so that its text, and its PO number, are what OCR read
    given: Given | None = None                   # who gave it its class; None when nobody did (kind None)
    from_scan: bool = False                      # its first page was transcribed from an image
    answers: str | None = None                   # the case whose question the e-mail it came in answers (linked_confirmations), else None


class _Scan:
    """One pass over the folder: the arguments of scan_folder, what has come of the files so far and which files must stay."""

    def __init__(self, folder: Path, store: PoStore, cases_root: Path, settings: Settings, now: datetime, decider: Decider | None,
                 own: Iterable[str | None], scan_text: Callable[[Path], str] | None, gone: Callable[[Case], bool] | None = None):
        self.folder, self.store, self.cases_root, self.settings, self.now, self.decider = folder, store, cases_root, settings, now, decider
        self.scan_text, self.gone = scan_text, gone
        if settings.scan_reading and not reads_scans(settings):      # no text recognition on this PC: a scan goes to the buyer, as with the setting off
            self.settings = settings = settings.model_copy(update={"scan_reading": False})
        self.own = (settings.buyer_email, settings.aid_email, settings.mailbox, *own)    # the addresses of the aid's own side
        self.outcome = ScanResult()
        self.skips: list[tuple[Place, str, str]] = []    # (place, name, reason)
        self.events: list[tuple[Place, str, str, str]] = []   # (place, name, outcome, detail)
        self.kept: set[Path] = set()                     # the files that stay in the folder
        self.replied: set[Place] = set()                 # the attachments of a reply that is read (linked_confirmations): left alone quietly
        self.opened: set[str] = set()                    # the sha256 of the confirmations that a case was opened for in this scan
        self.templates: list[LayoutTemplate] | None = None
        self.suffixes = PICTURE_DOCUMENTS if settings.scan_reading else DOCUMENT_SUFFIXES   # the types of file that are classified
        self.made: dict[str, Path] = {}                  # the searchable copy of each document made in this scan, by its sha256
        self.copies: Path | None = None                  # the folder of those copies, made at the first one (_copies_folder)
        self.closing = ExitStack()                       # removes that folder when the scan is done

    def unpack(self, number: int, path: Path, scratch: Path | None) -> list[_Document]:
        """The documents of a file: the file itself, or the attachments of an e-mail, each classed unless it is a duplicate; none for
        an e-mail filed as an answer to a message of the aid. A file that cannot be opened, and an attachment that cannot be classed,
        stay and are skipped as an error. An export of the ERP is told apart first, before the classes and the duplicate search;
        then a bare file named as a purchase order of the folder for orders (is_order_file) is a PO PDF by its name, and, with a PO
        layout in the settings, a PDF that fits it is classed by the fit, both before the cases are searched (see the module
        docstring). The attachments of an e-mail are written into `scratch` (see _unpacking). With scan_reading on, a document that has
        a page that is a picture is then made into its searchable copy (_searchable), which is classed and read for its PO numbers in
        the place of the document (see "Scans" in the module docstring). With body_as_confirmation on, an e-mail without an attachment
        whose body meets the rule of _body_pdf is its own document: the body written as a PDF in `scratch` (see "The body of an
        e-mail" in the module docstring)."""
        body: Path | None = None                                 # the PDF of the body of an e-mail without an attachment (_body_pdf)
        answers: str | None = None                               # the case a real reply answers, whose attachments are read (linked_confirmations)
        try:
            if path.suffix.lower() == ".eml":
                if (case_id := file_answer(self.cases_root, path, self.now, language=self.settings.language, own=self.own,
                                          follow_replaced=self.settings.linked_confirmations)) is not None:
                    self.outcome.replies.append((path.name, case_id))
                    outcome = answer_outcome(path, self.own)
                    if outcome == "answer":                      # a real reply: no bounce, no automatic or own message (is_real_reply)
                        self.outcome.answered.append(case_id)
                    self.events.append(((number, 0), path.name, outcome, case_id))
                    if outcome != "answer" or not self.settings.linked_confirmations:
                        return []
                    answers = case_id
                email_text, attachments = extract_eml(path, scratch)
                parts = [((number, n), f"{path.name}/{attachment.name}", attachment) for n, attachment in enumerate(attachments, 1)]
                if answers is not None:
                    self.replied |= {place for place, _, _ in parts}
                    if not parts:
                        return []                                # a reply without an attachment is filed as before and says no more
                if not parts:
                    body = self._body_pdf(path, scratch) if self.settings.body_as_confirmation else None
                    if body is None:
                        self.skip((number, 0), path.name, "no attachment")
                    else:
                        parts = [((number, 1), f"{path.name}/{body.name}", body)]
            else:
                email_text, parts = "", [((number, 0), path.name, path)]
        except Exception as error:
            self.fail((number, 0), path, path.name, error)
            return []
        layout, columns = self.settings.po_layout, self.settings.export_columns
        documents, waiting, shots = [], [], set()              # the small pictures that wait until the other parts are classed, and those read
        known = False                                            # a part that a case holds already

        def in_turn() -> Iterator[tuple[Place, str, Path]]:
            yield from parts
            if known or any(document.kind == "confirmation" for document in documents):
                for place, label, _ in waiting:
                    self.skip(place, label, SMALL_PICTURE)
                return
            for part in waiting:
                shots.add(part[0])
                yield part

        for place, label, file in in_turn():
            try:
                if file.suffix.lower() in EXPORT_SUFFIXES and columns and answers is None:
                    if is_export(file, columns):
                        documents.append(_Document(place, path, label, file, sha256_file(file), email_text, "", EXPORT))
                    else:
                        self.skip(place, label, NOT_AN_EXPORT)
                    continue
                if file.suffix.lower() not in self.suffixes:
                    self.skip(place, label, f"unsupported file type: {file.suffix.lower() or 'no extension'}")
                    continue
                small = _small_picture(file, [other for _, _, other in parts if other != file and other.suffix.lower() in self.suffixes]) if self.settings.scan_reading else None
                if small == "shot" and place not in shots:
                    waiting.append((place, label, file))
                    continue
                if small == "logo":
                    self.skip(place, label, SMALL_PICTURE)
                    continue
                digest = sha256_file(file)
                kind, fitted = None, False
                if file == body:
                    # The body of an e-mail written as a PDF is a confirmation by the rule that wrote it (_body_pdf), never classed
                    # again and never a purchase order.
                    kind, fitted = "confirmation", True
                elif file == path and is_order_file(path.name):
                    # A purchase order of the folder for orders, a bare file: a PO PDF whatever its page says, never classed again.
                    kind, fitted = "po_pdf", True
                elif layout is not None and file.suffix.lower() == ".pdf":
                    # With a layout the fit is tested first, on the page as the layout reader reads it: a PDF that fits is a PO PDF,
                    # also when a case holds its bytes, unless its header makes it a confirmation or its e-mail came from another
                    # sender than the PO e-mails do.
                    page = layout_first_page(file)
                    if fits(page, layout) and not titled_confirmation(page, layout):
                        kind, fitted = "po_pdf" if self._po_sender(path) else "confirmation", True
                # The one search of the cases for this file. It comes before the classing, which can cost a decision.
                if kind != "po_pdf" and self._held(digest):
                    known = True
                    self.skip(place, label, "duplicate")
                    continue
                # With scan_reading on, a document with a page that is a picture is read as its searchable copy, and so is classed and
                # placed by the text of the copy; a purchase order known by now (an order file, a layout that fits) is never read so.
                try:
                    copy, scanned = self._searchable(file, digest) if self.settings.scan_reading and kind != "po_pdf" else (None, False)
                except TooManyPicturePages:
                    self.skip(place, label, TOO_MANY_PAGES, review=True, sha256=digest)
                    continue
                text = _first_page_text(copy or file)
                given = "text" if fitted else None
                from_scan = False
                if not fitted:
                    kind, given = _classify(file, text, self.decider, email_text, partial(_first_page_picture, copy) if scanned else None)
                    given = "ocr" if given == "text" and scanned else given        # the words of a scan are what OCR read of it
                    if kind is None and not text.strip() and self.scan_text is not None:
                        transcribed = self.scan_text(file)
                        if _by_keywords(transcribed) == "confirmation":
                            kind, text, from_scan, given = "confirmation", transcribed, True, "text"
                if place in shots and kind != "confirmation" and len(text.split()) < SHOT_WORDS:
                    self.skip(place, label, SMALL_PICTURE)               # the logo it looked like
                    continue
                if answers is not None and kind == "po_pdf":
                    kind = "other"                                       # a purchase order in a reply is never filed (linked.py)
                documents.append(_Document(place, path, label, file, digest, email_text, text, kind, copy, scanned, given, from_scan, answers))
            except Exception as error:
                if place in self.replied:                    # an attachment of a reply that cannot be read: the reply is filed all the same
                    self.skip(place, label, "unsupported file type: unreadable")
                else:
                    self.fail(place, path, label, error)
        return documents

    def _held(self, digest: str) -> bool:
        """Whether a case holds the document with this sha256 (find_case_by_hash), but for a case that `gone` names."""
        if self.gone is None:
            return find_case_by_hash(self.cases_root, digest) is not None
        return any(not self.gone(case) for case in find_cases_by_hash(self.cases_root, digest))

    def _po_sender(self, path: Path) -> bool:
        """Whether a PDF that fits the PO layout may be a PO by the sender of this file of the folder: always when the settings name
        no senders, and for a file that is not an e-mail, which has no sender; for an e-mail when its From address is one of the
        senders."""
        senders = self.settings.po_senders
        if not senders or path.suffix.lower() != ".eml":
            return True
        sender = sender_of(path)
        return sender is not None and _sent_by(sender, senders)

    def _body_pdf(self, eml: Path, scratch: Path | None) -> Path | None:
        """The body of the e-mail `eml`, which has no attachment, written as a PDF with a text layer (_write_body_pdf) in a folder of the
        scan's own work folder, named <the e-mail's name without its extension>.body.pdf, when the body is a confirmation by this rule:
        the plain text of the body names exactly one PO number that the store holds, as a token of its own, with an item code of that
        PO standing in the same text (held_numbers), and its words are no other kind of document's (the keywords class it as a
        confirmation or as nothing: a body that says "factuur" or "pakbon", or that begins with the title of a purchase order, is
        none). None, and nothing written, for every other body: a body that names no held order or no item code of it, one that names two
        held orders each with an item code (nobody can say which it confirms), an empty body and an e-mail whose body cannot be read."""
        if scratch is None:
            return None
        try:
            body = body_of(eml)
        except (AttributeError, ValueError, LookupError, UnicodeError):
            return None
        if not body.strip() or len(held_numbers(body, body, self.store)) != 1 or _by_keywords(body) not in (None, "confirmation"):
            return None
        folder = scratch / hashlib.sha256(eml.read_bytes()).hexdigest()[:12]
        folder.mkdir(parents=True, exist_ok=True)
        pdf = folder / safe_name(f"{eml.stem}{BODY_SUFFIX}", f"message{BODY_SUFFIX}")
        _write_body_pdf(body, pdf)
        return pdf

    def handle(self, document: _Document) -> None:
        """File the export or the PO, open the case or skip the document, by its class; a try-out document while the settings take
        none is skipped whatever its class (see the module docstring)."""
        try:
            if document.answers is not None and document.kind != "confirmation":     # a reply opens a case for a confirmation only
                self.skip(document.place, document.label, document.kind or "other")
            elif document.answers is not None and not linked.names_the_order(
                    self.store, linked.answered_order(self.cases_root, document.answers), document.text, self.settings.po_number_pattern):
                self.skip(document.place, document.label, "other")      # a document of a reply that names neither the order nor an item code of it
            elif is_tryout_text(document.text) and not offers_tryouts(self.settings):
                self.skip(document.place, document.label, TRYOUT_OUTSIDE)
            elif document.kind == EXPORT:
                settings, filed, taken = self.settings, [], []
                looks = self.store.from_export(document.path, settings.export_columns, settings.export_decimal_comma,
                                               settings.export_fill_down, filed, taken, _arrived(document.origin))
                numbers = [look.po_number for look in looks]
                self.outcome.stored_exports.append((document.label, numbers, filed))
                if not numbers:                                      # the column titles and no order line: nothing filed
                    self.skip(document.place, document.label, NO_ORDER_LINES)
                elif set(numbers) <= set(taken):                     # every PO of the file has taken it before: filed before
                    self.event(document, "skipped", "duplicate")
                else:
                    self.event(document, EXPORT, f"{len(numbers)} {len(filed)}")
            elif document.kind == "po_pdf" and document.scan:
                # A purchase order is filed from a PDF with a text layer: what OCR read from a picture proves nothing, and a PO in the
                # store is what every confirmation is held against. The scan is left to the buyer, as one nobody could class.
                self.skip(document.place, document.label, "no text layer; class unknown", review=True, sha256=document.sha256)
            elif document.kind == "po_pdf":
                filed = []
                version = self.store.add(document.path, self.settings.po_layout, filed, _arrived(document.origin))
                self.outcome.stored_pos.append(version.po_number)
                if filed:
                    self.event(document, "po", f"{version.po_number} v{version.version}")
                else:                                                # the store held it already: filed before
                    self.event(document, "skipped", "duplicate")
            elif document.kind == "confirmation":
                self._confirmation(document)
            elif document.kind is None and (document.scan or not document.text.strip()):
                self.skip(document.place, document.label, "no text layer; class unknown", review=True, sha256=document.sha256)
            else:
                self.skip(document.place, document.label, document.kind or "other", given=document.given)
        except Exception as error:
            self.fail(document.place, document.origin, document.label, error)

    def _confirmation(self, document: _Document) -> None:
        if document.sha256 in self.opened:                                       # a copy of a file that this scan has opened a case for
            self.skip(document.place, document.label, "duplicate")
            return
        pattern = self.settings.po_number_pattern
        numbers = list(dict.fromkeys(find_po_numbers(document.email_text, pattern) + find_po_numbers(document.text, pattern)))
        found_by = None                                          # how the PO was found, when not as the pattern's one number
        if len(numbers) > 1:                                     # those the store holds with an item code of their PO on the page count
            page = _fold(document.text)
            numbers = [number for number in numbers if _coded(self.store, number, page)]
            if len(numbers) != 1:
                self.skip(document.place, document.label, "more than one PO number", review=True, sha256=document.sha256)
                return
            found_by = FOUND_AMONG_NUMBERS
        if numbers:
            po_number = numbers[0]
            if document.scan and found_by is None and not _coded(self.store, po_number, _fold(document.text)):
                # The one number of a scan is a reading, and a digit misread would place the scan on another order: it counts only with
                # an item code of that order on the page, as a number among several does.
                self.skip(document.place, document.label, SCAN_NUMBER, review=True, sha256=document.sha256)
                return
        else:
            po_number, found_by = po_without_number(document.copy or document.path,
                                                    "\n".join(part for part in (document.email_text, document.text) if part),
                                                    document.text, self.store, self._templates)
        if po_number is None and document.answers is not None:      # a confirmation in a reply that names no order: the order it answers
            po_number = linked.answered_order(self.cases_root, document.answers)
            found_by = linked.FOUND_ANSWERED if po_number is not None else None
        if document.scan and po_number is not None and found_by not in (FOUND_BY_LINES, linked.FOUND_ANSWERED) and not self._number_firm(po_number, document):
            self.skip(document.place, document.label, SCAN_NUMBER_UNFIRM, review=True, sha256=document.sha256)
            return
        if document.scan and po_number is not None and self._other_supplier(document.origin, po_number):
            self.skip(document.place, document.label, SCAN_SUPPLIER, review=True, sha256=document.sha256)
            return
        if document.from_scan and po_number is not None:
            found_by = FOUND_IN_SCAN             # the buyer verifies the PO read from the image before actions are applied
        files = [document.path] if document.copy is None else [document.copy, document.path]      # the copy first: every step reads it
        case_id = self._open_case(files, po_number, found_by, self._sender(document.origin), document.answers).case_id
        self.outcome.new_cases.append(case_id)
        self.opened.add(document.sha256)
        self.event(document, linked.opened_outcome(document.answers, "guess" if found_by is not None else "case"), case_id)

    def _number_firm(self, number: str, document: _Document) -> bool:
        """Whether the PO `number` may place the scan `document` (see the module docstring, "A scan ... is held to five rules"): a number
        typed in the e-mail's text always may; a number the copy gives must stand on lines that OCR read at OCR_CONFIDENCE or more, and no
        other order of the store with a number one digit away (near_numbers) may have an item code on the page too, since the digit that
        tells the two orders apart is the one that OCR misreads most easily. A copy whose record cannot be read is a ValueError."""
        if _stands_apart(_fold(document.email_text), _fold(number)):
            return True
        record = ocr_record(document.copy) if document.copy is not None else None
        if record is not None and any(line.page == 1 and line.confidence < OCR_CONFIDENCE and _stands_apart(_fold(line.text), _fold(number))
                                      for line in record.lines):
            return False
        page = _fold(document.text)
        return not any(_coded(self.store, other, page) for other in near_numbers(number, held_pos(self.store)))

    def _templates(self) -> list[LayoutTemplate]:
        """The layout templates of the quick read, read at their first use in the scan."""
        if self.templates is None:
            self.templates = load_templates()
        return self.templates

    def _open_case(self, files: list[Path], po_number: str | None, found_by: str | None, sender: str | None = None,
                   answers: str | None = None) -> Case:
        """open_case at the time of the scan, or at the first second after it that gives the case an id no case has (open_free), with
        `files` as its input files (the document; the searchable copy of a scan and then the document), how its PO was found when not
        as the pattern's one number, and the sender the case keeps (_sender)."""
        return open_free(self.cases_root, "confirmation", files, po_number, self.now, found_by, sender, answers)

    def _searchable(self, file: Path, digest: str) -> tuple[Path | None, bool]:
        """The searchable copy of the document `file` (aid/readers/ocr_text.py) and whether its first page is a picture; (None, False)
        for a document with no page that is a picture, which is never read with OCR. The copy is made in the folder of the copies of
        this scan, once for each document (a second file with the same bytes takes the first one's copy), and under a name of its own
        (_copy_name), its record beside it. An error of the reading, the OCR models missing from the package for one, is not caught:
        the document stays in the folder as an error and is tried again at the next pass. A document with more than MAX_PICTURE_PAGES picture
        pages is not read: TooManyPicturePages, which the collection of the documents turns into a review item (TOO_MANY_PAGES)."""
        pictures = picture_pages(file)
        if not pictures:
            return None, False
        if len(pictures) > MAX_PICTURE_PAGES:                # a page takes seconds: no document is read page by page without an end
            raise TooManyPicturePages(file.name, len(pictures))
        if digest not in self.made:
            copy = self._copies_folder() / digest[:16] / _copy_name(file)
            searchable_copy(file, copy)
            self.made[digest] = copy
        return self.made[digest], 1 in pictures

    def _copies_folder(self) -> Path:
        """The folder for the searchable copies of this scan: one of its own under <cases_root>/tmp/work (work_copy_folder of
        aid/case.py), made at the first copy and removed with what it holds when the scan is done, so that a case holds the only
        copy that stays."""
        if self.copies is None:
            self.copies = self.closing.enter_context(work_copy_folder(self.cases_root / TEMPORARY / WORK, "aid_copies_"))
        return self.copies

    def _other_supplier(self, origin: Path, po_number: str) -> bool:
        """Whether the order `po_number` as the store holds it is of another supplier than the one the address of the e-mail `origin`
        names (_senders_supplier). False when either is not known: a file that is no e-mail has no sender, and a PO may name no
        supplier."""
        supplier = self._senders_supplier(origin)
        if supplier is None:
            return False
        standing = self.store.as_it_stands(po_number)
        return standing is not None and standing.supplier is not None and standing.supplier != supplier

    def _senders_supplier(self, origin: Path) -> str | None:
        """The supplier of the settings that the e-mail `origin` came from: the one whose address in supplier_emails is the address of its
        From header or of its Reply-To header, the whole address and without regard to case, as P26's sender is kept. None for a file
        that is no e-mail, for an address that no supplier has or two suppliers have, and when the headers cannot be read: nothing is
        known then."""
        if origin.suffix.lower() != ".eml" or not self.settings.supplier_emails:
            return None
        try:
            addresses = {sender_of(origin), reply_address(origin)} - {None}
        except (AttributeError, ValueError, IndexError, LookupError):
            return None
        names = {name for name, address in self.settings.supplier_emails.items() if address.strip().lower() in addresses}
        return next(iter(names)) if len(names) == 1 else None

    def _sender(self, origin: Path) -> str | None:
        """The address a question about the confirmation may go to, which its case keeps (P26; see "The sender" in the module
        docstring): with sender_as_supplier_address, of an e-mail, the address a reply goes to (reply_address). None with the setting
        off, for a file that is no e-mail, and for an e-mail from the aid's own side (a forwarded one: its From address is one of
        self.own), from a sender of po_senders, or whose reply address is one of those, or no one address with nothing around it
        (is_own_address of aid/settings.py: no comma, colon or quote, which a quoted Reply-To may hold), or holds what case.json
        cannot hold (raw 8-bit bytes in the header, read as escape characters)."""
        if not self.settings.sender_as_supplier_address or origin.suffix.lower() != ".eml":
            return None
        try:
            sender = sender_of(origin)
        except (AttributeError, ValueError, IndexError, LookupError):
            return None
        address = reply_address(origin)
        own = {entry.strip().lower() for entry in self.own if entry and entry.strip()}
        senders = self.settings.po_senders
        if sender is None or address is None or not _writable(address) or not is_own_address(address) or {sender, address} & own:
            return None
        if senders and (_sent_by(sender, senders) or _sent_by(address, senders)):
            return None
        return address

    def event(self, document: _Document, outcome: str, detail: str) -> None:
        """Note what became of the document (see "Events" in the module docstring)."""
        self.events.append((document.place, document.label, outcome, detail))

    def skip(self, place: Place, label: str, reason: str, review: bool = False, sha256: str | None = None, given: Given | None = None) -> None:
        """Note that the item is left alone. A review item, with the sha256 of the document's bytes (see "Review items" in the module
        docstring), is written first, so that a failure to write it is an error and not a skip. `given` says who gave the class that
        is the reason of a document skipped by its class: the event's detail then has ":ocr" or ":decider" behind the class (see "Events"
        in the module docstring), and ":decider" only with scan_reading on: with it off the detail is the class alone, exactly as before P31
        (a run's analysis may count these details); the list of skipped items holds the reason alone."""
        quiet = place in self.replied and linked.quiet(reason)     # an attachment of a reply that is no confirmation: no line for the buyer
        if review and not quiet:
            write_review_item(self.cases_root, self.now, label, reason, sha256)
        if not quiet:
            self.skips.append((place, label, reason))
        self.events.append((place, label, "skipped", f"{reason}:{given}" if given == "ocr" or (given == "decider" and self.settings.scan_reading) else reason))

    def fail(self, place: Place, origin: Path, label: str, error: Exception, event: bool = True) -> None:
        """Note an exception: the file stays where it is, and the item is skipped as an error. Its event holds the detail that
        error_detail gives, never the text of the error; a file that was handled and could not be moved has none (`event` False), so
        that the event of what it became stays its event (see "Events" in the module docstring)."""
        self.kept.add(origin)
        self.skips.append((place, label, f"error: {' '.join(str(error).split()) or type(error).__name__}"))
        if event:
            self.events.append((place, label, "error", error_detail(error)))

    def file_away(self, files: list[Path]) -> None:
        """Move the files that stay no longer to processed/ (to_processed). One that cannot be moved stays, skipped as an error."""
        for number, path in enumerate(files):
            if path in self.kept:
                continue
            try:
                to_processed(path)
            except OSError as error:
                self.fail((number, 0), path, path.name, error, event=False)

    def finish(self) -> ScanResult:
        """The result. What was skipped is listed by file, an e-mail's attachments in their order in the e-mail, and so are the events;
        two skips of one place, a document skipped and the failure of the move of its file, keep the order in which they came."""
        self.outcome.skipped = [(label, reason) for _, label, reason in sorted(self.skips, key=lambda skip: skip[0])]
        self.outcome.events = [(label, outcome, detail) for _, label, outcome, detail in sorted(self.events, key=lambda event: event[0])]
        return self.outcome


def answer_outcome(eml: Path, own: Iterable[str | None] = ()) -> str:
    """The outcome of an e-mail filed as the answer to a question of the aid, as file_reply of aid/messaging sorts it (kind_of, with
    the addresses of the aid's own side): "bounce" for a bounce, "auto" for an automatic reply, "own" for a message of the aid's
    own side, and "answer" for a real reply."""
    kind = kind_of(eml, own)
    return "answer" if kind == "reply" else kind


def error_detail(error: Exception) -> str:
    """The detail of the event of an error (see "Events" in the module docstring), by the class of the error and never by its text:
    "export: <reason>" for an export that the store refused (ExportRefused), "version" for a PO PDF whose version number the store holds
    from another file (VersionHeld of aid/po_store.py), and "" for any other error."""
    if isinstance(error, ExportRefused):
        return f"export: {error.reason}"
    if isinstance(error, VersionHeld):
        return "version"
    return ""


def to_processed(path: Path) -> Path:
    """Move a file of the folder into its processed/, made when it is missing, under its own name or with _2, _3 and so on before
    the extension when processed/ holds that name already, and return where it went. An OSError is not caught."""
    processed = path.parent / PROCESSED_FOLDER
    processed.mkdir(exist_ok=True)
    target = processed / _free_name(path.name, lambda candidate: (processed / candidate).exists())
    path.rename(target)
    return target


def write_review_item(cases_root: Path, now: datetime, file: str, reason: str, sha256: str | None) -> None:
    """Add the line of a review item to <cases_root>/review_items.jsonl (see "Review items" in the module docstring): the time `now`, the
    `file` as the list of skipped items names it, the `reason` and the sha256 of the document's bytes (None while they cannot be read).
    The scan writes one for a document it leaves to the buyer, and the runner for a file that stays as an error (STUCK). An OSError is
    not caught."""
    _append_line(Path(cases_root) / REVIEW_ITEMS_FILE, {"time": now.isoformat(), "file": file, "reason": reason, "sha256": sha256})


def _append_line(path: Path, item: dict) -> None:
    """Add the item as the last JSON line of the file, creating the file and its folder on first use. When the file does not end
    with a newline (a crash cut its last line off), the item starts a line of its own."""
    _append_lines(path, [item])


def _append_lines(path: Path, items: list[dict]) -> None:
    """Add the items as the last JSON lines of the file, in one write, as _append_line adds one."""
    lines = b"".join(json.dumps(item, ensure_ascii=False).encode("utf-8") + b"\n" for item in items)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "ab+") as f:
        if f.seek(0, os.SEEK_END) > 0:
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":
                lines = b"\n" + lines
        f.write(lines)                           # the file is opened for appending, so this goes to its end
