"""A price list on paper (aid/review/list_scan.py): a scan in a PDF without text, or a photo, read twice with the text recognition on this PC
(docs/superpowers/specs/2026-12-22-price-columns-and-scans-design.md). Made-up lists only: no real supplier, article or price. The scans are read
with the real engine, asked once for each picture (Replaying of test_mailbox)."""
import re
from pathlib import Path

import pypdfium2 as pdfium
import pytest
from PIL import Image, ImageFilter
from reportlab.pdfgen import canvas

from aid.readers import ocr_text
from aid.review import list_scan, price_review as r, price_tiers, pricelist_page as pp
from aid.tests.conftest import SETTINGS
from aid.tests.test_mailbox import Forbidden, Replaying, forbid, ocr, said  # noqa: F401 (fixtures)
from aid.tests.test_price_lists_real import NOW, pdf_list, world
from aid.tests.test_price_tiers import LEVELS, N, PAID, money, paper
from aid.tests.test_price_tiers_page import ASKED, OFFERS, Tab
from aid.tests.test_pricelist_page import filed, pricelist_page

ON = SETTINGS.model_copy(update={"scan_reading": True})
ONE = {"Nettoprijs": 1.03}
TEXT_INSTEAD = "vraag de leverancier om Excel, csv of een pdf met selecteerbare tekst."


def drawn(path: Path, crooked: float = .4) -> list:
    """The pages of a PDF as grey pictures at 200 dpi, a little soft and a little crooked, as a scanner gives them."""
    book = pdfium.PdfDocument(str(path))
    try:
        return [page.render(scale=200 / 72).to_pil().convert("L").filter(ImageFilter.GaussianBlur(.7)).rotate(crooked, fillcolor=255) for page in book]
    finally:
        book.close()


def scanned(path: Path, *sheets: Path, crooked: float = .4) -> Path:
    """The pages of the PDFs `sheets` as a scan: a PDF of pictures, or a picture file by the name of `path`."""
    first, *more = [picture for sheet in sheets for picture in drawn(sheet, crooked)]
    if path.suffix == ".pdf":
        first.save(path, resolution=200, save_all=True, append_images=more, quality=80)
    elif path.suffix == ".tiff":
        first.save(path, save_all=True, append_images=more, dpi=(200, 200))
    else:
        first.save(path, dpi=(200, 200))
    return path


class SecondReads:
    """An engine whose second reading of a page has some text wrong, as a blurred digit is read wrong. The two readings differ in the size of the
    picture; `first` turns the error to the first one."""

    def __init__(self, engine, wrong: dict[str, str], first: bool = False):
        self.engine, self.wrong, self.first = engine, wrong, first

    def read(self, image):
        reading = self.engine.read(image)
        if (max(image.size) > 2000) is not self.first:
            return reading
        for printed, misread in self.wrong.items():
            reading = reading._replace(segments=[one._replace(text=one.text.replace(printed, misread)) for one in reading.segments])
        return reading


def misreading(monkeypatch, wrong: dict[str, str], first: bool = False) -> None:
    engine = SecondReads(ocr_text._engine(), wrong, first)
    monkeypatch.setattr(ocr_text, "_engine", lambda: engine)


@pytest.fixture
def held(tmp_path):
    return world(tmp_path, [f"E{i};KM-{i:04d};{PAID[i]},00;EUR;ST" for i in N])


def view(path: Path, held, root: Path, settings=ON, cols=None):
    return r.inspect_list(path, "Kmart", held, cols or {}, root, NOW, "nl", settings=settings)


# --- what is read ---

@pytest.mark.parametrize("name", ["l.pdf", "l.png", "l.jpg", "l.tiff"])
def test_a_scan_gives_the_prices_of_the_paper(tmp_path, held, ocr, name):
    printed = paper(tmp_path / "text.pdf", ONE)
    table, note, state = view(scanned(tmp_path / name, printed), held, tmp_path)
    _, _, plain = view(printed, held, tmp_path)
    assert state["eligible"] == plain["eligible"] and len(state["eligible"]) == 12
    assert note.startswith("Dit is een scan, twee keer gelezen met tekstherkenning op deze pc, zonder AI. **Vergelijk elke prijs die u kiest met het papier.**")


def test_a_scan_with_a_price_column_for_each_level_is_compared_at_the_level_chosen(tmp_path, held, ocr):
    path = scanned(tmp_path / "l.pdf", paper(tmp_path / "text.pdf", LEVELS))
    list_scan.make(path, ON, tmp_path)
    with pytest.raises(ValueError):
        r.readpdf(path)
    _, _, state = view(path, held, tmp_path, cols={"price": "Goud"})
    assert state["eligible"]["E3"][1] == f"{money(3, LEVELS['Goud']):.2f}" and len(state["eligible"]) == 12


def test_a_scan_of_two_pages_is_read_whole(tmp_path, held, ocr):
    def half(name, numbers):
        return pdf_list(tmp_path / name, ["Artikelnummer", "Nettoprijs"], [[f"KM-{i:04d}", f"{money(i, 1.03):.2f}"] for i in numbers], xs=(50, 260))
    _, _, state = view(scanned(tmp_path / "l.pdf", half("a.pdf", range(1, 7)), half("b.pdf", range(7, 13))), held, tmp_path)
    assert len(state["eligible"]) == 12 and {one["source"] for one in state["sources"].values()} == {"p. 1", "p. 2"}


def test_a_page_with_a_text_of_its_own_is_read_beside_a_scanned_page(tmp_path, held, ocr):
    path = mixed(tmp_path)
    _, _, state = view(path, held, tmp_path)
    assert len(state["eligible"]) == 12


def mixed(folder: Path) -> Path:
    """A list whose first page is text (articles 1 to 6) and whose second is a scan (7 to 12)."""
    def half(name, numbers):
        return pdf_list(folder / name, ["Artikelnummer", "Nettoprijs"], [[f"KM-{i:04d}", f"{money(i, 1.03):.2f}"] for i in numbers], xs=(50, 260))
    text, scan = half("a.pdf", range(1, 7)), scanned(folder / "s.pdf", half("b.pdf", range(7, 13)))
    out, one, two = pdfium.PdfDocument.new(), pdfium.PdfDocument(str(text)), pdfium.PdfDocument(str(scan))
    out.import_pages(one)
    out.import_pages(two)
    out.save(str(folder / "mixed.pdf"))
    for book in (out, one, two):
        book.close()
    return folder / "mixed.pdf"


