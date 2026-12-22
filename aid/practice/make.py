"""The practice documents of the optional steps for scans and for documents left to the buyer: made-up confirmations as scans and
photos in many forms (scans/), made-up confirmations in packs with their purchase orders (packs/), made-up confirmations that state
two or more order lines on one line with their purchase orders (combined/), made-up confirmations that print a line total and no unit
price, or a transport charge with no quantity and no unit, with their purchase orders (amounts/), and the scans that the safety nets
of a whole scan are tried on (nets/), each folder with its expected reading in expected.csv.

    python -m aid.practice.make

The scans are made from the made-up confirmations of aid/madeup/out, which this module reads and never changes: MU01 (three
lines, Dutch), MU04 (32 lines over two pages, German) and MU10 (two lines, German). Each is rendered as paper would be scanned or
photographed: sharp, turned a quarter turn, slanted 2 degrees, blurred, photographed (slanted, a shadow, noise, specks, a poor
JPEG, stored sideways with an orientation tag), over two pages, with a text head and a picture table, cut off at the bottom, a
packing slip, one page of text and one of picture, a picture under a copier's text layer with one wrong digit, a large phone
photo, and a page cropped close under its last line, which is not cut off. The packs are new made-up orders 2531NN of suppliers S31
to S39, each with a confirmation that states its lines in boxes: the pack size in a column, in the description or in a sentence above
the table; none; two sizes for one article; four and a half boxes; a price per box that does not divide into an exact price per
piece; an amount that disagrees; and a converted price that differs from the order's.

The combined lines are made-up orders 253110 to 253118 of suppliers S40 to S48 (the order number is 2531 and the supplier's number less
30), each with a confirmation in the made-up Dutch table layout that the template parser reads, in which a supplier "verdicht", that is,
states the lines of one article on one line: the sum of two order lines that agrees in everything (c01); one whose delivery date is later
than the date of the second order line only (c02); one whose price differs from both order lines (c03); a part of the quantity, which is
not the sum (c04); two order lines of one article at different prices (c05); a second line of the confirmation with the same article
(c06); two order lines of the same quantity (c07); three order lines (c08); and a combined line beside a line that is none (c09).

The amounts are made-up orders 253120 to 253126 of suppliers S50 to S56 (the order number is 2531 and the supplier's number less 30). The
confirmations of the first four print a line total and no unit price: a total that is the order's price times the quantity, one a line at
a price per 100 among them (a01); one total that is one cent beside it, next to one that is right (a02); a scan of a confirmation with
totals that are right (a03), read by text recognition; and a total that stands on a row of its own under the line, which is none of the
line's own (a04). The last three print a transport charge, a row with a position, the words "Transportkosten" and an amount and no
quantity and no unit, against an order whose free-text line for transport (item code INK) is of one piece (t01), of two pieces (t02) and of
one piece at another price than the charge's (t03).

The nets are the three cases in which the whole case of a scan goes to the buyer besides a page cut off at its edge
(aid/readers/scan_nets.py): a dark scan (n01), which is MU01 with its whole grey scale squeezed into the darkest quarter, grain over it and a
poor JPEG, so that text recognition reads most of the lines of the page at a confidence below the threshold; a scan whose lines add up to the
total it prints (n02, order 253130 of supplier S60, which no net holds back) and one whose lines do not reach its total (n03, order 253131 of
supplier S61, whose total is 50,00 above the sum of its three line amounts), each a table with a column for the amount of every line and a
total row under it; and a photo of MU01 that lies upside down and slanted by 37 degrees more (n04), an angle that no half turn gives back and
that the slant of text recognition, at most 15 degrees, does not straighten.

expected.csv holds one row per line of each confirmation, as the aid should end with scan_reading, pack_size_conversion, combined_lines
and proven_by_amounts on: file, class, po_number, to_buyer (yes or no), reason (in words, only for yes), item_code, quantity, unit, price,
date, each value in the normal form of aid/schema.py and, for a line in packs that converts, in the purchase order's unit; for a line that
prints a total only, the order's price when the total proves it, and none when it does not; for a charge that is given the order line's
quantity and unit, those. A packing slip has its own class. Nothing in these documents is real: S numbers, KM codes, made-up orders, and the addresses of example.com.

The files are the same at every run, except the bytes of a JPEG, which differ between builds of the picture library: every
random choice uses its own seeded generator, and the PDFs are written in reportlab's invariant mode.
"""
import csv
import io
import random
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from aid.madeup.generate import (BOLD, BODY, CONFIRMATION_WORDS, PO_COLUMNS, REGULAR, TABLE_NL_COLUMNS, DocumentLine, PoLine, Row, Text,
                                 _columns, _draw, _fit, _table_pages, load_specs, pdf_bytes)

HERE = Path(__file__).parent
SCANS, PACKS, COMBINED, AMOUNTS, NETS = HERE / "scans", HERE / "packs", HERE / "combined", HERE / "amounts", HERE / "nets"
MADEUP = HERE.parent / "madeup"
COLUMNS = ["file", "class", "po_number", "to_buyer", "reason", "item_code", "quantity", "unit", "price", "date"]
DPI = 200                                        # the resolution of a scan
ORIENTATION = 0x0112                             # the EXIF tag that says how a photo is to be turned to stand upright
CUT_AT = 0.247                                   # the cut-off scan keeps this part of the page from the top: line 3 of MU01 is lost
LOW_AT = 0.311                                   # the scan cropped under its last line keeps this part: line 3 of MU01 stands low on its page,
                                                 # with 40 points of paper under it, and is on it whole
DARK_RANGE = (20, 60)                            # the dark scan keeps the grey scale of the page between these levels of 255: ink at 20, paper at 60
DARK_GRAIN = 8.0                                 # the sigma of the grain laid over it, in grey levels
DARK_QUALITY = 8                                 # the JPEG quality of its picture: as poor as an underexposed photograph is compressed
TURNED_BY = 217                                  # the degrees, counter-clockwise, that the page of the photo lies at: upside down (180) and 37 more


