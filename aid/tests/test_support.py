"""Tests of the help file (aid/support.py): one text file that a person reads before sending it, with what a helper needs and nothing of
a document, an address, a name of a supplier or person, a key or a token. The fixture is a settings file, a log and a case folder full
of such things, all made up."""
import json
import re
from datetime import datetime
from pathlib import Path

import pytest

from aid import portable, support
from aid.case import open_case
from aid.pipeline import CaseResult
from aid.review import view_extras

NOW = datetime(2026, 12, 22, 10, 15)
TOKEN = "made-up-token-for-the-test-shop"
TENANT = "11111111-2222-3333-4444-555555555555"
CLIENT = "66666666-7777-8888-9999-aaaaaaaaaaaa"
BEARER = "eyJ0eXAiOiJKV1QiLCJhbGciOiJSUzI1NiJ9.madeUpPayloadMadeUpPayload.madeUpSignatureMadeUp"
SECRETS = (TOKEN, TENANT, CLIENT, "buyer@example.com", "approver@example.org", "orders@supplier-secret.example.com", "Jansen Machinebouw",
           "Pieter de Vries", "Acme Fasteners", "AAMkADMadeUpFolderIdentifier0001=", "hunter2secret", "Kees Bakker", "madeUpPassword9")
DOCUMENT_TEXT = "Orderbevestiging Jansen Machinebouw artikel KM-0801 prijs 12,70 IBAN NL00MADE0123456789"


def make_data(tmp_path: Path) -> Path:
    """A data folder as a company has one, made up, with every kind of thing the file must not hold."""
    data = tmp_path / "data"
    for name in ("inbox", "cases", "po_store", "logs"):
        (data / name).mkdir(parents=True)
    settings = {
        "language": "nl", "buyer_email": "buyer@example.com", "aid_email": "aid@example.com", "approver_email": "approver@example.org",
        "buyer_name": "Pieter de Vries", "cases_root": "cases", "po_store_root": "po_store", "watched_folder": "inbox", "reader": "llm",
        "capture_token": TOKEN, "ms_tenant_id": TENANT, "ms_client_id": CLIENT, "mailbox": "orders@supplier-secret.example.com",
        "mail_folder": "AAMkADMadeUpFolderIdentifier0001=", "mail_folder_name": "Orderbevestigingen", "authorization_limit": "5000.00",
        "supplier_emails": {"Jansen Machinebouw": "orders@supplier-secret.example.com", "Acme Fasteners": "sales@example.org"},
        "supplier_lead_times": {"Jansen Machinebouw": 10}, "review_suppliers": ["Acme Fasteners"], "smtp_user": "Kees Bakker",
        "scan_reading": True, "price_pct": "2.5", "lead_time_tolerance_days": 7, "help_contact": "IT-helpdesk, 088 123 45 67",
    }
    (data / "settings.json").write_text(json.dumps(settings, indent=2), encoding="utf-8")
    (data / "cases" / "runner.log").write_text("\n".join([
        f"2026-12-22 09:00:00 Authorization: Bearer {BEARER}",
        "2026-12-22 09:00:01 scan MU02_Jansen_confirmation.pdf: error: [Errno 28] No space left on device",
        "2026-12-22 09:00:02 mail from orders@supplier-secret.example.com about Jansen Machinebouw failed",
        f"2026-12-22 09:00:03 tenant {TENANT} token {TOKEN} password hunter2secret",
        r"2026-12-22 09:00:04 reading C:\Users\kees.bakker\Documents\order 250101.xlsx and C:\Users\kees.bakker\scan.TIF",
        "2026-12-22 09:00:05 key AbCdEfGhIjKlMnOpQrStUvWxYz0123456789 stored",
        "2026-12-22 09:00:06 " + "x" * 400,
        "2026-12-22 09:00:07 mailbox: GraphError: HTTP 404",
    ]) + "\n", encoding="utf-8")
    (data / "logs" / "start.log").write_text("2026-12-22 08:00:00 folder start: started by Kees Bakker, madeUpPassword9\n", encoding="utf-8")
    (data / "logs" / "runner.out").write_text("2026-12-22 08:00:01 file orders.csv read\n", encoding="utf-8")
    pdf = data / "inbox" / "Jansen_conf.pdf"
    pdf.write_bytes(b"%PDF-1.4 " + DOCUMENT_TEXT.encode())
    case = open_case(data / "cases", "confirmation", [pdf], "250101", datetime(2026, 12, 21, 9, 0))
    (case.root / "audit.json").write_text(json.dumps({
        "settings": {"capture_token": TOKEN, "buyer_email": "buyer@example.com"},
        "errors": [{"step": "read_document", "error": f"ReaderError: could not read {DOCUMENT_TEXT}"}]}), encoding="utf-8")
    case.write_step(8, "result", CaseResult(case_id=case.case_id, status="failed", version=None, findings=None, actions=[], write_entries=[],
                                            messages=[], review_items=[], digest_line="x", error=f"ReaderError: could not read {DOCUMENT_TEXT}"))
    return data


