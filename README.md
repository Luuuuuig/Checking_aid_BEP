# Checking aid

A tool that checks a supplier's order confirmation, or the webshop cart before ordering, against the purchase order in the ERP system, flags every difference, routes each finding by a settings table (prepare the correction for the buyer to enter, ask the supplier, or hand it to the buyer), and keeps an audit record of every step. It was built for a bachelor end project on operational purchasing; the design specification, the implementation plan, the evaluation protocol and the record of every decision are in the thesis repository, [Luuuuuig/Bachelor-End-Project](https://github.com/Luuuuuig/Bachelor-End-Project) (the `docs/` folder there; docstrings in this code that name `docs/process/...` refer to it). Development continues there; this repository holds a copy of the package `aid/` and the two evaluation templates its tests read, synced from the thesis repository's work branch.

## Start here

| You are | Take | Where |
|---|---|---|
| The buyer | The work book (Werkboek), in Dutch: the daily work with the aid, one step and one picture at a time | [PDF](instructieboeken/Werkboek_Inkoopassistent_2027-01-01-v2.pdf) or [Word](instructieboeken/Werkboek_Inkoopassistent_2027-01-01-v2.docx) |
| IT, or whoever sets up the aid on the buyer's PC | The set-up book (Installatieboek), in Dutch: from the zip file to the first start, the mailbox, Exact, the hand-over, and what to do when something goes wrong | [PDF](instructieboeken/Installatieboek_Inkoopassistent_2027-01-01-v2.pdf) or [Word](instructieboeken/Installatieboek_Inkoopassistent_2027-01-01-v2.docx) |
| Whoever puts the aid on a Windows PC | The ready folder for Windows, `Inkoopassistent.zip`, which needs no installation. The set-up book starts from this file | [Releases page](https://github.com/Luuuuuig/Checking_aid_BEP/releases/tag/inkoopassistent) |
| A developer | The rest of this README, and the manual | [aid/MANUAL.md](aid/MANUAL.md) |

Both books are version 2 of 1 January 2027 and describe the aid as it is in this repository. Their pictures show made-up documents only. The Word files are there so that the company can fill in the blanks of the books, for example the contact person and the place of the folder on the PC.

## Install and test

Python 3.11 or newer (developed on 3.13). From the repository root:

```bash
python3 -m pip install -r aid/requirements.txt -r aid/requirements-dev.txt
python3 -m pytest aid/tests -q
```

The test suite runs offline: no test makes a network call or calls an AI service. The documents the tests use are a made-up set under `aid/madeup/`; a test that needs an AI answer replays a recorded one, made on those documents.

### Verify the buyer workflow

Run these commands from the repository root with Microsoft Edge installed.

```bash
python -m pip install -r aid/requirements.txt playwright==1.62.0
python -B -m aid.tests.verify_buyer_page
```

The check starts a temporary demo, uploads the made-up confirmation `MU07_conf.pdf` through Bestanden, and runs one pass. It checks that PO 250107 version 1 reaches Beoordelen with one price difference on line 1 (€12.50 on the PO and €14.00 on the confirmation). It also checks the two document highlights, keyboard navigation, and selection during a slow page load. GitHub runs this check on pull requests that change the aid.

The default replays the repository's synthetic AI answer. To use Chromium, run `python -m playwright install chromium`, then add `--browser chromium` to the verification command. To check a live service, add one of these options using your local sign-in or environment. The command always uploads the same made-up confirmation.

| Option | Local service configuration |
| --- | --- |
| `--reader copilot --copilot-settings path/to/settings.json` | An existing Microsoft 365 Copilot sign-in. The command reads the tenant and client IDs from this file. |
| `--reader azure_openai` | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_DEPLOYMENT`, `AZURE_OPENAI_API_KEY` |
| `--reader foundry` | `ANTHROPIC_FOUNDRY_RESOURCE` or `ANTHROPIC_FOUNDRY_BASE_URL`, `AID_FOUNDRY_DEPLOYMENT`, `ANTHROPIC_FOUNDRY_API_KEY` |
| `--reader anthropic` | `ANTHROPIC_API_KEY` |

## Try it out

```bash
python3 -m aid.demo --out demo
python3 -m aid.review --settings demo/settings.json
```

The first command writes a settings file and a case list for the 22 made-up cases, files their purchase orders, runs every case with the template parser (no AI) and prints the statuses; look at `demo/summary.csv`, a case folder under `demo/cases/` and `demo/cases/prepared/prepared_changes.csv`, the changes the aid prepares for the buyer to enter in the ERP system. The second serves the review page on http://127.0.0.1:7860: the cases for the buyer, with the documents, the findings, the decisions, close and undo, in Dutch with an English switch. Its tab "Beoordelen" opens with a start page that says how many cases wait for the buyer and what is wrong with the aid. The tab keeps itself up to date every 30 seconds, and its case list also holds the cases the aid could not finish and the documents it could not place, for the buyer to handle by hand. A case opens with the case list on the left, the purchase order and supplier document stacked in the middle, and the decision panel on the right. Use "Toon" at a point to find its marked lines in the documents and "Volgend open punt" to jump to a decision still to make. The decision list scrolls above "Zaak afsluiten". The runner loop watches an inbox folder (`python3 -m aid.runner --settings demo/settings.json --poll-seconds 5 --max-passes 3` after copying a made-up confirmation from `aid/madeup/out/` into `demo/inbox/`) and writes the digest under `demo/cases/digests/`. `python3 -m aid.demo --out demo2 --prepare-only` writes a folder in which no case has run yet and whose settings write every message as a file, to watch the runner work. `--reader recorded` replays the recorded AI answers; `--reader anthropic` reads the made-up documents live through the Anthropic client, with the key in the environment variable `ANTHROPIC_API_KEY` (never in a file). The full guide, the settings, the other commands and what the demo does not do are in [aid/README.md](aid/README.md). How to use the aid day to day, run it on the company side, maintain it and solve problems is in [aid/MANUAL.md](aid/MANUAL.md), with a one-page Dutch guide for the buyer at its end.

## Start it once, then it runs by itself

`python3 -m aid.start --settings live/settings.json --testshop` starts the runner, the review page and the capture server together, starts a part again when it stops, and writes their output under `live/logs/`. On Windows, `--install-autostart` puts a shortcut in your own Startup folder (no administrator rights), so the three parts start without a window each time you log on; `--status` says how they are, `--stop` stops them and keeps them off, and `--resume --background` starts them again without a window. On a PC where the word `python` does nothing, call Python by its full path (for example `& "C:\Users\<you>\AppData\Local\Programs\Python\Python311\python.exe" -m aid.start ...` in PowerShell). The details are in [aid/MANUAL.md](aid/MANUAL.md), section 3.4.1.

The buyer changes his own rules on the tab "Instellingen" of the review page: the price and date margins, the wait for a supplier's answer, the digest, the language and the suppliers ([manual](aid/MANUAL.md), section 2.8). That tab has seven sections: "Uw regels", "Leveranciers", "Postvak" (the work mailbox), "Documenten lezen" (the AI service), "Koppeling met Exact", "Extra functies" (optional functions, each with its own tick), and "Stand van de assistent", which says whether the aid works, when the runner made its last pass, each problem with what to do about it, and the last lines of its log. A document that does not come in by itself (a purchase order PDF, a confirmation, an export from Exact) is given on the tab "Bestanden", which also says what became of every file the aid was given (section 2.7).

**Without installing anything.** On a PC where nothing may be installed (a work laptop), the aid runs from one folder: `python -m aid.portable --build <folder>` on a Windows PC with python.org's 64-bit Python builds that folder with its own Python inside; a double click on "Inkoopassistent starten" there opens the page without a window of its own (a message box says that the aid is starting, and another says what to do if a start fails) and makes the aid start at every logon, and every document stays in the folder's `data` ([manual](aid/MANUAL.md), section 3.16). A second start file there, "Demonstratie starten", shows the aid filled with the 22 made-up cases in a folder `demo` of its own, made fresh at every start, with the tab "Prijslijst" set up and a made-up export and price list in `demo/voorbeelden`; it never touches `data` and never makes the aid start at logon. The job `.github/workflows/folder.yml` builds that folder on Windows after each change to `aid/` on main, starts it once through its own start file, and only then puts it on the [Releases page](https://github.com/Luuuuuig/Checking_aid_BEP/releases/tag/inkoopassistent) as `Inkoopassistent.zip`, always under the tag `inkoopassistent`. Before unpacking the zip, unblock it: right-click it, choose Properties, tick Unblock and press OK.

## The connection to Exact

The aid reads what Exact itself delivers and writes nothing in Exact: no command builds a write route, and a settings file in which `exact_base_url` is set is refused at every start ([manual](aid/MANUAL.md), sections 3.10 and 3.17).

- **Purchase orders in.** The PDF that Exact e-mails is read with a layout that the owner sets once on the settings tab, from one sample PDF, with a trial read that shows every value before anything is saved. For the check before ordering, when Exact has e-mailed nothing yet, an export of the order lines (Excel or CSV) is read with the columns set the same way, and kept beside the PDF versions. Of a workbook only the one visible sheet that holds data is read, and a file that cannot be read safely (two sheets with data, a row of a comma-separated file with another number of cells than its titles) is refused with the reason.
- **Changes out.** Every change the aid prepares is a row on the tab "In Exact invoeren": the buyer types it into Exact and ticks it, and when a newer purchase order PDF or a newer export from Exact shows the change, the aid ticks it off itself. A ticked value counts in the next comparison, so a second confirmation is compared with the order as entered; a newer print that shows another value ends the tick and puts the row back on the list, with a sentence that says so. A change can be put back with a row of its own for the old value. The confirmations to attach and the status to set are listed for the buyer to do in Exact.
- **Article prices.** On the tab "Prijslijst" the buyer gives the export of one supplier's articles from Exact and that supplier's price list, sees which purchase prices change, and puts the changes on the list with one press; it asks before it takes a supplier's stored prices away. A price that more than one supplier holds, or that differs more than three times from the price in Exact, is kept off the list with the reason. A list with more than one price column, or with a row per quantity, first asks the buyer which one applies. The price list can be an Excel or csv file, a PDF or a scan.
- **Confirmations.** A confirmation is linked to its order by the order number after one of the words the owner sets on the settings tab. One that names an order the aid does not know yet waits, and is checked again by itself when the order arrives. When the aid finds the order another way, the link is a guess: the case goes to the buyer first, and nothing is prepared or asked for it.
- **Trying it without a supplier.** In the test mode the settings tab makes a try-out confirmation from a purchase order the aid knows, with one chosen difference. A try-out is marked "(proefdocument)" wherever it shows, sends nothing, and never hides or counts as a supplier's own document.
- **Copying instead of typing.** Behind each row of "In Exact invoeren" stand buttons that copy what the row asks, the order number, the article code and the new value, in the form the row shows, so that the buyer pastes it into Exact instead of typing it; a press ticks nothing, and a line that stays in view says what was copied.
- **Mail in the test mode.** While the test mode is on, the aid sends mail only to the owner's own addresses: those set on the settings tab as "Uw eigen adressen in de proefstand", and the work account signed in at that moment. A question to a supplier, a request to the approver or a digest to any other address is not sent, and the case says so; switching the test mode off lifts this.
- **Orders from Sent Items.** When Exact sends the purchase orders through the buyer's own Outlook, so that they stand in Sent Items, the settings tab can name that folder as "Map voor inkooporders". The runner then takes from each new e-mail there only the PDF attachments that are purchase orders and files them as orders, so that a confirmation that waits for its order is checked again; of the rest of that folder it keeps only short marks, never a subject, a sender or a text ([manual](aid/MANUAL.md), section 3.14).
- **The Anthropic model in Copilot's place, for a demonstration.** Started on the owner's own PC with `AID_STAND_IN=anthropic` and an Anthropic key, in the test mode, the aid reads the made-up documents with the Anthropic model where it would read with Copilot. It sends a document only when it is, byte for byte, a file of the made-up set in `aid/madeup`, refuses every other document before anything is sent, and needs the Anthropic library, which the folder for Windows carries since 26 November 2026 ([manual](aid/MANUAL.md), section 3.15).
- **Azure OpenAI and Anthropic's models in Microsoft Foundry, for made-up documents only.** In the test mode the settings tab offers both services in its section "Documenten lezen", beside Copilot and the parser. The key of each service is typed once on the tab and kept in the protected store of the Windows user, never in the settings file, and "Sleutel verwijderen" removes it. A service becomes the reader only after it answered one test message. It is sent a document only when the document is, byte for byte, one of the made-up files of `aid/madeup/out` or `aid/madeup/tryout`, or, in the aid, a document of the unseen made-up cases of the evaluation run: every other document, a mail attachment included, is refused before anything leaves the PC, and no text of an e-mail is sent ([manual](aid/MANUAL.md), section 3.15).

## The four parts

- **The post-check, passive.** After a sign-in with a Microsoft work account on the settings tab of the review page, the runner reads one folder of the mailbox (and, when one is chosen, a folder for purchase orders only; see above) and opens a case for each confirmation that arrives ([manual](aid/MANUAL.md), section 3.14); a folder filled by a mailbox rule works as before. Questions to a supplier, from the aid's own rules or asked by the buyer on the review page, are sent through that mailbox; a reply belongs to the question it answers, and no order is confirmed while a question is still open.
- **The pre-check, before ordering.** A browser extension (`aid/extension/`) sends the webshop cart page to the capture server (`python3 -m aid.capture_server`), which finds the purchase order the cart belongs to, checks the cart against it at once and shows the result in a banner on the page (section 3.13). The order is found for sure by its number on the page, or as the one order filed that day that holds exactly the cart's articles; otherwise the banner says it is a guess and nothing is prepared. The banner names what a cart check does not compare (delivery time, minimum or pack quantity, delivery costs and terms). Try it on the made-up test shop: `python3 -m aid.capture_server --settings demo/settings.json --testshop`, then load the extension ([aid/extension/README.md](aid/extension/README.md)).
- **The price list, on request.** On the tab "Prijslijst" of the review page (above); `python3 -m aid.pricelist` does the same from the command line.
- **The AI service through the work sign-in.** Microsoft 365 Copilot reads the documents after a sign-in on the same tab (section 3.15); without it the template parser reads them. A scan without a text layer is read with text recognition on the PC, and a value that is not proven comes to the buyer. The setting "Gescande documenten lezen" is on by default; with it off, a scan is not read, and the digest and the tab "Bestanden" say so.

## Rules of this repository

- Only made-up documents: no company document, screenshot, export or identifying data is ever committed, and no API key, token, password or authorization amount.
- Company documents are read only on the company side through the company's Microsoft AI service (Microsoft 365 Copilot with the work sign-in, `aid/readers/copilot_client.py`) and go to no other service; the Anthropic client and the readers for Azure OpenAI and Foundry are for made-up documents only.
- The aid writes nothing in the ERP system: every change is prepared for the buyer to enter, on the tab "In Exact invoeren". Messages go out through the work mailbox once it is connected. With nothing connected the aid asks nothing: the case goes to the buyer with the reason, on the review page and in the digest. A settings file can have every message written as an .eml file instead (`send_via` "file").