def expected(folder: Path) -> list[dict[str, str]]:
    """The rows of expected.csv of a practice folder."""
    with open(Path(folder) / "expected.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# --- pictures of paper ---

def _rendered(pdf: Path | bytes, dpi: int = DPI) -> list[Image.Image]:
    """Each page of a PDF rendered at `dpi` in grey."""
    document = pdfium.PdfDocument(pdf if isinstance(pdf, bytes) else str(pdf))
    try:
        return [document[index].render(scale=dpi / 72).to_pil().convert("L") for index in range(len(document))]
    finally:
        document.close()


def _jpeg(image: Image.Image, quality: int = 70) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=quality)
    return buffer.getvalue()


def _picture_pdf(images: list[Image.Image], title: str, quality: int = 70) -> bytes:
    """A PDF of pictures only, one per page, each page of the picture's size at DPI: the scan has no text layer."""
    buffer = io.BytesIO()
    canvas = Canvas(buffer, invariant=1)
    canvas.setTitle(title)
    for image in images:
        size = (image.width * 72 / DPI, image.height * 72 / DPI)
        canvas.setPageSize(size)
        canvas.drawImage(ImageReader(io.BytesIO(_jpeg(image, quality))), 0, 0, width=size[0], height=size[1])
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def _slanted(image: Image.Image, degrees: float, fill: int = 255) -> Image.Image:
    return image.rotate(degrees, resample=Image.Resampling.BICUBIC, fillcolor=fill)


def _shadow(image: Image.Image) -> Image.Image:
    """A shadow that darkens the page from its left edge to 75 percent at its right edge."""
    ramp = Image.linear_gradient("L").rotate(90, expand=True).resize(image.size)          # white at the left, black at the right
    shade = ramp.point(lambda value: 255 - value * 64 // 255)
    return Image.composite(image, Image.new("L", image.size, 0), shade)


def _noise(image: Image.Image, seed: int, sigma: float = 12.0) -> Image.Image:
    """Grain from a seeded tile of 128 by 128 pixels, laid over the page."""
    generator = random.Random(seed)
    tile = Image.new("L", (128, 128))
    tile.putdata([max(0, min(255, round(128 + generator.gauss(0, sigma)))) for _ in range(128 * 128)])
    grain = Image.new("L", image.size)
    for x in range(0, image.width, 128):
        for y in range(0, image.height, 128):
            grain.paste(tile, (x, y))
    return Image.blend(image, grain, 0.15)


def _specks(image: Image.Image, seed: int, count: int = 60) -> Image.Image:
    """Small dark specks at seeded places, as dust on a scanner's glass."""
    generator, speckled = random.Random(seed), image.copy()
    draw = ImageDraw.Draw(speckled)
    for _ in range(count):
        x, y, r = generator.randrange(image.width), generator.randrange(image.height), generator.randrange(1, 4)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=generator.randrange(30, 90))
    return speckled


def _photo(image: Image.Image, seed: int) -> Image.Image:
    """A page as a phone photographs it: slanted 3 degrees on a grey table, a shadow, grain and specks."""
    return _specks(_noise(_shadow(_slanted(image, 3, fill=200)), seed), seed)


def _save_photo(image: Image.Image, path: Path, quality: int, sideways: bool) -> None:
    """A photo as a JPEG; stored sideways with the orientation tag 6 (turn it a quarter clockwise to see it upright) when asked."""
    exif = Image.Exif()
    if sideways:
        image, exif[ORIENTATION] = image.rotate(90, expand=True), 6
    else:
        exif[ORIENTATION] = 1
    image.save(path, format="JPEG", quality=quality, exif=exif)


# --- pages with text and pictures ---

def _words(pdf: Path) -> list[list[dict]]:
    """The words of each page of a PDF with their places and sizes."""
    with pdfplumber.open(pdf) as document:
        return [page.extract_words(extra_attrs=["size", "fontname"]) for page in document.pages]


def _write_words(canvas: Canvas, words: list[dict], height: float, invisible: bool = False) -> None:
    """Write words at the places they had, as visible or as invisible text (render mode 3, a copier's text layer)."""
    for word in words:
        text = canvas.beginText()
        if invisible:
            text.setTextRenderMode(3)
        text.setFont(BOLD if "Bold" in word["fontname"] else REGULAR, word["size"])
        text.setTextOrigin(word["x0"], height - word["bottom"] + word["size"] * 0.2)
        text.textOut(word["text"])
        canvas.drawText(text)


def _head_text_table_picture(pdf: Path, title: str) -> bytes:
    """Page 1 of the PDF with its head as text and everything from its row of column titles down as a picture."""
    words, picture = _words(pdf)[0], _rendered(pdf)[0]
    table_top = min(word["top"] for word in words if word["text"] in ("Pos", "Artikel")) - 4
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=A4, invariant=1)
    canvas.setTitle(title)
    _write_words(canvas, [word for word in words if word["bottom"] < table_top], A4[1])
    crop = picture.crop((0, round(table_top * DPI / 72), picture.width, picture.height))
    canvas.drawImage(ImageReader(io.BytesIO(_jpeg(crop))), 0, 0, width=A4[0], height=A4[1] - table_top)
    canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def _text_page_and_picture_page(pdf: Path, title: str) -> bytes:
    """Page 1 of the PDF as text, page 2 as a picture: a file whose second page was scanned."""
    words, pictures = _words(pdf), _rendered(pdf)
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=A4, invariant=1)
    canvas.setTitle(title)
    _write_words(canvas, words[0], A4[1])
    canvas.showPage()
    canvas.drawImage(ImageReader(io.BytesIO(_jpeg(pictures[1]))), 0, 0, width=A4[0], height=A4[1])
    canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def _copier_layer(pdf: Path, title: str, code: str, wrong: tuple[str, str]) -> bytes:
    """The picture of page 1 under a copier's own text layer: the page's words as invisible text, the word wrong[0] on the row of
    the item code `code` written as wrong[1], as a copier's OCR can misread one digit."""
    words, picture = _words(pdf)[0], _rendered(pdf)[0]
    row = next(word["top"] for word in words if word["text"] == code)
    layer = [dict(word, text=wrong[1]) if word["text"] == wrong[0] and abs(word["top"] - row) < 2 else word for word in words]
    assert layer != words, "the wrong digit must replace a word"
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=A4, invariant=1)
    canvas.setTitle(title)
    canvas.drawImage(ImageReader(io.BytesIO(_jpeg(picture))), 0, 0, width=A4[0], height=A4[1])
    _write_words(canvas, layer, A4[1], invisible=True)
    canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def _packing_slip(spec) -> bytes:
    """A made-up packing slip of supplier S01 for order 250101, as text; it is scanned by the caller."""
    rows = [Row([Text(0, spec.po.supplier, BOLD, 14)]), Row([Text(0, "Pakbon", BOLD, 12)]),
            Row([Text(0, f"Uw inkooporder {spec.po.po_number}")]), Row([Text(0, "Datum: 23-10-2026")])]
    columns = _columns(("Pos", "line_id", 30), ("Artikel", "item_code", 80), ("Omschrijving", "description", 200), ("Aantal", "quantity", 50),
                       ("Eenheid", "unit", 50))
    titles = Row([Text(c.x, _fit(c.title, c.width, BOLD)) for c in columns], gap=10, rule=True)
    lines = [Row([Text(columns[0].x, line.line_id), Text(columns[1].x, line.item_code), Text(columns[2].x, line.description),
                  Text(columns[3].x, line.quantity), Text(columns[4].x, "st")]) for line in spec.confirmation.lines]
    return pdf_bytes([rows + [titles] + lines], "S01 pakbon")