@pytest.fixture
def data(tmp_path, monkeypatch):
    """The made-up folder data, with a made-up name of the user who is signed in: the help file takes that name out, also where it is a word of
    the file itself, such as "runner"."""
    monkeypatch.setattr(support.getpass, "getuser", lambda: "m.adeup")
    monkeypatch.setenv("AID_MAIL_PASSWORD", "madeUpPassword9")
    return make_data(tmp_path)


def written(data: Path) -> str:
    return support.build_help_file(data / "settings.json", NOW).read_text(encoding="utf-8")


def test_the_file_is_one_readable_text_file_in_data_hulp_with_the_time_in_its_name(data):
    path = support.build_help_file(data / "settings.json", NOW)
    assert path == data / "hulp" / "hulpbestand-2026-12-22-1015.txt"
    assert path.read_bytes().decode("utf-8").startswith("Hulpbestand van de Inkoopassistent")
    assert sorted(p.name for p in (data / "hulp").iterdir()) == ["hulpbestand-2026-12-22-1015.txt"]
    assert not path.read_bytes().startswith(b"PK")                            # no zip


@pytest.mark.parametrize("secret", SECRETS)
def test_nothing_of_a_document_an_address_a_name_a_key_or_a_token_is_in_the_file(data, secret):
    assert secret.lower() not in written(data).lower()


def test_no_text_of_a_document_and_no_file_name_is_in_the_file(data):
    text = written(data)
    for part in ("Orderbevestiging", "KM-0801", "IBAN", "NL00MADE", "12,70", "Jansen_conf", "MU02_Jansen", "order 250101.xlsx", "scan.TIF"):
        assert part not in text, part
    assert "<bestand>" in text and "kees.bakker" not in text
    assert "Bearer <" in text and "eyJ0eXAi" not in text and "AbCdEfGh" not in text


def test_the_file_says_what_it_holds_and_what_it_does_not(data):
    text = written(data)
    assert "geen documenten" in text and "u kunt het openen en lezen" in text.lower()


def test_each_section_is_there(data):
    text = written(data)
    for heading in ("Programma", "Pc", "Stand van de assistent", "Instellingen", "Zaken", "Mislukte zaken", "Logboeken", "Mappen in data"):
        assert re.search(rf"^== {heading}", text, re.M), heading
    assert "Python " in text and "Windows" in text or "Linux" in text
    assert "vrije ruimte" in text.lower() and "tijdzone" in text.lower()
    assert re.search(r"vingerafdruk: [0-9a-f]{12}", text) and "versie: " in text
    assert re.search(r"^\w[\w.-]*==[\w.+!-]+$", text, re.M)                   # a package line


def test_the_settings_are_told_in_words_and_never_by_value(data):
    text = written(data)
    assert "reader: llm" in text and "language: nl" in text and "scan_reading: True" in text and "price_pct: 2.5" in text
    assert "lead_time_tolerance_days: 7" in text
    assert "capture_token: ingesteld" in text and "authorization_limit: ingesteld" in text
    assert "buyer_email: ingesteld" in text and "cases_root: ingesteld" in text and "help_contact: ingesteld" in text
    assert "supplier_emails: 2" in text and "review_suppliers: 1" in text and "own_addresses: leeg" in text
    assert "5000" not in text
    assert "mailbox: ingesteld" in text and "smtp_host: leeg" in text


def test_a_token_that_is_not_set_is_told_as_not_set(tmp_path):
    data = make_data(tmp_path)
    raw = json.loads((data / "settings.json").read_text(encoding="utf-8"))
    raw.pop("capture_token"), raw.pop("authorization_limit")
    (data / "settings.json").write_text(json.dumps(raw), encoding="utf-8")
    text = written(data)
    assert "capture_token: niet ingesteld" in text and "authorization_limit: niet ingesteld" in text


