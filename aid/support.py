"""The help file: one text file that the buyer can open and read before sending it to whoever helps, with what a helper needs to see why
the assistant stands still, and nothing of a document. E-mail addresses, file names, the names of suppliers that the assistant knows (those of
the settings and of the cases), passwords, keys and tokens are taken out. A name that stands in none of these places cannot be known, so the
file promises no more than that.

build_help_file(settings_file) writes <data folder>/hulp/hulpbestand-<yyyy-mm-dd-hhmm>.txt (a second file in the same minute gets
"-2", so that a file that was read is never overwritten) and returns its path. The data folder is the folder of the settings file. It
is made when the buyer presses the button on the page or double-clicks "Inkoopassistent hulpbestand maken" (aid/portable.py,
--support), never by itself, and nothing is sent: the buyer sends it. Nothing else is written, no case file is changed, and no
network is used.

What stands in it, in sections: the program (version, a fingerprint of its files, Python, the installed packages), this PC (Windows
version, time zone, free space of the data drive), the state of the assistant in words (aid/review/status.py), the settings in words
(a yes or no, a number and the choice of the reader, the language, the digest and the way of sending as they are; every text, list
and object as "ingesteld", "leeg" or a count; the authorization limit and the capture token only as "ingesteld" or "niet ingesteld"),
the cases counted by state and by week, each failed case by its id, the step it failed at and why in a word (never the error's text),
the last 100 lines of runner.log, start.log and runner.out, and the folders of data with their number of files and size (never their
contents). A settings file that cannot be read is told by the place of the wrong character.

What never stands in it: a case file, an audit record, a document, or the text of an error. The lines of the logs are scrubbed first
(scrub: the name of a document, with its spaces, after the stage words that the programs write before one, in quotes or in a path; the
values of a refused field; the supplier and person names and the secrets that the settings and cases hold; "Bearer ...", passwords and
tokens, e-mail addresses, GUIDs, the user's folder and long runs of letters and digits) and cut at LINE_CUT characters after that, so that a cut never
leaves the start of a secret.
"""
import getpass
import hashlib
import importlib.metadata
import os
import platform
import re
import shutil
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from aid import settings as aid_settings
from aid.review import status
from aid.review.i18n import STRINGS
from aid.settings import Settings, Slip