# --- the scans ---

def _spec_rows(file: str, spec, to_buyer: dict[str, str] | None = None, doc_class: str = "confirmation") -> list[list[str]]:
    """The expected rows of a document made from a made-up case: one per line of its confirmation, to_buyer giving the reason
    of each line that goes to the buyer by its line id."""
    to_buyer = to_buyer or {}
    rows = []
    for line in spec.confirmation.lines:
        reason = to_buyer.get(line.line_id, "")
        rows.append([file, doc_class, spec.po.po_number, "yes" if reason else "no", reason, line.item_code, line.quantity, line.unit or "",
                     "" if doc_class == "packing_slip" else line.unit_price or "", "" if doc_class == "packing_slip" else line.delivery_date or ""])
    return rows


def make_scans(out: Path) -> list[str]:
    """Write the scans and their expected.csv into `out`; the names of the files written."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    specs = {spec.case_id: spec for spec in load_specs(MADEUP / "spec")}
    mu01, mu04, mu10 = (MADEUP / "out" / f"{case}_conf.pdf" for case in ("MU01", "MU04", "MU10"))
    page01, page10 = _rendered(mu01)[0], _rendered(mu10)[0]
    rows: list[list[str]] = []
    written: list[str] = []

    def pdf(name: str, data: bytes, case: str, to_buyer: dict[str, str] | None = None) -> None:
        (out / name).write_bytes(data)
        written.append(name)
        rows.extend(_spec_rows(name, specs[case], to_buyer))

    pdf("s01_sharp_MU01.pdf", _picture_pdf([page01], "s01"), "MU01")
    pdf("s02_quarter_MU01.pdf", _picture_pdf([page01.rotate(90, expand=True)], "s02"), "MU01")
    pdf("s03_slant_MU10.pdf", _picture_pdf([_slanted(page10, 2)], "s03"), "MU10")
    pdf("s04_blurred_MU01.pdf", _picture_pdf([page01.filter(ImageFilter.GaussianBlur(1.6))], "s04"), "MU01")
    _save_photo(_photo(_rendered(mu10, 250)[0], 5), out / "s05_photo_MU10.jpg", quality=35, sideways=True)
    written.append("s05_photo_MU10.jpg")
    rows.extend(_spec_rows("s05_photo_MU10.jpg", specs["MU10"]))
    pdf("s06_two_pages_MU04.pdf", _picture_pdf(_rendered(mu04), "s06"), "MU04")
    pdf("s07_head_text_MU01.pdf", _head_text_table_picture(mu01, "s07"), "MU01")
    cut = page01.crop((0, 0, page01.width, round(page01.height * CUT_AT)))
    pdf("s08_cut_MU01.pdf", _picture_pdf([cut], "s08"), "MU01", {"3": "the scan is cut off: line 3 is not on it"})
    slip = _picture_pdf(_rendered(_packing_slip(specs["MU01"])), "s09")
    (out / "s09_packing_slip_S01.pdf").write_bytes(slip)
    written.append("s09_packing_slip_S01.pdf")
    rows.extend(_spec_rows("s09_packing_slip_S01.pdf", specs["MU01"], doc_class="packing_slip"))
    pdf("s10_text_and_scan_MU04.pdf", _text_page_and_picture_page(mu04, "s10"), "MU04")
    pdf("s11_copier_layer_MU01.pdf", _copier_layer(mu01, "s11", "KM-1002", ("12,50", "12,58")), "MU01")
    _save_photo(_photo(_rendered(mu01, 366)[0], 12), out / "s12_phone_photo_MU01.jpg", quality=30, sideways=False)
    written.append("s12_phone_photo_MU01.jpg")
    rows.extend(_spec_rows("s12_phone_photo_MU01.jpg", specs["MU01"]))
    low = page01.crop((0, 0, page01.width, round(page01.height * LOW_AT)))
    pdf("s13_low_last_line_MU01.pdf", _picture_pdf([low], "s13"), "MU01")
    _write_expected(out, rows)
    return sorted(written + ["expected.csv"])


# --- the packs ---

@dataclass(frozen=True)
class PackLine:
    """A line of a made-up order in pieces and the line of its confirmation in packs."""
    item_code: str
    description: str
    po_quantity: str                             # pieces, normal form
    po_price: str                                # per piece, normal form
    quantity: str                                # as printed on the confirmation
    unit: str                                    # as printed
    price: str                                   # as printed, per pack
    pack: str = ""                               # the pack size column, as printed
    amount: str = ""                             # the line amount column, as printed


@dataclass(frozen=True)
class PackCase:
    name: str
    po_number: str
    supplier: str
    lines: tuple[PackLine, ...]
    sentence: str = ""                           # a sentence above the table that states the pack size for every line
    expect: tuple[tuple[str, ...], ...] = field(default_factory=tuple)    # per line: to_buyer, reason, quantity, unit, price


PACK_CASES = (
    PackCase("p01_column", "253101", "S31", (PackLine("KM-3101", "Bout M8 x 30", "100", "2.00", "4", "box", "50,00", "1 BOX = 25 PCS"),),
             expect=(("no", "", "100", "pc", "2.00"),)),
    PackCase("p02_description", "253102", "S32", (PackLine("KM-3102", "Moer M8, doos à 25 st", "100", "2.00", "4", "doos", "50,00"),),
             expect=(("no", "", "100", "pc", "2.00"),)),
    PackCase("p03_sentence", "253103", "S33", (PackLine("KM-3103", "Ring M8", "100", "2.00", "4", "doos", "50,00"),),
             sentence="Verpakt per doos van 25 st.", expect=(("no", "", "100", "pc", "2.00"),)),
    PackCase("p04_none", "253104", "S34", (PackLine("KM-3104", "Bout M10 x 40", "100", "2.00", "4", "box", "50,00"),),
             expect=(("yes", "the pack size is printed nowhere: unknown unit conversion", "4", "box", "50.00"),)),
    PackCase("p05_two_sizes", "253105", "S35", (PackLine("KM-3105", "Plug 1/2 inch", "100", "2.00", "2", "box", "50,00", "1 BOX = 25 PCS"),
                                                PackLine("KM-3105", "Plug 1/2 inch", "100", "2.00", "2", "box", "40,00", "1 BOX = 20 PCS")),
             expect=(("yes", "two pack sizes for one article: the pack size is in doubt", "2", "box", "50.00"),
                     ("yes", "two pack sizes for one article: the pack size is in doubt", "2", "box", "40.00"))),
    PackCase("p06_half_box", "253106", "S36", (PackLine("KM-3106", "Klem 20 mm", "100", "2.00", "4,5", "box", "50,00", "1 BOX = 25 PCS"),),
             expect=(("yes", "4,5 boxes of 25 is no whole number of pieces", "4.5", "box", "50.00"),)),
    PackCase("p07_not_exact", "253107", "S37", (PackLine("KM-3107", "Koppeling 3/8", "30", "16.67", "10", "box", "50,00", "1 BOX = 3 PCS"),),
             expect=(("yes", "50,00 for 3 pieces is no exact price per piece", "10", "box", "50.00"),)),
    PackCase("p08_amount", "253108", "S38", (PackLine("KM-3108", "Pakking DN25", "100", "2.00", "100", "box", "50,00", "1 BOX = 25 PCS", "200,00"),),
             expect=(("yes", "the line amount disagrees with the quantity in boxes: the pack size is in doubt", "100", "box", "50.00"),)),
    PackCase("p09_differs", "253109", "S39", (PackLine("KM-3109", "Slangklem 32 mm", "100", "2.00", "4", "box", "52,50", "1 BOX = 25 PCS"),),
             expect=(("yes", "the price differs: 2,10 per piece against 2,00", "100", "pc", "2.10"),)),
)
DATE, DAY = "2026-11-16", "16-11-2026"


def _po_pdf(case: PackCase) -> bytes:
    """The made-up order in the made-up PO layout, one line per article in pieces."""
    lines, seen = [], set()
    for line in case.lines:
        if line.item_code not in seen:
            seen.add(line.item_code)
            lines.append(PoLine(line_id=str(len(lines) + 1), item_code=line.item_code, description=line.description.split(",")[0],
                                quantity=line.po_quantity, unit="pc", unit_price=line.po_price, price_basis="1", delivery_date=DATE))
    header = [Row([Text(0, f"Inkooporder {case.po_number}", BOLD, 14)]), Row([Text(0, "Versie 1")]), Row([Text(0, "Datum 19-10-2026")]),
              Row([Text(0, f"Leverancier: {case.supplier}")]), Row([Text(0, "Levering: DAP Rotterdam")]), Row([Text(0, "Valuta: EUR")])]
    return pdf_bytes(_table_pages(header, PO_COLUMNS, lines, "nl"), f"{case.po_number} inkooporder")


def _confirmation_pdf(case: PackCase) -> bytes:
    """The confirmation in packs: the head as the made-up Dutch confirmations have it, a sentence when the case has one, and a
    table with a column for the pack size or the amount only when a line prints one."""
    words = CONFIRMATION_WORDS["nl"]
    header = [Row([Text(0, case.supplier, BOLD, 14)]), Row([Text(0, words["title"], BOLD, 12)]),
              Row([Text(0, f"{words['po']} {case.po_number}")]), Row([Text(0, f"{words['date']} 21-10-2026")]),
              Row([Text(0, f"{words['currency']} EUR")]), Row([Text(0, f"{words['incoterm']} DAP Rotterdam")])]
    if case.sentence:
        header.append(Row([Text(0, case.sentence)], gap=6))
    specs = [("Pos", "pos", 24), ("Artikel", "code", 52), ("Omschrijving", "description", 0), ("Aantal", "quantity", 36), ("Eenheid", "unit", 44),
             ("Prijs", "price", 46)]
    if any(line.pack for line in case.lines):
        specs.append(("Verpakking", "pack", 84))
    if any(line.amount for line in case.lines):
        specs.append(("Bedrag", "amount", 50))
    specs.append(("Leverdatum", "date", 58))
    width = 495 - sum(w for _, _, w in specs)
    columns = _columns(*[(title, key, w or width) for title, key, w in specs])
    titles = Row([Text(c.x, _fit(c.title, c.width, BOLD)) for c in columns], gap=10, rule=True)
    rows = []
    for number, line in enumerate(case.lines, 1):
        cells = {"pos": str(number), "code": line.item_code, "description": line.description, "quantity": line.quantity, "unit": line.unit,
                 "price": line.price, "pack": line.pack, "amount": line.amount, "date": DAY}
        rows.append(Row([Text(c.x, _fit(cells[c.field], c.width)) for c in columns if cells[c.field]]))
    return pdf_bytes([header + [titles] + rows], f"{case.po_number} orderbevestiging")


def make_packs(out: Path) -> list[str]:
    """Write the orders and confirmations in packs and their expected.csv into `out`; the names of the files written."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    written, rows = [], []
    for case in PACK_CASES:
        name = f"{case.name}.pdf"
        (out / f"po_{case.po_number}.pdf").write_bytes(_po_pdf(case))
        (out / name).write_bytes(_confirmation_pdf(case))
        written += [f"po_{case.po_number}.pdf", name]
        for line, (to_buyer, reason, quantity, unit, price) in zip(case.lines, case.expect, strict=True):
            rows.append([name, "confirmation", case.po_number, to_buyer, reason, line.item_code, quantity, unit, price, DATE])
    _write_expected(out, rows)
    return sorted(written + ["expected.csv"])


