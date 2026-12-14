"""Tests of the practice documents of P31 (aid/practice): made-up confirmations as scans and photos in many forms, made-up
confirmations in packs with their purchase orders, made-up confirmations that state two or more order lines on one line with their
purchase orders, made-up confirmations that print a line total and no unit price or a transport charge with no quantity and no
unit, and the scans that the safety nets of a whole scan are tried on (a dark scan, a scan whose lines do not add up to its total and one
whose lines do, a photo turned too far), each with its expected reading in expected.csv. Nothing in them is real."""
import re
from decimal import Decimal
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageChops, ImageStat

from aid.practice.make import (AMOUNTS, AMOUNTS_CASES, COMBINED, COMBINED_CASES, NETS, NETS_CASES, PACK_CASES, PACKS, SCANS, expected,
                               make_amounts, make_combined, make_nets, make_packs, make_scans)
from aid.readers.pdf_text import extract_lines

DOCUMENTS = (".pdf", ".png", ".jpg")
COLUMNS = ["file", "class", "po_number", "to_buyer", "reason", "item_code", "quantity", "unit", "price", "date"]


def documents(folder: Path) -> list[str]:
    return sorted(path.name for path in folder.iterdir() if path.suffix.lower() in DOCUMENTS)


def test_every_practice_file_has_its_expected_rows():
    """Each document of the five folders has at least one row of expected.csv, each row names a file of its folder, says whether the
    document or its line goes to the buyer and gives the reason only then, and each confirmation of the packs, of the combined lines and
    of the amounts has its purchase order, as has each of the two scans of the nets that are of an order of their own (the other two are
    scans of MU01, whose order the made-up set holds)."""
    for folder in (SCANS, PACKS, COMBINED, AMOUNTS, NETS):
        rows = expected(folder)
        assert rows and list(rows[0]) == COLUMNS, folder
        named = {row["file"] for row in rows}
        orders = {name for name in documents(folder) if name.startswith("po_")}
        assert named == set(documents(folder)) - orders, folder
        for row in rows:
            assert row["to_buyer"] in ("yes", "no"), row
            assert bool(row["reason"]) == (row["to_buyer"] == "yes"), row
            assert re.fullmatch(r"25\d{4}", row["po_number"]) or row["class"] == "packing_slip", row
        if folder in (PACKS, COMBINED, AMOUNTS):
            assert orders == {f"po_{row['po_number']}.pdf" for row in rows}
    assert {name for name in documents(NETS) if name.startswith("po_")} == {"po_253130.pdf", "po_253131.pdf"}
    assert {row["po_number"] for row in expected(NETS)} == {"250101", "253130", "253131"}
    assert len(documents(SCANS)) >= 12 and len(PACK_CASES) >= 9 and len(COMBINED_CASES) >= 9 and len(AMOUNTS_CASES) >= 7 and len(NETS_CASES) == 2


def _pictures(path: Path) -> list[Image.Image]:
    """The pictures of a practice file as the eye sees them: each page of a PDF rendered at 100 dpi in grey, or the picture file."""
    if path.suffix.lower() != ".pdf":
        with Image.open(path) as picture:
            return [picture.convert("L")]
    document = pdfium.PdfDocument(str(path))
    try:
        return [document[index].render(scale=100 / 72).to_pil().convert("L") for index in range(len(document))]
    finally:
        document.close()