@pytest.mark.parametrize("crooked", [-1.5, 1.5])
def test_a_crooked_scan_loses_no_row_down_the_page(tmp_path, ocr, crooked):
    """1.5 degrees moves the codes 18 points sideways from the top of the page to its foot."""
    rows = [[f"KM-{i:04d}", f"{10 + i},50", f"{20 + i},50"] for i in range(1, 35)]
    held = world(tmp_path, [f"E{i};KM-{i:04d};{20 + i},00;EUR;ST" for i in range(1, 35)])
    path = scanned(tmp_path / "l.pdf", pdf_list(tmp_path / "text.pdf", ["Artikelnummer", "Prijs A", "Prijs B"], rows, xs=(80, 260, 340)), crooked=crooked)
    _, note, state = view(path, held, tmp_path, cols={"price": "Prijs B"})
    assert len(state["eligible"]) >= 33 and "niet als artikel gelezen" not in note


def test_a_line_with_an_amount_that_is_no_row_is_counted(tmp_path, held, ocr, monkeypatch):
    path = scanned(tmp_path / "l.pdf", paper(tmp_path / "text.pdf", ONE))
    misreading(monkeypatch, {"KM-0005": "(KM 5"}, first=True)
    _, note, state = view(path, held, tmp_path)
    assert len(state["eligible"]) == 11
    assert "**1 regel met een bedrag op de scan is niet als artikel gelezen.** Kijk op het papier." in note
    assert "**Niet op de prijslijst** 0" in note


def test_a_title_with_a_letter_read_wrong_is_still_that_title(tmp_path, held, ocr, monkeypatch):
    path = scanned(tmp_path / "l.pdf", paper(tmp_path / "text.pdf", {"Prijs": 1.3, "Zilver": 1.03}))
    engine = ocr_text._engine()

    class Blurred:
        def read(self, image):
            reading = engine.read(image)
            for printed, misread in (("Artikelnummer", "Artkelnumner"), ("Prijs", "Prjs"), ("Zilver", "Ziver")):
                reading = reading._replace(segments=[one._replace(text=one.text.replace(printed, misread)) for one in reading.segments])
            return reading
    monkeypatch.setattr(ocr_text, "_engine", Blurred)
    list_scan.make(path, ON, tmp_path)
    assert price_tiers.price_titles(price_tiers.grid(path)) == ["Prijs", "Zilver"]
    _, _, state = view(path, held, tmp_path, cols={"price": "Zilver"})
    assert len(state["eligible"]) == 12


@pytest.mark.parametrize("read, title", [("Artkelnummer", "Artikelnummer"), ("Artkelnumner", "Artikelnummer"), ("Nettopnjs", "Nettopnjs"), ("Prjs", "Prijs"), ("Pris", "Prijs"), ("Ziver", "Zilver"),
                                         ("Artikelen", "Artikelen"), ("Kogellager", "Kogellager"), ("Per", "Per"), ("Goud", "Goud"), ("Prijs", "Prijs")])
def test_only_a_word_close_to_a_known_title_is_taken_for_it(read, title):
    assert list_scan.title_of(read) == title


@pytest.mark.parametrize("line, titles", [
    ("Artkelnummer Omschrijving Pris", "Artikelnummer Omschrijving Prijs"), ("Artikelnummer Prijs Kortlng", "Artikelnummer Prijs Korting"),
    ("Dop grijs voor art. 1200 14.70", None), ("KM-0004 Dop grijs voor art. op aanvraag", None), ("100234 grijs art.", None), ("Dop grijs", None)])
def test_only_a_row_of_titles_is_mended(line, titles):
    """"grijs" in a description is one letter away from "Prijs"."""
    assert list_scan._row_of_titles(line.split()) == (titles.split() if titles else None)


def test_a_grey_article_makes_no_row_of_titles(tmp_path, held, ocr):
    rows = [[f"KM-{i:04d}", "Dop grijs voor art. 1200" if i == 4 else "Dop wit voor buis 1200", f"{money(i, 1.03):.2f}"] for i in N]
    text = pdf_list(tmp_path / "text.pdf", ["Artikelnummer", "Omschrijving", "Nettoprijs"], rows, xs=(50, 170, 420))
    for path in (text, scanned(tmp_path / "l.pdf", text)):
        _, note, state = view(path, held, tmp_path)
        assert len(state["eligible"]) == 12, note


@pytest.mark.parametrize("dpi", [100, 300])
def test_a_photo_at_another_resolution_gives_no_number_of_the_next_column(tmp_path, held, ocr, dpi):
    """The price of one article is "op aanvraag" and the column beside it holds the stock. At 100 dots per inch the page was half as large, and so
    were the distances that part two cells."""
    rows = [[f"KM-{i:04d}", "op aanvraag" if i == 3 else f"{money(i, 1.03):.2f}", "12"] for i in N]
    text = pdf_list(tmp_path / "text.pdf", ["Artikelnummer", "Nettoprijs", "Voorraad"], rows, xs=(50, 200, 300))
    [page] = drawn(text, .2)
    page.resize((round(page.width * dpi / 200), round(page.height * dpi / 200))).save(tmp_path / "l.png", dpi=(dpi, dpi))
    _, note, state = view(tmp_path / "l.png", held, tmp_path)
    offered = {code: row[1] for code, row in state["eligible"].items()}
    assert offered == {f"E{i}": f"{money(i, 1.03):.2f}" for i in N if i != 3}, note


# --- two readings ---