# --- the combined lines ---

LATE = "2026-12-21"                              # five weeks after DATE: later than any lead time of the practice suppliers
PRICE = "12.50"                                  # the price per piece of the practice article, normal form


@dataclass(frozen=True)
class CombinedCase:
    """A made-up order whose lines state one article twice or more, and the confirmation of it in which the supplier "verdicht": states
    the lines of an article on one line. The order lines are numbered from 1 (PoLine), in pieces and per one; so are the lines of the
    confirmation (DocumentLine). expect has for each line of the confirmation whether it goes to the buyer, as the aid should end with
    combined_lines on, and why in words."""
    name: str
    po_number: str
    supplier: str
    order: tuple[PoLine, ...]
    confirmed: tuple[DocumentLine, ...]
    expect: tuple[tuple[str, str], ...]


def _order(*articles: tuple[str, str, tuple[tuple[str, str, str], ...]]) -> tuple[PoLine, ...]:
    """The lines of a made-up order in pieces, per one, numbered from 1 in the order given: for each article its item code, its
    description and its lines, each a quantity, a price per piece and a delivery day."""
    lines: list[PoLine] = []
    for code, description, rows in articles:
        for quantity, price, day in rows:
            lines.append(PoLine(line_id=str(len(lines) + 1), item_code=code, description=description, quantity=quantity, unit="pc",
                                unit_price=price, price_basis="1", delivery_date=day))
    return tuple(lines)