def test_the_practice_files_are_made_again(tmp_path):
    """The generator makes the same files again: the same names, the same text layer, line for line, and pictures that differ from
    the committed ones by less than one grey level on average. Pictures are not compared byte for byte, since a JPEG's bytes differ
    between builds of the picture library; a photo keeps its orientation tag."""
    for make, folder in ((make_scans, SCANS), (make_packs, PACKS), (make_combined, COMBINED), (make_amounts, AMOUNTS), (make_nets, NETS)):
        made = tmp_path / folder.name
        assert sorted(make(made)) == sorted(documents(folder) + ["expected.csv"])
        assert (made / "expected.csv").read_text(encoding="utf-8") == (folder / "expected.csv").read_text(encoding="utf-8")
        for name in documents(folder):
            again, kept = made / name, folder / name
            if name.endswith(".pdf"):
                assert [(line.page, line.text) for line in extract_lines(again)] == [(line.page, line.text) for line in extract_lines(kept)], name
            else:
                with Image.open(again) as one, Image.open(kept) as other:
                    assert one.getexif().get(0x0112) == other.getexif().get(0x0112), name
            for one, other in zip(_pictures(again), _pictures(kept), strict=True):
                assert one.size == other.size, name
                assert ImageStat.Stat(ImageChops.difference(one, other)).mean[0] < 1.0, name


def test_no_practice_file_names_a_real_supplier():
    """Every supplier of the practice documents is an S number, every order a made-up number, every item code a KM number, and
    the generator holds no e-mail address outside example.com and example.org."""
    for case in PACK_CASES:
        assert re.fullmatch(r"S\d{2}", case.supplier) and re.fullmatch(r"2531\d{2}", case.po_number), case.name
        assert all(re.fullmatch(r"KM-31\d{2}", line.item_code) for line in case.lines), case.name
    for case in COMBINED_CASES:
        assert re.fullmatch(r"S4\d", case.supplier) and case.po_number == f"2531{int(case.supplier[1:]) - 30:02d}", case.name
        assert all(re.fullmatch(r"KM-31\d{2}", line.item_code) for line in (*case.order, *case.confirmed)), case.name
    for case in AMOUNTS_CASES:
        assert re.fullmatch(r"S5\d", case.supplier) and case.po_number == f"2531{int(case.supplier[1:]) - 30:02d}", case.name
        assert all(re.fullmatch(r"KM-31\d{2}|INK", line.item_code) for line in case.order), case.name
        assert all(re.fullmatch(r"(KM-31\d{2})?", row.code) for row in case.shown), case.name
    for case in NETS_CASES:
        assert re.fullmatch(r"S6\d", case.supplier) and case.po_number == f"2531{int(case.supplier[1:]) - 30:02d}", case.name
        assert all(re.fullmatch(r"KM-31\d{2}", line.item_code) for line in case.order) and all(re.fullmatch(r"KM-31\d{2}", row.code) for row in case.shown)
    for folder in (SCANS, PACKS, COMBINED, AMOUNTS, NETS):
        assert all(re.fullmatch(r"(KM-\d{4})?", row["item_code"]) for row in expected(folder))
    source = (Path(__file__).parents[1] / "practice" / "make.py").read_text(encoding="utf-8")
    assert all(address.endswith(("@example.com", "@example.org")) for address in re.findall(r"[\w.+-]+@[\w.-]+\.\w+", source))


def test_the_cut_scan_keeps_line_2_and_loses_line_3():
    """The scan cut off at the bottom (s08) keeps the whole of line 2 of MU01 and nothing of line 3, by the places of their item
    codes in MU01's own text layer, so that its expected reading (line 3 to the buyer) holds."""
    import pdfplumber

    from aid.practice.make import CUT_AT, MADEUP
    with pdfplumber.open(MADEUP / "out" / "MU01_conf.pdf") as document:
        page = document.pages[0]
        words = {word["text"]: word for word in page.extract_words()}
        assert words["KM-1002"]["bottom"] / page.height < CUT_AT < words["KM-1003"]["top"] / page.height


def test_the_low_scan_keeps_line_3_whole_with_paper_under_it():
    """The scan of s13 is MU01 cropped under its third line: line 3 stands low on the page, at more than 80 percent of its height, and is on
    it whole with more than 36 points of paper under it, so that it is no scan cut off (its expected rows send no line to the buyer), where
    s08 loses line 3 and has no room under line 2."""
    import pdfplumber

    from aid.practice.make import CUT_AT, LOW_AT, MADEUP
    with pdfplumber.open(MADEUP / "out" / "MU01_conf.pdf") as document:
        page = document.pages[0]
        bottom, kept = {word["text"]: word for word in page.extract_words()}["KM-1003"]["bottom"], LOW_AT * page.height
        assert 0.8 < bottom / kept < 0.9 and kept - bottom > 36 and LOW_AT > CUT_AT
    assert [row["to_buyer"] for row in expected(SCANS) if row["file"] == "s13_low_last_line_MU01.pdf"] == ["no"] * 3


