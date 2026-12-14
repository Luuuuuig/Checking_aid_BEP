"""The price basis of each line of a supplier's order confirmation, settled before its price is compared with the purchase order.

A price basis is the number of units a price is for: per 1, per 100, per 1000. A supplier states it on a line (a Per column, or
"12,50 / 100 st" in the price cell), once for many lines (the title of the price column, such as "Prijs/eenh.", or a sentence, such as
"Alle prijzen zijn per 10 stuks"), or not at all; and a line amount shows the basis that the supplier priced with. A reader reads what
each line prints. The confirmation that stopped the evaluation run of 4 December stated its basis only in the title of its price
column: the reader gave none, and the comparison left every price uncompared, "unknown price basis".

settle(doc, rows) settles the basis of each confirmation line with a certain price, in the supervisor's order:

1. the basis stated on the line;
2. the basis stated in the title of the price column, or in words;
3. the basis that the line's own amount proves: quantity times price divided by the basis is the line amount printed on the line,
   for exactly one basis of 1, 10, 100 or 1000 (or the basis stated);
4. none of these: per one unit, as Yijie decided on 4 December for a confirmation that states no basis anywhere.

The record keeps where a basis came from in DocValue.origin when the line does not state it: "title" (a title or words), "amount"
or "assumed". When the basis stated on the line, in a title or in words disagrees with the amount, or the basis the reader read in
a title with the title as the aid reads it, the basis is in doubt: DocValue.doubt (BasisDoubt) holds the other basis, and the basis is
marked uncertain, so that the comparison leaves the price uncompared and the price goes to the buyer.

Where a value stands. `rows` are the text rows of the PDF (pdf_text.extract_rows); a scan and an image have none. On a PDF with rows a
value stands on the row of its source's page that holds the text its source quotes (case and white space aside, as find_source
compares) nearest the line its source names, that line itself first and the upper of two rows as near, so that a short quote such as
"100" does not land on a title or a header row above; else on the page and line its source names, which are the model's own numbers on
a scan or an image as well. The rows of the document's lines, its line rows, are on a PDF with rows the rows where the quotes of the
unit prices, net prices, quantities and item codes of all its lines are found (not the descriptions, so a description wrapped onto a
second row adds no line row); a value whose quote no row holds marks no line row, since the line its source names is then the model's
own count, which can be the row of the titles or one above it. On a scan or an image they are the places of those values by the model's
own page and line numbers.

The title of the price column, as the aid reads it (rows only). The titles are taken once per document, from the one or two rows right
above the first line row: the row right above it, and the row above that one when it stands as close (within 2 points more); neither
may be a line row, and a row with a label (a word with a colon), a date or a price (a number with two decimals or more and no thousands
mark) holds no titles. Of these the row with the most titles, at least two, holds the titles, and the row under it, when it is the
other of the two, is a second title line ("Prijs" over "per 100"); a row above the row of the titles never is, so a page header
("Seite 1/2") or a sentence printed right above the titles is no title. A row's titles are its words cut where two words stand further
apart than an average character of theirs. Every page of the document uses these titles, as one layout keeps its columns where they
are, so a page header over the price column of a later page is no title. The price column of a certain unit price or net price is the
title that its words on its row overlap most, else the last title that begins at or before their middle (as the parser and the PO
layout reader place a cell); it runs to the next title, and the words of the second title line whose middle lies within it belong to it
too. That last title is refused when its column also holds the line's own quantity or unit on the price's row (the words there, the
price's own aside, hold its text as whole words, case aside): it is the title of the unit or the quantity column ("ME", "Eenh.",
"Einheit") beside a price title printed right of its prices, and that price then has no title. Each part reads with normalize_basis, a
number alone ("2026") being no basis, and a page number ("Pagina 1/2", "Seite 1 von 2") and a month and year ("Stand 12/2026") left out
of a part before it is read, so that "per 100 (01/2027)" still gives per 100. Within the title of one price column, a part that gives
per one by a word alone, with no digit in its text ("Unit price", "Prijs/eenh."), gives way to a part that states a number ("(per 100)"
under "Unit price"), not to one with a "/" between two digits left once its page number and its month and year are left out ("1/2",
"1/100"). All the parts of both price columns that give a basis, but a part that gives way, must give one, which is the title's basis,
with the part as its text and the row it stands on as its source (the lower row first); two different ones disagree: two parts with
numbers ("per 100" under "Prijs/1000"), or the titles of the unit price and of the net price ("Prijs/eenh." and "Netto/1000").

The amount (rows only; the quantity and the price certain). The money of a line is each word right of the price on the price's row
that holds an amount with exactly two decimals (comparison._AMOUNT) written with the price's own decimal mark, or with either mark
when the price prints no decimals; not a percentage (a "%" in the word or in the word after it), not a day without its year
("18.12."), not the first word that is the line's printed net price (the net price column) when the reader read one, and not equal
to the quantity, the discount or the stated basis. The line's amount for a basis b is its net price (its unit price less its
discount when it has none, as it is or rounded to two, three or four decimals) times the quantity divided by b, rounded half up to the
cent; b of 1, 10, 100, 1000 and the basis stated is proven when its amount is among the money and no other b has the same amount. The
amount proves a basis when exactly one b is proven, with that money word as its text and the price's row as its source. A b equal to
the line's quantity, whose amount is the net price itself, is tried only where the amount can put a basis in doubt: the amount never
fills or confirms a basis equal to the quantity.

The rules, for a line whose price (its net price if it states one, else its unit price) has a value and is certain; any other line
has no price to settle a basis for and is left as it is:
- A certain basis on the price's own row, its text standing there as whole words or right after a "/" and not as the start of a
  longer number ("100" in "100,00", "1" in "1,25"), or a basis and a price that both have no source (an answer that gives whole
  Documents), is the basis on the line: kept as it is.
- A certain basis on a row that is no line row (a title or a sentence) is kept with origin "title"; when the title as the aid reads it
  gives another basis, or the titles of the price columns disagree, the title that gives another basis is its doubt. Where its quote is
  found, its text must stand on that row so (as whole words or right after a "/", not as the start of a longer number), or over that
  row and the row before or after it together while whole on neither alone (a sentence wrapped over two rows): a "100" carried from a
  line and cited on the row of the titles, or found by a short quote in a number on a header row, is no title.
- Any other certain basis (one carried from another line's row) is not placed: it counts as uncertain. An uncertain basis with a
  value is settled by the title that gives the same basis (origin "title", the title's text and row), else by the amount that proves
  it (origin "amount"), which is in doubt by the title when a title of its price columns states another basis (the title then
  disagrees with the amount); else it stays uncertain, and an amount that proves another basis is its doubt.
- A basis with a text that reads as no basis ("doos"), on a row that is no line row, is replaced by the title's basis. Without a
  title that states a basis, such a text that holds no digit and stands, as whole words, on the row where its quote is found, a row
  that is no line row (the title of the price column itself, "Prijs", "Price", which the prompt lets the reader give for a basis
  printed once for a column) states no basis: the line is then settled as one that states none, by the next rule but one. Any other
  such text stays: one on the line's own row, one whose quote no row holds, one that is not on the row of its quote, and one that
  holds a digit.
- A basis marked uncertain without a value or a text (one the model saw and could not read) is left as it is: nothing fills it.
- A line that states no basis at all (no value, no text, and not marked uncertain) takes the title's basis (origin "title"); when its
  price columns' titles disagree, its basis has no value, the titles' texts joined by " / " and the lower title row as its source,
  and is uncertain, never assumed. Without a title the amount fills it (origin "amount"), and without either it is per one:
  DocValue(value="1", origin="assumed").
- A basis kept or settled certain by the first two rules or by a title is in doubt when the amount proves another basis.
A basis with a value, or one marked uncertain without a text, is never replaced by an assumed one, and neither is one with a text,
but for the title without a digit of the rule above. On a scan or an image (no rows) only
the first two rules hold, by the model's own page and line numbers, a basis that cannot be placed stays as it was read, and a line
that states no basis is assumed per one. settle gives a new Document and never changes the one it is given; a line whose basis has
an origin or a doubt was settled before and is left as it is, so a settled Document settles to itself. A Document of another kind
than a confirmation is returned as it is.

Known limits. On a scan or an image a basis carried from another line and cited on the line's own row passes as on the line, and on a
PDF one passes when the line's own row prints the same number as a whole word (a line number "10", a quantity "100"), though not inside
a longer number ("100,00", "1,25"). So a whole basis that the line's own Per cell prints with decimals ("100,00", "1,00") and that the
reading gives as "100" or "1" is not the basis on the line either: it is uncertain unless the title or the amount gives the same. A
line printed over two rows, its basis on another row than its price (the row of its item code), is not placed: its basis is uncertain
unless the title or the amount gives the same. The aid reads a title itself only in the one or two rows right above the first line row,
the first order line of the first page that has one: a table on a later page, even one in another layout, is read with those titles,
and a title anywhere else (further above the first line, as when a row between the titles and the line has more space above it than
under it, or on a scan or an image) counts only where the reading gives it on each line. A title the aid does not find gives no basis:
the line then takes the basis of the title the aid does read over its price column, when that gives one, else it is proven by its
amount, or assumed per one by Yijie's rule, and compared, so a price that matches under that basis while the document states another
can hide a real difference in price; the frozen scoring manual counts a price whose basis only the amount proves, or no document
states, as one that cannot be settled (the protocol's note Y26, What the result may say). A description that prints the price's own
text ("Kabel 12,50 m rol" priced 12,50) places that line's price at the description, so no title is read for it. A row printed between
the row of the titles and the first line (a sentence there) is read as a second title line, as a title of two lines is, its words over
the price column counting as the price column's title, and a number among them outweighs a title above that names a unit price by a
word only (a page number there, "Pagina 1/2", is no basis); and a title over two rows whose
basis stands in the row above the row with the titles is not read by the code. So a price column title that names a unit price ("Unit
Price", "Einzelpreis", "Prijs/eenh.", "Preis/ME") gives per one, read in a column title, also when a row right above the titles states
another basis (a sentence, or the upper row of a title over two rows): without line amounts the price is then compared per one, an
amount that proves the other basis puts it in doubt, and the words count only where the reading gives them, which that title then puts
in doubt. A line whose values all quote texts that no row holds marks no line row, so a basis carried from that line and cited on its
row passes as read in a title or in words; and when that line is the first order line and stands more than 2 points further below the
titles than the next line stands below it, the titles are looked for above the next line and not found (the first line's row holds a
price, and the row of the titles stands too far above it), so no line has a title and an empty reading is proven by its amount or
assumed per one. One character of a quote of the whole line that the reading writes otherwise than the text layer ("x" for "×", "O" for
"Ø") is enough for this. A price title printed right of prices printed flush left, which overlap no title, is not read by the code when
the column left of it holds the line's own quantity or unit: an empty reading is then proven by its amount or assumed per one. Where
that column does not print the quantity or the unit as whole words as the reading gives them ("Stück" read as "Stk", "250,00" as "250",
"250Stk" with the two glued, or the unit in brackets or before a slash, "(Stk)", "Stk/"), its title is still taken for the price
column's: an empty reading then takes per one from "ME", "Eenh.", "Einheit" or "Einh.", and a reading of the price column's own title is
put in doubt by it. And where the price's own column prints the line's quantity as a whole word ("v.a. 1" on a line of one piece), that
column is refused as well, and the line is proven by its amount or assumed per one. A price cell wrapped onto a second row is read as a
title row, and "title" also stands for a basis stated in words. The amount never proves a basis equal to the line's quantity, since that
amount is the net price itself, which a net price column that the reader leaves out also prints (100 at 4,80 less 3 % make 4,66 a piece
and 4,66 per 100). So a line of 100 pieces priced per 100 whose amount prints as its price, and which states no basis, is assumed per
one: against a purchase order at its real price its price shows as different, to the buyer, and against one that prints the same number
per one it matches. A line of one piece takes per one as assumed rather than from its amount. Such an amount still puts a basis the line
states in doubt (a net price column left out on a line of 100 pieces puts a stated per one in doubt), which sends the price to the
buyer.

fill_po_basis(po) gives the copy of a purchase order that the comparison reads: a line that states no basis is per one, as the code
counts it everywhere else (aid/routing.py, aid/execution/by_hand.py), so that a settled basis such as per 100 is converted to it.
"""
import re
import unicodedata
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from aid.comparison import _AMOUNT, _printed_price
from aid.readers.pdf_text import TextRow, TextWord, _squash
from aid.schema import (_NUMBER, _SPACES, BasisDoubt, DocLine, DocValue, Document, SourceRef, normalize_basis, normalize_date,
                        normalize_number)

