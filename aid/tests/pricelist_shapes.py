"""Made-up supplier price lists that look as real ones do, each with the right answer known beforehand.

make_all(folder) writes the Exact export of the supplier "Kmart" (EXPORT, ten articles) and every list of SHAPES into `folder` and
returns the Shape of each. A Shape holds the file, the columns the buyer would point out (`columns`), the other choices he would
make (`options`, the field names of aid.review.pricelist_page.ListOptions), the right answer for every article of the export
(`expected`: the supplier's code -> the net price per piece that the list gives, or None when no price may be compared for the
article: the list gives none, or one that does not apply) and `refused`, True when the whole list must be refused with a way out.
The generator is used by the tests and by the measurement of the report; it needs openpyxl and reportlab and no network."""
import csv
from pathlib import Path
from typing import NamedTuple

from openpyxl import Workbook
from reportlab.pdfgen import canvas

CODES = [f"KM-{n:04d}" for n in range(1, 11)]
OLD = ["10.00", "12.50", "3.40", "8.75", "20.00", "5.60", "7.30", "15.90", "2.85", "40.00"]       # what Exact holds
NEW = ["10.40", "13.00", "3.55", "9.10", "20.80", "5.85", "7.60", "16.55", "2.95", "41.60"]       # the list of 2027
NAMES = ["Schroef", "Moer", "Ring", "Bout", "Beugel", "Plug", "Haak", "Klem", "Pen", "Slang"]
SUPPLIER = "Kmart"
SAME = {code: new for code, new in zip(CODES, NEW)}


class Shape(NamedTuple):
    """One made-up list and its right answer."""
    name: str
    path: Path
    columns: dict[str, str]
    options: dict
    expected: dict[str, str | None]
    refused: bool = False


