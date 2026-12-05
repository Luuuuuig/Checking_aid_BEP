"""The practice set of the price basis: purchase orders and order confirmations drawn from the specs, each confirmation stating its
price basis in a way of its own.

In the timed evaluation run of 4 December 2026 the first case with the aid was a confirmation that stated its price basis only in the
title of its price column. The reader gave no basis for any line, so the comparison left every price of the case uncompared as
"unknown price basis" (P29). The made-up set (aid/madeup) prints every basis on its line, so it could not show this. This set has ten
cases, PB01 to PB10: a basis in the title of the price column or in words for the whole document, no basis at all, a basis that only
the line amounts prove, a title that a line amount contradicts, a basis on every line, one of which its line amount contradicts, and a
confirmation with line totals only. aid/basis_practice/README.md describes them.

Each case is one JSON spec in aid/basis_practice/spec (PracticeSpec):
- the PO, drawn in the made-up PO layout po_madeup with the drawing of aid.madeup.generate (po_pages), so that the aid's PO reader
  reads it as it reads a made-up PO; every PO line states its basis;
- the confirmation, in a layout of its own that the spec gives as printed: its header rows, rows of words above the table, the
  titles of its columns and the text of every cell;
- the expected reading: what a perfect reader gives under version 2 of the reader's prompt, every value in normal form with its text
  as printed and the text line it stands on. A basis printed once, in the title of the price column or in words for the whole
  document, stands on every line it covers, with that title or those words as its text and their line as its source; a document
  that prints no basis anywhere has none. The bake-off scores a reading against this part;
- the settled basis of each line: the basis the aid must have after it settles the price basis of the confirmation, where it
  comes from ("title" for a title or words, "amount" when only the line amount proves it, "assumed" when nothing states it, and
  null for a basis printed on the line itself), and the basis the line amount proves where that differs from the stated one.

generate() checks every spec, then draws every case into a folder: <case>_po_v<n>.pdf for each PO version and <case>_conf.pdf.

    python3 -m aid.basis_practice.generate --spec aid/basis_practice/spec --out aid/basis_practice/out

The output is the same byte for byte on every run and every system: reportlab runs in its invariant mode and draws with the standard
fonts only. perfect_reading() gives the answer of a perfect reader in the reading schema of the LLM reader, for the tests and for the
bake-off of the set.
"""
import argparse
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from reportlab.pdfbase.pdfmetrics import stringWidth

from aid.madeup.generate import (BODY, BOLD, CONTENT_WIDTH, GAP, REGULAR, Basis, Day, Language, Money, Number, Row, Text, Unit, pdf_bytes,
                                 po_pages)
from aid.readers.supplier_llm import Reading, ReadLine, ReadValue
from aid.schema import SourceRef

# ---------------------------------------------------------------- the spec

ItemCode = Annotated[str, StringConstraints(pattern=r"^PB-\d{4}$")]
Printable = Annotated[str, StringConstraints(pattern=r"^\S+( \S+)*$")]       # printed text: no spaces around it, single spaces inside
# What a column of the confirmation holds: a field of a reading's line, or "amount", the line amount (the quantity times the net
# price over the basis, or a line total where no price is printed), which is no field of the aid.
Cell = Literal["line_id", "item_code", "description", "quantity", "unit", "unit_price", "price_basis", "discount_pct", "net_price", "amount",
               "delivery_date"]
Origin = Literal["title", "amount", "assumed"]
HEADER_FIELDS = ("po_reference", "version_hint", "supplier", "document_date", "currency", "incoterm", "capture_date")
LINE_FIELDS = ("item_code", "description", "quantity", "unit", "unit_price", "price_basis", "discount_pct", "net_price", "delivery_date")


class _Spec(BaseModel):
    model_config = ConfigDict(extra="forbid")   # a misspelled key in a spec fails instead of being ignored


class PoLine(_Spec):
    """A line of the PO, in normal form: the fields of a made-up PO line (aid.madeup.generate.PoLine) with a code of this set."""
    line_id: str
    item_code: ItemCode
    description: str
    quantity: Number
    unit: Unit
    unit_price: Money
    price_basis: Basis                           # every PO line of the set states its basis
    delivery_date: Day


class PoVersion(_Spec):
    version: int
    version_date: date
    lines: list[PoLine]


class Po(_Spec):
    po_number: str
    supplier: str
    currency: Literal["EUR"]
    incoterm: str
    buyer_authorization_exceeded: bool          # the PO total is above the made-up test limit in aid/tests/conftest.py
    versions: list[PoVersion]