CANDIDATES = (1, 10, 100, 1000)                     # the bases an amount can prove, besides the basis stated
_CENT = Decimal("0.01")
_SHORT_DATE = re.compile(r"[0-9]{1,2}\.[0-9]{1,2}\.")       # a day without its year: "18.12."
_NUMBER_ALONE = re.compile(r"\s*[0-9][0-9.,' ]*\.?\s*")      # a title that is a number and nothing else ("2026") states no basis

Place = tuple[int, int]                             # (page, line), as extract_lines numbers the lines


@dataclass(frozen=True)
class _Found:
    """A basis the aid reads in the document: in a title (the title as printed and its row) or in a line amount (the amount as
    printed and the price's row)."""
    basis: str
    text: str
    source: SourceRef


def settle(doc: Document, rows: list[TextRow]) -> Document:
    """The confirmation `doc` with the price basis of each line settled by the rules of the module docstring, as a new Document.
    `rows` are the text rows of its PDF (extract_rows), [] for a scan or an image. A Document of another kind is returned as it is."""
    if doc.kind != "confirmation":
        return doc
    settled = doc.model_copy(deep=True)
    reading = _Reading(settled, rows)
    for line in settled.lines:
        line.price_basis = reading.basis(line)
    return settled


def fill_po_basis(po: Document) -> tuple[Document, list[str]]:
    """A copy of the purchase order in which each line whose price basis is DocValue() (no value, and not marked unreadable) is per
    one, DocValue(value="1"), and the ids of those lines, for the comparison only."""
    filled, ids = po.model_copy(deep=True), []
    for line in filled.lines:
        if line.price_basis.value is None and not line.price_basis.uncertain:
            line.price_basis = DocValue(value="1")
            ids.append(line.line_id)
    return filled, ids


