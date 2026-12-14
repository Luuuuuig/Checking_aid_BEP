"""Settings of the checking aid: the thresholds, supplier lists, addresses and folders the buyer controls.

aid/settings.example.json shows every setting with its default. The real settings.json, with the
real addresses and the authorization limit, is kept outside the repository.

load_settings refuses a file that does not validate with a ValueError that names each field and its problem, never the value the
file holds, so that a mistyped authorization amount is not printed to a console or a service log; read_settings reads the same
way and raises SettingsInvalid, which also lists the fields, for the settings tab of the review page, which names them by their
labels. update_settings_file writes values into a settings file, as that tab does. It holds one lock of the process from reading
the file to the rename, so that two saves pressed at the same moment both land, and it can build its values from the settings the
file holds at that moment. It writes only the keys whose value differs from the file's: the text of such a value is replaced
where it stands, a key the file lacks is added at its end, and every other character of the file is kept, so that every other
key keeps its bytes, the order of the keys, the file's indentation, its line ends and a byte order mark stay, and a save that
changes nothing leaves the file and its modification time alone. On Linux and macOS the file keeps its permissions (on Windows
the new file takes the access its folder gives, so the settings file belongs in a folder that only the runner's user can read).
The file is validated first, values that do not validate are refused with SettingsInvalid, and the file is replaced through a
temporary file with a name of its own beside it and a rename, so that a runner that reads it meanwhile reads either the old file
or the new one; a write that fails removes the temporary file and leaves the file as it was.

The eight settings of the work mailbox (ms_tenant_id, ms_client_id, mailbox, mail_folder, mail_folder_name, order_folder,
order_folder_name, send_via) are optional: with them empty or null the aid works as before, from the watched folder. An empty text
counts as null. The tenant and the client are the IDs of the app registration in Microsoft Entra ID, which are identifiers and no
secrets: the client a GUID, the tenant a GUID or its domain name. send_via "microsoft" needs both. order_folder is a second folder of
the same mailbox, read for purchase orders only (typically Sent Items); it needs mail_folder and is another folder than it, and a file
that holds it otherwise is refused by its field (order_folder), never by the id it holds.

po_layout is the layout of the PO PDF that the ERP e-mails, as words read off its page (PoLayout of aid/readers/po_layout.py): with
it the aid reads every PO PDF with that layout, and takes a PDF that fits it for a PO. It is validated with the settings, and a
layout at fault is named by its field (po_layout.title_row), never by a word it holds. po_senders are the senders of the PO e-mails,
one address or one domain (the part after the at sign) to each entry; an entry that is neither is refused by its place
(po_senders.1), never by what it holds. Fill it whenever po_layout is set: without it a supplier's document that repeats the PO's
page is filed as a PO. With both empty or null the aid works as before, with the made-up layout.

article_columns and article_decimal_comma belong to the price list on the review page (aid/pricelist.py,
aid/review/pricelist_page.py): the columns and the number convention of the export of a supplier's articles from Exact, set in part 3
of the block "Koppeling met Exact" of the settings tab. With article_columns empty the tab "Prijslijst" offers nothing. The columns of
each supplier's price list, which that tab keeps when a list is carried out, are data and no setting: they are kept beside the stored
article prices, under <cases_root>/exact, so that a press of the tab never changes the settings file.

exact_base_url stays empty. No command builds a write route into Exact (aid/execution/exact_api.py says what that module is), so a
settings file in which the key is set is refused wherever a file is read or written here, with the one sentence WRITE_ROUTE_SET
(WriteRouteSet, a SettingsInvalid that names the field): the runner, the review page, the capture server and the launcher end with
it at their start, and a part that is running keeps the settings in use. The model keeps the three keys of a route
(exact_base_url, exact_endpoints, exact_fields), so that an older file with the key null or empty still loads and the tests of the
writer can build settings with them in code.

test_mode says that the aid works with the test account of Exact, for the owner's test before the hand-over (false by default). While
it is true, whatever the authorization limit, the tab "In Exact invoeren" of the review page says that its changes go into the test
Exact only, and only the switch on the settings tab ends it: setting a limit does not. While it is true and no authorization limit is
set, the settings tab offers a try-out confirmation made from a purchase order the aid knows (aid/tryout.py), and only then does the
scan of the watched folder take a try-out (aid/tryout_mark.py). The switch on the settings tab writes it; the first start of the folder
version writes it true, and the hand-over switches it off on the settings tab as a step of its own. While it is true the aid sends mail
only to the owner's own addresses (own_addresses, and the account of the work mailbox; OwnOnly of aid/messaging); switching it off
lifts that.

reader is "llm" (Microsoft 365 Copilot), "parser" (the template parser, without AI), or one of the two exploration services for
made-up documents only (the files of the package, and in the aid also those of the unseen cases, for the evaluation run: the guard
of aid/readers/exploration.py): "azure_openai" (Azure OpenAI) or "foundry" (Anthropic's models in Microsoft Foundry), which
the settings tab writes only once the service answered its test message (settings_client of aid/readers/exploration.py). Their
addresses and deployments are the five settings azure_openai_endpoint, azure_openai_deployment, foundry_resource, foundry_base_url
and foundry_deployment, which are no secrets; an empty text counts as null. Their keys are no settings and never stand in this file:
the settings tab keeps them in the secrets store of this PC (aid/connections/secrets.py), and a file that holds a key is refused
by its name, as any key the settings do not know.

template_first chooses the reader per document (false by default). It has an effect only with an AI reader ("llm", "azure_openai",
"foundry"): a confirmation PDF with a text layer that a layout template fits is then read by that template, without the AI service,
and the service reads only when no template fits or the template's reading is not whole ("Known layouts first" in aid/pipeline.py).
With reader "parser" it changes nothing. While it is false it is left out of a dump of the settings, so that the audit record of a
case is what it was before the setting existed. The settings tab writes it with its tick box under the choice of the reader.

templates_after_service_failure (package P31, design of 7 December 2026, row 2.3 of its table) is off by default, and is left out of a
dump of the settings while it is, as template_first and the settings of P26 are, so that the audit record and the freeze record of a
case are what they were before the setting existed. The settings tab does not write it: the installation sets it in the file. On, a
confirmation PDF with a text layer whose reading failed because the AI service could not read the document (the case that the review
page calls "Copilot kon het document niet lezen": the runner gave it up after the failures of the service, or the guard of an
exploration reader refused it) is offered to the layout templates before the case fails, as template_first offers a document before
the service reads it. A template that fits and reads it whole is the reading of the case, which is then compared and routed as any
case; when no template fits, or its reading is not whole, the case fails as it did ("Templates after a failure of the service" in
aid/pipeline.py). A failure that is none of the service's, a scan, a PDF with a page that is a picture, a cart page and a file that
is no PDF go as they went.

The rules of package P26 (design of 4 December 2026) are off by default, and each is left out of a dump of the settings while it
is, so that the audit record and the freeze record of a case are what they were before the settings existed:
- always_take_delivery_date: a later delivery date is taken over, also beyond the supplier's lead time plus
  lead_time_tolerance_days and for a supplier without a known lead time (R02 of aid/routing.py); a missing date and a split line
  still go to the buyer (R03).
- incoterm_not_needed_suppliers: for a supplier listed, a confirmation without an Incoterm is no question (R08 settles it
  without a write); an Incoterm that differs from the PO's is still asked.
- price_taken_over_suppliers: for a supplier listed (a service supplier), a price difference above the threshold is taken over
  as one within it (R04), on the PO line only: the article's price is never changed for such a supplier, also within the
  threshold; a missing price and a split line still go to the buyer (R05).
- sender_as_supplier_address: the scan keeps the address of the sender of the e-mail a confirmation came in with its case (the
  Reply-To address, else the From address; reply_address of aid/sources/mailbox.py), and a question to a supplier without an
  address in supplier_emails goes to it (supplier_address of aid/pipeline.py). The supplier's address in supplier_emails comes
  first. No sender is kept of an e-mail from the aid's own side (a forwarded one) or from a sender of po_senders.
The suppliers of the two lists are named as the PO names them, and compared exactly, as those of review_suppliers are. The settings
tab writes all four.

The two settings of package P31 (design of 7 December 2026) are off by default as well, and each is left out of a dump of the settings
while it is, so that the audit record and the freeze record of a case are what they were before the settings existed:
- scan_reading: a page that is a picture (a scan inside a PDF, or a PNG or JPEG file) is read with text recognition on the PC. The
  intake makes a searchable copy of such a document, places it and reads it as it does a confirmation with text, and the reader
  proves each value on a line of that copy; a value it cannot prove goes to the buyer, and so does the whole case of a scan whose page is
  cut off at its bottom edge (rule C01 of aid/pipeline.py), of a scan with a page that is read badly (C02), of a scan whose lines do not
  add up to the total it prints (C03) and of a photo that text recognition cannot turn upright (C04). Off: a scan is a review item, as
  before.
- pack_size_conversion: a confirmation line stated in packs ("1 BOX = 25 PCS") is converted to the unit of its purchase order line
  before the comparison, when the document prints the pack size and the conversion is exact; a pack size that is missing or in doubt
  leaves the line with the buyer. Off: a line in packs goes to the buyer for its unit, as before.
The settings tab does not show them: the settings file sets them (the manual, section 3.2).
combined_lines (package P31, Task 13 of its plan, Yijie's decision of 7 December 2026) is off by default, and is left out of a dump of the
settings while it is, as the two settings above are. On, a confirmation line that states the sum of the quantities of two or more lines
of the purchase order for one article ("verdicht": the supplier confirms order lines 1 and 2 on one line) is split before the lines are
matched, into one part for each of those order lines, when the article, the unit and the price per price basis of those order lines are
the same and nothing else on the document carries the article (aid/combined_lines.py; "Two order lines confirmed as one line" in
aid/pipeline.py). Each part is then paired with its own order line and compared with it, so that the line counts as matched when all of
it agrees, and a difference, such as a date that is too late for one of the lines only, is a difference on that order line alone. Off:
such a line is an uncertain pair, "match uncertain", and its case goes to the buyer, as before. The settings tab does not show it: the
settings file sets it (the manual, section 3.2).
body_as_confirmation (package P31, Task 12a, row 1.6 of the table of the design) is off by default too, and is left out of a dump while
it is, for the same reason. On, an e-mail without an attachment is no longer skipped at once as "no attachment": when the plain text of
its body names an order the PO store holds, as a token of its own, and an item code of that order stands in the same text, the aid
writes the body as a PDF with a text layer, in its work folder, and opens a case for it as it does for a confirmation that came as an
attachment (aid/sources/mailbox.py, "The body of an e-mail"). A body that names no held order, or no item code of it, or names two
held orders with item codes, or that its words class as another kind of document, is skipped as "no attachment", as before. The
settings tab does not show it: the settings file sets it.
proven_by_amounts (package P31, Task 14 of its plan, the reviewer's sweep of 7 December 2026) is off by default, and is left out of a dump of the
settings while it is, as the settings above are. On, the aid checks two sums between the matching of the lines and their comparison
(aid/proven_amounts.py; "A price proven by its line total, and a transport charge" in aid/pipeline.py): a confirmation line that prints a line
total and no unit price, which the comparison leaves as "total only", gets the price of its order line when its quantity times that price,
per the order's price basis, is the printed total to the cent and the total stands on the line's own row of the document; and a transport
charge that the matching paired with the order's free-text line for transport and that states no quantity and no unit gets that order line's
quantity and unit when the order line's quantity is 1, so that its price is compared as any price. The aid never takes a price from a total
that is not exactly that sum, and never one that differs from the order's. Off: a line with a total only, and such a charge, go to the buyer, as
before. The settings tab does not show it: the settings file sets it (the manual, section 3.2).
stuck_files_to_review (package P31, Task 12a, row 1.7 of the table of the design, made a setting after the second reading of the package) is
off by default, and is left out of a dump of the settings while it is, as the settings above are. On, a file that stays in the watched
folder as an error for three passes in a row becomes a review item of the tab "Beoordelen" as well, once (aid/runner.py, _leave_stuck),
and the runner's record of the file then holds the keys "passes" and "reviewed". Off: the runner writes no such item and its records
hold no such keys, as before the package; the file is set aside after STAY_DAYS days all the same. The settings tab does not show it:
the settings file sets it (the manual, section 3.2).
follow_up_messages (package P31, design of 7 December 2026, rows 4.39 to 4.41 of its table) is off by default, and is left out of a
dump of the settings while it is, as the settings of P26 are, so that the audit record and the freeze record of a case are what they
were before the setting existed. The settings tab does not write it: the installation sets it in the file. On, the runner follows its
messages up (follow_up of aid/pipeline.py, which each pass of the runner calls after it has run its new cases):
- a question or a request that could not be sent (the mailer raised, or nothing can send it: no mailbox connected, the mail server's
  password not set) does not come to the buyer at once. The case waits, and at each of the next passes of the runner the message is
  sent again, three times at most; only when all three fail does the case come to the buyer with "message not sent". Each attempt
  stands in the case's audit record, under "follow_ups". A message that the guard of the test mode refuses, one about a try-out
  document and a question without an address are not tried again, and come to the buyer at once, as they did;
- a question that bounced is sent once more, to the address the case keeps as the sender of the e-mail its confirmation came in
  (Case.sender, kept with sender_as_supplier_address on), when that address is another than the one that bounced. Only when that
  question bounces too, or the case keeps no such address, does the case come to the buyer with "message bounced";
- one reminder goes to the supplier, to the address of the question, when half the wait of ask_wait_working_days has passed without
  an answer. The case still comes to the buyer at the end of the wait, with "no answer in <n> working days", as it does without
  the setting.
Every check that keeps a message from a supplier is as it was, for these messages too: no message goes around the guard of the
test mode, none goes about a try-out document, and a supplier on messages_off_suppliers gets no reminder and no question sent once more.

reread_missing_lines (package P31, design of 7 December 2026, row 4.2 of its table) is off by default, and is left out of a dump of the
settings while it is, as the settings of P26 are, so that the audit record and the freeze record of a case are what they were before
the setting existed. The settings tab does not write it: the installation sets it in the file. A reading by an AI service that left out
lines whose item codes stand on the document is read once more as a whole, as it always was. On, a reading that still leaves lines out
after that is followed by one request to the service for those lines only, with their item codes named in it. What it gives is added
to the reading, and each value of those lines is worked out and proven as any value is (for a scan, on the lines of its searchable
copy), so that the case goes on as one whose reading was whole. An answer that still leaves one of those codes out, or that holds a
line that carries none of the codes asked for, changes nothing, and the case goes to the buyer by rule I01, as it does without the
setting ("An incomplete reading" in aid/pipeline.py). The runner asks (llm_lines_reader of aid/runner.py); a run with no AI reader (the
parser) asks nothing, whatever the setting says. Off: the reading used stays as it was, and the case goes to the buyer, as before.

own_addresses are the owner's own e-mail addresses for the test mode, one address to each entry, with no name around it, no second
address, no comma and no colon (a mail program reads "x:y@example.org" as a group that holds y@example.org, and the SMTP mailer would
send to that address); an entry that is no such address is refused by its place (own_addresses.1), never by what it holds, as the
entries of po_senders are. While test_mode is true a message of the aid goes out, or is written as a file, only when every entry of its
To and of its Cc is one of them, or is the address of the Microsoft work account that a mailer of the work mailbox sends with at that
moment (OwnOnly of aid/messaging). Outside the test mode the setting does nothing. The settings tab writes it while the test mode is on.
No rule reads it, and it is no address of the aid's own side when a reply is filed: an own address may play the supplier in a test.
"""
import codecs
import json
import os
import re
import stat
import tempfile
import threading
from collections.abc import Callable, Mapping
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError, ValidationInfo, field_validator

