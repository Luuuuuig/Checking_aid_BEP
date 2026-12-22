# The practice set of the price basis

In the timed evaluation run of 4 December 2026 the first case with the aid was a confirmation that stated its price basis only once, in the title of its price column. The reader gave no basis for any of its 31 lines, so the comparison left every price uncompared as "unknown price basis", and the run was stopped. The made-up set (`aid/madeup`) prints every basis on its line, so it could not show this. This set holds ten cases, PB01 to PB10, one for each way a confirmation states its price basis; in two of them a line amount disagrees with the basis stated, in a title (PB08) and on a line (PB09). Before the price is compared, the aid settles the basis of each confirmation line in this order:

1. the basis stated on the line;
2. the basis stated in the title of the price column, or in words for the whole document;
3. the basis the line's own amount proves: the quantity times the net price over the basis is a money amount printed to the right of the price on the price's own text line, for exactly one basis of 1, 100 or 1000, and never for one equal to the line's quantity (see the cases);
4. none of these: per one unit, assumed.

When 1 or 2 disagrees with 3, or the title of the price column as the aid reads it states another basis than one read in a title or in words, or than one that only the line amount settled, the basis is in doubt and the price goes to the buyer; a basis stated on the line (1) is checked against its amount only. The set has cases for each of the four and for the doubt of a title and of a line. It serves the bake-off (`aid/evalscripts/bakeoff.py`), the tests of the settlement, and the screen of the other values (below).

Nothing here comes from a real company. The suppliers are named Oefenleverancier, Übungslieferant or Practice Supplier with the case number, the PO numbers are 250401 to 250410, the item codes PB-<case><line> (PB-0101 to PB-1003), and the descriptions are generic hydraulic and fastening parts.

## Make the documents again

```bash
python3 -m aid.basis_practice.generate --spec aid/basis_practice/spec --out aid/basis_practice/out
```

The command checks every spec, then draws every case into `out/`: `<case>_po_v1.pdf`, the purchase order, and `<case>_conf.pdf`, the confirmation, 20 files. The output is the same byte for byte on every run and every system: reportlab runs in its invariant mode and draws with the standard fonts only. `out/` is committed, so that the bake-off and the copy for Windows have the files, and `aid/tests/test_basis_practice.py` checks that a fresh generation equals it.

The PO is drawn with the drawing of the made-up PO (`po_pages` of `aid/madeup/generate.py`), in the layout po_madeup, so that the aid's PO reader reads it as it reads a made-up PO; every PO line states its basis, 1. The confirmation is drawn in a layout of its own on the same drawing primitives: the spec gives its header rows, the rows of words above its table, the titles of its columns and the text of each cell, as printed. Each column is as wide as its widest text and 10 points, and a column of numbers can stand flush right.

## How the bake-off reads it

The bake-off reads the set as it reads the made-up set, with the folder and the specs named:

```bash
python3 -m aid.evalscripts.bakeoff --models azure_openai:<deployment> --set aid/basis_practice/out --spec aid/basis_practice/spec --out <file>
```

It reads each `<case>_conf.pdf` and scores the reading against the spec's expected reading (`aid/evalscripts/score_reading.py`): the reading of a perfect reader under version 2 of the reader's prompt, before the aid settles any basis. A basis printed once, in the title of the price column or in words, is expected on every line it covers, with that title or those words as its text and their text line as its source; where the document prints no basis anywhere (PB06, PB07, PB10) none is expected. So the score measures the reader, as the bake-off on the made-up set does, and a reader that leaves out a basis printed once loses exactly the bases of PB01 to PB05 and PB08. The guard of the exploration readers lets these documents through: `aid/basis_practice/out` is one of the made-up folders of the package (`MADE_UP_FOLDERS` of `aid/readers/stand_in.py`). For the evaluation run the same command is run from the folder for Windows, with `--set app\aid\basis_practice\out --spec app\aid\basis_practice\spec`, after the run on the made-up set and into a result file of its own.

## The cases

Each confirmation has three lines unless the table says otherwise, its own layout and its own supplier. "Expected" is the basis of the expected reading, the one the bake-off scores; "Settled" is the basis the aid must have after it settles the basis, with the rule that gives it. Against its PO every quantity, unit, delivery date and Incoterm agrees; the last column says what the prices give once the basis is settled and the price converted to the PO's basis.

