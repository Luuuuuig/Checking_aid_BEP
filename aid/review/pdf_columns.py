"""The columns of a table in a PDF: which cells stand under each other, and which title each column has (aid/tests/test_pdf_columns.py;
docs/superpowers/specs/2026-12-22-price-columns-and-scans-design.md).

A title and its numbers need not stand at the same place: a sheet printed from Excel has its titles at the left of a column and its numbers at the
right, so that a number stands nearer to the title of the next column than to its own. So no cell is given to a title by itself. The cells of all
rows are laid in columns first (_tracks): a cell belongs to the column whose cells in the rows near it stand above or below it, which also follows
a column that leans in a photo. Then the columns are given to the titles as a whole, from left to right, each at most one (_matched).

What is not certain is said and never guessed (Laid.unclear): a column of numbers without a title makes every column unclear that does not stand under
its own title; so does a second way to match them that fits nearly as well; and so is a number that stands in no column, or in two.
"""
import re
from typing import NamedTuple

FIRST = 5                                        # the rows under the titles that say where a column stands
NEAR = 3                                         # the rows with a cell in the column that say where it stands around another row
LOST = 1000                                      # the cost of a column that gets no title: one of numbers, or one under a title; of any other one FEW
FEW = 60
NEARLY = 15                                      # two ways to give the titles whose costs differ less than this, in points, are as good
_BEHIND = re.compile(r"[/*,%+-]|p(?:er|/|\.|$)", re.I)      # what can follow an amount in its own cell
_DECIMALS = re.compile(r"[€$£¥]?\d[\d.,]*[.,]\d{2,4}")


class Laid(NamedTuple):
    """The table as columns: the titles from left to right (one that stood over two columns taken apart), of each row the text by the place of its
    title, of each row the places that are not certain, and how many columns of numbers have no title."""
    titles: list
    cells: list
    unclear: list
    untitled: int


class _Column:
    """The cells that stand under each other: by the number of their row, as (x0, x1, text)."""

    def __init__(self):
        self.seen = {}

    def add(self, row: int, cell: dict):
        self.seen.setdefault(row, []).append(cell)

    def around(self, row: int) -> tuple[float, float]:
        """Where the column stands around a row: the cells of the nearest rows together."""
        near = sorted(self.seen, key=lambda one: abs(one - row))[:NEAR]
        return min(cell["x0"] for one in near for cell in self.seen[one]), max(cell["x1"] for one in near for cell in self.seen[one])

    def top(self) -> tuple[float, float]:
        first = sorted(self.seen)[:FIRST]
        return min(cell["x0"] for one in first for cell in self.seen[one]), max(cell["x1"] for one in first for cell in self.seen[one])

    def numbers(self) -> bool:
        cells = [cell for group in self.seen.values() for cell in group]
        return sum(numeric(cell["text"]) for cell in cells) * 2 > len(cells)


def numeric(text: str) -> bool:
    """Whether a cell begins with a number that stands by itself: an amount, a quantity, "12 mm"; not "2-gats flens" or "M8"."""
    from aid.review.price_review import bare

    words = bare(text).split()
    return bool(words) and bool(re.fullmatch(r"[\d.,]*\d[\d.,]*(?:-+|\u2013|\*+|%|\+)?", words[0]))


