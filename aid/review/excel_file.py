"""A table as a file that Excel opens: the way the tab "Overzicht" gives what the assistant did and the figures per supplier. It does not
import the page library and writes only the file it is asked for.

write_table(folder, name, head, rows) writes the titles and the rows as a CSV file the way aid/pricelist.py writes its saved table: cells cut
at semicolons, the line ends of Windows, UTF-8 with a byte order mark, so that Excel on a Dutch PC opens it with its columns and its accents.
A number is written with a decimal comma and in full (never as a power of ten): an int, a Decimal and a float; None is an empty cell; a day is
written as 2026-12-22 and a time as 2026-12-22 09:30:15; a number that is none (nan, infinity) is text. Any other cell is text, and text that
Excel would read as a formula, which starts with =, +, -, @, a tab or a carriage return, gets a quote before it, as _as_text of aid/pricelist.py
does it, so that it shows as text; a negative number, typed or as text ("-1,50"), is no such text and keeps its minus without a quote. The titles
are text as well. A row may be shorter or longer than the titles, and an empty row is an empty line, so that a note can stand under a table.

The file is written whole or not at all: the text is made first, so that a cell that cannot be made into text fails before any file is touched;
then it is written to a temporary file with a name of its own in the folder and renamed over the file, with the patience of aid/patient_replace.py
for a file that another program holds for a moment. When the rename is refused all the same (Excel holds a file of that name open on Windows), the
temporary file is removed, the file that was there stays as it was, and the PermissionError is raised for the caller to tell the buyer. The
folder is made when it is not there. The name must be a plain file name: not empty, not starting with a dot, and none of the characters that a
name may not have on Windows or on any system (a slash, a backslash, a colon, quotes, < > | ? * and the control characters), so that the file
can never land elsewhere than in the folder; ValueError otherwise, before anything is written. The caller gives the folder: folder_of is the folder
of the overviews of a cases root (FOLDER), of its own beside the cases, as the price lists keep theirs.
"""
import csv
import io
import os
import tempfile
from collections.abc import Iterable, Sequence
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from aid.patient_replace import patient_replace
from aid.pricelist import _as_text

FOLDER = "overzichten"                           # under the cases root: the files for Excel of the tab "Overzicht"
_REFUSED = frozenset('<>:"/\\|?*') | frozenset(chr(number) for number in range(32))
NAME_LENGTH = 200


def folder_of(cases_root: Path) -> Path:
    """The folder of the files for Excel under the cases root."""
    return Path(cases_root) / FOLDER


def write_table(folder: Path, name: str, head: Sequence, rows: Iterable[Sequence]) -> Path:
    """Write the titles and the rows as the file `name` in `folder` (see the module docstring) and return its path."""
    if not isinstance(name, str) or not name or name.startswith(".") or len(name) > NAME_LENGTH or any(char in _REFUSED for char in name):
        raise ValueError(f"{name!r} is no plain file name")
    text = io.StringIO()
    writer = csv.writer(text, delimiter=";", lineterminator="\r\n")
    writer.writerow([_as_text(title) for title in head])
    writer.writerows([[_cell(cell) for cell in row] for row in rows])
    data = ("\ufeff" + text.getvalue()).encode("utf-8")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=f".{name}.", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(data)
        patient_replace(temporary, folder / name)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return folder / name


def _cell(value) -> str:
    """One cell of a row as it stands in the file (see the module docstring)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(int(value))
    if isinstance(value, int):
        return str(value)
    if isinstance(value, (Decimal, float)):
        number = value if isinstance(value, Decimal) else Decimal(repr(value))
        return format(number, "f").replace(".", ",") if number.is_finite() else _as_text(str(value))
    if isinstance(value, datetime):
        return value.isoformat(sep=" ", timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    return _as_text(value)