| Case | Language, layout | Where the basis stands | Expected | Settled (rule) | Other values for the screen | The prices against the PO |
|---|---|---|---|---|---|---|
| PB01 | nl, `title_eenh_nl` | in the title of the price column, "Prijs/eenh."; a column Bedrag of line amounts agrees | 1 from the title | 1, title (2); the amounts prove 1 as well | units st, stuks, St.; line numbers 10, 20, 30; delivery 15-12-2026 | all agree |
| PB02 | de, `title_je_100_de` | in the title "Preis je 100 Stück" | 100 from the title | 100, title (2) | units Stck, Stk., ST; quantities 2.000 and 1.500; line numbers 0010, 0020, 0030; Rabatt 3 % and 2,5%; delivery 18.12.2026 and KW 51 | all agree after conversion; the PO prices are the net prices |
| PB03 | en, `title_per_1000_en` | in the title "Price per 1,000"; a column Amount agrees; numbers flush right | 1000 from the title | 1000, title (2); the amounts prove 1000 | units pcs, EA, PCS; quantities 5,000, 2,500, 10,000; line numbers 1, 2, 3; delivery 2026-12-18 and week 51 | line 3 differs after conversion: 70.00 per 1,000 is 0.07 a piece against 0.06 |
| PB04 | nl, `words_per_10_nl` | in words above the table, "Alle prijzen zijn per 10 stuks."; the price column is titled "Prijs" | 10 from the words | 10, title (2) | units stuks, st | all agree after conversion |
| PB05 | de, `title_per_50_de` | in the title "Preis/50 Stk."; no line amounts; line 1's description "Passscheibe 0,21 mm" holds what its quantity times its price makes over 1000 | 50 from the title | 50, title (2); no proof, no doubt | delivery KW 52 and 22.12.2026 | all agree after conversion |
| PB06 | en, `no_basis_en` | nowhere: the price column is titled "Price", no line amounts; the unit column's title "Unit" is no basis of the price | none | 1, assumed (4) | the currency printed as € | all agree at per one unit |
| PB07 | nl, `amount_only_nl`, four lines | nowhere but in the column Bedrag, whose amounts prove 100, 1 and 1000 on lines 1 to 3; on line 4 the quantity is the basis (100 at a price per 100), so its amount prints as its price, 18,00, and fits per 100, the line's own quantity, which the amount never proves | none | 100, 1, 1000, amount (3); line 4 1, assumed (4) | | lines 1 to 3 agree after conversion; line 4 differs, 18,00 assumed per one against the PO's 0,18: the known limit of a basis equal to the quantity (below) |
| PB08 | nl, `title_and_amount_nl` | in the title "Prijs per stuk" (1); line 2's amount, 20,00 for 500 at 4,00, proves 100 | 1 from the title | 1, title (2); line 2 in doubt, its amount proving 100 | | line 2 goes to the buyer in doubt (at per 100 it is the PO's 0,04); lines 1 and 3 agree |
| PB09 | de, `per_line_de`, five lines | on every line: a column PE with 1, 100, 1000 and 1, and on line 4 inside the price, "13,00 / 100 St.", with its PE cell empty; a column Betrag agrees with lines 1 to 4, while line 5's amount, 48,00 for 400 at 12,00, proves 100 against its PE cell's 1 | the basis of each line | 1, 100, 1000, 100, 1, on the line (1); line 5 in doubt, its amount proving 100 | the version quoted, "Version 1"; unit Stk | lines 1 to 4 agree after conversion; line 5 goes to the buyer in doubt (at per 100 it is the PO's 0,12) |
| PB10 | nl, `total_only_nl` | none: a column Totaal and no price | none | none: no price to settle | | total only: no price is compared |

The rule of the amount reads only money amounts with two decimals to the right of the price on its own text line, and leaves out the price's own words by their place, not by their value: on PB07 line 4 the amount 18,00 is read as money although it prints as the price. PB05 line 1 shows why a number left of the price, in the description, is never an amount. The amount never proves a basis equal to the line's quantity, since that amount is the net price itself, which a net price column the reader leaves out prints as well; so PB07 line 4, 100 pieces priced per 100, is assumed per one and its price differs from the PO's, which sends it to the buyer. It is the demonstration of that known limit. In every other line with an amount the quantity is not the basis, so no amount is the price itself, and each amount proves exactly one basis of 1, 100 and 1000.

## Known limits of the price basis

The settlement can still give a line a wrong basis, or leave its price to the buyer, in these cases (section 2.2 of the manual lists the same):

- Where the aid reads a title or words itself:
  - It reads a column title itself only from the one or two rows right above the first order line of the first page of a PDF with text. A title elsewhere, or on a scan, counts only when the reader gives it on each line; otherwise the line takes the basis of the title the aid reads over the price column, when that title gives one, else it is proven by its amount or assumed per 1. A table on a later page is read with the first page's titles, even when that page has another layout.
  - A row printed between the row of the column titles and the first order line, such as a sentence, is read as a second line of the titles: its words over the price column count as the title of the price column, which can give the line a wrong basis or leave its price uncompared; a number stated there ("per 100") outweighs a title that names the price of one unit by a word only ("Prijs/eenh."), while a page number or a month and year there ("Pagina 1/2", "12/2026") gives no basis. A row above the column titles never is.
  - A basis stated only in words is read only when the reader gives it on each line, unless its words stand over the price column in a row right under the column titles; otherwise the line takes the basis of the price column's own title, when that title gives one, else it is proven by its amount or assumed per 1. PB04 shows it: its words stand above its column titles, and its printed reading, without the words on its lines, settles as assumed per 1.
  - A title of the price column that names a unit price, such as "Unit Price", "Einzelpreis", "Prijs/eenh." or "Preis/ME", gives per 1, read in a column title, also when a row right above the column titles states another basis, in a sentence or as the upper line of a title over two rows. Without line amounts the price is then compared per 1; a line amount that fits the other basis puts it in doubt. The words count only when the reader gives them, and then that title puts them in doubt, so the price goes to the buyer. No case of the set does this: PB04's words stand above a title that states no basis, "Prijs".
  - Where the prices stand flush left under a price title printed to their right, so that a price stands under no title, the aid looks for its title in the column on its left, which is then the column of the unit or the quantity, such as "ME" or "Eenh.". It does not take that title when the column prints the line's own quantity or unit as the reader gives it. When the column prints them otherwise, for example "Stück" where the reader gives "Stk", the aid takes its title for the title of the price column: an empty reading then gets per 1 from it, and a reading of the price column's own title is put in doubt by it. No case of the set does this: each column title stands flush to the same side as its cells.
- A confirmation priced per 10 or per 50 that states no basis is not proven by its line amounts, which are tried only for 1, 100 and 1000 (and for a basis stated), so it is assumed per 1. No case of the set prints one.
- A basis equal to the line's quantity is never proven by the line amount, which is then the price itself, so such a line, when nothing else states its basis, is assumed per 1. PB07 line 4, 100 pieces priced per 100, is assumed per 1 and differs from its PO.
- A net price column that the reader leaves out can make the line amount seem to prove a basis equal to the quantity on a line of 100 or 1000 pieces, which puts a basis the line states in doubt. The set prints no net price column.
- A column title the normaliser cannot read as a basis, for example "E-Preis" or "Preiseinheit", leaves the price uncompared when the reader gives it as the basis. The set prints none. A line with no basis of its own under two titles of its price columns that state different bases, such as "Prijs/100" over the price and "Netto/1000" over the net price, a basis that the reader marks as unreadable without giving its text, and a basis that the reader gives where it is not printed (carried from another line, or on another row of a line printed over two rows), when neither a title nor the line amount gives any basis, are not compared either: such a price comes to the buyer as "Bron onleesbaar of niet gecontroleerd" (Source unreadable or not verified), with no sentence on the basis; when the line amount gives another basis, the price comes as "Prijseenheid in twijfel" with the sentence of the doubt by the line amount. No case of the set does this.
- A price per 100 or per 1000 that the confirmation does not mark as such, printed with the same number as the PO's price per piece, matches under the assumed per 1, and the case may close by itself. No case of the set does this.

## The specs

Each `spec/<case>.json` holds (`PracticeSpec` in `generate.py`):

- `case_id` and `about`, a sentence on what the case tests;
- `po`, with the fields of a made-up PO: its number, supplier, currency, Incoterm, `buyer_authorization_exceeded` and its versions with their lines (`line_id`, `item_code`, `description`, `quantity`, `unit`, `unit_price`, `price_basis`, `delivery_date`), in normal form;
- `confirmation`: its layout, a name of its own; its language; `header`, the rows above the table from the top (the supplier's name and the document's title, both drawn in bold, then a row for each header value); `words`, rows of words between the header and the table; `columns`, each with its title as printed, the cell it holds (a field of a reading's line, or `amount`, the line amount or line total, which is no field of the aid) and `align`; and `lines`, the text of every cell of each line as printed;
- `expected`, the expected reading: each header field (`po_reference`, `version_hint`, `supplier`, `document_date`, `currency`, `incoterm`, `capture_date`) and each field of each line (`line_id`, `item_code`, `description`, `quantity`, `unit`, `unit_price`, `price_basis`, `discount_pct`, `net_price`, `delivery_date`) as `value` (its normal form, `aid/schema.py`), `text` (as printed), `page` and `line` (the text line it stands on, counted as `aid/readers/pdf_text.py` counts it); a value that is not printed has only `"value": null`;
- `settled`, for each line: `value`, the basis after the settlement ("1" for an assumed basis); `origin`, null for a basis on the line itself, `title` for a title or words, `amount` or `assumed`; and `proven`, the basis the line amount proves, given only where it differs from the stated basis (the doubt of PB08). A line without a price has a null value and a null origin.

The spec model refuses a misspelt key, a PO number other than 2504NN, an item code outside the case's block, a cell without a column, a printed value without its text line, and a settled basis that does not follow from the expected reading by the rules above: a basis the reading gives is kept as it is, with no origin on its own line and the origin `title` elsewhere, and a line amount only adds the basis it proves beside it; a priced line without a basis gets the basis its amount proves, or 1 as assumed; a line without a price gets none. `perfect_reading` of `generate.py` gives the expected reading in the reading schema of the LLM reader, for the tests and the bake-off's tests. The settled basis belongs to the expected reading. A reader that leaves out a basis printed once gives the settlement less to work with: PB04's words stand above its column titles, where no code reads them, so without them its lines settle as assumed. `aid/tests/test_basis_practice.py` settles each case's expected reading with the text rows of its PDF, as the LLM reader does, and checks every line's basis, origin and doubt against the settled part; the printed reading settles the same way but for PB04, and PB03's title "Price per 1,000" is read by the code as the title of the price column, since a number with a thousands mark and no decimals is no price.

## The screen

The screen checks the values beside the basis on these documents: for each case the printed reading (each value as printed, with its text line as its source, and a basis only where the line itself prints one) goes through the LLM reader's own step from an answer to a Document (`_document` of `aid/readers/supplier_llm.py`), with the PDF's text lines and the case's decimal convention, and every field but the basis is compared with the expected reading. It is bounded: these documents and these fields only. `test_the_screen_finds_no_miss_in_the_values_beside_the_basis` keeps it checked, and `test_the_expected_reading_scores_every_field_and_every_source_right` does the same for the expected reading with its bases.

The screen checked 358 values when the set was made (367 since PB09 got its fifth line: 70 header values, 33 lines of 8 values beside the basis, and their 33 bases) and found three that a normaliser did not read, each a form printed on these documents that its word list lacked. All three are repaired in `aid/schema.py`, each with a test in `aid/tests/test_schema.py`:

| Case, line | Field | Printed | The aid gave | It should give | Repair |
|---|---|---|---|---|---|
| PB01, every line | price_basis (expected reading) | Prijs/eenh. | nothing, marked uncertain | 1 | "eenh" is a word for one unit (`_PER_ONE`) |
| PB02, line 0010 | unit | Stck | stck | pc | "stck" is a form of pieces (`_UNITS`) |
| PB03, line 2 | unit | EA | ea | pc | "ea" (each) is a form of pieces (`_UNITS`) |

Known limits: the screen found none among these documents, so no form here is refused by a normaliser's stated design. It does not cover what these documents do not print: a date with a month name or a two-digit year, which `normalize_date` refuses by its stated design, a range of delivery dates, a net price column, a scan, and other units than pieces.

## Files in out/

`PB01_po_v1.pdf` to `PB10_po_v1.pdf`, the purchase orders, and `PB01_conf.pdf` to `PB10_conf.pdf`, the confirmations: 20 files, each of one page.
