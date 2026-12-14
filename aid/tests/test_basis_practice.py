"""Tests of the practice set of the price basis (aid/basis_practice): the specs, the documents against a fresh generation, the text
line of every expected value, the PO PDFs as the aid's PO reader files them, the layout facts each case needs, the screen of the
values beside the basis (the README's section "The screen"), and the settlement of each case's readings against its settled part.
No test calls an AI service or the network."""
import hashlib
import json
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from aid.basis_practice.generate import PracticeSpec, generate, load_specs, main, perfect_reading, row_texts
from aid.evalscripts.score_reading import expected_fields, score_reading
from aid.po_store import PoStore
from aid.readers import stand_in
from aid.readers.pdf_text import extract_lines, extract_rows, page_count
from aid.readers.price_basis import settle
from aid.readers.supplier_llm import DECIMAL_COMMA, _document
from aid.schema import normalize_basis, normalize_number

REPO_ROOT = Path(__file__).resolve().parents[2]
PRACTICE = REPO_ROOT / "aid" / "basis_practice"
SPEC_DIR, OUT = PRACTICE / "spec", PRACTICE / "out"
SPECS = {spec.case_id: spec for spec in load_specs(SPEC_DIR)}
CASES = list(SPECS)
CENT = Decimal("0.01")


def lines_of(case: str):
    return extract_lines(OUT / f"{case}_conf.pdf")


def title_line(spec: PracticeSpec) -> int:
    """The text line of the table's row of column titles: below the header rows and the rows of words."""
    return len(spec.confirmation.header) + len(spec.confirmation.words) + 1


def column_of(spec: PracticeSpec, cell: str):
    return next((column for column in spec.confirmation.columns if column.cell == cell), None)


def proven(spec: PracticeSpec, n: int) -> list[str]:
    """The bases of 1, 100 and 1000 for which the quantity times the net price over the basis, rounded half up to the cent, is the
    amount printed on line n (counted from 0): what a line amount proves (rule 3 of the settlement); [] for a line without a price or
    an amount."""
    line, cells = spec.expected.lines[n], spec.confirmation.lines[n]
    if "amount" not in cells or line.unit_price.value is None:
        return []
    amount = Decimal(normalize_number(cells["amount"], decimal_comma=DECIMAL_COMMA[spec.confirmation.language]))
    net = Decimal(line.unit_price.value) * (1 - Decimal(line.discount_pct.value or 0) / 100)
    return [basis for basis in ("1", "100", "1000") if (Decimal(line.quantity.value) * net / Decimal(basis)).quantize(CENT, ROUND_HALF_UP) == amount]


# --- the specs and the documents ---

def test_the_set_has_ten_cases_in_three_languages_each_with_a_layout_of_its_own():
    assert CASES == [f"PB{n:02d}" for n in range(1, 11)]
    assert len({spec.confirmation.layout for spec in SPECS.values()}) == 10
    assert {spec.confirmation.language for spec in SPECS.values()} == {"nl", "de", "en"}
    assert [spec.po.po_number for spec in SPECS.values()] == [f"2504{n:02d}" for n in range(1, 11)]


def test_a_fresh_generation_equals_the_committed_documents_byte_for_byte(tmp_path):
    """Every file of out/ is drawn again from the specs into a new folder: the same names and the same bytes, on every system, as the
    set is drawn with the standard fonts only."""
    written = generate(SPEC_DIR, tmp_path)
    names = sorted(path.name for path in written)
    assert names == sorted([f"{case}_conf.pdf" for case in CASES] + [f"{case}_po_v1.pdf" for case in CASES])
    assert sorted(path.name for path in OUT.iterdir()) == names
    assert [name for name in names if (tmp_path / name).read_bytes() != (OUT / name).read_bytes()] == []


def test_the_command_line_draws_the_set(tmp_path, capsys):
    assert main(["--spec", str(SPEC_DIR), "--out", str(tmp_path / "out")]) == 0
    assert capsys.readouterr().out.strip() == f"20 files in {tmp_path / 'out'}"


@pytest.mark.parametrize("case", CASES)
def test_every_expected_text_stands_on_the_text_line_the_expected_reading_names(case):
    """The drawn rows are the text lines of the PDF, one to one, and every value of the expected reading is printed on the line it
    names (white space collapsed, the case kept, as the bake-off checks a source)."""
    spec, lines = SPECS[case], lines_of(case)
    texts = {(line.page, line.line): line.text for line in lines}
    assert page_count(OUT / f"{case}_conf.pdf") == 1 and row_texts(spec) == texts
    values = [getattr(spec.expected, name) for name in ("po_reference", "version_hint", "supplier", "document_date", "currency", "incoterm",
                                                        "capture_date")]
    values += [getattr(line, name) for line in spec.expected.lines for name in type(line).model_fields]
    printed = [value for value in values if value.text is not None]
    assert printed and [(value.text, value.page, value.line) for value in printed if value.text not in texts[value.page, value.line]] == []