@pytest.mark.parametrize("first", [False, True], ids=["second wrong", "first wrong"])
def test_a_price_read_in_two_ways_is_never_offered_and_both_are_named(tmp_path, held, ocr, monkeypatch, first):
    path = scanned(tmp_path / "l.pdf", paper(tmp_path / "text.pdf", ONE))                  # article 5: 15.45
    misreading(monkeypatch, {"15.45": "16.45"}, first)
    table, note, state = view(path, held, tmp_path)
    assert "E5" not in state["eligible"] and len(state["eligible"]) == 11
    row = next(cells for cells, code in zip(table["data"], state["row_codes"]) if code == "E5")
    assert row[4] == f"Twee keer gelezen, niet gelijk: {'16.45 / 15.45' if first else '15.45 / 16.45'} · p. 1"
    assert "**1 regel van de scan is niet zeker gelezen.** De assistent biedt hem niet aan: neem hem over van het papier." in note
    assert "**Te controleren** 1." in note


def test_an_amount_in_another_column_of_the_row_counts_as_well(tmp_path, held, ocr, monkeypatch):
    path = scanned(tmp_path / "l.pdf", paper(tmp_path / "text.pdf", LEVELS))
    misreading(monkeypatch, {f"{money(4, LEVELS['Brons']):.2f}": "99.99"})
    _, _, state = view(path, held, tmp_path, cols={"price": "Goud"})
    assert "E4" not in state["eligible"] and len(state["eligible"]) == 11


def test_a_code_read_in_two_ways_is_no_new_article_and_the_article_is_not_called_missing(tmp_path, held, ocr, monkeypatch):
    path = scanned(tmp_path / "l.pdf", paper(tmp_path / "text.pdf", ONE))
    misreading(monkeypatch, {"KM-0005": "KM-0095"}, first=True)
    table, note, state = view(path, held, tmp_path)
    assert "E5" not in state["eligible"] and len(state["eligible"]) == 11
    assert not any(task["kind"] == "new" for task in state["checks"].values())
    assert "**Niet op de prijslijst** 0 · **Niet in de Exact-export** 0" in note
    assert any(cells[0] == "KM-0095" and "Twee keer gelezen, niet gelijk" in cells[4] for cells in table["data"])


def table(folder: Path, titles: list, rows: list, xs: tuple, name: str = "l.pdf") -> Path:
    return scanned(folder / name, pdf_list(folder / "text.pdf", titles, rows, xs=xs))


@pytest.mark.parametrize("wrong", [{"20+": "200+"}, {"20+": "2O+"}])
def test_a_quantity_read_in_two_ways_holds_its_article(tmp_path, held, ocr, monkeypatch, wrong):
    rows = [[f"KM-{i:04d}", f"{q}+", f"{money(i, k):.2f}"] for i in N for q, k in ((1, 1.2), (20 if i == 3 else 10, 1.03))]
    path = table(tmp_path, ["Artikelnummer", "Aantal", "Nettoprijs"], rows, (50, 180, 300))
    misreading(monkeypatch, wrong, first=True)
    state = r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl", settings=ON, options=pp.ListOptions(quantity_column="Aantal", at_quantity="50"))[2]
    assert set(state["eligible"]) == {f"E{i}" for i in N if i != 3}


@pytest.mark.parametrize("wrong", [{"01-07-2028": "01-07-2023"}, {"GBP": "EUR"}])
def test_a_day_or_a_currency_read_in_two_ways_holds_its_article(tmp_path, held, ocr, monkeypatch, wrong):
    rows = [[f"KM-{i:04d}", f"{money(i, 1.03):.2f}", *(("GBP", "01-07-2028") if i == 5 else ("EUR", "01-01-2026"))] for i in N]
    path = table(tmp_path, ["Artikelnummer", "Nettoprijs", "Valuta", "Geldig vanaf"], rows, (50, 180, 280, 380))
    misreading(monkeypatch, wrong, first=True)
    _, note, state = view(path, held, tmp_path)
    assert "E5" not in state["eligible"] and len(state["eligible"]) == 11 and "1 regel van de scan is niet zeker gelezen" in note


def test_a_price_whose_code_was_not_read_holds_the_articles_beside_it_in_a_list_by_quantity(tmp_path, held, ocr, monkeypatch):
    """Of KM-0005 the row for 10 lost its code in both readings: the price for 1 is not the one that counts at 10."""
    rows = [[f"KM-{i:04d}" if (i, q) != (5, 10) else "KM-9995", str(q), f"{money(i, k):.2f}"] for i in N for q, k in ((1, 1.2), (10, 1.03))]
    path = table(tmp_path, ["Artikelnummer", "Aantal", "Nettoprijs"], rows, (50, 180, 300))
    engine = ocr_text._engine()

    class Stained:
        def read(self, image):
            reading = engine.read(image)
            return reading._replace(segments=[one for one in reading.segments if "9995" not in one.text])
    monkeypatch.setattr(ocr_text, "_engine", Stained)
    table_, note, state = r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl", settings=ON,
                                         options=pp.ListOptions(quantity_column="Aantal", at_quantity="10"))
    assert set(state["eligible"]) == {f"E{i}" for i in N if i not in (5, 6)}
    assert "1 regel met een bedrag op de scan is niet als artikel gelezen" in note and any("Regel ernaast niet gelezen" in str(row) for row in state["table"]["data"])


@pytest.mark.parametrize("shown", ["{:.4f}", "{:.0f}"])
def test_a_line_left_out_counts_whatever_the_decimals_of_its_price(tmp_path, held, ocr, monkeypatch, shown):
    rows = [[f"KM-{i:04d}" if i != 5 else "KM-9995", shown.format(PAID[i] * 1.0371 + 100)] for i in N]
    path = table(tmp_path, ["Artikelnummer", "Nettoprijs"], rows, (50, 260))
    engine = ocr_text._engine()

    class Stained:
        def read(self, image):
            reading = engine.read(image)
            return reading._replace(segments=[one for one in reading.segments if "9995" not in one.text])
    monkeypatch.setattr(ocr_text, "_engine", Stained)
    _, note, _ = view(path, held, tmp_path)
    assert "1 regel met een bedrag op de scan is niet als artikel gelezen" in note


