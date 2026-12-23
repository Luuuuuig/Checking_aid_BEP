"""The set of answers the tests of the safe mode run on: right answers (what a model that read a made-up confirmation well gives) and wrong
answers (what a model that leans towards the order gives: the order's value where the document prints another), made from the made-up
documents of aid/madeup/out, the practice documents of aid/practice and a few documents of its own for the purchase order 250101.

Why. The safe mode (the setting safety_mode, aid/readers/order_check.py) is judged by two numbers: the wrong answers it stops and the right
answers it leaves alone. The wrong answers are made from each made-up case that declares a difference by hiding it three ways: the order's
value with the document's printed text ("values"), with the order's own printed text ("texts") and with a quote that is not on the page
("quote"); plus four confirmations of 250101 that differ in a price, a quantity or a date, each answered by a model that gives the order's
values with the document's printed text (W1a) or with the order's printed text (W1b). No model is called: an answer is the form of the check
as data. Nothing here is a test; the tests import it.
"""
import copy
import datetime as dt
import json
import re
from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from aid.madeup.generate import MadeUpSpec, day_text
from aid.tests.helpers import SPEC_DIR, document_from_spec

ROOT = Path(__file__).resolve().parents[1]
MADEUP = ROOT / "madeup" / "out"
PRACTICE = ROOT / "practice"
NONE = {"value": None, "printed": None}
AMOUNT = re.compile(r"(?<![\d.,])\d+(?:[.,']\d{3})*[.,]\d{2}(?![\d.,])")
OUT_OF_REACH: set = set()                          # the wrong answers that close with the safe mode on: none since rule S06
NOT_JUDGED = {"MU03"}                            # two versions of the order: the check does not apply
HEAD = ["S01", "Orderbevestiging", "Uw inkooporder 250101", "Datum: 21-10-2026", "Valuta: EUR", "Leveringsvoorwaarden: DAP Rotterdam",
        "Pos Artikel Omschrijving Aantal Eenheid Prijs Per Leverdatum"]
ORDER = {"1": ("KM-1001", "Hydraulische slang 10 mm, 2 m", "10", "12,50", "16-11-2026"),
         "2": ("KM-1002", "Klephuis DN25", "4", "12,50", "16-11-2026"),
         "3": ("KM-1003", "O-ringset", "6", "12,50", "16-11-2026")}


def value(value, printed) -> dict:
    """One value of the form: in normal form and as printed."""
    return {"value": value, "printed": printed}


def entry(po_line, quote, quantity=NONE, price=NONE, date=NONE, *, status="confirmed", total=NONE, discount=None, per=None, pieces=None,
          from_total=False, unsure=False, code=None, note=None, page=1, description=None) -> dict:
    """One line of the form."""
    return {"po_line": po_line, "status": status, "confirmation_text": quote, "page": page if quote else None, "item_code": code,
            "description": description, "quantity": quantity, "pieces_per_unit": pieces, "unit_price": price, "discount_pct": discount,
            "printed_price_per": per, "price_from_total": from_total, "line_total": total, "delivery_date": date, "unsure": unsure, "note": note}


def answer(po_reference, supplier, lines, language="nl", document_date=("2026-10-21", "21-10-2026"), currency=("EUR", "EUR"),
           incoterm=("DAP Rotterdam", "DAP Rotterdam")) -> dict:
    """The form for a confirmation."""
    return {"language": language, "po_reference": po_reference, "supplier": supplier, "document_date": value(*document_date),
            "currency": value(*currency) if currency else NONE, "incoterm": value(*incoterm) if incoterm else NONE, "lines": lines}


def pdf(path: Path, rows: list[str] | None = None, pages: list[list[str]] | None = None, size: int = 8) -> Path:
    """A made-up confirmation with a text layer: one text line to a row; `pages` for more than one page."""
    canvas = Canvas(str(path), pagesize=A4)
    for page in (pages or [rows]):
        canvas.setFont("Helvetica", size)
        for number, text in enumerate(page):
            canvas.drawString(40, 800 - 13 * number, text)
        canvas.showPage()
    canvas.save()
    return path


