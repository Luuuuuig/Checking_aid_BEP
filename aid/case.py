"""The case folder: one folder per case, holding the input files, the output of each step, the
messages, the writes and the audit record.

    <cases_root>/<case_id>/
        case.json         case id, kind, PO number, time of opening, and the input files with their sha256 (this module); and
                          po_found_by, only when the PO number was found otherwise than as the one number of the PO number
                          pattern (aid/sources/mailbox.py), so that the case goes to the buyer (aid/pipeline.py); and sender,
                          only when the scan kept the address of the e-mail the confirmation came in (P26, the setting
                          sender_as_supplier_address of aid/settings.py)
        input/            copies of the input files (this module), and beside each searchable copy of a scan its record (SIDECAR)
        steps/            the JSON output of each step: 01_<name>.json to 08_result.json (aid/pipeline.py)
        messages/         the messages of the case (aid/messaging):
            sent.jsonl        one record per message sent
            replies/          the suppliers' replies, filed by file_reply
            bounces/          the bounces
            auto/             the automatic replies, such as an out-of-office notice
            own/              the messages of the aid's own side that name a question (the buyer's own reply to all)
            escalated.jsonl   the questions whose wait ended in review
        write_log.jsonl   one line per write or prepared change (aid/execution/writer.py)
        dispositions.csv  the aid's decisions in the evaluation's form (aid/pipeline.py, record_dispositions)
        decisions.jsonl   the buyer's decisions on the review page (aid/review)
        audit.json        the audit record of the run (aid/audit.py)

The case id is "<PO number>_<time of opening>", or "unknown_<time of opening>" when no PO number is known. names_a_folder says
whether an id can be the name of a case folder at all: the prepared changes also hold the case ids of price lists, which name a
supplier as it was typed and no folder (aid/pricelist.py), and nothing is looked up in the file system for an id that names none.

A case.json that cannot be read (torn, not JSON, not the object open_case writes) makes load_case raise ValueError naming the
folder, and find_case_by_hash pass over the folder, so that one damaged folder does not stop the intake of new documents.

The record of a searchable copy (package P31). The searchable copy of a scan (aid/readers/ocr_text.py) has a record beside it, a file
named like the copy but for its end, <the copy without .pdf>.ocr.json, which says which lines OCR read and how sure it was of each.
A step that reads the copy asks for that record, and a copy without one passes for a PDF whose text layer is the document's own and
needs no confidence. So open_case copies the record into input/ beside the copy, for any input file that has one beside it, before
case.json is written, and a case opened again from the input files of another (the runner does it for a case that waited for its PO)
keeps it. The record is no input file: case.json lists the copy and the original, and input_files holds nothing else.
"""
import hashlib
import json
import os
import shutil
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal, get_args

from pydantic import BaseModel

from aid.durable import sync, sync_folder, sync_path
from aid.patient_replace import patient_replace

CaseKind = Literal["confirmation", "cart"]
SIDECAR = ".ocr.json"                            # the end of the name of the record beside a searchable copy (aid/readers/ocr_text.py)
NAME_BYTES_MAX = 255                             # the most bytes the name of a folder has on the systems the aid runs on
_NOT_ON_WINDOWS = frozenset('<>:"|?*')            # the characters Windows refuses in the name of a folder, the separators aside