def test_a_title_that_the_readings_do_not_read_alike_is_named(tmp_path, held, ocr, monkeypatch):
    path = table(tmp_path, ["Artikelnummer", "Nettoprijs", "Opmerking"], [[f"KM-{i:04d}", f"{money(i, 1.03):.2f}", "Uit voorraad"] for i in N], (50, 180, 300))
    assert "kolomtitels" not in view(path, held, tmp_path)[1]
    list_scan._MADE.clear()
    monkeypatch.setattr(list_scan, "_COPIES", None)
    misreading(monkeypatch, {"Opmerking": "0pmenking"})
    note = view(path, held, tmp_path)[1]
    assert "niet dezelfde kolomtitels" in note and "Opmerking" in note and "0pmenking" in note


def test_a_list_with_the_name_of_a_second_reading_is_read_as_any_other(tmp_path, held, ocr):
    path = scanned(tmp_path / "second.pdf", paper(tmp_path / "text.pdf", ONE))
    _, note, state = view(path, held, tmp_path)
    assert len(state["eligible"]) == 12, note
    assert list_scan.made(path).copy != list_scan.made(path).second


def test_a_line_that_the_text_recognition_was_unsure_of_is_not_offered(tmp_path, held, ocr, monkeypatch):
    path = scanned(tmp_path / "l.pdf", paper(tmp_path / "text.pdf", ONE))
    engine = ocr_text._engine()

    class Unsure:
        def read(self, image):
            reading = engine.read(image)
            return reading._replace(segments=[one._replace(score=.7) if "15.45" in one.text else one for one in reading.segments])
    monkeypatch.setattr(ocr_text, "_engine", Unsure)
    table, _, state = view(path, held, tmp_path)
    assert "E5" not in state["eligible"] and len(state["eligible"]) == 11
    assert any("Onduidelijk op de scan" in cells[4] for cells in table["data"])


def test_a_price_with_its_sign_is_compared_and_a_point_for_a_comma_is_no_difference(tmp_path, held, ocr, monkeypatch):
    rows = [[f"KM-{i:04d}", f"€ {money(i, 1.03):.2f}".replace(".", ",")] for i in N]
    path = scanned(tmp_path / "l.pdf", pdf_list(tmp_path / "text.pdf", ["Artikelnummer", "Nettoprijs"], rows, xs=(50, 260)))
    misreading(monkeypatch, {"15,45": "15.45", "16,48": "18,48"})
    _, _, state = view(path, held, tmp_path)
    assert "E5" in state["eligible"] and "E6" not in state["eligible"] and len(state["eligible"]) == 11


# --- a list of which some pages are pictures, and what the tab says before the press ---

def with_cover(path: Path, covers: int = 1) -> Path:
    """A PDF whose prices are text, behind pages that are pictures."""
    book = canvas.Canvas(str(path))
    picture = path.with_suffix(".png")
    Image.new("RGB", (1240, 1754), "white").save(picture)
    for _ in range(covers):
        book.drawImage(str(picture), 0, 0, 595, 842)
        book.showPage()
    for y, row in enumerate([("Artikelnummer", "Prijs"), *((f"KM-{i:04d}", f"{money(i, 1.03):.2f}") for i in N)]):
        book.drawString(50, 780 - 20 * y, row[0])
        book.drawString(250, 780 - 20 * y, row[1])
    book.save()
    return path


@pytest.mark.parametrize("covers, ahead, said", [
    (1, "1 van de 2 pagina's is een afbeelding. Klik op Bekijken: het lezen duurt tot een minuut.", "**Pagina 1 is een afbeelding**, twee keer gelezen"),
    (3, "3 van de 4 pagina's zijn een afbeelding. Klik op Bekijken: het lezen duurt tot een minuut per afbeelding.",
     "**Pagina's 1, 2, 3 zijn afbeeldingen**, twee keer gelezen")])
def test_a_list_with_text_behind_a_cover_that_is_a_picture_is_not_called_a_scan(tmp_path, madeup_out, covers, ahead, said):
    page, d, clock = pricelist_page(tmp_path, madeup_out, scan_reading=True)
    filed(page, tmp_path, "S01", rows=[[f"KM-{i:04d}", "Lager", f"{PAID[i]},00"] for i in N])
    clock.later(1)
    tab = Tab(page, d, clock, with_cover(tmp_path / "l.pdf", covers))
    tab.choose_file()
    assert tab.note == ahead
    tab.view()
    assert len(tab.viewed["eligible"]) == 12 and tab.note.startswith("Gelezen op deze pc, zonder AI. " + said) and "Dit is een scan" not in tab.note


def test_a_scan_that_will_not_be_read_says_so_before_the_press(tmp_path, madeup_out):
    page, d, clock = pricelist_page(tmp_path, madeup_out, scan_reading=False)
    picture = tmp_path / "l.png"
    Image.new("RGB", (1240, 1754), "white").save(picture)
    tab = Tab(page, d, clock, picture)
    tab.choose_file()
    assert "Zet bij Instellingen, Extra functies de functie Gescande documenten lezen aan" in tab.note


# --- what a mark on the paper hides ---

SIDE = 200 / 72                                  # the pixels of a point


def marked(path: Path, sheet: Path, *boxes, fill: int = 255) -> Path:
    """The page of the PDF `sheet` as a scan, with each of the boxes (x from, x to, the line of the text, in points) filled: white as worn print, dark as a stain."""
    from PIL import ImageDraw

    [page] = drawn(sheet, 0)
    for x0, x1, y in boxes:
        ImageDraw.Draw(page).rectangle((x0 * SIDE, (page.height / SIDE - y - 11) * SIDE, x1 * SIDE, (page.height / SIDE - y + 4) * SIDE), fill=fill)
    page.save(path, resolution=200, quality=80)
    return path


def width(text: str) -> float:
    from reportlab.pdfbase.pdfmetrics import stringWidth

    return stringWidth(text, "Helvetica", 11)


def lined(path: Path, titles: list, rows: list, xs: tuple, above: tuple = (), under: str = "") -> Path:
    """A list in type of 11 points with 20 points between its lines: the titles at 720, the lines `above` them from 800 down, and the line `under`."""
    from reportlab.pdfgen import canvas

    page = canvas.Canvas(str(path))
    page.setFont("Helvetica", 11)
    lines = [*((800 - 20 * n, [text], xs) for n, text in enumerate(above)), (720, titles, xs), *((700 - 20 * n, row, xs) for n, row in enumerate(rows))]
    for y, words, places in [*lines, *([(680 - 20 * len(rows), [under], xs)] if under else [])]:
        for x, text in zip(places, words):
            page.drawString(x, y, text)
    page.save()
    return path