class Column(_Spec):
    """A column of the confirmation's table: its title as printed, what its cells hold, and whether its title and cells stand from
    its left edge or flush right."""
    title: Printable
    cell: Cell
    align: Literal["left", "right"] = "left"


class Confirmation(_Spec):
    """The supplier's confirmation as printed. `header` holds the rows above the table from the top: the supplier's name and the
    document's title, both in bold, and then a row for each value of the header. `words` are rows of words between the header and
    the table, such as a sentence that states the basis of every price. `lines` gives the text of each cell of each line by what the
    cell holds; a cell the line leaves empty is left out."""
    layout: Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]+$")]      # a name of its own, one layout to each case
    language: Language
    header: list[Printable] = Field(min_length=2)
    words: list[Printable] = []
    columns: list[Column]
    lines: list[dict[Cell, Printable]]

    @model_validator(mode="after")
    def _cells_have_columns(self):
        cells = [column.cell for column in self.columns]
        if len(set(cells)) != len(cells):
            raise ValueError("two columns hold the same cell")
        for line in self.lines:
            if "line_id" not in line:
                raise ValueError("every line of the set prints its number")
            if missing := set(line) - set(cells):
                raise ValueError(f"line {line['line_id']} has a cell without a column: {', '.join(sorted(missing))}")
        return self


class Printed(_Spec):
    """One value of the expected reading: the value in normal form (aid/schema.py), the text as printed and the text line it is
    printed on, counted as aid.readers.pdf_text.extract_lines counts it. A value the document does not print has none of them."""
    value: str | None = None
    text: str | None = None
    page: Annotated[int, Field(ge=1)] | None = None
    line: Annotated[int, Field(ge=1)] | None = None

    @model_validator(mode="after")
    def _all_or_nothing(self):
        if (self.value is None, self.page is None, self.line is None) != (self.text is None,) * 3:
            raise ValueError("a printed value has a value, a text, a page and a line; one that is not printed has none of them")
        return self


class ExpectedLine(_Spec):
    line_id: Printed
    item_code: Printed
    description: Printed
    quantity: Printed
    unit: Printed
    unit_price: Printed
    price_basis: Printed
    discount_pct: Printed
    net_price: Printed
    delivery_date: Printed

    @property
    def row(self) -> tuple[int, int]:
        """The page and the text line of the line's own row: where its number is printed."""
        return self.line_id.page, self.line_id.line

    @property
    def basis_on_its_row(self) -> bool:
        """Whether the line prints its basis on its own row (a Per column, or a basis inside the price), as rule 1 of the settlement
        takes it; False for a basis printed in a title or in words, and for no basis."""
        return self.price_basis.text is not None and (self.price_basis.page, self.price_basis.line) == self.row


class Expected(_Spec):
    """The reading a perfect reader gives under version 2 of the reader's prompt (see the module docstring)."""
    po_reference: Printed
    version_hint: Printed
    supplier: Printed
    document_date: Printed
    currency: Printed
    incoterm: Printed
    capture_date: Printed
    lines: list[ExpectedLine]


class Settled(_Spec):
    """The basis of one line after the settlement: its value ("1" for an assumed basis), where it comes from (None for a basis on
    the line itself, and for a line without a price, which gets none), and the basis the line amount proves where it differs from
    the stated basis (the doubt that sends the price to the buyer)."""
    line_id: str
    value: Basis | None
    origin: Origin | None = None
    proven: Basis | None = None


class PracticeSpec(_Spec):
    case_id: Annotated[str, StringConstraints(pattern=r"^PB\d{2}$")]
    about: str
    po: Po
    confirmation: Confirmation
    expected: Expected
    settled: list[Settled]

    @model_validator(mode="after")
    def _conventions(self):
        """PO number 2504NN and item codes PB-NN<two-digit line number>, as the README says; the expected reading and the settled
        basis have the confirmation's lines in its order; and the settled basis follows from the expected reading by the rules of
        the settlement, which never replaces a basis the reading gives (see _check_settled)."""
        number = self.case_id[-2:]
        if self.po.po_number != f"2504{number}":
            raise ValueError(f"{self.case_id} has PO number {self.po.po_number}")
        for version in self.po.versions:
            for line in version.lines:
                if line.item_code != f"PB-{number}{int(line.line_id):02d}":
                    raise ValueError(f"{self.case_id} PO line {line.line_id} has item code {line.item_code}")
        printed = [line["line_id"] for line in self.confirmation.lines]
        for line in self.confirmation.lines:
            if not line.get("item_code", "").startswith(f"PB-{number}"):
                raise ValueError(f"{self.case_id} confirmation line {line['line_id']} has a code outside block {number}")
        if [line.line_id.text for line in self.expected.lines] != printed:
            raise ValueError(f"{self.case_id}: the expected reading does not have the confirmation's lines {printed}")
        if [settled.line_id for settled in self.settled] != printed:
            raise ValueError(f"{self.case_id}: the settled basis does not have the confirmation's lines {printed}")
        for line, settled in zip(self.expected.lines, self.settled):
            _check_settled(self.case_id, line, settled)
        return self