from aid.patient_replace import patient_replace
from aid.readers.po_layout import PoLayout

_GUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_DOMAIN = re.compile(r"(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}")
_ADDRESS = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s.]+")
_SENDER = re.compile(r"[^@\s,;<>()\[\]\"']+@" + _DOMAIN.pattern)       # the address of a sender: no list, no name, nothing around it
# An own address of the test mode: as a sender's, and without a colon, by which a mail program reads "x:y@example.org" as the group
# "x:" that holds y@example.org, an address the guard of the test mode would never have compared.
_OWN = re.compile(r"[^@\s,;:<>()\[\]\"']+@" + _DOMAIN.pattern)
_WRITING = threading.Lock()                      # one save of a settings file at a time in this process (update_settings_file)
_BLANK = " \t\n\r"                               # the white space of JSON
WRITE_ROUTE_SET = ('exact_base_url is set, but this version of the aid writes nothing in Exact: every change is prepared for the tab '
                   '"In Exact invoeren". Remove exact_base_url from the settings file.')


def _sender(entry: str) -> str:
    """An entry of po_senders without its outer spaces: an e-mail address, or a domain with or without the at sign before it."""
    entry = entry.strip()
    if not (_SENDER.fullmatch(entry) or _DOMAIN.fullmatch(entry.removeprefix("@"))):
        raise ValueError("must be one e-mail address or one domain (the part after the at sign, with or without the at sign): no name "
                         "around it, no second address, no comma")
    return entry


