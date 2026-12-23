"""The patient rename of aid/patient_replace.py, and the saves that use it. On Windows another program (a virus scanner, the search
indexer) can hold a file for a moment just after it was written, and Windows then refuses a rename over it with PermissionError.
The refusals here are made with monkeypatch on os.replace, the name the helper calls, and the waits are recorded, never slept."""
import json
import os
from datetime import date
from pathlib import Path

import pytest

import aid.patient_replace as patient
from aid import pricelist
from aid.case import _write_json
from aid.execution import attach_folder
from aid.po_store import PoStore
from aid.readers import ocr_text
from aid.readers.notes import SEEN_FILE, write_seen
from aid.settings import load_settings, update_settings_file
from aid.tests.test_settings_tab import settings_file
from aid.start import STATE_FILE
from aid.tests.test_start import Clock, Spawn, run, stop_at
from aid.tryout import write_cart


@pytest.fixture
def waits(monkeypatch):
    """The waits the helper asks for, in order; none is slept."""
    asked: list[float] = []
    monkeypatch.setattr(patient, "sleep", asked.append)
    return asked


def refused(monkeypatch, times: int | None, error=PermissionError(13, "Access is denied"), target: str | None = None):
    """Make os.replace refuse the first `times` renames (every rename when None) and do the rest; the list of tries is returned.
    With `target`, only the renames over a file of that name are counted and refused. A helper that tries more than 100 times
    meets an AssertionError, so that a retry with no end fails the test instead of running for ever."""
    tries, real = [], os.replace

    def replace(source, onto):
        if target is not None and Path(onto).name != target:
            return real(source, onto)
        tries.append((Path(source).name, Path(onto).name))
        if len(tries) > 100:
            raise AssertionError("more than 100 tries of one rename")
        if times is None or len(tries) <= times:
            raise error
        return real(source, onto)
    monkeypatch.setattr(os, "replace", replace)
    return tries


def test_a_rename_that_is_allowed_at_once_is_done_once_with_no_wait(tmp_path, monkeypatch, waits):
    source, target = tmp_path / "new", tmp_path / "file"
    source.write_text("new", encoding="utf-8")
    target.write_text("old", encoding="utf-8")
    tries = refused(monkeypatch, 0)
    patient.patient_replace(source, target)
    assert tries == [("new", "file")] and waits == []
    assert target.read_text(encoding="utf-8") == "new" and not source.exists()


def test_a_rename_refused_twice_and_then_allowed_lands_after_two_waits(tmp_path, monkeypatch, waits):
    source, target = tmp_path / "new", tmp_path / "file"
    source.write_text("new", encoding="utf-8")
    target.write_text("old", encoding="utf-8")
    tries = refused(monkeypatch, 2)
    patient.patient_replace(source, target)
    assert len(tries) == 3 and waits == list(patient.WAITS[:2])
    assert target.read_text(encoding="utf-8") == "new" and not source.exists()


def test_a_rename_refused_every_time_raises_the_last_refusal_after_the_fixed_number_of_tries(tmp_path, monkeypatch, waits):
    source, target = tmp_path / "new", tmp_path / "file"
    source.write_text("new", encoding="utf-8")
    target.write_text("old", encoding="utf-8")
    last = PermissionError(13, "Access is denied")
    tries = refused(monkeypatch, None, last)
    with pytest.raises(PermissionError) as raised:
        patient.patient_replace(source, target)
    assert raised.value is last
    assert len(tries) == patient.TRIES == len(patient.WAITS) + 1 and waits == list(patient.WAITS)
    assert 1.5 <= sum(patient.WAITS) <= 2.0                     # about 2 seconds in all at the most
    assert target.read_text(encoding="utf-8") == "old" and source.read_text(encoding="utf-8") == "new"


def test_another_error_is_raised_at_once_with_no_second_try(tmp_path, monkeypatch, waits):
    tries = refused(monkeypatch, None, FileNotFoundError(2, "The system cannot find the file specified"))
    with pytest.raises(FileNotFoundError):
        patient.patient_replace(tmp_path / "gone", tmp_path / "file")
    assert len(tries) == 1 and waits == []


