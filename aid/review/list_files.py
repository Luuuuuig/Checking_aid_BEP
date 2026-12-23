"""Files that the tab "Prijslijst" keeps or writes beside its comparison, in the aid's own folders under <cases_root>/pricelists.

The sheet to type from (prices_file). A price list that was put on the list "In Exact invoeren" has article prices to enter by hand;
prices_file writes them as one CSV file, semicolon separated and in UTF-8 with a byte order mark so that Excel opens it, to
<cases_root>/pricelists/<day>/voor_exact_<list id>.csv: one row for each open price of the list, by article code, with the article
as Exact has it, the supplier's code, the supplier, the old and the new price (a decimal comma, two decimals at least), the number of
pieces the price is for (always 1: the aid compares prices per piece only), the day the price starts, the price list's file and the
row of the list. The rows come from the list's open changes and the write log of the list; the description of an article is not
kept by the aid and is not in the file. It is for whoever types the prices or can load them into Exact; the aid writes nothing to
Exact.

A list that waits (remember_list, waiting). A list whose prices start on a later day is copied, as it is, to
<cases_root>/pricelists/waiting/ and noted in waiting.jsonl there with its supplier, its start day and its digest. From its start
day waiting names it (until the same file has been put on the list, which the record of aid/pricelist.py shows by its digest), and
open_again gives the copy back, for the page to put into the list field. The copy stays in the aid's own folder and is never sent
anywhere. Everything here may fail; the page then shows nothing extra."""
import csv
import hashlib
import io
import json
import shutil
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

from aid.execution.by_hand import ARTICLE_KIND, FOLDER, open_changes
from aid.execution.writer import WriteLog
from aid.pricelist import (PRICELISTS_FOLDER, _STORING, _as_text, _write_whole, compared, list_of, same_supplier, stored_prices,
                           supplier_named)
from aid.review.i18n import STRINGS

WAITING_FOLDER = "waiting"                      # under <cases_root>/pricelists: the copies of lists that wait for their start day
WAITING_FILE = "waiting.jsonl"                  # in that folder: one line for each list kept
SHEET_HEADERS = {"nl": ["Artikel (Exact)", "Artikelcode leverancier", "Leverancier", "Oude prijs", "Nieuwe prijs", "Per", "Geldig vanaf",
                        "Prijslijst", "Rij"],
                 "en": ["Article (Exact)", "Supplier's article code", "Supplier", "Old price", "New price", "Per", "Valid from", "Price list",
                        "Row"]}


class Waiting(NamedTuple):
    """One list that waits for its start day."""
    at: str                                      # when it was remembered
    supplier: str
    file: str                                    # the name of the list
    start: str                                   # the day its prices start, "2027-01-01"
    sha256: str                                  # of the file, which the record of the lists put on the list also holds
    copy: str                                    # the copy, relative to the cases root
    choices: dict | None = None                  # the columns and the choices it was compared with; None from an older version


def _price(text: str | None, language: str) -> str:
    """A price with two decimals at least and the decimal comma of Dutch: "" for none."""
    if not text:
        return ""
    value = Decimal(text)
    shown = format(value.quantize(Decimal("0.01")) if -value.as_tuple().exponent < 2 else value, "f")
    return shown.replace(".", ",") if language == "nl" else shown