def _own_address(entry: str) -> str:
    """An entry of own_addresses without its outer spaces: one e-mail address with nothing around it and no colon."""
    entry = entry.strip()
    if not _OWN.fullmatch(entry):
        raise ValueError("must be one e-mail address: no name around it, no second address, no comma, no colon")
    return entry


class Settings(BaseModel):
    # A misspelled key must fail instead of being ignored: an ignored authorization limit or
    # threshold would silently change what the aid does on its own.
    model_config = ConfigDict(extra="forbid")

    language: Literal["nl", "en"] = "nl"
    price_pct: Decimal = Decimal("2.0")          # percent of the PO unit price
    price_abs: Decimal = Decimal("25.00")        # euro per line
    lead_time_tolerance_days: int = 7
    # P26: a later delivery date of any supplier is taken over, also beyond the lead time plus the tolerance and without a known
    # lead time (rule R02 of aid/routing.py). Left out of a dump while false.
    always_take_delivery_date: bool = Field(default=False, exclude_if=lambda value: not value)
    ask_wait_working_days: int = 3
    first_cases_review: int = 5
    # Reserved: no module reads it yet. The cart pre-check runs through the batch (python3 -m aid.batch, kind "cart"), which files
    # the ERP exports that give a cart its PO side, or through the capture server (aid/capture_server.py); listing a supplier here
    # has no effect.
    precheck_suppliers: list[str] = []
    review_suppliers: list[str] = []
    messages_off_suppliers: list[str] = []
    # P26, per supplier as the PO names it: a missing Incoterm is no question (R08), and a price difference above the threshold is
    # taken over (R04). Each left out of a dump while empty.
    incoterm_not_needed_suppliers: list[str] = Field(default_factory=list, exclude_if=lambda value: not value)
    price_taken_over_suppliers: list[str] = Field(default_factory=list, exclude_if=lambda value: not value)
    digest: Literal["daily", "per_case"] = "daily"
    digest_time: str = "16:30"
    authorization_limit: Decimal | None = None
    buyer_email: str
    buyer_name: str = ""                         # signs the messages under "Inkoop"; empty: "Inkoop" alone
    aid_email: str
    approver_email: str
    supplier_emails: dict[str, str] = {}         # supplier, as the PO names it -> the address the aid's questions go to
    # P26: a question to a supplier without an address goes to the sender of the e-mail its confirmation came in (see the docstring).
    # Left out of a dump while false.
    sender_as_supplier_address: bool = Field(default=False, exclude_if=lambda value: not value)
    # P31: the runner follows its messages up (see the docstring): a message that could not be sent is sent again at the next passes,
    # a bounced question once more to the sender the case kept, and one reminder goes at half the wait. Left out of a dump while false.
    follow_up_messages: bool = Field(default=False, exclude_if=lambda value: not value)
    po_number_pattern: str = r"(?i:PO|Inkooporder|Bestelling|Bestellung|Order)[\s:#-]*(\d{6,8})"
    cases_root: Path
    po_store_root: Path
    watched_folder: Path
    supplier_lead_times: dict[str, int] = {}     # supplier -> days, from the ERP export (question G7 of the solution requirements); unknown supplier -> None
    # chosen by the AI-necessity check; "azure_openai" and "foundry" read made-up documents only (see the docstring)
    reader: Literal["llm", "parser", "azure_openai", "foundry"] = "llm"
    # With an AI reader, a confirmation PDF that a layout template fits is read by the template first (see the docstring). Left out
    # of a dump of the settings while false.
    template_first: bool = Field(default=False, exclude_if=lambda value: not value)
    # P31: a confirmation PDF whose reading failed because the AI service could not read it is offered to the layout templates before
    # its case fails (see the docstring). Left out of a dump of the settings while false.
    templates_after_service_failure: bool = Field(default=False, exclude_if=lambda value: not value)
    # P31: a page that is a picture is read with text recognition on the PC, and a confirmation line stated in packs is converted to the
    # unit of its purchase order line (see the docstring). Each left out of a dump while false.
    scan_reading: bool = Field(default=False, exclude_if=lambda value: not value)
    pack_size_conversion: bool = Field(default=False, exclude_if=lambda value: not value)
    # P31, Task 13: a confirmation line that states the sum of the quantities of several lines of the purchase order for one article is
    # split into one part for each of those order lines before the lines are matched (see the docstring). Left out of a dump while false.
    combined_lines: bool = Field(default=False, exclude_if=lambda value: not value)
    # P31: a reading that still leaves out lines whose item codes stand on the document after its second reading is followed by one request
    # for those lines only, and what it gives is added to the reading (see the docstring). Left out of a dump while false.
    reread_missing_lines: bool = Field(default=False, exclude_if=lambda value: not value)
    # P31, Task 12a: an e-mail without an attachment whose body names a held order and an item code of it is read as the confirmation
    # (see the docstring). Left out of a dump while false.
    body_as_confirmation: bool = Field(default=False, exclude_if=lambda value: not value)
    # P31, Task 14: a line that prints a line total and no unit price gets the price of its order line when the total is exactly its
    # quantity times that price, and a transport charge that states no quantity and no unit gets the quantity and the unit of its order
    # line of one, before the lines are compared (see the docstring). Left out of a dump while false.
    proven_by_amounts: bool = Field(default=False, exclude_if=lambda value: not value)
    # P31, Task 12a, row 1.7: a file that stays as an error for three passes in a row becomes a review item (see the docstring). Left out
    # of a dump while false.
    stuck_files_to_review: bool = Field(default=False, exclude_if=lambda value: not value)
    model: str = "claude-opus-5-5"
    effort: Literal["low", "medium", "high"] = "medium"
    # The two exploration services that the settings tab offers as readers (aid/readers/exploration.py): addresses and deployments,
    # which are no secrets. Their keys are no settings: the settings tab keeps them in the secrets store of this PC.
    azure_openai_endpoint: str | None = None     # the endpoint of the Azure OpenAI resource, https://<resource>.openai.azure.com
    azure_openai_deployment: str | None = None   # the name of its deployment
    foundry_resource: str | None = None          # the name of the Foundry resource; or, never with it, its full address below
    foundry_base_url: str | None = None          # https://<resource>.services.ai.azure.com/anthropic
    foundry_deployment: str | None = None        # the name of the deployment of Anthropic's model in Foundry
    exact_base_url: str | None = None
    exact_endpoints: dict[str, str] = {}
    exact_fields: dict[str, str] = {}            # operation kind -> Exact field name, for the kinds whose field differs from the writer's default
    smtp_host: str | None = None                 # the aid's mailbox server; None files the messages instead of sending them
    smtp_port: int = 587
    smtp_user: str | None = None                 # the login of the aid's mailbox; its password is AID_MAIL_PASSWORD in the environment
    # The work mailbox through a Microsoft sign-in (aid/connections/, aid/sources/microsoft_mail.py, aid/messaging/microsoft_mailer.py).
    ms_tenant_id: str | None = None              # the Directory (tenant) ID of the app registration: a GUID, or the tenant's domain name
    ms_client_id: str | None = None              # the Application (client) ID of the app registration: a GUID
    mailbox: str | None = None                   # the address of the mailbox read and sent from; None: the signed-in account's own
    mail_folder: str | None = None               # the id of its folder that the runner reads, as Graph gives it; None: no mailbox is read
    mail_folder_name: str | None = None          # the folder's display name, shown on the settings tab
    # A second folder of the same mailbox, read for purchase orders only (sync_orders of aid/sources/microsoft_mail.py): typically
    # Sent Items, when the ERP sends the purchase orders through the buyer's own Outlook. None: no second folder is read.
    order_folder: str | None = None              # its id, as Graph gives it: another folder than mail_folder, and only with it
    order_folder_name: str | None = None         # its display name, shown on the settings tab
    # auto: microsoft when signed in and mail_folder is set, else smtp when the SMTP settings and the password are there, else file
    send_via: Literal["auto", "file", "smtp", "microsoft"] = "auto"
    # The export of PO lines that gives a cart pre-check its PO side (aid/readers/po_export.py): the aid's field name -> the column
    # title of the file. It must name po_number and item_code and may name line_id, description, quantity, unit, unit_price,
    # price_basis, discount_pct, net_price, delivery_date and supplier, the last only for a column that holds the supplier as the
    # supplier lists above name it. Empty: each column is named after its field.
    export_columns: dict[str, str] = {}
    export_decimal_comma: bool = False           # numbers the export writes as text use the decimal comma: 1.234,50
    export_fill_down: bool = False               # the export prints the PO number once for each PO, on its first line or above it
    # The export of a supplier's articles with their purchase prices, which the price list on the review page is compared with
    # (aid/pricelist.py): the aid's field name -> the column title of the file. It names item_code and price, and supplier only for an
    # export that names the supplier of each row. Empty: the tab "Prijslijst" offers nothing yet.
    article_columns: dict[str, str] = {}
    article_decimal_comma: bool = False          # numbers that export writes as text use the decimal comma: 1.234,50
    # The PO PDF that the ERP e-mails (aid/readers/po_pdf.py, aid/sources/mailbox.py). None: only the made-up layout is read.
    po_layout: PoLayout | None = None            # the layout of that PDF; with it a PDF that fits is a PO PDF, read with the layout alone
    # Who sends those e-mails: addresses, or domains as the part after the at sign. Not empty: a PDF that fits the layout and came
    # in an e-mail from anyone else is a confirmation. Empty: any sender.
    po_senders: list[Annotated[str, AfterValidator(_sender)]] = []
    review_url: str = "http://localhost:7860"
    # The token the browser extension sends to the capture server (aid/capture_server.py) in the header X-Aid-Token. It is
    # company-specific: set it in the real settings.json only, never in a repository. None (or empty) keeps the server from starting.
    capture_token: str | None = None
    # The owner's own e-mail addresses, for the test mode: while test_mode is true a message of the aid goes out, or is written as a
    # file, only when each entry of its To and its Cc is one of them, or is the address of the Microsoft work account that a mailer of
    # the work mailbox sends with at that moment (OwnOnly of aid/messaging). Outside the test mode it does nothing. The settings tab
    # writes it while the test mode is on.
    own_addresses: list[Annotated[str, AfterValidator(_own_address)]] = []
    # The test mode: the aid works with the test account of Exact. While it is on, whatever the authorization limit, the tab "In Exact
    # invoeren" says to enter the changes in the test Exact only, and only the switch on the settings tab ends it. While it is on and no
    # authorization limit is set, the review page offers a try-out confirmation made from a stored PO (aid/tryout.py) and the watched
    # folder takes one (aid/tryout_mark.py). While it is on, mail goes to the own addresses only (own_addresses above). Off in the
    # example; the first settings file of the folder version turns it on, and the hand-over switches it off.
    test_mode: bool = False

    @field_validator("ms_tenant_id", "ms_client_id", "mailbox", "mail_folder", "mail_folder_name", "order_folder", "order_folder_name",
                     "azure_openai_endpoint", "azure_openai_deployment", "foundry_resource", "foundry_base_url", "foundry_deployment",
                     mode="before")
    @classmethod
    def _empty_is_null(cls, value):
        return value.strip() or None if isinstance(value, str) else value

    @field_validator("ms_tenant_id")
    @classmethod
    def _tenant(cls, value: str | None) -> str | None:
        if value is not None and not is_tenant_id(value):
            raise ValueError("must be the Directory (tenant) ID, a GUID, or the tenant's domain name")
        return value

    @field_validator("ms_client_id")
    @classmethod
    def _client(cls, value: str | None) -> str | None:
        if value is not None and not is_client_id(value):
            raise ValueError("must be the Application (client) ID, a GUID")
        return value

    @field_validator("mailbox")
    @classmethod
    def _mailbox(cls, value: str | None) -> str | None:
        if value is not None and not _ADDRESS.fullmatch(value):
            raise ValueError("must be an e-mail address")
        return value

    @field_validator("order_folder")
    @classmethod
    def _second_folder(cls, value: str | None, info: ValidationInfo) -> str | None:
        """The folder for purchase orders is a second folder of the mailbox the aid reads: it needs mail_folder, which stands before it
        in the model, and is another folder than it. The error names the field and never an id."""
        if value is None:
            return value
        if not info.data.get("mail_folder"):
            raise ValueError("needs mail_folder: the folder for orders is a second folder of the mailbox")
        if value == info.data["mail_folder"]:
            raise ValueError("must be another folder than mail_folder")
        return value

    @field_validator("send_via")
    @classmethod
    def _microsoft_needs_the_ids(cls, value: str, info: ValidationInfo) -> str:
        if value == "microsoft" and not (info.data.get("ms_tenant_id") and info.data.get("ms_client_id")):
            raise ValueError("'microsoft' needs ms_tenant_id and ms_client_id")
        return value