def _check_settled(case_id: str, line: ExpectedLine, settled: Settled) -> None:
    """The settled basis of a line agrees with its expected reading. A basis the reading gives is kept as it is: on the line's own
    row it has no origin (rule 1), elsewhere (a title or words) the origin "title" (rule 2); a line amount may only add the basis it
    proves beside it. A line without a basis but with a price gets the basis its amount proves (rule 3) or, without a proof, "1" as
    assumed (rule 4). A line without a price gets nothing."""
    where = f"{case_id} line {settled.line_id}"
    if settled.proven is not None and settled.proven == settled.value:
        raise ValueError(f"{where}: a proven basis is given only where it differs from the stated one")
    basis = line.price_basis
    if basis.value is not None:
        origin = None if line.basis_on_its_row else "title"
        if (settled.value, settled.origin) != (basis.value, origin):
            raise ValueError(f"{where}: the reading's basis {basis.value} is kept as it is, with the origin {origin}")
        return
    if settled.proven is not None:
        raise ValueError(f"{where}: a proof against a stated basis needs a stated basis")
    if line.unit_price.value is None and line.net_price.value is None:
        if (settled.value, settled.origin) != (None, None):
            raise ValueError(f"{where}: a line without a price gets no basis")
    elif settled.origin not in ("amount", "assumed") or settled.value is None or settled.origin == "assumed" and settled.value != "1":
        raise ValueError(f"{where}: a priced line without a basis gets the basis its amount proves or 1 as assumed")


def load_specs(spec_dir: Path) -> list[PracticeSpec]:
    """Every spec of the folder, in the order of the case ids. Each file is named after its case and each case has a layout of
    its own."""
    paths = sorted(Path(spec_dir).glob("*.json"))
    specs = [PracticeSpec.model_validate_json(path.read_text(encoding="utf-8")) for path in paths]
    for path, spec in zip(paths, specs):
        if path.stem != spec.case_id:
            raise ValueError(f"{path.name} holds case {spec.case_id}")
    layouts = [spec.confirmation.layout for spec in specs]
    if len(set(layouts)) != len(layouts):
        raise ValueError("two cases have the same layout; each case has a layout of its own")
    return specs


# ---------------------------------------------------------------- drawing

GUTTER = 10                                      # points between the widest text of a column and the next column
TITLE_SIZE, NAME_SIZE = 12, 14                   # the document's title and the supplier's name, both in bold


def _width(text: str, font: str = REGULAR) -> float:
    return stringWidth(text, font, BODY)


def _columns(conf: Confirmation) -> list[tuple[Column, float, float]]:
    """Each column with its left edge and its width: the widest of its title (in bold) and its cells, and GUTTER points. A
    right-aligned text so ends GUTTER points before the next column, and a left-aligned one at least as far before it, more than
    the 3 points within which pdfplumber joins two texts into one word."""
    placed, x = [], 0.0
    for column in conf.columns:
        width = max([_width(column.title, BOLD)] + [_width(line[column.cell]) for line in conf.lines if column.cell in line]) + GUTTER
        placed.append((column, x, width))
        x += width
    if x - GUTTER > CONTENT_WIDTH:
        raise ValueError(f"the table is {x - GUTTER:.0f} points wide, more than the {CONTENT_WIDTH:.0f} points of the page")
    return placed


def _cell(column: Column, x: float, width: float, text: str, font: str = REGULAR) -> Text:
    """The text in its column: from the column's left edge, or flush right GUTTER points before the column's right edge."""
    return Text(x + width - GUTTER - _width(text, font), text, font) if column.align == "right" else Text(x, text, font)


def _fitting(text: str, size: float = BODY, font: str = REGULAR) -> str:
    if stringWidth(text, font, size) > CONTENT_WIDTH:
        raise ValueError(f"{text!r} is wider than the page")
    return text