class _Reading:
    """One confirmation with the text rows of its PDF: where its values stand, the rows of its lines and the rows of its titles."""

    def __init__(self, doc: Document, rows: list[TextRow]):
        self.rows = rows
        self.at_place = {(row.line.page, row.line.line): row for row in rows}
        self.data = {place for line in doc.lines for value in (line.unit_price, line.net_price, line.quantity, line.item_code)
                     if (place := self._line_row(value)) is not None}
        self.titles, self.second = self._title_rows()

    def at(self, value: DocValue) -> Place | None:
        """Where a value stands (the module docstring); None for a value without a source."""
        if value.source is None:
            return None
        return self._found(value.source) or (value.source.page, value.source.line)

    def _line_row(self, value: DocValue) -> Place | None:
        """The line row that a value of an order line marks (the module docstring): with rows the row where its quote is found, and
        none when no row holds the quote; on a scan or an image (no rows) its own page and line, at()."""
        if not self.rows:
            return self.at(value)
        return self._found(value.source) if value.source is not None else None

    def _found(self, source: SourceRef) -> Place | None:
        """The row of the source's page that holds the text it quotes nearest the line it names, that line itself first and the upper
        of two rows as near; None without rows, and when no row holds the quote."""
        wanted = _squash(source.text)
        if not self.rows or not wanted:
            return None
        holding = [row.line.line for row in self.rows if row.line.page == source.page and wanted in _squash(row.line.text)]
        if not holding:
            return None
        return source.page, min(holding, key=lambda number: (abs(number - source.line), number))

    def basis(self, line: DocLine) -> DocValue:
        """The line's price basis, settled."""
        basis, price = line.price_basis, _printed_price(line)
        if basis.origin is not None or basis.doubt is not None or price.value is None or price.uncertain:
            return basis                            # settled before, or no price to settle a basis for
        where, price_at = self.at(basis), self.at(price)
        if not self.rows:
            return self._on_a_scan(basis, where, price_at)
        titles = self._titles(line)
        title = titles[0] if len(titles) == 1 else None
        if basis.value is not None and not basis.uncertain:
            if where is None and price_at is None or where is not None and where == price_at and self._on_row(basis.text, price_at):
                return self._checked(line, basis)                                   # 1. on the line
            if where is not None and where != price_at and where not in self.data and self._read_there(basis, where):   # 2. as read
                other = _another(titles, basis.value)
                if other is not None:
                    return basis.model_copy(update={"origin": "title", "uncertain": True, "doubt": _doubt(other, "title")})
                return self._checked(line, basis.model_copy(update={"origin": "title"}))
        if basis.value is not None:                                                 # unverified, or not placed
            if title is not None and title.basis == basis.value:
                return self._checked(line, _settled(title, "title"))
            proof = self._proof(line, basis.value, settles=True)
            if proof is not None and proof.basis == basis.value:
                other = _another(titles, basis.value)           # a title that disagrees with the amount: to the buyer
                proven = _settled(proof, "amount")
                return proven if other is None else proven.model_copy(update={"uncertain": True, "doubt": _doubt(other, "title")})
            return basis.model_copy(update={"uncertain": True, "doubt": _doubt(proof, "amount") if proof is not None else None})
        if basis.text is not None:                                                  # a text that reads as no basis
            if where not in self.data and title is not None:
                return self._checked(line, _settled(title, "title"))
            found = self._found(basis.source) if basis.source is not None else None
            if found is None or found in self.data or _has_digit(basis.text) or not self._on_row(basis.text, found):
                return basis                        # on the line's own row, on no row the aid finds, or with a number it cannot read
            # a title or words without a number that state no basis: the document states none there, so the rules below settle it
        elif basis.uncertain:                                                       # seen, and not read: never filled
            return basis
        if title is not None:                                                       # 2. no basis on the line: the title's
            return self._checked(line, _settled(title, "title"))
        if titles:
            return DocValue(text=" / ".join(found.text for found in titles), source=titles[0].source, uncertain=True)
        proof = self._proof(line, None, settles=True)
        if proof is not None:                                                       # 3. the amount's
            return _settled(proof, "amount")
        return DocValue(value="1", origin="assumed")                                # 4. per one

    def _on_a_scan(self, basis: DocValue, where: Place | None, price_at: Place | None) -> DocValue:
        """The rules on a scan or an image, by the model's own page and line numbers: a basis on a line that holds no order line is
        from a title or words, an empty one is per one, and any other stays as it was read."""
        if basis.value is not None and not basis.uncertain and where is not None and where != price_at and where not in self.data:
            return basis.model_copy(update={"origin": "title"})
        if basis.value is None and basis.text is None and not basis.uncertain:
            return DocValue(value="1", origin="assumed")
        return basis

    def _checked(self, line: DocLine, kept: DocValue) -> DocValue:
        """A basis kept or settled certain, in doubt when the line's amount proves another basis, its quantity among them."""
        proof = self._proof(line, kept.value, settles=False)
        if proof is None or proof.basis == kept.value:
            return kept
        return kept.model_copy(update={"uncertain": True, "doubt": _doubt(proof, "amount")})

    def _on_row(self, text: str | None, place: Place | None) -> bool:
        """Whether a basis's text stands in the text of the row at `place` as whole words, or right after a "/"."""
        row = self.at_place.get(place)
        return row is not None and _stands_in(text, row.line.text)

    def _read_there(self, basis: DocValue, where: Place) -> bool:
        """Whether a basis read in a title or in words stands where its quote is found: its text on that row (_on_row), or over that
        row and the row before or after it together while whole on neither alone, as a sentence wrapped over two rows. A basis whose
        quote no row holds stands where its source says, and has nothing to check."""
        if basis.source is None or self._found(basis.source) is None:
            return True
        if self._on_row(basis.text, where):
            return True
        page, number = where
        here = self.at_place[where]                 # the row that holds the quote
        for other in (self.at_place.get((page, number - 1)), self.at_place.get((page, number + 1))):
            if other is None:
                continue
            first, second = (other, here) if other.line.line < number else (here, other)
            if _stands_in(basis.text, f"{first.line.text} {second.line.text}") and not _stands_in(basis.text, other.line.text):
                return True
        return False

    def _title_rows(self) -> tuple[TextRow | None, TextRow | None]:
        """The row of the document's column titles and its second title line, or None (the module docstring)."""
        if not self.data:
            return None, None
        page, number = min(self.data)
        rows = [row for row in self.rows if row.line.page == page]
        first = next((n for n, row in enumerate(rows) if row.line.line == number), 0)
        if first == 0 or (page, rows[first - 1].line.line) in self.data:
            return None, None                       # no row above the first line, or a line row
        lower, upper = rows[first - 1], rows[first - 2] if first >= 2 else None
        if upper is not None and ((page, upper.line.line) in self.data or
                                  lower.line.top - upper.line.top > rows[first].line.top - lower.line.top + 2):
            upper = None
        block = [row for row in (upper, lower) if row is not None and _clean(row)]
        titled = [row for row in block if len(_titles_of(row)) >= 2]
        if not titled:
            return None, None
        titles = max(titled, key=lambda row: len(_titles_of(row)))
        return titles, (lower if titles is upper and lower in block else None)     # the row under the titles, never one above

    def _titles(self, line: DocLine) -> list[_Found]:
        """The bases the titles of the line's price columns state, one for each basis, the lower row first: none, one (the title's
        basis) or more (titles that disagree). Within the title of one column a part that gives per one by a word alone gives way to
        a part with a number (_gives_way); the titles of the two price columns are compared as they are."""
        if self.titles is None:
            return []
        found = []
        for price in (line.unit_price, line.net_price):
            if price.value is None or price.uncertain or not price.text:
                continue
            row = self.at_place.get(self.at(price))
            span = _span(row, price.text) if row is not None else None
            column = _column(self.titles, span, row, line) if span is not None else None
            if column is None:
                continue
            title, (start, end) = column
            parts = [(self.titles, _joined(title))]
            under = [word for word in self.second.words if start <= (word.x0 + word.x1) / 2 < end] if self.second is not None else []
            if under:
                parts.append((self.second, _joined(under)))
            column_found = []
            for title_row, text in parts:
                basis = _title_basis(text)
                if basis is not None:
                    column_found.append(_Found(basis, text, _source(title_row)))
            found += [part for part in column_found if not _gives_way(part, column_found)]
        found.sort(key=lambda title: -title.source.line)    # the lower row first; a sort keeps the order of equals
        one_each: list[_Found] = []
        for title in found:
            if all(title.basis != other.basis for other in one_each):
                one_each.append(title)
        return one_each

    def _proof(self, line: DocLine, stated: str | None, settles: bool) -> _Found | None:
        """The basis the line's amount proves (the module docstring), with `stated` among the bases tried; None when it proves none.
        A proof that settles a basis (fills or confirms it) tries no basis equal to the line's quantity, whose amount is the net price
        itself; one that can only put a basis in doubt does."""
        price, quantity = _printed_price(line), _number(line.quantity.value)
        row = self.at_place.get(self.at(price))
        span = _span(row, price.text) if row is not None and price.text else None
        net = _net(line)
        if span is None or quantity is None or line.quantity.uncertain or net is None:
            return None
        mark = _decimal_mark(price.text)
        net_column = _amount_in(line.net_price.text) if line.net_price.text else None
        discount = _number(line.discount_pct.value)
        left_out = {quantity} | ({abs(discount)} if discount is not None else set()) | ({Decimal(stated)} if _whole(stated) else set())
        right = [word for word in row.words if word.x0 >= span[1]]
        money: list[tuple[TextWord, Decimal]] = []
        for n, word in enumerate(right):
            if "%" in word.text or n + 1 < len(right) and right[n + 1].text.startswith("%") or _SHORT_DATE.fullmatch(word.text):
                continue
            amount = _AMOUNT.search(word.text)
            if amount is None or mark is not None and amount.group()[-3] != mark:
                continue
            if net_column is not None and amount.group() == net_column:
                net_column = None                   # the net price column, once
                continue
            value = _number(normalize_number(amount.group()))
            if value is not None and value not in left_out:
                money.append((word, value))
        bases = set(CANDIDATES) | ({int(stated)} if _whole(stated) else set())
        if settles:
            bases = {basis for basis in bases if basis != quantity}
        nets = {net}
        if line.net_price.value is None and discount:
            nets |= {net.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP) for places in (2, 3, 4)}
        expected = {basis: {(price_ * quantity / basis).quantize(_CENT, rounding=ROUND_HALF_UP) for price_ in nets} - {Decimal(0)}
                    for basis in bases}
        proven = [basis for basis, amounts in expected.items() if any(value in amounts for _, value in money)
                  and not any(amounts & other for other_basis, other in expected.items() if other_basis != basis)]
        if len(proven) != 1:
            return None
        word = next(word for word, value in money if value in expected[proven[0]])
        return _Found(str(proven[0]), word.text, _source(row))