@pytest.mark.parametrize("read, hidden", [("Prijs", "Zilver"), ("Brutoprijs", "Nettoprijs"), ("Prijs", "Per"), ("Prs", "Zilver"), ("Prs", "Per")])
def test_a_column_whose_title_is_hidden_leaves_a_question(tmp_path, held, ocr, read, hidden):
    """On Windows this page is drawn with other letters, and there the text recognition reads "Prijs" as "Prs". The question then names the column
    so, and the choice of it gives the same prices."""
    rows = [[f"KM-{i:04d}", "Slang", f"{money(i, 1.06):.2f}", "100" if hidden == "Per" else f"{money(i, 1.03):.2f}"] for i in N]
    text = lined(tmp_path / "text.pdf", ["Artikelnummer", "Omschrijving", read, hidden], rows, (50, 200, 330, 430))
    path = marked(tmp_path / "l.pdf", text, (425, 435 + width(hidden), 720), fill=90)
    with pytest.raises(price_tiers.ColumnAsked):
        view(path, held, tmp_path)
    asked = price_tiers.asked(path, pp.ListOptions(), {"price": ""}, held["Kmart"])
    [column] = asked.columns
    assert column.name in (read, "Prs" if read == "Prijs" else read) and asked.untitled == 1
    assert len(view(path, held, tmp_path, cols={"price": column.name})[2]["eligible"]) == 12


@pytest.mark.parametrize("line, wrong, what", [
    ("Alle prijzen in USD", {"USD": "USO"}, "de valuta"), ("Prijzen per 100 stuks", {"per 100": "per 1OO"}, "het aantal waarvoor een prijs geldt"),
    ("Geldig vanaf 01-03-2028", {"01-03-2028": "O1-O3-2O28"}, "de eerste of de laatste dag"), ("Op deze prijzen geldt 20% korting", {"20%": "2O%"}, "een korting"),
    ("Alle prijzen inclusief 21% btw", {"inclusief": "lnclusiel"}, "de btw")])
@pytest.mark.parametrize("first", [True, False], ids=["first wrong", "second wrong"])
def test_a_line_above_the_table_read_in_two_ways_holds_every_price(tmp_path, held, ocr, monkeypatch, line, wrong, what, first):
    rows = [[f"KM-{i:04d}", f"{money(i, 1.03):.2f}"] for i in N]
    path = scanned(tmp_path / "l.pdf", lined(tmp_path / "text.pdf", ["Artikelnummer", "Nettoprijs"], rows, (50, 300), above=("Prijslijst 2027", line)))
    misreading(monkeypatch, wrong, first)
    _, note, state = view(path, held, tmp_path)
    assert not state["eligible"] and f"**De twee lezingen zeggen niet hetzelfde over {what}.**" in note


def test_a_line_that_says_nothing_of_the_prices_can_be_read_in_two_ways(tmp_path, held, ocr, monkeypatch):
    rows = [[f"KM-{i:04d}", f"{money(i, 1.03):.2f}"] for i in N]
    text = lined(tmp_path / "text.pdf", ["Artikelnummer", "Nettoprijs"], rows, (50, 300), above=("Prijslijst 2027", "Telefoon 010 234 56 78"), under="Kamer van Koophandel 12345678")
    misreading(monkeypatch, {"234": "284", "12345678": "12845678", "Prijslijst": "Prijslljst"})
    assert len(view(scanned(tmp_path / "l.pdf", text), held, tmp_path)[2]["eligible"]) == 12


@pytest.mark.parametrize("gone", [("KM-000", "KM-0005"), ("", "KM-")], ids=["last sign", "first signs"])
def test_a_damaged_code_in_a_list_by_quantity_holds_its_article(tmp_path, held, ocr, gone):
    """Of KM-0005 the row for 10 is read as "KM-000": the price for 1 is not the one that counts at 10."""
    lines = [(i, q, k) for i in N if i < 11 for q, k in ((1, 1.2), (10, 1.1), (100, 1.03))]
    rows = [[f"KM-{i:04d}", str(q), f"{money(i, k):.2f}"] for i, q, k in lines]
    text = lined(tmp_path / "text.pdf", ["Artikelnummer", "Vanaf aantal", "Nettoprijs"], rows, (50, 200, 350))
    path = marked(tmp_path / "l.pdf", text, (50 + width(gone[0]) + .2, 53 + width(gone[1]), 700 - 20 * lines.index((5, 10, 1.1))))
    state = r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl", settings=ON, options=pp.ListOptions(quantity_column="Vanaf aantal", at_quantity="10"))[2]
    assert "E5" not in state["eligible"] and {f"E{i}" for i in (1, 2, 3, 8, 9, 10)} <= set(state["eligible"])


def test_a_damaged_code_is_no_new_article_and_its_article_is_not_called_missing(tmp_path, held, ocr):
    """Both readings read "KM-000" where a mark hides the end of KM-0008: nothing to enter in Exact, and no price to ask the supplier for."""
    text = lined(tmp_path / "text.pdf", ["Artikelnummer", "Nettoprijs"], [[f"KM-{i:04d}", f"{money(i, 1.03):.2f}"] for i in N], (50, 300))
    path = marked(tmp_path / "l.pdf", text, (50.2 + width("KM-000"), 53 + width("KM-0008"), 700 - 20 * 7))
    table, _, state = view(path, held, tmp_path)
    assert set(state["eligible"]) == {f"E{i}" for i in N if i != 8} and state["checks"] == {}
    [listed], [exact] = [[row for row in table["data"] if row[0].startswith(start)] for start in ("KM-000", "E8")]
    assert "lijkt op E8" in listed[4] and "staat mogelijk op de lijst als KM-000 (p. 1)" in exact[4]