def test_the_cases_are_counted_by_state_and_week_and_a_failed_case_by_its_step_without_its_error(data):
    text = written(data)
    assert re.search(r"failed: 1|mislukt: 1", text) or "Mislukt" in text
    assert re.search(r"2026-W5[0-3]: \d", text)
    section = text.split("== Mislukte zaken")[1].split("== ")[0]
    assert "250101_20261221T090000" in section and "read_document" in section
    assert "ReaderError" not in text and "could not read" not in text


def test_the_logs_are_cut_scrubbed_and_the_last_hundred_lines(data):
    log = data / "cases" / "runner.log"
    log.write_text("".join(f"2026-12-22 line {number}\n" for number in range(250)) + log.read_text(encoding="utf-8"), encoding="utf-8")
    text = written(data)
    section = text.split("== Logboeken")[1].split("== Mappen")[0]
    assert max(len(line) for line in section.splitlines()) <= 240 + 40
    assert section.count("2026-12-22 line ") <= 100
    assert "line 157\n" not in section + "\n" and "line 158" in section and "line 249" in section
    assert "09:00:06 <sleutel>" in section and "x" * 300 not in section


def test_the_folders_of_data_are_named_with_their_size_and_never_their_contents(data):
    section = written(data).split("== Mappen in data")[1]
    for name in ("inbox", "cases", "po_store", "logs"):
        assert re.search(rf"^{name}: \d+ bestanden", section, re.M), name
    assert "Jansen_conf" not in section


def test_a_settings_file_with_a_slip_still_gives_a_file_that_names_the_place(tmp_path):
    data = make_data(tmp_path)
    broken = (data / "settings.json").read_text(encoding="utf-8").replace('"scan_reading": true', '"scan_reading": True')
    (data / "settings.json").write_text(broken, encoding="utf-8")
    text = written(data)
    assert "kan niet worden gelezen" in text and re.search(r"regel \d+, teken \d+", text)
    assert TOKEN not in text and "buyer@example.com" not in text


def test_a_missing_settings_file_still_gives_a_file(tmp_path):
    folder = tmp_path / "data"
    folder.mkdir()
    path = support.build_help_file(folder / "settings.json", NOW)
    assert "ontbreekt" in path.read_text(encoding="utf-8")


def test_nothing_is_written_but_the_file_and_the_settings_stay_as_they_were(data):
    before = {path: path.read_bytes() for path in data.rglob("*") if path.is_file()}
    support.build_help_file(data / "settings.json", NOW)
    after = {path: path.read_bytes() for path in data.rglob("*") if path.is_file()}
    new = set(after) - set(before)
    assert [path.parent.name for path in new] == ["hulp"] and all(after[path] == before[path] for path in before)


def test_the_same_minute_does_not_overwrite_a_file_that_was_read_already(data):
    first = support.build_help_file(data / "settings.json", NOW)
    second = support.build_help_file(data / "settings.json", NOW)
    assert first != second and second.name == "hulpbestand-2026-12-22-1015-2.txt" and first.exists()


def test_scrub_takes_out_every_kind_of_value():
    text = support.scrub("mail a.b@example.com guid 11111111-2222-3333-4444-555555555555 Bearer abc.def-ghi file scan one.PDF and x.csv "
                         "C:\\Users\\Piet\\a /home/piet/b token ABCDEFGHIJKLMNOPQRSTUVWXYZ12", ["Acme Fasteners"])
    for gone in ("a.b@example.com", "11111111-2222", "abc.def-ghi", "one.PDF", "x.csv", "Piet", "piet", "ABCDEFGHIJKL"):
        assert gone not in text, gone
    assert support.scrub("a Acme Fasteners b acme fasteners", ["Acme Fasteners"]).count("<naam>") == 2


def test_the_page_text_about_the_file_is_true(data):
    """The sentence of the page says the file holds no documents, passwords or keys: it names no value that stood in the fixture."""
    from aid.review.i18n import STRINGS
    assert "geen documenten" in STRINGS["nl"]["support_done"] and "no documents" in STRINGS["en"]["support_done"]