# --- the rows ---

def _clean(row: TextRow) -> bool:
    """Whether a row can hold column titles: no label with a colon, no date and no price (a number with two decimals or more and no
    thousands mark)."""
    for word in row.words:
        if ":" in word.text or normalize_date(word.text.rstrip(".,"), None) is not None:
            return False
        if any(number["frac"] and len(number["frac"]) > 2 and not number["group"] for number in _NUMBER.finditer(word.text)):
            return False
    return True


def _titles_of(row: TextRow) -> list[list[TextWord]]:
    """The titles of a row: its words, cut where two of them stand further apart than an average character of theirs."""
    titles: list[list[TextWord]] = []
    for word in row.words:
        if titles and _one_title(titles[-1][-1], word):
            titles[-1].append(word)
        else:
            titles.append([word])
    return titles


def _one_title(left: TextWord, right: TextWord) -> bool:
    """Whether two words of a row stand one space apart: the gap between them is no wider than an average character of theirs (the
    rule of aid/review/layout_proposal.py, which proposes the columns of a PO layout)."""
    return right.x0 - left.x1 <= (left.x1 - left.x0 + right.x1 - right.x0) / (len(left.text) + len(right.text))


def _column(title_row: TextRow, span: tuple[float, float], row: TextRow, line: DocLine
            ) -> tuple[list[TextWord], tuple[float, float]] | None:
    """The title of the column that a price of `line` standing at `span` on its row `row` lies in, and where that column runs: from
    its title to the next one. A price that overlaps no title lies in the column of the last title that begins at or before its
    middle, but not in one that also holds the line's own quantity or unit on the price's row (_holds_own): that is the column of the
    unit or the quantity, beside a price title printed right of its prices, and the price then lies in no column."""
    titles = _titles_of(title_row)
    x0, x1 = span
    overlaps = [min(title[-1].x1, x1) - max(title[0].x0, x0) for title in titles]
    best = max(range(len(titles)), key=overlaps.__getitem__)        # the leftmost of equal overlaps
    fallback = overlaps[best] <= 0
    if fallback:
        before = [n for n, title in enumerate(titles) if title[0].x0 <= (x0 + x1) / 2]
        if not before:
            return None
        best = before[-1]
    end = titles[best + 1][0].x0 if best + 1 < len(titles) else float("inf")
    if fallback and _holds_own(row, span, (titles[best][0].x0, end), line):
        return None
    return titles[best], (titles[best][0].x0, end)