class SettingsInvalid(ValueError):
    """Settings that do not validate: the text names each field and its problem, and `fields` lists the fields; never a value."""

    def __init__(self, text: str, fields: list[str]):
        super().__init__(text)
        self.fields = fields


class WriteRouteSet(SettingsInvalid):
    """A settings file in which exact_base_url is set: refused with the one sentence WRITE_ROUTE_SET, since no command builds a
    write route into Exact (see the module docstring)."""

    def __init__(self):
        super().__init__(WRITE_ROUTE_SET, ["exact_base_url"])


def is_tenant_id(text: str) -> bool:
    """Whether the text is a tenant as ms_tenant_id takes one: a GUID, or a domain name such as contoso.onmicrosoft.com."""
    return bool(_GUID.fullmatch(text) or _DOMAIN.fullmatch(text))


def is_address(text: str) -> bool:
    """Whether the text is an e-mail address by the rule the settings check one with (mailbox): one @, no spaces, a dot after it."""
    return bool(_ADDRESS.fullmatch(text))


def is_own_address(text: str) -> bool:
    """Whether the text is an address as own_addresses takes one: one e-mail address with nothing around it (no name, no second
    address, no comma) and no colon."""
    return bool(_OWN.fullmatch(text))


def is_client_id(text: str) -> bool:
    """Whether the text is a client as ms_client_id takes one: a GUID."""
    return bool(_GUID.fullmatch(text))


