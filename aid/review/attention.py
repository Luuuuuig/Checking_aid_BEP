"""The three ways the assistant can stop without a word, told in words (finding 4 and 9 of the company findings): a mailbox that cannot be
read for another reason than a lapsed sign-in, a disk that is nearly full, and a settings file with a slip. It does not import the page
library or aid/review/status.py, which reads these notes; the runner (aid/runner.py) writes them to its state file (digest_state.json) and
the digest (aid/notify.py) and the page name them.

mailbox_cause gives the cause of a mailbox error from the status code in it, never by its text ("denied" for 401 and 403, "missing" for 404,
"busy" for 429, a 5xx code or a Microsoft that cannot be reached, else "other"). disk_free asks the disk that holds a folder, also while the
runner can no longer write, and disk_low says whether it is nearly full: below DISK_MIN_BYTES, or below DISK_LOW_BYTES when that is less than
DISK_MIN_SHARE of the whole (a share alone would warn at 45 free gigabytes of a large disk). digest_notes gives the
lines the daily digest adds for the notes the state file holds and for the disk, in the language of the settings.
"""
import re
import shutil
from datetime import datetime
from pathlib import Path

from aid.review import contact
from aid.review.i18n import STRINGS

MAILBOX_ERROR = "mailbox_error"                  # the key of the digest state while the mailbox cannot be read: {"since", "cause", "code"}
ORDERS_ERROR = "orders_error"                      # the key while the folder for orders cannot be read: as MAILBOX_ERROR
SETTINGS_SLIP = "settings_unreadable"            # the key while the settings file cannot be read: {"since", "kind", "line", "char"}
CAUSES = ("denied", "missing", "busy", "unreachable", "other")
DISK_MIN_BYTES = 10 ** 9                         # below this many free bytes the disk is nearly full
DISK_LOW_BYTES = 5 * 10 ** 9                     # or below this many
DISK_MIN_SHARE = 0.05                            # that are also less than this share of the whole disk
_CODE = re.compile(r"\b([1-5][0-9]{2})\b")


def mailbox_cause(error: str) -> tuple[str, str | None]:
    """The cause of a mailbox error as one of CAUSES, with the status code when the error holds one; nothing else of the error."""
    found = _CODE.search(error)
    code = found.group(1) if found else None
    if code in ("401", "403"):
        return "denied", code
    if code == "404":
        return "missing", code
    if code == "429" or (code is not None and code.startswith("5")):
        return "busy", code
    if "Unreachable" in error:                   # this PC got no answer at all: no network, a proxy, a certificate
        return "unreachable", code
    return "other", code


def disk_free(path: Path) -> tuple[int, int] | None:
    """(free bytes, total bytes) of the disk that holds the folder, or its nearest parent that exists; None when it cannot be asked."""
    folder = Path(path)
    for candidate in (folder, *folder.parents):
        try:
            usage = shutil.disk_usage(candidate)
        except OSError:
            continue
        return usage.free, usage.total
    return None


def disk_low(free: int, total: int) -> bool:
    """Whether the free space is below DISK_MIN_BYTES, or below DISK_LOW_BYTES and DISK_MIN_SHARE of the disk."""
    return free < DISK_MIN_BYTES or (free < DISK_LOW_BYTES and total > 0 and free / total < DISK_MIN_SHARE)


def gigabytes(megabytes: int, language: str) -> str:
    """Free megabytes as gigabytes with one decimal, a comma in Dutch and a point in English."""
    text = f"{megabytes / 1000:.1f}"
    return text.replace(".", ",") if language == "nl" else text


def when(text) -> str | None:
    """A time of the state file as "dd-mm-jjjj hh:mm"; None for what is no time."""
    try:
        return f"{datetime.fromisoformat(text):%d-%m-%Y %H:%M}"
    except (TypeError, ValueError):
        return None


def digest_notes(state: dict, settings, root: Path) -> list[str]:
    """The lines the daily digest adds, each a sentence in the language of the settings: the mailbox that cannot be read, the settings
    file with a slip, and a disk that is nearly full (looked at now, so that it is told while the runner can still write)."""
    contact.use(settings.help_contact)           # the sentences name who helps, in the first digest of a process as well
    strings, notes = STRINGS[settings.language], []
    error = state.get(MAILBOX_ERROR)
    if isinstance(error, dict) and (since := when(error.get("since"))):
        cause = error.get("cause") if error.get("cause") in CAUSES else "other"
        notes.append(strings["assistant_mailbox_error"].format(since=since, reason=strings[f"mailbox_cause:{cause}"]))
    error = state.get(ORDERS_ERROR)
    if isinstance(error, dict) and (since := when(error.get("since"))):
        cause = error.get("cause") if error.get("cause") in CAUSES else "other"
        folder = settings.order_folder_name or settings.order_folder or ""
        notes.append(strings["orders_error_note"].format(folder=folder, since=since, reason=strings[f"mailbox_cause:{cause}"]))
    slip = state.get(SETTINGS_SLIP)
    if isinstance(slip, dict) and (since := when(slip.get("since"))):
        place = (strings["settings_slip_place"].format(line=slip["line"], char=slip["char"])
                 if isinstance(slip.get("line"), int) and isinstance(slip.get("char"), int) else "")
        notes.append(strings["settings_slip_digest"].format(since=since, place=place))
    free = disk_free(root)
    if free is not None and disk_low(*free):
        notes.append(strings["assistant_disk_low"].format(gb=gigabytes(free[0] // 10 ** 6, settings.language)))
    return notes