def test_a_settings_save_whose_rename_is_refused_twice_lands_and_leaves_no_temporary_file(tmp_path, monkeypatch, waits):
    path = settings_file(tmp_path)
    tries = refused(monkeypatch, 2)
    saved = update_settings_file(path, {"price_pct": "3.5"})
    assert len(tries) == 3 and len(waits) == 2 and len({source for source, _ in tries}) == 1      # the same temporary file each try
    assert json.loads(path.read_text(encoding="utf-8"))["price_pct"] == "3.5" == str(saved.price_pct) == str(load_settings(path).price_pct)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["settings.json"]


def test_a_settings_save_whose_rename_is_refused_every_time_raises_and_leaves_the_file_as_it_was(tmp_path, monkeypatch, waits):
    path = settings_file(tmp_path)
    before = path.read_bytes()
    tries = refused(monkeypatch, None)
    with pytest.raises(PermissionError):
        update_settings_file(path, {"price_pct": "3.5"})
    assert len(tries) == patient.TRIES and waits == list(patient.WAITS)
    assert path.read_bytes() == before and sorted(p.name for p in tmp_path.iterdir()) == ["settings.json"]


def test_a_case_json_whose_rename_is_refused_once_holds_the_new_content(tmp_path, monkeypatch, waits):
    folder = tmp_path / "case"                 # one folder down: a case.json right in tmp_path would make the base folder a cases root
    folder.mkdir()
    path = folder / "case.json"
    path.write_text('{"old": 1}\n', encoding="utf-8")
    tries = refused(monkeypatch, 1)
    _write_json(path, {"new": 2})
    assert len(tries) == 2 and len(waits) == 1
    assert json.loads(path.read_text(encoding="utf-8")) == {"new": 2} and sorted(p.name for p in folder.iterdir()) == ["case.json"]


def test_the_state_file_of_the_launcher_whose_rename_is_refused_once_is_written_and_its_claim_stands(tmp_path, monkeypatch, waits):
    folder = tmp_path / "launcher"
    folder.mkdir()
    (folder / "settings.json").write_text("{}", encoding="utf-8")
    tries = refused(monkeypatch, 1, target=STATE_FILE)
    clock = Clock()
    stop_at(clock, folder, clock.now + 12)
    spawn = Spawn(clock)
    assert run(folder, clock, spawn) == 0 and spawn.calls != []                 # the claim stood: the parts were started
    assert len(tries) >= 3 and waits[0] == patient.WAITS[0]
    assert sorted(p.name for p in folder.glob(".start_state*")) == []


def test_a_po_json_whose_rename_is_refused_once_is_filed(tmp_path, monkeypatch, waits, madeup_out):
    tries = refused(monkeypatch, 1, target="po.json")
    store = PoStore(tmp_path / "store")
    store.add(madeup_out / "MU03_po_v1.pdf")
    assert len(tries) == 2 and waits == [patient.WAITS[0]] and [v.version for v in store.versions("250103")] == [1]
    assert not list((tmp_path / "store").rglob("*.tmp"))


def test_a_try_out_cart_whose_rename_is_refused_once_is_written(tmp_path, monkeypatch, waits, madeup_out):
    store = PoStore(tmp_path / "store")
    po = store.add(madeup_out / "MU03_po_v1.pdf")
    tries = refused(monkeypatch, 1, target="250103_none.html")
    name = write_cart(tmp_path / "cases", po, "none", date(2026, 11, 12))
    assert name == "250103_none.html" and len(tries) == 2 and waits == [patient.WAITS[0]]
    assert sorted(p.name for p in (tmp_path / "cases" / "tryout").iterdir()) == [name]


def test_the_record_of_the_sentences_seen_whose_rename_is_refused_once_is_written(tmp_path, monkeypatch, waits):
    tries = refused(monkeypatch, 1, target=SEEN_FILE)
    write_seen(tmp_path / "cases", {"suppliers": {"S01": {"sentences": {}, "accounts": {}}}})
    assert len(tries) == 2 and waits == [patient.WAITS[0]]
    assert json.loads((tmp_path / "cases" / SEEN_FILE).read_text(encoding="utf-8")) == {"suppliers": {"S01": {"sentences": {}, "accounts": {}}}}
    assert [path.name for path in (tmp_path / "cases").iterdir()] == [SEEN_FILE]