def test_the_cmd_file_runs_the_support_command_of_the_folder_python():
    files = portable.start_files()
    text = files[portable.SUPPORT_CMD]
    assert portable.SUPPORT_CMD == "Inkoopassistent hulpbestand maken.cmd"
    assert '-I -X utf8 -m aid.portable --support "%~dp0data"' in text and text.endswith("\r\n")
    assert "pause" in text


def test_the_command_makes_the_file_and_names_it(data, capsys):
    assert portable.main(["--support", str(data)]) == 0
    out = capsys.readouterr().out
    assert "hulpbestand-" in out and list((data / "hulp").glob("hulpbestand-*.txt"))


def test_the_start_looks_for_text_recognition_as_something_that_may_be_missing(tmp_path, monkeypatch):
    import importlib.util
    assert portable.MAY_BE_MISSING == ("rapidocr", "onnxruntime")
    found = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda name, *a: None if name == "rapidocr" else found(name, *a))
    assert portable.optional_missing() == ["rapidocr"]
    lines = []
    monkeypatch.setattr(portable, "self_check", lambda: [])
    assert portable._checked(lines.append, "folder start") is True                 # the start goes on
    assert len(lines) == 1 and "text recognition is missing (rapidocr)" in lines[0]
    monkeypatch.setattr(importlib.util, "find_spec", found)
    lines.clear()
    assert portable._checked(lines.append, "folder start") is True and (not lines or "text recognition" in lines[0])


# One line of each kind that the runner, the launcher, the review page's reader and the review page write, with what a helper must still
# read and what must be gone. The names are made up and stand in no setting of the fixture.
SUPPLIER = "Zandstra Techniek BV"                # a supplier that only a case of the folder knows
FILE = "Orderbevestiging Jansen Techniek BV 250101.pdf"
USER = "Piet de Vries"
FOLDER = rf"C:\Users\{USER}\Inkoop\data\inbox"
AT = "2026-12-22T08:00:01"
WRITTEN = [
    (f"{AT} scan {FILE}: error: PdfError", [f"{AT} scan <bestand>: error: PdfError"], ["Jansen", "Orderbevestiging"]),
    (f"{AT} set aside Bevestiging van Jansen Techniek.eml/scan 2.pdf: not read after 30 days; moved to processed/",
     [f"{AT} set aside <bestand>: not read after 30 days; moved to processed/"], ["Jansen", "Bevestiging", "scan 2"]),
    (f"{AT} set aside Offerte Jansen.zip: PermissionError: the file stays in the watched folder and is tried again at the next pass",
     [f"{AT} set aside <bestand>: PermissionError: the file stays"], ["Jansen", "Offerte"]),
    (f"{AT} scan mail.eml/Offerte Jansen (1).PDF: error: [Errno 13] Permission denied: {FOLDER!r}", ["scan <bestand>: error: [Errno 13]"],
     ["Jansen", "Offerte", "de Vries"]),
    (f"{AT} scan: FileNotFoundError: [Errno 2] No such file or directory: {FOLDER + chr(92) + 'Offerte Jansen.pdf'!r}",
     [f"{AT} scan: FileNotFoundError: [Errno 2] No such file or directory: '<bestand>'"], ["Jansen", "Offerte", "de Vries"]),
    (f'{AT} 250101_20261221T090000: PermissionError: [Errno 13] Permission denied: "{FOLDER}\\Prijzen van Jansen\'s zaak.xlsx"; the case is '
     "tried again at the next pass (try 1 of 3)", ["250101_20261221T090000: PermissionError", "try 1 of 3"], ["Jansen", "Prijzen", "de Vries"]),
    (rf"{AT} mailbox: could not read {FOLDER}\Offerte Jansen.pdf now", [f"{AT} mailbox: could not read <bestand> now"],
     ["Jansen", "Offerte", "de Vries"]),
    (rf"{AT} work folder: PermissionError: C:\Users\{USER}\Inkoop\data\cases\tmp\work could not be read; the runner goes on",
     ["<gebruiker>", "could not be read; the runner goes on"], ["de Vries", "Piet"]),
    (rf"{AT} cases root: PermissionError: [WinError 5] Access is denied: 'C:\\Users\\{USER}'", ["Access is denied"], ["de Vries", "Piet"]),
    ("the second look at line 3 of page 1 of Offerte van Jansen Techniek.pdf could not be taken: TimeoutError",
     ["of page 1 of <bestand> could not be taken: TimeoutError"], ["Jansen", "Offerte"]),
    (rf'  File "C:\Users\{USER}\Inkoop\app\aid\runner.py", line 10, in run', ["runner.py", "line 10, in run"], ["de Vries", "Piet"]),
    (f"{AT} digest: ValidationError: 1 validation error for CaseResult supplier Input should be a valid string [type=string_type, "
     "input_value=['Jansen Techniek'], input_type=list]", ["validation error for CaseResult", "input_type=list"], ["Jansen"]),
    (f"{AT} settings: SettingsRefused (reader): the changed settings cannot be used; the settings in use are kept",
     [f"{AT} settings: SettingsRefused (reader): the changed settings cannot be used"], []),
    (f"{AT} mailbox: read after an earlier failure", [f"{AT} mailbox: read after an earlier failure"], []),
    (f"{AT} order folder: 2 new e-mails could not be read and were passed over", ["order folder: 2 new e-mails could not be read"], []),
    (f"{AT} intake file: OSError: 1 line could not be written; it is tried again", ["intake file: OSError: 1 line could not be written"], []),
    (f"{AT} digest: not sent: in the test mode the digest goes to the own addresses only", ["digest: not sent: in the test mode"], []),
    (f"{AT} 250101_20261221T090000: read by a layout template after 3 tries of the AI service: CopilotError: HTTP 503",
     ["read by a layout template after 3 tries of the AI service: CopilotError: HTTP 503"], []),
    ("2026-12-22 08:00:00 started runner (process 12, start 1)", ["started runner (process 12, start 1)"], []),
    ("2026-12-22 08:00:00 runner ended with exit code 1; started again in 5 seconds", ["ended with exit code 1; started again"], []),
    ("2026-12-22 08:00:00 the state file (state.json) could not be written (OSError); trying again",
     ["the state file (state.json) could not be written (OSError)"], []),
    (f"{AT} mailbox: GraphError: Zandstra Techniek is not a folder", ["mailbox: GraphError:", "is not a folder"], ["Zandstra"]),
    (f"{AT} mailbox: GraphError: client_secret=abc.def~ghi refused", ["client_secret=<sleutel> refused"], ["abc.def", "~ghi"]),
]


