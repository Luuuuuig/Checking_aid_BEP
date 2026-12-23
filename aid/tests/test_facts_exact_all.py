"""What "Overnemen" writes for a price stands for the price the point shows: rounded as the comparison rounded it, it is the flag's value,
for the lines in packs, the combined lines, the prices per 100 and the discounts of the made-up and practice cases."""
import json
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from aid.case import load_case
from aid.comparison import Flag
from aid.pipeline import run_case
from aid.practice.make import COMBINED, COMBINED_CASES, PACK_CASES, PACKS
from aid.readers.llm_client import LlmResponse
from aid.readers.pdf_text import extract_rows
from aid.readers.supplier_llm import read_supplier_document
from aid.review.app import close_case, decide
from aid.review.facts_data import load_data
from aid.review.size_facts import exact_price_text
from aid.schema import DocLine, DocValue
from aid.sources.upload import open_upload_case
from aid.tests.conftest import SETTINGS, deps
from aid.tests.test_pack_reading import printed_answer
from aid.tests.test_review import NOW, run

ON = SETTINGS.model_copy(update={"pack_size_conversion": True, "combined_lines": True})


class Says:
    name = "says"

    def __init__(self, text):
        self.text = text

    def complete(self, request):
        return LlmResponse(text=self.text, model="says", input_tokens=1, output_tokens=1, seconds=0.0)


def rounded_is_the_flags(d, c) -> int:
    """Choose "Overnemen" on every price point of the case, close it, and hold each price written against the flag's value; returns
    how many prices were written."""
    data = load_data(load_case(d.settings.cases_root, c.case_id))
    flags = {}
    for item_id, (item, finding) in data.items.items():
        if isinstance(finding, Flag) and finding.field == "price":
            decide(c, item_id, "confirm", False)
            if finding.doc_value is not None and finding.doc_value.value is not None:
                flags[finding.po_line_ids[0]] = Decimal(finding.doc_value.value)
    if not flags:
        return 0
    written = 0
    for entry in close_case(c, d).write_entries:
        if entry.op.kind == "po_line_price" and entry.op.line_id in flags:
            shown = flags[entry.op.line_id]
            places = max(2, -shown.as_tuple().exponent)
            assert Decimal(entry.op.new_value).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP) == shown, (c.case_id, entry.op)
            written += 1
    return written


def test_every_practice_case_in_packs_writes_the_price_per_piece(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=ON)
    total = 0
    for number, case in enumerate(PACK_CASES):
        d.store.add(PACKS / f"po_{case.po_number}.pdf")
        client = Says(json.dumps(printed_answer(case, extract_rows(PACKS / f"{case.name}.pdf"))))
        here = d.model_copy(update={"reader": lambda path, kind, c=client: read_supplier_document(path, c, kind, pack_size=True)})
        c = open_upload_case(d.settings.cases_root, [PACKS / f"{case.name}.pdf"], case.po_number, "confirmation", NOW + timedelta(minutes=number))
        run_case(c, here)
        total += rounded_is_the_flags(here, c)
    assert total >= 1


def test_every_combined_and_made_up_price_writes_what_stands_for_the_flag(tmp_path, madeup_out):
    d = deps(tmp_path, madeup_out, settings=ON)
    total = 0
    for number, case in enumerate(COMBINED_CASES):
        d.store.add(COMBINED / f"po_{case.po_number}.pdf")
        c = open_upload_case(d.settings.cases_root, [COMBINED / f"{case.name}.pdf"], case.po_number, "confirmation", NOW + timedelta(minutes=number))
        run_case(c, d)
        total += rounded_is_the_flags(d, c)
    for number, name in enumerate(("MU07", "MU09", "MU10", "MU14")):
        c, _ = run(d, madeup_out, name, f"2501{name[2:]}", now=NOW + timedelta(minutes=30 + number))
        total += rounded_is_the_flags(d, c)
    assert total >= 3


def test_an_exact_price_that_does_not_stand_for_the_flags_is_not_used():
    """The guard: a document line that is not the one the comparison compared (a box for a piece) never gives the price written."""
    def value(text):
        return DocValue(value=text)

    def line(price, basis="1"):
        return DocLine(line_id="1", item_code=value("KM-1"), description=value(None), quantity=value("1"), unit=value("pc"),
                       unit_price=value(price), price_basis=value(basis), discount_pct=value(None), net_price=value(None), delivery_date=value(None))

    flag = Flag(flag_id="F1", field="price", po_line_ids=["1"], doc_line_ids=["1"], detail="different", po_value=value("2"), doc_value=value("2.1"))
    assert exact_price_text(flag, line("2.00"), line("52.50")) is None
    assert exact_price_text(flag, line("2.00"), line("2.104")) == "2.104"