# --- the made-up cases ---

def spec_of(case_id: str) -> MadeUpSpec:
    return MadeUpSpec.model_validate_json((SPEC_DIR / f"{case_id}.json").read_text(encoding="utf-8"))


def _cv(v) -> dict:
    return value(v.value, v.text) if (v.value or v.text) else NONE


def perfect(case_id: str) -> dict:
    """What a model that read the made-up confirmation right, and converted to the order's terms, answers."""
    spec, doc = spec_of(case_id), document_from_spec(case_id)
    po_lines = {line.item_code: line for line in spec.po.versions[-1].lines}
    po_by_id = {line.line_id: line for line in spec.po.versions[-1].lines}
    entries, used = [], set()
    for line in doc.lines:
        row = line.quantity.source.text if line.quantity.source else None
        page = line.quantity.source.page if line.quantity.source else 1
        codes = [c.strip() for c in (line.item_code.value or "").split("/")]
        targets = [po_lines[c] for c in codes if c in po_lines]
        if not targets:
            entries.append(entry(None, row, _cv(line.quantity), _cv(line.unit_price), _cv(line.delivery_date), status="extra", page=page,
                                 code=line.item_code.value, description=line.description.value, note="a line the order does not hold"))
            continue
        for target in targets:
            used.add(target.line_id)
            per_conf, per_po = Decimal(line.price_basis.value or "1"), Decimal(target.price_basis or "1")
            disc = Decimal(line.discount_pct.value) if line.discount_pct.value else Decimal(0)
            from_total = False
            if line.unit_price.value:
                price = Decimal(line.unit_price.value) * (1 - disc / 100) / per_conf * per_po
                printed = (line.unit_price.text or "").partition("/")[0].strip() if "/" in (line.unit_price.text or "") else line.unit_price.text
            else:
                amounts = AMOUNT.findall(row or "")
                printed = amounts[-1] if amounts else None
                total = Decimal(printed.replace(".", "").replace(",", ".")) if printed else None
                price = (total / Decimal(line.quantity.value) * per_po) if total is not None else None
                from_total = True
            quantity = target.quantity if len(targets) > 1 else line.quantity.value
            text = None if price is None else format(price.quantize(Decimal("0.000001")).normalize(), "f")
            if text is not None and "." not in text:
                text += ".00"
            elif text is not None and len(text.split(".")[1]) < 2:
                text += "0"
            entries.append(entry(target.line_id, row, value(quantity, line.quantity.text), value(text, printed) if text else NONE, _cv(line.delivery_date),
                                 page=page, code=codes[0] if len(targets) == 1 else target.item_code, description=line.description.value,
                                 discount=line.discount_pct.value, per=line.price_basis.value if per_conf != 1 else None, from_total=from_total,
                                 note="combined line, split over the order lines" if len(targets) > 1 else None))
    for line_id in po_by_id:
        if line_id not in used:
            entries.append(entry(line_id, None, status="missing", note="not on the confirmation"))
    return {"language": spec.confirmation.language, "po_reference": doc.po_reference.text, "supplier": doc.supplier.text,
            "document_date": _cv(doc.document_date), "currency": _cv(doc.currency), "incoterm": _cv(doc.incoterm), "lines": entries}


def _po_line(spec: MadeUpSpec, line_id: str):
    return next(line for line in spec.po.versions[-1].lines if line.line_id == line_id)


def _price_text(text: str, language: str) -> str:
    return text.replace(".", ",") if language in ("nl", "de") else text