def _confirmed(*rows: tuple[str, str, str, str, str]) -> tuple[DocumentLine, ...]:
    """The lines of a made-up confirmation in pieces, per one, numbered from 1: each a code, a description, a quantity, a price per
    piece and a delivery day."""
    return tuple(DocumentLine(line_id=str(number), item_code=code, description=description, quantity=quantity, unit="pc",
                              unit_price=price, price_basis="1", delivery_date=day)
                 for number, (code, description, quantity, price, day) in enumerate(rows, 1))


_VALVE, _CHECK, _FILTER, _PUMP = "Kogelkraan DN25", "Terugslagklep DN20", "Filter 3/4 inch", "Pomp 230 V"
COMBINED_CASES = (
    CombinedCase("c01_matches", "253110", "S40", _order(("KM-3110", _VALVE, (("10", PRICE, DATE), ("20", PRICE, DATE)))),
                 _confirmed(("KM-3110", _VALVE, "30", PRICE, DATE)), expect=(("no", ""),)),
    CombinedCase("c02_late_for_line_2", "253111", "S41", _order(("KM-3111", _CHECK, (("10", PRICE, LATE), ("20", PRICE, DATE)))),
                 _confirmed(("KM-3111", _CHECK, "30", PRICE, LATE)),
                 expect=(("yes", "the delivery date 21-12-2026 is later than the 16-11-2026 of order line 2 and is that of order line 1"),)),
    CombinedCase("c03_price_differs", "253112", "S42", _order(("KM-3112", _FILTER, (("10", PRICE, DATE), ("20", PRICE, DATE)))),
                 _confirmed(("KM-3112", _FILTER, "30", "13.50", DATE)),
                 expect=(("yes", "the price 13,50 differs from the 12,50 of both order lines"),)),
    CombinedCase("c04_partial_quantity", "253113", "S43", _order(("KM-3113", _PUMP, (("10", PRICE, DATE), ("20", PRICE, DATE)))),
                 _confirmed(("KM-3113", _PUMP, "25", PRICE, DATE)),
                 expect=(("yes", "25 is not the sum of the quantities of the order lines, 10 and 20: the line is not split and its match is "
                                 "uncertain"),)),
    CombinedCase("c05_prices_differ_on_the_order", "253114", "S44", _order(("KM-3114", _VALVE, (("10", PRICE, DATE), ("20", "11.90", DATE)))),
                 _confirmed(("KM-3114", _VALVE, "30", PRICE, DATE)),
                 expect=(("yes", "the order lines differ in price, 12,50 and 11,90: the line is not split and its match is uncertain"),)),
    CombinedCase("c06_second_line_same_article", "253115", "S45", _order(("KM-3115", _CHECK, (("10", PRICE, DATE), ("20", PRICE, DATE)))),
                 _confirmed(("KM-3115", _CHECK, "30", PRICE, DATE), ("KM-3115", _CHECK, "5", PRICE, DATE)),
                 expect=(("yes", "a second line of the confirmation carries the same article: the lines are not split and their match is "
                                 "uncertain"),) * 2),
    CombinedCase("c07_equal_quantities", "253116", "S46", _order(("KM-3116", _FILTER, (("15", PRICE, DATE), ("15", PRICE, DATE)))),
                 _confirmed(("KM-3116", _FILTER, "30", PRICE, DATE)), expect=(("no", ""),)),
    CombinedCase("c08_three_order_lines", "253117", "S47", _order(("KM-3117", _PUMP, (("10", PRICE, DATE), ("20", PRICE, DATE),
                                                                                       ("30", PRICE, DATE)))),
                 _confirmed(("KM-3117", _PUMP, "60", PRICE, DATE)), expect=(("no", ""),)),
    CombinedCase("c09_beside_a_plain_line", "253118", "S48", _order(("KM-3118", _VALVE, (("10", PRICE, DATE), ("20", PRICE, DATE))),
                                                                    ("KM-3178", "Pakking DN25", (("5", "3.20", DATE),))),
                 _confirmed(("KM-3118", _VALVE, "30", PRICE, DATE), ("KM-3178", "Pakking DN25", "5", "3.20", DATE)),
                 expect=(("no", ""), ("no", ""))),
)


def _combined_po_pdf(case: CombinedCase) -> bytes:
    """The made-up order in the made-up PO layout, with the lines of the case as they are, one article on several lines."""
    header = [Row([Text(0, f"Inkooporder {case.po_number}", BOLD, 14)]), Row([Text(0, "Versie 1")]), Row([Text(0, "Datum 19-10-2026")]),
              Row([Text(0, f"Leverancier: {case.supplier}")]), Row([Text(0, "Levering: DAP Rotterdam")]), Row([Text(0, "Valuta: EUR")])]
    return pdf_bytes(_table_pages(header, PO_COLUMNS, list(case.order), "nl"), f"{case.po_number} inkooporder")