def test_the_combined_cases_state_one_expected_row_for_each_line_the_supplier_prints():
    """Each case of the combined lines has its own order, whose lines are numbered from 1; its expected rows are one for each line of its
    confirmation, in order, with the item code, the quantity and the price the confirmation prints, in the unit of pieces, and its
    expectation (the case's expect) says for each of them whether it goes to the buyer and why. The order lines of the cases that
    combine two or more lines state one article on all of them."""
    rows = expected(COMBINED)
    assert [row["file"] for row in rows] == [f"{case.name}.pdf" for case in COMBINED_CASES for _ in case.confirmed]
    for case in COMBINED_CASES:
        mine = [row for row in rows if row["file"] == f"{case.name}.pdf"]
        assert [line.line_id for line in case.order] == [str(n) for n in range(1, len(case.order) + 1)], case.name
        assert [line.line_id for line in case.confirmed] == [str(n) for n in range(1, len(case.confirmed) + 1)], case.name
        assert len(mine) == len(case.confirmed) == len(case.expect), case.name
        for row, line, (to_buyer, reason) in zip(mine, case.confirmed, case.expect, strict=True):
            assert (row["class"], row["po_number"], row["to_buyer"], row["reason"]) == ("confirmation", case.po_number, to_buyer, reason)
            assert (row["item_code"], row["quantity"], row["unit"], row["price"], row["date"]) == (
                line.item_code, line.quantity, line.unit, line.unit_price, line.delivery_date), case.name


def test_the_amount_cases_state_one_expected_row_for_each_line_the_supplier_prints():
    """Each case of the amounts has its own order, whose lines are numbered from 1; its expected rows are one for each row of its
    confirmation, in order, with the item code and the quantity, unit and price the aid should end with, the delivery day the row prints, and
    its expectation (the case's expect) says for each of them whether it goes to the buyer and why. A scan is a picture, a confirmation with
    text is not; the lines of the cases of totals print a total and no price, and a charge of the cases of transport prints no quantity and
    no unit."""
    rows = expected(AMOUNTS)
    assert [row["file"] for row in rows] == [f"{case.name}.pdf" for case in AMOUNTS_CASES for _ in case.shown]
    for case in AMOUNTS_CASES:
        mine = [row for row in rows if row["file"] == f"{case.name}.pdf"]
        assert [line.line_id for line in case.order] == [str(n) for n in range(1, len(case.order) + 1)], case.name
        assert len(mine) == len(case.shown) == len(case.expect), case.name
        for row, shown, (to_buyer, reason, quantity, unit, price) in zip(mine, case.shown, case.expect, strict=True):
            assert (row["class"], row["po_number"], row["to_buyer"], row["reason"], row["item_code"]) == (
                "confirmation", case.po_number, to_buyer, reason, shown.code), case.name
            assert (row["quantity"], row["unit"], row["price"], row["date"]) == (quantity, unit, price, "2026-11-16"), case.name
        for shown in case.shown:
            assert not (shown.total and shown.price), case.name                 # a row prints a total or a price, never both
            if not shown.code:                                       # a charge: a position, a few words and an amount
                assert not shown.quantity and not shown.unit and shown.description and shown.price, case.name
    names = [case.name for case in AMOUNTS_CASES]
    assert names == sorted(names) and [case.name for case in AMOUNTS_CASES if case.scan] == ["a03_scan"]
    pictures = [name for name in documents(AMOUNTS) if not name.startswith("po_") and not extract_lines(AMOUNTS / name)]
    assert pictures == ["a03_scan.pdf"]


