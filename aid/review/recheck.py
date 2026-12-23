"""Single-case re-check without wiping the data folder: open a fresh confirmation case from an existing case's input files so the
runner processes it on its next pass while automatic SHA-256 duplicate skipping in the inbox stays intact.

An untouched open case (status "review" or "failed" in steps/08_result.json, with no buyer decisions, no writes, no sent messages, no
close records and no handled-by-hand mark) is finished as replaced (finish_replaced of aid/review/close.py) and removed from the
digest's reported list if present, so it leaves the review queue and is not double-counted. Any other case (closed, waiting for a
supplier, already replaced, or with any decisions, writes, messages or handled mark) is left untouched to preserve the full audit
trail and history.

Command-line usage:
    python -m aid.review.recheck --cases <cases_root> <case_id_or_po>
"""
import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

from aid.case import Case, _write_json, find_cases_by_hash, load_case, names_a_folder, sha256_file
from aid.execution.writer import LOG_FILE as WRITE_LOG
from aid.messaging import MESSAGES, SENT_FILE, may_have_sent
from aid.pipeline import RESULT_FILE
from aid.review import intake
from aid.review import status as aid_status
from aid.review.app import CAPTURE_FILE, DECISIONS_FILE, _saved_result
from aid.review.close import CLOSE_NAME, finish_replaced, replaced
from aid.review.i18n import STRINGS
from aid.sources.mailbox import open_free
from aid.tryout_mark import case_is_tryout


def recheck_case(cases_root: Path, case_id: str, now: datetime | None = None, language: str = "nl") -> Case:
    """Open a new confirmation case from an existing case's input files so the runner checks it again on its next pass.

    Refuses with ValueError if the case is not a confirmation, is a capture cart (capture.json present), is missing any of its
    input files on disk, or has not been read yet (no steps/08_result.json). If the old case is an untouched open review or failed
    case, finishes it as replaced and removes it from digest_state.json's reported list if present; otherwise leaves the old case
    untouched. Appends a "recheck_manual" line to <cases_root>/intake.jsonl and returns the new Case."""
    new, _ = _recheck_case(cases_root, case_id, now=now, language=language)
    return new


def _recheck_case(cases_root: Path, case_id: str, now: datetime | None = None, language: str = "nl") -> tuple[Case, bool]:
    """Carry out recheck_case and also report whether the old case was finished as replaced."""
    root = Path(cases_root)
    moment = datetime.now() if now is None else now
    old = load_case(root, case_id)
    if old.kind != "confirmation":
        raise ValueError(f"case {old.case_id} is not a confirmation ({old.kind})")
    if (old.root / CAPTURE_FILE).exists():
        raise ValueError(f"case {old.case_id} is a capture cart and cannot be rechecked")
    if not old.input_files or any(not Path(path).is_file() for path in old.input_files):
        raise ValueError(f"case {old.case_id} is missing its input files")
    if not (old.root / "steps" / RESULT_FILE).is_file():
        raise ValueError(f"case {old.case_id} has not been read yet; the runner checks it on its next pass")

    untouched = _is_untouched_open(old)
    new = open_free(root, old.kind, old.input_files, old.po_number, _not_before(old.root, moment), old.po_found_by, old.sender)
    did_replace = False
    if untouched:
        _drop_from_digest_state(root, old.case_id)
        finish_replaced(old, new.case_id, moment, language)
        did_replace = True
    intake.append(root, [(old.input_files[0].name, "recheck_manual", new.case_id)], moment)
    return new, did_replace


def existing_confirmation_cases(cases_root: Path, path: Path) -> list[Case]:
    """All non-capture confirmation cases under cases_root that hold an input file with the same sha256 as `path`, oldest first."""
    digest = sha256_file(Path(path))
    found = [case for case in find_cases_by_hash(Path(cases_root), digest)
             if case.kind == "confirmation" and not (case.root / CAPTURE_FILE).exists()]
    return sorted(found, key=lambda case: (_opened_at(case.root), case.case_id))


def recheck_from_upload(cases_root: Path, upload: Path, now: datetime | None = None, language: str = "nl") -> Case:
    """Find the latest matching confirmation case for `upload` and recheck it (recheck_case); raises ValueError if none matches."""
    matches = existing_confirmation_cases(cases_root, upload)
    if not matches:
        raise ValueError("no existing confirmation case matches this file")
    active = [case for case in matches if not replaced(case)]
    latest = (active or matches)[-1]
    return recheck_case(cases_root, latest.case_id, now=now, language=language)


def recent_recheck_choices(cases_root: Path, now: datetime, language: str) -> list[tuple[str, str]]:
    """Confirmation cases of the last 7 days plus any open or failed confirmation cases (aid_status.case_lines), excluding replaced
    cases and capture carts, as (label, case_id) pairs newest first for a dropdown."""
    root = Path(cases_root)
    strings = STRINGS[language]
    lines = sorted(aid_status.case_lines(root, now), key=lambda line: (line.opened_at, line.case_id), reverse=True)
    choices: list[tuple[str, str]] = []
    for line in lines:
        try:
            case = load_case(root, line.case_id)
        except (OSError, ValueError):
            continue
        if case.kind != "confirmation" or (case.root / CAPTURE_FILE).exists():
            continue
        if not case.input_files or any(not Path(path).is_file() for path in case.input_files):
            continue
        if not (case.root / "steps" / RESULT_FILE).is_file():
            continue
        order = f"{strings['po_document']} {line.po_number or strings['unknown_po']}"
        supplier = f" · {line.supplier}" if line.supplier else ""
        mark = f" {strings['hand_tryout']}" if case_is_tryout(root, line.case_id) else ""
        state = aid_status.state_text(line.state, language).lower()
        moment = line.opened_at.strftime("%d-%m-%Y %H:%M")
        choices.append((f"{order}{supplier}{mark} ({state}, {moment})", line.case_id))
    return choices


