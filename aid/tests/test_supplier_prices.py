import pytest
from datetime import datetime
from openpyxl import Workbook
from reportlab.pdfgen import canvas
from aid.review import price_review as r
from aid import pricelist as pl
from aid.review import pricelist_page as pp
from aid.execution.by_hand import open_changes
from decimal import Decimal as D

now = datetime.now()
cols = {"item_code": "Artikel", "price": "Inkoopprijs"}


def demo(folder, cc="EUR"):
    x = folder / "exact.csv"
    x.write_text(
        "Artikel;Artikelcode leverancier;Inkoopprijs;Valuta;Eenheid\nE11;AX-12;100;"
        + cc
        + ";pcs\nE12;AX-13;12,55;"
        + cc
        + ";pcs\n"
    )
    pl.store_current(folder, x, cols, True, now, "Other")
    held = pl.stored_prices(folder)
    cross = r.crosswalk(x, cols, True, held["Other"], "Other")

    def show(path, lang="en"):
        chosen = {} if r.pdf(path) else r.auto(pp.list_titles(path), {})
        return r.inspect_list(
            path, "Other", held, {"Other": cross}, {k: v for k, v in chosen.items() if v}, folder, now, lang
        )

    return show


@pytest.mark.parametrize("kind", ["xlsx", "csv", "pdf"])
def test_foreign(tmp_path, kind, monkeypatch):
    show = demo(tmp_path)
    f = tmp_path / ("supplier." + kind)
    monkeypatch.setattr(r, "rates", lambda: ("2026-12-16", {"EUR": D(1), "USD": D("1.0704")}))
    if kind == "csv":
        f.write_text("SKU;Price;Currency\nAX-12;120;USD\nAX-14;14;USD\n")
    elif kind == "xlsx":
        w = Workbook()
        w.active.append(["SKU", "Price USD"])
        w.active.append(["AX-12", 120])
        w.active.append(["AX-14", 14])
        w.save(f)
    else:
        p = canvas.Canvas(str(f))
        for y, vals in [
            (780, ["SKU", "Description", "Price USD"]),
            (760, ["AX-12", "Wrench", "120"]),
            (740, ["AX-14", "Cable", "14"]),
        ]:
            for x, v in zip([50, 155, 400], vals):
                p.drawString(x, y, v)
        p.save()
    tab, note, s = show(f)
    assert "ECB" in note and "112.11 EUR" in tab["data"][0][2], (note, tab)
    assert set(s["eligible"]) == {"E11"}
    assert len(s["checks"]) == 2
    assert not open_changes(tmp_path / "prepared")
    with pytest.raises(ValueError):
        r.prepare(f, tmp_path, s, ["E11"], [], False, now, "en")
    r.prepare(f, tmp_path, s, ["E11"], list(s["checks"]), True, now, "en")
    assert len(r.tasks(tmp_path)) == 2
    assert len(open_changes(tmp_path / "prepared")) == 1
    assert show(f)[2]["eligible"] == {}
    assert show(f)[2]["checks"] == {}


@pytest.mark.parametrize("case", ["unit", "conflict", "unsupported", "offline", "date", "unclear", "no_price"])
def test_unusable(tmp_path, case, monkeypatch):
    show = demo(tmp_path)

    def offline():
        raise OSError()

    monkeypatch.setattr(r, "rates", offline)
    raw = {
        "unit": "AX-12;90;EUR;100;",
        "conflict": "AX-12;90;EUR;1;\nAX-12;121;EUR;1;",
        "unsupported": "AX-12;90;AED;1;",
        "offline": "AX-12;90;USD;1;",
        "date": "AX-12;90;EUR;1;2020-03-15",
        "unclear": "AX-12;90;$;1;",
        "no_price": "AX-12;;EUR;1;",
    }[case]
    f = tmp_path / "list.csv"
    f.write_text("SKU;Price;Currency;basis;valid_to\n" + raw + "\n")
    tab, note, s = show(f)
    assert not s["eligible"], tab


def test_edited(tmp_path):
    show = demo(tmp_path)
    f = tmp_path / "list.csv"
    f.write_text("SKU;Price\nAX-12;122\n")
    s = show(f)[2]
    f.write_text("SKU;Price\nAX-12;123\n")
    with pytest.raises(ValueError):
        r.prepare(f, tmp_path, s, ["E11"], [], True, now, "en")