def _holds_own(row: TextRow, span: tuple[float, float], column: tuple[float, float], line: DocLine) -> bool:
    """Whether the line's own quantity or unit stands in the column that runs over `column` on the price's row: its text stands in the
    row's words whose middle lies within the column, the price's own words at `span` aside, as whole words, case aside (_stands_in).
    Only those words are searched, since a word left of the column can hold the same letters ("Stelschroef" holds the unit "st"), and
    only as whole words, since another word of the price's own column can hold the quantity's digits ("/ 100" on a line of 10 pieces,
    a date "15-12-2026" on a line of 15)."""
    start, end = column
    words = " ".join(word.text for word in row.words if start <= (word.x0 + word.x1) / 2 < end
                     and not (span[0] <= word.x0 and word.x1 <= span[1]))
    return any(value.text and _stands_in(value.text.casefold(), words.casefold()) for value in (line.quantity, line.unit))


def _span(row: TextRow, text: str) -> tuple[float, float] | None:
    """Where a value stands on its row: from the left edge of the first word to the right edge of the last of the leftmost shortest run
    of the row's words whose joined text holds the value's text, case and white space aside; None when no run does."""
    wanted = _squash(text)
    if not wanted:
        return None
    runs = []
    for first in range(len(row.words)):
        joined = ""
        for last in range(first, len(row.words)):
            joined += _squash(row.words[last].text)
            if wanted in joined:
                runs.append((first, last))
                break
    shortest = [run for run in runs if not any(other != run and run[0] <= other[0] and other[1] <= run[1] for other in runs)]
    if not shortest:
        return None
    first, last = shortest[0]
    return row.words[first].x0, row.words[last].x1


