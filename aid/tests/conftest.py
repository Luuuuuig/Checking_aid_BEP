"""Shared pytest setup of the checking aid: the working directory, the settings every test uses, the made-up set, and the
dependencies of a pipeline run on it."""
import csv
import os
import shutil
import warnings
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from aid.settings import Settings, load_settings

REPO_ROOT = Path(__file__).resolve().parents[2]
# The three files of aid/madeup/out drawn through system fonts (two scans and one cart screenshot), whose bytes vary by OS.
DRAWN_MADEUP = ("MU05_conf.pdf", "MU16_conf.pdf", "CART02.png")

# SETTINGS is built while pytest imports this file, before any fixture has run, so its path comes from
# REPO_ROOT and not from the working directory. All values below are made up for the tests. In particular
# the authorization limit is a made-up test limit, not the buyer's real one, which is kept only in a
# settings.json outside the repository.
_example = load_settings(REPO_ROOT / "aid" / "settings.example.json")
SETTINGS = Settings.model_validate(_example.model_dump() | {
    "scan_reading": False,                                            # on in the example; a test about scans turns it on itself
    "first_cases_review": 0,                                          # the new-supplier rule fires only where a test sets it
    "authorization_limit": Decimal("5000"),                           # made-up test limit
    "supplier_lead_times": {f"S{i:02d}": 10 for i in range(1, 23)},   # the made-up suppliers S01 to S22
})
# Each made-up set of the madeup_out fixture, with the folder of the PO store that deps() files from it once per session.
_PO_STORES: dict[Path, Path] = {}


@pytest.fixture(scope="session", autouse=True)
def run_from_repository_root():
    """Run every test from the repository root, as `python3 -m pytest aid/tests -q` does, so that paths
    such as Path("aid/settings.example.json") resolve however pytest was started."""
    previous = Path.cwd()
    os.chdir(REPO_ROOT)
    yield
    os.chdir(previous)


class ReachedMicrosoft(BaseException):
    """A test made a real msal application, which asks Microsoft about the tenant. A BaseException, so that no `except Exception`
    of the code under test can hide it."""


@pytest.fixture(autouse=True)
def no_keyring(monkeypatch, request):
    """No test reaches the keychain or the libsecret keyring of this PC, its real folder of secrets, or Microsoft. msal-extensions'
    encrypted persistence is made unavailable, so that a SecretStore made in a test keeps its secrets in a plain owner-only file, as
    on a system without a keyring (on Windows the store takes DPAPI, which only encrypts the test's own file); default_secrets_dir()
    gives a folder under the test's tmp_path, wherever the runner and the review page use it; and msal's PublicClientApplication
    raises ReachedMicrosoft, so that a test that needs one gives its own fake."""
    import msal
    import msal_extensions

    def unavailable(location):
        raise RuntimeError("no keyring in the tests")

    def secrets_dir() -> Path:
        return request.getfixturevalue("tmp_path") / "default-secrets"

    def no_microsoft(*args, **kwargs):
        raise ReachedMicrosoft("a test made msal's PublicClientApplication, which asks Microsoft about the tenant")

    monkeypatch.setattr(msal_extensions, "build_encrypted_persistence", unavailable)
    for module in ("aid.connections.secrets", "aid.runner", "aid.review.page"):
        monkeypatch.setattr(f"{module}.default_secrets_dir", secrets_dir)
    monkeypatch.setattr(msal, "PublicClientApplication", no_microsoft)


@pytest.fixture(autouse=True)
def disk_with_room(monkeypatch):
    """The disk has room in every test, so that no test of the page, the digest or the alerts depends on how full the disk is of the PC
    that runs it. A folder that is not there fails as it does without this; a test of a full disk sets its own numbers."""
    asked = shutil.disk_usage
    monkeypatch.setattr(shutil, "disk_usage", lambda path: asked(path)._replace(total=500 * 10**9, used=300 * 10**9, free=200 * 10**9))