def test_a_damaged_code_is_paired_with_each_article_off_the_list_that_it_can_be():
    refs = {f"E{i}": (f"E{i}", f"KM-{i:04d}", "", "") for i in (7, 8, 12)}
    rows = {"KM-000": [("KM-000", None, "", "2", {}, False)], "E12": [("E12", None, "", "3", {}, False)]}
    looks, may = r.loose_pairs(refs, rows, True, True, (2, 3))
    assert looks["KM-000"][1] == "E7 / KM-0007 of E8 / KM-0008" and may == {"E7": "KM-000 (p. 2)", "E8": "KM-000 (p. 2)"}
    assert r.loose_pairs(refs, rows, True, True) == ({}, {})                  # a list whose text is printed text holds the code as it is


def test_an_article_that_exact_does_not_hold_leaves_its_neighbours_alone(tmp_path, held, ocr):
    """KM-0055 is a new article with its own three rows, between two that Exact holds."""
    lines = [(i, q, k) for i in (1, 2, 3, 55, 4, 5, 6) for q, k in ((1, 1.2), (10, 1.1), (100, 1.03))]
    rows = [[f"KM-{i:04d}", str(q), f"{money(min(i, 12), k):.2f}"] for i, q, k in lines]
    path = scanned(tmp_path / "l.pdf", lined(tmp_path / "text.pdf", ["Artikelnummer", "Vanaf aantal", "Nettoprijs"], rows, (50, 200, 350)))
    state = r.inspect_list(path, "Kmart", held, {}, tmp_path, NOW, "nl", settings=ON, options=pp.ListOptions(quantity_column="Vanaf aantal", at_quantity="10"))[2]
    assert set(state["eligible"]) == {f"E{i}" for i in range(1, 7)}


def behind(path: Path, *texts: Path) -> Path:
    """The pages of PDFs with text behind a cover that is a picture."""
    cover = path.with_name("cover.pdf")
    Image.new("RGB", (1240, 1754), "white").save(cover, resolution=150)
    out, books = pdfium.PdfDocument.new(), [pdfium.PdfDocument(str(one)) for one in (cover, *texts)]
    for book in books:
        out.import_pages(book)
    out.save(str(path))
    for book in (out, *books):
        book.close()
    return path


STEPS = ((1, 1.4), (10, 1.2), (100, 1.03))
BY_QUANTITY = ["Artikelnummer", "Vanaf aantal", "Nettoprijs"]


def at(path: Path, held, root: Path, quantity: str):
    """The view of a list with a row for each quantity, at `quantity`."""
    return r.inspect_list(path, "Kmart", held, {}, root, NOW, "nl", settings=ON, options=pp.ListOptions(quantity_column="Vanaf aantal", at_quantity=quantity))


def test_a_text_page_behind_a_picture_is_read_as_the_text_it_is(tmp_path, held, ocr):
    """The item code stands on the first row of an article only: the rows for 10 and 100 belong to it, as in the same text without the cover."""
    rows = [[f"KM-{i:04d}" if q == 1 else "", str(q), f"{money(i, k):.2f}"] for i in range(1, 9) for q, k in STEPS]
    text = lined(tmp_path / "text.pdf", BY_QUANTITY, rows, (50, 200, 350))
    state = at(behind(tmp_path / "l.pdf", text), held, tmp_path, "100")[2]
    assert {code: row[1] for code, row in state["eligible"].items()} == {f"E{i}": f"{money(i, 1.03):.2f}" for i in range(1, 9)}


def test_a_text_table_behind_a_picture_goes_on_without_titles(tmp_path, held, ocr):
    def page(name, numbers, titles, top):
        from reportlab.pdfgen import canvas
        sheet = canvas.Canvas(str(tmp_path / name))
        sheet.setFont("Helvetica", 11)
        for n, row in enumerate([*([titles] if titles else []), *((f"KM-{i:04d}", f"{money(i, 1.03):.2f}") for i in numbers)]):
            for x, word in zip((50, 300), row):
                sheet.drawString(x, top - 20 * n, word)
        sheet.save()
        return tmp_path / name
    path = behind(tmp_path / "l.pdf", page("a.pdf", range(1, 7), ("Artikelnummer", "Nettoprijs"), 720), page("b.pdf", range(7, 13), None, 820))
    assert set(view(path, held, tmp_path)[2]["eligible"]) == {f"E{i}" for i in N}


def damaged(folder: Path, codes: dict, tiers, gone: set, keep: int) -> Path:
    """A scanned list with a row for each quantity (`tiers` gives those of an article): on the rows (article, quantity) in `gone` a mark leaves the
    first `keep` signs of the item code."""
    lines = [(i, q, k) for i in codes for q, k in tiers(i)]
    text = lined(folder / "text.pdf", BY_QUANTITY, [[codes[i], str(q), f"{money(i, k):.2f}"] for i, q, k in lines], (50, 200, 350))
    return marked(folder / "l.pdf", text, *[(50.3 + width(codes[i][:keep]), 53 + width(codes[i]), 700 - 20 * n) for n, (i, q, _) in enumerate(lines) if (i, q) in gone])


@pytest.mark.parametrize("codes, tiers, gone, keep, asked, wrong", [
    ({8: "KM-8", 9: "KM-9", 10: "KM-10", 11: "KM-11", 12: "KM-12", 1: "KM-1"}, lambda i: STEPS, {(10, 10)}, 4, "10", "E10"),
    ({i: f"KM-{i:04d}" for i in range(1, 11)}, lambda i: STEPS, {(5, 100), (6, 1), (6, 10), (6, 100), (7, 1)}, 6, "100", "E5"),
    ({i: f"KM-{i:04d}" for i in range(1, 11)}, lambda i: STEPS if i == 5 else STEPS[:2], {(5, 100)}, 6, "100", "E5")],
    ids=["it is another article", "five rows under each other", "an article with a row more"])
def test_a_damaged_code_never_gives_the_price_of_another_quantity(tmp_path, ocr, codes, tiers, gone, keep, asked, wrong):
    held = world(tmp_path, [f"E{i};{code};{PAID[i]},00;EUR;ST" for i, code in codes.items()])
    state = at(damaged(tmp_path, codes, tiers, gone, keep), held, tmp_path, asked)[2]
    right = {f"E{i}": f"{money(i, [k for q, k in tiers(i) if q <= int(asked)][-1]):.2f}" for i in codes}
    assert wrong not in state["eligible"] and {code: row[1] for code, row in state["eligible"].items()}.items() <= right.items()
    assert len(state["eligible"]) >= len(codes) - 3