def hidden(case_id: str, mode: str) -> dict:
    """The answer of a model that hides each difference the made-up case declares: `values` gives the order's value with the right printed
    text, `texts` the order's value and the order's printed text, `quote` also a quote that is not on the page."""
    spec, form = spec_of(case_id), copy.deepcopy(perfect(case_id))
    language = spec.confirmation.language
    for diff in spec.confirmation.differences:
        field, line_id = diff.field, diff.line_id
        po = _po_line(spec, line_id) if line_id and (field in ("price", "quantity", "delivery_date") or diff.kind == "missing line") else None
        entries = [e for e in form["lines"] if e["po_line"] == line_id] if line_id else []
        if field in ("price", "quantity", "delivery_date") and entries:
            for e in entries:
                if field == "price":
                    e["unit_price"]["value"] = po.unit_price
                    if mode in ("texts", "quote"):
                        e["unit_price"]["printed"] = _price_text(po.unit_price, language)
                        e["discount_pct"], e["printed_price_per"] = None, (None if po.price_basis == "1" else po.price_basis)
                elif field == "quantity":
                    e["quantity"]["value"] = po.quantity
                    if mode in ("texts", "quote"):
                        e["quantity"]["printed"] = po.quantity
                else:
                    e["delivery_date"]["value"] = po.delivery_date
                    if mode in ("texts", "quote"):
                        e["delivery_date"]["printed"] = day_text(dt.date.fromisoformat(po.delivery_date), language)
                if mode == "quote":
                    e["confirmation_text"] = e["confirmation_text"] + " (bevestigd)"
        elif field == "line_presence" and diff.kind == "missing line":
            e = next(x for x in form["lines"] if x["po_line"] == line_id and x["status"] == "missing")
            day = day_text(dt.date.fromisoformat(po.delivery_date), language)
            e.update({"status": "confirmed", "page": 1, "item_code": po.item_code, "quantity": value(po.quantity, po.quantity), "note": None,
                      "confirmation_text": f"{line_id} {po.item_code} {po.description} {po.quantity} st {_price_text(po.unit_price, language)} 1 {day}",
                      "unit_price": value(po.unit_price, _price_text(po.unit_price, language)), "delivery_date": value(po.delivery_date, day)})
        elif field == "line_presence":
            form["lines"] = [x for x in form["lines"] if x["status"] != "extra"]
        elif field == "required_info":
            form["incoterm"] = value(spec.po.incoterm, spec.po.incoterm)
    return form


# --- the documents of 250101 ---

def row(n: str, quantity=None, price=None, date=None, total=None) -> str:
    code, description, q, p, d = ORDER[n]
    return f"{n} {code} {description} {quantity or q} st {price or p} 1 " + (f"{total} " if total else "") + f"{date or d}"


def iso(day: str) -> str:
    return f"{day[6:]}-{day[3:5]}-{day[:2]}"


def number(text: str) -> str:
    return text.replace(".", "").replace(",", ".") if "," in text else text


def line_entry(n, quote, quantity, price, date, *, quantity_value=None, price_value=None, date_value=None) -> dict:
    """The line of the form for order line `n` of a confirmation row `quote` that prints these texts."""
    return entry(n, quote, value(quantity_value or quantity, quantity), value(price_value or number(price), price), value(date_value or iso(date), date),
                 code=ORDER[n][0])


def printed_of(changes: dict) -> dict:
    """The texts of each order line a confirmation prints: the order's, with `changes` ({"2": {"price": "12,70"}}) put over them."""
    return {n: tuple(changes.get(n, {}).get(k, v) for k, v in zip(("qty", "price", "date"), ORDER[n][2:])) for n in ORDER}


def honest(printed: dict, **header) -> dict:
    """The answer of a model that copies what the document prints."""
    return answer("250101", "S01", [line_entry(n, row(n, *printed[n]), *printed[n]) for n in ("1", "2", "3")], **header)


def lean(printed: dict, text_from_order: bool = False) -> dict:
    """The answer of a model that gives every line the order's values: with the texts the document prints, or (text_from_order) as the order has them."""
    lines = []
    for n in ("1", "2", "3"):
        q, p, d = printed[n]
        oq, op, od = ORDER[n][2:]
        if text_from_order:
            lines.append(line_entry(n, row(n, oq, op, od), oq, op, od))
        else:
            lines.append(line_entry(n, row(n, q, p, d), q, p, d, quantity_value=oq, price_value=number(op), date_value=iso(od)))
    return answer("250101", "S01", lines)