@pytest.mark.parametrize("case", CASES)
def test_the_aid_reads_each_po_pdf_into_the_lines_of_its_spec_with_their_basis(tmp_path, case):
    """The PO PDF is filed by the PO store, read with the template of the made-up layout, as a made-up PO is."""
    spec = SPECS[case]
    version = PoStore(tmp_path / "store").add(OUT / f"{case}_po_v1.pdf")
    doc = version.document
    assert (version.po_number, version.version, version.version_date, version.supplier) == (
        spec.po.po_number, 1, spec.po.versions[0].version_date.isoformat(), spec.po.supplier)
    assert (doc.currency.value, doc.incoterm.value, doc.reader) == ("EUR", spec.po.incoterm, "po_pdf:po_madeup")
    fields = ("item_code", "description", "quantity", "unit", "unit_price", "price_basis", "delivery_date")
    assert [(line.line_id, *(getattr(line, name).value for name in fields)) for line in doc.lines] == [
        (line.line_id, *(getattr(line, name) for name in fields)) for line in spec.po.versions[0].lines]
    assert all(line.price_basis.value is not None and not line.price_basis.uncertain for line in doc.lines)


def test_the_guard_of_the_ai_services_lets_the_set_through_and_classes_its_files_by_name():
    """aid/basis_practice/out is among the made-up folders of the package (stand_in.MADE_UP_FOLDERS): the exploration readers may send
    its documents, as the bake-off of file 03 does, and the stand-in's decider classes each file by its name, as a made-up file."""
    allowed = stand_in.made_up_digests(manifest=None)
    assert OUT in stand_in.MADE_UP_FOLDERS and all(hashlib.sha256(path.read_bytes()).hexdigest() in allowed for path in OUT.iterdir())
    assert {name: kind for name, kind in stand_in.made_up_classes().items() if name.startswith("pb")} == {
        name: kind for case in CASES for name, kind in ((f"{case.lower()}_conf.pdf", "confirmation"), (f"{case.lower()}_po_v1.pdf", "po_pdf"))}


# --- the layout facts each case needs ---

@pytest.mark.parametrize("case", ["PB01", "PB02", "PB03", "PB04", "PB05"])
def test_a_basis_stated_once_stands_in_the_title_of_the_price_column_or_in_words_and_on_no_line(case):
    spec = SPECS[case]
    words = case == "PB04"                                       # "Alle prijzen zijn per 10 stuks." above the table
    for line, cells in zip(spec.expected.lines, spec.confirmation.lines):
        basis = line.price_basis
        assert basis.value is not None and not line.basis_on_its_row and "price_basis" not in cells
        assert normalize_basis(cells["unit_price"]) is None                                  # nor inside the price
        if words:
            assert (basis.line, basis.text) == (len(spec.confirmation.header) + 1, spec.confirmation.words[0])
            assert normalize_basis(column_of(spec, "unit_price").title) is None               # the price column's title is "Prijs"
        else:
            assert (basis.line, basis.text) == (title_line(spec), column_of(spec, "unit_price").title)
        assert normalize_basis(basis.text) == basis.value
    assert {(settled.origin, settled.proven) for settled in spec.settled} == {("title", None)}


def test_pb06_states_no_basis_and_prints_no_amounts():
    spec = SPECS["PB06"]
    assert not spec.confirmation.words and column_of(spec, "amount") is None and column_of(spec, "price_basis") is None
    assert normalize_basis(column_of(spec, "unit_price").title) is None
    assert normalize_basis(column_of(spec, "unit").title) == "1"           # "Unit", a word for one unit, but of the unit column
    assert all(line.price_basis.value is None and line.unit_price.value is not None for line in spec.expected.lines)
    assert {(s.value, s.origin, s.proven) for s in spec.settled} == {("1", "assumed", None)}