def load_settings(path: Path) -> Settings:
    """Read a settings file. Relative paths in it resolve against the folder that holds the file. A file that does not validate
    raises ValueError naming each field and its problem, without the values (pydantic's error, which quotes them, is left out);
    a file in which exact_base_url is set raises WriteRouteSet, a ValueError too, whose text is the one sentence."""
    try:
        return read_settings(path)
    except WriteRouteSet:
        raise
    except SettingsInvalid as error:
        raise ValueError(str(error)) from None


def read_settings(path: Path) -> Settings:
    """Read a settings file as load_settings does, for a caller that names the fields at fault itself: content that does not
    validate raises SettingsInvalid, with the text of load_settings' error and the fields in `fields` ("the file" for content that
    is no JSON object). A file that cannot be opened raises OSError, and one that is no JSON another ValueError."""
    path = Path(path).resolve()
    return _validated(json.loads(path.read_bytes().decode("utf-8-sig")), path)        # also reads a file saved with a BOM


def update_settings_file(path: Path, values: Mapping[str, object] | Callable[[Settings], Mapping[str, object]]) -> Settings:
    """Write values into the settings file at path and return the settings it then holds. `values` is a mapping, or a function
    that is given the settings the file holds and returns the mapping: the function is called inside the lock that this function
    holds from reading the file to the rename, so that values built from the file (a list with one name more) never lose what
    another save wrote a moment before; a file that does not validate as it is raises SettingsInvalid before the function is called.

    Only the keys whose value differs from the file's are written (compared as JSON, so 7 differs from "7" and from 7.0): the text
    of such a value is replaced where it stands, a list or an object in the file's indentation, and a key the file lacks is added
    at its end, in the order of the mapping. Every other character of the file is kept: every other key keeps its bytes (also a
    number written as 5000.00 or a letter written as an escape), and so do the order of the keys, the indentation (a file on one
    line stays on one line), the line ends and a byte order mark. When no value differs, nothing is written and the file keeps its
    modification time. The new content is validated as load_settings reads it before it is written to a temporary file with a
    name of its own beside the file (.<name>.<random>.tmp), which is then renamed over it. On Linux and macOS the file keeps its
    permissions: the temporary file is made for its owner only and given the file's mode before the rename, so that a file only
    its owner may read is never readable by others there. On Windows a mode sets no more than the read-only flag, and the new
    file takes the access its folder gives (see the module docstring). Content that does not validate raises SettingsInvalid as
    load_settings does, naming the fields and never the values, and the file is left as it was. When the system refuses the rename
    with PermissionError (on Windows another program, such as a virus scanner, may hold the file for a moment just after it was
    written), the rename is tried again for about 2 seconds (aid/patient_replace.py). A write that fails leaves the file as it was
    too: its temporary file is removed and the error is raised, after a refused rename the last refusal."""
    path = Path(path).resolve()
    with _WRITING:
        content = path.read_bytes()
        raw = content.decode("utf-8-sig")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise SettingsInvalid(f"settings file {path.name} is not valid: it holds no JSON object", [])
        if callable(values):
            values = values(_validated(data, path))
        changed = {key: value for key, value in values.items() if key not in data or _json(data[key]) != _json(value)}
        data.update(changed)
        settings = _validated(data, path)
        if not changed:
            return settings
        text = _spliced(raw, changed)
        if _json(json.loads(text)) != _json(data):               # never: the file would not hold what was validated
            raise ValueError(f"settings file {path.name}: the changed text does not hold the changed values")
        mark = codecs.BOM_UTF8 if content.startswith(codecs.BOM_UTF8) else b""
        mode = stat.S_IMODE(path.stat().st_mode)
        handle, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)       # for its owner only
        try:
            with os.fdopen(handle, "wb") as f:
                f.write(mark + text.encode("utf-8"))
            os.chmod(temporary, mode)
            patient_replace(temporary, path)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise
    return settings