def test_a_code_on_a_scan_that_can_be_the_rest_of_another_article_is_not_offered(tmp_path, ocr):
    """KM-1 is no longer on the list, and a mark hides the last sign of KM-10: the row reads KM-1."""
    held = world(tmp_path, [f"E{i};KM-{i};{PAID[i]},00;EUR;ST" for i in N])
    listed = [i for i in N if i != 1]
    text = lined(tmp_path / "text.pdf", ["Artikelnummer", "Nettoprijs"], [[f"KM-{i}", f"{money(i, 1.03):.2f}"] for i in listed], (50, 300))
    path = marked(tmp_path / "l.pdf", text, (50.3 + width("KM-1"), 53 + width("KM-10"), 700 - 20 * listed.index(10)))
    table, note, state = view(path, held, tmp_path)
    assert set(state["eligible"]) == {f"E{i}" for i in listed if i != 10}
    [row] = [row for row in table["data"] if "KM-1" in row[0].split(" / ") or row[0].startswith("E1 ")]
    assert "Kan ook E10 / KM-10 zijn" in " ".join(map(str, row)) and "**1 regel van de scan is niet zeker gelezen.**" in note
    assert set(view(text, held, tmp_path)[2]["eligible"]) == {f"E{i}" for i in listed}      # in printed text the code is what it says


def test_a_line_whose_code_was_not_read_is_no_row_of_the_article_that_its_description_names(tmp_path, held, ocr):
    lines = [(i, q, k) for i in range(1, 9) for q, k in ((1, 1.4), (10, 1.03))]
    rows = [[f"KM-{i:04d}", "vervangt KM-0004" if i == 5 else "Slang", str(q), f"{money(i, k):.2f}"] for i, q, k in lines]
    text = lined(tmp_path / "text.pdf", ["Artikelnummer", "Omschrijving", "Vanaf aantal", "Nettoprijs"], rows, (50, 160, 300, 420))
    path = marked(tmp_path / "l.pdf", text, (46, 53 + width("KM-0005"), 700 - 20 * lines.index((5, 10, 1.03))))
    _, note, state = at(path, held, tmp_path, "10")
    assert "E5" not in state["eligible"] and "**1 regel met een bedrag op de scan is niet als artikel gelezen.**" in note
    assert {f"E{i}" for i in (1, 2, 3, 7, 8)} <= set(state["eligible"])


@pytest.mark.parametrize("on_paper", [False, True], ids=["text", "scan"])
def test_the_second_word_of_a_code_belongs_to_it(tmp_path, ocr, on_paper):
    """Most codes have two words, and the list has 6207 2RS but not 6207."""
    codes = dict(zip(N, ("6204", "6204 2RS", "6204 ZZ", "6205", "6205 2RS", "6205 ZZ", "6206", "6206 2RS", "6206 ZZ", "6207 2RS", "6208 2RS", "6207")))
    held = world(tmp_path, [f"E{i};{code};{PAID[i]},00;EUR;ST" for i, code in codes.items()])
    listed = [i for i in N if i not in (7, 12)]
    path = lined(tmp_path / "text.pdf", ["Artikelnummer", "Nettoprijs"], [[codes[i], f"{money(i, 1.03):.2f}"] for i in listed], (50, 300))
    state = view(scanned(tmp_path / "l.pdf", path) if on_paper else path, held, tmp_path)[2]
    assert {code: row[1] for code, row in state["eligible"].items()} == {f"E{i}": f"{money(i, 1.03):.2f}" for i in listed}


@pytest.mark.parametrize("shown", ["15", "15.4"])
def test_a_price_whose_end_is_hidden_is_not_offered(tmp_path, held, ocr, shown):
    """Both readings read 15.45 as 15 or as 15.4: they are the same, and not the price."""
    whole = f"{money(5, 1.03):.2f}"
    rows = [[f"KM-{i:04d}", f"{money(i, 1.03):.2f}"] for i in N]
    path = marked(tmp_path / "l.pdf", lined(tmp_path / "text.pdf", ["Artikelnummer", "Nettoprijs"], rows, (50, 300)), (300 + width(whole[:len(shown)]) + .2, 303 + width(whole), 700 - 20 * 4))
    table_, _, state = view(path, held, tmp_path)
    assert set(state["eligible"]) == {f"E{i}" for i in N if i != 5}
    assert any("Onduidelijk op de scan" in str(row) for row in table_["data"])


@pytest.mark.parametrize("word", ["Grijs", "grijs", "Prime"])
def test_a_word_of_its_own_is_no_title_read_wrong(word):
    assert list_scan.title_of(word) == word


# --- a scan that is not read ---

def test_a_scan_is_not_read_with_the_function_off_and_the_sentence_says_where_to_turn_it_on(tmp_path, held, monkeypatch):
    engine = forbid(monkeypatch)
    path = scanned(tmp_path / "l.pdf", paper(tmp_path / "text.pdf", ONE))
    with pytest.raises(LookupError) as refused:
        view(path, held, tmp_path, SETTINGS)
    assert str(refused.value) == ("Deze prijslijst is een scan. Zet bij Instellingen, Extra functies de functie Gescande documenten lezen aan, of " + TEXT_INSTEAD)
    monkeypatch.setattr(ocr_text, "installed", lambda: False)
    with pytest.raises(LookupError, match="op deze pc ontbreekt de tekstherkenning. Vraag de leverancier"):
        view(path, held, tmp_path)
    assert engine.reads == 0