def _stands_in(text: str | None, line: str) -> bool:
    """Whether a text stands in the text of a line as whole words, or right after a "/", its letters composed and its white space as
    one space; never a text of white space only, and never as the start of a longer number ("100" in "100,00", "1" in "1,25" or
    "1.000"): white space, ";", ":", ")" or the end follows it, or a "," or "." that no digit follows ("per 100.", "per 100, ...")."""
    if not text or not text.strip():
        return False
    return re.search(r"(?:^|(?<=\s)|(?<=/))" + re.escape(_spaced(text)) + r"(?=[\s;:)]|[,.](?![0-9])|$)", _spaced(line)) is not None


def _source(row: TextRow) -> SourceRef:
    return SourceRef(page=row.line.page, line=row.line.line, text=row.line.text)


def _joined(words: list[TextWord]) -> str:
    return " ".join(word.text for word in words)


def _spaced(text: str) -> str:
    """The text with its letters composed and each run of white space one space."""
    return " ".join(unicodedata.normalize("NFC", text).split())


# --- the numbers ---

def _number(value: str | None) -> Decimal | None:
    """A value in normal form as a number; None for none, and for a value that is not a number (a reader's error, which the settlement
    leaves to the comparison)."""
    try:
        return Decimal(value) if value is not None else None
    except InvalidOperation:
        return None