def with_supplier_case(data: Path) -> None:
    pdf = data / "inbox" / "Zandstra.pdf"
    pdf.write_bytes(b"%PDF-1.4 made up")
    case = open_case(data / "cases", "confirmation", [pdf], "250102", datetime(2026, 12, 21, 9, 0))
    case.write_step(8, "result", CaseResult(case_id=case.case_id, status="failed", version=None, findings=None, actions=[], write_entries=[],
                                            messages=[], review_items=[], digest_line="x", error="x", supplier=SUPPLIER))


@pytest.mark.parametrize("line, kept, gone", WRITTEN, ids=[str(number) for number in range(len(WRITTEN))])
def test_each_kind_of_line_keeps_what_a_helper_needs_and_loses_the_names(data, line, kept, gone):
    with_supplier_case(data)
    (data / "cases" / "runner.log").write_text(line + "\n", encoding="utf-8")
    section = written(data).split("-- runner.log")[1].split("-- start.log")[0]
    for part in kept:
        assert part in section, (part, section)
    for part in gone:
        assert part.lower() not in section.lower(), (part, section)


def test_the_promise_is_no_more_than_is_true_in_the_file_on_the_page_and_in_the_readme(data):
    from aid.review.i18n import STRINGS
    text = written(data)
    assert "de namen van leveranciers die de assistent kent" in text and "the names of suppliers that the assistant knows" in text
    assert "namen van leveranciers of personen" not in text
    for key in ("support_intro", "support_done"):
        assert "namen van leveranciers die de assistent kent" in STRINGS["nl"][key]
        assert "names of suppliers that the assistant knows" in STRINGS["en"][key]
    readme = " ".join(portable.start_files()["LEESMIJ.txt"].split())
    assert "de namen van leveranciers die de assistent kent" in readme and "adressen, namen," not in readme


def test_the_field_of_the_days_starts_its_sentence_with_een():
    """And is one piece of text: the script that gives the page library's own words their language writes into the first piece it finds, so
    that a sentence of two lines stood there with its second line twice."""
    from aid.review.i18n import STRINGS
    assert STRINGS["nl"]["extra_days_info"].startswith("Eén dag of periode per regel")
    assert not any("\n" in STRINGS[language][key] for language in ("nl", "en") for key in view_extras.WORDS.values())