def test_pb07_states_no_basis_and_its_amounts_prove_the_basis_of_each_line_but_the_one_of_its_quantity():
    """Lines 1 to 3: the amounts prove 100, 1 and 1000. Line 4, 100 pieces at a price per 100, prints its amount as its price: the
    amount fits per 100, the line's own quantity, which the amount never proves (a known limit of the settlement), so the line is
    assumed per one."""
    spec = SPECS["PB07"]
    assert not spec.confirmation.words and column_of(spec, "price_basis") is None and normalize_basis(column_of(spec, "unit_price").title) is None
    assert [proven(spec, n) for n in range(4)] == [["100"], ["1"], ["1000"], ["100"]] and spec.expected.lines[3].quantity.value == "100"
    assert [(s.value, s.origin) for s in spec.settled] == [("100", "amount"), ("1", "amount"), ("1000", "amount"), ("1", "assumed")]


def test_pb08_one_line_amount_proves_another_basis_than_its_title():
    spec = SPECS["PB08"]
    assert normalize_basis(column_of(spec, "unit_price").title) == "1"
    assert [proven(spec, n) for n in range(3)] == [["1"], ["100"], ["1"]]
    assert [(s.value, s.origin, s.proven) for s in spec.settled] == [("1", "title", None), ("1", "title", "100"), ("1", "title", None)]


def test_pb09_states_the_basis_on_every_line_and_one_line_s_amount_contradicts_it():
    """Every line prints its basis, in the column PE or, on line 4, inside the price. The amounts of lines 1 to 4 agree; line 5's PE
    cell says 1 while its amount, 48,00 for 400 at 12,00, proves 100: the basis on the line disagrees with its amount (rule 1 against
    rule 3), and the price goes to the buyer in doubt."""
    spec = SPECS["PB09"]
    assert all(line.basis_on_its_row for line in spec.expected.lines)
    assert [line.price_basis.text for line in spec.expected.lines] == ["1", "100", "1000", "100 St.", "1"]
    assert spec.confirmation.lines[3]["unit_price"] == "13,00 / 100 St." and "price_basis" not in spec.confirmation.lines[3]
    assert [proven(spec, n) for n in range(5)] == [["1"], ["100"], ["1000"], ["100"], ["100"]]
    assert [(s.value, s.origin, s.proven) for s in spec.settled] == [("1", None, None), ("100", None, None), ("1000", None, None),
                                                                     ("100", None, None), ("1", None, "100")]


def test_pb10_prints_line_totals_and_no_price():
    spec = SPECS["PB10"]
    assert column_of(spec, "unit_price") is None and column_of(spec, "net_price") is None and column_of(spec, "amount").title == "Totaal"
    assert all(line.unit_price.value is None and line.price_basis.value is None for line in spec.expected.lines)
    assert {(s.value, s.origin, s.proven) for s in spec.settled} == {(None, None, None)}


@pytest.mark.parametrize("case", [case for case in CASES if column_of(SPECS[case], "amount") and column_of(SPECS[case], "unit_price")])
def test_line_amounts_stand_right_of_the_price_and_differ_from_it_but_where_the_quantity_is_the_basis(case):
    """Rule 3 reads the money amounts to the right of the price on its own line. No amount is the price itself, but on the one line
    of PB07 whose quantity is its basis (100 at a price per 100), where the amount prints as the price."""
    spec = SPECS[case]
    columns = [column.cell for column in spec.confirmation.columns]
    assert columns.index("amount") > columns.index("unit_price")
    same = [(line.line_id.text, line.quantity.value) for line, cells in zip(spec.expected.lines, spec.confirmation.lines)
            if cells["amount"] == cells["unit_price"]]
    assert same == ([("4", "100")] if case == "PB07" else [])
    assert all(len(proven(spec, n)) == 1 for n in range(len(spec.expected.lines)))       # each amount proves exactly one basis


def test_pb05_holds_a_two_decimal_number_in_a_description_that_would_prove_another_basis():
    """Line 1's description holds "0,21", what 30 at 7,00 makes over 1000: read as a line amount it would prove 1000 against the title's
    50. Rule 3 reads only amounts right of the price, and PB05 prints none, so the line has no proof and no doubt."""
    spec = SPECS["PB05"]
    line, cells = spec.expected.lines[0], spec.confirmation.lines[0]
    assert cells["description"] == "Passscheibe 0,21 mm" and column_of(spec, "amount") is None
    assert (Decimal(line.quantity.value) * Decimal(line.unit_price.value) / 1000).quantize(CENT) == Decimal("0.21")
    assert (spec.settled[0].value, spec.settled[0].origin, spec.settled[0].proven) == ("50", "title", None)