def _whole(basis: str | None) -> bool:
    return basis is not None and basis.isdigit() and int(basis) > 0


def _net(line: DocLine) -> Decimal | None:
    """The line's net price, as the comparison counts it (comparison._net): its net price, else its unit price less its discount."""
    net, unit, discount = _number(line.net_price.value), _number(line.unit_price.value), _number(line.discount_pct.value)
    if net is not None:
        return net
    if unit is None:
        return None
    return unit * (1 - abs(discount) / 100) if discount is not None else unit


def _decimal_mark(text: str) -> str | None:
    """The decimal mark of the number a price prints ("," in "12,50"); None when it prints no decimals."""
    number = _NUMBER.search(text.translate(_SPACES))
    return number["frac"][0] if number is not None and number["frac"] else None


def _amount_in(text: str) -> str | None:
    """The amount with two decimals in a text, as printed."""
    found = _AMOUNT.search(text)
    return found.group() if found is not None else None


def _gives_way(part: _Found, parts: list[_Found]) -> bool:
    """Whether a part of the title of one price column gives way to another part of that title (`parts`, each of which gives a basis):
    a part that gives per one by a word alone, with no digit in its text ("Unit price", "Prijs/eenh."), gives way to a part that
    states a number (_states_a_number: "(per 100)" under "Unit price"), never to a page number or a fraction ("Pagina 1/2"). Two parts
    with numbers never give way, and disagree when their bases differ ("per 100" under "Prijs/1000")."""
    return part.basis == "1" and not _has_digit(part.text) and any(_states_a_number(other.text) for other in parts if other is not part)