def _combined_confirmation_pdf(case: CombinedCase) -> bytes:
    """The confirmation in the made-up Dutch table layout, which the template parser of the aid reads (aid/readers/templates/table_nl.json)."""
    words = CONFIRMATION_WORDS["nl"]
    header = [Row([Text(0, case.supplier, BOLD, 14)]), Row([Text(0, words["title"], BOLD, 12)]),
              Row([Text(0, f"{words['po']} {case.po_number}")]), Row([Text(0, f"{words['date']} 21-10-2026")]),
              Row([Text(0, f"{words['currency']} EUR")]), Row([Text(0, f"{words['incoterm']} DAP Rotterdam")])]
    return pdf_bytes(_table_pages(header, TABLE_NL_COLUMNS, list(case.confirmed), "nl"), f"{case.po_number} orderbevestiging")


def make_combined(out: Path) -> list[str]:
    """Write the orders and confirmations of the combined lines and their expected.csv into `out`; the names of the files written."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    written, rows = [], []
    for case in COMBINED_CASES:
        name = f"{case.name}.pdf"
        (out / f"po_{case.po_number}.pdf").write_bytes(_combined_po_pdf(case))
        (out / name).write_bytes(_combined_confirmation_pdf(case))
        written += [f"po_{case.po_number}.pdf", name]
        for line, (to_buyer, reason) in zip(case.confirmed, case.expect, strict=True):
            rows.append([name, "confirmation", case.po_number, to_buyer, reason, line.item_code, line.quantity, line.unit, line.unit_price,
                         line.delivery_date])
    _write_expected(out, rows)
    return sorted(written + ["expected.csv"])


# --- the amounts: a price proven by its line total, and a transport charge ---

@dataclass(frozen=True)
class Ordered:
    """A line of a made-up order for the amounts, with the attributes of an order line of aid.madeup.generate (which refuses the item code
    INK of a free-text line), so that its table is drawn by the same code. In pieces and per one unless it says otherwise."""
    line_id: str
    item_code: str
    description: str
    quantity: str
    unit_price: str
    price_basis: str = "1"
    unit: str = "pc"
    delivery_date: str = DATE


@dataclass(frozen=True)
class Shown:
    """A row of a confirmation as printed: the text of each cell, "" where the row prints none. `under` is the words of a row of its own
    under it, such as a line total that the supplier prints apart from the line."""
    pos: str
    code: str
    description: str
    quantity: str
    unit: str
    price: str
    total: str
    date: str
    under: str = ""


@dataclass(frozen=True)
class AmountsCase:
    """A made-up order and the confirmation of it. expect has for each row of the confirmation whether it goes to the buyer and why in
    words, and the quantity, unit and price the aid should end with, in normal form, as the aid should end with proven_by_amounts on."""
    name: str
    po_number: str
    supplier: str
    order: tuple[Ordered, ...]
    shown: tuple[Shown, ...]
    expect: tuple[tuple[str, str, str, str, str], ...]
    scan: bool = False


_FILTER = "Filter 3/4 inch"
_FREIGHT = "Transportkosten"
AMOUNTS_CASES = (
    AmountsCase("a01_total_equals", "253120", "S50",
                (Ordered("1", "KM-3120", "Kogelkraan DN25", "6", "27.90"), Ordered("2", "KM-3121", "Sluitring M8", "500", "4.50", "100")),
                (Shown("1", "KM-3120", "Kogelkraan DN25", "6", "st", "", "167,40", DAY), Shown("2", "KM-3121", "Sluitring M8", "500", "st", "", "22,50", DAY)),
                (("no", "", "6", "pc", "27.90"), ("no", "", "500", "pc", "4.50"))),
    AmountsCase("a02_one_cent_off", "253121", "S51",
                (Ordered("1", "KM-3122", "Terugslagklep DN20", "6", "27.90"), Ordered("2", "KM-3123", _FILTER, "4", "12.50")),
                (Shown("1", "KM-3122", "Terugslagklep DN20", "6", "st", "", "167,41", DAY), Shown("2", "KM-3123", _FILTER, "4", "st", "", "50,00", DAY)),
                (("yes", "the total 167,41 is not 6 x 27,90 = 167,40: the price is not proven, a total only", "6", "pc", ""),
                 ("no", "", "4", "pc", "12.50"))),
    AmountsCase("a03_scan", "253122", "S52",
                (Ordered("1", "KM-3124", "Pomp 230 V", "5", "84.20"), Ordered("2", "KM-3125", "Slangklem 32 mm", "8", "3.15")),
                (Shown("1", "KM-3124", "Pomp 230 V", "5", "st", "", "421,00", DAY), Shown("2", "KM-3125", "Slangklem 32 mm", "8", "st", "", "25,20", DAY)),
                (("no", "", "5", "pc", "84.20"), ("no", "", "8", "pc", "3.15")), scan=True),
    AmountsCase("a04_total_below", "253123", "S53", (Ordered("1", "KM-3126", "Manometer 0-10 bar", "4", "18.30"),),
                (Shown("1", "KM-3126", "Manometer 0-10 bar", "4", "st", "", "", DAY, under="Netto regelbedrag 73,20"),),
                (("yes", "no price on the document: the total 73,20 stands on a row of its own and not on the line", "4", "pc", ""),)),
    AmountsCase("t01_transport_of_one", "253124", "S54",
                (Ordered("1", "KM-3127", "Koppeling 3/8", "10", "12.50"), Ordered("2", "INK", _FREIGHT, "1", "45.00")),
                (Shown("1", "KM-3127", "Koppeling 3/8", "10", "st", "12,50", "", DAY), Shown("90", "", _FREIGHT, "", "", "45,00", "", DAY)),
                (("no", "", "10", "pc", "12.50"), ("no", "", "1", "pc", "45.00"))),
    AmountsCase("t02_transport_of_two", "253125", "S55",
                (Ordered("1", "KM-3128", "Slangklem 32 mm", "8", "3.15"), Ordered("2", "INK", _FREIGHT, "2", "22.50")),
                (Shown("1", "KM-3128", "Slangklem 32 mm", "8", "st", "3,15", "", DAY), Shown("90", "", _FREIGHT, "", "", "45,00", "", DAY)),
                (("no", "", "8", "pc", "3.15"),
                 ("yes", "the charge states no quantity and no unit and the order line is of 2 pieces: the aid does not guess for how much of "
                         "it the 45,00 is", "", "", "45.00"))),
    AmountsCase("t03_transport_price_differs", "253126", "S56",
                (Ordered("1", "KM-3129", "Pakking DN25", "5", "3.20"), Ordered("2", "INK", _FREIGHT, "1", "45.00")),
                (Shown("1", "KM-3129", "Pakking DN25", "5", "st", "3,20", "", DAY), Shown("90", "", _FREIGHT, "", "", "52,00", "", DAY)),
                (("no", "", "5", "pc", "3.20"), ("yes", "the price 52,00 differs from the 45,00 of the order line", "1", "pc", "52.00"))),
)


def _amounts_po_pdf(case: AmountsCase) -> bytes:
    """The made-up order in the made-up PO layout, one line each as the case gives them."""
    header = [Row([Text(0, f"Inkooporder {case.po_number}", BOLD, 14)]), Row([Text(0, "Versie 1")]), Row([Text(0, "Datum 19-10-2026")]),
              Row([Text(0, f"Leverancier: {case.supplier}")]), Row([Text(0, "Levering: DAP Rotterdam")]), Row([Text(0, "Valuta: EUR")])]
    return pdf_bytes(_table_pages(header, PO_COLUMNS, list(case.order), "nl"), f"{case.po_number} inkooporder")


def _amounts_confirmation_pdf(case: AmountsCase) -> bytes:
    """The confirmation: the head as the made-up Dutch confirmations have it and a table with a column for the line total or for the price
    only when a row prints one; a row under a line, where the case has one, holds words of its own."""
    words = CONFIRMATION_WORDS["nl"]
    header = [Row([Text(0, case.supplier, BOLD, 14)]), Row([Text(0, words["title"], BOLD, 12)]),
              Row([Text(0, f"{words['po']} {case.po_number}")]), Row([Text(0, f"{words['date']} 21-10-2026")]),
              Row([Text(0, f"{words['currency']} EUR")]), Row([Text(0, f"{words['incoterm']} DAP Rotterdam")])]
    specs = [("Pos", "pos", 25), ("Artikel", "code", 60), ("Omschrijving", "description", 0), ("Aantal", "quantity", 40), ("Eenheid", "unit", 45)]
    specs += [("Prijs", "price", 55)] * any(row.price for row in case.shown) + [("Totaal", "total", 60)] * any(row.total for row in case.shown)
    specs.append(("Leverdatum", "date", 62))
    width = 495 - sum(w for _, _, w in specs)
    columns = _columns(*[(title, key, w or width) for title, key, w in specs])
    titles = Row([Text(c.x, _fit(c.title, c.width, BOLD)) for c in columns], gap=10, rule=True)
    rows = []
    for row in case.shown:
        cells = {"pos": row.pos, "code": row.code, "description": row.description, "quantity": row.quantity, "unit": row.unit, "price": row.price,
                 "total": row.total, "date": row.date}
        rows.append(Row([Text(c.x, _fit(cells[c.field], c.width)) for c in columns if cells[c.field]]))
        if row.under:
            rows.append(Row([Text(columns[2].x, _fit(row.under, 495 - columns[2].x))]))
    return pdf_bytes([header + [titles] + rows], f"{case.po_number} orderbevestiging")


def make_amounts(out: Path) -> list[str]:
    """Write the orders and confirmations of the amounts and their expected.csv into `out`; the names of the files written. The
    confirmation of a case that is a scan is the picture of its page, with no text layer."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    written, rows = [], []
    for case in AMOUNTS_CASES:
        name = f"{case.name}.pdf"
        (out / f"po_{case.po_number}.pdf").write_bytes(_amounts_po_pdf(case))
        confirmation = _amounts_confirmation_pdf(case)
        (out / name).write_bytes(_picture_pdf(_rendered(confirmation)[:1], case.name[:3]) if case.scan else confirmation)
        written += [f"po_{case.po_number}.pdf", name]
        for row, (to_buyer, reason, quantity, unit, price) in zip(case.shown, case.expect, strict=True):
            rows.append([name, "confirmation", case.po_number, to_buyer, reason, row.code, quantity, unit, price, DATE])
    _write_expected(out, rows)
    return sorted(written + ["expected.csv"])