FOLDER = "hulp"                                  # in the data folder
LOG_LINES = 100                                  # the last lines taken of each log
LINE_CUT = 240                                   # the longest line of a log, after it is scrubbed
LINE_READ = 4000                                 # the start of a line that is scrubbed: far past LINE_CUT, so that a huge line costs little
SCAN_LIMIT = 20000                               # the files counted in the folders of data; more is told as "meer dan"
CHOICES = ("language", "reader", "digest", "send_via", "effort")      # the text settings that are told as they are: a choice, no free text
SECRET_SETTINGS = ("authorization_limit", "capture_token")            # told as "ingesteld" or "niet ingesteld" only
PROGRAM_SKIP = ("tests", "madeup", "practice", "basis_practice", "evalscripts", "colab")
_EMAIL = re.compile(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+")
_GUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_BEARER = re.compile(r"\bBearer\s+\S+", re.IGNORECASE)
_USER = re.compile(r"(?i)((?:[A-Z]:[\\/]+Users|/home|/Users)[\\/]+)[^\\/\"'\n:;,()<>|]+")           # a folder name may hold spaces
_SUFFIX = r"\.(?:pdf|eml|xls[xm]?|csv|png|jpe?g|tiff?|bmp|gif|heic|docx?|msg|txt|xml|zip|html?)\b"
_FILE = re.compile(r"[^\s\\/\"'<>|:*?]*" + _SUFFIX, re.IGNORECASE)
# A file name mostly holds spaces, so it is found by what stands around it: the stage word before it in a line of runner.log (up to
# ": ", which a name on Windows cannot hold), the words of the warning of a second look, the quotes around it, or the folder before it.
_STAGE = re.compile(r"^(\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d\S* (?:scan|set aside) ).+?(?=: |$)")
_LOOKED = re.compile(r"\b(of page \d+ of ).+?(?= could not be taken)")
_VALUE = re.compile(r"\binput_value=.*?(?=, input_type=|$)")
_QUOTED = re.compile(r"(?<![A-Za-z0-9])([\"'])(?:(?!\1).)*?" + _SUFFIX + r"\1", re.IGNORECASE)
_PATH = re.compile(r"(?:[A-Za-z]:)?[^\s\"'<>|:*?]*[\\/][^\"'<>|:*?\n]*?" + _SUFFIX, re.IGNORECASE)
_LEGAL_FORM = re.compile(r"(?i)[ ,]+(?:b\.?v\.?|n\.?v\.?|v\.?o\.?f\.?|gmbh|ltd\.?)$")
_PAIR = re.compile(r"(?i)(?<![A-Za-z])(password|passwd|pwd|wachtwoord|secret|token|api[_-]?key)"
                   r"(\s*[:=]\s*|\s+)(?!(?:niet )?ingesteld\b|leeg\b)(?:\"[^\"]*\"|\S+)")
_RUN = re.compile(r"\b[A-Za-z0-9]{24,}\b")
_MIXED = re.compile(r"(?=[A-Za-z0-9_-]*\d)\b[A-Za-z0-9_-]{24,}\b")


def build_help_file(settings_file: Path, now: datetime | None = None) -> Path:
    """Write the help file next to the settings file (see the module docstring) and return its path."""
    settings_file = Path(settings_file)
    now = now or datetime.now()
    folder = settings_file.resolve().parent / FOLDER
    folder.mkdir(exist_ok=True)
    text = help_text(settings_file, now)
    stem = f"hulpbestand-{now:%Y-%m-%d-%H%M}"
    for number in range(1, 1000):
        path = folder / (f"{stem}.txt" if number == 1 else f"{stem}-{number}.txt")
        try:
            with open(path, "x", encoding="utf-8", newline="\r\n") as out:
                out.write(text)
            return path
        except FileExistsError:
            continue
    raise OSError(f"{folder} holds too many help files of this minute")


def help_text(settings_file: Path, now: datetime) -> str:
    """The text of the help file for the settings file at the time `now`."""
    settings_file = Path(settings_file).resolve()
    data = settings_file.parent
    found = slip_of(settings_file)
    settings = _settings(settings_file) if found is None else None
    cases_root = Path(settings.cases_root) if settings is not None else data / "cases"
    names = _names(settings) if settings is not None else _raw_names(settings_file)
    names += _case_names(cases_root, now)
    names += [short for name in names if (short := _LEGAL_FORM.sub("", name)) != name]          # "Jansen BV" is written as "Jansen" too
    lines = [
        "Hulpbestand van de Inkoopassistent", f"Gemaakt op {now:%d-%m-%Y om %H:%M}.", "",
        "Dit bestand bevat geen documenten. Eruit gehaald zijn: adressen, bestandsnamen en de namen van leveranciers die de assistent kent, "
        "en wachtwoorden en sleutels. U kunt het openen en lezen voordat u het verstuurt. Er wordt niets vanzelf verstuurd: u stuurt het "
        "zelf aan degene die u helpt.",
        "This file holds no documents. Taken out are: addresses, file names and the names of suppliers that the assistant knows, and "
        "passwords and keys. You can read it before you send it. Nothing is sent by itself.", ""]
    for heading, body in (("Programma", _program()), ("Pc", _pc(data)), ("Stand van de assistent", _state(settings_file, cases_root, settings, now)),
                          ("Instellingen", _settings_words(settings, found)), ("Zaken", _cases(cases_root, now)),
                          ("Mislukte zaken", _failed(cases_root, now)), ("Logboeken", _logs(cases_root, data, names)),
                          ("Mappen in data", _folders(data))):
        lines += [f"== {heading}", *(body if heading in ("Programma", "Pc") else [scrub(line, names) for line in body]), ""]
    return "\n".join(lines) + "\n"


def slip_of(path: Path) -> Slip | None:
    """What is wrong with the settings file, as aid.settings.slip tells it; never raises."""
    try:
        return aid_settings.slip(path)
    except Exception:
        return Slip("unreadable")


def _settings(path: Path) -> Settings | None:
    try:
        return aid_settings.read_settings(path)
    except (OSError, ValueError):
        return None


def _names(settings: Settings | None) -> list[str]:
    """What the settings hold that must never stand in the file, to be taken out wherever it turns up: the secrets, the names of the
    suppliers and of the buyer, the addresses, the folder of the mailbox and the password of the mail server."""
    found: list[str] = []
    if os.environ.get("AID_MAIL_PASSWORD"):
        found.append(os.environ["AID_MAIL_PASSWORD"])
    if settings is None:
        return found
    from aid.review.buyer_settings import supplier_names
    for field in ("capture_token", "smtp_user", "mailbox", "mail_folder", "mail_folder_name", "order_folder", "order_folder_name", "buyer_name",
                  "buyer_email", "aid_email", "approver_email", "ms_tenant_id", "ms_client_id"):
        value = getattr(settings, field, None)
        if isinstance(value, str) and value:
            found.append(value)
    found += [str(address) for address in settings.own_addresses]
    found += [name for name in supplier_names(settings)]
    found += [str(address) for address in settings.supplier_emails.values()]
    return [name for name in found if len(name.strip()) >= 3]


def _case_names(cases_root: Path, now: datetime) -> list[str]:
    """The suppliers that the cases know, also those that stand in no setting."""
    try:
        lines = status.case_lines(cases_root, now, days=36500)
    except (OSError, ValueError):
        return []
    return sorted({line.supplier for line in lines if line.supplier and len(line.supplier.strip()) >= 3})


def _raw_names(path: Path) -> list[str]:
    """For a settings file that cannot be read: every text between quotes in it, but the names of the settings, the plain choices and the
    values of the folders, so that the names and secrets in it are still taken out of the logs."""
    plain = {*Settings.model_fields, "nl", "en", "llm", "parser", "daily", "per_case", "auto", "file", "smtp", "microsoft", "low", "medium", "high"}
    try:
        text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []
    for folder in re.findall(r'"(?:cases_root|po_store_root|watched_folder|digest_time|review_url|model)"\s*:\s*"([^"]*)"', text):
        plain.add(folder)
    found = [literal for literal in re.findall(r'"((?:[^"\\]|\\.)*)"', text)          # every one, so that the pairs of quotes stay in step
             if literal not in plain and len(literal.strip()) >= 3 and any(char.isalnum() for char in literal)]
    return [*found, *([os.environ["AID_MAIL_PASSWORD"]] if os.environ.get("AID_MAIL_PASSWORD") else [])]


def _signed_in() -> str | None:
    """The name of the user who is signed in on this PC; None when it cannot be told or is too short to be taken out of a text."""
    try:
        name = getpass.getuser()
    except Exception:                                           # no user database, no variable that names one
        return None
    return name if len(name) >= 3 else None


def scrub(text: str, names: list[str] = ()) -> str:
    """One line with every e-mail address, GUID, "Bearer" token, folder of a user, name of a document, long run of letters and digits and
    each of `names` (the secrets and names the settings and cases hold) taken out, each in the place it stood."""
    text = _STAGE.sub(r"\1<bestand>", text)                     # the file names first: a name taken out inside one would break it up
    text = _LOOKED.sub(r"\1<bestand>", text)
    text = _VALUE.sub("input_value=<waarde>", text)
    text = _QUOTED.sub(r"\1<bestand>\1", text)
    text = _PATH.sub("<bestand>", text)
    text = _FILE.sub("<bestand>", text)
    for name in sorted({name for name in names if len(name.strip()) >= 3}, key=len, reverse=True):
        text = re.sub(re.escape(name.strip()), "<naam>", text, flags=re.IGNORECASE)
    text = _BEARER.sub("Bearer <sleutel>", text)
    text = _PAIR.sub(lambda found: f"{found.group(1)}{found.group(2)}<sleutel>" if found.group(2).strip() or found.group(1).lower() in
                     ("password", "wachtwoord", "passwd") else found.group(0), text)
    text = _EMAIL.sub("<adres>", text)
    text = _GUID.sub("<id>", text)
    text = _USER.sub(r"\1<gebruiker>", text)
    if user := _signed_in():                                    # also where it is no folder under Users: a share, a home drive, a sentence
        text = re.sub(rf"(?i)(?<!\w){re.escape(user)}(?!\w)", "<gebruiker>", text)
    return _MIXED.sub("<sleutel>", _RUN.sub("<sleutel>", text))


def _program() -> list[str]:
    from aid.freeze import Deps
    package = Path(__file__).resolve().parent
    digest, count = hashlib.sha256(), 0
    for path in sorted(package.rglob("*.py")):
        relative = path.relative_to(package)
        if relative.parts[0] in PROGRAM_SKIP or any(part.startswith(".") or part == "__pycache__" for part in relative.parts):
            continue
        try:
            digest.update(relative.as_posix().encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
        except OSError:
            continue
        count += 1
    version = Deps.model_fields["aid_version"].default
    packages = sorted({f"{dist.metadata['Name']}=={dist.version}" for dist in importlib.metadata.distributions() if dist.metadata["Name"]},
                      key=str.lower)
    return [f"versie: {version}", f"vingerafdruk: {digest.hexdigest()[:12]} ({count} bestanden)", f"Python {platform.python_version()}",
            f"Pakketten ({len(packages)}):", *packages]


def _pc(data: Path) -> list[str]:
    try:
        free = f"{shutil.disk_usage(data).free / 1e9:.1f} GB"
    except OSError:
        free = "onbekend"
    offset = time.strftime("%z")
    return [f"Windows of systeem: {platform.platform()}", f"Tijdzone: {time.tzname[0]} (UTC{offset[:3]}:{offset[3:]})",
            f"Vrije ruimte op de schijf van data: {free}"]


def _state(settings_file: Path, cases_root: Path, settings: Settings | None, now: datetime) -> list[str]:
    if settings is None:
        return ["De instellingen kunnen niet worden gelezen, dus de stand is niet te geven."]
    strings = STRINGS["nl"]
    try:
        state = status.assistant(settings_file, cases_root, settings, now)
        cases = status.case_lines(cases_root, now)
        found = status.problems(state, cases)
    except (OSError, ValueError) as error:
        return [f"De bestanden van de assistent konden niet worden gelezen ({type(error).__name__})."]
    out = [f"Laatste ronde: {state.last_pass:%d-%m-%Y %H:%M}" if state.last_pass else "Laatste ronde: nog geen",
           f"Starter draait: {'ja' if state.launcher.running else 'nee'}; runner opgegeven: {'ja' if state.launcher.given_up else 'nee'}; "
           f"STOP-bestand: {'ja' if state.stopped else 'nee'}",
           f"Postvak: {state.mailbox.state}" + (f", aanmelding verlopen sinds {state.mailbox.lapsed:%d-%m-%Y %H:%M}" if state.mailbox.lapsed else ""),
           f"Lezer: {state.reader}"]
    if state.copilot is not None:
        out.append(f"Copilot werkt niet sinds {state.copilot.since:%d-%m-%Y %H:%M} (oorzaak: {state.copilot.cause})")
    out.append("Problemen:" if found else "Problemen: geen")
    for problem in found:
        text = strings.get(f"problem:{problem.kind}") or strings.get(f"problem:{problem.kind}_many") or problem.kind
        try:
            text = text.format(time=f"{problem.since:%d-%m-%Y %H:%M}" if problem.since else "", since=f"{problem.since:%d-%m-%Y %H:%M}"
                               if problem.since else "", n=problem.n, service="de AI-dienst", save="Opslaan")
        except (KeyError, IndexError, ValueError):
            pass
        out.append(f"- {problem.kind}: {text}")
    return out


def _settings_words(settings: Settings | None, found: Slip | None) -> list[str]:
    if settings is None:
        return [_slip_words(found)]
    out = []
    for name in Settings.model_fields:
        value = getattr(settings, name)
        if name in SECRET_SETTINGS:
            out.append(f"{name}: {'ingesteld' if value else 'niet ingesteld'}")
        elif isinstance(value, bool) or (isinstance(value, (int, float)) and not isinstance(value, bool)) or name in CHOICES:
            out.append(f"{name}: {value}")
        elif hasattr(value, "as_tuple"):                      # a Decimal: a number
            out.append(f"{name}: {value}")
        elif isinstance(value, (list, dict)):
            out.append(f"{name}: {len(value) or 'leeg'}")
        elif value is None or value == "":
            out.append(f"{name}: leeg")
        else:
            out.append(f"{name}: ingesteld")
    return out


def _slip_words(found: Slip | None) -> str:
    if found is None or found.kind == "unreadable":
        return "Het instellingenbestand kan niet worden gelezen."
    if found.kind == "missing":
        return "Het instellingenbestand ontbreekt."
    if found.kind == "json":
        return f"Het instellingenbestand kan niet worden gelezen: regel {found.line}, teken {found.char} klopt niet."
    return f"Het instellingenbestand kan niet worden gelezen: {len(found.fields)} instelling(en) zijn niet geldig: {', '.join(found.fields)}."


def _cases(cases_root: Path, now: datetime) -> list[str]:
    try:
        lines = status.case_lines(cases_root, now, days=36500)
    except (OSError, ValueError):
        return ["De zaken konden niet worden gelezen."]
    if not lines:
        return ["Geen zaken."]
    by_state = Counter(line.state for line in lines)
    by_week = Counter(f"{line.opened_at.isocalendar().year}-W{line.opened_at.isocalendar().week:02d}" for line in lines)
    return [f"Aantal zaken: {len(lines)}", *[f"{state}: {by_state[state]}" for state in status.STATES if by_state[state]],
            "Per week geopend:", *[f"{week}: {by_week[week]}" for week in sorted(by_week)]]


def _failed(cases_root: Path, now: datetime) -> list[str]:
    try:
        lines = [line for line in status.case_lines(cases_root, now, days=36500) if line.state in ("failed", "handled")]
    except (OSError, ValueError):
        return ["De zaken konden niet worden gelezen."]
    if not lines:
        return ["Geen."]
    return [f"{line.case_id}: {line.state}, stap: {status.failed_step(cases_root, line.case_id) or 'onbekend'}, reden: {line.reason or 'onbekend'}"
            for line in lines]


def _logs(cases_root: Path, data: Path, names: list[str]) -> list[str]:
    out = []
    for label, path in (("runner.log", Path(cases_root) / "runner.log"), ("start.log", data / "logs" / "start.log"),
                        ("runner.out", data / "logs" / "runner.out")):
        out.append(f"-- {label}")
        try:
            tail = path.read_text(encoding="utf-8", errors="replace").splitlines()[-LOG_LINES:]
        except OSError:
            out.append("(niet te lezen of er niet)")
            continue
        out += [scrub(line[:LINE_READ], names).rstrip()[:LINE_CUT] for line in tail] or ["(leeg)"]
    return out


def _folders(data: Path) -> list[str]:
    out = []
    try:
        children = sorted(path for path in data.iterdir() if path.is_dir())
    except OSError:
        return ["De map data kon niet worden gelezen."]
    for folder in children:
        files = size = 0
        try:
            for here, _, names in os.walk(folder):
                for name in names:
                    files += 1
                    try:
                        size += os.stat(os.path.join(here, name)).st_size
                    except OSError:
                        pass
                if files > SCAN_LIMIT:
                    break
        except OSError:
            pass
        more = "meer dan " if files > SCAN_LIMIT else ""
        out.append(f"{folder.name}: {more}{files} bestanden, {size / 1e6:.1f} MB")
    return out or ["(geen mappen)"]
