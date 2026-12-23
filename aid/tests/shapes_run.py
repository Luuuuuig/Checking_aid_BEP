"""Runs one made-up list of aid/tests/pricelist_shapes.py through the full comparison of the tab "Prijslijst", as a buyer would, and
says per article what became of it; classify() sets that against the right answer. Used by the tests and by the measurement of the
report, which runs it on the code of before the work too: the choices the old code does not know (`options`) are then left out."""
import inspect
import re
from datetime import datetime
from decimal import Decimal as D
from pathlib import Path

from aid import pricelist as pl
from aid.review import price_review as r
from aid.review import pricelist_page as pp
from aid.tests import pricelist_shapes as shapes

NOW = datetime(2026, 12, 22, 10, 0)
_NUMBER = re.compile(r"-?\d[\d.]*,\d+|-?\d+(?:\.\d+)?")


def start(folder: Path) -> dict:
    """The made-up Exact export stored for the supplier, with its codes: the stored prices of every supplier."""
    folder.mkdir(parents=True, exist_ok=True)
    export = shapes.export(folder)
    columns = {"item_code": "Artikel", "price": "Inkoopprijs"}
    pl.store_current(folder, export, columns, True, NOW, shapes.SUPPLIER)
    assert r.keep_export_codes(folder, export, columns, True, shapes.SUPPLIER)
    return pl.stored_prices(folder)


def run_shape(shape: shapes.Shape, folder: Path, held: dict, lang: str = "nl", use_options: bool = True) -> tuple[dict, str]:
    """(article's supplier code -> ("price", the price compared) or ("no", the reason of its row), the note) for a list; a list that is
    refused as a whole gives every article ("no", the refusal) and the sentence as the note."""
    path = shape.path
    try:
        if r.pdf(path):
            columns = {}
        else:
            columns = dict(shape.columns) or r.auto(pp.list_titles(path), {})
            if not columns and not r.pdf(path):
                columns = {}
        kwargs = {}
        if use_options and "options" in inspect.signature(r.inspect_list).parameters and not r.pdf(path):
            try:
                pp.list_table(path, pp.ListOptions(**shape.options))
            except pp.ListRefused as refused:                  # the buyer takes the row that the page filled in
                if refused.reason == "title_row":
                    shape = shape._replace(options={**shape.options, "header_row": refused.row})
        if use_options and "options" in inspect.signature(r.inspect_list).parameters:
            kwargs["options"] = pp.ListOptions(**shape.options)
        table, note, state = r.inspect_list(path, shapes.SUPPLIER, held, columns, folder, NOW, lang, **kwargs)
    except Exception as error:
        text = getattr(error, "reason", None) or str(error) or type(error).__name__
        return {code: ("no", f"refused: {text}") for code in shapes.CODES}, text
    found: dict[str, tuple] = {}
    for row in table["data"]:
        code = next((c for c in shapes.CODES if row[0].endswith(c)), None)
        if code is None:
            continue
        status = row[4]
        compared = status.startswith(("↑", "↓", "Gelijk", "Equal")) or status.startswith(("↑ Higher", "↓ Lower"))
        label = row[2].split("=")[-1].split("→")[-1]
        if compared and (number := _NUMBER.search(label)):
            found[code] = ("price", D(number.group().replace(".", "").replace(",", ".") if "," in number.group() else number.group()))
        else:
            found[code] = ("no", status)
    for code in shapes.CODES:
        found.setdefault(code, ("no", "not in the table"))
    return found, note


def classify(shape: shapes.Shape, answer: dict) -> dict[str, int]:
    """Counts of the ten articles against the right answer: compared (a price was compared), right, refused (no price compared, so
    the buyer is told), wrong (a price compared that is not the right answer, or any price where the right answer is none)."""
    counts = {"compared": 0, "right": 0, "refused": 0, "wrong": 0}
    for code in shapes.CODES:
        kind, value = answer[code]
        expected = shape.expected.get(code)
        if kind == "price":
            counts["compared"] += 1
            if expected is not None and D(expected) == value:
                counts["right"] += 1
            else:
                counts["wrong"] += 1
        else:
            counts["refused"] += 1
    return counts