def test_against_its_po_each_case_differs_only_where_it_is_meant_to():
    """Worked out from the specs alone, with the settled basis of each line and the price converted to the PO's basis as the comparison
    converts it: every quantity, unit, delivery date and Incoterm agrees with the PO, and every price but four kinds of line: PB03
    line 3 differs after conversion (70.00 per 1,000 is 0.07 a piece against 0.06), PB07 line 4 differs as its basis per 100, its own
    quantity, is assumed per one (18,00 against 0,18, the known limit the line shows), PB08 line 2 and PB09 line 5 are in doubt, and
    PB10 prints line totals only (README.md, "The cases")."""
    found = []
    for case, spec in SPECS.items():
        assert spec.expected.incoterm.value == spec.po.incoterm
        for po, line, settled in zip(spec.po.versions[0].lines, spec.expected.lines, spec.settled):
            assert (Decimal(line.quantity.value), line.unit.value) == (Decimal(po.quantity), po.unit)
            day = line.delivery_date.value
            if "-W" in day:
                assert date.fromisocalendar(int(day[:4]), int(day[-2:]), 1) <= date.fromisoformat(po.delivery_date) <= date.fromisocalendar(
                    int(day[:4]), int(day[-2:]), 5)
            else:
                assert day == po.delivery_date
            if line.unit_price.value is None:
                found.append((case, line.line_id.text, "total only"))
            elif settled.proven is not None:
                found.append((case, line.line_id.text, "in doubt"))
            else:
                net = Decimal(line.unit_price.value) * (1 - Decimal(line.discount_pct.value or 0) / 100)
                converted = (net * Decimal(po.price_basis) / Decimal(settled.value)).quantize(CENT, ROUND_HALF_UP)
                if converted != Decimal(po.unit_price):
                    found.append((case, line.line_id.text, f"{converted} against {po.unit_price}"))
    assert found == [("PB03", "3", "0.07 against 0.06"), ("PB07", "4", "18.00 against 0.18"), ("PB08", "2", "in doubt"), ("PB09", "5", "in doubt"),
                     ("PB10", "1", "total only"), ("PB10", "2", "total only"), ("PB10", "3", "total only")]


# --- the model's rules ---

def changed(case: str, change) -> str:
    """The JSON of the spec of `case`, changed by `change` (a function that edits the parsed spec in place)."""
    data = json.loads((SPEC_DIR / f"{case}.json").read_text(encoding="utf-8"))
    change(data)
    return json.dumps(data)


@pytest.mark.parametrize(("case", "change", "words"), [
    ("PB01", lambda d: d["po"].update(po_number="250402"), "PO number"),
    ("PB01", lambda d: d["po"]["versions"][0]["lines"][0].update(item_code="PB-0201"), "item code"),
    ("PB01", lambda d: d["settled"][0].update(origin="assumed"), "kept as it is"),             # a title's basis is never replaced
    ("PB09", lambda d: d["settled"][0].update(origin="title"), "kept as it is"),                # a basis on the line has no origin
    ("PB08", lambda d: d["settled"][1].update(proven="1"), "only where it differs"),
    ("PB06", lambda d: d["settled"][0].update(value="100"), "1 as assumed"),
    ("PB07", lambda d: d["settled"][0].update(origin=None), "proves or 1 as assumed"),
    ("PB10", lambda d: d["settled"][0].update(value="1", origin="assumed"), "no basis"),
    ("PB01", lambda d: d["expected"]["lines"][0]["quantity"].pop("line"), "has a value, a text"),
    ("PB01", lambda d: d["confirmation"]["lines"][0].update(net_price="8,40"), "without a column"),     # PB01 has no net price column
])
def test_a_spec_that_breaks_a_rule_is_refused(case, change, words):
    with pytest.raises(ValidationError, match=words):
        PracticeSpec.model_validate_json(changed(case, change))


# --- the screen of the values beside the basis ---

def read_printed(case: str, basis_on_the_line_only: bool):
    """The perfect reading of the case through the LLM reader's own step from an answer to a Document (supplier_llm._document), with
    the PDF's text lines and the case's decimal convention: each value worked out from its text and checked against its line."""
    spec, lines = SPECS[case], lines_of(case)
    reading = perfect_reading(spec, basis_on_the_line_only=basis_on_the_line_only)
    doc = _document(reading, "confirmation", DECIMAL_COMMA[spec.confirmation.language], lines, source_file=f"{case}_conf.pdf", pages=1,
                    reader="printed")
    return doc, score_reading(doc, expected_fields(SPEC_DIR / f"{case}.json"), lines)