def _validated(data, path: Path) -> Settings:
    """The settings of the content of the file at path (see load_settings); the content itself is not changed."""
    if isinstance(data, dict):                                 # anything else is left for validation to refuse
        data = dict(data)
        for name, field in Settings.model_fields.items():
            if field.annotation is Path and isinstance(data.get(name), str):
                data[name] = str((path.parent / data[name]).resolve())
    try:
        settings = Settings.model_validate(data)
    except ValidationError as exc:
        errors = exc.errors(include_input=False, include_url=False)
        fields = list(dict.fromkeys(".".join(str(part) for part in error["loc"]) or "the file" for error in errors))
        problems = "; ".join(f"{'.'.join(str(part) for part in error['loc']) or 'the file'}: {error['msg']}" for error in errors)
        raise SettingsInvalid(f"settings file {path.name} is not valid: {problems}", fields) from None
    if settings.exact_base_url:                                # no command builds a write route into Exact (see the module docstring)
        raise WriteRouteSet()
    return settings


def _indent(raw: str) -> int | str | None:
    """The indentation of a JSON file as json.dumps takes it: that of its first key, or None for a file on one line."""
    for line in raw.splitlines()[1:]:
        if (stripped := line.lstrip()).startswith('"'):
            lead = line[:len(line) - len(stripped)]
            return lead if "\t" in lead else len(lead)
    return None