def test_a_scan_of_too_many_pages_and_one_that_fails_say_what_to_do(tmp_path, held, monkeypatch):
    engine = forbid(monkeypatch)
    path = scanned(tmp_path / "l.pdf", paper(tmp_path / "text.pdf", ONE))
    with pytest.raises(LookupError, match=re.escape("De scan kon niet worden gelezen. Scan de lijst opnieuw, recht en scherp, of ")):
        view(path, held, tmp_path)
    assert engine.reads == 1
    broken = tmp_path / "broken.jpg"
    broken.write_bytes(b"no picture")
    with pytest.raises(LookupError, match="De scan kon niet worden gelezen"):
        view(broken, held, tmp_path)
    monkeypatch.setattr(ocr_text, "MAX_PICTURE_PAGES", 1)
    two = scanned(tmp_path / "two.pdf", tmp_path / "text.pdf", tmp_path / "text.pdf")
    with pytest.raises(LookupError, match="een scan van 2 pagina's. De assistent leest er hoogstens 1: splits het bestand"):
        view(two, held, tmp_path)
    assert engine.reads == 1


def test_a_list_with_text_pages_is_read_by_those_when_its_scanned_page_cannot_be(tmp_path, held, monkeypatch):
    engine = forbid(monkeypatch)
    _, note, state = view(mixed(tmp_path), held, tmp_path, SETTINGS)
    assert len(state["eligible"]) == 6 and "1 pagina niet gelezen. De vergelijking is onvolledig." in note and "scan" not in note
    assert engine.reads == 0


def test_a_text_list_and_a_sheet_start_no_text_recognition(tmp_path, held, monkeypatch):
    engine = forbid(monkeypatch)
    _, note, state = view(paper(tmp_path / "text.pdf", ONE), held, tmp_path)
    assert len(state["eligible"]) == 12 and note.startswith("Gelezen op deze pc, zonder AI.") and engine.reads == 0
    assert list_scan.make(tmp_path / "list.xlsx", ON, tmp_path) is None


def test_a_picture_goes_to_no_service(tmp_path, held, ocr, monkeypatch):
    def asked(*_):
        raise AssertionError("a service was asked for a picture")
    monkeypatch.setattr(r, "choose_reader", asked)
    _, _, state = view(scanned(tmp_path / "l.png", paper(tmp_path / "text.pdf", ONE)), held, tmp_path)
    assert len(state["eligible"]) == 12


def test_a_scan_that_the_guard_keeps_from_the_service_still_says_that_it_is_a_scan(tmp_path, held, ocr, monkeypatch):
    """The test mode with an AI service: the guard sends made-up files of the package only, so the scan is read on this PC."""
    from aid.readers.llm_client import ReaderError

    class Guarded:
        name, not_made_up = "service", "not made up"

        def complete(self, request):
            raise ReaderError(self.not_made_up)
    monkeypatch.setattr(r, "choose_reader", lambda *_: Guarded())
    _, note, state = view(scanned(tmp_path / "l.pdf", paper(tmp_path / "text.pdf", ONE)), held, tmp_path)
    assert len(state["eligible"]) == 12
    assert note.startswith("Dit is een scan, twee keer gelezen met tekstherkenning op deze pc, zonder AI. **Vergelijk elke prijs die u kiest met het "
                           "papier.** De AI-dienst van de proefstand leest alleen verzonnen documenten.")


# --- on the tab ---

@pytest.fixture
def tab(tmp_path, madeup_out, ocr):
    page, d, clock = pricelist_page(tmp_path, madeup_out, scan_reading=True)
    filed(page, tmp_path, "S01", rows=[[f"KM-{i:04d}", "Lager", f"{PAID[i]},00"] for i in N])
    clock.later(1)
    return Tab(page, d, clock, tmp_path / "none.xlsx")


def test_choosing_a_scan_reads_nothing_yet_and_says_how_long_the_view_takes(tab, tmp_path, monkeypatch):
    engine = forbid(monkeypatch)
    printed = paper(tmp_path / "text.pdf", LEVELS)
    tab.choose_file(scanned(tmp_path / "l.pdf", printed, printed))
    assert tab.note == "Dit is een scan van 2 pagina's. Klik op Bekijken: het lezen duurt tot een minuut per pagina."
    tab.choose_file(scanned(tmp_path / "l.jpg", printed))
    assert tab.note == "Dit is een scan. Klik op Bekijken: het lezen duurt tot een minuut." and tab.asked("tier") == {}
    assert engine.reads == 0


def test_a_scan_with_levels_asks_after_view_and_its_prices_go_on_the_list(tab, tmp_path):
    tab.choose_file(scanned(tmp_path / "l.pdf", paper(tmp_path / "text.pdf", LEVELS)))
    tab.view()
    assert tab.note.startswith("**Kies eerst welke prijskolom voor u geldt.**") and tab.viewed is None
    assert (tab.asked("tier")["label"], tab.texts("tier")) == (ASKED, OFFERS)
    tab.answer("Zilver")
    assert len(tab.viewed["eligible"]) == 12 and tab.note.startswith("Dit is een scan, twee keer gelezen")
    assert tab.carry_out(["KM-0002", "KM-0003"]) == "2 prijswijzigingen staan op de lijst In Exact invoeren."


def test_the_list_is_read_once_for_the_view_and_the_press(tab, tmp_path, monkeypatch):
    tab.choose_file(scanned(tmp_path / "l.pdf", paper(tmp_path / "text.pdf", ONE)))
    tab.view()
    assert len(tab.viewed["eligible"]) == 12
    engine = forbid(monkeypatch)
    tab.carry_out(["KM-0002"])
    tab.view()
    assert engine.reads == 0


def test_a_scan_without_a_table_that_can_be_read_says_to_scan_it_again(tab, tmp_path):
    letter = pdf_list(tmp_path / "text.pdf", ["Geachte heer, mevrouw,"], [["Hierbij onze nieuwe prijzen."]])
    tab.choose_file(scanned(tmp_path / "l.pdf", letter))
    tab.view()
    assert tab.note.startswith("De scan kon niet worden gelezen. Scan de lijst opnieuw, recht en scherp") and tab.viewed is None


def test_a_scan_with_the_function_off_says_so_at_the_view(tab, tmp_path, monkeypatch):
    monkeypatch.setattr(ocr_text, "installed", lambda: False)
    tab.choose_file(scanned(tmp_path / "l.pdf", paper(tmp_path / "text.pdf", ONE)))
    tab.view()
    assert tab.note.startswith("Deze prijslijst is een scan, en op deze pc ontbreekt de tekstherkenning.") and tab.viewed is None