@pytest.mark.parametrize("case", CASES)
def test_the_screen_finds_no_miss_in_the_values_beside_the_basis(case):
    """The printed reading (each value as printed, with its text line as its source, and a basis only where the line prints it) gives
    every value but the basis its expected normal form, each certain and cited right. A miss here is a form printed on a document
    that a normaliser does not read (README.md, "The screen")."""
    doc, score = read_printed(case, basis_on_the_line_only=True)
    assert [error for error in score.errors if error["field"] != "price_basis"] == []
    values = [getattr(doc, name) for name in ("po_reference", "version_hint", "supplier", "document_date", "currency", "incoterm")]
    values += [getattr(line, name) for line in doc.lines for name in type(line).model_fields if name not in ("line_id", "price_basis", "pack")]
    assert [value.text for value in values if value.uncertain] == []


@pytest.mark.parametrize("case", CASES)
def test_the_expected_reading_scores_every_field_and_every_source_right(case):
    """The reading of a perfect reader under prompt version 2, the title's or the words' basis on every line it covers, scores 1.0 on
    the fields and on the sources: every basis text the set prints reads as the expected basis."""
    doc, score = read_printed(case, basis_on_the_line_only=False)
    assert (score.errors, score.field_accuracy, score.source_accuracy) == ([], 1.0, 1.0)
    assert [line.price_basis.value for line in doc.lines] == [line.price_basis.value for line in SPECS[case].expected.lines]


# --- the settlement of the readings ---

def settled_reading(case: str, basis_on_the_line_only: bool) -> list[tuple]:
    """The perfect reading of the case, or its printed reading, through the LLM reader's step from an answer to a Document and the
    settlement of the price basis with the rows of its PDF (aid/readers/price_basis.py): each line's id, basis, origin, and the basis
    of its doubt with what gives it."""
    spec, pdf = SPECS[case], OUT / f"{case}_conf.pdf"
    rows = extract_rows(pdf)
    doc = _document(perfect_reading(spec, basis_on_the_line_only), "confirmation", DECIMAL_COMMA[spec.confirmation.language],
                    [row.line for row in rows], source_file=pdf.name, pages=1, reader="llm:practice:v2")
    return [(line.line_id, line.price_basis.value, line.price_basis.origin,
             (line.price_basis.doubt.basis, line.price_basis.doubt.by) if line.price_basis.doubt is not None else None)
            for line in settle(doc, rows).lines]


def settled_part(case: str) -> list[tuple]:
    """The spec's settled part in the same form: its "proven" is the basis of a doubt by the amount."""
    return [(s.line_id, s.value, s.origin, (s.proven, "amount") if s.proven is not None else None) for s in SPECS[case].settled]


@pytest.mark.parametrize("case", CASES)
def test_the_expected_reading_settles_as_the_spec_says(case):
    """The reading of a perfect reader under prompt version 2, the spec's expected reading, settles to the spec's settled part: each
    line's basis, its origin and its doubt."""
    assert settled_reading(case, basis_on_the_line_only=False) == settled_part(case)


@pytest.mark.parametrize("case", CASES)
def test_the_printed_reading_settles_as_the_spec_says_but_for_a_basis_only_in_words(case):
    """The printed reading gives a basis only where the line prints one, so the code finds a title's basis by itself, and settles as
    the spec says, but for PB04: its basis stands in words above the table, which no code reads, so its lines are assumed per one.
    PB03's title "Price per 1,000" is read: "1,000" is a number with a thousands mark and no decimals, no price, so its row is a row
    of titles, and its lines take the title's per 1000 (origin title), which their amounts confirm."""
    expected = settled_part(case)
    if case == "PB04":
        expected = [(line_id, "1", "assumed", None) for line_id, *_ in expected]
    assert settled_reading(case, basis_on_the_line_only=True) == expected


def test_the_readme_names_the_known_limits_of_the_price_basis_and_the_cases_that_show_them():
    """The README lists where the settlement can still go wrong, as the manual does, and names the cases of the set that show it:
    PB04's printed reading (a basis only in words) and PB07 line 4 (a basis equal to the quantity)."""
    readme = (PRACTICE / "README.md").read_text(encoding="utf-8")
    limits = readme[readme.index("## Known limits of the price basis"):readme.index("## The specs")]
    assert limits.count("\n- ") == 6 and "PB04" in limits and "PB07 line 4" in limits
    for words in ("in words", "per 10 or per 50", "equal to the line's quantity", "net price column", '"E-Preis"', '"Preiseinheit"',
                  "may close by itself"):
        assert words in limits, words