def _json(value) -> str:
    """A value as JSON text, by which two values are compared as a settings file holds them: 7, "7" and 7.0 differ, and so do two
    objects whose keys stand in another order."""
    return json.dumps(value, ensure_ascii=False)


def _spliced(raw: str, changed: Mapping[str, object]) -> str:
    """The text of a JSON object with the value of each key of `changed` replaced where it stands, and each key the object lacks
    added after its last member; every other character of raw is kept. A value is written as json.dumps writes it, a list or an
    object over several lines in the indentation and with the line ends of the file, on one line in a file on one line."""
    indent = _indent(raw)
    lead = "" if indent is None else indent if isinstance(indent, str) else " " * indent
    newline = "\r\n" if "\r\n" in raw else "\n"

    def written(value) -> str:
        return json.dumps(value, ensure_ascii=False, indent=indent).replace("\n", newline + lead)

    spans, last, close = _members(raw)
    pieces = [(*spans[key], written(value)) for key, value in changed.items() if key in spans]
    added = [f"{json.dumps(key, ensure_ascii=False)}: {written(value)}" for key, value in changed.items() if key not in spans]
    if added:
        between = f",{newline}{lead}" if indent is not None else ", "
        at = last if last is not None else close            # after the last member, or inside an object without members
        pieces.append((at, at, (between if last is not None else "") + between.join(added)))
    for start, end, text in sorted(pieces, reverse=True):    # from the end of the file, so that the places before it stay
        raw = raw[:start] + text + raw[end:]
    return raw


def _members(raw: str) -> tuple[dict[str, tuple[int, int]], int | None, int]:
    """Where the values of a JSON object stand in its text: the first and the past-the-last index of the value of each key (of
    the last one, for a key given twice, as json.loads reads it), the end of the last value (None for an object without members)
    and the index of the closing brace. The text is one that json.loads read as an object."""
    decoder = json.JSONDecoder()

    def skip(index: int) -> int:
        while raw[index] in _BLANK:
            index += 1
        return index

    spans, last = {}, None
    index = skip(skip(0) + 1)                                # past the opening brace
    while raw[index] != "}":
        key, index = decoder.raw_decode(raw, index)
        start = skip(skip(index) + 1)                        # past the colon
        _, last = decoder.raw_decode(raw, start)
        spans[key] = (start, last)
        index = skip(last)
        if raw[index] == ",":
            index = skip(index + 1)
    return spans, last, index