@pytest.fixture(scope="session")
def madeup_out(tmp_path_factory):
    """The made-up document set (aid/madeup), generated once per test session; returns the folder with the files. The three files
    drawn through system fonts (DRAWN_MADEUP) are overwritten with their committed copies from aid/madeup/out so their sha256 matches
    the recorded LLM answers on Windows too. deps() files the set's PO PDFs in a folder of the session the first time it is called."""
    from aid.madeup.generate import generate

    out = tmp_path_factory.mktemp("madeup")
    generate(REPO_ROOT / "aid" / "madeup" / "spec", out)
    committed = REPO_ROOT / "aid" / "madeup" / "out"
    for name in DRAWN_MADEUP:
        shutil.copyfile(committed / name, out / name)
    _PO_STORES[out] = tmp_path_factory.mktemp("po_store") / "store"
    return out


def preprocess_file(field, path: str):
    """Run gradio.File.preprocess while ignoring the ResourceWarning from the temporary file that gradio.components.file leaves
    unclosed on Python 3.11 on Windows."""
    from gradio.data_classes import FileData

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=r"^unclosed file ", category=ResourceWarning, module=r"^gradio\.components\.file$")
        return field.preprocess(FileData(path=path))


def read_csv(path) -> list[dict]:
    """The rows of a CSV file, read with the file closed again: a file left open for the garbage collector fails a test under -W
    error."""
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def one_question_each(d):
    """The Deps with the questions of before 2027 (the three tables, an e-mail for each kind of point), which the record of the made-up batch
    keeps: for the tests of what happens while more than one question of a case is out, which a run no longer asks by itself."""
    return d.model_copy(update={"settings": d.settings.model_copy(update={"plain_messages": False})})


def deps(tmp_path, madeup_out, writer=None, settings=None):
    """The dependencies of a pipeline run on the made-up set (Deps of aid/pipeline.py): the settings (SETTINGS unless given) with the
    cases under tmp_path/cases; a PO store in tmp_path/store, read with the settings' authorization limit, holding every PO PDF of
    the set; the parser as the reader; no decider; the writer (a PreparedWriter into tmp_path unless given); no mailer; and a clock
    that stands at 12 November 2026, 9:00.

    The PO PDFs of the madeup_out fixture are filed once per session and each call copies that store, which takes a small part of
    the time filing does; a version read from the copy has the copy's own po.pdf as its pdf_path (the store reads it from the
    version's own folder, aid/po_store.py), which holds the same bytes. A set from any other folder is filed for the call. A second
    call on the same tmp_path reuses its store and its cases."""
    from aid.decider import NoDecider
    from aid.execution.writer import PreparedWriter
    from aid.pipeline import Deps, read_with_parser
    from aid.po_store import PoStore

    settings = (settings or SETTINGS).model_copy(update={"cases_root": tmp_path / "cases"})
    root, filed = tmp_path / "store", _PO_STORES.get(madeup_out)
    if filed is None:
        _file_po_pdfs(madeup_out, root)
    else:
        if not filed.exists():
            _file_po_pdfs(madeup_out, filed)
        shutil.copytree(filed, root, dirs_exist_ok=True)      # a second call on one tmp_path reuses the copy
    return Deps(settings=settings, store=PoStore(root, settings.authorization_limit), reader=read_with_parser, decider=NoDecider(),
                writer=writer or PreparedWriter(tmp_path), mailer=None, clock=lambda: datetime(2026, 11, 12, 9, 0))


def _file_po_pdfs(madeup_out: Path, root: Path) -> None:
    """File every PO PDF of the made-up set into a PO store at root. A filing cut off by an error is removed, so that no later call
    copies half a store."""
    from aid.po_store import PoStore

    store = PoStore(root)
    try:
        for pdf in sorted(Path(madeup_out).glob("*_po_v*.pdf")):
            store.add(pdf)
        _pin_filed(root)
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise


FILED = datetime(2026, 11, 1, 9, 0)              # when the made-up POs count as filed: before every time the tests' clock gives


def _pin_filed(root: Path) -> None:
    """Set the time at which every version of the store at root counts as filed (the time of its po.json, as PoStore.filed_at reads
    it) to FILED, before the 12 November 2026, 9:00 of the tests' clock. Filed with the real clock, the made-up POs would count as
    filed after a change of a test once the suite runs after that moment, and the list would note such a print ("Exact toont
    nu"). The copies that deps() makes keep the time. A test that needs another time sets it with helpers.filed_on."""
    stamp = FILED.timestamp()
    for po_json in Path(root).glob("*/*/po.json"):
        os.utime(po_json, (stamp, stamp))