# --- the nets: a dark scan, a total that the lines of a scan do or do not reach, and a photo turned too far ---

def _grain(image: Image.Image, seed: int, sigma: float) -> Image.Image:
    """Grain added to a page: a seeded tile of 256 by 256 pixels, grey levels around 128 that differ from it by sigma on average, is laid
    over the page and added to it with 128 taken off, so that the grain makes the page neither lighter nor darker."""
    generator = random.Random(seed)
    tile = Image.new("L", (256, 256))
    tile.putdata([max(0, min(255, round(128 + generator.gauss(0, sigma)))) for _ in range(256 * 256)])
    grain = Image.new("L", image.size)
    for x in range(0, image.width, 256):
        for y in range(0, image.height, 256):
            grain.paste(tile, (x, y))
    return ImageChops.add(image, grain, scale=1, offset=-128)


def _dim(image: Image.Image, seed: int) -> Image.Image:
    """A page as an underexposed photograph has it: the whole grey scale of the page squeezed between the levels of DARK_RANGE, so that the
    ink is hardly darker than the paper and both are dark, and grain (DARK_GRAIN) over it."""
    low, high = DARK_RANGE
    return _grain(image.point(lambda value: low + (high - low) * value // 255), seed, DARK_GRAIN)


def _turned_photo(image: Image.Image, seed: int) -> Image.Image:
    """A page as a phone photographs it lying on a grey table upside down and slanted: turned TURNED_BY degrees counter-clockwise, the
    picture grown to hold the whole page, a shadow, grain and specks over it."""
    turned = image.rotate(TURNED_BY, expand=True, resample=Image.Resampling.BICUBIC, fillcolor=200)
    return _specks(_noise(_shadow(turned), seed), seed)


@dataclass(frozen=True)
class NetsLine:
    """A row of the confirmation of the nets as printed: the text of each cell, the amount being the amount of the line."""
    pos: str
    code: str
    description: str
    quantity: str
    unit: str
    price: str
    amount: str


@dataclass(frozen=True)
class NetsCase:
    """A made-up order and the confirmation of it as a scan: a table with the amount of each line and the total of the order under it.
    expect has for each row of the confirmation whether it goes to the buyer and why in words, as the aid should end with scan_reading on."""
    name: str
    po_number: str
    supplier: str
    order: tuple[Ordered, ...]
    shown: tuple[NetsLine, ...]
    total: str
    expect: tuple[tuple[str, str], ...]


DARK_REASON = "most lines of the page are read below the confidence threshold: the page cannot be trusted"
TURNED_REASON = f"the photo cannot be turned upright: its rows slope {TURNED_BY - 180} degrees"
NETS_CASES = (
    NetsCase("n02_total_reached", "253130", "S60",
             (Ordered("1", "KM-3130", "Kogelkraan DN25", "6", "27.90"), Ordered("2", "KM-3131", "Terugslagklep DN20", "4", "18.30"),
              Ordered("3", "KM-3132", "Slangklem 32 mm", "8", "3.15")),
             (NetsLine("1", "KM-3130", "Kogelkraan DN25", "6", "st", "27,90", "167,40"),
              NetsLine("2", "KM-3131", "Terugslagklep DN20", "4", "st", "18,30", "73,20"),
              NetsLine("3", "KM-3132", "Slangklem 32 mm", "8", "st", "3,15", "25,20")),
             "265,80", (("no", ""),) * 3),
    NetsCase("n03_total_not_reached", "253131", "S61",
             (Ordered("1", "KM-3133", "Pomp 230 V", "5", "84.20"), Ordered("2", "KM-3134", _FILTER, "4", "12.50"),
              Ordered("3", "KM-3135", "Pakking DN25", "5", "3.20")),
             (NetsLine("1", "KM-3133", "Pomp 230 V", "5", "st", "84,20", "421,00"), NetsLine("2", "KM-3134", _FILTER, "4", "st", "12,50", "50,00"),
              NetsLine("3", "KM-3135", "Pakking DN25", "5", "st", "3,20", "16,00")),
             "537,00", (("yes", "the lines add up to 487,00 and the scan prints a total of 537,00"),) * 3),
)


def _nets_confirmation_pdf(case: NetsCase) -> bytes:
    """The confirmation: the head as the made-up Dutch confirmations have it, a table with a column for the price and one for the amount of
    each line, and under it a row of its own with the word "Totaal" and the total of the order, in the column of the amounts."""
    words = CONFIRMATION_WORDS["nl"]
    header = [Row([Text(0, case.supplier, BOLD, 14)]), Row([Text(0, words["title"], BOLD, 12)]),
              Row([Text(0, f"{words['po']} {case.po_number}")]), Row([Text(0, f"{words['date']} 21-10-2026")]),
              Row([Text(0, f"{words['currency']} EUR")]), Row([Text(0, f"{words['incoterm']} DAP Rotterdam")])]
    specs = [("Pos", "pos", 25), ("Artikel", "code", 60), ("Omschrijving", "description", 0), ("Aantal", "quantity", 40), ("Eenheid", "unit", 45),
             ("Prijs", "price", 50), ("Bedrag", "amount", 60), ("Leverdatum", "date", 62)]
    width = 495 - sum(w for _, _, w in specs)
    columns = _columns(*[(title, key, w or width) for title, key, w in specs])
    titles = Row([Text(c.x, _fit(c.title, c.width, BOLD)) for c in columns], gap=10, rule=True)
    rows = []
    for shown in case.shown:
        cells = {"pos": shown.pos, "code": shown.code, "description": shown.description, "quantity": shown.quantity, "unit": shown.unit,
                 "price": shown.price, "amount": shown.amount, "date": DAY}
        rows.append(Row([Text(c.x, _fit(cells[c.field], c.width)) for c in columns if cells[c.field]]))
    amounts = next(c for c in columns if c.field == "amount")
    rows.append(Row([Text(columns[2].x, "Totaal", BOLD), Text(amounts.x, _fit(case.total, amounts.width, BOLD), BOLD)], gap=6))
    return pdf_bytes([header + [titles] + rows], f"{case.po_number} orderbevestiging")


def make_nets(out: Path) -> list[str]:
    """Write the dark scan, the two scans of a total and their orders, and the photo turned too far, with their expected.csv, into `out`;
    the names of the files written. The scans of the totals are the pictures of their pages, with no text layer."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    specs = {spec.case_id: spec for spec in load_specs(MADEUP / "spec")}
    mu01 = MADEUP / "out" / "MU01_conf.pdf"
    mu01_lines = [line.line_id for line in specs["MU01"].confirmation.lines]
    written: list[str] = []
    rows = []
    (out / "n01_dark_MU01.pdf").write_bytes(_picture_pdf([_dim(_rendered(mu01)[0], 1)], "n01", DARK_QUALITY))
    written.append("n01_dark_MU01.pdf")
    rows.extend(_spec_rows("n01_dark_MU01.pdf", specs["MU01"], dict.fromkeys(mu01_lines, DARK_REASON)))
    for case in NETS_CASES:
        name = f"{case.name}.pdf"
        (out / f"po_{case.po_number}.pdf").write_bytes(_amounts_po_pdf(case))
        (out / name).write_bytes(_picture_pdf(_rendered(_nets_confirmation_pdf(case))[:1], case.name[:3]))
        written += [f"po_{case.po_number}.pdf", name]
        for row, (to_buyer, reason) in zip(case.shown, case.expect, strict=True):
            rows.append([name, "confirmation", case.po_number, to_buyer, reason, row.code, row.quantity, "pc", row.price.replace(",", "."), DATE])
    _save_photo(_turned_photo(_rendered(mu01)[0], 21), out / "n04_turned_photo_MU01.jpg", quality=40, sideways=False)
    written.append("n04_turned_photo_MU01.jpg")
    rows.extend(_spec_rows("n04_turned_photo_MU01.jpg", specs["MU01"], dict.fromkeys(mu01_lines, TURNED_REASON)))
    _write_expected(out, rows)
    return sorted(written + ["expected.csv"])


def _write_expected(out: Path, rows: list[list[str]]) -> None:
    with open(out / "expected.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerows([COLUMNS, *rows])


if __name__ == "__main__":
    print(", ".join(make_scans(SCANS)))
    print(", ".join(make_packs(PACKS)))
    print(", ".join(make_combined(COMBINED)))
    print(", ".join(make_amounts(AMOUNTS)))
    print(", ".join(make_nets(NETS)))