def prices_file(cases_root: Path, case_id: str, values: list[str], now: datetime, language: str) -> tuple[Path, int]:
    """Write the sheet of the open prices of the price list `case_id` (`values`: the rows of the list on the tab "In Exact invoeren",
    each the entry ids of a change joined by "+", as hand_list.price_lists gives them) and return (the file, how many rows). The rows
    are those of `values` that are still open, by article code."""
    root = Path(cases_root)
    wanted = set(values)
    open_ = [change for change in open_changes(root / FOLDER) if change.kind == ARTICLE_KIND and "+".join(change.ids) in wanted]
    listed = list_of(case_id)
    evidence = {}
    if listed is not None:
        folder = root / PRICELISTS_FOLDER / f"{listed[1]:%Y-%m-%d}"
        try:
            evidence = {entry.entry_id: entry.evidence for entry in WriteLog(folder).entries() if isinstance(entry.evidence, dict)}
        except (OSError, ValueError):
            evidence = {}
    try:
        held = stored_prices(root)
    except (OSError, ValueError):
        held = {}
    supplier = listed[0] if listed is not None else ""
    codes = (held.get(supplier_named(supplier, held)) or None) and held[supplier_named(supplier, held)].codes or {}
    rows = []
    for change in sorted(open_, key=lambda one: one.article_code or ""):
        facts = next((evidence[entry_id] for entry_id in change.ids if entry_id in evidence), {})
        row = facts.get("row") or {}
        source = (facts.get("source_price") or {}).get("source", "")
        vendor = (codes.get(change.article_code) or ("", "", "", ""))[1]
        day = row.get("valid_from") or ""
        rows.append([change.article_code or "", vendor, facts.get("supplier") or supplier, _price(change.old_value, language),
                     _price(change.new_value, language), "1", f"{day[8:10]}-{day[5:7]}-{day[:4]}" if day else "", facts.get("file", ""),
                     source.removeprefix("rij ").removeprefix("row ")])
    text = io.StringIO()
    csv.writer(text, delimiter=";", lineterminator="\r\n").writerows([[_as_text(cell) for cell in row] for row in [SHEET_HEADERS[language], *rows]])
    path = root / PRICELISTS_FOLDER / f"{now:%Y-%m-%d}" / f"voor_exact_{case_id}.csv"
    _write_whole(path, ("\ufeff" + text.getvalue()).encode("utf-8"))
    return path, len(rows)


def remember_list(cases_root: Path, supplier: str, list_file: Path, start: str, now: datetime, choices: dict | None = None) -> Path:
    """Keep a copy of the price list `list_file` until its start day `start` ("2027-01-01"): copied to
    <cases_root>/pricelists/waiting/<8 hex of its digest>_<file name> and noted in waiting.jsonl. The same file for the same supplier
    and day is kept once, with the columns and choices it was last
    remembered with (`choices`). Returns the copy."""
    root = Path(cases_root)
    data = Path(list_file).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    copy = root / PRICELISTS_FOLDER / WAITING_FOLDER / f"{digest[:8]}_{Path(list_file).name}"
    with _STORING:
        if not any(one.sha256 == digest and one.start == start and same_supplier(one.supplier, supplier) and one.choices == choices
                   for one in waiting(root, date.max)):
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(list_file, copy)
            line = Waiting(now.replace(microsecond=0).isoformat(), supplier, Path(list_file).name, start, digest, copy.relative_to(root).as_posix(), choices)
            with (copy.parent / WAITING_FILE).open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(line._asdict(), ensure_ascii=False) + "\n")
    return copy


def waiting(cases_root: Path, today: date) -> list[Waiting]:
    """The lists whose start day is `today` or earlier, that have not been put on the list yet (the record holds no list of that
    supplier with the same digest) and whose copy is still there, oldest first. A line that cannot be read is passed over."""
    root = Path(cases_root)
    try:
        lines = (root / PRICELISTS_FOLDER / WAITING_FOLDER / WAITING_FILE).read_text(encoding="utf-8").split("\n")
    except FileNotFoundError:
        return []
    try:
        done = [(one.supplier, one.sha256) for one in compared(root)]
    except OSError:
        done = []
    found = []
    for line in lines:
        try:
            one = Waiting(**json.loads(line))
            if (date.fromisoformat(one.start) <= today and (root / one.copy).is_file()
                    and not any(same_supplier(one.supplier, name) and digest == one.sha256 for name, digest in done)):
                same = next((place for place, kept in enumerate(found) if (kept.sha256, kept.start) == (one.sha256, one.start)
                             and same_supplier(kept.supplier, one.supplier)), None)
                if same is None:
                    found.append(one)
                else:
                    found[same] = one
        except (ValueError, TypeError):
            continue
    return found


def waiting_line(entries: list[Waiting], language: str, literal=str) -> str:
    """The sentence of the block above the supplier for each list that waits: "S04: een prijslijst die vanaf 01-01-2027 geldt staat klaar:
    geef de export opnieuw en klik Bekijken." "" for none."""
    key = "pricelist_waiting"
    return "\n\n".join(STRINGS[language][key].format(supplier=literal(one.supplier), day=date.fromisoformat(one.start).strftime("%d-%m-%Y"),
                                                     file=literal(one.file)) for one in entries[:3])
