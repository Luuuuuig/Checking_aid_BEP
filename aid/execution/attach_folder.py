"""The folder with the confirmations that wait to be attached in Exact (the switch hand_helpers): <cases_root>/prepared/bijvoegen, one
copy of each file, named "<order> <supplier> <the file's own name>", so that the file window of Exact, once pointed at the folder,
shows a short list sorted by order instead of case folders four levels deep.

Rules. The copies are made by the aid and listed in a small record beside the folder, <cases_root>/prepared/bijvoegen.json, with the
sha256 of each copy. A copy leaves the folder only while it is a copy the aid made and nobody changed (its sha256 is the recorded one);
a file the aid did not make, or one somebody changed, is never removed or overwritten, and a new copy then takes another name ("... (2)").
Nothing outside the folder is touched: names are cut down to one safe name for Windows (no folder separators, none of its forbidden
characters or device names, no dot or space at the end, at most 150 characters), and a file is copied only from inside the cases folder.
A copy that cannot be made is counted and never raised: the page says it in one line and everything else goes on. A copy that cannot be
taken away (a PDF still open) stays in the record, so that the next pass tries again, and is counted apart. sync is called by the review
page when it reads the list and by the runner at the end of a pass, and is idempotent; the two take turns under a lock on
<cases_root>/prepared/bijvoegen.lock, and one that cannot get it within WAIT seconds does nothing and counts no failure.
"""
import hashlib
import json
import os
import re
import shutil
import time
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

from aid.durable import sync_path, write_bytes
from aid.execution.by_hand import FOLDER
from aid.patient_replace import patient_replace

NAME = "bijvoegen"                               # the folder, under <cases_root>/prepared
RECORD = "bijvoegen.json"                        # the record of the copies, under <cases_root>/prepared (not in the folder)
LOCK = "bijvoegen.lock"                          # held by the one that brings the folder in line, under <cases_root>/prepared
WAIT = 5.0                                       # the seconds a second one waits for it
LONGEST = 150                                    # the most characters of a copy's name
_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_DEVICES = {"CON", "PRN", "AUX", "NUL", *(f"COM{n}" for n in range(1, 10)), *(f"LPT{n}" for n in range(1, 10))}


class Want(NamedTuple):
    """A confirmation that waits to be attached: the entry id of its step, the file to copy, its order, its supplier ("" for none) and
    the file's own name."""
    entry_id: str
    source: Path
    order: str
    supplier: str
    file: str


class Synced(NamedTuple):
    """What a sync did: copies made, copies taken away, copies that could not be made, and copies that could not be taken away (they stay
    in the record for the next pass)."""
    made: int
    removed: int
    failed: int
    held: int = 0


def folder_of(cases_root: Path) -> Path:
    """The folder of the copies of a cases folder."""
    return Path(cases_root) / FOLDER / NAME


def safe_name(order: str, supplier: str, file: str) -> str:
    """The name of a copy: "<order> <supplier> <file>" (without the supplier when it is empty), made one safe name for Windows."""
    text = _FORBIDDEN.sub("_", " ".join(part.strip() for part in (order, supplier, Path(str(file).replace("\\", "/")).name) if part and part.strip()))
    stem, dot, extension = text.rpartition(".")
    if not dot or not stem:
        stem, extension = text, ""
    if len(stem) + len(extension) > LONGEST:
        stem = stem[:max(1, LONGEST - len(extension) - 1)]
    stem = stem.rstrip(" .") or "_"
    if stem.split(".")[0].upper() in _DEVICES:
        stem = f"_{stem}"
    return f"{stem}.{extension.rstrip(' .')}" if extension.rstrip(" .") else stem


def sync(cases_root: Path, wanted: list[Want]) -> Synced:
    """Bring the folder in line with `wanted`: a copy for each want that has none, away with the copies of entries no longer wanted (only
    while unchanged), and the record kept. Never raises: what cannot be done is counted."""
    cases_root = Path(cases_root)
    try:
        with _locked(cases_root / FOLDER / LOCK) as mine:
            return _sync(cases_root, wanted) if mine else Synced(0, 0, 0)
    except OSError:
        return Synced(0, 0, 1)


def _sync(cases_root: Path, wanted: list[Want]) -> Synced:
    """sync() by the one that holds the lock."""
    folder, record_path = folder_of(cases_root), cases_root / FOLDER / RECORD
    made = removed = failed = held = 0
    try:
        record = _read(record_path)
        keep = {want.entry_id for want in wanted}
        for entry_id in [entry_id for entry_id in record if entry_id not in keep]:
            took = _remove(folder, record[entry_id])
            if took is None:                     # still there, maybe open: kept, so that the next pass tries again
                held += 1
                continue
            removed += took
            del record[entry_id]
        taken = {entry["name"].lower() for entry in record.values()}
        for want in wanted:
            entry = record.get(want.entry_id)
            if entry is not None and (folder / entry["name"]).exists():
                continue                         # there, unchanged or changed by somebody: left as it is
            try:
                wished = safe_name(want.order, want.supplier, want.file)
                digest = _same_content(cases_root, want.source, folder / wished) if wished.lower() not in taken else None
                adopted = digest is not None
                if adopted:                      # a file of that name with the content of the source stands there (the record was lost): taken in
                    name = wished
                else:
                    name = _free_name(folder, wished, taken)
                    digest = _copy(cases_root, want.source, folder / name)
            except (OSError, ValueError):
                failed += 1
                continue
            taken.add(name.lower())
            record[want.entry_id] = {"name": name, "sha256": digest}
            made += not adopted
        _write(record_path, record)
    except (OSError, ValueError):
        failed += 1
    return Synced(made, removed, failed, held)