def _is_untouched_open(case: Case) -> bool:
    """Whether `case` is an untouched open review or failed case that should be finished as replaced on recheck."""
    if not (case.root / "steps" / RESULT_FILE).is_file():
        return False
    if (case.root / MESSAGES / SENT_FILE).exists() or may_have_sent(case) or (case.root / aid_status.HANDLED_FILE).exists():
        return False
    if _written(case.root / DECISIONS_FILE) or _written(case.root / WRITE_LOG):
        return False
    if _has_close_records(case):
        return False
    try:
        result = _saved_result(case)
    except (OSError, ValueError):
        return False
    return result.status in ("review", "failed")


def _written(path: Path) -> bool:
    """Whether `path` exists and holds anything other than white space."""
    try:
        return path.is_file() and bool(path.read_bytes().strip())
    except OSError:
        return True


def _has_close_records(case: Case) -> bool:
    """Whether steps/09_close.json holds any records (or exists and cannot be read)."""
    close_file = case.root / "steps" / f"09_{CLOSE_NAME}.json"
    if not close_file.exists():
        return False
    try:
        records = case.read_step(CLOSE_NAME).get("records")
        return bool(records)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return True


def _drop_from_digest_state(cases_root: Path, case_id: str) -> None:
    """Remove `case_id` from digest_state.json's reported list if present; do nothing when the file is absent or unchanged."""
    path = cases_root / aid_status.STATE_FILE
    if not path.is_file():
        return
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if not isinstance(state, dict):
        return
    reported = state.get("reported")
    if isinstance(reported, list) and case_id in reported:
        state["reported"] = [entry for entry in reported if entry != case_id]
        try:
            _write_json(path, state)
        except OSError:
            pass


def _elapsed(earlier: datetime, now: datetime) -> timedelta:
    """The time from earlier to now; a time without a zone is local time, so that one with a zone and one without compare."""
    if (earlier.utcoffset() is None) != (now.utcoffset() is None):
        earlier, now = earlier.astimezone(), now.astimezone()
    return now - earlier


def _not_before(folder: Path, now: datetime) -> datetime:
    """When to open the new case: at `now`, but no earlier than one second after the old case was opened, so the new folder always
    sorts strictly after the old one even within the same second."""
    try:
        opened = datetime.fromisoformat(json.loads((folder / "case.json").read_text(encoding="utf-8"))["opened_at"])
        gap = _elapsed(opened, now)
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return now
    return now if gap >= timedelta(seconds=1) else now + (timedelta(seconds=1) - gap)


def _opened_at(folder: Path) -> datetime:
    """The time the case was opened, normalized to local time without a zone for sorting; datetime.min when unreadable."""
    try:
        moment = datetime.fromisoformat(json.loads((folder / "case.json").read_text(encoding="utf-8"))["opened_at"])
        return moment.astimezone().replace(tzinfo=None) if moment.utcoffset() is not None else moment
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return datetime.min


def _resolve_target(cases_root: Path, target: str) -> str:
    """Resolve a CLI argument that is either an exact case_id or a PO number (picking the latest non-capture confirmation case)."""
    root = Path(cases_root)
    if names_a_folder(target) and (root / target / "case.json").is_file():
        return target
    if not root.is_dir():
        raise ValueError(f"no confirmation case found for {target!r}")
    matches: list[Case] = []
    for path in sorted(root.iterdir()):
        if path.name.startswith(".") or not (path / "case.json").is_file():
            continue
        try:
            case = load_case(root, path.name)
        except (OSError, ValueError):
            continue
        if case.kind == "confirmation" and not (case.root / CAPTURE_FILE).exists() and case.po_number == target:
            matches.append(case)
    if not matches:
        raise ValueError(f"no confirmation case found for {target!r}")
    matches.sort(key=lambda case: (_opened_at(case.root), case.case_id))
    active = [case for case in matches if not replaced(case)]
    return (active or matches)[-1].case_id


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: python -m aid.review.recheck --cases <cases_root> <case_id_or_po>."""
    parser = argparse.ArgumentParser(prog="python -m aid.review.recheck",
                                     description="Re-check a single confirmation case without deleting other cases or data.")
    parser.add_argument("--cases", required=True, type=Path, help="Path to the cases root folder.")
    parser.add_argument("--language", choices=("nl", "en"), default="nl", help="Language for replaced-case records (default: nl).")
    parser.add_argument("target", help="Exact case_id or purchase order number to re-check.")
    args = parser.parse_args(argv)
    try:
        old_id = _resolve_target(args.cases, args.target)
        new, did_replace = _recheck_case(args.cases, old_id, language=args.language)
    except (ValueError, FileNotFoundError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    action = "replaced" if did_replace else "kept"
    print(f"{new.case_id} ({action} {old_id})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