def spaced(words: list) -> list:
    """The words of a page of a text PDF, each with the distance to the next word from which that one is another cell ("gap"): a third of the type size,
    which is more than a space, and less than the room between a number at the right of its column and a text at the left of the next. Type in which
    each letter is as wide has wider spaces."""
    from aid.review.price_review import TITLE_GAP

    wide = sorted((word["x1"] - word["x0"]) / len(word["text"]) / high for word in words if len(word["text"]) >= 4 and (high := word["bottom"] - word["top"]) > 0)
    even = len(wide) >= 10 and wide[len(wide) * 9 // 10] - wide[len(wide) // 10] < 0.02
    for word in words:
        high = word["bottom"] - word["top"]
        word["gap"] = 0.9 * high if even else min(TITLE_GAP, 0.36 * high)
    return words


def _close(one: dict, other: dict) -> bool:
    """Whether the word `other` belongs to the cell that ends with the word `one`. Without a measured distance (a scan) that is TITLE_GAP."""
    from aid.review.price_review import TITLE_GAP, bare

    if other["x0"] - one["x1"] >= min(one.get("gap", TITLE_GAP), other.get("gap", TITLE_GAP)):
        return False
    if not _DECIMALS.fullmatch(one["text"]):
        return True
    return not _DECIMALS.fullmatch(other["text"]) and not ("gap" in one and bare(other["text"]).strip() and not _BEHIND.match(other["text"]))


def cells(row: list) -> list[dict]:
    """The cells of a line: the words that stand close to each other as one (_close), each with its text, x0, x1 and words. An amount with decimals ends
    its cell, whatever stands close behind it, but for a currency and what says for how many it is ("/st", "per 100")."""
    out = []
    for word in row:
        last = out[-1] if out else None
        if last and _close(last["words"][-1], word):
            out[-1] = joined([*last["words"], word])
        else:
            out.append(joined([word]))
    return out


def _parted(rows: list[list[dict]]) -> list[list[dict]]:
    """The cells of the rows with a quantity and the unit behind it as two, where they stand closer than a space: numbers that end at one place in the rows
    and begin at different ones stand at the right of a column, and the texts that begin at one place behind them at the left of the next."""
    found: dict = {}
    for row in rows:
        for cell in row:
            one, *rest = cell["words"]
            if rest and "gap" in one and numeric(one["text"]) and not numeric(rest[0]["text"]):
                found.setdefault((round(one["x1"] / 2), round(rest[0]["x0"] / 2)), []).append(cell)
    split = {id(cell) for group in found.values() if len(group) >= 3 and max(starts := [cell["x0"] for cell in group]) - min(starts) > 2 for cell in group}
    return [[part for cell in row for part in ((joined(cell["words"][:1]), joined(cell["words"][1:])) if id(cell) in split else (cell,))] for row in rows]


def joined(words: list) -> dict:
    return dict(text=" ".join(word["text"] for word in words), x0=min(word["x0"] for word in words), x1=max(word["x1"] for word in words), words=words)


def _over(cell: dict, place: tuple[float, float]) -> float:
    return min(cell["x1"], place[1]) - max(cell["x0"], place[0])


def _tracks(rows: list[list[dict]]) -> tuple[list[_Column], set]:
    """(the columns from left to right, the (row, column) of the cells that stand in two columns or beside them). The rows with about as many numbers
    as the fullest ones make the columns; the others are laid in them, so that a line of text between the rows makes none."""
    counts = [sum(numeric(cell["text"]) for cell in row) for row in rows]
    full = max(counts, default=0)
    order = [n for n, count in enumerate(counts) if count and count * 3 >= full * 2]
    columns: list[_Column] = []
    doubtful = set()

    def lay(n: int, cell: dict, grow: bool):
        places = [(_over(cell, column.around(n)), column) for column in columns]
        hits = sorted(((over, k) for k, (over, _) in enumerate(places) if over > 0), reverse=True)
        if len(hits) > 1 and hits[1][0] > 1 and len(cell["words"]) > 1:
            groups: dict = {}                    # a cell over two columns: each word goes to the column it stands in
            last = None
            for word in cell["words"]:
                own = max(range(len(places)), key=lambda k: _over(word, columns[k].around(n)))
                last = own if last is None or _over(word, columns[own].around(n)) > 0 else last
                groups.setdefault(last, []).append(word)
            for k, words in groups.items():
                put(n, columns[k], joined(words))
        elif hits:
            put(n, columns[hits[0][1]], cell)
            if len(hits) > 1 and numeric(cell["text"]) and hits[1][0] * 2 > hits[0][0]:
                doubtful.add((n, columns[hits[0][1]]))
        elif grow:
            column = _Column()
            column.add(n, cell)
            at = sum(1 for one in columns if sum(one.around(n)) < cell["x0"] + cell["x1"])
            columns.insert(at, column)

    def put(n: int, column: _Column, cell: dict):
        if n in column.seen and any(numeric(one["text"]) for one in (cell, *column.seen[n])):
            doubtful.add((n, column))            # two numbers, or a number and a text, in one place
        column.add(n, cell)

    for n in order:
        for cell in rows[n]:
            lay(n, cell, True)
    for n in sorted(set(range(len(rows))) - set(order)):
        for cell in rows[n]:
            lay(n, cell, False)
    return columns, doubtful


def _cost(title: dict, column: tuple[float, float]) -> float:
    """How far a column stands from a title, in points: nothing for one that stands under it. Numbers stand at the right of their title when they do
    not stand under it, hardly ever at the left."""
    over = _over(title, column)
    if over > 0:
        part = over / max(1.0, min(title["x1"] - title["x0"], column[1] - column[0]))
        return (1 - min(1.0, part)) * 10
    return -over if column[0] >= title["x1"] else -3 * over + 40


def _best(costs: list[list[float]], lost: list[float], barred: tuple = ()) -> tuple[float, list]:
    """The cheapest way to give each column (a row of `costs`) at most one title, from left to right: (the cost, the title of each column or None).
    `barred` is a pair of a column and a title that may not go together."""
    titles = len(costs[0]) if costs else 0
    table = [[(0.0, ())] * (titles + 1)]
    for c, row in enumerate(costs):
        line = []
        for t in range(titles + 1):
            best = (table[c][t][0] + lost[c], (*table[c][t][1], None))
            if t:
                best = min(best, (line[t - 1][0], line[t - 1][1]), key=lambda one: one[0])
                if (c, t - 1) != barred:
                    best = min(best, (table[c][t - 1][0] + row[t - 1], (*table[c][t - 1][1], t - 1)), key=lambda one: one[0])
            line.append(best)
        table.append(line)
    return table[-1][-1][0], list(table[-1][-1][1])


def _matched(titles: list[dict], columns: list[_Column], rows: int) -> tuple[list, set, int]:
    """(the title of each column by its place or None, the columns that are not certain, how many columns of numbers have none)."""
    if not columns or not titles:
        return [None] * len(columns), set(), sum(column.numbers() for column in columns)
    tops = [column.top() for column in columns]
    costs = [[_cost(title, top) for title in titles] for top in tops]
    many = [column.numbers() and (len(column.seen) >= 3 or len(column.seen) * 4 >= rows) for column in columns]
    lost = [float(LOST if many[c] or len(column.seen) * 4 >= rows and any(_over(title, tops[c]) > 0 for title in titles) else FEW)
            for c, column in enumerate(columns)]
    total, given = _best(costs, lost)
    for c, title in enumerate(given):            # a column that stands under another title than the one that is left for it has none
        if title is not None and _over(titles[title], tops[c]) <= 0 and any(_over(one, tops[c]) * 2 > tops[c][1] - tops[c][0] for one in titles):
            given[c] = None
    untitled = sum(1 for c, title in enumerate(given) if title is None and many[c])
    unsure = set()
    for c, title in enumerate(given):
        if title is None or _over(titles[title], tops[c]) > 0:
            continue
        if untitled or many[c] and _best(costs, lost, (c, title))[0] - total < NEARLY:
            unsure.add(c)
    return given, unsure, untitled


def _together(columns: list[_Column], titles: list[dict]) -> list[_Column]:
    """The columns with two beside each other as one when no row fills both and at most one title stands over them: words at the left of a column
    ("op aanvraag") and numbers at its right."""
    out: list[_Column] = []
    for column in columns:
        if out and not out[-1].seen.keys() & column.seen.keys():
            (start, _), (_, end) = out[-1].top(), column.top()
            if sum(title["x1"] > start - 12 and title["x0"] < end + 2 for title in titles) <= 1:
                both = _Column()
                both.seen = {**out[-1].seen, **column.seen}
                out[-1] = both
                continue
        out.append(column)
    return out


def _apart(titles: list[dict], columns: list[_Column], given: list) -> list[dict] | None:
    """The titles with one of several words that stands over more than one column taken apart, each word to the column it stands nearest to; None when
    there is none, or when a column would get no word."""
    tops = [column.top() for column in columns]
    for place, title in enumerate(titles):
        under = [c for c, top in enumerate(tops) if columns[c].numbers() and _over(title, top) > 0 and given[c] in (None, place)]
        if len(under) < 2 or len(title["words"]) < len(under):
            continue
        groups: dict = {}
        for word in title["words"]:
            groups.setdefault(min(under, key=lambda c: abs(sum(tops[c]) - word["x0"] - word["x1"])), []).append(word)
        if len(groups) == len(under):
            return [*titles[:place], *(joined(groups[c]) for c in under), *titles[place + 1:]]
    return None


def lay(titles: list[dict], code: int, rows: list[list[dict]]) -> Laid:
    """The rows of a table (each its words without the item code) under its titles, `code` the place of the title of the item code."""
    from aid.review.price_review import MONEY, bare, key

    held = any(key(title["text"]) in MONEY for title in titles)
    laid = [[cell for cell in cells(row) if held or bare(cell["text"]).strip()] for row in rows]     # a loose € or EUR belongs to no title
    laid = _parted(laid)
    columns, doubtful = _tracks(laid)
    edge = titles[code]
    near = [column for column in columns if _over(edge, column.top()) > 0 and all(
        _over(title, column.top()) <= 0 for title in titles if title is not edge)]
    columns = _together([column for column in columns if column not in near], titles)      # what stands under the title of the code is a part of it
    doubtful |= {(n, column) for column in columns for n, old in list(doubtful) if n in column.seen and old not in columns and column.seen[n] is old.seen.get(n)}
    while True:
        given, unsure, untitled = [], set(), 0
        for side, first in ((titles[:code], 0), (titles[code + 1:], code + 1)):
            own = [column for column in columns if (column.top()[0] < edge["x0"]) == (first == 0)]
            found, doubts, without = _matched(side, own, len(rows))
            given += [None if title is None else title + first for title in found]
            unsure |= {own[c] for c in doubts}
            untitled += without
        ranked = [column for left in (True, False) for column in columns if (column.top()[0] < edge["x0"]) == left]
        parts = _apart(titles, ranked, given) if untitled else None
        if parts is None:
            break
        code, titles = next(n for n, title in enumerate(parts) if title is edge), parts
    texts, unclear = [{} for _ in rows], [set() for _ in rows]
    for column, title in zip(ranked, given):
        for n, group in column.seen.items():
            if title is None:
                continue
            if title in texts[n]:
                unclear[n].add(title)
            texts[n][title] = " ".join([*([texts[n][title]] if title in texts[n] else []), *(cell["text"] for cell in group)])
            if (column in unsure or (n, column) in doubtful) and any(re.search(r"\d", cell["text"]) for cell in group):
                unclear[n].add(title)
    return Laid(titles, texts, [frozenset(one) for one in unclear], untitled)