@contextmanager
def _locked(path: Path):
    """The lock on a file, held for the block: True when this one has it, False when another still held it after WAIT seconds. The lock of
    the operating system, so that a program that stops never leaves it behind."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+b") as file:
        until = time.monotonic() + WAIT
        while not (mine := _take(file)) and time.monotonic() < until:
            time.sleep(0.05)
        try:
            yield mine
        finally:
            if mine:
                _give_back(file)


if os.name == "nt":
    import msvcrt

    def _take(file) -> bool:
        file.seek(0)
        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True

    def _give_back(file) -> None:
        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _take(file) -> bool:
        try:
            fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
        return True

    def _give_back(file) -> None:
        fcntl.flock(file.fileno(), fcntl.LOCK_UN)


def _same_content(cases_root: Path, source: Path, target: Path) -> str | None:
    """The sha256 of the file at target when it has the content of the source (which must be a file of the cases folder), else None."""
    source = Path(source).resolve()
    if not target.is_file() or not source.is_file() or Path(cases_root).resolve() not in source.parents:
        return None
    digest = _sha256(target)
    return digest if digest == _sha256(source) else None


def long_path(path: Path, windows: bool | None = None) -> Path:
    """The path in the form Windows takes beyond 260 characters ("\\\\?\\" before the absolute path), for a path that long on Windows; any other
    path as it is."""
    text = str(path)
    if (os.name == "nt" if windows is None else windows) and len(text) >= 240 and not text.startswith("\\\\?\\"):
        return Path("\\\\?\\" + os.path.abspath(text))
    return path


def _free_name(folder: Path, name: str, taken: set[str]) -> str:
    """The name, or the name with " (2)", " (3)" ... before its extension, that no copy of the record holds and no file of the folder."""
    stem, dot, extension = name.rpartition(".")
    stem, extension = (stem, f".{extension}") if dot else (name, "")
    candidate, number = name, 1
    while candidate.lower() in taken or (folder / candidate).exists():
        number += 1
        candidate = f"{stem} ({number}){extension}"
    return candidate


def _copy(cases_root: Path, source: Path, target: Path) -> str:
    """Copy the file into the folder through a name that is not the final one, and give the sha256 of the copy. The source must be a file
    inside the cases folder; the target inside the folder of the copies."""
    source, target = Path(source).resolve(), Path(target)
    if not source.is_file() or Path(cases_root).resolve() not in source.parents:
        raise ValueError("not a file of the cases folder")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.parent.resolve() != target.resolve().parent:
        raise ValueError("outside the folder")
    temporary = target.with_name(f".{target.name}.part")
    try:
        shutil.copyfile(long_path(source), long_path(temporary))
        sync_path(long_path(temporary))          # a copy that a power cut left empty would pass for one that somebody changed
        digest = _sha256(temporary)
        patient_replace(long_path(temporary), long_path(target))
    finally:
        long_path(temporary).unlink(missing_ok=True)
    return digest


def _remove(folder: Path, entry: dict) -> bool | None:
    """Take a copy away while it is the one the aid made: True when removed, False when there was nothing to remove or somebody changed
    it (it stays), None when it could not be removed."""
    path = folder / entry["name"]
    try:
        if not path.is_file() or path.resolve().parent != folder.resolve() or _sha256(path) != entry["sha256"]:
            return False
        path.unlink()
        return True
    except OSError:
        return None


def _sha256(path: Path) -> str:
    """The sha256 of a file."""
    with open(long_path(Path(path)), "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _read(path: Path) -> dict[str, dict[str, str]]:
    """The record: {entry id: {"name", "sha256"}}; none when there is no file, and none for an entry that is not well formed."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except ValueError:
        return {}
    return {key: value for key, value in data.items() if isinstance(value, dict) and isinstance(value.get("name"), str)
            and isinstance(value.get("sha256"), str) and Path(value["name"]).name == value["name"]} if isinstance(data, dict) else {}


def _write(path: Path, record: dict) -> None:
    """The record written whole or not at all (a temporary file, then a rename)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.part")
    write_bytes(temporary, json.dumps(record, ensure_ascii=False, indent=1).encode("utf-8"))
    patient_replace(temporary, path)


def copies(cases_root: Path) -> dict[str, Path]:
    """The copies of the record that are in the folder now: {entry id: the path of the copy}; none when there is no record."""
    folder = folder_of(cases_root)
    try:
        record = _read(Path(cases_root) / FOLDER / RECORD)
    except OSError:
        return {}
    return {entry_id: folder / entry["name"] for entry_id, entry in record.items() if (folder / entry["name"]).is_file()}