@dataclass
class Case:
    case_id: str                 # f"{po_number}_{now:%Y%m%dT%H%M%S}", or f"unknown_{now:%Y%m%dT%H%M%S}"
    root: Path                   # cases_root / case_id, with input/, steps/, messages/
    kind: CaseKind
    po_number: str | None
    input_files: list[Path]      # the copies in input/, in the order they were given
    po_found_by: str | None = None   # how the PO number was found when not as the pattern's one number (case.json); else None
    sender: str | None = None        # the address of the e-mail the confirmation came in, when the scan kept it (case.json); else None
    answers: str | None = None       # the id of the case whose question the e-mail of this confirmation answered (case.json, P32); else None

    def write_step(self, n: int, name: str, payload: BaseModel | dict) -> Path:
        """Write the output of a step to steps/{n:02d}_{name}.json and return the path.
        A pydantic model is written as its `model_dump(mode="json")`, a dict as it is."""
        data = payload.model_dump(mode="json") if isinstance(payload, BaseModel) else payload
        path = self.root / "steps" / f"{n:02d}_{name}.json"
        path.parent.mkdir(exist_ok=True)
        _write_json(path, data)
        return path

    def read_step(self, name: str) -> dict:
        """Return the JSON of the step called name, whatever its number. If the name was written
        under two numbers, the highest number wins."""
        found = []
        for path in (self.root / "steps").glob("*.json"):
            number, _, step_name = path.stem.partition("_")
            if number.isdigit() and step_name == name:
                found.append((int(number), path))
        if not found:
            raise FileNotFoundError(f"case {self.case_id} has no step {name!r}")
        return json.loads(max(found)[1].read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def open_case(cases_root: Path, kind: str, files: list[Path], po_number: str | None, now: datetime, found_by: str | None = None,
              sender: str | None = None, answers: str | None = None) -> Case:
    """Create the folder of a new case, copy the input files into it, with the record that stands beside a searchable copy (see the
    module docstring), and write case.json. found_by says how the PO number was found when not as the one number of the PO number
    pattern (aid/sources/mailbox.py); case.json holds it as po_found_by, and only then.
    sender is the address of the e-mail the confirmation came in, which the scan keeps for a question to the supplier (P26);
    case.json holds it as sender, and only then. answers is the id of the case whose question the e-mail answered, when its attachment is
    read as a confirmation (the setting linked_confirmations); case.json holds it as answers, and only then.

    Nothing is created when the call is refused. It raises ValueError for a kind that does not exist,
    a PO number that cannot be part of a folder name, or two files with the same name; FileNotFoundError
    for a file that is missing; and FileExistsError when a case with this id exists, which happens when
    the same PO number is opened twice in the same second. An existing case is never touched. A file that
    cannot be copied, or a case.json that cannot be written, raises its own error, and the folder made for
    the case is removed again first.
    """
    if kind not in get_args(CaseKind):
        raise ValueError(f"unknown case kind {kind!r}, expected one of {get_args(CaseKind)}")
    po_number = po_number or None
    case_id = f"{po_number or 'unknown'}_{now:%Y%m%dT%H%M%S}"
    _require_folder_name(case_id)
    files = [Path(f) for f in files]
    names = [f.name for f in files]
    if len(set(names)) != len(names):
        raise ValueError(f"two input files have the same name: {names}")
    for f in files:
        if not f.is_file():
            raise FileNotFoundError(f"input file not found: {f}")

    root = Path(cases_root) / case_id
    root.mkdir(parents=True)                       # FileExistsError if the case exists
    try:
        for sub in ("input", "steps", "messages"):
            (root / sub).mkdir()
        entries = []
        for f in files:
            copy = root / "input" / f.name
            shutil.copy2(f, copy)                  # copy2 keeps the modification time, the capture date of a saved cart page
            sync_path(copy)                        # on the disk before case.json names it
            record = f.with_suffix(SIDECAR)        # the record of a searchable copy goes with it (see the module docstring)
            if record.is_file():
                shutil.copy2(record, copy.with_suffix(SIDECAR))
                sync_path(copy.with_suffix(SIDECAR))
            entries.append({"name": copy.name, "sha256": sha256_file(copy), "bytes": copy.stat().st_size})
        meta = {"case_id": case_id, "kind": kind, "po_number": po_number,
                "opened_at": now.isoformat(), "files": entries} | ({"po_found_by": found_by} if found_by is not None else {}) | (
                    {"sender": sender} if sender is not None else {}) | ({"answers": answers} if answers is not None else {})
        _write_json(root / "case.json", meta)     # last: a folder without a case.json is not a case
    except BaseException:
        # Refused halfway (a path longer than Windows takes, a full disk, a file that went in between): the folder this call made
        # goes again, so that nothing is created, and the runner's next pass does not leave one more.
        shutil.rmtree(root, ignore_errors=True)
        raise
    return _case_from_meta(root, meta)


def find_case_by_hash(cases_root: Path, digest: str) -> Case | None:
    """Return the first case (in folder-name order) that has an input file with this sha256, or None.
    Reads every case.json; anything in cases_root that is not a case is skipped, and so is a folder whose
    case.json cannot be read (load_case names it)."""
    return next(find_cases_by_hash(cases_root, digest), None)


def find_cases_by_hash(cases_root: Path, digest: str) -> Iterator[Case]:
    """Each case that has an input file with this sha256, in folder-name order, read as find_case_by_hash reads them."""
    cases_root = Path(cases_root)
    if not cases_root.is_dir():
        return
    for root in sorted(cases_root.iterdir()):
        if not (root / "case.json").is_file():
            continue
        try:
            meta = _read_meta(root)
        except (OSError, ValueError):
            continue
        if any(f["sha256"] == digest for f in meta["files"]):
            yield _case_from_meta(root, meta)


def load_case(cases_root: Path, case_id: str) -> Case:
    """Load the case <cases_root>/<case_id> from its case.json. A case.json that cannot be read as one raises ValueError naming
    the folder; a folder without one raises FileNotFoundError."""
    _require_folder_name(case_id)
    root = Path(cases_root) / case_id
    return _case_from_meta(root, _read_meta(root))


def _require_folder_name(case_id: str) -> None:
    """A case id is one folder name, so that no id can point outside cases_root."""
    if case_id in ("", ".", "..") or Path(case_id).name != case_id:
        raise ValueError(f"{case_id!r} cannot be the name of a case folder")


def names_a_folder(case_id: str, windows: bool | None = None) -> bool:
    """Whether a case id can be the name of a case folder on this system, so that a case with this id can exist: one folder name, as
    load_case and open_case require it; no NUL character; at most NAME_BYTES_MAX bytes in UTF-8; and on Windows (`windows`, by
    default whether this system is one) none of the characters that Windows refuses in a name. The case id of a price list holds
    the supplier's name as it was typed ("pricelist_<supplier>_<time>", aid/pricelist.py), so it need not be one; nothing is looked
    up in the file system for an id that is none."""
    if case_id in ("", ".", "..") or Path(case_id).name != case_id or "\x00" in case_id:
        return False
    if len(case_id.encode("utf-8", "surrogatepass")) > NAME_BYTES_MAX:
        return False
    return not ((os.name == "nt" if windows is None else windows) and any(char in _NOT_ON_WINDOWS for char in case_id))


def _read_meta(root: Path) -> dict:
    """The content of the folder's case.json, checked for what _case_from_meta reads; ValueError naming the folder otherwise."""
    text = (root / "case.json").read_bytes()
    try:
        meta = json.loads(text.decode("utf-8"))
        if not isinstance(meta, dict):
            raise ValueError("it holds no object")
        for name in ("kind", "po_number", "files"):
            if name not in meta:
                raise ValueError(f"it has no {name}")
        if not isinstance(meta["files"], list) or not all(isinstance(f, dict) and "name" in f and "sha256" in f for f in meta["files"]):
            raise ValueError("its files are not a list of names with their sha256")
    except ValueError as exc:
        raise ValueError(f"the case.json of {root.name} cannot be read: {' '.join(str(exc).split())}") from None
    return meta


def _case_from_meta(root: Path, meta: dict) -> Case:
    """The one place that builds a Case from disk, so that open_case, find_case_by_hash and
    load_case return the same shape. The case id is the folder name, so a link built from it always resolves."""
    return Case(case_id=root.name, root=root, kind=meta["kind"], po_number=meta["po_number"],
                input_files=[root / "input" / f["name"] for f in meta["files"]],
                po_found_by=found if isinstance(found := meta.get("po_found_by"), str) else None,
                sender=sender if isinstance(sender := meta.get("sender"), str) else None,
                answers=answers if isinstance(answers := meta.get("answers"), str) else None)


def _write_json(path: Path, data) -> None:
    """Write data as JSON (UTF-8, one-space indent, final newline). The file appears whole or not at
    all, also after a power cut (aid/durable.py): a Colab session can end at any moment, and every case.json is read when a new document arrives. When the system refuses
    the rename with PermissionError (on Windows another program may hold the file for a moment), it is tried again for about
    2 seconds (aid/patient_replace.py) before the last refusal is raised."""
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
        sync(f)                                  # on disk before the rename: a power cut leaves the old file or the new, never an empty one
    patient_replace(tmp, path)
    sync_folder(path)


# Under cases_root, the folder where a part keeps a copy of a document for a moment, never in the system's temporary folder, which lies
# outside the aid's folders: the runner the attachments of an e-mail it unpacks (aid/sources/mailbox.py), the Copilot reader the PDF
# it reads (aid/readers/copilot_client.py). It lies in the review page's temporary folder, whose start spares it (aid/review/__main__.py);
# the runner empties it at its own start, so that a copy left by a part that was ended in the middle of it never stays (aid/runner.py).
TEMPORARY, WORK = "tmp", "work"


_COPIES = threading.Lock()                       # the folders in use below are counted under this lock
_IN_USE: dict[str, list] = {}                    # by work folder: [the copies in use now, the folders made for the first of them]


@contextmanager
def work_copy_folder(work: Path, prefix: str) -> Iterator[Path]:
    """A folder of its own in the work folder (<cases_root>/tmp/work) for the time of the block, for a copy of a document, removed
    afterwards with what it holds. The folders made on the way (the work folder, the temporary folder above it, the cases root) go
    again afterwards when they are empty, so that a part leaves no folder of its own behind. Several copies may be in use at once, in
    threads (the runner reads documents side by side): the folders made on the way go when the last copy is done, never under a copy
    that another thread has just begun."""
    work = Path(work)
    key = str(work)
    with _COPIES:
        use = _IN_USE.get(key) or [0, [folder for folder in (work, work.parent, work.parent.parent) if not folder.exists()]]   # innermost first
        work.mkdir(parents=True, exist_ok=True)      # when this raises, nothing is counted
        _IN_USE[key] = use
        use[0] += 1
    try:
        with tempfile.TemporaryDirectory(prefix=prefix, dir=work) as folder:
            yield Path(folder)
    finally:
        with _COPIES:
            use[0] -= 1
            if use[0] == 0:
                del _IN_USE[key]
                for folder in use[1]:
                    try:
                        folder.rmdir()
                    except OSError:              # not empty: the review page's files, or a case
                        break