def test_the_nets_cases_print_line_amounts_that_are_their_sums_and_a_total_that_is_or_is_not_the_sum_of_them():
    """The two made-up confirmations of the nets are scans of a table with a column for the amount of each line and a total row under it.
    The supplier's arithmetic is right in every row (the amount is the quantity times the price) and the confirmation agrees with its
    order, so that the only thing that tells the two apart is the total: one total is the sum of the line amounts, to the cent, and the
    other is 50,00 above it. Each case has its own order, whose lines are numbered from 1, and its expected rows are one for each row of
    its confirmation, in order, with the item code, the quantity and the price it prints."""
    rows = expected(NETS)

    def money(text: str) -> Decimal:
        return Decimal(text.replace(".", "").replace(",", "."))
    reached = {}
    for case in NETS_CASES:
        mine = [row for row in rows if row["file"] == f"{case.name}.pdf"]
        assert [line.line_id for line in case.order] == [str(n) for n in range(1, len(case.order) + 1)], case.name
        assert [shown.pos for shown in case.shown] == [line.line_id for line in case.order] and len(mine) == len(case.shown) == len(case.expect)
        for row, shown, ordered, (to_buyer, reason) in zip(mine, case.shown, case.order, case.expect, strict=True):
            assert (row["class"], row["po_number"], row["to_buyer"], row["reason"], row["item_code"]) == (
                "confirmation", case.po_number, to_buyer, reason, shown.code), case.name
            assert (row["quantity"], row["unit"], row["price"], row["date"]) == (shown.quantity, "pc", ordered.unit_price, "2026-11-16"), case.name
            assert (shown.code, shown.quantity) == (ordered.item_code, ordered.quantity) and money(shown.price) == Decimal(ordered.unit_price), case.name
            assert money(shown.amount) == Decimal(shown.quantity) * Decimal(ordered.unit_price), case.name          # the supplier adds up each row
        reached[case.name] = sum(money(shown.amount) for shown in case.shown) == money(case.total)
    assert reached == {"n02_total_reached": True, "n03_total_not_reached": False}
    short = next(case for case in NETS_CASES if not reached[case.name])
    assert money(short.total) - sum(money(shown.amount) for shown in short.shown) == Decimal("50.00")
    assert [case.name for case in NETS_CASES] == sorted(case.name for case in NETS_CASES)
    pictures = [name for name in documents(NETS) if not name.startswith("po_") and name.endswith(".pdf") and not extract_lines(NETS / name)]
    assert pictures == ["n01_dark_MU01.pdf", "n02_total_reached.pdf", "n03_total_not_reached.pdf"]


def test_the_dark_scan_is_dark_and_the_photo_lies_upside_down_at_an_angle_that_no_turn_gives_back():
    """n01 is MU01 as a dark picture: the whole grey scale of the page is squeezed into the darkest quarter, grain and a poor JPEG (quality 8)
    are laid over it, so that the page is dark all over (its mean grey level is under 70 of 255, where the sharp scan s01 is over 200). n04 is
    MU01 photographed upside down and slanted: the angle the page lies at is neither one that a half turn gives back nor one that the slant
    of text recognition straightens (a few degrees, at most MAX_SLANT), and the photo is stored as it lies, with no orientation tag that
    turns it."""
    from aid.practice.make import DARK_QUALITY, DARK_RANGE, TURNED_BY
    from aid.readers.ocr_text import MAX_SLANT
    dark, sharp = _pictures(NETS / "n01_dark_MU01.pdf")[0], _pictures(SCANS / "s01_sharp_MU01.pdf")[0]
    assert ImageStat.Stat(dark).mean[0] < 70 < 200 < ImageStat.Stat(sharp).mean[0] and DARK_RANGE[1] <= 64 and DARK_QUALITY <= 10
    assert 180 + MAX_SLANT < TURNED_BY < 270 - MAX_SLANT                          # not a half turn and not a slant that is straightened
    with Image.open(NETS / "n04_turned_photo_MU01.jpg") as photo:
        assert photo.getexif().get(0x0112) in (None, 1) and photo.width > 1500 and photo.height > 1500