def confirmation_pages(spec: PracticeSpec) -> list[list[Row]]:
    """The confirmation on one page: the supplier's name and the title in bold, the other header rows, the rows of words, then the
    table: its row of column titles in bold with a rule under it and a row for each line. Each row is one text line of
    extract_lines, so the n-th row is text line n."""
    conf = spec.confirmation
    name, title, *values = conf.header
    header = [Row([Text(0, _fitting(name, NAME_SIZE, BOLD), BOLD, NAME_SIZE)]), Row([Text(0, _fitting(title, TITLE_SIZE, BOLD), BOLD, TITLE_SIZE)])]
    header += [Row([Text(0, _fitting(text))]) for text in values]
    words = [Row([Text(0, _fitting(text))], gap=GAP if n == 0 else 0) for n, text in enumerate(conf.words)]
    columns = _columns(conf)
    titles = Row([_cell(column, x, width, column.title, BOLD) for column, x, width in columns], gap=GAP, rule=True)
    body = [Row([_cell(column, x, width, line[column.cell]) for column, x, width in columns if column.cell in line]) for line in conf.lines]
    return [header + words + [titles] + body]


def row_texts(spec: PracticeSpec) -> dict[tuple[int, int], str]:
    """The text of each text line of the confirmation by (page, line), as extract_lines joins it: its texts left to right, joined by
    single spaces."""
    return {(page, number): " ".join(text.text for text in sorted(row.texts, key=lambda text: text.x))
            for page, rows in enumerate(confirmation_pages(spec), 1) for number, row in enumerate(rows, 1)}


def case_files(spec: PracticeSpec) -> list[tuple[str, bytes]]:
    """The files of one case, as (file name, content): the PDF of each PO version and the confirmation."""
    case = spec.case_id
    files = [(f"{case}_po_v{v.version}.pdf", pdf_bytes(po_pages(spec, v), f"{case} PO version {v.version}")) for v in spec.po.versions]
    return files + [(f"{case}_conf.pdf", pdf_bytes(confirmation_pages(spec), f"{case} order confirmation"))]


def generate(spec_dir: Path, out_dir: Path) -> list[Path]:
    """Draw every case of spec_dir into out_dir; returns the files written. Every spec is read and drawn before out_dir is made, so
    that a spec that fails writes nothing."""
    files = [file for spec in load_specs(spec_dir) for file in case_files(spec)]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, content in files:
        (out_dir / name).write_bytes(content)
    return [out_dir / name for name, _ in files]


# ---------------------------------------------------------------- the reading of a perfect reader

def perfect_reading(spec: PracticeSpec, basis_on_the_line_only: bool = False) -> Reading:
    """The answer of a perfect reader of the confirmation, in the reading schema of the LLM reader (aid/readers/supplier_llm.py): the
    expected reading, each value with its text as printed and its text line as its source, quoting the whole line. With
    basis_on_the_line_only, a basis that a line does not print on its own row is left out, as a reader that never fills in a value
    from another line gives it: the "printed reading" of the screen (README.md), with which the code of the settlement must find
    a title's basis by itself."""
    texts = row_texts(spec)

    def read(printed: Printed) -> ReadValue:
        if printed.text is None:
            return ReadValue(text=None, source=None, uncertain=False)
        source = SourceRef(page=printed.page, line=printed.line, text=texts[printed.page, printed.line])
        return ReadValue(text=printed.text, source=source, uncertain=False)

    lines = []
    for line in spec.expected.lines:
        values = {name: read(getattr(line, name)) for name in LINE_FIELDS}
        if basis_on_the_line_only and not line.basis_on_its_row:
            values["price_basis"] = read(Printed())
        lines.append(ReadLine(line_id=line.line_id.text, **values))
    header = {name: read(getattr(spec.expected, name)) for name in HEADER_FIELDS}
    return Reading(language=spec.confirmation.language, lines=lines, **header)


def main(argv: list[str] | None = None) -> int:
    """The command line: python3 -m aid.basis_practice.generate --spec aid/basis_practice/spec --out aid/basis_practice/out."""
    parser = argparse.ArgumentParser(description="Draw the practice set of the price basis from its specs.")
    parser.add_argument("--spec", type=Path, default=Path("aid/basis_practice/spec"), help="folder of the case specs")
    parser.add_argument("--out", type=Path, default=Path("aid/basis_practice/out"), help="folder for the documents")
    args = parser.parse_args(argv)
    files = generate(args.spec, args.out)
    print(f"{len(files)} files in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