def test_a_ready_pdf_and_its_record_whose_renames_are_refused_once_stand_in_the_folder(tmp_path, monkeypatch, waits):
    source = tmp_path / "cases" / "250101_x" / "inbox" / "conf.pdf"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"%PDF made up")
    folder = tmp_path / "cases" / "prepared" / "bijvoegen"
    tries = refused(monkeypatch, 1, target="conf.pdf")
    digest = attach_folder._copy(tmp_path / "cases", source, folder / "conf.pdf")
    assert len(tries) == 2 and waits == [patient.WAITS[0]]
    assert (folder / "conf.pdf").read_bytes() == source.read_bytes() and digest == attach_folder._sha256(source)
    assert [path.name for path in folder.iterdir()] == ["conf.pdf"]
    monkeypatch.undo()
    monkeypatch.setattr(patient, "sleep", waits.append)
    tries = refused(monkeypatch, 1, target="bijvoegen.json")
    attach_folder._write(tmp_path / "bijvoegen.json", {"a": {"name": "conf.pdf", "sha256": digest}})
    assert len(tries) == 2 and attach_folder._read(tmp_path / "bijvoegen.json") == {"a": {"name": "conf.pdf", "sha256": digest}}


def test_a_searchable_copy_whose_rename_is_refused_once_is_written(tmp_path, monkeypatch, waits):
    tries = refused(monkeypatch, 1, target="scan.pdf.ocr.json")
    ocr_text._replace(tmp_path / "scan.pdf.ocr.json", b"{}")
    assert len(tries) == 2 and waits == [patient.WAITS[0]] and (tmp_path / "scan.pdf.ocr.json").read_bytes() == b"{}"
    assert [path.name for path in tmp_path.iterdir()] == ["scan.pdf.ocr.json"]


def test_a_mail_and_a_purchase_order_of_the_mailbox_whose_renames_are_refused_once_are_saved_in_that_sync(tmp_path, monkeypatch, waits, madeup_out):
    """A scanner that looks at each new file at once would otherwise end every sync at its first mail."""
    from aid.tests import test_microsoft_mail as mail
    name = mail.eml_name("M1", "2026-11-12T09:01:00Z")
    mail.connected(tmp_path)
    session = mail.FakeSession({("GET", mail.DELTA_1): mail.page([mail.message("M1", "2026-11-12T09:01:00Z")], delta_link=mail.DELTA_2),
                                ("GET", mail.value_url("M1")): mail.FakeResponse(content=mail.supplier_mail("M1"))})
    tries = refused(monkeypatch, 1, target=name)
    done = mail.sync(tmp_path, session)
    assert done.error is None and [path.name for path in done.saved] == [name] and len(tries) == 2 and len(waits) == 1
    po = (madeup_out / "MU01_po_v1.pdf").read_bytes()
    order = mail.order_name("S1", "2026-11-12T09:00:30Z", po)
    mail.orders_connected(tmp_path)
    session = mail.FakeSession({("GET", mail.ORDERS_1): mail.page([mail.sent("S1")], delta_link=mail.ORDERS_2),
                                ("GET", mail.value_url("S1")): mail.FakeResponse(content=mail.order_mail(51, ("a.pdf", po)))})
    monkeypatch.undo()
    asked = []
    monkeypatch.setattr(patient, "sleep", asked.append)
    tries = refused(monkeypatch, 1, target=order)
    done = mail.orders_sync(tmp_path, session)
    assert done.error is None and [path.name for path in done.saved] == [order] and len(tries) == 2 and len(asked) == 1


def test_a_file_of_the_price_lists_whose_rename_is_refused_is_tried_again_and_left_as_it_was_after_the_last_refusal(tmp_path, monkeypatch, waits):
    """The stored prices, the kept columns and the list of prices to enter are all written by aid/pricelist.py, again and again."""
    path = tmp_path / "prices" / "article_prices.json"
    pricelist._write_whole(path, {"old": 1})
    with monkeypatch.context() as patched:
        tries = refused(patched, 2)
        pricelist._write_whole(path, {"new": 2})
    assert len(tries) == 3 and waits == list(patient.WAITS[:2]) and json.loads(path.read_text(encoding="utf-8")) == {"new": 2}
    before = path.read_bytes()
    waits.clear()
    with monkeypatch.context() as patched:
        tries = refused(patched, None)
        with pytest.raises(PermissionError):
            pricelist._write_whole(path, b"other")
    assert len(tries) == patient.TRIES and waits == list(patient.WAITS)
    assert path.read_bytes() == before and [p.name for p in path.parent.iterdir()] == [path.name]