def export(folder: Path) -> Path:
    """The Exact export of the supplier: Artikel, Artikelcode leverancier, Inkoopprijs, Valuta, Eenheid."""
    path = folder / "exact.csv"
    lines = ["Artikel;Artikelcode leverancier;Inkoopprijs;Valuta;Eenheid"]
    lines += [f"E{n:04d};{code};{old.replace('.', ',')};EUR;ST" for n, (code, old) in enumerate(zip(CODES, OLD), 1)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _book(path: Path, sheets: dict[str, list[list]], merges: dict[str, list[str]] | None = None, formats: dict | None = None) -> Path:
    workbook = Workbook()
    workbook.remove(workbook.active)
    for title, rows in sheets.items():
        sheet = workbook.create_sheet(title)
        for row in rows:
            sheet.append(row)
        for span in (merges or {}).get(title, []):
            sheet.merge_cells(span)
    for (title, cell), form in (formats or {}).items():
        workbook[title][cell].number_format = form
    workbook.save(path)
    return path


def _articles(price=NEW, code=CODES) -> list[list]:
    return [[c, n, float(p)] for c, n, p in zip(code, NAMES, price)]


def make_all(folder: Path) -> list[Shape]:
    """Write the export and the lists into `folder`; the shapes in a fixed order."""
    folder.mkdir(parents=True, exist_ok=True)
    export(folder)
    out: list[Shape] = []
    plain = {"item_code": "Artikelnummer", "price": "Nettoprijs"}

    def add(name, path, columns=None, options=None, expected=None, refused=False):
        out.append(Shape(name, path, dict(plain if columns is None else columns), options or {}, SAME if expected is None else expected,
                         refused))

    head = ["Artikelnummer", "Omschrijving", "Nettoprijs"]
    # 1. a title block of several cells above the titles
    add("title_block", _book(folder / "title_block.xlsx", {"Prijzen": [
        ["Prijslijst 2027", "", "Geldig vanaf 01-11-2026"], ["Kmart BV", "Postbus 1"], [], head, *_articles()]}))
    # 2. a cover sheet beside the prices
    add("cover_sheet", _book(folder / "cover_sheet.xlsx", {"Voorblad": [["Kmart BV"], ["Prijslijst 2027"], ["Zie werkblad Prijzen"]],
                                                            "Prijzen": [head, *_articles()]}), options={"sheet": "Prijzen"})
    # 3. titles over two rows, a group title merged over the price columns
    add("two_row_titles", _book(folder / "two_row_titles.xlsx", {"Prijzen": [
        ["", "", "Prijs 2027", ""], ["Artikelnummer", "Omschrijving", "netto", "bruto"],
        *[[c, n, float(p), round(float(p) * 1.4, 2)] for c, n, p in zip(CODES, NAMES, NEW)]]}, {"Prijzen": ["C1:D1"]}),
        columns={"item_code": "Artikelnummer", "price": "Prijs 2027 / netto"}, options={"header_row": 1})
    # 4. German titles
    add("german", _book(folder / "german.xlsx", {"Preise": [["Artikelnummer", "Bezeichnung", "Einzelpreis", "Währung"],
                                                            *[[c, n, float(p), "EUR"] for c, n, p in zip(CODES, NAMES, NEW)]]}),
        columns={"item_code": "Artikelnummer", "price": "Einzelpreis"})
    # 5. prices per 100: without the tick the right answer is no price (the aid converts only when asked)
    add("per_100", _book(folder / "per_100.xlsx", {"Prijzen": [["Artikelnummer", "Omschrijving", "Nettoprijs", "Prijs per"],
                                                               *[[c, n, float(p) * 100, 100] for c, n, p in zip(CODES, NAMES, NEW)]]}),
        columns={"item_code": "Artikelnummer", "price": "Nettoprijs", "basis": "Prijs per"}, expected={c: None for c in CODES})
    # the same list with the tick "Prijzen per ander aantal ... omrekenen": every price comes out per piece
    add("per_100_converted", folder / "per_100.xlsx", columns={"item_code": "Artikelnummer", "price": "Nettoprijs", "basis": "Prijs per"},
        options={"per_piece": True})
    # some rows per 1 and others per 100
    add("mixed_basis", _book(folder / "mixed_basis.xlsx", {"Prijzen": [["Artikelnummer", "Omschrijving", "Nettoprijs", "Prijs per"], *[
        [c, n, round(float(p) * (100 if k % 2 else 1), 2), 100 if k % 2 else 1] for k, (c, n, p) in enumerate(zip(CODES, NAMES, NEW))]]}),
        columns={"item_code": "Artikelnummer", "price": "Nettoprijs", "basis": "Prijs per"}, options={"per_piece": True})
    # 6. price breaks as rows: the buyer asks the price at 10
    rows = []
    for c, n, p in zip(CODES, NAMES, NEW):
        rows += [[c, n, 1, float(p) * 1.1], [c, n, 10, float(p)], [c, n, 100, float(p) * 0.9]]
    add("breaks_rows", _book(folder / "breaks_rows.xlsx", {"Prijzen": [["Artikelnummer", "Omschrijving", "Vanaf aantal", "Nettoprijs"], *rows]}),
        options={"quantity_column": "Vanaf aantal", "at_quantity": "10"})
    # 7. price breaks as columns: the buyer points out the column
    add("breaks_columns", _book(folder / "breaks_columns.xlsx", {"Prijzen": [
        ["Artikelnummer", "Omschrijving", "Prijs ab 1", "Prijs ab 10"], *[[c, n, round(float(p) * 1.1, 2), float(p)] for c, n, p in
                                                                      zip(CODES, NAMES, NEW)]]}),
        columns={"item_code": "Artikelnummer", "price": "Prijs ab 10"})
    # 8. a gross price with a discount column: the buyer points out the column
    gross = [round(float(p) / 0.7, 2) for p in NEW]
    net = {c: f"{(g * 0.7 + 1e-9):.2f}" for c, g in zip(CODES, gross)}
    add("discount_column", _book(folder / "discount_column.xlsx", {"Prijzen": [["Artikelnummer", "Omschrijving", "Prijs", "Korting %"],
                                                                               *[[c, n, g, 30] for c, n, g in zip(CODES, NAMES, gross)]]}),
        columns={"item_code": "Artikelnummer", "price": "Prijs"}, options={"discount_column": "Korting %"}, expected=net)
    # 9. gross and net side by side
    add("gross_net", _book(folder / "gross_net.xlsx", {"Prijzen": [["Artikelnummer", "Omschrijving", "Brutoprijs", "Nettoprijs"],
                                                                   *[[c, n, round(float(p) * 1.6, 2), float(p)] for c, n, p in
                                                                     zip(CODES, NAMES, NEW)]]}), columns={})
    # 10. on request
    rows = _articles()
    rows[2][2], rows[6][2] = "op aanvraag", "auf Anfrage"
    add("on_request", _book(folder / "on_request.xlsx", {"Prijzen": [head, *rows]}),
        expected={**SAME, CODES[2]: None, CODES[6]: None})
    # 11. a footer with a total and conditions
    add("footer", _book(folder / "footer.xlsx", {"Prijzen": [head, *_articles(), [], ["Totaal", "", 123.45],
                                                              ["Prijzen excl. BTW, franco vanaf EUR 500 binnen Nederland", "", ""]]}))
    # 12. last year and this year side by side: the buyer points out 2027
    add("two_years", _book(folder / "two_years.xlsx", {"Prijzen": [["Artikelnummer", "Omschrijving", "Prijs 2026", "Prijs 2027"],
                                                                   *[[c, n, float(o), float(p)] for c, n, o, p in
                                                                     zip(CODES, NAMES, OLD, NEW)]]}),
        columns={"item_code": "Artikelnummer", "price": "Prijs 2027"})
    # 13. valid from 1 January 2027: nothing applies today (the list says from which day)
    add("valid_from", _book(folder / "valid_from.xlsx", {"Prijzen": [["Artikelnummer", "Omschrijving", "Nettoprijs", "Geldig vanaf"],
                                                                     *[[c, n, float(p), "01-01-2027"] for c, n, p in zip(CODES, NAMES, NEW)]]}),
        columns={"item_code": "Artikelnummer", "price": "Nettoprijs", "valid_from": "Geldig vanaf"}, options={"compare_on": "2026-12-22"},
        expected={c: None for c in CODES})
    # 14. codes with spaces and lost zeros: the right answer holds for the articles that a hint can only name, so none is compared
    spaced = ["KM 0001", "KM-0002 ", "km-0003", "KM–0004", "KM0005", "KM-0006", "KM-0007", "KM-0008", "KM-0009", "KM-0010"]
    add("code_variants", _book(folder / "code_variants.xlsx", {"Prijzen": [head, *_articles(code=spaced)]}),
        expected={**SAME, CODES[0]: None, CODES[3]: None, CODES[4]: None})
    # 15. numbers as text, with a comma and with a point
    texts = ["10,40", "13.00", "3,55", "9.10", "20,80", "5.85", "7,60", "16.55", "2,95", "41.60"]
    add("text_numbers", _book(folder / "text_numbers.xlsx", {"Prijzen": [head, *[[c, n, t] for c, n, t in zip(CODES, NAMES, texts)]]}))
    # 16. empty rows and group headings between the articles
    rows = _articles()
    mixed = [rows[0], rows[1], [], ["Bevestigingsmateriaal", "", ""], *rows[2:6], [], [], ["Slangen en pluggen"], *rows[6:]]
    add("groups", _book(folder / "groups.xlsx", {"Prijzen": [head, *mixed]}))
    # 17. a csv with tabs and Windows-1252
    csv_path = folder / "tab_cp1252.csv"
    with csv_path.open("w", encoding="cp1252", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["Artikelnummer", "Omschrijving", "Nettoprijs"])
        for c, n, p in zip(CODES, ["Schroef é", "Moer ü", "Ring", "Bout", "Beugel", "Plug", "Haak", "Klem", "Pen", "Slang"], NEW):
            writer.writerow([c, n, p.replace(".", ",")])
    add("csv_tab", csv_path)
    # 18. a PDF of forty pages whose titles are two words
    pdf = folder / "forty_pages.pdf"
    sheet = canvas.Canvas(str(pdf))
    for page in range(40):
        for y, values in [(780, ["Artikelnummer", "Omschrijving", "Netto prijs"])] + [
                (760 - 20 * k, [c if page == 0 else f"ZZ-{page:02d}{k:02d}", n, p]) for k, (c, n, p) in enumerate(zip(CODES, NAMES, NEW))]:
            for x, value in zip([50, 155, 400], values):
                sheet.drawString(x, y, value)
        sheet.showPage()
    sheet.save()
    add("pdf_forty", pdf, columns={})
    # 19. a list of another supplier (no code of Exact on it): the whole list is no list of this supplier
    other = [[f"ZZ-{n:04d}", "Iets", float(n)] for n in range(1, 31)]
    add("other_supplier", _book(folder / "other_supplier.xlsx", {"Prijzen": [head, *other]}), expected={c: None for c in CODES})
    return out