_PAGE_NUMBER = re.compile(r"(?i)\b(?:pagina|pag|page|seite|blad|blatt|bladzijde|s|p)\.?\s*[0-9]+\s*(?:/|van|of|von|de|sur)\s*[0-9]+")
_MONTH_YEAR = re.compile(r"(?<![0-9])(?:0?[1-9]|1[0-2])\s*/\s*(?:19|20)[0-9]{2}(?![0-9])")   # "12/2026": a month and its year
_PAGE_OR_PART = re.compile(r"[0-9]\s*/\s*[0-9]")         # "1/2", "1/100": a "/" between two digits


def _without_counts(text: str) -> str:
    """A part of a title without its page number ("Pagina 1/2", "blad 1/2", "Seite 1 von 2") and its month and year ("Stand
    12/2026"), which count a page or a time, not the units a price is for."""
    return _MONTH_YEAR.sub(" ", _PAGE_NUMBER.sub(" ", text))


def _title_basis(text: str) -> str | None:
    """The basis a part of a column title states: normalize_basis of the part once its page number and its month and year are left out
    (_without_counts), so that "per 100 (01/2027)" and "per 100 blad 1/2" give per 100 and "Pagina 1/2" gives none; none for a number
    alone ("2026")."""
    rest = _without_counts(text)
    if not rest.strip() or _NUMBER_ALONE.fullmatch(text) or _NUMBER_ALONE.fullmatch(rest):
        return None
    return normalize_basis(rest)


def _states_a_number(text: str) -> bool:
    """Whether a part of a title states its basis by a number ("(per 100)", "je 100 Stk", "€/100 Stk", "per 100 (01/2027)"), once its
    page number and its month and year are left out: a digit, and no "/" between two digits ("1/2", "1/100"), whose meaning a title
    does not make plain, so that a word for one unit does not give way to it."""
    rest = _without_counts(text)
    return _has_digit(rest) and _PAGE_OR_PART.search(rest) is None


def _has_digit(text: str) -> bool:
    return any(character.isdigit() for character in text)


def _another(titles: list[_Found], basis: str) -> _Found | None:
    """The first of the titles of a line's price columns (the lower row first) that states another basis than `basis`: the title,
    when it disagrees, or of two titles that disagree the one that is not `basis`; None when every title states `basis`."""
    return next((title for title in titles if title.basis != basis), None)


def _settled(found: _Found, origin: str) -> DocValue:
    return DocValue(value=found.basis, text=found.text, source=found.source, origin=origin)


def _doubt(found: _Found, by: str) -> BasisDoubt:
    return BasisDoubt(basis=found.basis, by=by, text=found.text, source=found.source)