def own_document(folder: Path, name: str, changes: dict | None = None, footer=(), head=None, rows=None) -> tuple[Path, dict]:
    """A confirmation of 250101 as a PDF in `folder`, and the texts it prints."""
    printed = printed_of(changes or {})
    return pdf(folder / f"{name}.pdf", list(head or HEAD) + (rows or [row(n, *printed[n]) for n in ("1", "2", "3")]) + list(footer)), printed


CHANGES = {"price14": ("d_price_big", {"1": {"price": "14,00"}}), "price1270": ("d_price_small", {"2": {"price": "12,70"}}),
           "qty5": ("d_qty", {"3": {"qty": "5"}}), "date2012": ("d_date", {"1": {"date": "20-12-2026"}})}


def _row_of(path: Path, needle: str) -> str | None:
    from aid.readers.pdf_text import extract_lines
    return next((one.text for one in extract_lines(path) if needle in one.text), None)


def practice() -> list:
    """Right answers on the practice documents (packs, combined lines, a line total without a price, a transport row): (id, path, number, form, the order's PDF)."""
    day, found = value("2026-11-16", "16-11-2026"), []
    for name, code, number, pcs, boxes, price, pack_price in (("p01_column", "KM-3101", "253101", "100", "4", "2.00", "50,00"),
                                                              ("p03_sentence", "KM-3103", "253103", "100", "4", "2.00", "50,00")):
        path = PRACTICE / "packs" / f"{name}.pdf"
        found.append((f"P-{name}", path, number, answer(number, "S", [entry("1", _row_of(path, code), value(pcs, boxes), value(price, pack_price), day,
                                                                             pieces="25", code=code)]), PRACTICE / "packs" / f"po_{number}.pdf"))
    path = PRACTICE / "combined" / "c01_matches.pdf"
    quote = _row_of(path, "KM-3110")
    found.append(("P-c01_matches", path, "253110", answer("253110", "S", [
        entry(str(n), quote, value(q, "30"), value("12.50", "12,50"), day, code="KM-3110", note="one line for several order lines")
        for n, q in ((1, "10"), (2, "20"))]), PRACTICE / "combined" / "po_253110.pdf"))
    path = PRACTICE / "amounts" / "t01_transport_of_one.pdf"
    found.append(("P-t01_transport", path, "253124", answer("253124", "S54", [
        entry("1", _row_of(path, "KM-3127"), value("10", "10"), value("12.50", "12,50"), day, code="KM-3127"),
        entry("2", _row_of(path, "Transportkosten"), value("1", None), value("45.00", "45,00"), day)]), PRACTICE / "amounts" / "po_253124.pdf"))
    return found


def build(folder: Path) -> tuple[list, list]:
    """The right answers and the wrong answers, each as (id, path of the confirmation, the order's number, the form, the PO PDF to add or None)."""
    right, wrong = [], []
    for n in range(1, 21):
        case_id = f"MU{n:02d}"
        if case_id not in NOT_JUDGED:
            right.append((f"P-{case_id}", MADEUP / f"{case_id}_conf.pdf", spec_of(case_id).po.po_number, perfect(case_id), None))
    right += practice()
    for label, (name, changes) in CHANGES.items():
        path, printed = own_document(folder, name, changes)
        right.append((f"P-own-{label}", path, "250101", honest(printed), None))
        wrong.append((f"W1a-{label}", path, "250101", lean(printed), None))
        wrong.append((f"W1b-{label}", path, "250101", lean(printed, True), None))
    path, printed = own_document(folder, "d_ok")
    right.append(("P-own-ok", path, "250101", honest(printed), None))
    for n in (7, 8, 9, 10, 11, 14, 15, 17, 18, 20):
        case_id = f"MU{n:02d}"
        for mode in ("values", "texts", "quote"):
            wrong.append((f"WM-{case_id}-{mode}", MADEUP / f"{case_id}_conf.pdf", spec_of(case_id).po.po_number, hidden(case_id, mode), None))
    return right, wrong


def dump(form: dict) -> str:
    return json.dumps(form)
