"""Tests of the settings tab of the review page (aid/review/page.py, its strings in aid/review/i18n.py) and of the six settings it
writes (aid/settings.py). The sign-in is a fake msal application and Microsoft Graph is FakeSession (aid/tests/fakes.py): no test
opens a browser or reaches the network."""
import hashlib
import json
import os
import re
import shutil
import socket
import stat
import sys
from datetime import datetime, timedelta
from decimal import Decimal
from email import message_from_bytes, policy
from pathlib import Path

import pytest
import requests

from aid.case import open_case
from aid.connections.microsoft import COPILOT_SCOPES, MAIL_SCOPES, SHARED_SCOPES, SIGN_IN_AGAIN, MicrosoftAccount
from aid.connections.secrets import SecretStore
from aid.execution.by_hand import mark, open_changes
from aid.madeup.generate import TRYOUT_PO_LAYOUT, Row, Text, pdf_bytes, tryout_po_pages
from aid.po_store import PoStore
from aid.readers.po_export import read_export
from aid.review.__main__ import company_values, launch_options, refuse_share
from aid.review.buyer_settings import BUYER_FIELDS, SUPPLIER_FIELDS, supplier_rows
from aid.review.exact_settings import FORM as EXACT_FORM
from aid.review.exact_settings import (EXPORT_FORM, MEANINGS, NO_COLUMN, SLOTS, export_headers, field_label, line_headers, page_lines,
                                       table_head)
from aid.review import extras
from aid.review.i18n import STRINGS
from aid.review.page import COMPACT_GROUPS, NEW_SUPPLIER, build_app, import_gradio
from aid.settings import Settings, SettingsInvalid, is_address, load_settings, read_settings, update_settings_file
from aid.sources.mailbox import NOT_AN_EXPORT, scan_folder
from aid.tests.conftest import SETTINGS, ReachedMicrosoft, deps, preprocess_file
from aid.tests.fakes import (ACCESS_TOKEN, CLIENT_ID, COPILOT, GRAPH, TENANT_ID, USERNAME, FakeApp, FakeResponse, FakeSession,
                             case_result, copilot_answer, copilot_session, sent_text, sign_in_event)
from aid.tests.helpers import (ANDERS_FORM, ANDERS_LAYOUT, ANDERS_MEANINGS, ANDERS_PO, COMMAS_TITLES, ERP_FORM, ERP_MEANINGS, EXPORT_COLUMNS,
                               EXPORT_NL, EXPORT_NL_COLUMNS, EXPORT_NL_FORM, EXPORT_NL_ORDERS, EXPORT_NL_READ, EXPORT_NL_READ_EN,
                               EXPORT_NL_TITLES, MADEUP_LAYOUT, SAMPLES, SORTED_BY_DATE, SORTED_BY_DATE_COLUMNS, SORTED_BY_DATE_LONG, TABS_TITLES, TIE_TITLES,
                               TITLE_COMMAS, WIDE_TITLES, shown_headings, skipped_headings, write_cut_samples, write_sheet,
                               write_title_samples)
from aid.tests.test_status import launcher_state
from aid.tryout import CART_CHANGES, CHANGES, cart_html, confirmation_pdf

FOLDER = "AAMkADMadeUpFolder0001="
SIX = {"ms_tenant_id": TENANT_ID, "ms_client_id": CLIENT_ID, "mailbox": None, "mail_folder": FOLDER, "mail_folder_name": "Orderbevestigingen",
       "send_via": "auto"}
FOLDERS = FakeResponse(json_data={"value": [{"id": "AAMkADInbox=", "displayName": "Postvak IN", "totalItemCount": 40},
                                            {"id": FOLDER, "displayName": "Orderbevestigingen", "totalItemCount": 12}]})


def settings_file(tmp_path: Path, **values) -> Path:
    """A made-up settings file as an operator keeps one: its own order of the keys, with relative folders."""
    data = {"language": "nl", "buyer_email": "buyer@example.com", "aid_email": "aid@example.com", "approver_email": "approver@example.com",
            "cases_root": "cases", "po_store_root": "po_store", "watched_folder": "inbox", "reader": "parser", "price_pct": "2.0",
            "supplier_lead_times": {"S01": 10}} | values
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(data, indent=4), encoding="utf-8")
    return path


def local(utc: str, form: str = "%d-%m-%Y %H:%M") -> str:
    """A time of Graph or of the state as the tab shows it: in the local time of the PC, in the form of "Postvak en AI", or another."""
    return datetime.fromisoformat(utc).astimezone().strftime(form)


# --- the settings and their file ---

def test_saving_writes_the_six_settings_and_keeps_every_other_key_in_its_place(tmp_path, monkeypatch):
    path = settings_file(tmp_path)
    before = json.loads(path.read_text(encoding="utf-8"))
    renames, rename = [], os.replace
    monkeypatch.setattr(os, "replace", lambda source, target: (renames.append((Path(source).name, Path(target).name)), rename(source, target))[1])
    saved = update_settings_file(path, SIX)
    after = json.loads(path.read_text(encoding="utf-8"))
    assert list(after) == list(before) + list(SIX) and {key: after[key] for key in before} == before
    assert {key: after[key] for key in SIX} == SIX and saved == load_settings(path)
    [(temporary, target)] = renames                           # one rename, from a temporary file with a name of its own beside the file
    assert target == "settings.json" and temporary.startswith(".settings.json.") and temporary.endswith(".tmp")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["settings.json"]
    assert path.read_text(encoding="utf-8").startswith('{\n    "language"') and path.read_text(encoding="utf-8").endswith("}")
    changed = update_settings_file(path, SIX | {"mailbox": "orders@example.com", "send_via": "file"})
    again = json.loads(path.read_text(encoding="utf-8"))
    assert list(again) == list(after) and (again["mailbox"], again["send_via"]) == ("orders@example.com", "file")
    assert (changed.mailbox, changed.cases_root) == ("orders@example.com", tmp_path / "cases")


def test_the_example_settings_hold_the_six_empty_and_saving_keeps_their_places(tmp_path):
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    assert {key: example[key] for key in SIX} == {key: None for key in SIX if key != "send_via"} | {"send_via": "auto"}
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(example | {"model": "made-up-model"}, indent=2), encoding="utf-8")
    update_settings_file(path, SIX)
    assert list(json.loads(path.read_text(encoding="utf-8"))) == list(example)


@pytest.mark.skipif(os.name == "nt", reason="Windows keeps a file's access in its ACL, which a rename does not widen")
def test_saving_keeps_a_settings_file_that_only_its_owner_can_read_so(tmp_path):
    path = settings_file(tmp_path)
    path.chmod(0o600)
    update_settings_file(path, SIX)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    compact = tmp_path / "compact.json"
    compact.write_text(json.dumps(json.loads(path.read_text(encoding="utf-8"))) + "\n", encoding="utf-8")
    update_settings_file(compact, SIX | {"send_via": "file"})
    assert len(compact.read_text(encoding="utf-8").splitlines()) == 1             # a file on one line stays on one line


@pytest.mark.parametrize("field, value", [("ms_client_id", "not-a-guid-xyz"), ("ms_tenant_id", "not a domain xyz"),
                                          ("mailbox", "no-address-xyz"), ("send_via", "pigeon-xyz")])
def test_a_value_that_is_not_valid_is_refused_by_its_field_and_the_file_is_left_as_it_was(tmp_path, field, value):
    path = settings_file(tmp_path)
    before = path.read_bytes()
    with pytest.raises(SettingsInvalid) as raised:
        update_settings_file(path, SIX | {field: value})
    assert field in str(raised.value) and value not in str(raised.value) and raised.value.fields == [field]
    assert path.read_bytes() == before and sorted(p.name for p in tmp_path.iterdir()) == ["settings.json"]


HAND_KEPT = ('{\r\n\t"language": "nl",\r\n\t"buyer_email": "buyer@example.com", "aid_email": "aid@example.com",\r\n'
             '\t"approver_email": "approver@example.com",\r\n\t"authorization_limit": 5000.00,\r\n'
             '\t"cases_root": "cases", "po_store_root": "po_store", "watched_folder": "inbox",\r\n\t"reader": "parser",\r\n'
             '\t"price_pct": "2.0",\r\n\t"review_suppliers": ["Caf\\u00e9 BV", "S02"],\r\n\t"smtp_port":587,\r\n'
             '\t"supplier_lead_times": {"S01": 10,   "S02": 12}\r\n}\r\n')


def test_a_save_replaces_the_text_of_the_changed_keys_only_and_every_other_key_keeps_its_bytes(tmp_path):
    """A file kept by hand: tabs, CRLF, several keys on a line, a number with trailing zeros, an escaped letter, no space after a
    colon. A save changes the value of its own keys where they stand and nothing else, byte for byte."""
    path = tmp_path / "settings.json"
    path.write_bytes(HAND_KEPT.encode("utf-8"))
    saved = update_settings_file(path, {"price_pct": "3.5", "aid_email": "aid@example.org"})
    expected = HAND_KEPT.replace('"price_pct": "2.0"', '"price_pct": "3.5"').replace('"aid@example.com"', '"aid@example.org"')
    assert path.read_bytes() == expected.encode("utf-8")
    assert (saved.price_pct, saved.aid_email, saved.authorization_limit) == (Decimal("3.5"), "aid@example.org", Decimal("5000"))
    update_settings_file(path, {"supplier_lead_times": {"S01": 10, "S02": 12, "S03": 3}, "buyer_name": "A. Buyer", "digest": "per_case"})
    again = path.read_bytes().decode("utf-8")
    assert again == expected.replace('{"S01": 10,   "S02": 12}', '{\r\n\t\t"S01": 10,\r\n\t\t"S02": 12,\r\n\t\t"S03": 3\r\n\t}').replace(
        '\r\n}\r\n', ',\r\n\t"buyer_name": "A. Buyer",\r\n\t"digest": "per_case"\r\n}\r\n')           # a new key at the end, the file's own indentation
    assert json.loads(again)["review_suppliers"] == ["Café BV", "S02"] and '"Caf\\u00e9 BV"' in again and '"smtp_port":587' in again


def test_a_save_keeps_a_byte_order_mark_and_a_file_on_one_line(tmp_path):
    path = settings_file(tmp_path)
    one_line = json.dumps(json.loads(path.read_text(encoding="utf-8")))
    path.write_bytes(b"\xef\xbb\xbf" + one_line.encode("utf-8"))
    update_settings_file(path, {"price_pct": "4", "digest_time": "08:00"})
    assert path.read_bytes() == b"\xef\xbb\xbf" + (one_line.replace('"price_pct": "2.0"', '"price_pct": "4"')[:-1]
                                                   + ', "digest_time": "08:00"}').encode("utf-8")
    assert load_settings(path).digest_time == "08:00"


def test_a_save_whose_values_the_file_already_holds_writes_nothing(tmp_path, monkeypatch):
    path = settings_file(tmp_path, **SIX)
    os.utime(path, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    before, renames = path.read_bytes(), []
    monkeypatch.setattr(os, "replace", lambda source, target: renames.append(target))
    saved = update_settings_file(path, SIX | {"price_pct": "2.0", "supplier_lead_times": {"S01": 10}})
    assert saved == load_settings(path) and renames == []
    assert path.read_bytes() == before and path.stat().st_mtime_ns == 1_700_000_000_000_000_000
    assert sorted(p.name for p in tmp_path.iterdir()) == ["settings.json"]
    with pytest.raises(SettingsInvalid):                       # the file itself is still validated
        path.write_text(json.dumps(json.loads(before) | {"send_via": "pigeon-xyz"}), encoding="utf-8")
        update_settings_file(path, {})


def test_the_values_of_a_save_can_be_built_from_the_file_as_it_is_read(tmp_path):
    path = settings_file(tmp_path)
    seen = []

    def one_more(settings: Settings) -> dict:
        seen.append(settings)
        return {"supplier_lead_times": settings.supplier_lead_times | {"S02": 12}}

    saved = update_settings_file(path, one_more)
    assert len(seen) == 1 and seen[0].supplier_lead_times == {"S01": 10} and seen[0].cases_root == tmp_path / "cases"
    assert saved.supplier_lead_times == {"S01": 10, "S02": 12} == json.loads(path.read_text(encoding="utf-8"))["supplier_lead_times"]
    path.write_text(json.dumps(json.loads(path.read_text(encoding="utf-8")) | {"smtp_port": "no-port-xyz"}, indent=4), encoding="utf-8")
    before, called = path.read_bytes(), []
    with pytest.raises(SettingsInvalid) as raised:             # a file that does not validate as it is: the values are not built
        update_settings_file(path, lambda settings: called.append(settings) or {"price_pct": "3"})
    assert raised.value.fields == ["smtp_port"] and "no-port-xyz" not in str(raised.value) and called == []
    assert path.read_bytes() == before


def test_two_saves_at_the_same_moment_both_land_and_the_file_stays_json(tmp_path):
    """Each save builds its values from the file as it is read inside the lock of update_settings_file, so neither is lost."""
    import threading
    path = settings_file(tmp_path)
    errors = []

    def add(name: str, gate: threading.Barrier) -> None:
        try:
            gate.wait()
            update_settings_file(path, lambda settings: {"supplier_lead_times": settings.supplier_lead_times | {name: 5}})
        except Exception as error:                              # a failed save fails the test below
            errors.append(error)

    for round_ in range(40):
        gate = threading.Barrier(4)
        threads = [threading.Thread(target=add, args=(f"R{round_}-{n}", gate)) for n in range(4)]
        [thread.start() for thread in threads]
        [thread.join() for thread in threads]
        held = json.loads(path.read_text(encoding="utf-8"))["supplier_lead_times"]
        assert errors == [] and {f"R{round_}-{n}" for n in range(4)} <= set(held), round_
    assert len(load_settings(path).supplier_lead_times) == 161 and sorted(p.name for p in tmp_path.iterdir()) == ["settings.json"]


def test_a_write_that_fails_leaves_the_file_as_it_was_and_no_temporary_file(tmp_path, monkeypatch):
    path = settings_file(tmp_path)
    before, names, rename = path.read_bytes(), [], os.replace

    def refused(source, target):
        names.append(Path(source).name)
        raise PermissionError("made-up: the file is open in another program")

    monkeypatch.setattr(os, "replace", refused)
    for _ in range(2):
        with pytest.raises(PermissionError):
            update_settings_file(path, {"price_pct": "3"})
    assert path.read_bytes() == before and sorted(p.name for p in tmp_path.iterdir()) == ["settings.json"]
    monkeypatch.setattr(os, "replace", lambda source, target: (names.append(Path(source).name), rename(source, target))[1])
    update_settings_file(path, {"price_pct": "3"})
    assert len(set(names)) == 3 and all(name.startswith(".settings.json.") and name.endswith(".tmp") for name in names)


def test_read_settings_names_the_fields_of_a_file_that_does_not_validate(tmp_path):
    path = settings_file(tmp_path)
    assert read_settings(path) == load_settings(path)
    path.write_text(json.dumps(json.loads(path.read_text(encoding="utf-8")) | {"price_pct": "secret-xyz", "smtp_port": "x"}), encoding="utf-8")
    with pytest.raises(SettingsInvalid) as raised:
        read_settings(path)
    assert raised.value.fields == ["price_pct", "smtp_port"] and "secret-xyz" not in str(raised.value)
    with pytest.raises(ValueError) as plain:                    # load_settings gives the same text as a plain ValueError
        load_settings(path)
    assert type(plain.value) is ValueError and str(plain.value) == str(raised.value)
    path.write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(SettingsInvalid) as raised:
        read_settings(path)
    assert raised.value.fields == ["the file"]
    path.write_text("{ no json", encoding="utf-8")
    with pytest.raises(ValueError):
        read_settings(path)
    with pytest.raises(OSError):
        read_settings(tmp_path / "missing.json")


def test_the_new_settings_are_checked_and_an_empty_one_is_none():
    def valid(**values) -> Settings:
        return Settings.model_validate(json.loads(SETTINGS.model_dump_json()) | values)
    assert valid(ms_tenant_id="contoso.onmicrosoft.com").ms_tenant_id == "contoso.onmicrosoft.com"     # a tenant by its domain
    assert valid(ms_tenant_id=TENANT_ID.upper()).ms_tenant_id == TENANT_ID.upper()
    blank = valid(ms_tenant_id="", ms_client_id=" ", mailbox="", mail_folder="", mail_folder_name="")
    assert (blank.ms_tenant_id, blank.ms_client_id, blank.mailbox, blank.mail_folder, blank.mail_folder_name) == (None,) * 5
    assert SETTINGS.send_via == "auto" and SETTINGS.mail_folder is None
    with pytest.raises(ValueError):
        valid(ms_client_id="contoso.onmicrosoft.com")                       # a client is a GUID only
    with pytest.raises(ValueError, match="send_via"):
        valid(send_via="microsoft")


# --- the tab ---

def tab(tmp_path, madeup_out, app: FakeApp | None = None, session: FakeSession | None = None, share: bool = False, **values):
    """The review page with its settings tab on a made-up settings file, a fake sign-in and a fake Graph: (the settings file, the
    page, the (tenant, client) pairs the page made an account for)."""
    path = settings_file(tmp_path, **values)
    d = deps(tmp_path, madeup_out).model_copy(update={"settings": load_settings(path)})
    store = SecretStore(tmp_path / "secrets")
    signing = MicrosoftAccount(TENANT_ID, CLIENT_ID, store, app=(app or FakeApp()).bind(store.token_cache()))
    made = []

    def account_for(tenant: str, client: str) -> MicrosoftAccount:
        made.append((tenant, client))
        return signing

    page = build_app(d, settings_file=path, share=share, account_factory=account_for, session=session or FakeSession())
    return path, page, made


def handler(page, name: str):
    [found] = [f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
    return found


def section(page, tab_id: str):
    """A section of the settings tab: the gr.Tab of that id in the tab's own gr.Tabs, settings-sections."""
    gr = import_gradio()
    [sections] = [block for block in page.blocks.values() if isinstance(block, gr.Tabs) and block.elem_id == "settings-sections"]
    [found] = [child for child in sections.children if child.id == tab_id]
    return found


def test_the_tab_opens_with_the_saved_settings_and_the_signed_in_account(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), **SIX)
    tenant, client, mailbox, folder, send_via, account, trigger, names, orders = handler(page, "settings_opened")("nl")
    assert (tenant, client, mailbox, send_via) == (TENANT_ID, CLIENT_ID, "", "auto")
    assert (orders["choices"], orders["value"]) == ([(STRINGS["nl"]["settings_order_folder_none"], "")], "")     # no folder for orders
    assert folder["choices"] == [("Orderbevestigingen", FOLDER)] and folder["value"] == FOLDER
    assert names == {"mailbox": "", "folders": {FOLDER: "Orderbevestigingen"}}            # the folders listed, and of which mailbox
    assert account == STRINGS["nl"]["settings_signed_in"].format(account=USERNAME) and made == [(TENANT_ID, CLIENT_ID)]
    assert trigger == STRINGS["nl"]["settings_trigger_pending"]


def test_opening_the_tab_reads_the_token_cache_only(tmp_path, madeup_out):
    """Opening the tab, or switching its language, asks Microsoft nothing: the account is read from the token cache, without
    msal's application (the conftest makes it raise ReachedMicrosoft) and without renewing a token."""
    path = settings_file(tmp_path, **SIX)
    d = deps(tmp_path, madeup_out).model_copy(update={"settings": load_settings(path)})
    store = SecretStore(tmp_path / "secrets")
    store.token_cache().add(sign_in_event(USERNAME))
    page = build_app(d, settings_file=path, account_factory=lambda tenant, client: MicrosoftAccount(tenant, client, store),
                     session=FakeSession())
    assert handler(page, "settings_opened")("nl")[5] == STRINGS["nl"]["settings_signed_in"].format(account=USERNAME)
    assert handler(page, "settings_relabel")("en", TENANT_ID, CLIENT_ID, "", "auto")[7] == \
        STRINGS["en"]["settings_signed_in"].format(account=USERNAME)


def test_a_sign_in_that_has_lapsed_shows_when_the_connection_is_tested_or_the_folders_are_loaded(tmp_path, madeup_out):
    app = FakeApp(accounts=[USERNAME], silent=None)
    path, page, made = tab(tmp_path, madeup_out, app=app, **SIX)
    assert handler(page, "settings_opened")("nl")[5] == STRINGS["nl"]["settings_signed_in"].format(account=USERNAME)
    assert not [call for call in app.calls if call[0] == "acquire_token_silent_with_error"]          # no token asked to open the tab
    lapsed = STRINGS["nl"]["settings_lapsed"].format(account=USERNAME)
    assert handler(page, "check_connection")(TENANT_ID, CLIENT_ID, "", FOLDER, "nl") == lapsed
    assert handler(page, "load_folders")(TENANT_ID, CLIENT_ID, "", "nl")[2] == lapsed
    path, page, made = tab(tmp_path / "none", madeup_out, app=FakeApp(), **SIX)
    assert handler(page, "check_connection")(TENANT_ID, CLIENT_ID, "", FOLDER, "nl") == STRINGS["nl"]["settings_not_signed_in"]


def test_a_microsoft_that_cannot_be_reached_is_named_by_the_class_of_the_error(tmp_path, madeup_out):
    class Unreachable(FakeSession):
        def get(self, url, headers=None, timeout=None, **kwargs):
            raise requests.ConnectionError(f"made-up failure for {url}")

    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), session=Unreachable(), **SIX)
    note = handler(page, "check_connection")(TENANT_ID, CLIENT_ID, "", FOLDER, "nl")
    assert note == STRINGS["nl"]["settings_graph_failed"].format(code="ConnectionError") and "made-up" not in note
    assert handler(page, "load_folders")(TENANT_ID, CLIENT_ID, "", "nl")[2] == note


def literal(path: Path) -> str:
    """A folder as the tab shows it, as it is: every ASCII mark escaped, so that Markdown shows it and makes nothing of it."""
    return re.sub(r"([!-/:-@\[-`{-~])", r"\\\1", str(path))


def test_a_store_the_pc_refuses_is_named_with_both_folders_and_what_to_do(tmp_path, madeup_out):
    """Finding 2 of the owner's test: a folder .git in the home folder made the PC refuse the store of the sign-in, and the tab said
    only that the store was refused. The tab now names the store's folder and the folder that holds .git, each as it is, and says
    what to do: before any press, on the line under the sign-in buttons (store_checked, when the page loads and when the part
    opens), and at each of those buttons; the other buttons that need the sign-in point to that line ("Aanmelden kan niet: onder
    stap 2, Aanmelden bij Microsoft, staat waarom."). The account line says "Niet aangemeld", so the sentence stands once, it
    follows the language switch, and nothing is made in the refused folder. A store made by another Windows user is named with
    its folder, before any press as well (the page's account of the saved IDs made, as the account line makes it when the page
    loads) and at a press, and any other failure to make the account keeps the fixed line of before, under every button."""
    (tmp_path / ".git").mkdir()                               # the owner's case: a folder .git above the store of the sign-in
    path = settings_file(tmp_path, **SIX)
    d = deps(tmp_path, madeup_out).model_copy(update={"settings": load_settings(path)})
    page = build_app(d, settings_file=path, session=FakeSession())          # the page's own accounts, on the store of the PC
    store = tmp_path / "default-secrets"                      # the store of the PC in the tests (the conftest)
    nl, en = STRINGS["nl"], STRINGS["en"]

    def git(strings: dict[str, str]) -> str:
        return strings["settings_store_refused_git"].format(store=literal(store.resolve()), work_tree=literal(tmp_path.resolve()))

    assert git(nl).startswith(f"Aanmelden kan niet: de beveiligde opslag van de aanmelding ({literal(store.resolve())}) ligt binnen een map "
                              f"met versiebeheer, want in {literal(tmp_path.resolve())} staat een map .git.")
    loaded = [handler(page, "settings_opened")("nl"), handler(page, "store_checked")("nl")]
    assert loaded[0][5] == nl["settings_not_signed_in"] and loaded[1] == git(nl)                # before any press
    assert json.dumps(loaded, default=str).count(json.dumps(git(nl))[1:-1]) == 1                  # the sentence once
    notes = [list(handler(page, "sign_in_browser")(TENANT_ID, CLIENT_ID, "", "nl"))[-1][3],
             list(handler(page, "sign_in_code")(TENANT_ID, CLIENT_ID, "", "nl"))[-1][3],
             handler(page, "sign_out")(TENANT_ID, CLIENT_ID, "nl")[3], handler(page, "load_folders")(TENANT_ID, CLIENT_ID, "", "nl")[2],
             handler(page, "check_connection")(TENANT_ID, CLIENT_ID, "", FOLDER, "nl"),
             list(handler(page, "sign_in_copilot")(TENANT_ID, CLIENT_ID, "", "nl"))[-1][1], handler(page, "test_copilot")(TENANT_ID, CLIENT_ID, "nl")]
    see = nl["settings_store_refused_see"]
    assert notes == [git(nl)] * 3 + [see] * 4                                 # the sign-in buttons' line holds it, the others point there
    assert (see, en["settings_store_refused_see"]) == ("Aanmelden kan niet: onder stap 2, Aanmelden bij Microsoft, staat waarom.",
                                                       "Signing in is not possible: step 2, Sign in with Microsoft, says why.")
    before = path.read_bytes()
    assert handler(page, "save_reader")("llm", "nl") == ("parser", see) and path.read_bytes() == before
    assert handler(page, "sections_relabelled")("en")[5] == git(en) and handler(page, "store_checked")("en") == git(en)
    assert not store.exists()                                 # nothing made in the refused folder
    # a store made by another Windows user, or in another kind of session: named at a press, with its folder
    (tmp_path / ".git").rmdir()
    store.mkdir()
    (store / "backend").write_text("made-up-kind\n", encoding="utf-8")
    kind = nl["settings_store_refused_kind"].format(store=literal(store.resolve()))
    assert kind.startswith(f"Aanmelden kan niet: de beveiligde opslag van de aanmelding ({literal(store.resolve())}) is gemaakt door een "
                           "andere Windows-gebruiker")
    assert handler(page, "sign_out")(TENANT_ID, CLIENT_ID, "nl")[3] == kind and handler(page, "check_connection")(TENANT_ID, CLIENT_ID, "", FOLDER, "nl") == see
    assert handler(page, "store_checked")("nl") == kind and handler(page, "sections_relabelled")("nl")[5] == kind      # before any press
    assert handler(page, "store_checked")("en") == en["settings_store_refused_kind"].format(store=literal(store.resolve()))
    assert sorted(made.name for made in store.iterdir()) == ["backend"]

    def broken(tenant, client):
        raise PermissionError("made-up: the folder cannot be opened")

    other = build_app(deps(tmp_path / "other", madeup_out).model_copy(update={"settings": load_settings(path)}), settings_file=path,
                      account_factory=broken, session=FakeSession())
    assert handler(other, "check_connection")(TENANT_ID, CLIENT_ID, "", FOLDER, "nl") == nl["settings_store_refused"]      # the line of before


def test_the_browser_sign_in_shows_the_account_and_lists_the_folders_and_never_the_token(tmp_path, madeup_out):
    session = FakeSession({("GET", f"{GRAPH}/me/mailFolders?$top=100"): FOLDERS})
    path, page, made = tab(tmp_path, madeup_out, session=session)
    waiting, shown = list(handler(page, "sign_in_browser")(TENANT_ID, CLIENT_ID, "", "nl"))
    assert waiting[3] == STRINGS["nl"]["settings_waiting"]               # said before the browser window opens
    assert STRINGS["nl"]["settings_waiting"].startswith("Er opent nu een venster van Microsoft")
    account, folders, names, note, orders = shown
    assert account == STRINGS["nl"]["settings_signed_in"].format(account=USERNAME)
    assert orders["choices"] == [(STRINGS["nl"]["settings_order_folder_none"], ""), *folders["choices"]] and orders["value"] == ""
    assert folders["choices"] == [("Postvak IN", "AAMkADInbox="), ("Orderbevestigingen", FOLDER)]
    assert names == {"mailbox": "", "folders": {"AAMkADInbox=": "Postvak IN", FOLDER: "Orderbevestigingen"}}
    assert ACCESS_TOKEN not in repr([waiting, shown]) and session.calls[0]["headers"]["Authorization"] == f"Bearer {ACCESS_TOKEN}"
    assert made == [(TENANT_ID, CLIENT_ID)]


def test_a_browser_sign_in_that_times_out_says_so_by_a_fixed_label(tmp_path, madeup_out):
    from msal.oauth2cli.oauth2 import BrowserInteractionTimeoutError

    class Unanswered(FakeApp):
        def acquire_token_interactive(self, scopes, **kwargs):
            raise BrowserInteractionTimeoutError("made-up: no answer within the time")

    path, page, made = tab(tmp_path, madeup_out, app=Unanswered())
    waiting, shown = list(handler(page, "sign_in_browser")(TENANT_ID, CLIENT_ID, "", "en"))
    assert shown[3] == STRINGS["en"]["settings_browser_timeout"] and "made-up" not in shown[3]


def test_a_sign_in_for_another_mailbox_asks_for_the_shared_scopes(tmp_path, madeup_out):
    app = FakeApp()
    session = FakeSession({("GET", f"{GRAPH}/users/orders@example.com/mailFolders?$top=100"): FOLDERS})
    path, page, made = tab(tmp_path, madeup_out, app=app, session=session)
    list(handler(page, "sign_in_browser")(TENANT_ID, CLIENT_ID, " orders@example.com ", "nl"))
    [(_, scopes, _)] = [call for call in app.calls if call[0] == "acquire_token_interactive"]
    assert set(SHARED_SCOPES) <= set(scopes)


def test_a_sign_in_needs_valid_ids_and_a_failed_one_shows_its_error_code_only(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(result={"error": "access_denied", "error_description": "made-up detail"}))
    sign_in = handler(page, "sign_in_browser")
    assert list(sign_in("not-a-guid", CLIENT_ID, "", "nl"))[-1][3] == STRINGS["nl"]["settings_ids_needed"] and made == []
    note = list(sign_in(TENANT_ID, CLIENT_ID, "", "en"))[-1][3]
    assert note == STRINGS["en"]["settings_sign_in_failed"].format(code="access_denied") and "made-up" not in note


def test_the_sign_in_with_a_code_shows_the_code_and_the_address_and_then_waits_for_the_account(tmp_path, madeup_out):
    app = FakeApp()
    session = FakeSession({("GET", f"{GRAPH}/users/orders@example.com/mailFolders?$top=100"): FOLDERS})
    path, page, made = tab(tmp_path, madeup_out, app=app, session=session)
    steps = handler(page, "sign_in_code")(TENANT_ID, CLIENT_ID, "orders@example.com", "nl")
    first = next(steps)                                       # the code is shown before the page waits for it to be entered
    assert first[3] == STRINGS["nl"]["settings_code"].format(address="https://microsoft.com/devicelogin", code="ABCD-1234")
    assert not [call for call in app.calls if call[0] == "acquire_token_by_device_flow"]
    last = next(steps)
    assert [call for call in app.calls if call[0] == "acquire_token_by_device_flow"]
    assert last[0] == STRINGS["nl"]["settings_signed_in"].format(account=USERNAME) and len(last[1]["choices"]) == 2
    assert ACCESS_TOKEN not in repr([first, last]) and next(steps, None) is None


def test_the_connection_test_shows_the_number_of_messages_and_the_newest_time_and_nothing_of_a_message(tmp_path, madeup_out):
    newest = FakeResponse(json_data={"value": [{"receivedDateTime": "2026-11-12T08:59:00Z", "subject": "Geheim onderwerp",
                                                "from": {"emailAddress": {"address": "s01@example.com"}}}]})
    session = FakeSession({("GET", f"{GRAPH}/me/mailFolders/{FOLDER}"): FakeResponse(json_data={"id": FOLDER, "totalItemCount": 12}),
                           ("GET", f"{GRAPH}/me/mailFolders/{FOLDER}/messages?$top=1&$orderby=receivedDateTime desc&$select=receivedDateTime"): newest})
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), session=session)
    note = handler(page, "check_connection")(TENANT_ID, CLIENT_ID, "", FOLDER, "nl")
    assert note == STRINGS["nl"]["settings_tested"].format(count=12, newest=local("2026-11-12T08:59:00+00:00"))
    assert "Geheim" not in note and "s01" not in note
    empty = FakeSession({("GET", f"{GRAPH}/me/mailFolders/{FOLDER}"): FakeResponse(json_data={"id": FOLDER, "totalItemCount": 0}),
                         ("GET", f"{GRAPH}/me/mailFolders/{FOLDER}/messages?$top=1&$orderby=receivedDateTime desc&$select=receivedDateTime"):
                             FakeResponse(json_data={"value": []})})
    path, page, made = tab(tmp_path / "empty", madeup_out, app=FakeApp(accounts=[USERNAME]), session=empty)
    assert handler(page, "check_connection")(TENANT_ID, CLIENT_ID, "", FOLDER, "nl") == STRINGS["nl"]["settings_tested_empty"]
    gone = FakeSession({("GET", f"{GRAPH}/me/mailFolders/{FOLDER}"): FakeResponse(404, json_data={"error": {"code": "ErrorItemNotFound", "message": "made-up"}})})
    path, page, made = tab(tmp_path / "gone", madeup_out, app=FakeApp(accounts=[USERNAME]), session=gone)
    assert handler(page, "check_connection")(TENANT_ID, CLIENT_ID, "", FOLDER, "en") == STRINGS["en"]["settings_graph_failed"].format(code="HTTP 404")


def test_saving_on_the_tab_writes_the_settings_and_says_that_the_check_takes_them_over(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]))
    save = handler(page, "save_settings")
    listed = {"mailbox": "", "folders": {FOLDER: "Orderbevestigingen"}}
    note, trigger = save(TENANT_ID, CLIENT_ID, "", FOLDER, "auto", listed, "nl")
    assert note == STRINGS["nl"]["settings_buyer_saved"] == "Opgeslagen. De assistent gebruikt dit vanaf de volgende ronde, binnen een minuut."
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert {key: saved[key] for key in SIX} == SIX and trigger == STRINGS["nl"]["settings_trigger_pending"]
    assert ACCESS_TOKEN not in path.read_text(encoding="utf-8") and STRINGS["en"]["settings_buyer_saved"] == "Saved. The aid uses this from its next pass, within a minute."
    assert "settings_saved" not in STRINGS["nl"] and "settings_saved" not in STRINGS["en"]      # one note for a save the runner takes over
    refused, _ = save(TENANT_ID, "not-a-guid-xyz", "", FOLDER, "auto", listed, "nl")
    assert refused == STRINGS["nl"]["settings_not_saved"].format(fields=STRINGS["nl"]["settings_client"]) and "not-a-guid-xyz" not in refused
    assert json.loads(path.read_text(encoding="utf-8")) == saved
    other, _ = save(TENANT_ID, CLIENT_ID, "orders@example.com", FOLDER, "auto", listed, "nl")      # the folder is of the own mailbox
    assert other == STRINGS["nl"]["settings_folders_first"] and json.loads(path.read_text(encoding="utf-8")) == saved


def test_a_save_that_turns_the_trigger_off_or_names_another_folder_forgets_the_connection(tmp_path, madeup_out):
    """So that connecting a folder again later starts from that moment, also while the runner is not running."""
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), **SIX)
    root = tmp_path / "cases"

    def connect():
        root.mkdir(exist_ok=True)
        state = {"mailbox": None, "folder": FOLDER, "connected_at": "2026-11-12T08:00:00Z", "delta_link": f"{GRAPH}/made-up",
                 "last_sync": "2026-11-12T09:15:00Z", "saved": 3}
        (root / "mailbox_state.json").write_text(json.dumps(state), encoding="utf-8")
        (root / "mailbox_known.json").write_text("[]", encoding="utf-8")

    def stored() -> list[str]:
        return sorted(p.name for p in root.iterdir() if p.name.startswith("mailbox_"))

    save = handler(page, "save_settings")
    listed = {"mailbox": "", "folders": {FOLDER: "Orderbevestigingen", "AAMkADInbox=": "Postvak IN"}}
    connect()
    assert save(TENANT_ID, CLIENT_ID, "", FOLDER, "auto", listed, "nl")[0] == STRINGS["nl"]["settings_buyer_saved"]
    assert stored() == ["mailbox_known.json", "mailbox_state.json"]                     # the same folder: the connection stays
    save(TENANT_ID, CLIENT_ID, "", None, "auto", listed, "nl")                         # no folder: the trigger is off
    assert stored() == []
    connect()
    save(TENANT_ID, CLIENT_ID, "", "AAMkADInbox=", "auto", listed, "nl")               # another folder
    assert stored() == []


def test_the_state_of_the_trigger_comes_from_the_state_file(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **SIX)
    (tmp_path / "cases").mkdir(exist_ok=True)
    state = {"mailbox": None, "folder": FOLDER, "connected_at": "2026-11-12T08:00:00Z", "delta_link": "made-up",
             "last_sync": "2026-11-12T09:15:00Z", "saved": 3, "known": []}
    (tmp_path / "cases" / "mailbox_state.json").write_text(json.dumps(state), encoding="utf-8")
    trigger = handler(page, "settings_opened")("nl")[6]
    assert trigger == STRINGS["nl"]["settings_trigger_on"].format(since=local("2026-11-12T08:00:00+00:00"),
                                                                  last=local("2026-11-12T09:15:00+00:00"), saved=3)
    assert "made-up" not in trigger
    unread = state | {"delta_link": None, "last_sync": None}                # connected, but the baseline is not taken yet
    (tmp_path / "cases" / "mailbox_state.json").write_text(json.dumps(unread), encoding="utf-8")
    assert handler(page, "settings_opened")("nl")[6] == STRINGS["nl"]["settings_trigger_unread"].format(since=local("2026-11-12T08:00:00+00:00"))
    off_path, off_page, _ = tab(tmp_path / "off", madeup_out)
    assert handler(off_page, "settings_opened")("en")[6] == STRINGS["en"]["settings_trigger_off"]


def test_sign_out_removes_the_account_and_empties_the_folders(tmp_path, madeup_out):
    app = FakeApp(accounts=[USERNAME])
    path, page, made = tab(tmp_path, madeup_out, app=app)
    account, folders, names, note, orders = handler(page, "sign_out")(TENANT_ID, CLIENT_ID, "nl")
    assert account == STRINGS["nl"]["settings_not_signed_in"] and folders["choices"] == [] and app.accounts == []
    assert (orders["choices"], orders["value"]) == ([(STRINGS["nl"]["settings_order_folder_none"], "")], "")
    assert names == {"mailbox": None, "folders": {}}


def test_after_a_sign_out_opening_the_tab_asks_microsoft_nothing(tmp_path, madeup_out):
    """Once msal's application is made, its get_accounts asks Microsoft about the authority when it finds no account, with the
    application's timeout: after "Afmelden" the tab still reads the account from the token cache only."""
    class NoDiscovery(FakeApp):
        signed_out = False

        def get_accounts(self, username=None):
            if self.signed_out:
                raise ReachedMicrosoft("msal's get_accounts after the sign-out would ask Microsoft about the authority")
            return super().get_accounts(username)

    app = NoDiscovery(accounts=[USERNAME])
    path, page, made = tab(tmp_path, madeup_out, app=app, **SIX)
    assert handler(page, "sign_out")(TENANT_ID, CLIENT_ID, "nl")[0] == STRINGS["nl"]["settings_not_signed_in"]
    app.signed_out = True
    assert handler(page, "settings_opened")("nl")[5] == STRINGS["nl"]["settings_not_signed_in"]
    assert handler(page, "settings_relabel")("en", TENANT_ID, CLIENT_ID, "", "auto")[7] == STRINGS["en"]["settings_not_signed_in"]


def test_on_a_public_link_the_tab_offers_nothing(tmp_path, madeup_out):
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, share=True, **SIX)
    [settings] = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == STRINGS["nl"]["settings_tab"]]
    assert [type(child).__name__ for child in settings.children] == ["Markdown"]
    assert settings.children[0].value == STRINGS["nl"]["settings_share"] == "Niet beschikbaar op een openbare link"
    names = {getattr(f.fn, "__name__", "") for f in page.fns.values()}
    assert not names & {"settings_opened", "sign_in_browser", "sign_in_code", "sign_out", "load_folders", "check_connection", "save_settings"}
    assert made == [] and TENANT_ID not in json.dumps(page.config, default=str)


def test_a_page_without_its_settings_file_offers_no_settings_either(tmp_path, madeup_out):
    gr = import_gradio()
    page = build_app(deps(tmp_path, madeup_out))
    [settings] = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == STRINGS["nl"]["settings_tab"]]
    assert [child.value for child in settings.children] == [STRINGS["nl"]["settings_no_file"]]


def test_the_review_command_gives_the_page_its_settings_file_and_its_share_and_stays_on_the_loopback(tmp_path, monkeypatch):
    import aid.review.__main__ as review
    from aid.review import look, looks
    monkeypatch.setenv("GRADIO_TEMP_DIR", "")                   # recorded, so that the folder the command names is undone after the test
    monkeypatch.delenv("GRADIO_TEMP_DIR")
    path = settings_file(tmp_path)
    built = []

    class Page:
        def launch(self, **options):
            built.append(options)

        def block_thread(self):
            built.append("waiting for the page")

    monkeypatch.setattr(review, "build_app", lambda d, **options: (built.append(options), Page())[1])
    assert review.main(["--settings", str(path)]) == 0
    assert review.main(["--settings", str(path), "--share"]) == 0               # made-up settings: the link is allowed
    guards = [options.pop("app_kwargs") for options in built if isinstance(options, dict) and "app_kwargs" in options]
    themes = [options.pop("theme") for options in built if isinstance(options, dict) and "theme" in options]
    # the page gets the environment too, where it looks up the password of the aid's mailbox for the mailer of a close (Task 44); it
    # is launched without holding the thread, so that the command can remove the page library's empty folder after the launch, and
    # the command then waits for the page itself (the review round of Task 44, ruling S28); it has the look of aid/review/look.py,
    # a theme without a stylesheet, the style rules and the load script, and no footer (the redesign's chunk 2); the style rules of
    # the looks of aid/review/looks.py after today's, and the head script that sets the chosen look (the settings redesign, Task 1)
    launched = {"server_name": "127.0.0.1", "ssr_mode": False, "prevent_thread_lock": True, "css": look.PAGE_CSS + looks.LOOK_CSS,
                "js": look.PAGE_JS, "head": looks.LOOK_HEAD, "footer_links": [], "run_history": False,
                "_frontend": False}                             # the library's own look at the page after the start is off: a busy PC needs more time
    assert built == [{"settings_file": path, "share": False, "environ": os.environ}, launched | {"share": False}, "waiting for the page",
                     {"settings_file": path, "share": True, "environ": os.environ}, launched | {"share": True}, "waiting for the page"]
    for guard in guards:                                      # each launch with the check of the Host header, and nothing else
        assert list(guard) == ["middleware"] and [middleware.cls for middleware in guard["middleware"]] == [review.OwnHost]
    assert len(guards) == 2
    gr = import_gradio()
    assert len(themes) == 2 and all(isinstance(theme, gr.themes.ThemeClass) and theme._stylesheets == [] for theme in themes)
    assert os.environ["GRADIO_TEMP_DIR"] == str(tmp_path / "cases" / "tmp")           # the page library's temporary files


# --- the look of the page (aid/review/look.py), which the review command gives to launch() ---

def contrast(one: str, two: str) -> float:
    """The contrast ratio of two colours written #RRGGBB, by the formula of WCAG 2.x."""
    def luminance(colour: str) -> float:
        red, green, blue = [channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4
                            for channel in (int(colour[at:at + 2], 16) / 255 for at in (1, 3, 5))]
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue
    lighter, darker = sorted((luminance(one), luminance(two)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def theme_variables(theme) -> tuple[dict[str, str], dict[str, str]]:
    """The variables of a theme's style as the browser gets them: those of :root, and those of :root.dark, which the page library
    uses while the browser is in dark mode."""
    css = theme._get_theme_css()

    def variables(selector: str) -> dict[str, str]:
        [body] = re.findall(rf"^{re.escape(selector)} \{{\n(.*?)\n\}}", css, re.S | re.M)
        return dict(re.findall(r"^\s*(--[\w-]+): (.*);$", body, re.M))
    return variables(":root"), variables(":root.dark, :root .dark")


def test_the_page_launches_with_a_local_look_that_names_no_outside_host(tmp_path, madeup_out):
    """The review command launches the page with the look of aid/review/look.py, with a public link or without: a theme built in
    code (a theme's name would make the page library ask the Hub for it) with no stylesheet and no font file, as it names the PC's
    own fonts; style rules and a load script that hold no address; and no footer, whose links lead off the PC. The page itself is
    built without any of them, which gr.Blocks would warn about, and no gr.HTML of the page holds an address in its head. The only
    address in the theme's style is the name of the SVG namespace inside the page library's own pictures of a tick and a dot,
    which a browser does not ask for."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out)
    for share in (False, True):
        options = launch_options(page, share)
        theme = options["theme"]
        assert isinstance(theme, gr.themes.ThemeClass) and theme._stylesheets == [] and theme._font_css == []
        assert theme.font == theme.font_mono == ("'Segoe UI', system-ui, -apple-system, 'Helvetica Neue', Arial, 'Noto Sans', "
                                                 "'Liberation Sans', sans-serif")
        css = theme._get_theme_css()
        assert "@import" not in css and "url(http" not in css and set(re.findall(r"https?://[^\s\"')]*", css)) <= {"http://www.w3.org/2000/svg"}
        assert "http" not in options["css"] and "http" not in options["js"] and options["footer_links"] == []
    heads = [block.head for block in page.blocks.values() if isinstance(block, gr.HTML) and block.head]
    assert heads and [head for head in heads if "http" in head] == []          # the style rules of the hand tab and of the export part
    assert (page.theme, page.css, page.js, page.head) == (None, None, None, None)
    assert [getattr(page, f"_deprecated_{name}") for name in ("theme", "css", "css_paths", "js", "head", "head_paths")] == [None] * 6


def test_the_palette_meets_its_contrast_ratios():
    """The colours of aid/review/look.py by the formula of WCAG 2.x, each pair as the page shows it: text at least 4.5:1 against its
    ground; the edge of a control, the focus ring on the ground and the mark of a state at least 3:1. The theme the page is launched
    with puts them in those places, and every colour of the page's style rules is one of them."""
    from aid.review import look
    assert round(contrast("#767676", "#FFFFFF"), 2) == 4.54                       # the formula itself, on a pair known from WCAG
    grounds = (look.SURFACE, look.GROUND, look.SURFACE_2, look.TINT)
    text = [(look.INK, ground) for ground in (*grounds, look.ACCENT_TINT)] + [(look.SURFACE, look.ACCENT), (look.SURFACE, look.ACCENT_HOVER)]
    text += [(look.MUTED, ground) for ground in (*grounds, look.LINE)]          # help, meta, heads, a filled button not to press yet
    text += [(look.CONTROL, ground) for ground in (look.SURFACE, look.TINT)]                     # placeholders, in a field or a notice
    text += [(look.ACCENT, ground) for ground in (*grounds, look.ACCENT_TINT)]                                    # links
    # the light top chrome: app title, inactive tabs, hovered tab, active tab pill, segmented language switch, and overflow button
    text += [(look.INK, look.BAND), (look.MUTED, look.BAND), (look.INK, look.INK_HOVER), (look.ACCENT, look.ACCENT_TINT), (look.INK, look.SURFACE)]
    text += [(tone.text, tone.tint) for tone in look.TONES.values()] + [(look.TONES["done"].text, look.GROUND), (look.TONES["done"].text, look.SURFACE)]
    text += [(look.INK, tone.tint) for tone in look.TONES.values()]                                     # a notice in a tone
    problem = look.TONES["problem"]
    text += [(problem.mark, look.SURFACE)]                                       # the words of a button that takes something away
    marks = [(edge, ground) for edge in (look.CONTROL, look.ACCENT) for ground in grounds]               # a control's edge, the focus ring
    marks += [(look.ACCENT, look.BAND), (look.CONTROL, look.BAND)]               # the focus ring on the top bar, the edge of its "..." press
    marks += [(tone.mark, tone.tint) for tone in look.TONES.values()] + [(problem.mark, look.SURFACE)]
    assert [pair for pair in text if contrast(*pair) < 4.5] == [] and [pair for pair in marks if contrast(*pair) < 3] == []
    placed = {"body_background_fill": look.GROUND, "background_fill_primary": look.SURFACE, "background_fill_secondary": look.SURFACE_2,
              "block_background_fill": look.SURFACE, "input_background_fill": look.SURFACE, "body_text_color": look.INK,
              "block_label_text_color": look.INK, "block_title_text_color": look.INK, "body_text_color_subdued": look.MUTED,
              "block_info_text_color": look.MUTED, "input_border_color": look.CONTROL, "input_placeholder_color": look.CONTROL,
              "checkbox_border_color": look.CONTROL, "button_secondary_border_color": look.CONTROL,
              "button_primary_background_fill": look.ACCENT, "button_primary_background_fill_hover": look.ACCENT_HOVER,
              "button_primary_text_color": look.SURFACE, "button_secondary_background_fill": look.SURFACE,
              "button_secondary_background_fill_hover": look.SURFACE_2, "button_secondary_text_color": look.INK,
              "color_accent": look.ACCENT, "link_text_color": look.ACCENT, "input_border_color_focus": look.ACCENT,
              "checkbox_label_border_color_selected": look.ACCENT, "checkbox_label_background_fill_selected": look.ACCENT_TINT,
              "checkbox_background_color_selected": look.INK, "block_border_color": look.LINE, "table_border_color": look.LINE,
              "button_cancel_text_color": problem.mark, "button_cancel_border_color": problem.mark, "error_text_color": problem.text,
              "error_background_fill": problem.tint}
    theme = look.page_theme(import_gradio())
    assert {name: getattr(theme, name) for name in placed} == placed
    tokens = {look.GROUND, look.SURFACE, look.SURFACE_2, look.TINT, look.INK, look.INK_HOVER, look.MUTED, look.CONTROL, look.LINE,
              look.LINE_STRONG, look.ACCENT, look.ACCENT_HOVER, look.ACCENT_TINT, look.BAND, *[colour for tone in look.TONES.values() for colour in tone]}
    assert set(re.findall(r"#[0-9A-Fa-f]{6}\b", look.PAGE_CSS)) <= tokens


def test_a_dropdown_has_the_edge_of_a_field():
    """Spec 3.1: the edge of a field is in the control colour (>= 4.5:1 on white), and the line colour is never the only edge of
    a control. The theme gives the fields to type in that edge (input_border_color), but the page library draws the box of a dropdown
    in border_color_primary, the line colour of the blocks; so the style rules give the box that holds a dropdown's inner row
    (.wrap-inner, which the page library's dropdown and multiselect alone have) the edge of a field, its hover and its focus."""
    from aid.review import look
    theme = look.page_theme(import_gradio())
    assert (theme.border_color_primary, theme.input_border_color, theme.input_border_color_focus) == (look.LINE, look.CONTROL, look.ACCENT)
    for rule in (".wrap:has(> .wrap-inner) { border-color: var(--input-border-color); }",
                 ".wrap:has(> .wrap-inner):hover { border-color: var(--input-border-color-hover); }",
                 ".wrap:has(> .wrap-inner):focus-within { border-color: var(--input-border-color-focus); }"):
        assert rule in look.PAGE_CSS, rule
    assert contrast(look.CONTROL, look.SURFACE) >= 3 > contrast(look.LINE, look.SURFACE)


def test_running_text_has_the_line_of_the_type_scale():
    """Spec 3.2: every sentence the buyer reads stands at 16/24. The page library sets a paragraph of a Markdown at its own line of
    1.625 (26 px at 16 px), over the line that a block's rules give its text, so the style rules give a paragraph the scale's 24 px;
    the meta lines of a decision row (13/18) and the note of a row (14/20) keep their own, by rules that weigh more."""
    from aid.review import look
    assert ".prose p { line-height: 24px; }" in look.PAGE_CSS
    assert f".block.decision-what .prose p:nth-of-type(n+3) {{ font-size: 13px; line-height: 18px; color: {look.MUTED}; }}" in look.PAGE_CSS
    assert ".block.row-note .prose, .block.row-note .prose * { font-size: 14px; line-height: 20px;" in look.PAGE_CSS


def test_a_table_head_breaks_a_word_only_where_it_cannot_fit():
    """The heads of the tables keep their words whole in a page at least 1280 CSS pixels wide, where the page library sizes a table's
    columns to hold them (checked in the browser at 1366 and 1280); in a narrower page, as at a zoom of 150 or 200 percent, a head
    word that cannot fit its column is broken rather than cut off, which the page library's head cell does with what overflows it,
    and a word is wrapped onto the next line before it is broken (overflow-wrap: break-word), never at any letter."""
    from aid.review import look
    whole = ".table-container .header-cell, .table-container .header-cell * { word-break: normal; overflow-wrap: normal; hyphens: none; }"
    narrow = ("@media (max-width: 1279.98px) {\n  .table-container .header-cell, .table-container .header-cell * { overflow-wrap: break-word; }\n}")
    assert whole in look.PAGE_CSS and narrow in look.PAGE_CSS and "anywhere" not in look.PAGE_CSS
    assert look.PAGE_CSS.index(whole) < look.PAGE_CSS.index(narrow)          # the narrow page's rule comes after, so that it wins there


def test_the_page_stays_light_in_dark_mode():
    """A PC in dark mode gets the same checked colours: every *_dark variable of the theme the page is launched with is its light
    twin, so that the theme's style holds the same values for :root.dark, which the page library sets by the browser's mode, as
    for :root."""
    theme = launch_options(None, False)["theme"]                  # the page itself is read for a public link only
    darks = [name for name in vars(theme) if name.endswith("_dark")]
    assert darks and [name for name in darks if getattr(theme, name) != getattr(theme, name[:-len("_dark")])] == []
    light, dark = theme_variables(theme)
    assert light and dark == light


def test_the_head_band_carries_the_name_the_language_switch_and_the_tabs_as_pills():
    """The unified light desktop top bar (BAND, white chrome with a hairline rule below) carries the tool's name in ink and the
    language switch as a segmented pill control on SURFACE_2, with the page's tabs integrated below it as calm pills (accent tint
    for the active tab). The chrome extends edge-to-edge by a border image without clip-path or overflow: hidden, so at 200 percent
    zoom (683 px) the overflow "..." menu still opens cleanly over the page. Every text and control on the top bar stands at least
    4.5:1 against it."""
    from aid.review import look
    css = look.PAGE_CSS
    band = f"border-image: linear-gradient({look.BAND}, {look.BAND}) fill 0 //"
    assert look.BAND == look.SURFACE
    for rule in (f"#page-head {{ align-items: center; padding: 10px 0 4px; {band} 100vmax 100vmax 16px; }}",
                 f".prose h1 {{ font-size: 20px; line-height: 28px; font-weight: 600; margin: 0; color: {look.INK}; letter-spacing: -0.025em; }}",
                 f".block.language-switch .wrap {{ flex-wrap: nowrap; gap: 2px; padding: 3px; background: {look.SURFACE_2}; border-radius: 999px; }}",
                 f".page-tabs > .tab-wrapper {{ height: auto; margin-top: -8px; padding: 4px 0 12px; border-bottom: 1px solid {look.LINE}; {band} 0 100vmax; }}",
                 ".page-tabs > .tab-wrapper > .tab-container { height: auto; gap: 4px; overflow: visible; }",
                 f'.page-tabs > .tab-wrapper > .tab-container [role="tab"] {{ height: 34px; padding: 0 14px; border-radius: 999px; '
                 f"font-size: 14px; color: {look.MUTED}; }}",
                 f'.page-tabs > .tab-wrapper > .tab-container [role="tab"]:hover:not([aria-selected="true"]) {{ background: {look.INK_HOVER}; '
                 f"color: {look.INK}; }}",
                 f'.page-tabs > .tab-wrapper > .tab-container [role="tab"][aria-selected="true"] {{ background: {look.ACCENT_TINT}; color: {look.ACCENT}; font-weight: 600; }}',
                 f".page-tabs > .tab-wrapper > .overflow-menu > button {{ min-width: 44px; min-height: 34px; color: {look.INK}; "
                 f"background: {look.SURFACE}; border-color: {look.CONTROL}; border-radius: 999px; }}"):
        assert rule in css, rule
    rules = [rule for rule in css.splitlines() if "{" in rule]
    assert [rule for rule in rules if "clip-path" in rule or "overflow: hidden" in rule] == []
    assert [rule for rule in css.splitlines() if "page-tabs" in rule and ":focus-visible" in rule and f"outline-color: {look.ACCENT}" in rule]
    on_band = [look.INK, look.MUTED, look.ACCENT]
    assert [colour for colour in on_band if contrast(colour, look.BAND) < 4.5] == []
    assert contrast(look.INK, look.INK_HOVER) >= 4.5 and contrast(look.ACCENT, look.ACCENT_TINT) >= 4.5


def test_the_parts_of_each_tab_lie_on_white_cards_on_a_grey_ground():
    """The page's daylight canvas is GROUND (#F5F5F7), and the workspace sections lie on crisp white cards with a hairline edge,
    12 px corners and a subtle layered shadow: the unified status bar (including its action button), the decisions and evidence of
    a case, the list of In Exact invoeren, the parts of Prijslijst and Bestanden and each section of Instellingen. Notices and
    table headers use TINT; the one filled button of a view uses ACCENT; and the five Prijslijst column fields stay clear of the
    dropdown arrow."""
    from aid.review import look
    css = look.PAGE_CSS
    cards = ("#review-strip-row", "#review-case", "#review-evidence", ".form:has(> #hand-rows)", "#pricelist-body",
             ".column:has(> #files-title)", "#settings-sections > .tabitem")
    assert (f"{', '.join(cards)} {{ background: {look.SURFACE}; border: 1px solid {look.LINE}; border-radius: 12px; "
            f"box-shadow: {look.CARD_SHADOW}; }}") in css
    assert look.GROUND != look.SURFACE and contrast(look.INK, look.GROUND) >= 4.5 and contrast(look.CONTROL, look.GROUND) >= 3
    assert ".block.notice, #pricelist-notice { background: " + look.TINT in css and look.TINT not in (look.GROUND, look.SURFACE)
    assert f".table-container .header-cell {{ font-weight: 600; color: {look.MUTED}; background-color: {look.TINT} !important; }}" in css
    assert f"#review-all-table th {{ font-weight: 600; color: {look.MUTED}; border-bottom-color: {look.LINE_STRONG}; background: {look.TINT}; }}" in css
    assert [rule for rule in css.splitlines() if "!important" in rule and "{" in rule and "header-cell" not in rule and "transition: none" not in rule] == []
    assert f"button.primary:disabled {{ background: {look.LINE}; border-color: {look.LINE}; color: {look.MUTED}; opacity: 1; }}" in css
    columns = ", ".join(f"#pricelist-column-{column} input" for column in ("item_code", "price", "basis", "valid_from", "valid_to"))
    assert f"{columns} {{ padding-right: 28px; text-overflow: ellipsis; }}" in css
    theme = look.page_theme(import_gradio())
    assert (theme.body_background_fill, theme.button_primary_background_fill, theme.button_primary_background_fill_hover) == (
        look.GROUND, look.ACCENT, look.ACCENT_HOVER)
    assert (theme.block_radius, theme.table_radius, theme.input_radius, theme.button_large_radius) == ("12px", "12px", "8px", "8px")
    assert "anywhere" not in css and "prefers-color-scheme" not in css          # no word broken at any letter; light in dark mode too


def test_the_head_names_the_tool_and_keeps_the_label_of_the_language_switch_for_screen_readers(tmp_path, madeup_out):
    """The head of the page, above its tabs (the Row page-head): the tool's name, "Inkoopassistent" in both languages, the page's
    one h1 and the title of the browser's tab; and the language switch, which the style rules of aid/review/look.py show on the
    right as the pair "Nederlands" and "English" by its class language-switch, its scale 0 keeping the box that the page library
    puts around it from growing over the head. The switch keeps its label "Taal", which a screen reader reads and by which the
    tests name it, but the page does not show it. Neither the name nor the switch has an elem_id, since the language switch
    relabels both and the wiring tests would name a component by its elem_id in place of its label."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out)
    nl, en = STRINGS["nl"], STRINGS["en"]

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]
    [head] = [block for block in page.blocks.values() if isinstance(block, gr.Row) and block.elem_id == "page-head"]
    [tabs] = [block for block in page.blocks.values() if isinstance(block, gr.Tabs) and block.elem_classes == ["page-tabs"]]
    assert head.parent is tabs.parent is page and page.children.index(head) < page.children.index(tabs)
    [title, switch] = [block for block in inside(head) if isinstance(block, (gr.Markdown, gr.Radio))]
    assert (title.value, title.elem_id, title.elem_classes) == ("# Inkoopassistent", None, ["page-title"])
    assert (switch.label, switch.show_label, switch.scale, switch.elem_id, switch.elem_classes) == ("Taal", False, 0, None, ["language-switch"])
    assert (switch.choices, switch.value) == ([("Nederlands", "nl"), ("English", "en")], "nl")
    assert nl["title"] == en["title"] == page.title == "Inkoopassistent"
    assert [block for block in page.blocks.values() if isinstance(block, gr.Markdown) and str(block.value).startswith("# ")] == [title]
    for language in ("nl", "en"):                     # the language switch names the tool the same, and the switch in the language
        assert handler(page, "relabel")(language, None, None)[:2] == (
            "# Inkoopassistent", {"__type__": "update", "label": STRINGS[language]["language"]})


def test_a_number_or_a_time_of_the_rules_stands_in_a_short_field(tmp_path, madeup_out):
    """The fields of "Uw regels" that hold a percentage, an amount, a number of days or of cases, or the time of the digest have the
    class short-field, which the style rules of aid/review/look.py keep at most 16 rem wide; the name, the two addresses and the own
    addresses of the test mode keep the width of the section."""
    from aid.review import look
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out)
    nl = STRINGS["nl"]

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]
    fields = [block for block in inside(section(page, "regels")) if isinstance(block, gr.Textbox)]
    short = ("price_pct", "price_abs", "lead_time_tolerance_days", "first_cases_review", "ask_wait_working_days", "digest_time")
    assert [block.label for block in fields if "short-field" in (block.elem_classes or [])] == [nl[f"settings_field:{field}"] for field in short]
    assert len(fields) == 10 and ".block.short-field textarea, .block.short-field input { max-width: 16rem; }" in look.PAGE_CSS


def test_each_tab_has_its_headings_in_order(tmp_path, madeup_out):
    """B2.4 of the redesign: in each section of "Instellingen" the headings the page shows follow its one h1, the tool's name in the
    head of the page, without skipping a level. The four groups of "Uw regels", the state of the mailbox and the five steps of
    "Postvak en AI" are h2, and "Microsoft 365 Copilot" inside step 5 is an h3, as are the blocks of Azure OpenAI and Foundry after it
    (26 November). "Leveranciers" shows no heading, as the section's
    label names it and its own "### Leveranciers" stays hidden, and "Stand van de assistent" has none. "Koppeling met Exact", the
    part for the installation, keeps its h3 headings for now. The other four tabs, "Beoordelen" with a case chosen among them, have
    a test of their own in test_hand_tab.py."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out)
    nl = STRINGS["nl"]
    [sections] = [block for block in page.blocks.values() if isinstance(block, gr.Tabs) and block.elem_id == "settings-sections"]
    assert [child.id for child in sections.children] == ["regels", "leveranciers", "koppelingen", "exact", "extras", "assistent"]
    shown = {child.id: shown_headings(child) for child in sections.children}
    # round 2, Task 4 (Instellingen compact): the rules stand under three headings; the four of today stay as hidden carriers
    assert shown["regels"] == [f"## {nl[f'compact_group:{group}']}" for group in ("handle", "messages", "digest")]
    assert shown["leveranciers"] == []
    # the set-up work of 22 December 2026: the self-test and "Hulp nodig?" in "Stand van de assistent", and the rows of "Extra functies" under
    # six headings (those of the settings that the class has)
    assert shown.pop("assistent") == [f"### {nl['selftest_title']}", f"### {nl['support_title']}"]
    assert shown.pop("extras") == [f"### {nl['advised_title']}"] + [f"### {nl[f'extra_group:{group}']}" for group in ("read", "compare", "decide", "messages", "exact", "warn")
                                   if group in {extra.group for extra in extras.present()}]
    # the settings redesign (Task 5): the five steps are folds whose labels carry their titles, and the first status row tells the
    # state of the mailbox; their headings of today stay as hidden carriers, under the one heading "Inrichting"
    assert shown["koppelingen"] == [f"## {nl['mailbox_setup']}",
                                    f"### {nl['settings_ai']}", f"### {nl['settings_reader:azure_openai']}", f"### {nl['settings_reader:foundry']}"]
    exact = shown.pop("exact")
    assert exact and all(heading.startswith("### ") for heading in exact)          # the part for the installation, to align later
    assert {name: skipped_headings(headings) for name, headings in shown.items()} == dict.fromkeys(shown, [])


def test_the_extension_code_is_shown_on_the_local_page_only(tmp_path, madeup_out):
    """The code the browser extension sends (capture_token) is one line inside the section "Postvak en AI" that cannot be edited,
    with a button to copy it, filled from the settings file when the page loads: on the page of this PC only, not on a public link
    and not on a page without its settings file."""
    gr = import_gradio()
    nl, en = STRINGS["nl"], STRINGS["en"]
    assert (nl["settings_extension_code"], en["settings_extension_code"]) == ("Code voor de uitbreiding in de browser", "Code for the browser extension")
    assert nl["settings_extension_code_help"] == "Plak deze code in de opties van de uitbreiding Inkoopassistent in Edge of Chrome."
    assert en["settings_extension_code_help"] == "Paste this code into the options of the Inkoopassistent extension in Edge or Chrome."
    token = "made-up-code-of-the-extension-0123456789"
    path, page, made = tab(tmp_path, madeup_out, capture_token=token)
    connections = section(page, "koppelingen")

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]
    [code] = [block for block in page.blocks.values() if getattr(block, "label", None) == nl["settings_extension_code"]]
    assert code in inside(connections) and isinstance(code, gr.Textbox) and code.interactive is False and code.buttons == ["copy"]
    assert code.info == nl["settings_extension_code_help"] and code.max_lines == 1
    [fill] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "extension_code_opened"]
    assert fill.outputs == [code] and fill.fn() == token
    assert token not in json.dumps(page.config, default=str)                     # read when the page loads, not built into it
    assert handler(page, "extension_code_relabel")("en") == {"__type__": "update", "label": en["settings_extension_code"],
                                                            "info": en["settings_extension_code_help"]}
    path.write_text(path.read_text(encoding="utf-8").replace(token, "made-up-code-after-a-change-of-the-file"), encoding="utf-8")
    assert fill.fn() == "made-up-code-after-a-change-of-the-file"                  # the file as it is when the page loads
    # nothing of it on a public link, and nothing on a page without its settings file
    shared = tab(tmp_path / "shared", madeup_out, share=True, capture_token=token)[1]
    without = build_app(deps(tmp_path / "without", madeup_out).model_copy(update={"settings": load_settings(path)}))
    for other in (shared, without):
        assert nl["settings_extension_code"] not in {getattr(block, "label", None) for block in other.blocks.values()}
        assert not {"extension_code_opened", "extension_code_relabel"} & {getattr(f.fn, "__name__", "") for f in other.fns.values()}
        assert token not in json.dumps(other.config, default=str) and "made-up-code-after" not in json.dumps(other.config, default=str)


def test_switching_the_language_relabels_the_tab_and_clears_its_note(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), **SIX)
    shown = handler(page, "settings_relabel")("en", TENANT_ID, CLIENT_ID, "", "auto")
    assert shown[0] == STRINGS["en"]["settings_intro"] and shown[1]["label"] == "Directory (tenant) ID" and shown[-1] == ""


def test_each_group_of_buttons_of_the_connections_answers_right_under_it(tmp_path, madeup_out):
    """Finding 1 of the owner's test: the answer of a sign-in stood at the end of the part, 618 px under its buttons. The part
    "Postvak en AI" now reads as the state first and then five numbered steps, and each group of buttons answers on a line of its
    own, the next block after the group: the three sign-in buttons on settings-sign-note (the waiting line, the code and the
    address, a refusal, "Afgemeld." and the folders listed), "Mappen ophalen" and "Verbinding testen" on settings-folder-note,
    "Postvak opslaan", the one filled button of the part, on the note right after it, the choice of the reader on
    settings-reader-note right after its radio, and the two Copilot buttons on the line under them. Selecting the part's section
    reads the account and the state of the mailbox again, and the language switch relabels the steps and empties the new answer
    lines."""
    gr = import_gradio()
    session = FakeSession({("GET", f"{GRAPH}/me/mailFolders?$top=100"): FOLDERS})
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), session=session, **SIX)
    nl, en = STRINGS["nl"], STRINGS["en"]
    connections = section(page, "koppelingen")

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]

    def bound(fn_name: str):
        [found] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == fn_name]
        return found

    opened = bound("settings_opened")
    roles = {id(opened.outputs[5]): "account", id(opened.outputs[6]): "trigger", id(bound("save_settings").outputs[0]): "save note",
             id(bound("test_copilot").outputs[0]): "copilot note"}           # the lines of before, which have no id of their own

    def name(block) -> str:
        """A block as the buyer sees it: a line by its role or its id, a heading or a text by itself, a button by its text."""
        if id(block) in roles:
            return roles[id(block)]
        if isinstance(block, gr.Button):
            return f"button {block.value}"
        if isinstance(block, gr.Markdown):
            return block.elem_id or block.value
        return getattr(block, "label", None) or type(block).__name__

    def triggers(f) -> list:
        return sorted((name(page.blocks[block]) if block != page._id else "page", event) for block, event in f.targets)

    def after(block):
        """The next block after this one, in the same row or part; a field the page library holds in a form of its own is taken with
        that form."""
        while type(block.parent).__name__ == "Form":
            block = block.parent
        siblings = block.parent.children
        return siblings[siblings.index(block) + 1]

    steps = [f"## {nl[f'mail_step:{step}']}" for step in ("ids", "sign_in", "mailbox", "send", "read")]
    assert steps == ["## 1. Gegevens van de app-registratie", "## 2. Aanmelden bij Microsoft", "## 3. Map van het postvak", "## 4. Verzenden",
                     "## 5. Documenten lezen"]
    order = [name(block) for block in inside(connections) if isinstance(block, (gr.Markdown, gr.Textbox, gr.Dropdown, gr.Radio, gr.Button))]
    # the settings redesign (Task 5): the introduction, the status rows (HTML, not listed), today's line of the state as a hidden
    # carrier, the heading "Inrichting", then the steps as folds (their headings hidden carriers), the signed-in account in step 2
    # above its buttons, "Postvak opslaan" with its answer in a save bar under step 4
    assert order == [nl["settings_intro"], f"## {nl['settings_trigger']}", "trigger", "mailbox-setup",
                     steps[0], nl["settings_tenant"], nl["settings_client"],
                     steps[1], "account", nl["settings_browser_note"], f"button {nl['settings_sign_in']}", f"button {nl['settings_sign_in_code']}",
                     f"button {nl['settings_sign_out']}", "settings-sign-note",
                     steps[2], nl["settings_mailbox"], nl["settings_folder"], f"button {nl['settings_folders']}", nl["settings_order_folder"],
                     f"button {nl['settings_test']}", "settings-folder-note",
                     steps[3], nl["settings_send_via"], f"button {nl['settings_save']}", "save note",
                     steps[4], "settings-reader-state", nl["settings_ai_reader"], "settings-reader-note", f"### {nl['settings_ai']}",
                     nl["settings_ai_needs"],
                     f"button {nl['settings_ai_sign_in']}", f"button {nl['settings_ai_test']}", "copilot note",
                     *[block for value, fields in (("azure_openai", ("azure_openai_endpoint", "azure_openai_deployment")),
                                                   ("foundry", ("foundry_resource", "foundry_base_url", "foundry_deployment")))
                       for block in (f"### {nl[f'settings_reader:{value}']}", nl["settings_ai_service_help"],
                                     *[nl[f"settings_ai_field:{field}"] for field in fields], nl["settings_ai_field:key"],
                                     f"settings-{value}-key-line", f"button {nl[f'settings_ai_save:{value}']}",
                                     f"button {nl['settings_ai_key_remove']}", f"settings-{value}-note")],
                     nl["settings_extension_code"]]
    assert (nl["settings_trigger"], nl["settings_save"], nl["settings_ai"]) == ("Stand van het postvak", "Postvak opslaan", "Microsoft 365 Copilot")
    filled = [block.value for block in inside(connections) if isinstance(block, gr.Button) and block.variant == "primary"]
    assert filled == [nl["settings_save"]]                                           # the one filled button of the part
    # each group of buttons and the line right under it
    lines = {block.elem_id: block for block in inside(connections) if isinstance(block, gr.Markdown) and block.elem_id}
    [sign_in_row, copilot_row, azure_row, foundry_row] = [block for block in inside(connections) if isinstance(block, gr.Row) and all(
        isinstance(child, gr.Button) for child in block.children)]
    for row, value in ((azure_row, "azure_openai"), (foundry_row, "foundry")):     # a block's two buttons answer on its own line
        assert [name(child) for child in row.children] == [f"button {nl[f'settings_ai_save:{value}']}", f"button {nl['settings_ai_key_remove']}"]
        assert after(row) is lines[f"settings-{value}-note"]
        assert [name(output) for output in bound(f"save_{value}").outputs] == [nl["settings_ai_field:key"], f"settings-{value}-key-line",
                                                                               f"settings-{value}-note"]
        assert [name(output) for output in bound(f"remove_{value}_key").outputs] == [f"settings-{value}-key-line", f"settings-{value}-note",
                                                                                     nl["settings_ai_reader"], "settings-reader-state",
                                                                                     "settings-reader-note"]
    assert [name(child) for child in sign_in_row.children] == [f"button {nl[key]}" for key in ("settings_sign_in", "settings_sign_in_code",
                                                                                                "settings_sign_out")]
    assert after(sign_in_row) is lines["settings-sign-note"] and name(after(copilot_row)) == "copilot note"
    for fn_name in ("sign_in_browser", "sign_in_code", "sign_out"):
        assert [name(output) for output in bound(fn_name).outputs] == ["account", nl["settings_folder"], "State", "settings-sign-note",
                                                                       nl["settings_order_folder"]], fn_name
    [test_button, save_button] = [block for block in inside(connections) if name(block) in (f"button {nl['settings_test']}", f"button {nl['settings_save']}")]
    assert after(test_button) is lines["settings-folder-note"] and name(after(save_button)) == "save note"
    assert [name(output) for output in bound("load_folders").outputs] == [nl["settings_folder"], "State", "settings-folder-note",
                                                                          nl["settings_order_folder"]]
    assert [name(output) for output in bound("check_connection").outputs] == ["settings-folder-note"]
    assert [name(output) for output in bound("save_settings").outputs] == ["save note", "trigger"]
    # the folder for purchase orders goes to the test and the save as their last input, to the language switch after the folders
    # listed, and the page's load fills it last; a click that lost it would save the folder for orders empty
    assert [name(block) for block in bound("save_settings").inputs][-1:] == [nl["settings_order_folder"]]
    assert [name(block) for block in bound("check_connection").inputs][-1:] == [nl["settings_order_folder"]]
    assert [name(block) for block in bound("settings_relabel").inputs][-2:] == ["State", nl["settings_order_folder"]]
    assert name(bound("settings_opened").outputs[-1]) == nl["settings_order_folder"]
    [reader] = [block for block in inside(connections) if isinstance(block, gr.Radio) and block.label == nl["settings_ai_reader"]]
    assert after(reader) is lines["settings-reader-note"]
    # the review's page-9: the full address of Foundry, whose label and example are long, stands on a row of its own, so that at
    # 1366 by 768 neither breaks inside a word; the fields of Azure OpenAI share one row
    boxes = {block.elem_id: block for block in inside(connections) if isinstance(block, gr.Textbox) and block.elem_id}

    def row_of(field: str):
        """The row that holds the field's box (the page library puts the boxes of a row in a form of its own inside it)."""
        block = boxes[f"settings-{field}"].parent
        while not isinstance(block, gr.Row):
            block = block.parent
        return block

    def in_row(field: str) -> list[str]:
        return [block.elem_id for block in inside(row_of(field)) if isinstance(block, gr.Textbox)]
    assert in_row("foundry_base_url") == ["settings-foundry_base_url"]
    assert in_row("azure_openai_endpoint") == ["settings-azure_openai_endpoint", "settings-azure_openai_deployment"]
    assert row_of("foundry_resource") is not row_of("foundry_base_url") and row_of("foundry_base_url") is not row_of("foundry_deployment")
    assert [name(output) for output in bound("save_reader").outputs] == [nl["settings_ai_reader"], "settings-reader-note"]
    answers = [lines["settings-sign-note"], lines["settings-folder-note"], lines["settings-reader-note"], after(save_button), after(copilot_row),
               lines["settings-azure_openai-note"], lines["settings-foundry-note"]]
    assert [line.elem_classes for line in answers] == [["answer"]] * 7 and [line.value for line in answers] == [""] * 7
    waiting, signed = list(handler(page, "sign_in_browser")(TENANT_ID, CLIENT_ID, "", "nl"))
    assert (waiting[3], signed[3]) == (nl["settings_waiting"], nl["settings_folders_loaded"].format(count=2))
    # selecting the part's section reads the account and the state of the mailbox again, and the line under the sign-in buttons
    selected, checked = bound("connections_selected"), bound("store_checked")
    assert triggers(selected) == [(nl["settings_connections"], "select")] and triggers(checked) == [(nl["settings_connections"], "select"),
                                                                                                    ("page", "load")]
    assert [name(block) for block in selected.inputs] == [nl["language"], nl["settings_tenant"], nl["settings_client"]]
    assert [name(block) for block in selected.outputs] == ["account", "trigger"] and [name(block) for block in checked.outputs] == ["settings-sign-note"]
    assert (selected.show_progress, checked.show_progress) == ("hidden", "hidden")
    assert selected.fn("nl", TENANT_ID, CLIENT_ID) == (nl["settings_signed_in"].format(account=USERNAME), nl["settings_trigger_pending"])
    (tmp_path / "cases").mkdir(exist_ok=True)                  # the runner connected the folder after the page loaded
    state = {"mailbox": None, "folder": FOLDER, "connected_at": "2026-11-12T08:00:00Z", "delta_link": "made-up", "last_sync": "2026-11-12T09:15:00Z",
             "saved": 3}
    (tmp_path / "cases" / "mailbox_state.json").write_text(json.dumps(state), encoding="utf-8")
    assert selected.fn("en", TENANT_ID, CLIENT_ID) == (en["settings_signed_in"].format(account=USERNAME), en["settings_trigger_on"].format(
        since=local("2026-11-12T08:00:00+00:00"), last=local("2026-11-12T09:15:00+00:00"), saved=3))
    assert checked.fn("nl") == {"__type__": "update"}          # a store the PC takes: the line keeps the answer it holds
    # the language switch: the five steps in the other language, the new answer lines emptied (its other outputs are the sections
    # it relabels, which test_the_settings_tab_has_five_sections holds)
    relabelled = bound("sections_relabelled")
    assert triggers(relabelled) == [(nl["language"], "change")] and relabelled.show_progress == "hidden"
    assert [name(block) for block in relabelled.outputs[:8]] == [*steps, "settings-sign-note", "settings-folder-note", "settings-reader-note"]
    assert relabelled.fn("en")[:8] == ("## 1. The app registration", "## 2. Sign in with Microsoft", "## 3. The mailbox folder",
                                       "## 4. Sending", "## 5. Reading documents", "", "", "")
    assert [f"## {en[f'mail_step:{step}']}" for step in ("ids", "sign_in", "mailbox", "send", "read")] == list(relabelled.fn("en")[:5])


def test_a_public_link_is_refused_while_the_settings_name_a_tenant_or_a_folder():
    for name, value in (("ms_tenant_id", TENANT_ID), ("mail_folder", FOLDER)):
        settings = SETTINGS.model_copy(update={"authorization_limit": None, name: value})
        assert company_values(settings) == [f"{name} is set"] and value not in refuse_share(settings)
    assert company_values(SETTINGS.model_copy(update={"authorization_limit": None})) == []


def test_the_two_languages_have_the_same_strings_for_the_tab():
    assert {key for key in STRINGS["nl"] if key.startswith("settings")} == {key for key in STRINGS["en"] if key.startswith("settings")}
    assert STRINGS["nl"]["settings_tab"] == "Instellingen" and STRINGS["en"]["settings_tab"] == "Settings"
    assert STRINGS["nl"]["settings_sign_in"] == "Aanmelden bij Microsoft" and STRINGS["nl"]["settings_sign_in_code"] == "Aanmelden met een code"
    assert STRINGS["nl"]["settings_test"] == "Verbinding testen" and STRINGS["nl"]["settings_save"] == "Postvak opslaan"
    assert STRINGS["nl"]["settings_sign_out"] == "Afmelden"
    assert (STRINGS["nl"]["settings_tenant"], STRINGS["nl"]["settings_client"]) == ("Map-id (tenant)", "Toepassings-id (client)")
    assert STRINGS["nl"]["settings_ids_needed"] == "Vul eerst een geldige map-id (tenant) en toepassings-id (client) in."


# --- the five sections of the tab, and the state of the assistant (findings 7 and 8 of the owner's test) ---

# Each section of the tab by its id, in the order of the page, with the key of its label.
SECTIONS = {"regels": "settings_section:rules", "leveranciers": "settings_section:suppliers", "koppelingen": "settings_connections",
            "exact": "exact_title", "extras": "settings_section:extras", "assistent": "settings_section:assistant"}
# Each save of the tab by its handler, with the key of its button's text.
SAVES = {"save_buyer": "settings_buyer_save", "save_supplier": "settings_supplier_save", "save_settings": "settings_save",
         "exact_saved": "exact_save", "exact_numbers_saved": "exact_po_number_save", "export_saved": "exact_export_save",
         "articles_saved": "exact_articles_save", "save_azure_openai": "settings_ai_save:azure_openai",
         "save_foundry": "settings_ai_save:foundry"}


def test_the_settings_tab_has_six_sections(tmp_path, madeup_out):
    """Finding 7 of the owner's test: the tab was one long page, the buyer's rules and the suppliers on top and two folds under
    them. Under the line of a settings file that cannot be read, which stays its first block, the tab now holds five sections in a
    gr.Tabs of its own, settings-sections, the buyer's things first and the installer's after: "Uw regels" (chosen when the page
    opens), "Leveranciers", "Postvak en AI", "Koppeling met Exact" (the block of before, with its id) and "Stand van de assistent".
    Each part stands in its section, and no fold is left but the five steps of "Postvak en AI" (the settings redesign of 3 December
    2026 reverses that rule for them). The language switch relabels the three new sections
    (sections_relabelled), while the other two keep their own relabel, and selecting "Postvak en AI" reads its state again, as
    opening its fold did. On a public link and without a settings file the tab shows its one line and nothing else."""
    gr = import_gradio()
    shared = tab(tmp_path / "share", madeup_out, share=True, **BUYER)[1]
    without = build_app(deps(tmp_path / "nofile", madeup_out))
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    [settings] = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == nl["settings_tab"]]
    line, restore, sections = settings.children             # the line of a file that cannot be read first, its restore row, then the sections
    assert restore.elem_id == "settings-restore-row" and restore.visible is False
    assert (type(line).__name__, line.elem_id) == ("Markdown", "settings-file-line")
    assert isinstance(sections, gr.Tabs) and (sections.elem_id, sections.selected) == ("settings-sections", "regels")
    assert [(child.id, child.label) for child in sections.children] == [(tab_id, nl[key]) for tab_id, key in SECTIONS.items()]
    assert all(isinstance(child, gr.Tab) for child in sections.children) and section(page, "exact").elem_id == "exact-block"
    assert [nl[key] for key in SECTIONS.values()] == ["Uw regels", "Leveranciers", "Postvak en AI", "Koppeling met Exact", "Extra functies",
                                                      "Stand van de assistent"]
    assert [en[key] for key in SECTIONS.values()] == ["Your rules", "Suppliers", "Mailbox and AI", "Connection to Exact", "Extra functions",
                                                      "The assistant's state"]

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]

    def held_in(tab_id: str) -> set:
        """What a section holds: its fields and lists by their labels, and whatever has an id by its id."""
        blocks = inside(section(page, tab_id))
        return {getattr(block, "label", None) for block in blocks} | {getattr(block, "elem_id", None) for block in blocks}
    rules = {nl[f"settings_field:{field}"] for field in BUYER_FIELDS} | {"settings-buyer-note"}
    suppliers = {nl["settings_supplier_choice"], nl["settings_supplier_name"], nl["settings_supplier_review"], "settings-supplier-note"}
    assert rules <= held_in("regels") and suppliers <= held_in("leveranciers")
    assert not rules & held_in("leveranciers") and not suppliers & held_in("regels")
    assert {nl["settings_tenant"], nl["settings_folder"], nl["settings_ai_reader"], nl["settings_extension_code"]} <= held_in("koppelingen")
    assert {nl["exact_sample"], nl["exact_export_sample"], nl["exact_articles_sample"], nl["tryout_switch"]} <= held_in("exact")
    assert {"assistant-lines", "assistant-refresh", "assistant-log", "assistant-log-help", "ready-fold", "selftest-button", "support-button"} <= held_in("assistent")
    # reversed by the settings redesign (design of 2 December 2026, section 4 (a), Task 5): "no fold is left" holds but for the five
    # steps of "Postvak en AI", each a fold of its own
    assert [block.elem_id for block in inside(settings) if isinstance(block, gr.Accordion)] == [*[f"mail-step-{n}" for n in range(1, 6)], "ready-fold"]
    # the one fold of the set-up work of 22 December 2026 is "Klaar voor gebruik?", closed, at the top of "Stand van de assistent"
    # the language switch: the three new sections by sections_relabelled, "Postvak en AI" and the Exact section by their own relabel
    [relabelled] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "sections_relabelled"]
    new = [section(page, tab_id) for tab_id in ("regels", "leveranciers", "assistent")]
    assert [block for block in relabelled.outputs if isinstance(block, gr.Tab)] == new
    given = dict(zip([id(block) for block in relabelled.outputs], relabelled.fn("en")))
    assert [given[id(block)] for block in new] == [{"__type__": "update", "label": en[f"settings_section:{key}"]}
                                                   for key in ("rules", "suppliers", "assistant")]
    connections = section(page, "koppelingen")
    [own] = [f for f in page.fns.values() if f.outputs and f.outputs[0] is connections]
    assert own.fn("en") == {"__type__": "update", "label": en["settings_connections"]} and len(own.outputs) == 1
    assert handler(page, "exact_relabel")("en", None, "comma", [], *[None] * SLOTS)[0] == {"__type__": "update", "label": en["exact_title"]}
    [exact_relabel] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "exact_relabel"]
    assert exact_relabel.outputs[0] is section(page, "exact")
    # selecting "Postvak en AI" reads its state again: the account and the mailbox, the line under the sign-in buttons, the reader
    for fn_name in ("connections_selected", "store_checked", "reader_shown"):
        assert [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == fn_name and (connections._id, "select") in f.targets], fn_name
    # the two folds of the tab "Overzicht" read their figures when they are opened (22 December 2026); no fold of the settings reads anything
    folding = sorted(getattr(f.fn, "__name__", "") for f in page.fns.values() if any(event in ("expand", "collapse") for _, event in f.targets))
    assert folding == ["overview_activity_closed", "overview_activity_opened", "overview_suppliers_closed", "overview_suppliers_opened"]
    # on a public link and without a settings file: the tab's one line, and no section
    for other in (shared, without):
        [settings] = [block for block in other.blocks.values() if isinstance(block, gr.Tab) and block.label == nl["settings_tab"]]
        assert [type(child).__name__ for child in settings.children] == ["Markdown"]
        assert not [block for block in other.blocks.values() if isinstance(block, gr.Tabs) and block.elem_id == "settings-sections"]


def test_each_save_of_the_tab_names_what_it_saves(tmp_path, madeup_out):
    """Finding 7 of the owner's test, after proposal C (its B11): five buttons of the tab read "Opslaan", each in another part. Each
    save now names what it saves, in both languages, each name differs from the others and none is "Opslaan" alone: "Regels
    opslaan", "Leverancier opslaan", "Postvak opslaan", "Opmaak opslaan" (part 1 of "Koppeling met Exact"), "Nummerherkenning opslaan" (at
    the end of part 1), "Exportkolommen opslaan" (part 2) and "Artikelkolommen opslaan" (part 3), and since 26 November "Azure OpenAI
    opslaan" and "Foundry opslaan", the saves of the two blocks of the exploration services in step 5 of "Postvak en AI", which the
    brief named "Opslaan". The language switch gives each its own name, and the sentence of part 1 that sends the buyer to its save
    names that button. The three "Testen" of the Exact parts
    each stand inside their own numbered part and stay as they are."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    for fn_name, key in SAVES.items():
        [f] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == fn_name]
        [(button, event)] = f.targets
        assert (type(page.blocks[button]).__name__, page.blocks[button].value, event) == ("Button", nl[key], "click"), fn_name
    assert [nl[key] for key in SAVES.values()] == ["Regels opslaan", "Leverancier opslaan", "Postvak opslaan", "Opmaak opslaan",
                                                   "Nummerherkenning opslaan", "Exportkolommen opslaan", "Artikelkolommen opslaan",
                                                   "Azure OpenAI opslaan", "Foundry opslaan"]
    assert [en[key] for key in SAVES.values()] == ["Save the rules", "Save the supplier", "Save the mailbox", "Save the layout",
                                                   "Save number recognition", "Save the export columns", "Save the article columns",
                                                   "Save Azure OpenAI", "Save Foundry"]
    for strings in (nl, en):
        names = [strings[key] for key in SAVES.values()]
        assert len(set(names)) == len(names) and not {"Opslaan", "Save"} & set(names)
    [settings] = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == nl["settings_tab"]]

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]
    buttons = [block.value for block in inside(settings) if isinstance(block, gr.Button)]
    assert not {"Opslaan", "Save"} & set(buttons)
    assert sorted(value for value in buttons if value.endswith("opslaan")) == sorted(nl[key] for key in SAVES.values())
    # the language switch gives each save its own name
    for name, args, key in (("buyer_relabel", ("en", "daily", "nl", NEW_SUPPLIER), "settings_buyer_save"),
                            ("buyer_relabel", ("en", "daily", "nl", NEW_SUPPLIER), "settings_supplier_save"),
                            ("settings_relabel", ("en", "", "", "", "auto"), "settings_save"),
                            ("exact_relabel", ("en", None, "comma", [], *[None] * SLOTS), "exact_save"),
                            ("exact_numbers_relabel", ("en", None), "exact_po_number_save"),
                            ("export_relabel", ("en", None, None, *[NO_COLUMN] * len(EXPORT_FORM), [], "point"), "exact_export_save"),
                            ("articles_relabel", ("en", None, None, *[NO_COLUMN] * len(ARTICLE_FORM), [], "point"), "exact_articles_save"),
                            ("ai_relabel", ("en", None), "settings_ai_save:azure_openai"), ("ai_relabel", ("en", None), "settings_ai_save:foundry")):
        assert {"__type__": "update", "value": en[key]} in handler(page, name)(*args), (name, key)
    assert nl["exact_read"].endswith("Klopt alles, druk dan op Opmaak opslaan.") and en["exact_read"].endswith("press Save the layout.")


def test_the_assistants_state_shows_its_lines_and_the_last_lines_of_the_log(tmp_path, madeup_out, monkeypatch):
    """Finding 8 of the owner's test: whether the assistant still made its passes, whether the launcher ran it and what the runner
    wrote could be seen in PowerShell only. The section "Stand van de assistent" shows it, read from the files of this PC alone
    (aid/review/status.py) and never from Microsoft, when the section is selected and with "Stand van de assistent vernieuwen"
    (assistant_shown): a line each for the runner's last pass, the launcher, a STOP file, a runner the launcher gave up, the mailbox
    with its lapse, what reads the documents with the purchase orders that wait for Copilot, and a refused store, a line that tells a
    problem in bold; then the last 20 lines of runner.log, the newest first, in a box that cannot be edited, and whom they are for. A
    file that cannot be read leaves the section as it is. A public link and a page without its settings file have no such section."""
    gr = import_gradio()
    shared = tab(tmp_path / "share", madeup_out, share=True, **SIX)[1]
    without = build_app(deps(tmp_path / "nofile", madeup_out))
    for other in (shared, without):
        assert "assistant_shown" not in {getattr(f.fn, "__name__", "") for f in other.fns.values()}
        assert not [block for block in other.blocks.values() if getattr(block, "elem_id", None) in ("assistant-lines", "assistant-log")]
    path, page, made = tab(tmp_path, madeup_out, **SIX)
    nl, en = STRINGS["nl"], STRINGS["en"]
    assistant = section(page, "assistent")

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]
    lines, refresh, refresh_note, log, help_line = [block for block in inside(assistant) if isinstance(block, (gr.Markdown, gr.Button, gr.Textbox))
                                                    and block.elem_id in ("assistant-lines", "assistant-refresh", "assistant-note", "assistant-log",
                                                                          "assistant-log-help")]
    assert [block.elem_id for block in (lines, refresh, refresh_note, log, help_line)] == [
        "assistant-lines", "assistant-refresh", "assistant-note", "assistant-log", "assistant-log-help"]
    assert (lines.value, refresh.value, refresh.variant) == ("", nl["assistant_refresh"], "primary")
    assert refresh_note.value == "" and refresh_note.elem_classes == ["answer", "ia-answer", "tone-info"]     # as information (Task 7)
    assert (type(log).__name__, log.label, log.interactive, log.lines, log.max_lines) == ("Textbox", nl["assistant_log"], False, 15, 15)          # round 2, Task 4: fifteen lines, the log fits the window
    assert help_line.value == nl["assistant_log_help"] == "Deze regels zijn voor de onderzoeker. Ze staan alleen op deze pc."
    assert (nl["assistant_refresh"], nl["assistant_log"]) == ("Stand van de assistent vernieuwen",
                                                              "Laatste meldingen van de assistent (runner.log), de nieuwste bovenaan")
    # bound once to the section and its button, and chained once after the strip's button of the tab "Beoordelen" (test_review.py)
    [bound] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "assistant_shown" and f.trigger_after is None]
    [language] = [block for block in page.blocks.values() if getattr(block, "label", None) == nl["language"]]
    assert sorted(bound.targets, key=str) == sorted([(assistant._id, "select"), (refresh._id, "click")], key=str)
    assert bound.inputs == [language] and bound.outputs == [lines, log, help_line] and bound.show_progress == "hidden"

    def no_network(*args, **kwargs):
        raise OSError("no network in the tests")

    def made_one(*args, **kwargs):
        raise ReachedMicrosoft("the state of the assistant made a Microsoft account")

    monkeypatch.setattr(socket.socket, "connect", no_network)              # nothing is sent, and no account is made
    monkeypatch.setattr(socket, "create_connection", no_network)
    monkeypatch.setattr(MicrosoftAccount, "__init__", made_one)

    def strong(text: str) -> str:                                          # a line that tells a problem stands out
        return f"**{text}**"

    def shown(language_now: str = "nl") -> tuple:
        return bound.fn(language_now)
    # nothing yet: no pass, no launcher, the mailbox not connected yet, the parser, and no log
    pending = f"{nl['settings_trigger']}: {nl['settings_trigger_pending']}"
    assert shown() == ("\n\n".join([strong(nl["assistant_pass_none"]), nl["assistant_launcher_off"], pending, nl["reader_state:parser"]]),
                       nl["assistant_log_none"], nl["assistant_log_help"])
    assert nl["assistant_pass_none"] == ("De assistent heeft nog geen ronde gemaakt. Start de Inkoopassistent, of geef dit door aan de "
                                         "onderzoeker. Is de schijf vol? Maak dan ruimte vrij.")
    assert nl["assistant_launcher_off"] == "De starter draait niet: de assistent is met de hand gestart, of staat stil."
    # a pass a minute ago, the launcher running, the mailbox read, and 25 lines in runner.log, of which the last 20 show, the newest first
    root = tmp_path / "cases"
    root.mkdir(exist_ok=True)
    state = root / "digest_state.json"
    state.write_text(json.dumps({"last_sent": None, "reported": [], "skipped": []}), encoding="utf-8")
    os.utime(state, ((NOW - timedelta(minutes=1)).timestamp(),) * 2)
    launcher_state(path, NOW.timestamp() - 5)
    connection = {"mailbox": None, "folder": FOLDER, "connected_at": "2026-11-12T08:00:00Z", "delta_link": "made-up",
                  "last_sync": "2026-11-12T08:30:00Z", "saved": 3}
    (root / "mailbox_state.json").write_text(json.dumps(connection), encoding="utf-8")
    written = [f"2026-11-12T08:{minute:02d}:00 250107_20261112T080000: line {minute}" for minute in range(25)]
    (root / "runner.log").write_text("\n".join(written) + "\n", encoding="utf-8")
    day = "%d-%m-%Y %H:%M"                                                  # the one form of a day in the section
    read = f"{nl['settings_trigger']}: " + nl["settings_trigger_on"].format(since=local("2026-11-12T08:00:00+00:00", day),
                                                                            last=local("2026-11-12T08:30:00+00:00", day), saved=3)
    assert shown() == ("\n\n".join(["Laatste ronde: 12-11-2026 08:59.", "De starter draait sinds 12-11-2026 08:01; de assistent is 1 keer gestart.",
                                    read, nl["reader_state:parser"]]), "\n".join(written[::-1][:20]), nl["assistant_log_help"])
    assert not re.search(r"\b\d{4}-\d{2}-\d{2}\b", shown()[0])                 # no day in another form beside them
    # a STOP file, and a runner the launcher gave up after starting it six times: each a line of its own
    (path.parent / "STOP").write_text("", encoding="utf-8")
    assert shown()[0].split("\n\n") == ["Laatste ronde: 12-11-2026 08:59.", "De starter draait sinds 12-11-2026 08:01; de assistent is 1 keer gestart.",
                                        strong("Er staat een STOP-bestand: de assistent begint geen nieuwe ronde tot het weg is."), read,
                                        nl["reader_state:parser"]]
    (path.parent / "STOP").unlink()
    launcher_state(path, NOW.timestamp() - 1, starts=6, given_up=True)
    assert shown()[0].split("\n\n")[1:3] == ["De starter draait sinds 12-11-2026 08:01; de assistent is 6 keer gestart.",
                                             strong(nl["assistant_given_up"])]
    assert "Zie de laatste meldingen hieronder" in nl["assistant_given_up"]
    # no pass for 11 minutes, no launcher, the sign-in of the mailbox lapsed, Copilot down with two orders waiting, and the store of
    # the sign-in refused: the problems in bold, Copilot's cause by its status code, never by its words
    copilot = {"since": "2026-11-12T08:15:00", "error": "Copilot refused: 400 BadRequest", "waiting": 2}
    lapse = {"since": "2026-11-12T08:40:00", "logged": "2026-11-12T08:40:00"}
    state.write_text(json.dumps({"last_sent": None, "reported": [], "skipped": [], "mailbox_lapsed": lapse, "copilot": copilot}), encoding="utf-8")
    os.utime(state, ((NOW - timedelta(minutes=11)).timestamp(),) * 2)
    launcher_state(path, NOW.timestamp() - 30)                            # a heartbeat that stands still: no launcher runs
    by_hand(path, reader="llm")
    document = tmp_path / "document.pdf"
    document.write_bytes(b"%PDF-1.4\n% a made-up document\n")
    for po_number, minutes in (("250109", 20), ("250108", 30)):            # two cases without a result
        open_case(root, "confirmation", [document], po_number, NOW - timedelta(minutes=minutes))
    (tmp_path / ".git").mkdir()                                            # the store of the sign-in lies inside a work tree
    assert shown()[0].split("\n\n") == [
        strong("De assistent heeft sinds 12-11-2026 08:49 geen ronde gemaakt. Zolang hij stilstaat, komt er niets binnen. Start de "
               "Inkoopassistent opnieuw, of geef dit door aan de onderzoeker. Is de schijf vol? Maak dan ruimte vrij."),
        nl["assistant_launcher_off"], read,
        strong("De aanmelding van het postvak is verlopen sinds 12-11-2026 08:40: meld u opnieuw aan onder Postvak en AI."),
        strong(nl["reader_state:down"].format(since="12-11-2026 08:15", cause="code 400", n=2)), "Wachten op Copilot: inkooporder 250108, 250109.",
        strong("Aanmelden kan niet: de beveiligde opslag is geweigerd. Onder Postvak en AI staat waarom.")]
    english = shown("en")
    assert english[0].split("\n\n")[0] == strong(en["assistant_pass_old"].format(time="12-11-2026 08:49"))
    assert english[0].split("\n\n")[-2:] == [en["assistant_waiting_copilot"].format(orders="250108, 250109"), strong(en["assistant_store"])]
    assert english[1:] == ("\n".join(written[::-1][:20]), en["assistant_log_help"])
    assert "BadRequest" not in json.dumps([shown(), english])
    # the language switch gives the section in the other language: its label, the lines, the button, the log's label, the help
    [relabelled] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "sections_relabelled"]
    given = dict(zip([id(block) for block in relabelled.outputs], relabelled.fn("en")))
    assert given[id(assistant)] == {"__type__": "update", "label": en["settings_section:assistant"]}
    assert (given[id(lines)], given[id(help_line)]) == (english[0], en["assistant_log_help"])
    assert given[id(refresh)] == {"__type__": "update", "value": en["assistant_refresh"]}
    assert given[id(log)] == {"__type__": "update", "label": en["assistant_log"], "value": english[1]}
    # a file that cannot be read leaves what the section shows as it is
    (root / "runner.log").unlink()
    assert shown("en")[1] == en["assistant_log_none"] == "There are no messages in runner.log yet."

    def held_open(*args, **kwargs):
        raise OSError("made-up: the file is held by another program")
    monkeypatch.setattr("aid.review.status.log_tail", held_open)
    assert shown() == (SAME, SAME, SAME)


# --- the AI section: Microsoft 365 Copilot (Task 27) ---

def test_the_copilot_sign_in_asks_for_the_mail_and_the_copilot_permissions_in_the_browser(tmp_path, madeup_out):
    app = FakeApp()
    path, page, made = tab(tmp_path, madeup_out, app=app)
    waiting, (account, note) = list(handler(page, "sign_in_copilot")(TENANT_ID, CLIENT_ID, "", "nl"))
    assert waiting[1] == STRINGS["nl"]["settings_waiting"]                # said while the browser window is open
    [(_, scopes, options)] = [call for call in app.calls if call[0] == "acquire_token_interactive"]
    assert scopes == MAIL_SCOPES + COPILOT_SCOPES and options["prompt"] == "select_account"
    assert account == STRINGS["nl"]["settings_signed_in"].format(account=USERNAME) and note == STRINGS["nl"]["settings_ai_signed_in"]
    assert list(handler(page, "sign_in_copilot")("not-a-guid", CLIENT_ID, "", "en"))[-1][1] == STRINGS["en"]["settings_ids_needed"]
    failed = tab(tmp_path / "failed", madeup_out, app=FakeApp(result={"error": "consent_required", "error_description": "made-up"}))[1]
    note = list(handler(failed, "sign_in_copilot")(TENANT_ID, CLIENT_ID, "", "nl"))[-1][1]
    assert note == STRINGS["nl"]["settings_sign_in_failed"].format(code="consent_required") and "made-up" not in note


def test_the_copilot_sign_in_for_another_mailbox_keeps_the_shared_scopes(tmp_path, madeup_out):
    app = FakeApp()
    path, page, made = tab(tmp_path, madeup_out, app=app)
    list(handler(page, "sign_in_copilot")(TENANT_ID, CLIENT_ID, " orders@example.com ", "nl"))
    [(_, scopes, _)] = [call for call in app.calls if call[0] == "acquire_token_interactive"]
    assert scopes == MAIL_SCOPES + SHARED_SCOPES + COPILOT_SCOPES


def test_the_copilot_test_sends_one_chat_and_shows_the_first_20_characters_of_the_answer(tmp_path, madeup_out):
    session = copilot_session("OK, this answer is longer than twenty characters.")
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), session=session)
    note = handler(page, "test_copilot")(TENANT_ID, CLIENT_ID, "nl")
    assert note == STRINGS["nl"]["settings_ai_answer"].format(answer="OK, this answer is l") and note.startswith("Copilot antwoordt")
    create, chat = session.calls
    assert create["url"] == COPILOT and json.loads(chat["data"])["message"] == {"text": "Answer with the word OK only."}
    assert json.loads(chat["data"])["contextualResources"] == {"webContext": {"isWebEnabled": False}}
    assert ACCESS_TOKEN not in note and handler(page, "test_copilot")("", CLIENT_ID, "nl") == STRINGS["nl"]["settings_ids_needed"]


def unreachable_service(request):
    raise requests.ConnectionError("made-up transport detail")


@pytest.mark.parametrize("app, session, detail, dutch, english", [
    (FakeApp(accounts=[USERNAME]), copilot_session(created=FakeResponse(400, json_data={"error": {"code": "BadRequest"}})),
     "400 BadRequest", "Controleer of uw werkaccount de vereiste licentie heeft en test de verbinding opnieuw.",
     "Check that your work account has the required licence and test the connection again."),
    (FakeApp(accounts=[USERNAME]), copilot_session(created=FakeResponse(403, json_data={"error": {"code": "Forbidden", "message": "made-up"}})),
     "403 Forbidden", "Controleer de machtigingen en de beheerderstoestemming en test de verbinding opnieuw.",
     "Check the permissions and the administrator consent and test the connection again."),
    (FakeApp(accounts=[USERNAME]), copilot_session(created=FakeResponse(429)),
     "429", "De dienst heeft te veel verzoeken ontvangen, dus probeer het later opnieuw.",
     "The service received too many requests, so try again later."),
    (FakeApp(accounts=[USERNAME]), copilot_session(created=FakeResponse(500, json_data={"error": {"code": "MadeUp"}})),
     "500 MadeUp", "Geef de weigering van de verbindingstest (code 500) door aan de onderzoeker.",
     "Report the rejected connection test (code 500) to the researcher."),
    (FakeApp(accounts=[USERNAME]), copilot_session(created=unreachable_service),
     "ConnectionError", "Probeer het later opnieuw, want de dienst is niet bereikbaar.",
     "Try again later because the service is unreachable."),
    (FakeApp(accounts=[USERNAME]), copilot_session(lambda request: copilot_answer(None, sent_text(request))),
     "gave no answer", "De dienst gaf geen bruikbaar antwoord op de verbindingstest.",
     "The service gave no usable answer to the connection test."),
    (FakeApp(accounts=[USERNAME]), copilot_session(lambda request: copilot_answer("Sorry.", sent_text(request), state="disengagedForRai")),
     "disengagedForRai", "De dienst gaf geen bruikbaar antwoord op de verbindingstest.",
     "The service gave no usable answer to the connection test."),
    (FakeApp(accounts=[USERNAME]), copilot_session(lambda request: copilot_answer("Sorry.", sent_text(request), state="403")),
     "ended the conversation: 403", "De dienst gaf geen bruikbaar antwoord op de verbindingstest.",
     "The service gave no usable answer to the connection test."),
    (FakeApp(), copilot_session("OK"), "no Microsoft account is signed in",
     "Meld u opnieuw aan en voer de verbindingstest opnieuw uit.", "Sign in again and repeat the connection test."),
])
def test_the_service_test_localises_errors_and_logs_the_client_detail(tmp_path, madeup_out, caplog, app, session, detail, dutch, english):
    _, page, _ = tab(tmp_path, madeup_out, app=app, session=session)
    test = handler(page, "test_copilot")
    assert test(TENANT_ID, CLIENT_ID, "nl") == dutch
    assert test(TENANT_ID, CLIENT_ID, "en") == english
    assert [record.name for record in caplog.records if detail in record.getMessage()] == ["aid.review.page"] * 2
    assert "made-up" not in caplog.text and ACCESS_TOKEN not in caplog.text


def test_the_service_test_reports_a_local_failure_without_exposing_its_text(tmp_path, madeup_out, caplog, monkeypatch):
    def broken(*args):
        raise RuntimeError("private local detail")

    monkeypatch.setattr("aid.review.page.CopilotClient.ask", broken)
    _, page, _ = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]))
    note = handler(page, "test_copilot")(TENANT_ID, CLIENT_ID, "en")
    assert note == "The connection test failed due to a local error."
    assert "RuntimeError" in caplog.text and "private local detail" not in caplog.text


@pytest.mark.parametrize("reason, message", [
    ("NO_TEST_MODE", "Turn on test mode before testing the demonstration service."),
    ("NO_KEY", "Set the key for the demonstration service before testing it."),
    ("NO_LIBRARY", "Install the library for the demonstration service before testing it."),
])
def test_the_service_test_localises_demonstration_setup_errors(tmp_path, madeup_out, caplog, monkeypatch, reason, message):
    from aid.readers import stand_in

    detail = getattr(stand_in, reason)

    def unavailable(*args, **kwargs):
        raise ValueError(detail)

    monkeypatch.setattr(stand_in, "active", lambda: True)
    monkeypatch.setattr(stand_in, "stand_in_for", unavailable)
    _, page, _ = tab(tmp_path, madeup_out)
    assert handler(page, "test_copilot")("", "", "en") == message
    assert " ".join(detail.split()) in caplog.text


@pytest.mark.parametrize("error_name, status, message", [
    ("APIConnectionError", None, "Try again later because the service is unreachable."),
    ("APITimeoutError", None, "Try again later because the service is unreachable."),
    ("RateLimitError", 429, "The service received too many requests, so try again later."),
    ("AuthenticationError", 401, "Check the key for the demonstration service and test the connection again."),
    ("APIStatusError", 503, "Report the rejected connection test (code 503) to the researcher."),
])
def test_the_demonstration_service_test_reports_connection_and_status_errors(
        tmp_path, madeup_out, caplog, monkeypatch, error_name, status, message):
    from aid.readers import stand_in

    class Unavailable:
        name = "example"

        def complete(self, request):
            error = type(error_name, (Exception,), {"status_code": status})
            raise error("private service detail")

    monkeypatch.setattr(stand_in, "active", lambda: True)
    monkeypatch.setattr(stand_in, "stand_in_for", lambda settings, test_text: stand_in.StandIn(Unavailable(), test_text=test_text))
    _, page, _ = tab(tmp_path, madeup_out)
    assert handler(page, "test_copilot")("", "", "en") == message
    assert error_name in caplog.text and "private service detail" not in caplog.text


def test_the_choice_of_the_reader_is_written_to_the_settings_file_and_shown_when_the_tab_opens(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), session=copilot_session("OK"), **SIX)
    before = json.loads(path.read_text(encoding="utf-8"))
    assert handler(page, "ai_opened")("nl") == "parser"
    choice, note = handler(page, "save_reader")("llm", "nl")                # Copilot answers the test first
    after = json.loads(path.read_text(encoding="utf-8"))
    assert after == before | {"reader": "llm"} and list(after) == list(before) and note == STRINGS["nl"]["settings_ai_switched"]
    assert choice == "llm" and handler(page, "ai_opened")("en") == "llm"
    choice, note = handler(page, "save_reader")("parser", "en")
    assert json.loads(path.read_text(encoding="utf-8"))["reader"] == "parser" and note == STRINGS["en"]["settings_buyer_saved"]


def test_copilot_is_not_chosen_before_the_tenant_and_the_client_are_saved(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out)
    before = path.read_bytes()
    choice, note = handler(page, "save_reader")("llm", "nl")
    assert (choice, note) == ("parser", STRINGS["nl"]["settings_ai_ids_needed"]) and path.read_bytes() == before


BAD_REQUEST = FakeResponse(400, json_data={"error": {"code": "BadRequest", "message": "made-up: this account has no Copilot licence"}})


def test_choosing_copilot_tests_it_first_and_keeps_the_parser_when_it_refuses(tmp_path, madeup_out):
    """Finding 6 of the owner's test: Copilot could be chosen while Microsoft refused it (a 400 for an account without a Copilot
    licence), and every case then waited for it. Choosing Copilot now sends the one test message of "Copilot testen" first, with the
    saved tenant and client, and writes the setting only once Copilot answered. A refusal leaves the file as it was byte for byte,
    keeps the parser, and says why by the status code with a hint, never by Copilot's own words; a sign-in for Copilot that is
    missing, a Copilot that cannot be reached and an answer without text each have their cause and hint too."""
    session = copilot_session(BAD_REQUEST)
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), session=session, **SIX)
    before = path.read_bytes()
    nl, en = STRINGS["nl"], STRINGS["en"]
    choice, note = handler(page, "save_reader")("llm", "nl")
    assert (choice, note) == ("parser", nl["settings_ai_switch_refused"].format(cause=nl["copilot_cause:code"].format(code="400"),
                                                                                kept=nl["settings_ai_kept:parser"], hint=nl["copilot_hint:400"]))
    assert note == ("Niet opgeslagen: Copilot gaf geen antwoord op de test (code 400). De assistent blijft lezen zonder AI. Een 400 komt "
                    "meestal doordat het account geen licentie voor Microsoft 365 Copilot heeft, of doordat het een persoonlijk "
                    "Microsoft-account is. Copilot werkt alleen met een werkaccount met die licentie.")
    assert path.read_bytes() == before                                                     # nothing written
    chats = [call for call in session.calls if call["url"].endswith("/chat")]
    assert len(chats) == 1 and json.loads(chats[0]["data"])["message"] == {"text": "Answer with the word OK only."}     # the test alone
    assert "BadRequest" not in note and "made-up" not in note and ACCESS_TOKEN not in note
    english = handler(page, "save_reader")("llm", "en")
    assert english == ("parser", en["settings_ai_switch_refused"].format(cause="code 400", kept=en["settings_ai_kept:parser"],
                                                                         hint=en["copilot_hint:400"]))
    assert "The assistant keeps reading without AI. A 400 usually" in english[1]
    assert "BadRequest" not in english[1] and path.read_bytes() == before

    class Unreachable(FakeSession):
        def post(self, url, headers=None, data=None, timeout=None, **kwargs):
            raise requests.ConnectionError(f"made-up failure for {url}")

    forbidden = FakeResponse(403, json_data={"error": {"code": "Forbidden", "message": "made-up"}})
    for name, app, answering, cause, hint in (
            ("not signed in", FakeApp(), copilot_session("OK"), nl["copilot_cause:sign_in"], "copilot_hint:401"),
            ("forbidden", FakeApp(accounts=[USERNAME]), copilot_session(forbidden), nl["copilot_cause:code"].format(code="403"),
             "copilot_hint:403"),
            ("unreachable", FakeApp(accounts=[USERNAME]), Unreachable(), nl["copilot_cause:unreachable"], "copilot_hint:other"),
            ("no answer", FakeApp(accounts=[USERNAME]), copilot_session(lambda request: copilot_answer(None, sent_text(request))),
             nl["copilot_cause:other"], "copilot_hint:other")):
        path, page, made = tab(tmp_path / name.replace(" ", "-"), madeup_out, app=app, session=answering, **SIX)
        before = path.read_bytes()
        note = handler(page, "save_reader")("llm", "nl")
        assert note == ("parser", nl["settings_ai_switch_refused"].format(cause=cause, kept=nl["settings_ai_kept:parser"], hint=nl[hint])), name
        assert path.read_bytes() == before and "Forbidden" not in note[1] and "made-up" not in note[1], name


@pytest.mark.parametrize("value", ["azure_openai", "foundry"])
def test_a_refused_choice_of_copilot_names_the_service_that_reads_on(tmp_path, madeup_out, value):
    """The review's page-6. A choice of Copilot that Copilot refuses keeps the reader the file holds, and the note names that reader:
    "De assistent blijft lezen zonder AI." only while the parser reads, and while Azure OpenAI or Foundry reads the service by its
    label, in both languages."""
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), session=copilot_session(BAD_REQUEST),
                           **SIX | {"test_mode": True, "reader": value})
    before = path.read_bytes()
    for language in ("nl", "en"):
        words = STRINGS[language]
        kept = words["settings_ai_kept"].format(reader=words[f"settings_reader:{value}"])
        assert handler(page, "save_reader")("llm", language) == (value, words["settings_ai_switch_refused"].format(
            cause=words["copilot_cause:code"].format(code="400"), kept=kept, hint=words["copilot_hint:400"]))
        assert words["settings_ai_kept:parser"] not in kept and path.read_bytes() == before
    assert STRINGS["nl"]["settings_ai_kept"].format(reader="Foundry (verzonnen documenten)") == (
        "De assistent blijft lezen met Foundry (verzonnen documenten).")
    assert STRINGS["en"]["settings_ai_kept"] == "The assistant keeps reading with {reader}."
    assert (STRINGS["nl"]["settings_ai_kept:parser"], STRINGS["en"]["settings_ai_kept:parser"]) == (
        "De assistent blijft lezen zonder AI.", "The assistant keeps reading without AI.")


def test_choosing_copilot_writes_it_once_copilot_answers(tmp_path, madeup_out):
    """Copilot that answers the test message is written as the reader, in its place and with every other key kept, and the note says
    that the assistant reads with it from its next pass; the choice of the parser writes at once, as before, asking Copilot nothing."""
    session = copilot_session("OK")
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), session=session, **SIX)
    before = json.loads(path.read_text(encoding="utf-8"))
    choice, note = handler(page, "save_reader")("llm", "nl")
    after = json.loads(path.read_text(encoding="utf-8"))
    assert (choice, note) == ("llm", STRINGS["nl"]["settings_ai_switched"]) and after == before | {"reader": "llm"} and list(after) == list(before)
    assert note == ("Opgeslagen. Copilot antwoordde op de test; de assistent leest documenten vanaf de volgende ronde met Copilot, binnen "
                    "een minuut.")
    assert len([call for call in session.calls if call["url"].endswith("/chat")]) == 1
    assert handler(page, "save_reader")("parser", "en") == ("parser", STRINGS["en"]["settings_buyer_saved"])
    assert json.loads(path.read_text(encoding="utf-8"))["reader"] == "parser" and len(session.calls) == 2


def test_the_reader_line_says_what_reads_the_documents_now(tmp_path, madeup_out):
    """Step 5 of "Postvak en AI" opens with a line that says what reads the documents now: the parser, Copilot, or Copilot while it
    fails as a whole, as the runner notes it in its digest state under "copilot" (aid/runner.py), with the time it began, its cause
    by a status code and never by the error's text, and the cases that wait for it; or Copilot while it refuses documents, with the
    cases that failed for it in the last seven days. The line is read when the page loads, when the part's section is selected, at
    the language switch and after each choice, from the files of this PC only."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **SIX)
    nl, en = STRINGS["nl"], STRINGS["en"]
    connections = section(page, "koppelingen")
    [line] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "settings-reader-state"]
    [on_page, after_choice] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "reader_shown"]
    [chosen] = [index for index, f in page.fns.items() if getattr(f.fn, "__name__", "") == "save_reader"]
    [language] = [block for block in page.blocks.values() if getattr(block, "label", None) == nl["language"]]
    assert sorted(on_page.targets, key=str) == sorted([(page._id, "load"), (connections._id, "select"), (language._id, "change")], key=str)
    assert after_choice.targets == [(None, "then")] and after_choice.trigger_after == chosen
    assert on_page.outputs == after_choice.outputs == [line] and on_page.show_progress == after_choice.show_progress == "hidden"
    assert line.value == ""
    shown = on_page.fn
    assert shown("nl") == nl["reader_state:parser"] == "De assistent leest documenten nu zonder AI."
    by_hand(path, reader="llm")
    assert shown("en") == en["reader_state:llm"] == "The assistant now reads documents with Copilot."
    root = tmp_path / "cases"
    document = tmp_path / "document.pdf"
    document.write_bytes(b"%PDF-1.4\n% a made-up document\n")
    for po_number, minutes in (("250108", 30), ("250109", 20)):                 # two cases without a result
        open_case(root, "confirmation", [document], po_number, NOW - timedelta(minutes=minutes))
    note = {"since": "2026-11-12T08:57:00", "error": "Copilot refused: 400 BadRequest", "waiting": 2}
    (root / "digest_state.json").write_text(json.dumps({"last_sent": None, "reported": [], "skipped": [], "copilot": note}), encoding="utf-8")
    assert shown("nl") == ("De assistent leest documenten nu met Copilot, maar Copilot werkt niet sinds 12-11-2026 08:57 (code 400); "
                           "wachtende zaken: 2.")
    assert shown("en") == en["reader_state:down"].format(since="12-11-2026 08:57", cause="code 400", n=2) and "BadRequest" not in shown("en")
    for error, cause in ((f"no Microsoft account is signed in: {SIGN_IN_AGAIN}", "copilot_cause:sign_in"),
                         ("Copilot could not be reached: ConnectionError", "copilot_cause:unreachable"),
                         ("Copilot ended the conversation: disengagedForRai", "copilot_cause:other")):
        state = {"last_sent": None, "reported": [], "skipped": [], "copilot": note | {"error": error}}
        (root / "digest_state.json").write_text(json.dumps(state), encoding="utf-8")
        assert shown("nl") == nl["reader_state:down"].format(since="12-11-2026 08:57", cause=nl[cause], n=2), error
    # Copilot refuses documents: a case it could not read, finished as failed today, and one it still tries
    failed = open_case(root, "confirmation", [document], "250110", NOW - timedelta(hours=1))
    failed.write_step(8, "result", case_result(failed.case_id, "failed", supplier="S07").model_copy(update={
        "error": "ReaderError: Copilot could not read this document: Copilot refused: 400 BadRequest"}))
    tried = {"last_sent": None, "reported": [], "skipped": [], "copilot_cases": {"250111_20261112T080000": {"refused": 1}}}
    (root / "digest_state.json").write_text(json.dumps(tried), encoding="utf-8")
    assert shown("nl") == nl["reader_state:refused"].format(n=1) == ("De assistent leest documenten nu met Copilot, maar Copilot weigert "
                                                                     "documenten. Mislukt in de laatste 7 dagen: 1.")
    failed.write_step(8, "result", case_result(failed.case_id, "review", supplier="S07"))         # none failed for it yet
    assert shown("nl") == nl["reader_state:refused_none"] == "De assistent leest documenten nu met Copilot, maar Copilot weigert documenten."
    assert shown("en") == en["reader_state:refused_none"] == "The assistant now reads documents with Copilot, but Copilot refuses documents."
    by_hand(path, reader="parser")
    assert shown("nl") == nl["reader_state:parser"]                    # the line follows the file, whatever the runner noted


def test_the_ai_section_says_what_copilot_needs_in_both_languages():
    manual_ai = manual_sections()["3.15"]
    assert all(scope in manual_ai for scope in COPILOT_SCOPES)
    for language in ("nl", "en"):
        strings = STRINGS[language]
        assert "Microsoft 365 Copilot" in strings["settings_ai_needs"] and len(strings["settings_ai_needs"]) <= 200
    nl = STRINGS["nl"]
    assert (nl["settings_ai_sign_in"], nl["settings_ai_test"], nl["settings_ai_reader"]) == (
        "Aanmelden voor Copilot", "Copilot testen", "Documenten lezen met")
    assert (nl["settings_reader:llm"], nl["settings_reader:parser"]) == ("Copilot", "zonder AI (parser)")
    assert nl["settings_ai_answer"].startswith("Copilot antwoordt") and "beheerder" in nl["settings_ai_needs"]
    assert "licence" in STRINGS["en"]["settings_ai_needs"] and "administrator" in STRINGS["en"]["settings_ai_needs"]


def test_the_four_readers_on_the_tab_and_the_service_that_reads_in_the_line_the_assistant_and_the_strip(tmp_path, madeup_out):
    """The owner's decision of 26 November: "Documenten lezen met" offers four readers, Copilot, the two exploration services for the
    made-up documents and the parser last, each by its label in both languages, as many as the setting reader takes. The line of what
    reads now, "Stand van de assistent" and the strip name the service that reads; Copilot's own states (failing as a whole, refusing
    documents) stay Copilot's."""
    from aid.review import status as aid_status
    from aid.review.page import READERS, _assistant_lines, _reader_choices, _reader_text, _strip_meta
    gr = import_gradio()
    nl, en = STRINGS["nl"], STRINGS["en"]
    assert set(READERS) == {"llm", "parser", "azure_openai", "foundry"}
    assert _reader_choices(nl) == [("Copilot", "llm"), ("Azure OpenAI (verzonnen documenten)", "azure_openai"),
                                   ("Foundry (verzonnen documenten)", "foundry"), ("zonder AI (parser)", "parser")]
    assert [label for label, _ in _reader_choices(en)] == ["Copilot", "Azure OpenAI (made-up documents)", "Foundry (made-up documents)",
                                                           "without AI (parser)"]
    path, page, made = tab(tmp_path, madeup_out)
    [radio] = [block for block in page.blocks.values() if isinstance(block, gr.Radio) and block.label == nl["settings_ai_reader"]]
    assert [value for _, value in radio.choices] == ["llm", "azure_openai", "foundry", "parser"]
    shown = next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "reader_shown")
    for value, words in (("azure_openai", "Azure OpenAI (verzonnen documenten)"), ("foundry", "Foundry (verzonnen documenten)")):
        keep_key(tmp_path, value)                                   # a key is stored, so the line is the reader's alone (the gate's P7)
        by_hand(path, reader=value)
        assert shown("nl") == nl[f"reader_state:{value}"] == f"De assistent leest documenten nu met {words}."
        assert shown("en") == en[f"reader_state:{value}"]
        settings = load_settings(path)
        state = aid_status.assistant(path, settings.cases_root, settings, NOW)
        assert (state.reader, state.copilot, state.refused) == (value, None, 0)
        assert _reader_text(state, [], NOW, nl) == nl[f"reader_state:{value}"]
        assert nl[f"reader_state:{value}"] in _assistant_lines(settings, state, [], [], NOW, nl)
        assert nl[f"strip_reader:{value}"] == f"Documenten lezen met {words}" and nl[f"strip_reader:{value}"] in _strip_meta(state, NOW, nl)
        assert en[f"strip_reader:{value}"] in _strip_meta(state, NOW, en)


# --- the AI section: Azure OpenAI and Foundry as readers for the made-up documents (the owner's decision of 26 November) ---

SERVICES = ("azure_openai", "foundry")
SERVICE_KEY = "made-up-key-0123456789"
SERVICE_FIELDS = {"azure_openai": {"azure_openai_endpoint": "https://made-up.openai.azure.com", "azure_openai_deployment": "dep"},
                  "foundry": {"foundry_resource": "made-up-resource", "foundry_deployment": "dep"}}
SERVICE_SECRET = {"azure_openai": "azure_openai_api_key", "foundry": "foundry_api_key"}
OLD_KEY, NEW_KEY = "made-up-key-old-0001", "made-up-key-new-0002"
TYPED_KEYS = (SERVICE_KEY, OLD_KEY, NEW_KEY, "made-up-key-first-0123", "made-up-key-second-4567")     # every key a test types or stores


@pytest.fixture
def key_log(caplog):
    """The log of the page, the runner and the libraries taken at every level while a test of the AI section handles a key, and at
    its end none of the keys typed, stored, replaced or put back stands in it (the review's keys-4)."""
    import logging
    caplog.set_level(logging.DEBUG)
    yield caplog
    records = [record for when in ("setup", "call") for record in caplog.get_records(when)]     # caplog.text is the teardown's here
    logged = "\n".join(f"{record.getMessage()} {record.exc_text or ''}" for record in records)
    assert not [key for key in TYPED_KEYS if key in logged]


class Answering:
    """A client in the place of a service's client (exploration's AzureOpenAIClient or FoundryClient): it keeps what it was made with
    and each request, and answers OK, or raises the failure given. Nothing leaves the PC."""

    def __init__(self, failure: Exception | None = None, **given):
        self.failure, self.given, self.requests = failure, given, []
        self.name = f"made-up:{given['deployment']}"

    def complete(self, req):
        from aid.readers.llm_client import LlmResponse
        self.requests.append(req)
        if self.failure is not None:
            raise self.failure
        return LlmResponse(text=json.dumps({"answer": "OK"}), model=self.name, input_tokens=1, output_tokens=1, seconds=0.0)


def answering(monkeypatch, failure: Exception | None = None) -> list[Answering]:
    """Each client the page makes of a service, answering or failing; the process environment without Foundry's two addresses and
    the Anthropic library with its client for Foundry, so that the test is the same on every PC."""
    from types import SimpleNamespace
    from aid.readers import exploration, llm_client
    made: list[Answering] = []

    def make(**given):
        made.append(Answering(failure, **given))
        return made[-1]
    monkeypatch.setattr(exploration, "AzureOpenAIClient", make)
    monkeypatch.setattr(exploration, "FoundryClient", make)
    monkeypatch.setattr(llm_client, "anthropic", SimpleNamespace(AnthropicFoundry=object, DefaultHttpxClient=dict))
    for name in exploration.PLACES:
        monkeypatch.delenv(name, raising=False)
    return made


def guards(monkeypatch) -> list[tuple[str, str | None, bool]]:
    """Each guard of a service that is built from here on, as (the service, the test text, unseen_cases), through the real guarded
    of aid/readers/exploration.py: the page's test of a choice or a save gives its test message and no unseen cases (the review's
    p2-1), the runner's reader no test text and the unseen cases."""
    from aid.readers import exploration
    built, real = [], exploration.guarded

    def recorded(value, client, test_text=None, *, unseen_cases=False):
        built.append((value, test_text, unseen_cases))
        return real(value, client, test_text, unseen_cases=unseen_cases)
    monkeypatch.setattr(exploration, "guarded", recorded)
    return built


def keep_key(tmp_path, value: str, key: str = SERVICE_KEY) -> SecretStore:
    """The key of the service kept in the secrets store of the PC (default_secrets_dir, the conftest's folder), as the tab keeps it."""
    store = SecretStore(tmp_path / "default-secrets")
    store.set(SERVICE_SECRET[value], key)
    return store


@pytest.mark.parametrize("value", SERVICES)
@pytest.mark.parametrize("mailbox", [{}, SIX], ids=["without-a-mailbox", "with-a-mailbox"])
def test_choosing_a_service_writes_the_reader_once_it_answered_its_test(tmp_path, madeup_out, key_log, monkeypatch, caplog, value, mailbox):
    """Choosing Azure OpenAI or Foundry under "Documenten lezen met" works as choosing Copilot does: the tab first sends the one test
    message of "Copilot testen" through settings_client as the runner calls it, of the saved settings and the key in the secrets
    store, but without the unseen cases, and writes the reader only once the service answered; the key is nowhere but in the store.
    In the test mode a mailbox in the settings is no refusal (the owner's decision of 26 November)."""
    made = answering(monkeypatch)
    built = guards(monkeypatch)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, **SERVICE_FIELDS[value] | mailbox)
    keep_key(tmp_path, value)
    before, nl = held(path), STRINGS["nl"]
    choice, note = handler(page, "save_reader")(value, "nl")
    assert built == [(value, "Answer with the word OK only.", False)]    # the page's test sends no document of the unseen cases
    service = nl[f"settings_reader:{value}"]
    assert (choice, note) == (value, nl["settings_ai_service_switched"].format(service=service))
    assert note == (f"Opgeslagen. {service} antwoordde op de test; de assistent leest documenten vanaf de volgende ronde met {service}, "
                    "binnen een minuut.")
    assert held(path) == before | {"reader": value} and list(held(path)) == list(before)
    [client] = made
    assert client.given["api_key"] == SERVICE_KEY and client.given["deployment"] == "dep"
    assert [(req.user_text, req.pdf, req.images) for req in client.requests] == [("Answer with the word OK only.", None, [])]
    assert SERVICE_KEY not in path.read_text(encoding="utf-8") + repr((choice, note)) + caplog.text
    assert accounts == []                                                # no Microsoft account is made for the choice
    assert handler(page, "ai_opened")("en") == value
    assert handler(page, "save_reader")("parser", "en") == ("parser", STRINGS["en"]["settings_buyer_saved"]) and len(made) == 1


def test_a_refused_service_writes_nothing_and_names_the_field_of_the_tab(tmp_path, madeup_out, key_log, monkeypatch, caplog):
    """A choice of a service that the settings or the store cannot give writes nothing, keeps the reader the file holds and says why
    by the field of the tab, in the page's language, never by the setting's or the variable's name, a value or the key: the test
    mode, a field or the key missing, an address in another form, both Foundry addresses, and one beside the other in the
    environment of the window the aid was started from, which only that variable can name. A mailbox is no refusal."""
    made = answering(monkeypatch)
    nl, en = STRINGS["nl"], STRINGS["en"]

    def refused(name: str, value: str, strings=nl, key: str | None = SERVICE_KEY, **values) -> str:
        path, page, accounts = tab(tmp_path / name, madeup_out, **{"test_mode": True} | SERVICE_FIELDS[value] | values)
        store = SecretStore(tmp_path / "default-secrets")           # the store of the PC, one for the whole test
        store.delete(SERVICE_SECRET[value]) if key is None else store.set(SERVICE_SECRET[value], key)
        before = path.read_bytes()
        choice, note = handler(page, "save_reader")(value, "nl" if strings is nl else "en")
        assert choice == "parser" and path.read_bytes() == before, name
        variables = note.replace("ANTHROPIC_FOUNDRY_BASE_URL", "").replace("ANTHROPIC_FOUNDRY_RESOURCE", "")
        assert SERVICE_KEY not in note and "made-up." not in note and "made-up-" not in note and "_" not in variables, name
        return note

    def said(strings: dict[str, str], why: str, value: str, **more) -> str:
        return strings["settings_service_refused"].format(why=strings[f"service_why:{why}"].format(
            service=strings[f"settings_reader:{value}"], save=strings[f"settings_ai_save:{value}"], **more))

    azure, foundry = nl["settings_reader:azure_openai"], nl["settings_reader:foundry"]
    assert refused("key", "azure_openai", key=None) == said(nl, "key", "azure_openai", field=nl["settings_ai_field:key"]) == (
        f"Niet opgeslagen: typ bij {azure} de sleutel in het veld \"Sleutel\" en druk op Azure OpenAI opslaan.")
    assert refused("blank key", "foundry", key=" ") == said(nl, "key", "foundry", field=nl["settings_ai_field:key"])
    assert refused("endpoint", "azure_openai", azure_openai_endpoint=None) == said(
        nl, "missing", "azure_openai", field=nl["settings_ai_field:azure_openai_endpoint"]) == (
        f"Niet opgeslagen: vul bij {azure} het veld \"Endpoint van de resource\" in en druk op Azure OpenAI opslaan.")
    assert refused("deployment", "foundry", foundry_deployment=" ") == said(nl, "missing", "foundry", field=nl["settings_ai_field:foundry_deployment"])
    assert refused("place", "foundry", foundry_resource=None) == said(nl, "missing_place", "foundry", field=nl["settings_ai_field:foundry_resource"],
                                                                     other=nl["settings_ai_field:foundry_base_url"])
    assert refused("form", "azure_openai", azure_openai_endpoint="http://made-up.openai.azure.com") == said(
        nl, "endpoint_form", "azure_openai", field=nl["settings_ai_field:azure_openai_endpoint"], example="https://<resource>.openai.azure.com")
    assert refused("both", "foundry", foundry_base_url="https://made-up.services.ai.azure.com/anthropic") == said(
        nl, "both", "foundry", field=nl["settings_ai_field:foundry_resource"], other=nl["settings_ai_field:foundry_base_url"])
    assert refused("test mode", "azure_openai", test_mode=False) == said(nl, "test_mode", "azure_openai", switch=nl["tryout_switch"]) == (
        f"Niet opgeslagen: {azure} werkt alleen in de proefstand: zet onder Koppeling met Exact \"Proefstand: de assistent werkt met het "
        "test-Exact\" aan en kies daarna opnieuw.")
    assert refused("english", "azure_openai", strings=en, key=None) == said(en, "key", "azure_openai", field=en["settings_ai_field:key"]) == (
        "Not saved: type the key into the field \"Key\" under Azure OpenAI (made-up documents) and press Save Azure OpenAI.")
    monkeypatch.setenv("ANTHROPIC_FOUNDRY_BASE_URL", "")
    assert refused("environment", "foundry") == said(nl, "environment", "foundry", variable="ANTHROPIC_FOUNDRY_BASE_URL",
                                                    field=nl["settings_ai_field:foundry_resource"], other=nl["settings_ai_field:foundry_base_url"])
    assert made == [] and SERVICE_KEY not in caplog.text and foundry in nl["settings_reader:foundry"]


@pytest.mark.parametrize("value", SERVICES)
def test_a_choice_of_a_service_is_refused_when_the_test_mode_went_off_while_its_test_was_out(tmp_path, madeup_out, key_log, monkeypatch, value):
    """The review's guard-miss-1. The choice of a service checks the test mode before its test message, and the write checks it again
    inside the lock of the settings file: when the test mode was switched off meanwhile (another browser tab, while the test message
    was out), the choice writes nothing, the file keeps the parser, and the note is the tab's own sentence of the test mode."""
    from aid.readers import exploration
    answering(monkeypatch)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, **SERVICE_FIELDS[value])
    keep_key(tmp_path, value)
    made = exploration.AzureOpenAIClient                            # the stub of answering

    def switching(**given):
        client = made(**given)
        answer = client.complete

        def complete(req):
            by_hand(path, test_mode=False)                          # switched off in another browser tab while the test was out
            return answer(req)
        client.complete = complete
        return client
    monkeypatch.setattr(exploration, "AzureOpenAIClient", switching)
    monkeypatch.setattr(exploration, "FoundryClient", switching)
    before = held(path)
    for language in ("nl", "en"):
        words = STRINGS[language]
        by_hand(path, test_mode=True)
        choice, note = handler(page, "save_reader")(value, language)
        why = words["service_why:test_mode"].format(service=words[f"settings_reader:{value}"], save=words[f"settings_ai_save:{value}"],
                                                    switch=words["tryout_switch"])
        assert (choice, note) == ("parser", words["settings_service_refused"].format(why=why))
        assert held(path) == before | {"test_mode": False}                    # the reader is not written


@pytest.mark.parametrize("failure, cause, hint", [
    ("AzureKeyRefused", "copilot_cause:code", "service_hint:key"), ("AzureNotFound", "copilot_cause:code", "service_hint:not_found"),
    ("AzureLimit", "copilot_cause:code", "copilot_hint:other"), ("AzureNoConnection", "copilot_cause:unreachable", "service_hint:address"),
    ("ReaderError", "copilot_cause:other", "copilot_hint:other")])
def test_a_service_that_does_not_answer_the_test_writes_nothing_and_says_why(tmp_path, madeup_out, key_log, monkeypatch, caplog, failure, cause,
                                                                             hint):
    """A service that refuses the test message or cannot be reached is said by the status code, or as not reachable, with what to
    do by the field of the tab; never the service's own words, and the page's log names the class of the error only."""
    from aid.readers import azure_client
    from aid.readers.llm_client import ReaderError
    codes = {"AzureKeyRefused": 401, "AzureNotFound": 404, "AzureLimit": 429}
    error = (ReaderError("made-up: the answer holds no text") if failure == "ReaderError"
             else getattr(azure_client, failure)("made-up detail of the service", codes.get(failure)))
    answering(monkeypatch, error)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, **SERVICE_FIELDS["azure_openai"])
    keep_key(tmp_path, "azure_openai")
    before = path.read_bytes()
    nl = STRINGS["nl"]
    choice, note = handler(page, "save_reader")("azure_openai", "nl")
    service = nl["settings_reader:azure_openai"]
    shown = nl[hint].format(service=service, field=nl["settings_ai_field:key"] if hint == "service_hint:key" else
                            nl["settings_ai_field:azure_openai_endpoint"], deployment=nl["settings_ai_field:azure_openai_deployment"],
                            save=nl["settings_ai_save:azure_openai"])
    assert (choice, path.read_bytes()) == ("parser", before)
    assert note == nl["settings_service_failed"].format(service=service, cause=nl[cause].format(code=codes.get(failure)), hint=shown)
    assert "made-up" not in note and "made-up" not in caplog.text and SERVICE_KEY not in caplog.text
    assert failure in caplog.text


def sdk_failure(code: int | None, timeout: bool = False) -> Exception:
    """A failure of the Anthropic library as the library builds it: from a reply with the status code by its own client
    (_make_status_error_from_response: APIStatusError for a redirect, BadRequestError for a 400 and so on), or without one its
    APIConnectionError, or APITimeoutError, for a made-up request that is never sent."""
    import anthropic
    import httpx2                                     # the HTTP package of the library
    sent = httpx2.Request("POST", "https://made-up-resource.services.ai.azure.com/anthropic/v1/messages")
    if code is None:
        return (anthropic.APITimeoutError if timeout else anthropic.APIConnectionError)(request=sent)
    moved = 300 <= code <= 399
    reply = httpx2.Response(code, request=sent, headers={"location": "http://elsewhere.invalid/made-up"} if moved else None,
                            json=None if moved else {"type": "error", "error": {"type": "invalid_request_error", "message": "made-up"}})
    return anthropic.Anthropic(api_key="made-up", base_url="https://made-up-resource.services.ai.azure.com/anthropic") \
        ._make_status_error_from_response(reply)


def azure_failure(code: int | None, timeout: bool = False) -> Exception:
    """A failure of the client of Azure OpenAI as it builds it: by the class of the status code (failure_class), or without one as no
    connection (AzureNoConnection) or no answer in time (AzureTimeout)."""
    from aid.readers import azure_client
    if code is None:
        return (azure_client.AzureTimeout("Azure OpenAI did not answer within 60 seconds") if timeout
                else azure_client.AzureNoConnection("Azure OpenAI could not be reached: ConnectionError"))
    return azure_client.failure_class(code)(f"Azure OpenAI answered with status {code}", code, None)


@pytest.mark.parametrize("value", SERVICES)
@pytest.mark.parametrize("code, timeout, hint", [(None, False, "address"), (302, False, "address"), (307, False, "address"),
                                                  (400, False, "deployment"), (None, True, "later"), (429, False, "later"),
                                                  (503, False, "later")])
def test_the_hint_of_a_failed_test_names_the_field_the_failure_points_to(tmp_path, madeup_out, key_log, monkeypatch, caplog, value, code, timeout,
                                                                         hint):
    """The review's page-4. Beside 401, 403 and 404, which name the key and the fields, a service that cannot be reached or answers
    with a redirect, which neither client follows, gets the hint that names its address field and the network, and a 400 the hint
    that names the deployment field: it must be a model that reads documents. A timeout, a 429 and a 5xx keep "Probeer het later
    opnieuw.", and none of them is "Dit is niet gelukt" any more. The failures are those the clients raise, built as they build them,
    and the note says the same in both languages."""
    failure = (azure_failure if value == "azure_openai" else sdk_failure)(code, timeout)
    answering(monkeypatch, failure)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, **SERVICE_FIELDS[value])
    keep_key(tmp_path, value)
    before = path.read_bytes()
    address = "azure_openai_endpoint" if value == "azure_openai" else "foundry_resource"
    for language in ("nl", "en"):
        words = STRINGS[language]
        service = words[f"settings_reader:{value}"]
        choice, note = handler(page, "save_reader")(value, language)
        shown = {"address": words["service_hint:address"].format(field=words[f"settings_ai_field:{address}"], service=service),
                 "deployment": words["service_hint:deployment"].format(deployment=words[f"settings_ai_field:{value}_deployment"], service=service),
                 "later": words["copilot_hint:other"]}[hint]
        cause = words["copilot_cause:code"].format(code=code) if code is not None else words["copilot_cause:unreachable"]
        assert (choice, path.read_bytes()) == ("parser", before)
        assert note == words["settings_service_failed"].format(service=service, cause=cause, hint=shown)
    assert "made-up" not in caplog.text and SERVICE_KEY not in caplog.text and type(failure).__name__ in caplog.text
    nl, en = STRINGS["nl"], STRINGS["en"]
    assert nl["service_hint:address"] == "Controleer het veld \"{field}\" bij {service} en de internetverbinding."
    assert en["service_hint:address"] == "Check the field \"{field}\" under {service} and the internet connection."
    assert nl["service_hint:deployment"] == "Controleer het veld \"{deployment}\" bij {service}: de deployment moet een model zijn dat documenten leest."
    assert en["service_hint:deployment"] == "Check the field \"{deployment}\" under {service}: the deployment must be a model that reads documents."


def test_a_foundry_resource_name_that_is_an_address_is_refused_at_the_save(tmp_path, madeup_out, key_log):
    """The review's page-4: the field "Naam van de resource" takes the name of the resource only. A value with "://" or "/" is refused
    at the save, before anything is sent, kept or written, by a sentence that points to the field "Volledig adres, in plaats van de
    naam", in both languages."""
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True)
    before = path.read_bytes()
    for language in ("nl", "en"):
        words = STRINGS[language]
        why = words["settings_service_refused"].format(why=words["service_why:resource_form"].format(
            service=words["settings_reader:foundry"], save=words["settings_ai_save:foundry"], field=words["settings_ai_field:foundry_resource"],
            other=words["settings_ai_field:foundry_base_url"]))
        for resource in ("https://made-up-resource.services.ai.azure.com", "made-up-resource.services.ai.azure.com/anthropic", "made-up/"):
            assert handler(page, "save_foundry")(resource, "", "dep", SERVICE_KEY, language) == ("", SAME, f"{why} {words['settings_ai_key_retype']}")
            assert handler(page, "save_foundry")(resource, "", "dep", "", language) == ("", SAME, why)
    assert path.read_bytes() == before and not (tmp_path / "default-secrets").exists()
    assert STRINGS["nl"]["service_why:resource_form"] == (
        "het veld \"{field}\" bij {service} neemt alleen de naam van de resource, met letters, cijfers en streepjes, zonder punt, "
        "\"/\" of ander teken: zet een volledig adres in het veld \"{other}\" en druk op {save}.")
    assert STRINGS["en"]["service_why:resource_form"] == (
        "the field \"{field}\" under {service} takes the name of the resource only, with letters, digits and hyphens, without a dot, "
        "\"/\" or any other sign: put a full address into the field \"{other}\" and press {save}.")


def test_a_store_of_the_keys_that_the_pc_refuses_is_said_with_its_folders(tmp_path, madeup_out, key_log, monkeypatch):
    """The keys are kept in the store of the Microsoft sign-in: a store the PC refuses (a folder .git above it) is said as the tab
    says it for the sign-in, with the store's folder and the folder that holds .git, each as it is, and what to do."""
    answering(monkeypatch)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, **SERVICE_FIELDS["foundry"])
    (tmp_path / ".git").mkdir()
    before, nl = path.read_bytes(), STRINGS["nl"]
    choice, note = handler(page, "save_reader")("foundry", "nl")
    store = (tmp_path / "default-secrets").resolve()
    folders = nl["settings_key_refused_git"].format(store=literal(store), work_tree=literal(tmp_path.resolve()))
    assert (choice, note) == ("parser", nl["settings_service_refused"].format(why=folders)) and path.read_bytes() == before
    assert folders.startswith(f"De beveiligde opslag van de sleutels ({literal(store)}) ligt binnen een map met versiebeheer")
    assert not store.exists()


SERVICE_BOXES = {"azure_openai": ("azure_openai_endpoint", "azure_openai_deployment"),
                 "foundry": ("foundry_resource", "foundry_base_url", "foundry_deployment")}     # the fields of each block, in order


def typed(value: str, **texts) -> list[str]:
    """The texts of the fields of the service's block, in their order on the tab: those of SERVICE_FIELDS unless given."""
    return [texts.get(field, SERVICE_FIELDS[value].get(field) or "") for field in SERVICE_BOXES[value]]


def stored_line(strings: dict[str, str]) -> str:
    """The line of a key that the real store of the tests holds: DPAPI on Windows, else plain files, as the conftest has no keyring."""
    return strings["settings_ai_key:stored" if sys.platform.startswith("win") else "settings_ai_key:stored_plain"]


@pytest.mark.parametrize("value", SERVICES)
def test_the_key_is_typed_once_kept_in_the_store_and_never_shown_written_or_logged(tmp_path, madeup_out, key_log, caplog, value):
    """The owner's decision of 26 November: each service's key is typed once on the tab, in a box that does not show it. The block's
    named save writes the fields into the settings file through the tab's own save and the key into the secrets store of this PC,
    the store of the Microsoft sign-in, and empties the box; the line under the box says only whether a key is stored. A save with
    the box empty keeps the key, and "Sleutel verwijderen" removes it. A key is in the store before the page is built and before each
    step, so that a page that put it anywhere would fail here (the review's keys-4): in the whole configuration of the page, in what
    a handler gives back, in the page's log at any level, in the settings file, or in the environment of the process."""
    gr = import_gradio()
    first, second = "made-up-key-first-0123", "made-up-key-second-4567"
    keep_key(tmp_path, value, first)                                 # stored before the page is built
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True)
    nl, en = STRINGS["nl"], STRINGS["en"]
    save, remove = handler(page, f"save_{value}"), handler(page, f"remove_{value}_key")
    store = SecretStore(tmp_path / "default-secrets")
    shown = [handler(page, "services_opened")("nl")]
    lines = [stored_line(nl) if service == value else nl["settings_ai_key:none"] for service in SERVICES]
    assert shown[0] == ("", "", "", "", "", *lines)
    assert (nl["settings_ai_key:none"], nl["settings_ai_key:stored"]) == (
        "Er is geen sleutel opgeslagen.", "Er is een sleutel opgeslagen in de beveiligde opslag van deze pc.")
    before = held(path)
    shown.append(save(*typed(value), f" {second} \n", "nl"))
    assert shown[-1] == ("", stored_line(nl), nl["settings_ai_saved_untested"].format(choice=nl["settings_ai_reader"]))
    assert store.get(SERVICE_SECRET[value]) == second and held(path) == before | SERVICE_FIELDS[value]
    shown += [handler(page, "services_opened")("en"), handler(page, "ai_relabel")("en", None)]
    assert stored_line(en) in shown[-1] and stored_line(en) in shown[-2]
    assert [shown[-2][index] for index, field in enumerate(SERVICE_BOXES["azure_openai"] + SERVICE_BOXES["foundry"])
            if field in SERVICE_FIELDS[value]] == list(SERVICE_FIELDS[value].values())
    shown.append(save(*typed(value), "", "en"))                   # the box empty: the key stays
    assert shown[-1] == ("", stored_line(en), en["settings_ai_saved_untested"].format(choice=en["settings_ai_reader"]))
    assert store.get(SERVICE_SECRET[value]) == second
    config = json.dumps(page.get_config_file(), default=str)
    shown.append(remove("nl"))
    assert shown[-1] == (nl["settings_ai_key:none"], nl["settings_ai_key_removed"], SAME, SAME, SAME)
    assert store.get(SERVICE_SECRET[value]) is None and held(path)["reader"] == "parser"
    shown.append(remove("nl"))
    assert shown[-1][:2] == (nl["settings_ai_key:none"], nl["settings_ai_key:none"])
    assert caplog.records                                            # the log was taken at every level
    for key in (first, second):
        assert key not in path.read_text(encoding="utf-8") + repr(shown) + caplog.text + config
        assert not [name for name, text in os.environ.items() if key in text]
    [box] = [block for block in page.blocks.values() if isinstance(block, gr.Textbox) and block.elem_id == f"settings-{value}-key"]
    assert (box.type, box.value, box.label) == ("password", "", nl["settings_ai_field:key"])
    attributes = box.get_config()["html_attributes"]              # the review's keys-5: no browser offers to remember the key
    assert (attributes["autocomplete"], attributes["spellcheck"], attributes["autocorrect"], attributes["autocapitalize"]) == (
        "new-password", False, "off", "off")


def test_the_page_script_asks_the_browser_not_to_remember_a_key():
    """The review's code-1: the page library (Gradio 6.31) renders a password box with an empty autocomplete and does not apply the
    one of html_attributes, so the page's load script sets autocomplete "new-password" on the input of each key box, chosen by its
    elem_id, at the load and again whenever the page renders anew, as it does its other marks."""
    from aid.review import look
    script = look.PAGE_JS
    boxes = "#settings-azure_openai-key input, #settings-foundry-key input"
    assert f"document.querySelectorAll('{boxes}')" in script
    assert "box.setAttribute('autocomplete', 'new-password')" in script
    assert "\n  keys();\n" in script and "new MutationObserver(() => { language(); answers(); copies(); keys(); named(); })" in script
    assert [f"settings-{value}-key" for value in SERVICES] == ["settings-azure_openai-key", "settings-foundry-key"]


@pytest.mark.parametrize("value", SERVICES)
def test_a_look_at_the_keys_makes_no_store_and_only_a_save_of_a_key_does(tmp_path, madeup_out, key_log, monkeypatch, value):
    """The review's page-miss-1: the line of a key is shown without making the secrets store of this PC, so that a page that loads
    makes no folder under %LOCALAPPDATA% before a sign-in or a key: the page loading, the language switch, a removal of a key that
    is not there, the choice of the service and a save of its block without a key leave default_secrets_dir() absent (the
    conftest's folder here); a save with a key makes the store, and the line then reads it."""
    answering(monkeypatch)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, **SERVICE_FIELDS[value])
    folder, nl = tmp_path / "default-secrets", STRINGS["nl"]
    none = nl["settings_ai_key:none"]
    assert handler(page, "services_opened")("nl")[-2:] == (none, none)
    relabelled = handler(page, "ai_relabel")("en", None)
    assert STRINGS["en"]["settings_ai_key:none"] in relabelled
    assert handler(page, f"remove_{value}_key")("nl")[:2] == (none, none)
    assert handler(page, "save_reader")(value, "nl")[0] == "parser"                 # refused: no key
    assert handler(page, f"save_{value}")(*typed(value), "", "nl")[1] == none       # the fields alone
    by_hand(path, reader=value)
    assert handler(page, f"save_{value}")(*typed(value), "", "nl")[0] == ""         # the service reads: its test, without a key
    assert not folder.exists()
    assert handler(page, f"save_{value}")(*typed(value), SERVICE_KEY, "nl")[1] == stored_line(nl)
    assert folder.is_dir() and handler(page, "services_opened")("nl")[-2:].count(stored_line(nl)) == 1


@pytest.mark.parametrize("value", SERVICES)
def test_removing_the_key_of_the_service_that_reads_puts_the_parser_back(tmp_path, madeup_out, key_log, value):
    """The runner reads the key when it builds its reader and keeps it until it builds the reader again, and a runner started without
    the key is refused. So "Sleutel verwijderen" of the service that reads now also writes the parser as the reader, which the runner
    takes at its next pass, and the tab says so; the key of the other service and a reader that is not this service stay."""
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, reader=value, **SERVICE_FIELDS[value])
    other = "foundry" if value == "azure_openai" else "azure_openai"
    keep_key(tmp_path, value)
    store = keep_key(tmp_path, other)
    nl = STRINGS["nl"]
    assert handler(page, f"remove_{value}_key")("nl") == (nl["settings_ai_key:none"], nl["settings_ai_key_removed_reader"], "parser",
                                                          nl["reader_state:parser"], "")      # the answer of the choice is emptied
    assert nl["settings_ai_key_removed_reader"] == ("Sleutel verwijderd. De assistent las met deze dienst en leest vanaf de volgende "
                                                    "ronde zonder AI.")
    assert held(path)["reader"] == "parser" and store.get(SERVICE_SECRET[other]) == SERVICE_KEY
    by_hand(path, reader=other)
    keep_key(tmp_path, value)
    assert handler(page, f"remove_{value}_key")("nl") == (nl["settings_ai_key:none"], nl["settings_ai_key_removed"], SAME, SAME, SAME)
    assert held(path)["reader"] == other and store.get(SERVICE_SECRET[other]) == SERVICE_KEY


@pytest.mark.parametrize("value", SERVICES)
def test_removing_the_key_of_the_service_that_reads_writes_the_parser_first_and_a_refused_write_removes_nothing(tmp_path, madeup_out, key_log,
                                                                                                                monkeypatch, value):
    """The review's keys-miss-1. While the service reads, "Sleutel verwijderen" writes the parser first and removes the key only once
    that write succeeded, so that the file never names a service whose key is gone. A write that is refused (the file held by another
    program, or a file that cannot be read) removes nothing: the key stays, the file still names the service, and the note says
    plainly that nothing was removed and why, in both languages."""
    store = shared_store(monkeypatch, value, OLD_KEY)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, reader=value, **SERVICE_FIELDS[value])
    deleted = []
    monkeypatch.setattr(store, "delete", lambda name: (deleted.append((name, held(path)["reader"])), store.pop(name, None)))
    real = update_settings_file

    def failing(file, values):                                      # the file is read, then its write fails
        values(load_settings(file))
        raise PermissionError("made-up: the file is open in another program")
    monkeypatch.setattr("aid.review.page.update_settings_file", failing)
    before = path.read_bytes()
    for language in ("nl", "en"):
        words = STRINGS[language]
        kept = handler(page, f"remove_{value}_key")(language)
        why = words["settings_failed"].format(code="PermissionError")
        assert kept[1:] == (words["settings_ai_key_kept"].format(service=words[f"settings_reader:{value}"], why=why), SAME, SAME, SAME)
        assert kept[0] in (SAME, words["settings_ai_key:stored"])
        assert store == {SERVICE_SECRET[value]: OLD_KEY} and deleted == [] and path.read_bytes() == before
    assert STRINGS["nl"]["settings_ai_key_kept"] == ("Er is niets verwijderd: {service} leest nog met deze sleutel, en de instellingen "
                                                     "konden niet worden gewijzigd. {why}")
    assert STRINGS["en"]["settings_ai_key_kept"] == "Nothing was removed: {service} still reads with this key, and the settings could not be changed. {why}"
    monkeypatch.setattr("aid.review.page.update_settings_file", real)
    removed = handler(page, f"remove_{value}_key")("nl")
    assert removed[1:3] == (STRINGS["nl"]["settings_ai_key_removed_reader"], "parser") and removed[4] == ""
    assert deleted == [(SERVICE_SECRET[value], "parser")] and store == {} and held(path)["reader"] == "parser"    # written first


@pytest.mark.parametrize("value", SERVICES)
def test_a_key_that_cannot_be_removed_after_the_parser_was_written_is_said_with_the_parser(tmp_path, madeup_out, key_log, monkeypatch,
                                                                                         value):
    """The review's p2-3: while the service reads, "Sleutel verwijderen" writes the parser first; when the removal of the key then
    fails, the note says before the failure that the assistant reads without AI from its next pass and that the key is still stored,
    in both languages, and the choice, its line and its answer follow the parser written."""

    from aid.connections.secrets import StoreRefused
    from aid.review.page import _refusal_text
    refusal = StoreRefused("made-up: the store lies inside a git work tree", directory=tmp_path / "store", work_tree=tmp_path)

    class Stuck(FakeStore):
        failure: Exception = PermissionError("made-up: the store's file is open in another program")

        def delete(self, name: str) -> None:
            raise self.failure
    stuck = Stuck({SERVICE_SECRET[value]: OLD_KEY})
    monkeypatch.setattr("aid.review.page._keys", lambda made_only=False: stuck)
    for failure in (stuck.failure, refusal):                           # the file of the store held open; a store the PC refuses (F2)
        stuck.failure = failure
        for language in ("nl", "en"):
            path, page, accounts = tab(tmp_path / f"{language}-{type(failure).__name__}", madeup_out, test_mode=True, reader=value,
                                       **SERVICE_FIELDS[value])
            words = STRINGS[language]
            line, note, choice, reading, answer = handler(page, f"remove_{value}_key")(language)
            said = (_refusal_text(failure, words, "settings_key_refused") if isinstance(failure, StoreRefused)
                    else words["settings_failed"].format(code="PermissionError"))
            assert note == words["settings_ai_key_still_stored"] + " " + said and note.startswith(words["settings_ai_key_still_stored"])
            assert (line, choice, reading, answer) == (SAME, "parser", words["reader_state:parser"], "")
            assert held(path)["reader"] == "parser" and stuck == {SERVICE_SECRET[value]: OLD_KEY}
    assert STRINGS["nl"]["settings_ai_key_still_stored"] == ("De assistent leest vanaf de volgende ronde zonder AI, maar de sleutel staat "
                                                             "nog in de beveiligde opslag van deze pc.")
    assert STRINGS["en"]["settings_ai_key_still_stored"] == ("The assistant reads without AI from its next pass, but the key is still in "
                                                             "the protected store of this PC.")


def test_a_save_of_a_service_refuses_an_address_or_a_key_in_another_form_and_a_refused_store_and_keeps_nothing(tmp_path, madeup_out, key_log):
    """An address in another form than the reader takes, both Foundry addresses, and a key with a space, a line end or a character
    that is no printable ASCII (the review's keys-6) are refused at the save by the field and the form it needs, before anything is
    sent, kept or written; a store of the keys that the PC refuses is said with its folders, and the fields are not written either.
    The box is emptied whatever the save gives, so a refusal of anything else than the key says that the key typed was not saved
    and must be typed again (the review's keys-3)."""
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True)
    nl, en = STRINGS["nl"], STRINGS["en"]
    before = path.read_bytes()
    retype = " " + nl["settings_ai_key_retype"]
    assert nl["settings_ai_key_retype"] == "De getypte sleutel is niet opgeslagen; typ hem opnieuw."

    def said(value: str, why: str, strings=nl, **more) -> str:
        return strings["settings_service_refused"].format(why=strings[f"service_why:{why}"].format(
            service=strings[f"settings_reader:{value}"], save=strings[f"settings_ai_save:{value}"], **more))
    form = handler(page, "save_azure_openai")("http://made-up.openai.azure.com", "dep", SERVICE_KEY, "nl")
    assert form == ("", SAME, said("azure_openai", "endpoint_form", field=nl["settings_ai_field:azure_openai_endpoint"],
                                   example="https://<resource>.openai.azure.com") + retype)
    both = handler(page, "save_foundry")("made-up-resource", "https://made-up.services.ai.azure.com/anthropic", "dep", SERVICE_KEY, "nl")
    assert both == ("", SAME, said("foundry", "both", field=nl["settings_ai_field:foundry_resource"],
                                   other=nl["settings_ai_field:foundry_base_url"]) + retype)
    assert said("azure_openai", "endpoint_form", field=nl["settings_ai_field:azure_openai_endpoint"], example="https://<resource>.openai.azure.com") == (
        "Niet opgeslagen: het veld \"Endpoint van de resource\" bij Azure OpenAI (verzonnen documenten) neemt alleen het adres van de "
        "resource bij Microsoft, `https://<resource>.openai.azure.com` of `https://<resource>.services.ai.azure.com`, zonder pad, vraag, "
        "poort of gebruikersnaam. Toont Azure een adres op cognitiveservices.azure.com, typ dan `https://<resource>.openai.azure.com` "
        "met dezelfde naam van de resource. Verbeter het veld en druk op Azure OpenAI opslaan.")
    path_too = handler(page, "save_azure_openai")("https://made-up.openai.azure.com/openai/deployments/dep", "dep", "", "en")
    assert path_too[2] == said("azure_openai", "endpoint_form", strings=en, field=en["settings_ai_field:azure_openai_endpoint"],
                               example="https://<resource>.openai.azure.com")
    assert en["service_why:endpoint_form"] == (
        "the field \"{field}\" under {service} takes only the address of the resource at Microsoft, `https://<resource>.openai.azure.com` "
        "or `https://<resource>.services.ai.azure.com`, without a path, a query, a port or a user name. If Azure shows an address on "
        "cognitiveservices.azure.com, type `https://<resource>.openai.azure.com` with the same name of the resource. Correct the field "
        "and press {save}.")
    address = handler(page, "save_foundry")("", "made-up.services.ai.azure.com/anthropic", "dep", "", "nl")
    assert address[2] == said("foundry", "form", field=nl["settings_ai_field:foundry_base_url"],
                              example="https://<resource>.services.ai.azure.com/anthropic")          # no key typed: nothing to type again
    for key in ("made-up key", "made-up-key\nsecond-line", "made-up-k\u00e9y", "made-up-key\x07", "made-up\tkey"):
        refused = handler(page, "save_azure_openai")(*typed("azure_openai"), f" {key} ", "nl")
        assert refused == ("", SAME, said("azure_openai", "key_form", field=nl["settings_ai_field:key"])), repr(key)
    assert said("azure_openai", "key_form", field=nl["settings_ai_field:key"]) == (
        "Niet opgeslagen: de sleutel in het veld \"Sleutel\" bij Azure OpenAI (verzonnen documenten) mag geen spatie, regeleinde of "
        "ander teken bevatten dan letters, cijfers en leestekens zonder accent: typ hem opnieuw en druk op Azure OpenAI opslaan.")
    english = handler(page, "save_foundry")(*typed("foundry"), "made-up key", "en")[2]
    assert english == said("foundry", "key_form", strings=en, field=en["settings_ai_field:key"]) and "\"Key\"" in english
    assert path.read_bytes() == before and not (tmp_path / "default-secrets").exists()
    (tmp_path / ".git").mkdir()
    refused = handler(page, "save_azure_openai")(*typed("azure_openai"), SERVICE_KEY, "nl")
    store = (tmp_path / "default-secrets").resolve()
    folders = nl["settings_key_refused_git"].format(store=literal(store), work_tree=literal(tmp_path.resolve()))
    assert refused == ("", SAME, nl["settings_service_refused"].format(why=folders) + retype) and path.read_bytes() == before
    assert handler(page, "services_opened")("nl")[-2:] == (folders, folders) and not store.exists()


class FakeStore(dict):
    """The secrets store of this PC in the tests of a save: its get, set and delete over a dict, which the page (_keys) and the
    runner (KeyLook) share."""

    def set(self, name: str, value: str) -> None:
        self[name] = value

    def delete(self, name: str) -> None:
        self.pop(name, None)


def shared_store(monkeypatch, value: str | None = None, key: str | None = None) -> FakeStore:
    store = FakeStore({SERVICE_SECRET[value]: key} if value is not None and key is not None else {})
    monkeypatch.setattr("aid.review.page._keys", lambda made_only=False: store)
    monkeypatch.setattr("aid.runner.KeyLook", lambda directory: store)
    return store


@pytest.mark.parametrize("value", SERVICES)
def test_a_key_only_save_while_the_service_reads_is_tested_and_taken_by_the_runner_at_its_next_pass(tmp_path, madeup_out, key_log, monkeypatch,
                                                                                                    value):
    """The review's keys-1: the runner takes a changed settings file at its next pass, but a key lives in the store, not in the file.
    While the service reads, a save of its block works as its choice does: the test message goes out first, through settings_client
    as the runner calls it, of the new fields and the key typed, but without the unseen cases (the key is kept only once the service
    answered), and when only the key
    changed, the settings file gets a new modification time, so that the runner builds its reader again, with the new key."""
    from aid.runner import _Loop, build_deps
    made = answering(monkeypatch)
    built = guards(monkeypatch)
    store = shared_store(monkeypatch, value, OLD_KEY)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, reader=value, **SERVICE_FIELDS[value])
    (tmp_path / "cases").mkdir(exist_ok=True)
    deps = build_deps(load_settings(path), {})
    loop = _Loop(deps, path, lambda held: build_deps(held, {}))
    assert [client.given["api_key"] for client in made] == [OLD_KEY]
    before, modified = path.read_bytes(), path.stat().st_mtime_ns
    nl = STRINGS["nl"]
    saved = handler(page, f"save_{value}")(*typed(value), f" {NEW_KEY} ", "nl")
    assert saved == ("", nl["settings_ai_key:stored"], nl["settings_ai_saved_tested"])
    assert nl["settings_ai_saved_tested"] == "Opgeslagen en getest. De assistent gebruikt dit vanaf de volgende ronde, binnen een minuut."
    tested = made[-1]
    assert tested.given["api_key"] == NEW_KEY and [req.user_text for req in tested.requests] == ["Answer with the word OK only."]
    assert store == {SERVICE_SECRET[value]: NEW_KEY} and path.read_bytes() == before and path.stat().st_mtime_ns != modified
    loop.reload()                                                   # the runner's next pass
    assert loop.deps is not deps and made[-1].given["api_key"] == NEW_KEY and len(made) == 3
    assert not (tmp_path / "cases" / "runner.log").exists()
    # the review's p2-1: the save's test leaves the unseen cases out, and only the runner's reader takes them
    assert built == [(value, None, True), (value, "Answer with the word OK only.", False), (value, None, True)]


@pytest.mark.parametrize("value", SERVICES)
def test_a_key_only_save_whose_file_time_cannot_be_moved_says_when_the_new_key_is_used(tmp_path, madeup_out, key_log, monkeypatch, value):
    """The review's code-miss-1: a save that changes only the key moves the time of the settings file, so that the runner builds its
    reader again (_touched). When that time cannot be moved, the runner keeps the key it read, so the note says, in a sentence of its
    own in both languages, that the new key is used after the next start of the aid, or after choosing the parser and the service
    again, instead of "binnen een minuut"; the key is kept and the file is left as it was."""
    from aid.runner import _Loop, build_deps
    made = answering(monkeypatch)
    store = shared_store(monkeypatch, value, OLD_KEY)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, reader=value, **SERVICE_FIELDS[value])
    (tmp_path / "cases").mkdir(exist_ok=True)
    loop = _Loop(build_deps(load_settings(path), {}), path, lambda settings: build_deps(settings, {}))
    reading, before, modified = loop.deps, path.read_bytes(), path.stat().st_mtime_ns

    def held_open(*args, **kwargs):
        raise PermissionError("made-up: the settings file is open in another program")
    monkeypatch.setattr("aid.review.page.os.utime", held_open)
    for language, key in (("nl", NEW_KEY), ("en", OLD_KEY)):
        words = STRINGS[language]
        saved = handler(page, f"save_{value}")(*typed(value), key, language)
        later = words["settings_ai_saved_tested_later"].format(parser=words["settings_reader:parser"], choice=words["settings_ai_reader"])
        assert saved == ("", words["settings_ai_key:stored"], later) and store == {SERVICE_SECRET[value]: key}
        assert path.read_bytes() == before and path.stat().st_mtime_ns == modified
    loop.reload()
    assert loop.deps is reading                                      # the runner keeps the key it read, as the note says
    assert STRINGS["nl"]["settings_ai_saved_tested_later"].format(parser="zonder AI (parser)", choice="Documenten lezen met") == (
        "Opgeslagen en getest. De assistent gebruikt de nieuwe sleutel pas na de volgende start van de assistent, of nadat u onder "
        "Documenten lezen met eerst \"zonder AI (parser)\" en daarna deze dienst weer hebt gekozen.")
    assert STRINGS["en"]["settings_ai_saved_tested_later"].format(parser="without AI (parser)", choice="Read documents with") == (
        "Saved and tested. The assistant uses the new key only after its next start, or after you have chosen \"without AI (parser)\" "
        "and then this service again under Read documents with.")


@pytest.mark.parametrize("value", SERVICES)
def test_the_runner_takes_each_save_of_the_tab_at_its_next_pass_and_a_fresh_start_is_not_refused(tmp_path, madeup_out, key_log, monkeypatch, value):
    """The review's page-5, through the runner's own reload: _Loop with the settings file, which builds its Deps again of a changed
    file as a start builds them (build_deps), one store of the keys that the page and the runner share, and a client in the place of
    the service's. A service chosen on the tab while the runner reads with the parser: after the runner's next pass it reads through
    the service, with the fields of the tab and the key of the store. A required field emptied at a save while the service reads:
    refused at the save, nothing written, and the runner reads on as it did. A changed deployment that answers the test: after the
    next pass the runner reads with it. After each of these saves, and after the switch of the test mode put the parser back, a fresh
    start of the runner on the file is not refused, and the runner's log holds no refusal."""
    from aid.readers import stand_in
    from aid.runner import _Loop, build_deps
    made = answering(monkeypatch)
    store = shared_store(monkeypatch, value, OLD_KEY)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, **SERVICE_FIELDS[value])
    (tmp_path / "cases").mkdir(exist_ok=True)
    loop = _Loop(build_deps(load_settings(path), {}), path, lambda settings: build_deps(settings, {}))
    nl = STRINGS["nl"]
    service, save = nl[f"settings_reader:{value}"], nl[f"settings_ai_save:{value}"]

    def started():
        """The Deps of a fresh start of the runner on the file as it is now (main: build_deps of load_settings), refused or not."""
        return build_deps(load_settings(path), {})

    def through_the_service(deps, deployment: str) -> bool:
        """Whether the Deps read through the service, with the deployment and the key of the store, and decide without a model."""
        return (deps.reader.__name__ == "reader" and isinstance(deps.decider, stand_in.MadeUpDecider)
                and (made[-1].given["deployment"], made[-1].given["api_key"]) == (deployment, OLD_KEY))
    assert loop.deps.reader.__name__ == "read_with_parser" and started().reader.__name__ == "read_with_parser" and made == []
    choice, _ = handler(page, "save_reader")(value, "nl")                    # chosen on the tab, while the runner reads with the parser
    assert (choice, held(path)["reader"], len(made)) == (value, value, 1)    # after its test, through the client of the service
    loop.reload()                                                            # the runner's next pass
    assert through_the_service(loop.deps, "dep") and len(made) == 2
    assert through_the_service(started(), "dep")
    reading, before = loop.deps, path.read_bytes()
    emptied = handler(page, f"save_{value}")(*typed(value, **{f"{value}_deployment": ""}), "", "nl")
    assert emptied == ("", SAME, nl["settings_service_refused"].format(why=nl["service_why:missing"].format(
        service=service, save=save, field=nl[f"settings_ai_field:{value}_deployment"])))
    assert path.read_bytes() == before and len(made) == 3
    loop.reload()
    assert loop.deps is reading and through_the_service(started(), "dep")
    saved = handler(page, f"save_{value}")(*typed(value, **{f"{value}_deployment": "dep2"}), "", "nl")
    assert saved == ("", nl["settings_ai_key:stored"], nl["settings_ai_saved_tested"]) and held(path)[f"{value}_deployment"] == "dep2"
    assert made[-1].given["deployment"] == "dep2"                           # the test, with the new deployment
    loop.reload()
    assert loop.deps is not reading and through_the_service(loop.deps, "dep2") and through_the_service(started(), "dep2")
    off = named(SWITCHED, handler(page, "test_mode_saved")(False, True, "nl"))
    assert off["note"] == nl["tryout_saved_reader"].format(service=service) and held(path)["reader"] == "parser"
    loop.reload()
    assert loop.deps.reader.__name__ == "read_with_parser" and started().reader.__name__ == "read_with_parser"
    assert store == {SERVICE_SECRET[value]: OLD_KEY} and not (tmp_path / "cases" / "runner.log").exists()


@pytest.mark.parametrize("value", SERVICES)
def test_a_save_whose_test_fails_while_the_service_reads_keeps_the_key_and_the_fields(tmp_path, madeup_out, key_log, monkeypatch, value):
    """A save of the block of the service that reads whose test the service does not answer, or that the reader refuses, keeps
    nothing and writes nothing: the runner reads on with the key and the fields that work, and the note says why, in the sentences of
    the choice, and that the key typed must be typed again."""
    from aid.readers import azure_client
    made = answering(monkeypatch, azure_client.AzureKeyRefused("made-up detail of the service", 401))
    store = shared_store(monkeypatch, value, OLD_KEY)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, reader=value, **SERVICE_FIELDS[value])
    before, nl = path.read_bytes(), STRINGS["nl"]
    service, save = nl[f"settings_reader:{value}"], nl[f"settings_ai_save:{value}"]
    failed = handler(page, f"save_{value}")(*typed(value, **{f"{value}_deployment": "dep2"}), NEW_KEY, "nl")
    hint = nl["service_hint:key"].format(service=service, field=nl["settings_ai_field:key"], save=save)
    assert failed == ("", SAME, nl["settings_service_failed"].format(service=service, cause="code 401", hint=hint) + " "
                      + nl["settings_ai_key_retype"])
    assert [client.given["api_key"] for client in made] == [NEW_KEY] and made[0].given["deployment"] == "dep2"
    assert store == {SERVICE_SECRET[value]: OLD_KEY} and path.read_bytes() == before
    emptied = handler(page, f"save_{value}")(*typed(value, **{f"{value}_deployment": ""}), "", "nl")      # the reader refuses it
    assert emptied[2] == nl["settings_service_refused"].format(why=nl["service_why:missing"].format(
        service=service, save=save, field=nl["settings_ai_field:" + f"{value}_deployment"]))
    assert store == {SERVICE_SECRET[value]: OLD_KEY} and path.read_bytes() == before and len(made) == 1


@pytest.mark.parametrize("value", SERVICES)
def test_a_save_while_the_service_does_not_read_sends_nothing_and_a_failed_write_puts_the_old_key_back(tmp_path, madeup_out, key_log, monkeypatch,
                                                                                                       value):
    """While another reader reads, a save of a service's block keeps the key and writes the fields without a test: nothing is sent,
    and the note says that the service is tested when it is chosen. When the write of the fields fails after the key was kept, the
    key that was there before is put back, or the key is removed when there was none, and the note says that the save failed."""
    made = answering(monkeypatch)
    store = shared_store(monkeypatch)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True)
    nl = STRINGS["nl"]
    saved = handler(page, f"save_{value}")(*typed(value), NEW_KEY, "nl")
    assert saved == ("", nl["settings_ai_key:stored"], nl["settings_ai_saved_untested"].format(choice=nl["settings_ai_reader"]))
    assert nl["settings_ai_saved_untested"].format(choice=nl["settings_ai_reader"]) == (
        "Opgeslagen. De dienst wordt getest zodra u hem kiest onder Documenten lezen met.")
    assert made == [] and store == {SERVICE_SECRET[value]: NEW_KEY} and held(path)["reader"] == "parser"
    assert {field: held(path)[field] for field in SERVICE_FIELDS[value]} == SERVICE_FIELDS[value]

    def failing(file, values):                                      # the file is read, then its write fails
        values(load_settings(file))
        raise PermissionError("made-up: the file is open in another program")
    monkeypatch.setattr("aid.review.page.update_settings_file", failing)
    before = path.read_bytes()
    for held_before in ({SERVICE_SECRET[value]: OLD_KEY}, {}):
        store.clear()
        store.update(held_before)
        failed = handler(page, f"save_{value}")(*typed(value, **{f"{value}_deployment": "dep2"}), NEW_KEY, "nl")
        assert failed[2] == nl["settings_failed"].format(code="PermissionError") + " " + nl["settings_ai_key_retype"]
        assert store == held_before and path.read_bytes() == before and made == []
    # the review's code-4: the undo itself fails as well, so the store holds the key typed: the note says so, in place of asking for
    # the key to be typed again, and the line of the key says what the store holds

    class Stuck(FakeStore):
        """A store that keeps the key typed but can neither put the one before back nor remove it again."""

        def set(self, name: str, key: str) -> None:
            if key != NEW_KEY:
                raise PermissionError("made-up: the store's file is open in another program")
            super().set(name, key)

        def delete(self, name: str) -> None:
            raise PermissionError("made-up: the store's file is open in another program")
    for held_before in ({SERVICE_SECRET[value]: OLD_KEY}, {}):
        stuck = Stuck(held_before)
        monkeypatch.setattr("aid.review.page._keys", lambda made_only=False: stuck)
        for language in ("nl", "en"):
            words = STRINGS[language]
            failed = handler(page, f"save_{value}")(*typed(value, **{f"{value}_deployment": "dep2"}), NEW_KEY, language)
            assert failed == ("", words["settings_ai_key:stored"],
                              words["settings_failed"].format(code="PermissionError") + " " + words["settings_ai_key_not_undone"])
            assert words["settings_ai_key_retype"] not in failed[2] and stuck == {SERVICE_SECRET[value]: NEW_KEY}
            assert path.read_bytes() == before
            stuck.clear()
            stuck.update(held_before)
    assert STRINGS["nl"]["settings_ai_key_not_undone"] == ("De opslag van de sleutel kon niet worden teruggedraaid: de beveiligde "
                                                           "opslag van deze pc houdt nu de getypte sleutel.")
    assert STRINGS["en"]["settings_ai_key_not_undone"] == ("Keeping the key could not be undone: the protected store of this PC now "
                                                           "holds the key typed.")


# Another address of each service than SERVICE_FIELDS gives, on Microsoft's host, for a save that changes the address.
OTHER_ADDRESS = {"azure_openai": {"azure_openai_endpoint": "https://made-up-other.openai.azure.com"},
                 "foundry": {"foundry_resource": "made-up-other"}}


@pytest.mark.parametrize("value", SERVICES)
@pytest.mark.parametrize("reading", [True, False], ids=["while-it-reads", "while-another-reads"])
def test_a_save_with_a_new_address_and_no_key_typed_asks_for_the_key_and_sends_nothing(tmp_path, madeup_out, key_log, monkeypatch, value,
                                                                                       reading):
    """The gate's K2: a save that changes the address or the resource of a service while a key is stored, with the key box empty,
    does not send the stored key to the new address. It sends nothing, keeps and writes nothing, and asks for the key to be typed
    again, in a whole sentence that says why. With the key typed the save works as before, and a save that keeps the address takes
    the stored key as before."""
    made = answering(monkeypatch)
    store = shared_store(monkeypatch, value, OLD_KEY)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, reader=value if reading else "parser", **SERVICE_FIELDS[value])
    before = path.read_bytes()
    for language in ("nl", "en"):
        words = STRINGS[language]
        asked = handler(page, f"save_{value}")(*typed(value, **OTHER_ADDRESS[value]), "", language)
        assert asked == ("", SAME, words["settings_ai_key_new_address"].format(
            service=words[f"settings_reader:{value}"], field=words["settings_ai_field:key"], save=words[f"settings_ai_save:{value}"]))
    assert made == [] and store == {SERVICE_SECRET[value]: OLD_KEY} and path.read_bytes() == before
    assert STRINGS["nl"]["settings_ai_key_new_address"].format(service="Azure OpenAI (verzonnen documenten)", field="Sleutel",
                                                               save="Azure OpenAI opslaan") == (
        "Niet opgeslagen: het adres van Azure OpenAI (verzonnen documenten) is gewijzigd, en de opgeslagen sleutel gaat niet vanzelf "
        "naar een nieuw adres. Typ de sleutel voor dit adres in het veld \"Sleutel\" en druk opnieuw op Azure OpenAI opslaan.")
    assert STRINGS["en"]["settings_ai_key_new_address"].format(service="Azure OpenAI (made-up documents)", field="Key",
                                                               save="Save Azure OpenAI") == (
        "Not saved: the address of Azure OpenAI (made-up documents) has changed, and the stored key does not go to a new address on "
        "its own. Type the key for this address into the field \"Key\" and press Save Azure OpenAI again.")
    kept = handler(page, f"save_{value}")(*typed(value, **{f"{value}_deployment": "dep2"}), "", "nl")      # the same address
    assert kept[2] == STRINGS["nl"]["settings_ai_saved_tested" if reading else "settings_ai_saved_untested"].format(
        choice=STRINGS["nl"]["settings_ai_reader"])
    assert [client.given["api_key"] for client in made] == ([OLD_KEY] if reading else [])
    retyped = handler(page, f"save_{value}")(*typed(value, **OTHER_ADDRESS[value]), NEW_KEY, "nl")
    assert retyped[2] == STRINGS["nl"]["settings_ai_saved_tested" if reading else "settings_ai_saved_untested"].format(
        choice=STRINGS["nl"]["settings_ai_reader"])
    assert [client.given["api_key"] for client in made] == ([OLD_KEY, NEW_KEY] if reading else [])
    assert store == {SERVICE_SECRET[value]: NEW_KEY} and all(held(path)[field] == text for field, text in OTHER_ADDRESS[value].items())


@pytest.mark.parametrize("value, texts, kind, field", [
    ("azure_openai", {"azure_openai_endpoint": "https://attacker.example.com"}, "endpoint_form", "azure_openai_endpoint"),
    ("azure_openai", {"azure_openai_endpoint": "https://user:pw@made-up.openai.azure.com"}, "endpoint_form", "azure_openai_endpoint"),
    ("foundry", {"foundry_resource": "", "foundry_base_url": "https://elsewhere.example.com/anthropic"}, "form", "foundry_base_url"),
    ("foundry", {"foundry_resource": "", "foundry_base_url": "https://user:pw@made-up.services.ai.azure.com/anthropic"}, "form",
     "foundry_base_url"),
    ("foundry", {"foundry_resource": "evil.example?"}, "resource_form", "foundry_resource"),
    ("foundry", {"foundry_resource": "user@evil.example?x="}, "resource_form", "foundry_resource"),
])
def test_a_save_of_an_address_on_another_host_or_with_a_user_is_refused_before_anything_is_sent(tmp_path, madeup_out, key_log, monkeypatch,
                                                                                                 value, texts, kind, field):
    """The gate's K1 and K2: an address of a service must be on Microsoft's own host of that service, with no user name or
    password in it, and a Foundry resource is a bare name. Another one is refused at the save by its field, while the service
    reads and while it does not, before anything is sent, kept or written."""
    made = answering(monkeypatch)
    store = shared_store(monkeypatch, value, OLD_KEY)
    for reader in (value, "parser"):
        path, page, accounts = tab(tmp_path / reader, madeup_out, test_mode=True, reader=reader, **SERVICE_FIELDS[value])
        before, nl = path.read_bytes(), STRINGS["nl"]
        refused = handler(page, f"save_{value}")(*typed(value, **texts), NEW_KEY, "nl")
        more = {"other": nl["settings_ai_field:foundry_base_url"]} if kind == "resource_form" else {
            "example": "https://<resource>.openai.azure.com" if value == "azure_openai" else "https://<resource>.services.ai.azure.com/anthropic"}
        why = nl["service_why:" + kind].format(service=nl[f"settings_reader:{value}"], save=nl[f"settings_ai_save:{value}"],
                                               field=nl[f"settings_ai_field:{field}"], **more)
        assert refused == ("", SAME, nl["settings_service_refused"].format(why=why) + " " + nl["settings_ai_key_retype"])
        assert made == [] and store == {SERVICE_SECRET[value]: OLD_KEY} and path.read_bytes() == before


def test_the_handlers_that_send_or_remove_a_key_are_no_api_of_the_page(tmp_path, madeup_out):
    """The gate's K2: the saves of the two services, the removals of their keys and the choice of the reader are marked private in
    the way Gradio provides (api_visibility), so that they are not in the page's API and the Gradio client libraries do not call
    them. The page itself still has them on its buttons and its choice."""
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True)
    names = {"save_azure_openai", "save_foundry", "remove_azure_openai_key", "remove_foundry_key", "save_reader"}
    found = {f.fn.__name__: f for f in page.fns.values() if getattr(f.fn, "__name__", "") in names}
    assert set(found) == names
    assert {name: f.api_visibility for name, f in found.items()} == dict.fromkeys(names, "private")
    assert all(f.targets for f in found.values())                  # still bound to the page's own button or choice
    shown = page.get_api_info()["named_endpoints"]
    assert not [endpoint for endpoint in shown if endpoint.strip("/") in names]


@pytest.mark.skipif(sys.platform.startswith("win"), reason="on Windows the store is always DPAPI")
def test_a_key_in_a_store_that_is_not_encrypted_is_said_so_in_plain_words(tmp_path, madeup_out, key_log):
    """The gate's K4: on a PC without Windows data protection or a keyring, the store keeps the key in a plain file that only this
    user can read. The line of the key then says so, and what to do, instead of "de beveiligde opslag"."""
    store_folder = tmp_path / "default-secrets"
    store_folder.mkdir(mode=0o700)
    (store_folder / "backend").write_text("plain\n", encoding="utf-8")
    SecretStore(store_folder).set(SERVICE_SECRET["azure_openai"], SERVICE_KEY)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True)
    for language in ("nl", "en"):
        lines = handler(page, "services_opened")(language)[-2:]
        assert lines == (STRINGS[language]["settings_ai_key:stored_plain"], STRINGS[language]["settings_ai_key:none"])
    assert STRINGS["nl"]["settings_ai_key:stored_plain"] == (
        "Er is een sleutel opgeslagen op deze pc, maar niet versleuteld: deze pc heeft geen beveiligde opslag, en wie als deze "
        "gebruiker inlogt, kan de sleutel lezen. Gebruik hier alleen een sleutel voor de proef, of druk op Sleutel verwijderen.")
    assert STRINGS["en"]["settings_ai_key:stored_plain"] == (
        "A key is stored on this PC, but not encrypted: this PC has no protected store, and anyone who signs in as this user can "
        "read the key. Use only a key for the trial here, or press Remove the key.")
    assert "beveiligde opslag van deze pc" not in STRINGS["nl"]["settings_ai_key:stored_plain"]


@pytest.mark.parametrize("field, value, label", [("send_via", "pigeon-xyz", "settings_send_via"), ("mailbox", "no-address-xyz", "settings_mailbox"),
                                                 ("ms_client_id", "not-a-guid-xyz", "settings_client"),
                                                 ("order_folder", FOLDER, "settings_order_folder")])  # the same folder as mail_folder
def test_the_reader_is_not_saved_into_a_file_that_does_not_validate_and_the_field_is_named_by_its_label(tmp_path, madeup_out, field, value,
                                                                                                        label):
    path, page, made = tab(tmp_path, madeup_out, **SIX)
    data = json.loads(path.read_text(encoding="utf-8")) | {field: value}
    path.write_text(json.dumps(data, indent=4), encoding="utf-8")
    before = path.read_bytes()
    choice, note = handler(page, "save_reader")("parser", "en")
    en = STRINGS["en"]                                         # the line of a settings file that cannot be read, with the field's label
    assert note == en["settings_file_unreadable"].format(fields=en["settings_file_fields"].format(fields=en[label])) and value not in note
    assert en[label] in note and choice == "parser" and path.read_bytes() == before
    listed = {"mailbox": "", "folders": {FOLDER: "Orderbevestigingen"}}
    assert handler(page, "save_settings")(TENANT_ID, CLIENT_ID, "", FOLDER, "auto", listed, "en")[0] == note      # the mailbox's save alike
    assert path.read_bytes() == before


# --- the buyer's settings (Task 29) ---

BUYER = {"price_pct": "2.0", "price_abs": "25.00", "lead_time_tolerance_days": 7, "first_cases_review": 0, "ask_wait_working_days": 3,
         "buyer_name": "", "digest": "daily", "digest_time": "16:30", "language": "nl",
         "supplier_emails": {"S07": "sales@s07.example.com"}, "supplier_lead_times": {"S07": 10, "S01": 10},
         "review_suppliers": ["Acme"], "messages_off_suppliers": []}
SHOWN = ["2", "25,00", "7", "0", "3", "", "daily", "16:30", "buyer@example.com", "nl", "approver@example.com", "",
         False, False]                                                                                     # BUYER, in the Dutch form
CODE = re.compile(r"\b[RB]\d\d\b|_")                 # a rule code, or a setting's name such as price_pct
SUPPLIER_FORM = ("name", "email", "lead_time", "review", "off", "incoterm", "price", "message_language")
OPENED = ("line", *BUYER_FIELDS, "filled", "table", "choice", *SUPPLIER_FORM, "supplier_filled", "own_part")   # the fill, in its order
SAVED = ("note", "line", *BUYER_FIELDS, "filled")                                                       # what the main save gives
SUPPLIER_SAVED = ("note", "line", "table", "choice", *SUPPLIER_FORM, "supplier_filled")               # what a supplier save or removal gives
NEW_FORM = {"name": NEW_SUPPLIER, "email": "", "lead_time": "", "review": False, "off": False, "incoterm": False,
            "price": False, "language": ""}                                                                         # the supplier form as "Leverancier toevoegen" fills it
SAME = {"__type__": "update"}                         # gr.update(): the component is left as it is


def named(names: tuple, outputs: tuple) -> dict:
    assert len(outputs) == len(names), (len(outputs), len(names))
    return dict(zip(names, outputs))


def opened(page, language="nl") -> dict:
    """The fill of the buyer's part (the page loaded, or the settings tab selected), by name."""
    return named(OPENED, handler(page, "buyer_opened")(language))


def form(page, language="nl") -> list:
    """The twelve fields of the form as the fill gives them, in the order of BUYER_FIELDS."""
    shown = opened(page, language)
    return [shown[field] for field in BUYER_FIELDS]


def save(page, values: list, filled, language="nl") -> dict:
    """The main save with the twelve texts and what the form was filled with, by name."""
    return named(SAVED, handler(page, "save_buyer")(*values, filled, language))


def changed(page, page_language="nl", **texts) -> dict:
    """The form filled, the texts typed into it (by the names of BUYER_FIELDS) and the main save pressed."""
    shown = opened(page, page_language)
    return save(page, [texts.get(field, shown[field]) for field in BUYER_FIELDS], shown["filled"], page_language)


def choose(page, choice: str, language="nl") -> dict:
    """The buyer's choice in the dropdown of suppliers: the form it fills, by name."""
    return named((*SUPPLIER_FORM, "supplier_filled"), handler(page, "supplier_chosen")(choice, language))


def save_supplier(page, choice: str, language="nl", filled=None, **typed) -> dict:
    """A supplier chosen (or "Leverancier toevoegen"), the values typed over its form, and "Leverancier opslaan" pressed."""
    chosen = choose(page, choice, language)
    shown = chosen["supplier_filled"] | {"name": "" if choice == NEW_SUPPLIER else choice}
    given = shown | typed
    return named(SUPPLIER_SAVED, handler(page, "save_supplier")(choice, given["name"], given["email"], given["lead_time"], given["review"],
                                                                 given["off"], given["incoterm"], given["price"],
                                                                 chosen["supplier_filled"] if filled is None else filled, language))


def remove_supplier(page, choice: str, language="nl") -> dict:
    return named(SUPPLIER_SAVED, handler(page, "remove_supplier")(choice, language))


def held(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def by_hand(path: Path, **values) -> None:
    """A change made in the settings file itself, with a modification time that differs from the one before."""
    data, before = held(path) | values, path.stat().st_mtime_ns
    path.write_text(json.dumps(data, indent=4), encoding="utf-8")
    os.utime(path, ns=(before + 1_000_000_000, before + 1_000_000_000))


def unreadable(language: str, *labels: str) -> str:
    """The line of a settings file that cannot be read, naming the fields by their labels."""
    strings = STRINGS[language]
    return strings["settings_file_unreadable"].format(fields=strings["settings_file_fields"].format(fields=", ".join(labels)) if labels else "")


def test_the_form_shows_the_file_when_the_page_loads_and_each_time_the_settings_tab_is_selected(tmp_path, madeup_out):
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    [fill] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "buyer_opened"]
    [settings] = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == STRINGS["nl"]["settings_tab"]]
    assert sorted(fill.targets) == sorted([(page._id, "load"), (settings._id, "select")])
    first = opened(page)
    assert first["line"] == "" and [first[field] for field in BUYER_FIELDS] == SHOWN
    assert first["filled"] == dict(zip(BUYER_FIELDS, SHOWN))                                # what a save compares the form with
    assert first["table"]["headers"] == [STRINGS["nl"][f"settings_supplier_column:{n}"] for n in ("name", "email", "lead_time", "review", "messages_off",
                                                                                                    "rules", "language")]
    assert first["table"]["data"] == [["Acme", "", "", STRINGS["nl"]["settings_tick"], "", "", ""], ["S01", "", "10", "", "", "", ""],
                                      ["S07", "sales@s07.example.com", "10", "", "", "", ""]]
    assert first["choice"]["choices"] == [(STRINGS["nl"]["settings_supplier_new"], NEW_SUPPLIER), ("Acme", "Acme"), ("S01", "S01"), ("S07", "S07")]
    assert first["choice"]["value"] == NEW_SUPPLIER and first["supplier_filled"] == NEW_FORM
    assert (first["name"]["value"], first["name"]["interactive"], first["email"], first["lead_time"], first["review"], first["off"]) == (
        "", True, "", "", False, False)
    by_hand(path, price_pct="3.5", buyer_name="A. Buyer", supplier_lead_times={"S07": 10, "S01": 99, "S30": 4})
    again = opened(page, "en")                                                              # the tab selected again
    assert (again["price_pct"], again["price_abs"], again["buyer_name"]) == ("3.5", "25.00", "A. Buyer") and again["filled"]["price_pct"] == "3.5"
    assert ["S01", "", "99", "", "", "", ""] in again["table"]["data"] and ("S30", "S30") in again["choice"]["choices"]
    assert form(page)[0] == "3,5"


def test_a_save_writes_each_of_the_twelve_fields_where_it_belongs_and_keeps_every_other_key_and_the_order(tmp_path, madeup_out):
    """All twelve changed, each to a value of its own, on a file that lacks seven of them, in the test mode, in which alone a save
    writes the own addresses."""
    path, page, made = tab(tmp_path, madeup_out, price_abs="25.00", supplier_emails={"S07": "sales@s07.example.com"}, test_mode=True)
    before = held(path)
    lacking = ["lead_time_tolerance_days", "first_cases_review", "ask_wait_working_days", "buyer_name", "digest", "digest_time", "own_addresses",
               "always_take_delivery_date", "sender_as_supplier_address"]
    assert [key for key in BUYER_FIELDS if key not in before] == lacking
    typed = {"price_pct": "3,5", "price_abs": "40", "lead_time_tolerance_days": "9", "first_cases_review": "4", "ask_wait_working_days": "6",
             "buyer_name": " A. Buyer ", "digest": "per_case", "digest_time": "7:05", "buyer_email": "new.buyer@example.com", "language": "en",
             "approver_email": "new.approver@example.com", "own_addresses": "owner@example.org", "always_take_delivery_date": True,
             "sender_as_supplier_address": True}
    result = changed(page, **typed)
    assert result["note"] == STRINGS["nl"]["settings_buyer_saved"] == "Opgeslagen. De assistent gebruikt dit vanaf de volgende ronde, binnen een minuut."
    assert STRINGS["en"]["settings_buyer_saved"] == "Saved. The aid uses this from its next pass, within a minute."
    after = held(path)
    assert {key: after[key] for key in BUYER_FIELDS} == {
        "price_pct": "3.5", "price_abs": "40", "lead_time_tolerance_days": 9, "first_cases_review": 4, "ask_wait_working_days": 6,
        "buyer_name": "A. Buyer", "digest": "per_case", "digest_time": "07:05", "buyer_email": "new.buyer@example.com", "language": "en",
        "approver_email": "new.approver@example.com", "own_addresses": ["owner@example.org"], "always_take_delivery_date": True,
        "sender_as_supplier_address": True}
    assert list(after) == list(before) + lacking                                             # a key the file lacked at its end, in the form's order
    assert {key: after[key] for key in after if key not in BUYER_FIELDS} == {key: before[key] for key in before if key not in BUYER_FIELDS}
    assert path.read_text(encoding="utf-8").startswith('{\n    "language"')
    # the form shows the values as the file now holds them, and they are what the next save compares with
    as_held = ["3,5", "40,00", "9", "4", "6", "A. Buyer", "per_case", "07:05", "new.buyer@example.com", "en", "new.approver@example.com",
               "owner@example.org", True, True]
    assert [result[field] for field in BUYER_FIELDS] == as_held and result["filled"] == dict(zip(BUYER_FIELDS, as_held)) and result["line"] == ""
    assert load_settings(path).price_pct == Decimal("3.5") and form(page) == as_held


def test_a_save_writes_only_the_fields_the_buyer_changed_and_nothing_when_none_changed(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    os.utime(path, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    before = path.read_bytes()
    untouched = changed(page)                                                               # "Opslaan" on the form as it was filled
    assert untouched["note"] == STRINGS["nl"]["settings_buyer_unchanged"] == "Er is niets gewijzigd; er is niets opgeslagen."
    assert STRINGS["en"]["settings_buyer_unchanged"] == "Nothing was changed; nothing was saved."
    assert path.read_bytes() == before and path.stat().st_mtime_ns == 1_700_000_000_000_000_000
    assert [untouched[field] for field in BUYER_FIELDS] == SHOWN and untouched["filled"] == dict(zip(BUYER_FIELDS, SHOWN))
    assert changed(page, price_pct=" 2 ")["note"] == STRINGS["nl"]["settings_buyer_unchanged"] and path.read_bytes() == before
    stale = opened(page)                                                                    # with nothing typed the form shows the file as it is now
    by_hand(path, first_cases_review=3)
    shown_again = save(page, [stale[field] for field in BUYER_FIELDS], stale["filled"])
    assert (shown_again["note"], shown_again["first_cases_review"], shown_again["filled"]["first_cases_review"]) == (
        STRINGS["nl"]["settings_buyer_unchanged"], "3", "3") and held(path)["first_cases_review"] == 3
    by_hand(path, first_cases_review=0)
    os.utime(path, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    before = path.read_bytes()
    result = changed(page, buyer_name="A. Buyer")                                           # one field: the rest of the file keeps its bytes
    assert result["note"] == STRINGS["nl"]["settings_buyer_saved"]
    assert path.read_bytes() == before.replace(b'"buyer_name": ""', b'"buyer_name": "A. Buyer"') != before
    assert b'"price_pct": "2.0"' in path.read_bytes() and result["price_pct"] == "2"         # shown as 2, never written as "2"
    # the file changes while a form stays open: a field the buyer changed wins, a field he did not touch is never written
    stale = opened(page)
    by_hand(path, price_pct="4.5", digest_time="09:00", first_cases_review=5)
    values = [stale[field] for field in BUYER_FIELDS]
    values[BUYER_FIELDS.index("digest_time")] = "08:00"
    result = save(page, values, stale["filled"])
    after = held(path)
    assert result["note"] == STRINGS["nl"]["settings_buyer_saved"]
    assert (after["price_pct"], after["first_cases_review"], after["digest_time"], after["buyer_name"]) == ("4.5", 5, "08:00", "A. Buyer")
    assert (result["price_pct"], result["first_cases_review"], result["digest_time"]) == ("4,5", "5", "08:00")      # the file as it now is


def test_a_refused_field_writes_nothing_also_not_a_valid_field_changed_with_it_and_is_named_by_its_label(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    before = path.read_bytes()
    result = changed(page, "en", price_pct="150-xyz", digest_time="25:00", buyer_name="A. Buyer", approver_email="boss@example.com")
    en = STRINGS["en"]
    assert result["note"] == en["settings_buyer_refused"].format(fields="; ".join(
        [f"{en['settings_field:price_pct']}: {en['settings_problem:percent']}", f"{en['settings_field:digest_time']}: {en['settings_problem:time']}"]))
    assert path.read_bytes() == before and "150-xyz" not in result["note"]
    assert [result[field] for field in BUYER_FIELDS] == [SAME] * len(BUYER_FIELDS) and result["filled"] == SAME      # what he typed stays in the form
    # a field that is not valid but that he did not change is not read and holds nothing back
    by_hand(path, digest_time="half past four")
    assert changed(page, buyer_name="A. Buyer")["note"] == STRINGS["nl"]["settings_buyer_saved"]
    assert (held(path)["digest_time"], held(path)["buyer_name"]) == ("half past four", "A. Buyer")


def test_a_thousand_written_with_a_point_or_a_comma_is_refused_and_a_saved_number_shows_as_it_was_read(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    before = path.read_bytes()
    nl = STRINGS["nl"]
    for text in ("1.000", "10.000", "1,000"):
        result = changed(page, price_abs=text)
        assert result["note"] == nl["settings_buyer_refused"].format(fields=f"{nl['settings_field:price_abs']}: {nl['settings_problem:decimals']}")
        assert "1000" in result["note"] and path.read_bytes() == before
    result = changed(page, price_abs="1000", price_pct="2,50", digest_time="9:05")
    assert result["note"] == nl["settings_buyer_saved"] and (held(path)["price_abs"], held(path)["price_pct"], held(path)["digest_time"]) == (
        "1000", "2.50", "09:05")
    assert (result["price_abs"], result["price_pct"], result["digest_time"]) == ("1000,00", "2,5", "09:05")


def test_a_form_whose_fill_the_page_no_longer_knows_is_filled_again_and_nothing_is_written(tmp_path, madeup_out):
    """After the page was started again a browser tab left open still shows its old form: the page cannot tell what the buyer
    changed, so it writes nothing, shows the file and says so."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    stale = form(page)
    by_hand(path, price_pct="4.5")
    before = path.read_bytes()
    stale[BUYER_FIELDS.index("buyer_name")] = "A. Buyer"
    result = save(page, stale, None)
    assert result["note"] == STRINGS["nl"]["settings_buyer_refilled"] and path.read_bytes() == before
    assert result["price_pct"] == "4,5" and result["buyer_name"] == "" and result["filled"]["price_pct"] == "4,5"
    chosen = choose(page, "S07")
    result = named(SUPPLIER_SAVED, handler(page, "save_supplier")("S07", "S07", "sales@s07.example.com", "99", False, False, False, False, None, "nl"))
    assert result["note"] == STRINGS["nl"]["settings_buyer_refilled"] and path.read_bytes() == before
    assert (result["lead_time"], result["supplier_filled"]) == ("10", chosen["supplier_filled"])
    other = named(SUPPLIER_SAVED, handler(page, "save_supplier")("S07", "S07", "", "99", True, True, False, False,
                                                                 choose(page, "S01")["supplier_filled"], "nl"))
    assert other["note"] == STRINGS["nl"]["settings_buyer_refilled"] and path.read_bytes() == before      # filled for another supplier


def test_a_file_that_cannot_be_read_shows_one_line_and_the_settings_in_use_and_every_save_refuses(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    assert changed(page, price_pct="5", buyer_name="A. Buyer")["note"] == nl["settings_buyer_saved"]      # the settings in use, saved on the page
    assert save_supplier(page, NEW_SUPPLIER, name="A BV", email="a@a.example.org", lead_time="5", review=True)["note"] == nl["settings_buyer_saved"]
    good = held(path)
    broken = {"a value the settings refuse": lambda: by_hand(path, price_abs="30,00-secret-xyz", smtp_port="x"),
              "a supplier value the settings refuse": lambda: by_hand(path, supplier_lead_times=good["supplier_lead_times"] | {"S01": "tien"}),
              "no JSON": lambda: path.write_text('{"language": "nl", ', encoding="utf-8"),
              "no object": lambda: path.write_text("[]", encoding="utf-8"),
              "missing": lambda: path.unlink()}
    lines = {"a value the settings refuse": unreadable("nl", nl["settings_field:price_abs"], "smtp_port"),
             "a supplier value the settings refuse": unreadable("nl", nl["settings_suppliers"])}
    listed = {"mailbox": "", "folders": {}}
    for how, damage in broken.items():
        path.write_text(json.dumps(good, indent=4), encoding="utf-8")
        by_hand(path, first_cases_review=4)                    # a change by hand that the tab shows before the file breaks
        assert (opened(page)["line"], opened(page)["first_cases_review"]) == ("", "4"), how
        damage()
        before = path.read_bytes() if path.exists() else None
        line = lines.get(how, unreadable("nl"))
        if how == "no JSON":                                   # the line also says where the wrong character stands
            line = f"{line} {nl['settings_file_slip'].format(line=1, char=20)}"
        shown = opened(page)
        assert shown["line"] == f"**{line}**" and "secret-xyz" not in line and "tien" not in line, how
        assert (shown["price_pct"], shown["buyer_name"]) == ("5", "A. Buyer"), how                # the settings in use, not those of the start
        assert shown["first_cases_review"] == "4", how                                             # also a value the tab only read, never saved
        assert ["A BV", "a@a.example.org", "5", nl["settings_tick"], "", "", ""] in shown["table"]["data"], how
        values = [shown[field] for field in BUYER_FIELDS]
        values[BUYER_FIELDS.index("digest_time")] = "08:00"
        refused = save(page, values, shown["filled"])
        assert (refused["note"], refused["line"]) == (line, f"**{line}**") and refused["digest_time"] == SAME, how
        assert save(page, [shown[field] for field in BUYER_FIELDS], shown["filled"])["note"] == line, how       # also with nothing changed
        refused = save_supplier(page, NEW_SUPPLIER, name="B BV", lead_time="6")
        assert (refused["note"], refused["line"], refused["table"]) == (line, f"**{line}**", SAME), how
        assert save_supplier(page, "S07", lead_time="12")["note"] == line and remove_supplier(page, "S07")["note"] == line, how
        assert handler(page, "save_settings")("", "", "", None, "file", listed, "nl")[0] == line, how
        assert handler(page, "save_reader")("parser", "nl")[1] == line, how
        assert handler(page, "save_reader")("llm", "nl")[1] == line, how                      # the line, before the need of the IDs
        assert (path.read_bytes() if path.exists() else None) == before, how
    assert unreadable("nl") == ("Het instellingenbestand kan niet worden gelezen. Hieronder staan de instellingen die de assistent nu gebruikt. "
                                "Opslaan kan pas weer als het bestand is hersteld.")
    assert unreadable("en", "Digest") == ("The settings file cannot be read: check Digest. Below are the settings the aid uses now. "
                                          "Saving works again once the file is repaired.")
    path.write_text(json.dumps(good, indent=4), encoding="utf-8")                              # repaired: the line goes and a save works
    assert opened(page, "en")["line"] == "" and changed(page, digest_time="08:00")["note"] == nl["settings_buyer_saved"]


def test_a_file_in_which_exact_base_url_is_set_shows_the_sentence_of_the_route_and_every_save_refuses(tmp_path, madeup_out):
    """Ruling V10: no command builds the write route into Exact. A settings file that gets exact_base_url while the page runs is
    not used: the tab says why in the buyer's language, shows the settings in use, and every save refuses with the same line and
    leaves the file as it is; with the key taken out the line goes and a save works."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    assert changed(page, price_pct="5")["note"] == nl["settings_buyer_saved"]
    good = held(path)
    by_hand(path, exact_base_url="https://exact.example.com/api", price_pct="9")
    before = path.read_bytes()
    line = nl["settings_file_write_route"]
    assert line == ('exact_base_url staat ingesteld, maar deze versie van de assistent schrijft niets in Exact: elke wijziging wordt '
                    'klaargezet op het tabblad "In Exact invoeren". Haal exact_base_url uit het instellingenbestand. Hieronder staan de '
                    'instellingen die de assistent nu gebruikt. Opslaan kan pas weer als het bestand is hersteld.')
    assert en["settings_file_write_route"] == (
        'exact_base_url is set, but this version of the aid writes nothing in Exact: every change is prepared for the tab "In Exact '
        'invoeren". Remove exact_base_url from the settings file. Below are the settings the aid uses now. Saving works again once the '
        'file is repaired.')
    shown = opened(page)
    assert shown["line"] == f"**{line}**" and shown["price_pct"] == "5"                         # the settings in use, not the file's
    assert opened(page, "en")["line"] == f"**{en['settings_file_write_route']}**"
    values = [shown[field] for field in BUYER_FIELDS]
    values[BUYER_FIELDS.index("digest_time")] = "08:00"
    refused = save(page, values, shown["filled"])
    assert (refused["note"], refused["line"]) == (line, f"**{line}**") and refused["digest_time"] == SAME
    refused = save_supplier(page, NEW_SUPPLIER, name="B BV", lead_time="6")
    assert (refused["note"], refused["line"], refused["table"]) == (line, f"**{line}**", SAME)
    assert handler(page, "save_settings")("", "", "", None, "file", {"mailbox": "", "folders": {}}, "nl")[0] == line
    assert handler(page, "save_reader")("parser", "nl")[1] == line
    assert path.read_bytes() == before
    path.write_text(json.dumps(good, indent=4), encoding="utf-8")                              # the key taken out: the line goes
    assert opened(page)["line"] == "" and changed(page, digest_time="08:00")["note"] == nl["settings_buyer_saved"]


def test_a_file_that_is_locked_refuses_a_save_with_the_same_line(tmp_path, madeup_out, monkeypatch):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    shown, before, read = opened(page), path.read_bytes(), Path.read_bytes

    def locked(self):
        if self.name == "settings.json":
            raise PermissionError("made-up: the file is open in another program")
        return read(self)

    values = [shown[field] for field in BUYER_FIELDS]
    values[BUYER_FIELDS.index("buyer_name")] = "A. Buyer"
    with monkeypatch.context() as while_locked:
        while_locked.setattr(Path, "read_bytes", locked)
        assert save(page, values, shown["filled"])["note"] == unreadable("nl") and opened(page)["line"] == f"**{unreadable('nl')}**"
        assert save_supplier(page, NEW_SUPPLIER, name="B BV", lead_time="6")["note"] == unreadable("nl")
    assert path.read_bytes() == before and "made-up" not in unreadable("nl")
    assert save(page, values, shown["filled"])["note"] == STRINGS["nl"]["settings_buyer_saved"]      # the file free again: the same save lands


def test_a_save_that_cannot_write_the_file_says_so_by_the_class_of_the_error(tmp_path, madeup_out, monkeypatch):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    before = path.read_bytes()

    def refused(source, target):
        raise PermissionError("made-up: the file is open in another program")

    monkeypatch.setattr(os, "replace", refused)
    failed = STRINGS["nl"]["settings_failed"].format(code="PermissionError")
    assert changed(page, buyer_name="A. Buyer")["note"] == failed and save_supplier(page, "S07", lead_time="12")["note"] == failed
    assert remove_supplier(page, "S07")["note"] == failed and "made-up" not in failed
    assert path.read_bytes() == before and sorted(p.name for p in tmp_path.iterdir() if p.name.startswith(".")) == []


def test_a_field_of_the_file_that_is_not_valid_is_named_by_its_label_on_the_tab(tmp_path, madeup_out):
    """The labels of the twelve fields and of the four supplier settings (FIELD_LABELS): never a setting's name for a field of the tab."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    by_hand(path, lead_time_tolerance_days="week-xyz", review_suppliers="Acme-xyz", supplier_emails={"S07": 7}, authorization_limit="x")
    line = opened(page)["line"]
    assert line == f"**{unreadable('nl', nl['settings_field:lead_time_tolerance_days'], nl['settings_suppliers'], 'authorization_limit')}**"
    assert "xyz" not in line and "supplier_emails" not in line and "review_suppliers" not in line and "S07" not in line


def test_a_supplier_is_added_changed_and_removed_across_the_four_settings(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    added = save_supplier(page, NEW_SUPPLIER, name=" New BV ", email="info@new.example.org", lead_time="14", review=True, off=True)
    assert (added["note"], added["line"]) == (nl["settings_buyer_saved"], "")
    data = held(path)
    assert (data["supplier_emails"]["New BV"], data["supplier_lead_times"]["New BV"]) == ("info@new.example.org", 14)
    assert "New BV" in data["review_suppliers"] and data["messages_off_suppliers"] == ["New BV"]
    assert ["New BV", "info@new.example.org", "14", nl["settings_tick"], nl["settings_tick"], "", ""] in added["table"]["data"]
    assert ("New BV", "New BV") in added["choice"]["choices"] and added["choice"]["value"] == "New BV"
    assert (added["name"]["value"], added["name"]["interactive"], added["email"], added["lead_time"], added["review"], added["off"]) == (
        "New BV", False, "info@new.example.org", "14", True, True)                           # the form shows the supplier as the file holds it
    assert added["supplier_filled"] == {"name": "New BV", "email": "info@new.example.org", "lead_time": "14", "review": True, "off": True,
                                        "incoterm": False, "price": False, "language": ""}
    changed_ = save_supplier(page, "S07", name="ignored", email="", lead_time="021")         # an existing one keeps its name
    data = held(path)
    assert changed_["note"] == nl["settings_buyer_saved"] and "S07" not in data["supplier_emails"] and data["supplier_lead_times"]["S07"] == 21
    assert "ignored" not in json.dumps(data) and list(data["supplier_lead_times"]) == ["S07", "S01", "New BV"]      # changed in its place
    assert (changed_["lead_time"], changed_["email"], changed_["choice"]["value"]) == ("21", "", "S07")
    off = save_supplier(page, "New BV", off=False)                                           # the tick "no e-mails" taken off again
    assert off["note"] == nl["settings_buyer_saved"] and held(path)["messages_off_suppliers"] == [] and "New BV" in held(path)["review_suppliers"]
    zero = save_supplier(page, "S01", lead_time="0")                                         # a lead time of 0 days is a lead time
    assert held(path)["supplier_lead_times"]["S01"] == 0 and ["S01", "", "0", "", "", "", ""] in zero["table"]["data"] and zero["lead_time"] == "0"
    assert choose(page, "S01")["lead_time"] == "0"
    data = held(path)
    refused = save_supplier(page, NEW_SUPPLIER, "en", name="", email="no-address-xyz", lead_time="400")
    en = STRINGS["en"]
    assert refused["note"] == en["settings_buyer_refused"].format(fields="; ".join([
        f"{en['settings_supplier_name']}: {en['settings_problem:supplier_name']}", f"{en['settings_supplier_email']}: {en['settings_problem:address']}",
        f"{en['settings_supplier_lead_time']}: {en['settings_problem:days']}"])) and "no-address-xyz" not in refused["note"]
    assert held(path) == data and refused["table"] == SAME and refused["email"] == SAME
    name = "N" * 80                                                                          # a name of 80 characters is taken, one of 81 is not
    assert save_supplier(page, NEW_SUPPLIER, name=name, lead_time="1")["note"] == nl["settings_buyer_saved"] and name in held(path)["supplier_lead_times"]
    no_name = nl["settings_buyer_refused"].format(fields=f"{nl['settings_supplier_name']}: {nl['settings_problem:supplier_name']}")
    data = held(path)
    assert save_supplier(page, NEW_SUPPLIER, name="N" * 81, lead_time="1")["note"] == no_name
    assert save_supplier(page, NEW_SUPPLIER, name=NEW_SUPPLIER, lead_time="1")["note"] == no_name and held(path) == data      # the dropdown's own value
    removed = remove_supplier(page, "New BV")
    data = held(path)
    assert removed["note"] == nl["settings_buyer_saved"] and all("New BV" not in data[field] for field in SUPPLIER_FIELDS)
    assert "New BV" not in [row[0] for row in removed["table"]["data"]] and removed["choice"]["value"] == NEW_SUPPLIER
    assert ("New BV", "New BV") not in removed["choice"]["choices"] and ("S07", "S07") in removed["choice"]["choices"]
    assert (removed["name"]["value"], removed["name"]["interactive"], removed["email"], removed["lead_time"], removed["review"], removed["off"]) == (
        "", True, "", "", False, False) and removed["supplier_filled"] == NEW_FORM          # the form emptied for a new supplier
    assert remove_supplier(page, NEW_SUPPLIER)["note"] == nl["settings_supplier_choose"]
    emptied = save_supplier(page, "S07", email="", lead_time="")                             # left without any value: in none of the four
    assert emptied["note"] == nl["settings_buyer_saved"] and "S07" not in [row[0] for row in emptied["table"]["data"]]
    assert emptied["choice"]["value"] == NEW_SUPPLIER and emptied["supplier_filled"] == NEW_FORM


def test_a_supplier_save_changes_the_parts_the_buyer_changed_and_a_listed_one_untouched_writes_nothing(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    os.utime(path, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    before = path.read_bytes()
    untouched = save_supplier(page, "S07")
    assert untouched["note"] == nl["settings_buyer_unchanged"] and path.read_bytes() == before
    assert path.stat().st_mtime_ns == 1_700_000_000_000_000_000 and untouched["table"] == SAME
    chosen = choose(page, "S07")                                                             # the form of S07 stays open while the file changes
    by_hand(path, supplier_lead_times={"S07": 99, "S01": 10}, supplier_emails={"S07": "hand@s07.example.org", "S09": "s09@example.org"})
    result = named(SUPPLIER_SAVED, handler(page, "save_supplier")("S07", "S07", chosen["email"], chosen["lead_time"], True, False, False, False,
                                                                  chosen["supplier_filled"], "nl"))           # only the tick is set
    data = held(path)
    assert result["note"] == nl["settings_buyer_saved"] and data["review_suppliers"] == ["Acme", "S07"]
    assert data["supplier_lead_times"] == {"S07": 99, "S01": 10} and data["supplier_emails"] == {"S07": "hand@s07.example.org", "S09": "s09@example.org"}
    assert (result["email"], result["lead_time"], result["review"]) == ("hand@s07.example.org", "99", True)       # the form shows the file
    assert ["S09", "s09@example.org", "", "", "", "", ""] in result["table"]["data"]
    text = path.read_text(encoding="utf-8")                                                  # only the one setting was written
    assert text.count('"S07"') == 3 and '"supplier_emails": {\n        "S07": "hand@s07.example.org",\n        "S09": "s09@example.org"\n    }' in text


def test_a_name_that_is_already_listed_is_not_saved_as_a_new_supplier(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **(BUYER | {"review_suppliers": ["Acme", "S07"], "messages_off_suppliers": ["S07"]}))
    before = path.read_bytes()
    for typed in ("S07", "  S07 "):
        result = save_supplier(page, NEW_SUPPLIER, name=typed, email="new@s07.example.org")
        assert result["note"] == STRINGS["nl"]["settings_supplier_listed"] and path.read_bytes() == before
        assert result["choice"]["value"] == NEW_SUPPLIER and ("S07", "S07") in result["choice"]["choices"]
    # the settings redesign (Task 4): the dropdown "Leverancier" is hidden, the supplier is chosen in the table
    assert STRINGS["nl"]["settings_supplier_listed"] == ("Niet opgeslagen: er staat al een leverancier met deze naam in de lijst. Kies die "
                                                         "leverancier in de tabel om hem te wijzigen.")
    assert STRINGS["en"]["settings_supplier_listed"] == ("Not saved: a supplier with this name is already listed. Choose that supplier in "
                                                         "the table to change it.")
    by_hand(path, supplier_lead_times={"S07": 10, "S01": 10, "Later BV": 3})                 # listed in the file after the tab was filled
    before = path.read_bytes()
    result = save_supplier(page, NEW_SUPPLIER, name="Later BV", email="later@example.org")
    assert result["note"] == STRINGS["nl"]["settings_supplier_listed"] and path.read_bytes() == before
    assert ("Later BV", "Later BV") in result["choice"]["choices"] and ["Later BV", "", "3", "", "", "", ""] in result["table"]["data"]
    assert save_supplier(page, NEW_SUPPLIER, name="s07", lead_time="3")["note"] == STRINGS["nl"]["settings_buyer_saved"]      # another name


def test_a_new_supplier_with_a_name_and_nothing_else_is_not_saved(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    os.utime(path, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    before = path.read_bytes()
    result = save_supplier(page, NEW_SUPPLIER, name="Alleen Naam BV", email="  ", lead_time="")
    assert result["note"] == STRINGS["nl"]["settings_supplier_empty"] == (
        "Niet opgeslagen: een leverancier heeft een e-mailadres, een levertijd of een vinkje nodig.")
    assert STRINGS["en"]["settings_supplier_empty"] == "Not saved: a supplier needs an e-mail address, a lead time or a tick."
    assert path.read_bytes() == before and path.stat().st_mtime_ns == 1_700_000_000_000_000_000 and result["table"] == SAME
    for one in ({"email": "a@example.org"}, {"lead_time": "0"}, {"review": True}, {"off": True}):      # one of them is enough
        assert save_supplier(page, NEW_SUPPLIER, name=f"Met {next(iter(one))} BV", **one)["note"] == STRINGS["nl"]["settings_buyer_saved"]
    assert len(supplier_rows(load_settings(path))) == 3 + 4


def test_a_listed_supplier_whose_name_has_a_space_around_it_is_changed_and_removed_as_the_file_has_it(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **(BUYER | {"supplier_lead_times": {" Spaced ": 5, "S01": 10}, "supplier_emails": {}}))
    assert (" Spaced ", " Spaced ") in opened(page)["choice"]["choices"]
    result = save_supplier(page, " Spaced ", email="a@spaced.example.com", lead_time="6")
    data = held(path)
    assert result["note"] == STRINGS["nl"]["settings_buyer_saved"] and data["supplier_emails"] == {" Spaced ": "a@spaced.example.com"}
    assert data["supplier_lead_times"] == {" Spaced ": 6, "S01": 10} and result["choice"]["value"] == " Spaced "
    removed = remove_supplier(page, " Spaced ")
    data = held(path)
    assert removed["note"] == STRINGS["nl"]["settings_buyer_saved"] and data["supplier_lead_times"] == {"S01": 10} and data["supplier_emails"] == {}
    assert [row[0] for row in removed["table"]["data"]] == ["Acme", "S01"]
    assert remove_supplier(page, "Gone BV")["note"] == STRINGS["nl"]["settings_buyer_unchanged"]      # no longer in the file: nothing to take out


def test_a_supplier_chosen_in_the_dropdown_keeps_its_name_as_the_file_had_it_when_the_file_no_longer_holds_it(tmp_path, madeup_out):
    """The dropdown gives a supplier's name as the file had it. When another browser tab took the supplier out of the file meanwhile,
    a save of what the buyer changed (his change wins) adds it again under that same name, never a trimmed one."""
    path, page, made = tab(tmp_path, madeup_out, **(BUYER | {"supplier_lead_times": {" Spaced ": 5, "S01": 10}, "supplier_emails": {}}))
    chosen = choose(page, " Spaced ")
    assert remove_supplier(page, " Spaced ")["note"] == STRINGS["nl"]["settings_buyer_saved"]                 # in the other browser tab
    result = named(SUPPLIER_SAVED, handler(page, "save_supplier")(" Spaced ", " Spaced ", "", "6", False, False, False, False,
                                                                  chosen["supplier_filled"], "nl"))
    assert result["note"] == STRINGS["nl"]["settings_buyer_saved"] and held(path)["supplier_lead_times"] == {"S01": 10, " Spaced ": 6}
    assert result["choice"]["value"] == " Spaced " and result["lead_time"] == "6"


def test_the_note_of_a_supplier_save_is_cleared_by_the_buyers_own_choice_only(tmp_path, madeup_out):
    """The dropdown's change, which a save and a removal cause themselves, fills the form and leaves the note alone; the note is
    cleared by the dropdown's input event, the buyer's own choice."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    [dropdown] = [block for block in page.blocks.values() if isinstance(block, gr.Dropdown) and block.label == STRINGS["nl"]["settings_supplier_choice"]
                  and not (block.elem_id or "").startswith(("export-field-", "articles-field-", "pricelist-", "overview-"))]   # not the supplier's
    # column of an export (Tasks 39 and 42), nor the supplier of the tab Prijslijst or of the tab Overzicht
    [note] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "settings-supplier-note"]
    bound = {(getattr(f.fn, "__name__", ""), event): f for f in page.fns.values() for block, event in f.targets if block == dropdown._id}
    # the settings redesign (Task 4) adds two listeners on the change: the table of HTML drawn again, and the question before a
    # removal closed; neither writes the note
    assert sorted(bound) == [("supplier_chosen", "change"), ("supplier_picked", "input"), ("supplier_remove_closed", "change"),
                             ("suppliers_filtered", "change")]
    assert not [f for (name, event), f in bound.items() if event == "change" and note in f.outputs]
    assert note not in bound[("supplier_chosen", "change")].outputs and bound[("supplier_picked", "input")].outputs == [note]
    assert handler(page, "supplier_picked")() == "" and bound[("supplier_picked", "input")].inputs == []
    for name in ("save_supplier", "remove_supplier"):
        [f] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
        assert f.outputs[0] is note and dropdown in f.outputs
    # nothing else writes the note: not the fill of the tab, not the main save, not the switch of the page's language; of the settings
    # redesign (Task 4) the buyer's own presses only: a row of the table (the buyer's own choice, as the input), "Leverancier
    # toevoegen" and "Leverancier verwijderen", which asks
    assert sorted(getattr(f.fn, "__name__", "") for f in page.fns.values() if note in f.outputs) == [
        "remove_supplier", "save_supplier", "supplier_added", "supplier_picked", "supplier_remove_asked", "supplier_row_picked"]
    # and in the handlers themselves: the dropdown's change gives the form and its fill, nothing for a note
    assert len(handler(page, "supplier_chosen")("S07", "nl")) == len(bound[("supplier_chosen", "change")].outputs) == 9


def test_choosing_a_supplier_fills_the_form_with_its_values(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    chosen = choose(page, "S07")
    assert (chosen["name"]["value"], chosen["name"]["interactive"], chosen["email"], chosen["lead_time"], chosen["review"], chosen["off"]) == (
        "S07", False, "sales@s07.example.com", "10", False, False)
    assert chosen["supplier_filled"] == {"name": "S07", "email": "sales@s07.example.com", "lead_time": "10", "review": False, "off": False,
                                         "incoterm": False, "price": False, "language": ""}
    acme = choose(page, "Acme")
    assert (acme["email"], acme["lead_time"], acme["review"], acme["off"]) == ("", "", True, False)
    new = choose(page, NEW_SUPPLIER)
    assert (new["name"]["value"], new["name"]["interactive"], new["email"], new["lead_time"], new["review"], new["off"]) == ("", True, "", "", False, False)
    assert new["supplier_filled"] == NEW_FORM
    by_hand(path, supplier_lead_times={"S07": 31, "S01": 10})                               # the form is filled from the file as it is now
    assert choose(page, "S07")["lead_time"] == "31"


def test_two_saves_pressed_at_the_same_moment_both_land(tmp_path, madeup_out):
    import threading
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    saved = STRINGS["nl"]["settings_buyer_saved"]
    for round_ in range(25):
        shown, notes, gate = opened(page), {}, threading.Barrier(3)
        values = [shown[field] for field in BUYER_FIELDS]
        values[BUYER_FIELDS.index("buyer_name")] = f"Buyer {round_}"

        def main_save():
            gate.wait()
            notes["main"] = save(page, values, shown["filled"])["note"]

        def supplier_save():
            gate.wait()
            notes["supplier"] = handler(page, "save_supplier")(NEW_SUPPLIER, f"R{round_} BV", "", "4", False, False, False, False, None, "nl")[0]

        def supplier_removal():
            gate.wait()
            notes["removal"] = handler(page, "remove_supplier")(f"R{round_ - 1} BV", "nl")[0]

        threads = [threading.Thread(target=target) for target in (main_save, supplier_save, supplier_removal)]
        [thread.start() for thread in threads]
        [thread.join() for thread in threads]
        data = held(path)                                                                    # the file is JSON after every round
        assert notes["main"] == notes["supplier"] == saved and notes["removal"] in (saved, STRINGS["nl"]["settings_buyer_unchanged"]), (round_, notes)
        assert data["buyer_name"] == f"Buyer {round_}" and data["supplier_lead_times"].get(f"R{round_} BV") == 4, round_
        assert f"R{round_ - 1} BV" not in data["supplier_lead_times"], round_
    assert sorted(p.name for p in tmp_path.iterdir() if p.name.startswith(".")) == []


def test_a_save_changes_what_the_pages_own_close_uses(tmp_path, madeup_out):
    """The supplier's address and the buyer's name saved on the tab are those of the question the page's close sends, at once: the
    save hands them to the page, which does not wait for its own look at the file (the file's time is put back to show it)."""
    from aid.messaging import FileMailer
    from aid.pipeline import run_case
    from aid.review.app import decide
    from aid.sources.upload import open_upload_case
    out = tmp_path / "outbox"
    path = settings_file(tmp_path, **BUYER)
    d = deps(tmp_path, madeup_out).model_copy(update={"settings": load_settings(path),
                                                      "mailer": FileMailer(out, sender="aid@example.com", clock=lambda: datetime(2026, 11, 12, 9))})
    c = open_upload_case(d.settings.cases_root, [madeup_out / "MU07_conf.pdf"], "250107", "confirmation", d.clock())
    run_case(c, d)
    decide(c, "RI1", "ask")
    page = build_app(d, settings_file=path, session=FakeSession())
    for save_it in (lambda: save_supplier(page, "S07", email="orders@s07.example.org"), lambda: changed(page, buyer_name="A. Buyer")):
        opened(page)                                                                        # the page has looked at the file as it is
        times = (path.stat().st_atime_ns, path.stat().st_mtime_ns)
        assert save_it()["note"] == STRINGS["nl"]["settings_buyer_saved"]
        os.utime(path, ns=times)                                                            # the file looks as old as at that look
    assert d.settings.supplier_emails == {"S07": "sales@s07.example.com"}                  # the caller's Deps are left alone
    handler(page, "close")(c.case_id, "nl")
    [eml] = out.glob("*.eml")
    mail = message_from_bytes(eml.read_bytes(), policy=policy.default)
    assert mail["To"] == "orders@s07.example.org" and "A. Buyer" in mail.get_content()


def test_a_change_of_the_file_by_hand_reaches_the_pages_close_and_an_invalid_one_keeps_the_settings(tmp_path, madeup_out):
    from aid.messaging import FileMailer
    from aid.pipeline import run_case
    from aid.review.app import decide
    from aid.sources.upload import open_upload_case
    out = tmp_path / "outbox"
    path = settings_file(tmp_path, **BUYER)
    d = deps(tmp_path, madeup_out).model_copy(update={"settings": load_settings(path),
                                                      "mailer": FileMailer(out, sender="aid@example.com", clock=lambda: datetime(2026, 11, 12, 9))})
    c = open_upload_case(d.settings.cases_root, [madeup_out / "MU07_conf.pdf"], "250107", "confirmation", d.clock())
    run_case(c, d)
    decide(c, "RI1", "ask")
    page = build_app(d, settings_file=path, session=FakeSession())
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(data | {"buyer_name": "B. Hand", "supplier_emails": {"S07": "hand@s07.example.org"}}, indent=4), encoding="utf-8")
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 1_000_000_000))
    handler(page, "opened")("nl", None)                                                     # the review tab opens: the file is read again
    path.write_text(json.dumps(data | {"price_pct": "not-a-number"}, indent=4), encoding="utf-8")
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 2_000_000_000))
    shown = opened(page)                                                                    # the settings tab shows the settings in use
    assert shown["buyer_name"] == "B. Hand" and shown["line"] == f"**{unreadable('nl', STRINGS['nl']['settings_field:price_pct'])}**"
    handler(page, "close")(c.case_id, "nl")
    [eml] = out.glob("*.eml")
    mail = message_from_bytes(eml.read_bytes(), policy=policy.default)
    assert mail["To"] == "hand@s07.example.org" and "B. Hand" in mail.get_content()


def test_the_pages_look_at_the_file_when_a_case_is_shown_gives_the_settings_in_use(tmp_path, madeup_out):
    """The review tab looks at the file when it shows a case: what it then read are the settings in use, which the settings tab
    shows once the file can no longer be read."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    by_hand(path, buyer_name="B. Hand", price_pct="4.5")
    handler(page, "show")(None, "nl")                                                       # a case is shown (here none is chosen)
    by_hand(path, price_abs="thirty-xyz")
    shown = opened(page)
    assert (shown["buyer_name"], shown["price_pct"], shown["price_abs"]) == ("B. Hand", "4,5", "25,00")
    assert shown["line"] == f"**{unreadable('nl', STRINGS['nl']['settings_field:price_abs'])}**"


def test_a_file_locked_when_the_page_looks_at_it_is_read_at_the_next_look(tmp_path, madeup_out, monkeypatch):
    """A file that cannot be opened for a moment (another program holds it) is looked at again: the settings the tab then reads are
    the page's own from then on, and they are the settings in use that the tab shows once the file no longer validates."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    by_hand(path, buyer_name="B. Hand", price_pct="4.5")
    read = Path.read_bytes

    def locked(self):
        if self.name == "settings.json":
            raise PermissionError("made-up: the file is open in another program")
        return read(self)

    with monkeypatch.context() as while_locked:
        while_locked.setattr(Path, "read_bytes", locked)
        handler(page, "show")(None, "nl")                                                   # the review tab looks while the file is held
    assert (opened(page)["buyer_name"], opened(page)["line"]) == ("B. Hand", "")             # the tab reads it, free again
    by_hand(path, price_abs="thirty-xyz")
    shown = opened(page)
    assert (shown["buyer_name"], shown["price_pct"]) == ("B. Hand", "4,5") and shown["line"] != ""


def test_a_question_the_buyer_chooses_on_the_review_tab_goes_to_a_supplier_the_aid_asks_nothing_by_itself(tmp_path, madeup_out):
    """What the tick, the column and the help of "no questions by itself" say: the aid's own questions come to the buyer, and a
    question the buyer chooses on the review tab is sent to the supplier (the review tab's behaviour, which this pins)."""
    from aid.messaging import FileMailer
    from aid.pipeline import run_case
    from aid.review.app import decide
    from aid.sources.upload import open_upload_case
    out = tmp_path / "outbox"
    path = settings_file(tmp_path, **(BUYER | {"messages_off_suppliers": ["S11"], "supplier_emails": {"S11": "orders@s11.example.org"},
                                               "supplier_lead_times": {"S11": 10}}))
    d = deps(tmp_path, madeup_out).model_copy(update={"settings": load_settings(path),
                                                      "mailer": FileMailer(out, sender="aid@example.com", clock=lambda: datetime(2026, 11, 12, 9))})
    c = open_upload_case(d.settings.cases_root, [madeup_out / "MU11_conf.pdf"], "250111", "confirmation", d.clock())
    result = run_case(c, d)
    assert result.status == "review" and [item.reason for item in result.review_items] == ["messages off for this supplier"]
    assert not list(out.glob("*.eml"))                                                      # the aid's own question came to the buyer
    decide(c, "RI1", "ask")
    page = build_app(d, settings_file=path, session=FakeSession())
    handler(page, "close")(c.case_id, "nl")
    [eml] = out.glob("*.eml")
    assert message_from_bytes(eml.read_bytes(), policy=policy.default)["To"] == "orders@s11.example.org"
    manual = manual_sections()
    for language, itself, chosen in (("nl", "uit zichzelf", "zelf op het tabblad \"Beoordelen\" kiest"), ("en", "by itself", "choose yourself on the review tab")):
        strings = STRINGS[language]
        assert itself in strings["settings_supplier_messages_off"] and itself in strings["settings_supplier_column:messages_off"]
        assert "nooit" not in strings["settings_suppliers_help"] and "never" not in strings["settings_suppliers_help"]
        assert len(strings["settings_suppliers_help"]) <= 200
    assert "uit zichzelf geen vragen" in manual["7"] and "zelf op het tabblad \"Beoordelen\" kiest" in manual["7"]
    assert "choose yourself on the review tab" in manual["2.8"]


def test_the_helps_say_what_the_rules_do(tmp_path):
    """The help of the delivery-date days, of the price and of the first cases against the routing and the pipeline themselves."""
    from aid.comparison import Findings, Flag, Match
    from aid.pipeline import _closed_cases
    from aid.routing import CaseContext, route
    from aid.schema import DocValue

    def value(text):
        return DocValue(text=text, value=text, source=None)

    def context(lead_time):
        return CaseContext(supplier="S14", po_number="250114", version=1, po_date={"1": "2026-11-16"}, po_item_code={"1": "KM-1401"},
                           po_above_authorization=False, supplier_lead_time_days=lead_time, cases_seen_for_supplier=9, document_path="x.pdf",
                           kind="confirmation")

    def date(doc: str, lead_time, days: int) -> str:
        flag = Flag(flag_id="F1", field="delivery_date", po_line_ids=["1"], doc_line_ids=["1"], po_value=value("2026-11-16"), doc_value=value(doc),
                    detail="later" if doc > "2026-11-16" else "earlier")
        settings = SETTINGS.model_copy(update={"lead_time_tolerance_days": days, "authorization_limit": None})
        return route(Findings(version=1, flags=[flag], matches=[], uncompared=[]), context(lead_time), settings)[0].route

    # counted from the delivery date of the PO's line (16 November), up to and including the lead time (10) plus the days (7): 3 December
    assert (date("2026-12-03", 10, 7), date("2026-12-04", 10, 7)) == ("AUTO", "REVIEW")
    assert (date("2026-11-17", None, 7), date("2026-01-05", None, 7), date("2026-01-05", 10, 0)) == ("REVIEW", "AUTO", "AUTO")
    nl, en = STRINGS["nl"]["settings_help:lead_time_tolerance_days"], STRINGS["en"]["settings_help:lead_time_tolerance_days"]
    assert "marge" in nl.lower() and "margin" in en.lower() and len(nl) <= 200 and len(en) <= 200
    assert "na de datum op de inkooporder" not in nl and "after the purchase order's date" not in en
    manual = manual_sections()
    assert "counted from the delivery date of the purchase order's line" in manual["2.8"]
    assert "An earlier delivery date is taken over, also without a known lead time." in manual["2.8"]
    assert "geteld vanaf de leverdatum van de regel op de inkooporder" in manual["7"]
    price = Flag(flag_id="F1", field="price", po_line_ids=["1"], doc_line_ids=["1"], po_value=value("10.00"), doc_value=value("10.15"), detail="different")
    quantity = Match(field="quantity", po_line_ids=["1"], doc_line_ids=["1"], value="100")
    action = route(Findings(version=1, flags=[price], matches=[quantity], uncompared=[]), context(10), SETTINGS.model_copy(update={"authorization_limit": None}))[0]
    assert [op.kind for op in action.ops] == ["po_line_price", "article_price"]             # the article's price is changed too
    assert "prijs van het artikel" in STRINGS["nl"]["settings_help:price_pct"] and "the article's price" in STRINGS["en"]["settings_help:price_pct"]
    assert "drempel" in STRINGS["nl"]["settings_help:price_pct"].lower() and "drempel" in STRINGS["nl"]["settings_help:price_abs"].lower()
    assert "threshold" in STRINGS["en"]["settings_help:price_pct"].lower() and "threshold" in STRINGS["en"]["settings_help:price_abs"].lower()
    for name, status in (("a", "closed"), ("b", "closed"), ("c", "review"), ("d", "waiting"), ("e", "failed")):
        (tmp_path / name / "steps").mkdir(parents=True)
        (tmp_path / name / "steps" / "08_result.json").write_text(json.dumps({"status": status, "supplier": "S01"}), encoding="utf-8")
    assert _closed_cases(tmp_path, "S01", "this case") == 2                                 # the closed cases count, no other
    assert STRINGS["nl"]["settings_help:first_cases_review"].startswith("Tot zoveel zaken van een leverancier zijn afgesloten, komt elke zaak van die "
                                                                        "leverancier naar u") and "0 zet dit uit" in STRINGS["nl"]["settings_help:first_cases_review"]
    assert STRINGS["en"]["settings_help:first_cases_review"].startswith("Until this many cases of a supplier are closed, every case of that supplier "
                                                                        "comes to you") and "0 turns this off" in STRINGS["en"]["settings_help:first_cases_review"]


def test_the_helps_of_the_name_the_address_and_the_language_say_what_the_messages_do():
    """The language of the aid, the name under "Inkoop" or "Purchasing" and the copy to the buyer hold for the request to the approver
    as for the questions to suppliers, and the signature follows the language of the aid, whatever the page's language."""
    from aid.execution.ops import WriteOp
    from aid.messaging import render_reapproval
    from aid.routing import CaseContext
    context = CaseContext(supplier="S08", po_number="250108", version=1, po_date={}, po_above_authorization=True, supplier_lead_time_days=10,
                          cases_seen_for_supplier=9, document_path="x.pdf", kind="confirmation")
    change = [WriteOp(kind="po_line_price", po_number="250108", version=1, line_id="1", old_value="12.50", new_value="12.70")]
    for language, under in (("nl", "Inkoop"), ("en", "Purchasing")):
        for name, end in (("A. Buyer", f"\n{under}\nA. Buyer\n"), ("", f"\n{under}\n")):
            request = render_reapproval(change, context, SETTINGS.model_copy(update={"language": language, "buyer_name": name}))
            assert (request.to, request.cc) == ([SETTINGS.approver_email], [SETTINGS.buyer_email]) and request.body.endswith(end), language
    nl, en = STRINGS["nl"], STRINGS["en"]
    assert "\"Inkoop\"" in nl["settings_help:buyer_name"] and len(nl["settings_help:buyer_name"]) <= 200
    assert "\"Purchasing\"" in en["settings_help:buyer_name"] and len(en["settings_help:buyer_name"]) <= 200
    manual = manual_sections()
    assert "under \"Inkoop\" in the questions and in the request to the approver, or under \"Purchasing\"" in manual["2.8"]
    assert "fiatteur" in nl["settings_help:buyer_email"] and "approver" in en["settings_help:buyer_email"]
    assert "fiatteur" in nl["settings_help:language"] and "approver" in en["settings_help:language"]


def test_one_name_per_thing_on_the_tab():
    nl, en = STRINGS["nl"], STRINGS["en"]
    assert (nl["settings_supplier_new"], en["settings_supplier_new"]) == ("Leverancier toevoegen", "Add a supplier")
    assert nl["reason:new supplier"] == "Nieuwe leverancier" and "\"Nieuwe leverancier\"" in nl["settings_help:first_cases_review"]
    assert "\"New supplier\"" in en["settings_help:first_cases_review"]
    mine = {key: text for key, text in nl.items() if key.startswith(("settings_group", "settings_field", "settings_help", "settings_supplier",
                                                                     "settings_buyer", "settings_problem", "settings_limit", "settings_file"))}
    assert not [key for key, text in mine.items() if "bij u" in text or "naar mij" in text or "webwinkel" in text or "Engels" in text]
    assert "naar u" in nl["settings_supplier_review"] and nl["settings_supplier_column:review"] == "Altijd naar u"
    assert "webshop" in nl["settings_help:language"] and "webshop" in en["settings_help:language"]
    for strings in (nl, en):                                   # the choices of the aid's language read as the page's own switch does
        assert (strings["settings_language:nl"], strings["settings_language:en"]) == ("Nederlands", "English")
    assert nl["settings_connections"] == "Postvak en AI"
    assert en["settings_connections"] == "Mailbox and AI"


def test_the_connections_name_the_tool_the_assistant():
    """4.7 of the redesign: the section "Postvak en AI" names the tool as the rest of the page does, "de assistent" ("the assistant"),
    in its intro and in the two lines of the mailbox's state that named it "de controle" ("the check"), word for word in both
    languages; no text of the tab names it so any more."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    texts = {"settings_intro": ("Met een aanmelding bij Microsoft leest de assistent zelf een map van het postvak en verstuurt hij zijn "
                                "e-mails vanuit dat postvak. Zonder aanmelding werkt hij met de bewaakte map.",
                                "With a Microsoft sign-in the assistant reads a folder of the mailbox itself and sends its e-mails from "
                                "that mailbox. Without a sign-in it works from the watched folder."),
             "settings_trigger_off": ("De assistent leest geen postvak: hij werkt met de bewaakte map.",
                                      "The assistant reads no mailbox: it works from the watched folder."),
             "settings_trigger_pending": ("Nog niet verbonden: de assistent maakt de verbinding bij de volgende ronde.",
                                          "Not connected yet: the assistant connects at its next pass.")}
    assert {key: (nl[key], en[key]) for key in texts} == texts
    for strings, name in ((nl, r"\bde controle\b"), (en, r"\bthe check\b")):
        assert not [key for key, text in strings.items() if key.startswith("settings") and re.search(name, text, re.IGNORECASE)], name


def test_the_buyers_part_is_wired_as_the_page_shows_it(tmp_path, madeup_out):
    """The built page itself: each handler's trigger, inputs and outputs, each field's help, the headings in their order and the
    table that cannot be edited, the line of a file that cannot be read first on the tab and the rest in the sections "Uw regels" and
    "Leveranciers", whose label names the suppliers in place of their heading."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    [settings] = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == nl["settings_tab"]]
    [sections] = [block for block in settings.children if isinstance(block, gr.Tabs)]

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]
    buyers = [settings.children[0], *inside(section(page, "regels")), *inside(section(page, "leveranciers"))]
    [fill] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "buyer_opened"]
    states = {id(fill.outputs[OPENED.index("filled")]): "filled", id(fill.outputs[OPENED.index("supplier_filled")]): "supplier filled"}
    assert all(isinstance(fill.outputs[OPENED.index(name)], gr.State) for name in ("filled", "supplier_filled"))

    def name(component) -> str:
        """A component as the buyer sees it: its label, a button's text, the id of a note, the headers of the table."""
        if id(component) in states:
            return states[id(component)]
        if isinstance(component, gr.Button):
            return f"button {component.value}"
        if isinstance(component, gr.Dataframe):
            return "table"
        return getattr(component, "label", None) or getattr(component, "elem_id", None) or type(component).__name__

    def bound(fn_name: str) -> tuple:
        [f] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == fn_name]
        return (sorted((name(page.blocks[block]) if block != page._id else "page", event) for block, event in f.targets),
                [name(component) for component in f.inputs], [name(component) for component in f.outputs])

    fields = [nl[f"settings_field:{field}"] for field in BUYER_FIELDS]
    supplier_form = [nl["settings_supplier_name"], nl["settings_supplier_email"], nl["settings_supplier_lead_time"], nl["settings_supplier_review"],
                     nl["settings_supplier_messages_off"], nl["settings_supplier_incoterm"], nl["settings_supplier_price"],
                     nl["settings_supplier_language"]]
    page_language, choice = STRINGS["nl"]["language"], nl["settings_supplier_choice"]
    line, note, supplier_note = "settings-file-line", "settings-buyer-note", "settings-supplier-note"
    assert bound("buyer_opened") == ([(nl["settings_tab"], "select"), ("page", "load")], [page_language],
                                     [line, *fields, "filled", "table", choice, *supplier_form, "supplier filled", "settings-own-addresses"])
    assert bound("save_buyer") == ([(f"button {nl['settings_buyer_save']}", "click")], [*fields, "filled", page_language], [note, line, *fields, "filled"])
    assert bound("supplier_chosen") == ([(choice, "change")], [choice, page_language], [*supplier_form, "supplier filled"])
    assert bound("supplier_picked") == ([(choice, "input")], [], [supplier_note])
    assert bound("save_supplier") == ([(f"button {nl['settings_supplier_save']}", "click")], [choice, *supplier_form[:-1], "supplier filled", page_language, nl["settings_supplier_language"]],
                                      [supplier_note, line, "table", choice, *supplier_form, "supplier filled"])
    # the settings redesign (Task 4): the removal of today is bound, unchanged, to the button of the question, "Verwijderen"
    assert bound("remove_supplier") == ([(f"button {nl['suppliers_remove_yes']}", "click")], [choice, page_language],
                                        [supplier_note, line, "table", choice, *supplier_form, "supplier filled"])
    relabel = bound("buyer_relabel")
    assert relabel[0] == [(page_language, "change")] and line in relabel[2] and set(fields) <= set(relabel[2])
    # what the page shows when it is built: each field with its short help (its full help folded under it since the settings redesign
    # of 3 December 2026, aid/tests/test_rules_section.py), the headings in their order, the table read-only
    shown = {block.label: block for block in buyers if getattr(block, "label", None)}
    assert [shown[label].info for label in fields] == [nl[f"settings_short:{field}"] for field in BUYER_FIELDS]
    assert [type(shown[label]).__name__ for label in fields] == ["Textbox"] * 6 + ["Radio", "Textbox", "Textbox", "Radio", "Textbox", "Textbox",
                                                                                 "Checkbox", "Checkbox"]
    assert shown[nl["settings_field:digest"]].choices == [(nl["settings_digest:daily"], "daily"), (nl["settings_digest:per_case"], "per_case")]
    assert shown[nl["settings_field:language"]].choices == [("Nederlands", "nl"), ("English", "en")]
    headings = [block.value for block in buyers if isinstance(block, gr.Markdown) and str(block.value).startswith("#")]
    # round 2, Task 4 (Instellingen compact): the four headings of today stay as hidden carriers, and the rules stand under three
    # headings of their own in the order of the design, the save bar beside the first, "Uiterlijk" the last row; in "Leveranciers"
    # the search stands in the head and the form of one supplier opens with "Sluiten"
    assert headings == ["## Wat de assistent zelf mag afhandelen", "## Vragen aan leveranciers", "## Dagoverzicht en taal", "## Fiattering",
                        "## Wat de assistent zelf mag afhandelen", "## Vragen, berichten en fiattering", "## Dagoverzicht, taal en uiterlijk",
                        "### Leveranciers"]
    assert [block.visible for block in buyers if isinstance(block, gr.Markdown) and str(block.value).startswith("## ")] == [False] * 4 + [True] * 3
    rules = {group: [nl[f"settings_field:{field}"] for field in grouped] for group, grouped in COMPACT_GROUPS}
    order = [block for block in buyers if isinstance(block, (gr.Markdown, gr.Textbox, gr.Radio, gr.Button, gr.Dataframe, gr.Dropdown, gr.Checkbox))]
    labels = [name(block) if not isinstance(block, gr.Markdown) or block.elem_id else block.value for block in order]
    assert labels == [line, *headings[:4], "rules-head-handle", note, f"button {nl['rules_undo']}", f"button {nl['settings_buyer_save']}", *rules["handle"],
                      "rules-head-messages", *rules["messages"], nl["settings_limit_unset"], "rules-head-digest", *rules["digest"], nl["look_choice"],
                      headings[7], nl["settings_suppliers_help"], nl["suppliers_search"], f"button {nl['settings_supplier_new']}", "table",
                      "settings-suppliers-empty", f"button {nl['compact_close']}", choice, *supplier_form,
                      f"button {nl['settings_supplier_save']}", supplier_note, f"button {nl['settings_supplier_remove']}",
                      f"button {nl['suppliers_remove_yes']}", f"button {nl['suppliers_keep']}"]
    assert set(fields) == {label for grouped in rules.values() for label in grouped}
    # the settings redesign: the save bar of "Uw regels" (Task 3) holds the note, "Ongedaan maken" and "Regels opslaan"; "Leverancier
    # toevoegen" and the search stand above the table (Task 4), the first "Leverancier verwijderen" only asks (supplier_remove_asked),
    # and the removal of today is bound to "Verwijderen", in the question, beside "Laten staan"
    [table] = [block for block in buyers if isinstance(block, gr.Dataframe)]
    assert table.interactive is False and settings.children[-1] is sections and settings.children[0].elem_id == line
    [suppliers_title] = [block for block in buyers if isinstance(block, gr.Markdown) and block.value == headings[7]]
    assert suppliers_title.visible is False


def test_switching_the_language_relabels_the_buyers_part_and_keeps_what_is_chosen(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    shown_en = handler(page, "buyer_relabel")("en", "per_case", "nl", "S07")
    flat = json.dumps(shown_en, default=str)
    assert STRINGS["en"]["settings_field:price_pct"] in flat and STRINGS["en"]["settings_short:price_pct"] in flat     # the full help: rules_relabelled
    assert STRINGS["en"]["settings_group:handled"] in flat and STRINGS["en"]["settings_supplier_save"] in flat
    assert STRINGS["nl"]["settings_field:price_pct"] not in flat
    updates = [update for update in shown_en if isinstance(update, dict)]
    [digest] = [update for update in updates if update.get("label") == STRINGS["en"]["settings_field:digest"]]
    assert digest["value"] == "per_case" and digest["choices"] == [(STRINGS["en"]["settings_digest:daily"], "daily"),
                                                                    (STRINGS["en"]["settings_digest:per_case"], "per_case")]
    [choice] = [update for update in updates if update.get("label") == STRINGS["en"]["settings_supplier_choice"]]
    assert choice["value"] == "S07" and choice["choices"][0] == (STRINGS["en"]["settings_supplier_new"], NEW_SUPPLIER)
    assert shown_en[0] == ""                                                                 # the line of a file that cannot be read: none
    by_hand(path, price_pct="x")
    assert handler(page, "buyer_relabel")("en", "daily", "nl", NEW_SUPPLIER)[0] == f"**{unreadable('en', STRINGS['en']['settings_field:price_pct'])}**"


def test_the_connections_have_their_own_section_and_still_work(tmp_path, madeup_out):
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), **SIX)
    [settings] = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == STRINGS["nl"]["settings_tab"]]
    connections = section(page, "koppelingen")
    assert connections.label == STRINGS["nl"]["settings_connections"] == "Postvak en AI"
    assert isinstance(connections, gr.Tab) and [child.id for child in connections.parent.children].index("koppelingen") == 2

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]
    labels = {getattr(block, "label", None) for block in inside(connections)}
    assert {STRINGS["nl"]["settings_tenant"], STRINGS["nl"]["settings_folder"], STRINGS["nl"]["settings_ai_reader"]} <= labels
    buyer_labels = {getattr(block, "label", None) for block in inside(settings) if block not in inside(connections)}
    assert {STRINGS["nl"][f"settings_field:{field}"] for field in BUYER_FIELDS} <= buyer_labels
    assert handler(page, "settings_opened")("nl")[0] == TENANT_ID and handler(page, "ai_opened")("nl") == "parser"


def test_the_buyers_part_shows_no_rule_code_and_no_setting_name_and_says_the_limit_is_set_at_the_installation(tmp_path, madeup_out):
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    texts = [str(block.value) for block in page.blocks.values() if isinstance(block, gr.Markdown)]
    for language in ("nl", "en"):
        strings = STRINGS[language]
        mine = [value for key, value in strings.items() if key.startswith(("settings_group", "settings_field", "settings_help", "settings_supplier",
                                                                            "settings_buyer", "settings_problem", "settings_limit", "settings_file"))
                and key != "settings_file_write_route"]    # the one line that names a key of the file: the key the owner must take out
        assert mine and not [text for text in mine if CODE.search(text)], language
        assert CODE.findall(strings["settings_file_write_route"]) == ["_"] * 4 and strings["settings_file_write_route"].count("exact_base_url") == 2
        assert all(strings[f"settings_help:{field}"] for field in BUYER_FIELDS)
        assert not [text for text in mine if "—" in text or "–" in text], language          # no dash as punctuation
    # the sentence follows the settings (its state, never the amount); the constant of the old page stays among the strings
    assert ((STRINGS["nl"]["settings_limit_set"] if load_settings(path).authorization_limit is not None else STRINGS["nl"]["settings_limit_unset"])
            in texts and "installatie" in STRINGS["nl"]["settings_limit"])
    assert [STRINGS["nl"][f"settings_group:{group}"] for group in ("handled", "questions", "digest", "approval")] == [
        "Wat de assistent zelf mag afhandelen", "Vragen aan leveranciers", "Dagoverzicht en taal", "Fiattering"]
    assert f"### {STRINGS['nl']['settings_suppliers']}" in texts and STRINGS["nl"]["settings_suppliers"] == "Leveranciers"
    assert (STRINGS["nl"]["settings_buyer_save"], STRINGS["nl"]["settings_supplier_save"], STRINGS["nl"]["settings_supplier_remove"]) == (
        "Regels opslaan", "Leverancier opslaan", "Leverancier verwijderen")


def test_on_a_public_link_and_without_a_file_the_buyers_part_is_not_there_either(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, share=True, **BUYER)
    names = {getattr(f.fn, "__name__", "") for f in page.fns.values()}
    mine = {"buyer_opened", "save_buyer", "supplier_chosen", "supplier_picked", "save_supplier", "remove_supplier", "buyer_relabel"}
    assert not names & mine
    labels = {getattr(block, "label", None) for block in page.blocks.values()}
    assert not labels & {STRINGS["nl"][f"settings_field:{field}"] for field in BUYER_FIELDS} and STRINGS["nl"]["settings_supplier_choice"] not in labels
    names = {getattr(f.fn, "__name__", "") for f in build_app(deps(tmp_path / "nofile", madeup_out)).fns.values()}
    assert not names & mine
    own = tab(tmp_path / "own", madeup_out, **BUYER)[1]                                     # the page of this PC has them all
    assert mine <= {getattr(f.fn, "__name__", "") for f in own.fns.values()}


def test_an_address_is_one_address_and_nothing_after_it():
    assert is_address("buyer@example.com") and is_address("a.b+c@sub.example.org")
    assert not [text for text in ("buyer@example.com more", "buyer@example.com\nnext", " buyer@example.com", "a@b", "buyer@@example.com", "")
                if is_address(text)]


# --- the page answers its own host only ---

def answers(page, share: bool, requests: list[tuple], port: int = 7861) -> list[tuple]:
    """What the application gradio makes of the page with the review command's launch options answers to each request (a Host
    header or None, a method, a path, "http" or "websocket", and optionally more headers), handed over as a server listening on
    127.0.0.1 and `port` does: (the status, the body) of each, for a websocket (the type of the first message, its code). The
    application is made and asked inside one event loop, which is closed (gradio leaves a loop it made itself open; see
    aid/review/page.py)."""
    import asyncio

    import aid.review.__main__ as review
    from gradio.routes import App

    async def ask() -> list[tuple]:
        application = App.create_app(page, app_kwargs=review.launch_options(page, share)["app_kwargs"])
        given = []
        for host, method, path, kind, *more in requests:
            sent = []
            headers = ([(b"host", host.encode("latin-1"))] if host is not None else []) + [
                (name.lower().encode(), value.encode()) for name, value in (more[0] if more else {}).items()]

            async def receive():
                return {"type": "http.request", "body": b"", "more_body": False} if kind == "http" else {"type": "websocket.connect"}

            async def send(message):
                sent.append(message)

            scope = {"type": kind, "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "scheme": "http" if kind == "http" else "ws",
                     "path": path, "raw_path": path.encode(), "query_string": b"", "root_path": "", "client": ("127.0.0.1", 50000),
                     "server": ("127.0.0.1", port), "headers": headers, "subprotocols": []}
            await application(scope, receive, send)
            given.append((sent[0]["type"], sent[0].get("code")) if kind == "websocket" else
                         (sent[0]["status"], b"".join(message.get("body", b"") for message in sent[1:])))
        return given

    return asyncio.run(ask())


def test_a_request_that_names_another_host_is_refused(tmp_path, madeup_out):
    """The Host check as the review command hands it to the page's launch, in the application gradio makes with it."""
    import aid.review.__main__ as review
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    before = path.read_bytes()
    options = review.launch_options(page, share=False)
    assert (options["server_name"], options["share"], options["ssr_mode"]) == ("127.0.0.1", False, False)
    # the page library keeps no history of the page's calls in the browser, with a public link and without
    assert options["run_history"] is False and review.launch_options(page, share=True)["run_history"] is False
    own = ["127.0.0.1:7861", "127.0.0.1", "localhost:7861", "localhost", "LOCALHOST:7861"]
    for (status, body), host in zip(answers(page, False, [(host, "GET", "/config", "http") for host in own]), own):
        assert status == 200 and b"Instellingen" in body, host                              # the page's own host: its config
    other = ["example.org", "example.org:7861", "evil.example", "127.0.0.1.evil.example", "127.0.0.1:1", "localhost:7862", "[::1]:7861",
             "127.0.0.1:7861@evil.example", "0.0.0.0:7861", "", None]
    asked = [(host, method, target, "http") for host in other
             for method, target in (("GET", "/config"), ("GET", "/"), ("POST", "/gradio_api/call/save_buyer"), ("POST", "/gradio_api/queue/join"),
                                    ("OPTIONS", "/gradio_api/queue/join"))]
    for answer, request in zip(answers(page, False, asked), asked):
        assert answer == (400, b"Invalid host header"), request
    assert answers(page, False, [("example.org", "GET", "/queue/join", "websocket")]) == [("websocket.close", 1008)]
    # gradio's own CORS layer stands before the check and answers a browser's preflight itself, running nothing of the page; the
    # request that the preflight announces is refused like any other
    cross = {"Origin": "http://example.org", "Access-Control-Request-Method": "POST", "Content-Type": "application/json"}
    preflight, announced = answers(page, False, [("example.org", "OPTIONS", "/gradio_api/call/save_buyer", "http", cross),
                                                 ("example.org", "POST", "/gradio_api/call/save_buyer", "http", cross)])
    assert preflight == (200, b"OK") and announced == (400, b"Invalid host header")
    assert path.read_bytes() == before                                                      # nothing was written


def test_on_a_public_link_the_links_host_passes_too(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, share=True, **BUYER)

    def statuses(page, share, *hosts) -> list[int]:
        return [status for status, body in answers(page, share, [(host, "GET", "/config", "http") for host in hosts])]

    assert statuses(page, True, "abc123.gradio.live", "127.0.0.1:7861") == [400, 200]      # no link yet
    page.share_url = "https://abc123.gradio.live"
    assert statuses(page, True, "abc123.gradio.live", "ABC123.gradio.live:443", "other.gradio.live", "127.0.0.1:7861") == [200, 200, 400, 200]
    private = tab(tmp_path / "private", madeup_out, **BUYER)[1]                             # without --share a link's host is refused
    private.share_url = "https://abc123.gradio.live"
    assert statuses(private, False, "abc123.gradio.live", "localhost:7861") == [400, 200]


def test_the_page_tells_the_browser_to_keep_none_of_its_files(tmp_path, madeup_out):
    """The page images of a document and an uploaded file are served on the page library's file route: every answer there carries
    Cache-Control: no-store, so that the browser keeps no copy of them in its cache, which lies outside the aid's folders. The
    middleware that checks the Host does it; the page's other answers are left as the library makes them."""
    import asyncio

    import aid.review.__main__ as review
    from gradio.routes import App

    async def inner(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"image/webp"),
                                                                             (b"cache-control", b"max-age=3600")]})
        await send({"type": "http.response.body", "body": b"made-up image"})

    async def headers_of(application, path: str) -> dict:
        sent = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            sent.append(message)
        scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET", "scheme": "http", "path": path,
                 "raw_path": path.encode(), "query_string": b"", "root_path": "", "client": ("127.0.0.1", 50000),
                 "server": ("127.0.0.1", 7861), "headers": [(b"host", b"127.0.0.1:7861")]}
        await application(scope, receive, send)
        return {"status": sent[0]["status"], **{name.decode().lower(): value.decode() for name, value in sent[0]["headers"]}}

    async def middleware() -> list[dict]:
        guard = review.OwnHost(inner)
        return [await headers_of(guard, path) for path in ("/gradio_api/file=/made/up/cases/tmp/0a1b/image.webp",
                                                           "/gradio_api/file/made/up/image.webp", "/config")]

    image, deprecated, config = asyncio.run(middleware())
    assert image["cache-control"] == "no-store" and image["content-type"] == "image/webp"
    assert deprecated["cache-control"] == "no-store"
    assert config["cache-control"] == "max-age=3600"                                          # not a file of the page: as it was
    path, page, made = tab(tmp_path, madeup_out, **BUYER)

    async def page_answers() -> list[dict]:
        application = App.create_app(page, app_kwargs=review.launch_options(page, False)["app_kwargs"])
        return [await headers_of(application, path) for path in (f"/gradio_api/file={tmp_path / 'not-a-file-of-the-page.webp'}", "/config")]

    answered, config = asyncio.run(page_answers())
    assert answered["status"] in (403, 404) and answered["cache-control"] == "no-store"
    assert config["status"] == 200 and config.get("cache-control") != "no-store"


# --- the documents say what the tab does ---

def manual_sections() -> dict[str, str]:
    """The manual's sections by their number ("2.8", "3.14", "5", "7"), each with its own text only."""
    sections, number = {}, None
    for line in Path("aid/MANUAL.md").read_text(encoding="utf-8").splitlines():
        if (heading := re.match(r"#{2,3} (\d+(?:\.\d+)?)\.? ", line)) is not None:
            number = heading[1]
        if number is not None:
            sections[number] = sections.get(number, "") + line + "\n"
    return sections


def test_the_manual_names_the_tab_as_the_page_does():
    nl, manual = STRINGS["nl"], manual_sections()
    buyers = manual["2.8"]
    for key in ([f"settings_group:{group}" for group in ("handled", "questions", "digest", "approval")]
                + [f"settings_field:{field}" for field in BUYER_FIELDS]
                + ["settings_digest:daily", "settings_digest:per_case", "settings_buyer_save", "settings_buyer_saved", "settings_buyer_unchanged",
                   "settings_suppliers", "settings_supplier_column:review", "settings_supplier_column:messages_off", "settings_supplier_choice",
                   "settings_supplier_new", "settings_supplier_save", "settings_supplier_remove", "settings_supplier_review",
                   "settings_supplier_messages_off", "settings_supplier_listed", "settings_supplier_empty", "settings_connections"]):
        assert f"\"{nl[key]}\"" in buyers, key                                              # quoted word for word
    assert nl["settings_file_unreadable"].format(fields="") in buyers and nl["settings_problem:decimals"] in buyers
    whole = Path("aid/MANUAL.md").read_text(encoding="utf-8")
    # no section's label names the installation, also not "Koppeling met Exact", whose label said it before
    assert "(bij de installatie)" not in whole.replace(f"\"{nl['exact_title']}\"", "")
    assert "Geen e-mails" not in whole and "geen e-mails" not in whole
    assert "never e-mails" not in whole and "after the PO's date" not in whole and "This many first cases" not in whole
    assert "\"Leverancier toevoegen\"" in manual["4.1"] and "Nieuwe leverancier" not in manual["4.1"]
    assert buyers.count("Nieuwe leverancier") == 1 and manual["7"].count("Nieuwe leverancier") == 1      # the reason of the first cases only
    guide = manual["7"]
    for key in ("settings_supplier_new", "settings_buyer_save", "settings_supplier_save", "settings_supplier_remove", "settings_connections"):
        assert f"\"{nl[key]}\"" in guide, key
    for number in ("3.14", "3.15", "5", "7"):                 # where the manual sends the reader to a button of the part, it names the part
        assert f"\"{nl['settings_connections']}" in manual[number], number
    for button in ("Aanmelden bij Microsoft", "Aanmelden voor Copilot"):
        for number in ("3.14", "3.15", "5", "7"):
            section = manual[number]
            if button in section:                             # the first mention of the button comes after the part is named
                assert section.index(nl["settings_connections"]) < section.index(f"\"{button}\""), (number, button)


def test_the_documents_say_how_the_tab_reads_with_azure_openai_and_foundry():
    """The owner's decisions of 26 November in the documents. Section 3.15 names the tab's four choices and the blocks of the two services
    as the page does, where the key is kept and how it is removed, that the folder version supports both services, that the made-up
    documents only and the test mode still apply, that a mailbox of one's own with made-up mails only may be read with them while the
    guard still sends only the package's made-up files, and that AID_STAND_IN still works for a copy started from a window; section
    3.14 says that company mail never comes to a PC outside the company. No sentence calls the readers a branch's own any more, the
    paragraph "No mailbox" and the sentence to remove a mailbox first are gone, and the folder carries the Anthropic library (sections
    3.15 and 3.16 and the README). Section 3.2 lists the five settings of the two services and their reader values."""
    nl, manual = STRINGS["nl"], manual_sections()
    ai, folder, mail, settings = manual["3.15"], manual["3.16"], manual["3.14"], manual["3.2"]
    readme = Path("aid/README.md").read_text(encoding="utf-8")
    results = Path("aid/evalscripts/results/README.md").read_text(encoding="utf-8")
    for key in ("settings_reader:llm", "settings_reader:azure_openai", "settings_reader:foundry", "settings_reader:parser",
                "settings_ai_save:azure_openai", "settings_ai_save:foundry", "settings_ai_key_remove", "settings_ai_field:key",
                "settings_ai_field:azure_openai_endpoint", "settings_ai_field:foundry_resource", "settings_ai_field:foundry_base_url"):
        assert f"\"{nl[key]}\"" in ai, key
    assert ai.index("**Exploring Azure OpenAI") < ai.index("**On the settings tab.**") < ai.index("**The switch.**")
    tab_part = ai[ai.index("**On the settings tab.**"):ai.index("**The switch.**")]
    for words in ("`%LOCALAPPDATA%\\Inkoopassistent`", "DPAPI", "never in the settings file", "the folder version", "test mode",
                  "made-up files of the package", "started from a window", nl["settings_ai_key:stored"], nl["settings_ai_key_removed_reader"],
                  "a mailbox of your own", "company mail never comes to a PC outside the company",
                  "one per Windows user, not one per folder of the aid", "deleting the aid's folder does not remove it",
                  "Opgeslagen en getest",
                  "press \"Sleutel verwijderen\" before you delete the folder, or delete the store's folder by hand afterwards, which "
                  "removes the Microsoft sign-in as well (section 3.16)"):
        assert words in tab_part, words
    assert "only \"Sleutel verwijderen\" does" not in tab_part
    # the final review's dm-5: the two exceptions of a save (addendum code-miss-1 and code-4)
    assert ("When that time cannot be moved (the settings file is held by another program), the save says so: the runner takes the new "
            "key at the next start of the aid, or after choosing \"zonder AI (parser)\" and then the service again.") in tab_part
    assert "When that fails too, the note says that the protected store now holds the key typed." in tab_part
    # the save takes the spaces and line ends around a key off and keeps it; only a space or line end inside it, or a character that
    # is not printable ASCII, is refused
    assert ("Spaces and line ends around a key are taken off, and the key is kept; a key with a space or a line end inside it, or with "
            "a character that is not printable ASCII (letters, digits and punctuation without accents), is refused") in tab_part
    assert "Company mail never comes to a PC outside the company" in mail and "never connected on a PC outside the company" in mail
    for text in (ai, readme, results):
        assert "explore-azure-foundry" not in text and "on the branch" not in text.lower()
    assert "**No mailbox.**" not in ai and "so remove it first" not in ai and "works without a mailbox" not in ai
    assert "without the development client's library" not in readme and "does without the library" not in ai
    assert "the Anthropic library included" in folder and "the Anthropic library included" in readme
    assert "the folder version offers them too, and carries the Anthropic library that Foundry needs" in readme
    assert "since it carries the Anthropic library" not in readme          # Azure OpenAI needs no Anthropic library
    for setting in ("azure_openai_endpoint", "azure_openai_deployment", "foundry_resource", "foundry_base_url", "foundry_deployment"):
        assert f"| `{setting}` | `null` |" in settings, setting
    assert "`\"azure_openai\"`" in settings and "`\"foundry\"`" in settings
    for text in (ai, folder, mail, settings, readme):
        assert "\u2014" not in text and "\u2013" not in text


def test_the_documents_say_where_the_services_are_chosen_and_that_the_hand_over_leaves_none_of_them():
    """The review's folder-docs-2. "On the settings tab" (3.15) says to choose the two services only in a folder on a PC of one's own,
    never on the work PC and never in the folder of the owner's test whose settings file goes to the buyer, and that clearing the
    test mode puts the parser back. Step 1 of the hand-over (3.16) has the reader on "zonder AI (parser)" or "Copilot", the fields of
    both services empty and their keys removed with "Sleutel verwijderen" before the settings file is handed over."""
    manual = manual_sections()
    ai, folder = manual["3.15"], manual["3.16"]
    tab_part = ai[ai.index("**On the settings tab.**"):ai.index("**The switch.**")]
    for words in ("Choose these two services only in a folder of the aid on a PC of your own", "never on the work PC",
                  "never in the folder of the owner's test, whose settings file goes to the buyer at the hand-over",
                  "Clearing that tick while one of the two services reads also writes \"zonder AI (parser)\" in its place"):
        assert words in tab_part, words
    hand_over = folder[folder.index("**Hand-over.**"):folder.index("**Update.**")]
    step = hand_over[hand_over.index("\n1. "):hand_over.index("\n2. ")]
    for words in ("Before that settings file is handed over", "\"Documenten lezen met\" says \"zonder AI (parser)\" or \"Copilot\"",
                  "the fields of Azure OpenAI and Foundry are empty", "\"Sleutel verwijderen\""):
        assert words in step, words


def test_the_documents_say_what_the_keys_leave_outside_the_folder_and_how_to_remove_them():
    """The review's folder-docs-1. "Remove" (3.16) presses "Sleutel verwijderen" before the folder is deleted, and what stays outside
    the folder names the store as it is now: there after a Microsoft sign-in or once a key of either service is saved on the tab,
    "Afmelden" for the sign-in's tokens, "Sleutel verwijderen" for a key, and its folder deleted by hand; the run on Linux says what
    it was made before. The README and the folder's LEESMIJ.txt name the keys too."""
    from aid import portable
    folder = manual_sections()["3.16"]
    remove = folder[folder.index("**Remove.**"):folder.index("**What stays on the PC outside the folder.**")]
    assert "\"Sleutel verwijderen\"" in remove and remove.index("\"Sleutel verwijderen\"") < remove.index("delete the folder")
    outside = folder[folder.index("**What stays on the PC outside the folder.**"):]
    for words in ("`%LOCALAPPDATA%\\Inkoopassistent`", "after a Microsoft sign-in on the settings tab",
                  "once a key of Azure OpenAI or Foundry is saved on the settings tab", "\"Afmelden\" removes the sign-in's tokens",
                  "\"Sleutel verwijderen\" removes a key", "the store's folder itself is deleted by hand",
                  "The aid writes nothing else outside the folder.", "makes no store until a key is saved"):
        assert words in outside, words
    readme = Path("aid/README.md").read_text(encoding="utf-8")
    assert "the keys of Azure OpenAI and Foundry typed on the settings tab" in readme
    assert "een sleutel van Azure OpenAI of Foundry opslaat" in portable.LEESMIJ[0]
    assert "Sleutel verwijderen" in portable.LEESMIJ[-1] and all(paragraph.isascii() for paragraph in portable.LEESMIJ)


def test_the_manual_says_that_foundry_takes_the_effort_and_that_the_keys_are_no_settings():
    """The review's folder-docs-7 and folder-docs-8: section 3.2 says that the keys of Azure OpenAI and Foundry are no settings, as the
    tokens of the sign-in are not, and that Foundry chosen on the tab takes the effort; section 3.15 says that a refused choice of
    Copilot goes back to the reader in the settings file, which need not be the parser."""
    manual = manual_sections()
    assert "Nor are the keys of Azure OpenAI and Foundry: the settings tab keeps them in the same store (section 3.15)." in manual["3.2"]
    assert "Foundry takes it too when it is chosen on the settings tab (section 3.15)" in manual["3.2"]
    assert "the choice goes back to the reader in the settings file" in manual["3.15"]
    assert "the choice goes back to \"zonder AI (parser)\"" not in manual["3.15"]


def test_the_manual_gives_no_size_of_the_folder_that_a_new_version_changes():
    """The review's folder-docs-4: the size and the number of files of the folder change with its packages (the Anthropic library
    added about 2,550 files), so the manual gives no numbers and says that the build prints them, as it does."""
    from aid import portable
    folder = manual_sections()["3.16"]
    assert "300 MB" not in folder and "11,000 files" not in folder and "the build prints both at its end" in folder
    assert "files in {sum(path.stat().st_size for path in files) / 1e6:.0f} MB" in Path(portable.__file__).read_text(encoding="utf-8")


def test_the_manual_gives_the_command_of_the_stand_in_with_the_folders_own_python_and_says_it_is_untried():
    """The review's folder-docs-5: the folder's start files run pythonw.exe, so the sentence that offers the folder's own Python for
    the stand-in gives the command of its own start, and says that it has not been tried on Windows yet."""
    ai = manual_sections()["3.15"]
    stand_in = ai[ai.index("**A stand-in for Copilot"):ai.index("**Exploring Azure OpenAI")]
    assert "`.\\python\\python.exe -I -X utf8 -m aid.start --settings data\\settings.json --resume --testshop`" in stand_in
    assert "has not been tried on Windows yet" in stand_in and "which its start files run with" not in stand_in
    assert "`python\\pythonw.exe`" in stand_in


def test_the_documents_say_that_in_the_aid_both_paths_send_the_unseen_cases_and_the_check_and_the_bake_off_never():
    """The merge of de29a9a: in the aid, through AID_STAND_IN and through the choice on the settings tab, the two readers send the
    made-up files of the package and the documents of the manifest of the unseen cases, for the evaluation run; the one-document
    check and the bake-off never send those cases; no sentence says any more that the tab's path never sends them; and the freeze
    record names the reader chosen on the tab with its deployment, never a key, an endpoint or a resource."""
    manual = Path("aid/MANUAL.md").read_text(encoding="utf-8")
    readme = Path("aid/README.md").read_text(encoding="utf-8")
    guard = manual[manual.index("**The guard.**"):]
    guard = guard[:guard.index("\n\n")]
    assert "In the aid, on both paths, through `AID_STAND_IN` and through the choice on the settings tab, they also send" in guard
    assert "The one-document check and the bake-off below never send them" in guard
    assert "in the aid, on both paths, they also send the documents of the unseen made-up cases" in readme
    for text in (manual, readme):
        assert "never a document of the unseen made-up cases" not in text and "Unlike the stand-in, they never send" not in text
        assert "It is not used in the evaluation." not in text
    assert "the reader chosen on the settings tab, `azure_openai` or `foundry`, with the deployment of the settings" in manual
    assert "never a key, an endpoint or a resource" in manual


def test_the_places_that_offer_the_tab_s_services_do_not_bind_them_to_the_files_of_the_package():
    """The final review's dm-1: since the runner's reader of a service chosen on the tab also sends, in the aid, the documents of the
    manifest of the unseen cases, no place that offers the two services says "of the package only" any more. The page's help under
    the choice, the reader row of section 3.2, section 3.14, step 3 of section 3.15, the folder's packages in section 3.16 and the
    README's reader paragraph say "made-up documents", as the labels of the choice do, and point to "The guard" of section 3.15,
    which says exactly what is sent."""
    manual = manual_sections()
    readme = Path("aid/README.md").read_text(encoding="utf-8")
    places = {
        "help nl": STRINGS["nl"]["settings_ai_service_help"], "help en": STRINGS["en"]["settings_ai_service_help"],
        "3.2": next(line for line in manual["3.2"].splitlines() if line.startswith("| `reader` |")),
        "3.14": next(line for line in manual["3.14"].splitlines() if line.startswith("**Company mail stays in the company.**")),
        "3.15 step 3": next(line for line in manual["3.15"].splitlines() if line.startswith("3. Under \"Documenten lezen met\"")),
        "3.16": next(line for line in manual["3.16"].splitlines() if "the Anthropic library included (since 26 November)" in line),
        "README": next(line for line in readme.splitlines() if line.startswith("`reader` says how the documents are read")),
    }
    assert "(wat er wordt verstuurd: Engelstalige handleiding, paragraaf 3.15, \"The guard\")" in places["help nl"]
    assert "(what exactly goes out: the manual, section 3.15, under \"The guard\")" in places["help en"]
    for place, text in places.items():
        assert "of the package" not in text and "van het pakket" not in text, place
        assert "made-up documents" in text or "verzonnen documenten" in text, place
        assert "The guard" in text, place


def test_ending_the_exploration_removes_a_key_typed_on_the_tab():
    """The final review's md-1 (the rest): ending the exploration covers a key typed on the settings tab as well as the window's
    variables: step 4 (step 8 before the gate's P2 put the tab first) and the end of "When the aid reads the variables and the test
    mode" say to press "Sleutel verwijderen", since every folder of the aid of this Windows user can read with that key."""
    ai = manual_sections()["3.15"]
    step = next(line for line in ai.splitlines() if line.startswith("4. Press "))
    assert step.index("\"Sleutel verwijderen\"") < step.index("end the exploration")     # the press while the page still runs (F1)
    end = ai[ai.index("To end the exploration, "):]
    end = end[:end.index("\n")]
    assert end.startswith("To end the exploration, press \"Sleutel verwijderen\" in the block of each service whose key you typed on "
                          "the settings tab (while that service reads, this also writes \"zonder AI (parser)\")")
    assert "every folder of the aid of this Windows user can read with such a key" in end
    assert end.index("\"Sleutel verwijderen\"") < end.index("press Ctrl+C")


def test_the_documents_keep_the_resolution_of_the_merge():
    """The review's folder-docs-miss-2: no sentence of the manual or the README that the merge of 26 November resolved away comes back
    (a Python without the Anthropic library, the services without fields of their own on the tab, the refusal while the settings name
    the work mailbox, the paragraph "No mailbox", the old sentence that only AID_STAND_IN switches them on), and the manual has one
    paragraph "The guard"."""
    manual = Path("aid/MANUAL.md").read_text(encoding="utf-8")
    readme = Path("aid/README.md").read_text(encoding="utf-8")
    for text in (manual, readme):
        for words in ("has no Anthropic library", "no fields of their own on the settings tab",
                      "while the settings name a part of the work mailbox", "while the settings name any part of the work mailbox",
                      "\"No mailbox\" below", "works without a mailbox",
                      "They stay off unless `AID_STAND_IN` names one of them (`azure_openai` or `foundry`), and without that the aid "
                      "behaves as before."):
            assert words not in text, words
    assert manual.count("**The guard.**") == 1
    guard = manual[manual.index("**The guard.**"):]
    guard = guard[:guard.index("\n\n")]
    assert ("(\"Copilot testen\", the choice of a service under \"Documenten lezen met\", or, while that service reads, the save of its "
            "block, \"Azure OpenAI opslaan\" or \"Foundry opslaan\")") in guard          # the review's merge-docs-miss-1


def test_the_manual_and_the_readme_say_what_a_save_does_and_does_not_do():
    manual, guide = manual_sections()["2.8"], manual_sections()["7"]
    # what was checked before a save keeps its outcome, and a cart is checked anew only when the cart itself changes: on the same day,
    # since the capture server answers the same cart from its case for the rest of that day only (the same page byte for byte on any day)
    assert "keeps its outcome" in manual and "on the same day a cart is checked anew, with the new values, only when the cart itself changes" in manual
    assert "the same page on any day, the same cart on the same day" in manual
    assert "houdt zijn uitkomst" in guide and "op dezelfde dag pas opnieuw gecontroleerd als de winkelwagen zelf verandert" in guide
    # the name, the address and the language hold for the request to the approver too, and the name stands under "Purchasing" in English
    assert "\"Purchasing\"" in manual and "copy of every question and of the request to the approver" in manual
    assert "of the messages to suppliers and to the approver" in manual
    # the days are counted from the delivery date of the purchase order's line, with one worked example
    assert "counted from the delivery date of the purchase order's line" in manual and "3 December" in manual and "4 December" in manual
    assert "geteld vanaf de leverdatum van de regel op de inkooporder" in guide
    # no questions by itself, and a question the buyer chooses on the review tab is sent
    assert "by itself" in manual and "is still sent to the supplier" in manual and "uit zichzelf" in guide and "gaat wel naar de leverancier" in guide
    # a save writes only what the buyer changed
    assert "writes only the fields you changed" in manual and "alleen wat u hebt gewijzigd" in guide
    # the line of a file that cannot be read names a field of the tab by its label and a setting of the installation by its name
    assert "by its label on the tab, or by the setting's name for a setting the installation sets" in manual
    assert "(a field of the tab by its label, any other setting by its name)" in manual_sections()["3.2"]
    readme = Path("aid/README.md").read_text(encoding="utf-8")
    choice = readme.index("\"Na elke zaak\"")                 # the walk-through's digest after every case: the page of live/, not of demo/
    assert "python3 -m aid.review --settings live/settings.json" in readme[choice - 260:choice]
    for text in (Path("aid/MANUAL.md").read_text(encoding="utf-8"), readme):
        assert "—" not in text                           # no em-dash


# --- the connection to Exact, part 1: the layout of the purchase order PDF set from a sample (Task 32) ---

SLOT_NAMES = tuple(f"slot{n}" for n in range(1, SLOTS + 1))
EXACT_OPENED = ("state", *EXACT_FORM, "title_word", "title_row", *SLOT_NAMES, "senders", "filled", "title_note")   # the fill, in its order
SAMPLE_SHOWN = ("page", "sample_note", "summary", "header", "lines", "problems", "note")       # what choosing a sample gives
TITLE_FOUND = ("title_row", *SLOT_NAMES, "title_note")                                          # what "Kopregel zoeken" gives
TESTED = ("summary", "header", "lines", "problems", "note")                                    # what "Testen" gives
EXACT_SAVED = ("note", "state", "filled", "summary", "header", "lines", "problems")            # what "Opslaan" gives
SENDERS = "inkoop@example.org, example.org"
NOTHING_SAVED = {"po_layout": None, "po_senders": []}          # what the block's form is filled with from a file without the two settings
MINE = {"exact_opened", "exact_sample_shown", "exact_title_found", "exact_tested", "exact_saved", "exact_state_shown", "exact_relabel"}


def exact_args(sample, form: dict | None = None, meanings: list | None = None, senders: str = SENDERS, language: str = "nl",
               filled: dict | None = NOTHING_SAVED) -> list:
    """The inputs of "Testen" and "Opslaan": the sample as the page library hands it over (a path), the fields of the form, the title
    row found, the SLOTS dropdowns (those beyond the title row empty), the senders, what the form was filled with (the two settings as
    the file held them), then the page's language."""
    form = ANDERS_FORM if form is None else form
    meanings = list(ANDERS_MEANINGS if meanings is None else meanings)
    return [None if sample is None else str(sample), *[form[field] for field in EXACT_FORM], form["title_row"],
            *(meanings + [None] * (SLOTS - len(meanings))), senders, filled, language]


def edited_anders(tmp_path: Path, edit, name: str) -> Path:
    """The second made-up PO after `edit` has changed the rows of its pages (tryout_po_pages of the generator)."""
    pages = tryout_po_pages()
    edit(pages)
    path = tmp_path / name
    path.write_bytes(pdf_bytes(pages, "edited try-out PO"))
    return path


def test_the_sample_shows_its_lines_and_the_title_row_its_dropdowns(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    shown = named(SAMPLE_SHOWN, handler(page, "exact_sample_shown")(str(ANDERS_PO), "nl"))
    assert shown["page"]["headers"] == ["Regel", "Tekst"] and shown["page"]["data"] == page_lines(ANDERS_PO)
    assert shown["page"]["data"][2] == ["3", "Proefleverancier S23"] and shown["sample_note"] == ""
    assert (shown["summary"], shown["problems"], shown["note"], shown["lines"]["value"]["data"]) == ("", "", "", [])     # an earlier reading goes
    found = named(TITLE_FOUND, handler(page, "exact_title_found")(str(ANDERS_PO), "Artikelcode", [], *[None] * SLOTS, "nl"))
    assert found["title_row"] == ANDERS_LAYOUT.title_row and found["title_note"] == nl["exact_title_found"]
    slots = [found[name] for name in SLOT_NAMES]
    assert [slot["label"] for slot in slots[:8]] == ANDERS_LAYOUT.title_row and [slot["visible"] for slot in slots] == [True] * 8 + [False] * 12
    assert slots[0]["choices"] == [(nl[f"exact_meaning:{meaning}"], meaning) for meaning in MEANINGS] and [s["value"] for s in slots] == [None] * 20
    # the same title row found again keeps what was chosen; another title row starts empty
    chosen = [*ANDERS_MEANINGS, *[None] * 12]
    again = named(TITLE_FOUND, handler(page, "exact_title_found")(str(ANDERS_PO), "Benaming", ANDERS_LAYOUT.title_row, *chosen, "nl"))
    assert [again[name]["value"] for name in SLOT_NAMES[:8]] == ANDERS_MEANINGS
    other = named(TITLE_FOUND, handler(page, "exact_title_found")(str(madeup_out / "MU01_po_v1.pdf"), "Artikel", ANDERS_LAYOUT.title_row, *chosen, "nl"))
    assert other["title_row"] == MADEUP_LAYOUT.title_row and [other[name]["value"] for name in SLOT_NAMES[:8]] == [None] * 8
    # a word on no line of page 1, a scan, no sample, and a title row of more than 20 words leave the title row and the dropdowns
    long = tmp_path / "long.pdf"
    long.write_bytes(pdf_bytes([[Row([Text(0, "Bestelnummer: X-1")]), Row([Text(0, " ".join(f"K{n}" for n in range(1, 22)))])]], "long"))
    for sample, word, note in ((ANDERS_PO, "Artikel", nl["exact_title_missing"]), (madeup_out / "MU05_conf.pdf", "Artikel", nl["exact_problem:scan"]),
                               (None, "Artikel", nl["exact_problem:no_sample"]), (long, "K3", nl["exact_title_long"])):
        kept = named(TITLE_FOUND, handler(page, "exact_title_found")(None if sample is None else str(sample), word, ANDERS_LAYOUT.title_row,
                                                                     *chosen, "nl"))
        assert kept["title_note"] == note and kept["title_row"] == ANDERS_LAYOUT.title_row and [kept[n] for n in SLOT_NAMES] == [SAME] * 20, note
    assert nl["exact_title_found"] == "Kopregel gevonden. Kies bij elk woord wat er in die kolom staat."
    assert nl["exact_title_missing"] == "Op de eerste pagina staat geen regel met dit woord."
    scan = named(SAMPLE_SHOWN, handler(page, "exact_sample_shown")(str(madeup_out / "MU05_conf.pdf"), "en"))
    assert (scan["page"]["headers"], scan["page"]["data"], scan["sample_note"]) == (["Line", "Text"], [], en["exact_problem:scan"])
    gone = named(SAMPLE_SHOWN, handler(page, "exact_sample_shown")(None, "nl"))          # the sample taken away again
    assert (gone["page"]["data"], gone["sample_note"]) == ([], "")


def test_testing_writes_nothing(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, authorization_limit="777.77", **BUYER)
    os.utime(path, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    before = path.read_bytes()
    nl, en = STRINGS["nl"], STRINGS["en"]
    result = named(TESTED, handler(page, "exact_tested")(*exact_args(ANDERS_PO)))
    assert result["summary"] == nl["exact_read"].format(n=12, answer=nl["exact_yes"]) and result["note"] == ""
    assert result["summary"].startswith("Het voorbeeld is gelezen: 12 orderregels; het totaal is te berekenen: ja.")
    assert result["header"]["headers"] == [nl["exact_read_what"], nl["exact_read_value"]]
    assert result["header"]["data"][:2] == [["Inkoopordernummer", "IB-2600417"], ["Datum", "2026-11-03 (03-11-2026)"]]
    assert result["lines"]["value"]["headers"] == line_headers("nl", ANDERS_LAYOUT) and len(result["lines"]["value"]["data"]) == 12
    assert result["lines"]["value"]["data"][0] == ["1", "10", "pc (st)", "KM-2301", "Kogelkraan DN25 messing", "2026-11-16 (16-11-2026)", "12.5 (12,50)"]
    assert result["problems"] == f"- {nl['exact_warning:continued'].format(page=2)}"     # page 2 has no title row
    # never the authorization limit, nor whether the total is above it (the total is 4.417,85, above the limit of the file)
    flat = json.dumps(result, ensure_ascii=False)
    assert not any(text in flat for text in ("777", "4417", "4.417", "fiat", "Fiat", "grens", "limiet", "boven de"))
    unpriced = named(TESTED, handler(page, "exact_tested")(*exact_args(ANDERS_PO, ANDERS_FORM | {"per_piece": False}, language="en")))
    assert unpriced["summary"] == en["exact_read"].format(n=12, answer=en["exact_no"]) and unpriced["summary"].endswith("press Save the layout.")
    # a form that gives no layout reads nothing and says why, in the note
    refused = named(TESTED, handler(page, "exact_tested")(*exact_args(ANDERS_PO, ANDERS_FORM | {"po_label": ""}, senders="Inkoop")))
    assert refused["note"] == " ".join([nl["exact_problem:po_label"], nl["exact_problem:sender"].format(text="Inkoop")])
    assert (refused["summary"], refused["lines"]["value"]["data"], refused["problems"]) == ("", [], "")
    assert path.read_bytes() == before and path.stat().st_mtime_ns == 1_700_000_000_000_000_000
    assert not (tmp_path / "po_store").exists() and not (tmp_path / "inbox").exists()


def test_saving_writes_the_layout_and_the_senders_and_keeps_every_other_key(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **(BUYER | {"po_layout": None, "po_senders": [], "review_url": "http://localhost:7860"}))
    text, before = path.read_text(encoding="utf-8"), held(path)
    nl = STRINGS["nl"]
    result = named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(ANDERS_PO)))
    assert result["note"] == nl["exact_saved"] and nl["exact_state_set"] in result["state"]
    assert result["summary"] == nl["exact_read"].format(n=12, answer=nl["exact_yes"])          # the reading the save checked
    assert result["filled"] == {"po_layout": TRYOUT_PO_LAYOUT, "po_senders": ["inkoop@example.org", "example.org"]}   # what the form now holds
    after = held(path)
    assert after["po_layout"] == TRYOUT_PO_LAYOUT and list(after["po_layout"]) == list(TRYOUT_PO_LAYOUT)
    assert after["po_senders"] == ["inkoop@example.org", "example.org"] and list(after) == list(before)
    # the two values are replaced where they stand, in the file's indentation; every other character of the file is kept
    def written(value) -> str:
        return json.dumps(value, indent=4).replace("\n", "\n    ")
    assert path.read_text(encoding="utf-8") == text.replace('"po_layout": null', f'"po_layout": {written(TRYOUT_PO_LAYOUT)}').replace(
        '"po_senders": []', f'"po_senders": {written(["inkoop@example.org", "example.org"])}')
    saved = load_settings(path)
    assert saved.po_layout == ANDERS_LAYOUT and company_values(saved) == ["po_layout is set", "po_senders is not empty"]    # no share link now
    # the same save again, from the form as the first save left it, writes nothing
    os.utime(path, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    assert named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(ANDERS_PO, filled=result["filled"])))["note"] == nl["exact_saved"]
    assert path.stat().st_mtime_ns == 1_700_000_000_000_000_000
    # a file without the two keys gets them at its end, in this order; empty senders are an empty list
    path, page, made = tab(tmp_path / "lacking", madeup_out, **BUYER)
    before = held(path)
    assert named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(ANDERS_PO, senders=" ")))["note"] == nl["exact_saved"]
    after = held(path)
    assert list(after) == [*before, "po_layout", "po_senders"] and after["po_senders"] == [] and {key: after[key] for key in before} == before


def test_after_a_save_the_next_pass_files_the_purchase_orders_that_stayed_in_the_watched_folder(tmp_path, madeup_out):
    """A PO PDF that the aid cannot read without the layout stays in the watched folder as an error (its title "Inkooporder" makes it
    a PO); once the layout is saved, the next pass, which reads the settings file again, files it."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    shutil.copy(edited_anders(tmp_path, lambda pages: setattr(pages[0][1].texts[0], "text", "Inkooporder"), "exact_po.pdf"), inbox / "exact_po.pdf")
    store = PoStore(tmp_path / "po_store")
    first = scan_folder(inbox, store, tmp_path / "cases", load_settings(path), datetime(2026, 11, 12, 9, 0))
    assert first.stored_pos == [] and first.skipped[0][0] == "exact_po.pdf" and first.skipped[0][1].startswith("error:")
    assert (inbox / "exact_po.pdf").exists()
    assert named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(ANDERS_PO)))["note"] == STRINGS["nl"]["exact_saved"]
    second = scan_folder(inbox, store, tmp_path / "cases", load_settings(path), datetime(2026, 11, 12, 9, 1))
    assert second.stored_pos == ["IB-2600417"] and not (inbox / "exact_po.pdf").exists()
    assert store.versions("IB-2600417")[0].document.reader == "po_pdf:layout"
    state = handler(page, "exact_state_shown")("nl")
    assert STRINGS["nl"]["exact_state_known"].split("{count}")[0] + "1." in state and "IB-2600417" in state


def test_a_refused_save_writes_nothing_and_names_the_problem(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    before = path.read_bytes()
    nl, en = STRINGS["nl"], STRINGS["en"]
    titled = edited_anders(tmp_path, lambda pages: setattr(pages[0][1].texts[0], "text", "Orderbevestiging"), "titled.pdf")
    two = edited_anders(tmp_path, lambda pages: setattr(pages[1][0].texts[0], "text", "Bestelnummer: IB-2600999"), "two.pdf")
    two_pos = nl["exact_problem:two_pos"].format(places="regel 6 van de eerste pagina en pagina 2")
    c01 = SAMPLES / "c01_dutch_numbers.pdf"
    cases = [(exact_args(None), [nl["exact_problem:no_sample"]]),
             (exact_args(ANDERS_PO, senders="Inkoop <inkoop@example.org>"), [nl["exact_problem:sender"].format(text="Inkoop <inkoop@example.org>")]),
             (exact_args(ANDERS_PO, meanings=ANDERS_MEANINGS[:7]), [nl["exact_problem:meanings"]]),
             (exact_args(ANDERS_PO, ANDERS_FORM | {"po_label": " "}), [nl["exact_problem:po_label"]]),
             (exact_args(madeup_out / "MU01_po_v1.pdf"), [nl["exact_problem:title_differs"], nl["exact_problem:no_number"]]),
             (exact_args(madeup_out / "MU05_conf.pdf"), [nl["exact_problem:scan"]]),
             (exact_args(titled), [nl["exact_problem:confirmation"].format(line=2)]),
             (exact_args(two), [two_pos]),
             (exact_args(c01, ERP_FORM | {"numbers": "point"}, ERP_MEANINGS), [nl["exact_problem:convention_comma"].format(column="Prijs")])]
    for args, problems in cases:
        result = named(EXACT_SAVED, handler(page, "exact_saved")(*args))
        assert result["note"] == nl["exact_not_saved"].format(problems=" ".join(problems)), problems
        assert result["state"] == SAME and result["filled"] == NOTHING_SAVED and path.read_bytes() == before, problems
    shown = named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(two)))                # the reading shows the refusal below the tables
    assert shown["problems"].splitlines() == [f"- {two_pos}", f"- {nl['exact_warning:continued'].format(page=2)}"]
    assert "IB-2600999" not in shown["problems"] + shown["note"]
    english = named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(None, language="en")))
    assert english["note"] == en["exact_not_saved"].format(problems=en["exact_problem:no_sample"]) == "Not saved: Choose a sample first."
    assert nl["exact_not_saved"] == "Niet opgeslagen: {problems}" and nl["exact_problem:no_sample"] == "Kies eerst een voorbeeld."
    by_hand(path, price_pct="x")                                                           # a settings file that cannot be read
    broken = path.read_bytes()
    result = named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(ANDERS_PO)))
    assert result["note"] == unreadable("nl", nl["settings_field:price_pct"]) and path.read_bytes() == broken


def test_the_block_reopens_with_the_saved_layout(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    empty = named(EXACT_OPENED, handler(page, "exact_opened")("nl"))
    assert {field: empty[field] for field in EXACT_FORM} == {field: "" for field in EXACT_FORM} | {"numbers": "comma", "per_piece": False}
    assert (empty["title_word"], empty["title_row"], empty["senders"]) == ("", [], "") and nl["exact_state_unset"] in empty["state"]
    assert [empty[name]["visible"] for name in SLOT_NAMES] == [False] * 20 and (empty["filled"], empty["title_note"]) == (NOTHING_SAVED, "")
    handler(page, "exact_saved")(*exact_args(ANDERS_PO))
    again = build_app(deps(tmp_path, madeup_out).model_copy(update={"settings": load_settings(path)}), settings_file=path, session=FakeSession())
    shown = named(EXACT_OPENED, handler(again, "exact_opened")("en"))
    assert {field: shown[field] for field in EXACT_FORM} == {field: ANDERS_FORM[field] for field in EXACT_FORM}
    assert (shown["title_word"], shown["title_row"], shown["senders"]) == ("Artikelcode", ANDERS_LAYOUT.title_row, SENDERS)
    assert [shown[name]["label"] for name in SLOT_NAMES[:8]] == ANDERS_LAYOUT.title_row
    assert [shown[name]["value"] for name in SLOT_NAMES] == [*ANDERS_MEANINGS, *[None] * 12]
    assert [shown[name]["visible"] for name in SLOT_NAMES] == [True] * 8 + [False] * 12
    assert shown["slot1"]["choices"] == [(en[f"exact_meaning:{meaning}"], meaning) for meaning in MEANINGS] and en["exact_state_set"] in shown["state"]
    assert shown["filled"] == {"po_layout": TRYOUT_PO_LAYOUT, "po_senders": ["inkoop@example.org", "example.org"]} and shown["title_note"] == ""
    # the reopened form is tested as it is: no new search of the title row is needed
    form = {field: shown[field] for field in EXACT_FORM} | {"title_row": shown["title_row"]}
    tested = named(TESTED, handler(again, "exact_tested")(*exact_args(ANDERS_PO, form, [shown[name]["value"] for name in SLOT_NAMES], shown["senders"],
                                                                      filled=shown["filled"])))
    assert tested["summary"] == nl["exact_read"].format(n=12, answer=nl["exact_yes"])
    # a layout written into the file by hand opens the same way
    path, page, made = tab(tmp_path / "by_hand", madeup_out, **(BUYER | {"po_layout": TRYOUT_PO_LAYOUT, "po_senders": ["example.org"]}))
    by_file = named(EXACT_OPENED, handler(page, "exact_opened")("nl"))
    assert by_file["po_label"] == "Bestelnummer" and by_file["supplier_line"] == "3" and by_file["senders"] == "example.org"


def test_the_block_offers_nothing_on_a_share_link_or_without_a_settings_file(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, share=True, **BUYER)
    assert not {getattr(f.fn, "__name__", "") for f in page.fns.values()} & MINE
    labels = {getattr(block, "label", None) for block in page.blocks.values()}
    assert not labels & {STRINGS["nl"]["exact_title"], STRINGS["nl"]["exact_sample"], STRINGS["nl"]["exact_field:po_label"]}
    assert not {getattr(f.fn, "__name__", "") for f in build_app(deps(tmp_path / "nofile", madeup_out)).fns.values()} & MINE
    own = tab(tmp_path / "own", madeup_out, **BUYER)[1]                                     # the page of this PC has them all
    assert MINE <= {getattr(f.fn, "__name__", "") for f in own.fns.values()}


def test_both_languages_hold_the_same_keys():
    nl, en = STRINGS["nl"], STRINGS["en"]
    mine = [key for key in nl if key.startswith("exact_")]
    assert set(nl) == set(en) and mine == [key for key in en if key.startswith("exact_")] and len(mine) > 60
    for key in mine:
        assert nl[key] and en[key], key
        assert re.findall(r"\{(\w+)\}", nl[key]) == re.findall(r"\{(\w+)\}", en[key]), key       # the same places for the same values
        assert not re.search(r"[—–_]", nl[key] + en[key]), key                                  # no dash, and no setting's name
    assert (nl["exact_title"], en["exact_title"]) == ("Koppeling met Exact", "Connection to Exact")
    assert nl["exact_intro"] == ("De assistent leest wat Exact zelf levert en verandert, zolang er geen verbinding is, zelf niets in Exact. Hier stelt u in hoe de documenten uit "
                                 "Exact eruitzien. Uw voorbeeldbestanden blijven op deze pc.")
    assert en["exact_intro"] == ("The assistant reads what Exact itself delivers and, until there is a connection, changes nothing in Exact. Here you set what the documents "
                                 "from Exact look like. Your sample files stay on this PC.")
    assert (nl["exact_part_po"], en["exact_part_po"]) == ("1. Inkooporders die Exact per e-mail stuurt (pdf)",
                                                          "1. Purchase orders that Exact sends by e-mail (PDF)")
    assert [nl[f"exact_meaning:{meaning}"] for meaning in MEANINGS] == [
        "Regelnummer", "Artikelcode", "Omschrijving", "Aantal", "Eenheid", "Prijs", "Prijs per (aantal)", "Korting in procenten", "Nettoprijs",
        "Leverdatum", "Hoort bij de kolom links ervan", "Niet nodig"]
    assert [en[f"exact_meaning:{meaning}"] for meaning in MEANINGS] == [
        "Line number", "Item code", "Description", "Quantity", "Unit", "Price", "Price per (number)", "Discount in percent", "Net price",
        "Delivery date", "Belongs to the column on its left", "Not needed"]
    assert [nl[f"exact_field:{field}"] for field in ("po_label", "date_label", "supplier_label", "supplier_line", "version_label", "currency_label",
                                                      "incoterm_label")] == [
        "Tekst voor het inkoopordernummer", "Tekst voor de datum (mag leeg)", "Tekst voor de leverancier",
        "Of: het nummer van de regel waarop alleen de leverancier staat",
        "Tekst voor het versienummer (leeg: de pdf noemt geen versie; de assistent nummert dan in de volgorde van binnenkomst)",
        "Tekst voor de valuta (mag leeg)", "Tekst voor de leveringsconditie (mag leeg)"]
    assert (nl["exact_sample"], nl["exact_page"], nl["exact_page_line"], nl["exact_page_text"]) == (
        "Voorbeeld: een inkooporder uit Exact als pdf", "De eerste pagina van het voorbeeld, regel voor regel", "Regel", "Tekst")
    assert (nl["exact_field:title_word"], nl["exact_find"], en["exact_find"]) == (
        "Een woord uit de kopregel boven de orderregels, bijvoorbeeld Artikel", "Kopregel zoeken", "Find title row")
    assert (nl["exact_field:table_end"], nl["exact_field:numbers"], nl["exact_numbers:comma"], nl["exact_numbers:point"]) == (
        "De tabel houdt op bij de regel met deze tekst (leeg: tot het eind)", "Getallen op de pdf", "1.234,50 (komma voor de decimalen)",
        "1,234.50 (punt voor de decimalen)")
    assert nl["exact_field:per_piece"] == "De pdf heeft geen kolom prijs per: elke prijs is per 1 stuk"
    assert (nl["exact_test"], nl["exact_save"], en["exact_test"], en["exact_save"]) == ("Testen", "Opmaak opslaan", "Test", "Save the layout")
    assert (nl["exact_reading"], nl["exact_state_title"], nl["exact_refresh"]) == ("Zo leest de assistent het voorbeeld", "Stand van de koppeling",
                                                                                  "Stand vernieuwen")
    assert nl["exact_read"] == ("Het voorbeeld is gelezen: {n} orderregels; het totaal is te berekenen: {answer}. Vergelijk de tabel met de "
                                "inkooporder in Exact. Klopt alles, druk dan op Opmaak opslaan.")
    assert nl["exact_saved"] == ("Opgeslagen. De assistent leest inkooporders in deze opmaak vanaf de volgende ronde, binnen een minuut. "
                                 "Inkooporders die nog in de bewaakte map liggen omdat de assistent ze niet kon lezen, worden dan opgenomen; "
                                 "andere geeft u opnieuw.")
    assert en["exact_saved"] == ("Saved. The assistant reads purchase orders in this layout from its next pass, within a minute. Purchase orders "
                                 "that still lie in the watched folder because it could not read them are then filed; give any others again.")
    # the texts of the review's rulings, word for word
    assert nl["exact_title_saved_long"] == ("De opgeslagen kopregel heeft meer dan 20 woorden; dat kan dit formulier niet tonen. De opmaak blijft "
                                            "gelden tot u een nieuwe opslaat.")
    assert en["exact_title_saved_long"] == ("The saved title row has more than 20 words, which this form cannot show. The layout stays in force "
                                            "until you save a new one.")
    assert (nl["exact_page_more"], en["exact_page_more"]) == ("De tabel toont de eerste {n} regels van de eerste pagina.",
                                                              "The table shows the first {n} lines of the first page.")
    assert nl["exact_changed"] == ("Niet opgeslagen: de koppeling is intussen op een andere plek gewijzigd. Open het tabblad Instellingen "
                                   "opnieuw en kijk de opmaak na.")
    assert en["exact_changed"] == "Not saved: the connection was changed elsewhere meanwhile. Open the tab Settings again and check the layout."
    assert nl["exact_problem:unopenable"] == "Dit pdf-bestand kan niet worden geopend. Sla het opnieuw op uit de e-mail en kies het nog eens."


def test_the_exact_block_is_wired_as_the_page_shows_it(tmp_path, madeup_out):
    """The built page itself: the block in a section of its own, after "Postvak en AI" and before the state of the assistant, its
    controls in their order, each field's help, and each handler's trigger, inputs and outputs."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    exact = section(page, "exact")
    assert isinstance(exact, gr.Tab) and (exact.elem_id, exact.label) == ("exact-block", nl["exact_title"])
    assert [child.id for child in exact.parent.children][-3:] == ["exact", "extras", "assistent"]

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]
    [fill] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "exact_opened"]
    states = {id(fill.outputs[EXACT_OPENED.index("title_row")]): "title row", id(fill.outputs[EXACT_OPENED.index("filled")]): "filled"}
    assert all(isinstance(fill.outputs[EXACT_OPENED.index(state)], gr.State) for state in ("title_row", "filled"))

    def name(component) -> str:
        if id(component) in states:
            return states[id(component)]
        if isinstance(component, gr.Button):
            return f"button {component.value}"
        if isinstance(component, (gr.Dataframe, gr.Markdown)) and component.elem_id:
            return component.elem_id
        return getattr(component, "label", None) or str(getattr(component, "value", ""))

    def bound(fn_name: str) -> tuple:
        [f] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == fn_name]
        return (sorted((name(page.blocks[block]) if block != page._id else "page", event) for block, event in f.targets),
                [name(component) for component in f.inputs], [name(component) for component in f.outputs])

    fields = [nl[f"exact_field:{field}"] for field in ("po_label", "date_label", "supplier_label", "supplier_line", "version_label", "currency_label",
                                                        "incoterm_label")]
    form = [*fields, nl["exact_field:table_end"], nl["exact_field:numbers"], nl["exact_field:per_piece"]]       # in the order of FORM
    slots = [str(n) for n in range(1, SLOTS + 1)]
    reading = ["exact-summary", "exact-header", "exact-lines", "exact-problems"]
    sample, word, senders, page_language = nl["exact_sample"], nl["exact_field:title_word"], nl["exact_field:senders"], nl["language"]
    order = [block for block in inside(exact) if isinstance(block, (gr.Markdown, gr.Textbox, gr.Radio, gr.Button, gr.Dataframe, gr.Dropdown,
                                                                     gr.Checkbox, gr.File))]
    names = [name(block) for block in order]
    # the settings redesign (plan of 3 December 2026, Task 6): the overview first, with the switch of the test mode in its last row; then
    # part 1 as a view of its own (its way back, its title, the sample and its line in step 1, the fields in step 2, the reading in
    # step 3, the first page of the sample beside the steps, and the save bar), the number recognition as the next view, and the way
    # back of part 2's view
    back = f"button {nl['exact_title']}"
    assert names[:names.index(f"### {nl['exact_part_export']}")] == [                # part 1, up to part 2 (Task 39)
        nl["exact_intro"], f"### {nl['exact_state_title']}", "exact-state", f"button {nl['exact_refresh']}", nl["tryout_switch"],
        "exact-switch-note", back, f"### {nl['exact_part_po']}", sample, "exact-sample-note", *fields, word, f"button {nl['exact_find']}", "exact-title-note", *slots,
        nl["exact_field:table_end"], nl["exact_field:numbers"], nl["exact_field:per_piece"], senders, f"### {nl['exact_reading']}", *reading,
        "exact-page", f"button {nl['exact_test']}", f"button {nl['exact_save']}", "exact-note",
        back, f"### {nl['exact_numbers_title']}", nl["exact_field:po_words"], nl["exact_field:po_digits_least"],
        nl["exact_field:po_digits_most"], f"button {nl['exact_po_number_save']}", "exact-number-note", back]
    # the fill at the load and at each select of the settings tab, as the buyer's part (ruling L6)
    assert bound("exact_opened") == ([(nl["settings_tab"], "select"), ("page", "load")], [page_language],
                                     ["exact-state", *form, word, "title row", *slots, senders, "filled", "exact-title-note"])
    assert bound("exact_sample_shown") == ([(sample, "change")], [sample, page_language], ["exact-page", "exact-sample-note", *reading, "exact-note"])
    assert bound("exact_title_found") == ([(f"button {nl['exact_find']}", "click")], [sample, word, "title row", *slots, page_language],
                                          ["title row", *slots, "exact-title-note"])
    inputs = [sample, *form, "title row", *slots, senders, "filled", page_language]
    assert bound("exact_tested") == ([(f"button {nl['exact_test']}", "click")], inputs, [*reading, "exact-note"])
    assert bound("exact_saved") == ([(f"button {nl['exact_save']}", "click")], inputs, ["exact-note", "exact-state", "filled", *reading])
    assert bound("exact_state_shown") == ([(f"button {nl['exact_refresh']}", "click")], [page_language], ["exact-state"])
    assert bound("exact_relabel")[0] == [(page_language, "change")]
    [lines] = [block for block in inside(exact) if getattr(block, "elem_id", None) == "exact-lines"]          # ruling L10: a width for each column
    assert len(lines.column_widths) == len(line_headers("nl")) and sum(float(width.rstrip("%")) for width in lines.column_widths) == 100
    shown = {block.label: block for block in inside(exact) if getattr(block, "label", None)}
    # the settings redesign (Task 6, design 7.2): the labels share one short help line above them, table_end and senders have a
    # short help beside the label; today's whole helps folded (aid/tests/test_exact_overview.py)
    assert [shown[label].info for label in fields] == [None] * 7
    assert (shown[nl["exact_field:table_end"]].info, shown[senders].info) == (nl["exactview:short:table_end"], nl["exactview:short:senders"])
    assert shown[nl["exact_field:numbers"]].choices == [(nl["exact_numbers:comma"], "comma"), (nl["exact_numbers:point"], "point")]
    assert shown[sample].file_types is None and shown[nl["exact_page"]].elem_id == "exact-page"      # any file reaches the handler (M3)
    assert all(block.interactive is False for block in inside(exact) if isinstance(block, gr.Dataframe))
    assert [block.visible for block in inside(exact) if isinstance(block, gr.Dropdown)][:SLOTS] == [False] * SLOTS     # until a title row is found


RELABELLED = ("block", "intro", "state_title", "state", "refresh", "part", "sample", "page", "sample_note", "po_label", "date_label",
              "supplier_label", "supplier_line", "version_label", "currency_label", "incoterm_label", "title_word", "find", "title_note", *SLOT_NAMES,
              "table_end", "numbers", "per_piece", "senders", "test", "save", "note", "reading", "summary", "header", "lines", "problems")


def test_switching_the_language_relabels_the_exact_block_and_keeps_what_is_chosen(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    shown = named(RELABELLED, handler(page, "exact_relabel")("en", str(ANDERS_PO), "point", ANDERS_LAYOUT.title_row, *ANDERS_MEANINGS, *[None] * 12))
    flat = json.dumps(shown, default=str, ensure_ascii=False)
    for key in ("exact_title", "exact_intro", "exact_field:po_label", "exactview:short:senders", "exact_test", "exact_state_unset", "exact_reading"):
        assert en[key] in flat, key
    assert nl["exact_field:po_label"] not in flat and nl["exactview:short:senders"] not in flat
    assert (shown["block"]["label"], shown["po_label"]["label"], shown["po_label"]["info"]) == (en["exact_title"], en["exact_field:po_label"],
                                                                                                None)
    assert shown["numbers"]["value"] == "point" and shown["numbers"]["choices"] == [(en["exact_numbers:comma"], "comma"),
                                                                                    (en["exact_numbers:point"], "point")]
    choices = [(en[f"exact_meaning:{meaning}"], meaning) for meaning in MEANINGS]
    assert [shown[name]["choices"] for name in SLOT_NAMES] == [choices] * SLOTS
    assert [shown[name]["value"] for name in SLOT_NAMES] == [*ANDERS_MEANINGS, *[None] * 12]       # what is chosen stays
    assert shown["page"]["label"] == en["exact_page"] and nl["exact_page"] not in flat                   # ruling L8: the table's label too
    assert shown["page"]["value"] == {"headers": ["Line", "Text"], "data": page_lines(ANDERS_PO)} and shown["sample_note"] == ""
    assert (shown["note"], shown["summary"], shown["problems"], shown["lines"]["value"]["data"]) == ("", "", "", [])     # tested again in English
    assert shown["lines"]["value"]["headers"] == line_headers("en")


def test_the_sample_is_read_where_the_page_library_put_it_and_copied_nowhere(tmp_path, madeup_out):
    """The page library hands the sample over as a file of its own temporary folder (gradio's GRADIO_TEMP_DIR, which the review
    command sets to <cases_root>/tmp, aid/review/__main__.py). Choosing, testing and saving read it there: no copy of it is made
    anywhere, nothing is filed and no case is opened."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    upload = tmp_path / "gradio" / "0a1b2c3d"
    upload.mkdir(parents=True)
    sample = upload / "ANDERS_po_v1.pdf"
    shutil.copy(ANDERS_PO, sample)
    digest = hashlib.sha256(sample.read_bytes()).hexdigest()
    handler(page, "exact_sample_shown")(str(sample), "nl")
    handler(page, "exact_title_found")(str(sample), "Artikelcode", [], *[None] * SLOTS, "nl")
    handler(page, "exact_tested")(*exact_args(sample))
    assert named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(sample)))["note"] == STRINGS["nl"]["exact_saved"]
    copies = [p for p in tmp_path.rglob("*") if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == digest]
    assert copies == [sample] and sorted(p.name for p in upload.iterdir()) == ["ANDERS_po_v1.pdf"]
    assert not (tmp_path / "po_store").exists() and not (tmp_path / "inbox").exists() and not list(tmp_path.glob("cases/IB-*"))


def test_the_manual_and_the_readme_say_how_the_layout_is_set_on_the_page():
    nl, manual = STRINGS["nl"], manual_sections()
    exact = manual["3.17"]
    for key in ("exact_title", "exact_part_po", "exact_sample", "exact_page", "exact_field:po_label", "exact_field:supplier_line",
                "exact_field:title_word", "exact_find", "exact_meaning:same", "exact_meaning:skip", "exact_field:table_end", "exact_field:numbers",
                "exact_field:per_piece", "exact_field:senders", "exact_test", "exact_save", "exact_reading", "exact_state_title", "exact_refresh"):
        assert f"\"{nl[key]}\"" in exact, key                                               # quoted word for word
    assert "the layout first, the mailbox second" in exact and "not on a shared screen" in exact and "ANDERS_po_v1.pdf" in exact
    assert "test walk" in exact and "B2" in exact and "\"Bestelnummer\"" in exact and "\"Artikelcode\"" in exact
    assert "3.17" in manual["3.12"] and "Until the trial read on the page exists" not in manual["3.12"]
    assert "3.17" in manual["2.8"] and "3.17" in manual["3.2"] and "`po_layout`, `po_senders`, `review_url`" not in manual["3.2"]
    readme = Path("aid/README.md").read_text(encoding="utf-8")
    assert nl["exact_title"] in readme and "section 3.17" in readme


# --- the review round of the block (rulings L2, L3, L6, L10, L11 and L12) ---

def test_a_saved_title_row_longer_than_the_form_opens_without_its_dropdowns(tmp_path, madeup_out):
    """Ruling L2: a layout written into the file with a title row of more than 20 words, which the reader takes, opens the block without
    the title row and its dropdowns, with the line that says so and every other field as saved; the fill gives one value per output, so
    gradio can send it, and the layout stays in force: a save of that form has no title row and is refused."""
    import asyncio
    nl = STRINGS["nl"]
    layout = {"po_label": "Bestelnummer", "date_label": "Besteldatum", "title_row": [f"K{n}" for n in range(1, 23)],
              "columns": ["item_code", "quantity"] + ["skip"] * 20, "decimal_comma": False}
    path, page, made = tab(tmp_path, madeup_out, **(BUYER | {"po_layout": layout, "po_senders": ["inkoop@example.org"]}))
    [fill] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "exact_opened"]
    out = handler(page, "exact_opened")("nl")
    assert len(out) == len(fill.outputs)
    asyncio.run(page.postprocess_data(fill, list(out), None))                       # no TypeError: each value fits its output
    shown = named(EXACT_OPENED, out)
    assert shown["title_row"] == [] and [shown[name]["visible"] for name in SLOT_NAMES] == [False] * SLOTS
    assert shown["title_note"] == nl["exact_title_saved_long"] and nl["exact_state_set"] in shown["state"]
    assert (shown["po_label"], shown["date_label"], shown["numbers"], shown["senders"]) == ("Bestelnummer", "Besteldatum", "point", "inkoop@example.org")
    before = path.read_bytes()
    form = {field: shown[field] for field in EXACT_FORM} | {"title_row": shown["title_row"]}
    note = handler(page, "exact_saved")(*exact_args(ANDERS_PO, form, [], shown["senders"], filled=shown["filled"]))[0]
    assert note == nl["exact_not_saved"].format(problems=nl["exact_problem:no_title"]) and path.read_bytes() == before


def test_the_table_says_when_it_shows_only_the_first_lines_of_the_first_page(tmp_path, madeup_out):
    """Ruling L3: a first page of more lines than the table shows gets the line under the table, in the page's language."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    many, sixty = tmp_path / "many.pdf", tmp_path / "sixty.pdf"
    for pdf, count in ((many, 65), (sixty, 60)):
        pdf.write_bytes(pdf_bytes([[Row([Text(0, f"Regel {n}", "Helvetica", 5)]) for n in range(1, count + 1)]], "made-up page"))
    shown = named(SAMPLE_SHOWN, handler(page, "exact_sample_shown")(str(many), "nl"))
    assert len(shown["page"]["data"]) == 60 and shown["page"]["data"][-1] == ["60", "Regel 60"]
    assert shown["sample_note"] == STRINGS["nl"]["exact_page_more"].format(n=60) == "De tabel toont de eerste 60 regels van de eerste pagina."
    assert named(SAMPLE_SHOWN, handler(page, "exact_sample_shown")(str(sixty), "nl"))["sample_note"] == ""         # all 60 shown
    relabelled = named(RELABELLED, handler(page, "exact_relabel")("en", str(many), "comma", [], *[None] * SLOTS))
    assert relabelled["sample_note"] == "The table shows the first 60 lines of the first page."


def test_a_save_from_a_form_the_file_no_longer_holds_is_refused_and_selecting_the_tab_fills_it_again(tmp_path, madeup_out):
    """Ruling L6: the block keeps what its form was filled with (at the load, at each select of the settings tab and after each save).
    A save from a form that another browser tab overtook writes nothing and says so; the tab selected again shows the file and saves."""
    nl = STRINGS["nl"]
    path, page, made = tab(tmp_path, madeup_out, **(BUYER | {"po_layout": TRYOUT_PO_LAYOUT, "po_senders": ["inkoop@example.org"]}))
    first, second = (named(EXACT_OPENED, handler(page, "exact_opened")("nl")) for _ in range(2))      # two browser tabs
    assert first["filled"] == second["filled"] == {"po_layout": TRYOUT_PO_LAYOUT, "po_senders": ["inkoop@example.org"]}
    saved = named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(ANDERS_PO, senders="inkoop@example.org, orders.example.org",
                                                                         filled=first["filled"])))
    assert saved["note"] == nl["exact_saved"] and saved["filled"]["po_senders"] == ["inkoop@example.org", "orders.example.org"]
    before = path.read_bytes()
    stale = named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(ANDERS_PO, senders="inkoop@example.org", filled=second["filled"])))
    assert (stale["note"], stale["state"], stale["filled"]) == (nl["exact_changed"], SAME, second["filled"]) and path.read_bytes() == before
    again = named(EXACT_OPENED, handler(page, "exact_opened")("nl"))                     # the settings tab selected again in tab 2
    assert again["senders"] == "inkoop@example.org, orders.example.org" and again["filled"] == saved["filled"]
    landed = named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(ANDERS_PO, senders="inkoop@example.org", filled=again["filled"])))
    assert landed["note"] == nl["exact_saved"] and held(path)["po_senders"] == ["inkoop@example.org"]
    by_hand(path, po_layout=TRYOUT_PO_LAYOUT | {"table_end": "Totaal exclusief btw"})        # the layout counts too: changed in the file
    refused = named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(ANDERS_PO, filled=landed["filled"])))
    assert refused["note"] == nl["exact_changed"] and held(path)["po_layout"]["table_end"] == "Totaal exclusief btw"
    assert handler(page, "exact_saved")(*exact_args(ANDERS_PO, filled=None))[0] == nl["exact_changed"]     # a fill the page no longer knows


def test_the_table_of_order_lines_gives_each_column_a_width_inside_the_block(tmp_path, madeup_out):
    """Ruling L10: the table of order lines carries a width for each of its columns, together the whole width of the block, so that
    its cells wrap inside it; the widest column is the description's."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    for args in (exact_args(ANDERS_PO), exact_args(SAMPLES / "c01_dutch_numbers.pdf", ERP_FORM, ERP_MEANINGS), exact_args(None)):
        lines = named(TESTED, handler(page, "exact_tested")(*args))["lines"]
        widths = [int(width.rstrip("%")) for width in lines["column_widths"]]
        assert len(widths) == len(lines["value"]["headers"]) and sum(widths) == 100, lines["value"]["headers"]
    lines = named(TESTED, handler(page, "exact_tested")(*exact_args(ANDERS_PO)))["lines"]
    widths = dict(zip(lines["value"]["headers"], [int(width.rstrip("%")) for width in lines["column_widths"]]))
    assert max(widths, key=widths.get) == "Omschrijving" and len(widths) == 7


def test_a_pdf_that_cannot_be_opened_is_named_in_every_handler_that_opens_it(tmp_path, madeup_out):
    """Ruling L11: a sample cut short gets the sentence that says what to do, never a class of the PDF library."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    cut = tmp_path / "cut.pdf"
    cut.write_bytes(ANDERS_PO.read_bytes()[:1500])
    shown = named(SAMPLE_SHOWN, handler(page, "exact_sample_shown")(str(cut), "nl"))
    assert (shown["sample_note"], shown["page"]["data"]) == (nl["exact_problem:unopenable"], [])
    found = named(TITLE_FOUND, handler(page, "exact_title_found")(str(cut), "Artikelcode", [], *[None] * SLOTS, "nl"))
    assert found["title_note"] == nl["exact_problem:unopenable"]
    assert named(TESTED, handler(page, "exact_tested")(*exact_args(cut)))["note"] == nl["exact_problem:unopenable"]
    before = path.read_bytes()
    saved = named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(cut)))
    assert saved["note"] == nl["exact_not_saved"].format(problems=nl["exact_problem:unopenable"]) and path.read_bytes() == before
    relabelled = named(RELABELLED, handler(page, "exact_relabel")("en", str(cut), "comma", [], *[None] * SLOTS))
    assert relabelled["sample_note"] == en["exact_problem:unopenable"]
    assert "Pdfminer" not in json.dumps([shown, found, saved, relabelled], default=str)


def test_the_summary_is_shown_only_when_the_trial_has_no_problem(tmp_path, madeup_out):
    """Ruling L12: "Klopt alles, druk dan op Opmaak opslaan" stands only above a reading without problems; a warning alone keeps it."""
    nl = STRINGS["nl"]
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    wrong = named(TESTED, handler(page, "exact_tested")(*exact_args(madeup_out / "MU01_po_v1.pdf")))
    assert wrong["summary"] == "" and wrong["problems"].splitlines() == [f"- {nl['exact_problem:title_differs']}",
                                                                        f"- {nl['exact_problem:no_number']}"]
    right = named(TESTED, handler(page, "exact_tested")(*exact_args(ANDERS_PO)))
    assert right["summary"] == nl["exact_read"].format(n=12, answer=nl["exact_yes"]) and right["problems"] != ""        # the page-2 warning
    refused = named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(madeup_out / "MU01_po_v1.pdf")))
    assert refused["summary"] == "" and refused["note"].startswith("Niet opgeslagen: ")


def test_the_manual_says_how_the_review_round_reads_a_sample():
    exact = manual_sections()["3.17"]
    assert "the first 60 lines" in exact and "\"1000 (1.000)\"" in exact and "\"1 (1.000)\"" in exact
    assert "\"Inkooporder:\"" in exact and "which is two purchase orders in one PDF" not in exact
    assert "another browser tab" in exact and "\"Klopt alles, druk dan op Opmaak opslaan\"" in exact


# --- the number recognition of part 1, and the count of the cases that wait for their purchase order (Task 36) ---

from aid.tests.helpers import cases_for_the_count  # noqa: E402

NUMBERS_OPENED = ("words", "least", "most", "filled")                        # the fill of the two fields, in its order
NUMBERS_SAVED = ("note", "words", "least", "most", "filled")                 # what "Nummerherkenning opslaan" gives
DEFAULT_PATTERN = Settings.model_fields["po_number_pattern"].default
DEFAULT_WORDS = "PO, Inkooporder, Bestelling, Bestellung, Order"
NUMBER_HANDLERS = {"exact_numbers_opened", "exact_numbers_saved", "exact_numbers_relabel"}


def words_shown(value: str, placeholder: str = "") -> dict:
    """The field of the words as a fill or a save gives it: its text, and the line that stands in it while it is empty."""
    return {"__type__": "update", "value": value, "placeholder": placeholder}


def test_the_two_fields_write_the_po_number_pattern_only(tmp_path, madeup_out):
    """Rule 11 and amendment 3: the two fields are filled from the file at the load and at each select of the settings tab, here with
    the five words and the six to eight digits of the default, which the file does not hold. "Nummerherkenning opslaan" writes
    po_number_pattern and nothing else, through update_settings_file: every other key keeps its bytes, the key the file lacks is added
    at its end, and the fields then show what the file holds. Fields as they were filled write nothing. A refused field writes nothing
    and is named by its label with its problem. A save from fields filled before the file's pattern changed is refused with the block's
    note, and the tab selected again fills them with the file as it is."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    fill = named(NUMBERS_OPENED, handler(page, "exact_numbers_opened")("nl"))
    assert fill == {"words": words_shown(DEFAULT_WORDS), "least": "6", "most": "8", "filled": DEFAULT_PATTERN}
    text, before = path.read_text(encoding="utf-8"), held(path)
    os.utime(path, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    same = named(NUMBERS_SAVED, handler(page, "exact_numbers_saved")(f" {DEFAULT_WORDS},", "6", " 8", DEFAULT_PATTERN, "nl"))
    assert same == {"note": nl["settings_buyer_unchanged"], "words": SAME, "least": SAME, "most": SAME, "filled": DEFAULT_PATTERN}
    assert path.stat().st_mtime_ns == 1_700_000_000_000_000_000
    pattern = r"(?i:Inkooporder|Uw\s+referentie)[\s:#.-]*(\d{6,10})(?!\d)"
    saved = named(NUMBERS_SAVED, handler(page, "exact_numbers_saved")("Inkooporder,Uw referentie", "6", "10", DEFAULT_PATTERN, "nl"))
    assert saved == {"note": nl["settings_buyer_saved"], "words": words_shown("Inkooporder, Uw referentie"), "least": "6", "most": "10",
                     "filled": pattern}
    after = held(path)
    assert list(after) == [*before, "po_number_pattern"] and {key: after[key] for key in before} == before and after["po_number_pattern"] == pattern
    assert path.read_text(encoding="utf-8").startswith(text[:text.rindex("\n}")]) and load_settings(path).po_number_pattern == pattern
    # refused: each problem by the label of its field, nothing written
    words, digits = nl["exact_field:po_words"], f"{nl['exact_field:po_digits_least']} {nl['exact_field:po_digits_most']}"
    written = path.read_bytes()
    for typed, problems in ((("", "6", "8"), [(words, nl["exact_problem:po_words"])]), (("Inkooporder", "0", "8"), [(digits, nl["exact_problem:po_digits"])]),
                            (("Inkooporder", "9", "8"), [(digits, nl["exact_problem:po_digits"])]),
                            (("", "", ""), [(words, nl["exact_problem:po_words"]), (digits, nl["exact_problem:po_digits"])])):
        refused = named(NUMBERS_SAVED, handler(page, "exact_numbers_saved")(*typed, pattern, "nl"))
        assert refused["note"] == nl["settings_buyer_refused"].format(fields="; ".join(f"{label}: {problem}" for label, problem in problems)), typed
        assert (refused["words"], refused["least"], refused["most"], refused["filled"]) == (SAME, SAME, SAME, pattern) and path.read_bytes() == written
    assert nl["settings_buyer_refused"].format(fields=f"{words}: {nl['exact_problem:po_words']}") == (
        "Niet opgeslagen: Woorden waar leveranciers uw inkoopordernummer achter zetten: vul minstens een woord in.")
    # the file's pattern changed after the fill (another browser tab, or the file itself): refused with the fields' own note (ruling N12)
    by_hand(path, po_number_pattern=r"(?i:Order)[\s:#.-]*(\d{6,8})(?!\d)")
    changed = path.read_bytes()
    stale = named(NUMBERS_SAVED, handler(page, "exact_numbers_saved")("Inkooporder", "6", "8", pattern, "nl"))
    assert (stale["note"], stale["filled"]) == (nl["exact_number_changed"], pattern) and path.read_bytes() == changed
    assert named(NUMBERS_SAVED, handler(page, "exact_numbers_saved")("Inkooporder", "6", "8", pattern, "en"))["note"] == en["exact_number_changed"]
    again = named(NUMBERS_OPENED, handler(page, "exact_numbers_opened")("en"))
    assert again == {"words": words_shown("Order"), "least": "6", "most": "8", "filled": r"(?i:Order)[\s:#.-]*(\d{6,8})(?!\d)"}
    english = named(NUMBERS_SAVED, handler(page, "exact_numbers_saved")("Order, PO", "6", "8", again["filled"], "en"))
    assert english["note"] == en["settings_buyer_saved"] and held(path)["po_number_pattern"] == r"(?i:Order|PO)[\s:#.-]*(\d{6,8})(?!\d)"
    by_hand(path, price_pct="x")                                                            # a settings file that cannot be read
    broken = path.read_bytes()
    result = named(NUMBERS_SAVED, handler(page, "exact_numbers_saved")("Inkooporder", "6", "8", english["filled"], "nl"))
    assert result["note"] == unreadable("nl", nl["settings_field:price_pct"]) and path.read_bytes() == broken


def test_a_pattern_of_another_form_is_shown_as_an_own_pattern_and_left_alone_while_the_fields_are_empty(tmp_path, madeup_out):
    """Rule 11: a pattern the fields cannot show is not taken apart: the fields are empty, the field of the words says "eigen patroon (in
    het instellingenbestand)", and a save with the fields empty writes nothing. Filled in, the fields replace it with a pattern of
    their form."""
    own = r"REF-(\d{6})"
    path, page, made = tab(tmp_path, madeup_out, **(BUYER | {"po_number_pattern": own}))
    nl, en = STRINGS["nl"], STRINGS["en"]
    fill = named(NUMBERS_OPENED, handler(page, "exact_numbers_opened")("nl"))
    assert fill == {"words": words_shown("", nl["exact_po_number_own"]), "least": "", "most": "", "filled": own}
    before = path.read_bytes()
    os.utime(path, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    left = named(NUMBERS_SAVED, handler(page, "exact_numbers_saved")(" ", "", "", own, "nl"))
    assert left["note"] == nl["settings_buyer_unchanged"] and path.read_bytes() == before and path.stat().st_mtime_ns == 1_700_000_000_000_000_000
    half = named(NUMBERS_SAVED, handler(page, "exact_numbers_saved")("Uw referentie", "", "", own, "nl"))
    assert half["note"] == nl["settings_buyer_refused"].format(
        fields=f"{nl['exact_field:po_digits_least']} {nl['exact_field:po_digits_most']}: {nl['exact_problem:po_digits']}") and path.read_bytes() == before
    relabelled = handler(page, "exact_numbers_relabel")("en", own)
    assert relabelled[0] == f"### {en['exact_numbers_title']}"                                   # the heading of the fields (ruling N11)
    assert relabelled[1] == {"__type__": "update", "label": en["exact_field:po_words"], "info": en["exact_help:po_words"],
                             "placeholder": en["exact_po_number_own"]}
    assert [update["label"] for update in relabelled[2:4]] == [en["exact_field:po_digits_least"], en["exact_field:po_digits_most"]]
    assert relabelled[4] == {"__type__": "update", "value": en["exact_po_number_save"]} and relabelled[5] == ""
    assert handler(page, "exact_numbers_relabel")("nl", DEFAULT_PATTERN)[1]["placeholder"] == ""
    saved = named(NUMBERS_SAVED, handler(page, "exact_numbers_saved")("Uw referentie", "6", "8", own, "nl"))
    assert saved["note"] == nl["settings_buyer_saved"] and held(path)["po_number_pattern"] == r"(?i:Uw\s+referentie)[\s:#.-]*(\d{6,8})(?!\d)"
    assert {key: value for key, value in held(path).items() if key != "po_number_pattern"} == settings_file_values(tmp_path / "again", BUYER)


def settings_file_values(folder: Path, values: dict) -> dict:
    """What settings_file writes for these values, as JSON."""
    return held(settings_file(folder, **values))


def test_the_texts_of_the_number_recognition_and_the_count_of_the_waiting_cases(tmp_path, madeup_out):
    """The texts of the two fields, of their heading (ruling N11) and of their note when the pattern was changed elsewhere (ruling N12)
    word for word, and the state line that counts the cases that wait for their purchase order (rule 10): of seven confirmations only
    the two run while the store does not hold their POs, not a closed, a replaced or a decided one, one in review for another reason,
    nor one opened without a PO number (ruling N10)."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    assert (nl["exact_numbers_title"], en["exact_numbers_title"]) == (
        "Hoe de assistent het inkoopordernummer op een orderbevestiging vindt", "How the assistant finds the purchase order number on an order confirmation")
    assert (nl["exact_number_changed"], en["exact_number_changed"]) == (
        "Niet opgeslagen: de nummerherkenning is intussen op een andere plek gewijzigd. Open het tabblad Instellingen opnieuw en kijk de woorden "
        "en de cijfers na.",
        "Not saved: the number recognition was changed elsewhere meanwhile. Open the tab Settings again and check the words and the digits.")
    assert (nl["exact_field:po_words"], en["exact_field:po_words"]) == ("Woorden waar leveranciers uw inkoopordernummer achter zetten",
                                                                      "Words after which suppliers print your purchase order number")
    assert (nl["exact_help:po_words"], en["exact_help:po_words"]) == ("Met een komma ertussen, bijvoorbeeld: Inkooporder, Uw referentie, Uw ordernummer.",
                                                                    "With a comma between them, for example: Inkooporder, Uw referentie, Uw ordernummer.")
    assert (nl["exact_field:po_digits_least"], nl["exact_field:po_digits_most"]) == ("Een inkoopordernummer heeft minstens zoveel cijfers",
                                                                                    "en hoogstens zoveel cijfers")
    assert (en["exact_field:po_digits_least"], en["exact_field:po_digits_most"]) == ("A purchase order number has at least this many digits",
                                                                                    "and at most this many digits")
    assert (nl["exact_po_number_save"], en["exact_po_number_save"]) == ("Nummerherkenning opslaan", "Save number recognition")
    assert (nl["exact_problem:po_words"], en["exact_problem:po_words"]) == ("vul minstens een woord in", "fill in at least one word")
    assert (nl["exact_problem:po_digits"], en["exact_problem:po_digits"]) == (
        "een heel getal van 1 tot 20, en het kleinste niet groter dan het grootste", "a whole number from 1 to 20, the smallest not above the largest")
    assert (nl["exact_state_waiting"], en["exact_state_waiting"]) == ("Zaken die op hun inkooporder wachten: {n}.",
                                                                    "Cases that wait for their purchase order: {n}.")
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    assert nl["exact_state_waiting"].format(n=0) in handler(page, "exact_state_shown")("nl")
    assert load_settings(path).cases_root == tmp_path / "cases"
    cases_for_the_count(tmp_path / "cases", madeup_out, deps(tmp_path / "run", madeup_out))
    state = handler(page, "exact_state_shown")("en")
    assert en["exact_state_waiting"].format(n=2) in state and "250101" not in state and "S01" not in state
    assert nl["exact_state_waiting"].format(n=2) in named(EXACT_OPENED, handler(page, "exact_opened")("nl"))["state"]


def test_the_number_recognition_is_wired_in_part_1_of_the_block(tmp_path, madeup_out):
    """The two fields and their button stand at the end of part 1 of the block (the order of the whole block is held in
    test_the_exact_block_is_wired_as_the_page_shows_it); the fill runs at the load and at each select of the settings tab, the save at
    its button, and the language switch relabels them. On a share link and without a settings file they are not there."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]

    def bound(fn_name: str) -> tuple:
        [f] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == fn_name]
        names = [getattr(page.blocks[block], "label", None) or getattr(page.blocks[block], "value", None) if block != page._id else "page"
                 for block, _ in f.targets]
        return sorted(zip(names, [event for _, event in f.targets])), f
    targets, fill = bound("exact_numbers_opened")
    assert targets == [(nl["settings_tab"], "select"), ("page", "load")]
    assert [getattr(block, "label", None) for block in fill.outputs[:3]] == [nl["exact_field:po_words"], nl["exact_field:po_digits_least"],
                                                                         nl["exact_field:po_digits_most"]]
    assert isinstance(fill.outputs[3], gr.State) and fill.inputs[0].label == nl["language"]
    targets, save = bound("exact_numbers_saved")
    assert targets == [(nl["exact_po_number_save"], "click")]
    assert [*save.inputs[:3], save.inputs[3]] == [*fill.outputs[:3], fill.outputs[3]] and save.inputs[4].label == nl["language"]
    assert save.outputs[0].elem_id == "exact-number-note" and [*save.outputs[1:]] == [*fill.outputs]
    targets, relabel = bound("exact_numbers_relabel")
    assert targets == [(nl["language"], "change")] and relabel.inputs[1] is fill.outputs[3]
    assert relabel.outputs[0].value == f"### {nl['exact_numbers_title']}" and [*relabel.outputs[1:4]] == [*fill.outputs[:3]]
    words = fill.outputs[0]
    assert words.info == nl["exact_help:po_words"] and isinstance(words, gr.Textbox)
    for share, file in ((True, True), (False, False)):
        other = tab(tmp_path / f"{share}", madeup_out, share=share, **BUYER)[1] if file else build_app(deps(tmp_path / "nofile", madeup_out))
        assert not {getattr(f.fn, "__name__", "") for f in other.fns.values()} & NUMBER_HANDLERS


def test_the_manual_says_when_a_case_is_checked_again():
    """The manual after the review round of Task 36: the two hints word for word (2.2) and the guide's word that a decision ends the
    check again (7, ruling N8); the heading and the note of the fields, and what the default and the fields' form take (3.17, rulings
    N7, N11 and N12); when a case is checked again, and that a changed number recognition counts for documents that come in after it,
    with no promise that a restart or an order given again links a case by a new recognition (2.2, 4.4 and 5, ruling N9); that a case
    without a number waits for nothing (3.17, ruling N2); that a replaced case keeps its files and is passed over by a count (3.1,
    ruling N14); and the stage of a failing check again in the log (3.6, ruling N13). The second review round: what a restart does
    (2.2, 3.17, 4.4 and 5, ruling N24), the reason of a guessed link (2.4, 3.17 and 5, ruling N18), and the guard of 3.2's list of what
    only the installation sets (ruling N25). The third: a decision saved while the runner checks a case again, and the new case that
    has not run removed then (3.17, rulings N28 and N35), and a guessed case without a version (2.2, 2.4, 3.17 and 7, ruling N29)."""
    nl, manual = STRINGS["nl"], manual_sections()
    whole = Path("aid/MANUAL.md").read_text(encoding="utf-8")
    assert f"\"{nl['waiting_hint:po'].format(number='250101')}\"" in manual["2.2"]
    assert f"\"{nl['waiting_hint:version'].format(number='250103', version='1')}\"" in manual["2.2"]
    assert "Inkooporder 250101 kent de assistent nog niet." in manual["7"] and "niet meer vanzelf opnieuw" in manual["7"]
    exact = manual["3.17"]
    for key in ("exact_numbers_title", "exact_number_changed", "exact_po_number_save", "exact_field:po_words", "exact_state_waiting"):
        assert f"\"{nl[key].split('{')[0].rstrip(': ')}" in exact, key
    assert "a longer number is taken whole or not at all, in the default as in the fields' form" in exact
    assert "the two differ only in that the fields' form also passes a full stop between the word and the number" in exact
    assert "waits for nothing" in exact and "never for another" in exact
    assert "is not joined to letters or digits by a dash, a full stop, a slash or a comma:" in exact and "(\"Uw referentie:250101\")" in exact
    for number in ("2.2", "3.17", "4.4", "5"):                  # ruling N24: what a restart does
        assert "every order of the store counts as filed" in manual[number], number
    for number in ("4.4", "5"):
        assert "counts for documents that come in after" in manual[number], number
    for promise in ("is checked again at the first pass after the runner starts, or when the order's e-mail is given again",
                    "set the number recognition (section 3.17) and restart the runner", "De inkooporder van deze zaak kent de assistent",
                    "and at the first pass after the runner starts: it checks the confirmation", "and at the first pass after the runner "
                    "starts, a new case is opened", "and at the first pass after the runner starts, the runner checks"):
        assert promise not in whole, promise
    # ruling N18: the reason of a guessed link, its row in 2.4, the advice in 3.17 and the troubleshooting in 5
    from aid.pipeline import GUESSED_PO
    en = STRINGS["en"]
    label, english = nl[f"reason:{GUESSED_PO}"], en[f"reason:{GUESSED_PO}"]
    assert f"| {GUESSED_PO} | {label} | {english} |" in manual["2.4"]
    assert f"\"{label}\"" in exact and "keep coming with" in exact and f"\"{label}\"" in manual["5"] and f"\"{label}\"" in manual["7"]
    # ruling N25 (the guard of N15b): the settings tab writes po_number_pattern, so 3.2 does not list it as the installation's alone
    installation = manual["3.2"].split("Only the installation sets the rest:")[1].split("Set these in the file")[0]
    assert "`po_number_pattern`" not in installation and "`export_columns`" not in installation and "`capture_token`" in installation
    assert "keeps all its files" in manual["3.1"] and "passes over a case whose `steps/09_close.json` holds the record \"replaced\"" in manual["3.1"]
    assert "`recheck <case>`" in manual["3.6"]
    # the third review round: a decision saved during the check again wins (3.17, ruling N28), and a guessed case without a version
    # says so (2.2, 2.4, 3.17 and 7, ruling N29)
    assert "also when you decide on it while the runner checks it again" not in whole
    assert ("A decision you save while the runner checks the case again stops that check, unless you save it in the very moment the "
            f"runner closes the old case as replaced; the close then says so: \"{nl['not_closed']}\" When the check stops, the new case "
            "it opened for the confirmation is removed, and so is a new case that an earlier check opened when it has not run yet (it "
            "has no result and wrote or sent nothing); a new case that has run stays.") in exact                  # ruling N35
    for number in ("2.2", "2.4", "3.17"):
        assert "\"Geen versie van de inkooporder gekozen\"" in manual[number] and "once that version is filed" in manual[number], number
        assert "no hint" in manual[number] and "not counted" in manual[number] and "order pane" in manual[number], number
    assert ("Staat er ook \"Geen versie van de inkooporder gekozen\", dan kent de assistent de versie niet die de bevestiging noemt"
            in manual["7"]) and "zodra die versie binnenkomt" in manual["7"]
    # the merge with Task 33: the try-out's read-back finds the order as the scan does, by a held number as well
    read_back = exact.split("**The read-back.**")[1].split("\n")[0]
    assert "or else by a held number, the number of an order the aid knows, of at least four characters" in read_back
    assert "one line whose number has fewer than four characters and is not one the pattern reads" in read_back


# --- the connection to Exact, part 2: the columns of an export of order lines set from a sample (Task 39) ---

CHOSEN = tuple(f"field:{field}" for field in EXPORT_FORM)                                   # the twelve dropdowns, by the field of each
EXPORT_OPENED = (*CHOSEN, "numbers", "fill_down", "offered", "export_filled")                # the fill of part 2, in its order
EXPORT_SAMPLE_SHOWN = ("head", "sample_note", "row", *CHOSEN, "offered", "reading", "lines", "note")   # what choosing a sample gives
EXPORT_HEADER_SHOWN = (*CHOSEN, "offered", "sample_note")                                   # what another row with the column titles gives
EXPORT_TESTED = ("reading", "lines", "note")                                                 # what "Testen" gives
EXPORT_SAVED = ("note", "state", "export_filled", "reading", "lines")                        # what "Opslaan" gives
RELABELLED_EXPORT = ("part", "intro", "sample", "head", "sample_note", "row", *CHOSEN, "numbers", "fill_down", "test", "save", "note", "reading",
                     "lines")
NOTHING_EXPORTED = {"export_columns": {}, "export_decimal_comma": False, "export_fill_down": False}    # a file without the three settings
SAVED_EXPORT = {"export_columns": EXPORT_NL_COLUMNS, "export_decimal_comma": True, "export_fill_down": True}    # what EXPORT_NL_FORM saves
EXPORT_MINE = {"export_opened", "export_sample_shown", "export_header_shown", "export_tested", "export_saved", "export_relabel"}
NONE_CHOSEN = [NO_COLUMN] * len(EXPORT_FORM)


def export_args(sample, form: dict | None = None, filled: dict | None = NOTHING_EXPORTED, language: str = "nl") -> list:
    """The inputs of "Testen" and "Opslaan" of part 2: the sample as the page library hands it over (a path), the column chosen in each
    dropdown, the number convention, the tick, what the part was filled with (the three settings as the file held them), then the
    page's language."""
    form = EXPORT_NL_FORM if form is None else form
    return [None if sample is None else str(sample), *[form[field] for field in EXPORT_FORM], form["numbers"], form["fill_down"], filled,
            language]


def offered(titles: list[str], language: str = "nl") -> list[tuple[str, str]]:
    """The choices of a dropdown of part 2 while these titles are offered: the choice for no column first."""
    return [(STRINGS[language]["exact_export_no_column"], NO_COLUMN), *[(title, title) for title in titles]]


def test_the_export_sample_fills_the_dropdowns(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    shown = named(EXPORT_SAMPLE_SHOWN, handler(page, "export_sample_shown")(str(EXPORT_NL), *NONE_CHOSEN, "nl"))
    assert shown["head"] == {"headers": ["Rij", *"ABCDEFGHIJ"], "data": table_head(EXPORT_NL)} and shown["sample_note"] == ""
    assert shown["row"] == 3 and shown["offered"] == EXPORT_NL_TITLES                      # the row with the column titles, found
    assert [shown[name]["choices"] for name in CHOSEN] == [offered(EXPORT_NL_TITLES)] * 12
    assert [shown[name]["value"] for name in CHOSEN] == NONE_CHOSEN
    assert (shown["reading"], shown["note"], shown["lines"]["value"]["data"]) == ("", "", [])      # an earlier reading goes
    # a column chosen before stays chosen where the sample has it (compared as the reader compares titles), and stays offered where
    # the sample lacks it, so that "Testen" names it
    chosen = [EXPORT_NL_FORM[field] for field in EXPORT_FORM]
    chosen[EXPORT_FORM.index("item_code")], chosen[EXPORT_FORM.index("net_price")] = "ARTIKEL", "Netto"
    again = named(EXPORT_SAMPLE_SHOWN, handler(page, "export_sample_shown")(str(EXPORT_NL), *chosen, "nl"))
    assert again["offered"] == [*EXPORT_NL_TITLES, "Netto"] and again["field:net_price"]["choices"] == offered([*EXPORT_NL_TITLES, "Netto"])
    assert [again[name]["value"] for name in CHOSEN] == [*chosen[:2], "Artikel", *chosen[3:]]
    # another row with the column titles offers its titles; back on row 3 the columns chosen are taken again
    first = named(EXPORT_HEADER_SHOWN, handler(page, "export_header_shown")(str(EXPORT_NL), 1, *NONE_CHOSEN, "nl"))
    assert first["offered"] == ["Openstaande inkooporderregels (verzonnen voorbeeld)"] and first["sample_note"] == ""
    assert first["field:supplier"]["choices"] == offered(["Openstaande inkooporderregels (verzonnen voorbeeld)"])
    back = named(EXPORT_HEADER_SHOWN, handler(page, "export_header_shown")(str(EXPORT_NL), 3, *chosen, "nl"))
    assert [back[name]["value"] for name in CHOSEN][:3] == ["Inkooporder", NO_COLUMN, "Artikel"] and back["offered"][-1] == "Netto"
    assert named(EXPORT_HEADER_SHOWN, handler(page, "export_header_shown")(None, 3, *chosen, "nl")) == dict.fromkeys(EXPORT_HEADER_SHOWN, SAME)
    # a file of another type is named by its sentence, and the dropdowns stay as they are; so does a sample taken away
    old = tmp_path / "export.xls"
    old.write_bytes(EXPORT_NL.read_bytes())
    refused = named(EXPORT_SAMPLE_SHOWN, handler(page, "export_sample_shown")(str(old), *chosen, "en"))
    assert (refused["sample_note"], refused["head"]["data"], refused["row"]) == (en["exact_export_refused:file_type"], [], None)
    assert refused["head"]["headers"] == ["Row"] and [refused[name] for name in (*CHOSEN, "offered")] == [SAME] * 13
    gone = named(EXPORT_SAMPLE_SHOWN, handler(page, "export_sample_shown")(None, *chosen, "nl"))
    assert (gone["head"]["data"], gone["sample_note"], gone["row"]) == ([], "", None) and [gone[name] for name in (*CHOSEN, "offered")] == [SAME] * 13
    assert (nl["exact_export_sample"], nl["exact_export_head"], nl["exact_export_header_row"], nl["exact_export_no_column"]) == (
        "Voorbeeld: een export van orderregels uit Exact", "De eerste rijen van het voorbeeld", "Rij met de kolomnamen", "(staat niet in het bestand)")
    assert (en["exact_export_sample"], en["exact_export_head"], en["exact_export_header_row"], en["exact_export_no_column"]) == (
        "Sample: an export of order lines from Exact", "The first rows of the sample", "Row with the column titles", "(not in the file)")


def test_testing_the_export_writes_nothing(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, authorization_limit="777.77", **BUYER)
    os.utime(path, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    before = path.read_bytes()
    nl, en = STRINGS["nl"], STRINGS["en"]
    result = named(EXPORT_TESTED, handler(page, "export_tested")(*export_args(EXPORT_NL)))
    assert result["reading"] == EXPORT_NL_READ and result["note"] == ""
    assert result["lines"]["value"]["headers"] == export_headers(SAVED_EXPORT, "nl") and result["lines"]["value"]["data"] == EXPORT_NL_ORDERS
    english = named(EXPORT_TESTED, handler(page, "export_tested")(*export_args(EXPORT_NL, language="en")))
    assert english["reading"] == EXPORT_NL_READ_EN and english["lines"]["value"]["headers"][:2] == ["Purchase order number", "Line number"]
    # a form that gives no map reads nothing and says why in the note, and so does a missing sample
    refused = named(EXPORT_TESTED, handler(page, "export_tested")(*export_args(EXPORT_NL, EXPORT_NL_FORM | {"po_number": NO_COLUMN,
                                                                                                              "net_price": "Prijs"})))
    assert refused["note"] == " ".join([nl["exact_export_problem:po_number"], nl["exact_export_problem:more_than_once"].format(column="\"Prijs\"")])
    assert (refused["reading"], refused["lines"]["value"]["data"]) == ("", [])
    assert named(EXPORT_TESTED, handler(page, "export_tested")(*export_args(None)))["note"] == nl["exact_problem:no_sample"]
    # a refusal of the reader stands where the reading stands, by its sentence
    unticked = named(EXPORT_TESTED, handler(page, "export_tested")(*export_args(EXPORT_NL, EXPORT_NL_FORM | {"fill_down": False})))
    assert (unticked["reading"], unticked["lines"]["value"]["data"], unticked["note"]) == (nl["exact_export_refused:no_po_number"].format(row=5),
                                                                                         [], "")
    assert "777" not in json.dumps([result, english, refused, unticked], ensure_ascii=False)      # never the authorization limit
    assert path.read_bytes() == before and path.stat().st_mtime_ns == 1_700_000_000_000_000_000
    assert not (tmp_path / "po_store").exists() and not (tmp_path / "inbox").exists()


def test_saving_writes_the_three_settings_and_keeps_every_other_key(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **(BUYER | NOTHING_EXPORTED | {"review_url": "http://localhost:7860"}))
    text, before = path.read_text(encoding="utf-8"), held(path)
    nl = STRINGS["nl"]
    result = named(EXPORT_SAVED, handler(page, "export_saved")(*export_args(EXPORT_NL)))
    assert result["note"] == nl["exact_export_saved"] == "Opgeslagen." and STRINGS["en"]["exact_export_saved"] == "Saved."
    assert nl["exact_state_columns_set"] in result["state"] and nl["exact_state_columns_unset"] not in result["state"]
    assert result["export_filled"] == SAVED_EXPORT                                            # what the part now holds
    assert result["reading"] == EXPORT_NL_READ and result["lines"]["value"]["data"] == EXPORT_NL_ORDERS
    after = held(path)
    assert {key: after[key] for key in SAVED_EXPORT} == SAVED_EXPORT and list(after) == list(before)
    assert list(after["export_columns"]) == list(EXPORT_NL_COLUMNS)

    def written(value) -> str:
        return json.dumps(value, indent=4).replace("\n", "\n    ")
    assert path.read_text(encoding="utf-8") == text.replace('"export_columns": {}', f'"export_columns": {written(EXPORT_NL_COLUMNS)}').replace(
        '"export_decimal_comma": false', '"export_decimal_comma": true').replace('"export_fill_down": false', '"export_fill_down": true')
    assert load_settings(path).export_columns == EXPORT_NL_COLUMNS and company_values(load_settings(path)) == ["export_columns is not empty"]
    # the same save again, from the part as the first save left it, writes nothing
    os.utime(path, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    again = named(EXPORT_SAVED, handler(page, "export_saved")(*export_args(EXPORT_NL, filled=result["export_filled"])))
    assert again["note"] == nl["exact_export_saved"] and path.stat().st_mtime_ns == 1_700_000_000_000_000_000
    # a file without the three keys gets them at its end, in this order
    path, page, made = tab(tmp_path / "lacking", madeup_out, **BUYER)
    before = held(path)
    assert named(EXPORT_SAVED, handler(page, "export_saved")(*export_args(EXPORT_NL)))["note"] == nl["exact_export_saved"]
    after = held(path)
    assert list(after) == [*before, "export_columns", "export_decimal_comma", "export_fill_down"] and {key: after[key] for key in before} == before


def test_a_save_of_the_columns_is_refused_while_the_sample_cannot_be_read_with_them(tmp_path, madeup_out):
    """Rules 1 and 2, with amendment 2: each problem is named in the page's language and nothing is written: no sample, a field that
    must be chosen, a column chosen twice, a refusal of the reader, a text column of numbers in the other convention, a file of another
    type, and a sample that gives no order line; and a settings file that cannot be read."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    before = path.read_bytes()
    nl = STRINGS["nl"]
    old = tmp_path / "export.xls"
    old.write_bytes(EXPORT_NL.read_bytes())
    empty = write_sheet(tmp_path / "empty.csv", [["Inkooporder", "Artikel"], ["250301", ""]])
    least = dict.fromkeys(EXPORT_FORM, NO_COLUMN) | {"po_number": "Inkooporder", "item_code": "Artikel", "numbers": "comma", "fill_down": False}
    convention = nl["exact_problem:convention_comma"].format(column="\"Prijs\"")
    cases = [(export_args(None), [nl["exact_problem:no_sample"]]),
             (export_args(EXPORT_NL, EXPORT_NL_FORM | {"item_code": NO_COLUMN}), [nl["exact_export_problem:item_code"]]),
             (export_args(EXPORT_NL, EXPORT_NL_FORM | {"unit": "Aantal"}), [nl["exact_export_problem:more_than_once"].format(column="\"Aantal\"")]),
             (export_args(EXPORT_NL, EXPORT_NL_FORM | {"fill_down": False}), [nl["exact_export_refused:no_po_number"].format(row=5)]),
             (export_args(EXPORT_NL, EXPORT_NL_FORM | {"numbers": "point"}), [convention]),
             (export_args(EXPORT_NL, EXPORT_NL_FORM | {"net_price": "Netto"}), [nl["exact_export_refused:no_column"].format(column="\"Netto\"")]),
             (export_args(old), [nl["exact_export_refused:file_type"]]),
             (export_args(empty, least), [nl["exact_export_problem:no_lines"]])]
    for args, problems in cases:
        result = named(EXPORT_SAVED, handler(page, "export_saved")(*args))
        assert result["note"] == nl["exact_not_saved"].format(problems=" ".join(problems)), problems
        assert result["state"] == SAME and result["export_filled"] == NOTHING_EXPORTED and path.read_bytes() == before, problems
    point = named(EXPORT_SAVED, handler(page, "export_saved")(*export_args(EXPORT_NL, EXPORT_NL_FORM | {"numbers": "point"})))
    assert point["lines"]["value"]["data"][0][4] == "1 (1.000)"                     # the reading shows what the wrong choice would file
    assert point["reading"].split("\n\n") == [EXPORT_NL_READ, convention]
    english = named(EXPORT_SAVED, handler(page, "export_saved")(*export_args(None, language="en")))
    assert english["note"] == "Not saved: Choose a sample first."
    by_hand(path, price_pct="x")                                                          # a settings file that cannot be read
    broken = path.read_bytes()
    result = named(EXPORT_SAVED, handler(page, "export_saved")(*export_args(EXPORT_NL)))
    assert result["note"] == unreadable("nl", nl["settings_field:price_pct"]) and path.read_bytes() == broken


def test_the_part_reopens_with_the_saved_map(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    empty = named(EXPORT_OPENED, handler(page, "export_opened")(None, None, "nl"))
    assert [empty[name]["value"] for name in CHOSEN] == NONE_CHOSEN and [empty[name]["choices"] for name in CHOSEN] == [offered([])] * 12
    assert (empty["numbers"], empty["fill_down"], empty["offered"], empty["export_filled"]) == ("point", False, [], NOTHING_EXPORTED)
    handler(page, "export_saved")(*export_args(EXPORT_NL))
    again = build_app(deps(tmp_path, madeup_out).model_copy(update={"settings": load_settings(path)}), settings_file=path, session=FakeSession())
    shown = named(EXPORT_OPENED, handler(again, "export_opened")(None, None, "en"))      # no sample: the dropdowns hold the saved titles
    saved_titles = list(EXPORT_NL_COLUMNS.values())
    assert shown["offered"] == saved_titles and [shown[name]["choices"] for name in CHOSEN] == [offered(saved_titles, "en")] * 12
    assert [shown[name]["value"] for name in CHOSEN] == [EXPORT_NL_FORM[field] for field in EXPORT_FORM]
    assert (shown["numbers"], shown["fill_down"], shown["export_filled"]) == ("comma", True, SAVED_EXPORT)
    # the reopened part is tested as it is: no column needs to be chosen again
    form = {field: shown[f"field:{field}"]["value"] for field in EXPORT_FORM} | {"numbers": shown["numbers"], "fill_down": shown["fill_down"]}
    tested = named(EXPORT_TESTED, handler(again, "export_tested")(*export_args(EXPORT_NL, form, shown["export_filled"])))
    assert tested["reading"] == EXPORT_NL_READ and tested["lines"]["value"]["data"] == EXPORT_NL_ORDERS
    # the tab selected again while a sample is chosen: the sample's titles are offered and the saved map is chosen
    with_sample = named(EXPORT_OPENED, handler(again, "export_opened")(str(EXPORT_NL), 3, "nl"))
    assert with_sample["offered"] == EXPORT_NL_TITLES and [with_sample[name]["value"] for name in CHOSEN] == [EXPORT_NL_FORM[field]
                                                                                                             for field in EXPORT_FORM]
    # a map written into the file by hand opens the same way
    path, page, made = tab(tmp_path / "by_hand", madeup_out, **(BUYER | {"export_columns": {"item_code": "Artikel", "po_number": "Order"},
                                                                       "export_decimal_comma": True}))
    by_file = named(EXPORT_OPENED, handler(page, "export_opened")(None, None, "nl"))
    assert by_file["offered"] == ["Order", "Artikel"] and (by_file["field:po_number"]["value"], by_file["field:item_code"]["value"]) == ("Order",
                                                                                                                                       "Artikel")
    assert (by_file["numbers"], by_file["fill_down"], by_file["field:supplier"]["value"]) == ("comma", False, NO_COLUMN)


def test_the_part_offers_nothing_on_a_share_link(tmp_path, madeup_out):
    columns = {"po_number": "Bestelnummer-voorbeeld", "item_code": "Artikelnummer-voorbeeld"}
    path, page, made = tab(tmp_path, madeup_out, share=True, **(BUYER | {"export_columns": columns}))
    assert not {getattr(f.fn, "__name__", "") for f in page.fns.values()} & EXPORT_MINE
    flat = json.dumps(page.config, default=str, ensure_ascii=False)
    assert not any(text in flat for text in (STRINGS["nl"]["exact_part_export"], STRINGS["nl"]["exact_export_sample"], *columns.values()))
    assert not {getattr(f.fn, "__name__", "") for f in build_app(deps(tmp_path / "nofile", madeup_out)).fns.values()} & EXPORT_MINE
    own = tab(tmp_path / "own", madeup_out, **BUYER)[1]                                      # the page of this PC has them all
    assert EXPORT_MINE <= {getattr(f.fn, "__name__", "") for f in own.fns.values()}


def test_a_save_of_the_columns_from_a_form_the_file_no_longer_holds_is_refused_and_selecting_the_tab_fills_it_again(tmp_path, madeup_out):
    """Amendment 2 (ruling L6 of part 1): part 2 keeps what its form was filled with, the three export settings as the file held them
    (at the load, at each select of the settings tab and after each save). A save from a form that another browser tab overtook, or
    after the three settings changed in the file itself, writes nothing and says so; a change of part 1's settings does not count."""
    nl = STRINGS["nl"]
    path, page, made = tab(tmp_path, madeup_out, **(BUYER | {"export_columns": {"po_number": "Inkooporder", "item_code": "Artikel"},
                                                           "export_fill_down": True}))
    first, second = (named(EXPORT_OPENED, handler(page, "export_opened")(None, None, "nl")) for _ in range(2))     # two browser tabs
    assert first["export_filled"] == second["export_filled"] == {"export_columns": {"po_number": "Inkooporder", "item_code": "Artikel"},
                                                                 "export_decimal_comma": False, "export_fill_down": True}
    saved = named(EXPORT_SAVED, handler(page, "export_saved")(*export_args(EXPORT_NL, filled=first["export_filled"])))
    assert saved["note"] == nl["exact_export_saved"] and saved["export_filled"] == SAVED_EXPORT
    before = path.read_bytes()
    stale = named(EXPORT_SAVED, handler(page, "export_saved")(*export_args(EXPORT_NL, EXPORT_NL_FORM | {"description": NO_COLUMN},
                                                                           second["export_filled"])))
    assert (stale["note"], stale["state"], stale["export_filled"]) == (nl["exact_export_changed"], SAME, second["export_filled"])
    assert path.read_bytes() == before
    again = named(EXPORT_OPENED, handler(page, "export_opened")(None, None, "nl"))       # the settings tab selected again in tab 2
    assert again["export_filled"] == SAVED_EXPORT and again["field:description"]["value"] == "Omschrijving"
    landed = named(EXPORT_SAVED, handler(page, "export_saved")(*export_args(EXPORT_NL, EXPORT_NL_FORM | {"description": NO_COLUMN},
                                                                            again["export_filled"])))
    assert landed["note"] == nl["exact_export_saved"] and "description" not in held(path)["export_columns"]
    by_hand(path, export_decimal_comma=False)                                              # changed in the file itself
    refused = named(EXPORT_SAVED, handler(page, "export_saved")(*export_args(EXPORT_NL, filled=landed["export_filled"])))
    assert refused["note"] == nl["exact_export_changed"] and held(path)["export_decimal_comma"] is False
    assert handler(page, "export_saved")(*export_args(EXPORT_NL, filled=None))[0] == nl["exact_export_changed"]   # a fill the page lost
    fresh = named(EXPORT_OPENED, handler(page, "export_opened")(None, None, "nl"))
    by_hand(path, po_senders=["inkoop@example.org"])                                       # part 1's settings, changed meanwhile
    assert named(EXPORT_SAVED, handler(page, "export_saved")(*export_args(EXPORT_NL, filled=fresh["export_filled"])))["note"] == nl[
        "exact_export_saved"]
    assert nl["exact_export_changed"] == ("Niet opgeslagen: de koppeling is intussen op een andere plek gewijzigd. Open het tabblad Instellingen "
                                          "opnieuw en kijk de kolommen na.")
    assert STRINGS["en"]["exact_export_changed"] == ("Not saved: the connection was changed elsewhere meanwhile. Open the tab Settings again "
                                                     "and check the columns.")


def test_the_export_part_is_wired_as_the_page_shows_it(tmp_path, madeup_out):
    """The built page itself: part 2 below part 1 in the block's section, its controls in their order, and each handler's trigger,
    inputs and outputs; the fill at the load and at each select of the settings tab, as part 1's (amendment 2)."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    exact = section(page, "exact")

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]
    [fill] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "export_opened"]
    states = {id(fill.outputs[EXPORT_OPENED.index("offered")]): "offered", id(fill.outputs[EXPORT_OPENED.index("export_filled")]): "export filled"}
    assert all(isinstance(fill.outputs[EXPORT_OPENED.index(state)], gr.State) for state in ("offered", "export_filled"))

    def name(component) -> str:
        if id(component) in states:
            return states[id(component)]
        if isinstance(component, gr.Button):
            return f"button {component.value}"
        if isinstance(component, (gr.Dataframe, gr.Markdown)) and component.elem_id:
            return component.elem_id
        return getattr(component, "label", None) or str(getattr(component, "value", ""))

    def bound(fn_name: str) -> tuple:
        [f] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == fn_name]
        return (sorted((name(page.blocks[block]) if block != page._id else "page", event) for block, event in f.targets),
                [name(component) for component in f.inputs], [name(component) for component in f.outputs])

    order = [block for block in inside(exact) if isinstance(block, (gr.Markdown, gr.Textbox, gr.Radio, gr.Button, gr.Dataframe, gr.Dropdown,
                                                                     gr.Checkbox, gr.File, gr.Number))]
    names = [name(block) for block in order]
    part = names[names.index(f"### {nl['exact_part_export']}"):names.index(f"### {nl['exact_part_articles']}")]    # part 3 follows (Task 42)
    labels = [field_label(field, "nl") for field in EXPORT_FORM]
    sample, row, numbers, tick, page_language = (nl["exact_export_sample"], nl["exact_export_header_row"], nl["exact_export_field:numbers"],
                                                 nl["exact_export_field:fill_down"], nl["language"])
    # the settings redesign (Task 6): the sample, its line and the row of the titles in step 1, the dropdowns in step 2, the first rows
    # of the sample below them, the reading in step 3 and the save bar at the foot; then the way back of part 3's view
    assert part == [f"### {nl['exact_part_export']}", nl["exact_export_intro"], sample, "export-sample-note", row, *labels, numbers, tick,
                    "export-head", "export-read", "export-lines", f"button {nl['exact_test']}", f"button {nl['exact_export_save']}", "export-note",
                    f"button {nl['exact_title']}"]
    assert bound("export_opened") == ([(nl["settings_tab"], "select"), ("page", "load")], [sample, row, page_language],
                                      [*labels, numbers, tick, "offered", "export filled"])
    assert bound("export_sample_shown") == ([(sample, "change")], [sample, *labels, page_language],
                                            ["export-head", "export-sample-note", row, *labels, "offered", "export-read", "export-lines", "export-note"])
    assert bound("export_header_shown") == ([(row, "input")], [sample, row, *labels, page_language], [*labels, "offered", "export-sample-note"])
    inputs = [sample, *labels, numbers, tick, "export filled", page_language]
    assert bound("export_tested") == ([(f"button {nl['exact_test']}", "click")], inputs, ["export-read", "export-lines", "export-note"])
    assert bound("export_saved") == ([(f"button {nl['exact_export_save']}", "click")], inputs,
                                     ["export-note", "exact-state", "export filled", "export-read", "export-lines"])
    assert bound("export_relabel")[0] == [(page_language, "change")]
    shown = {name(block): block for block in order[names.index(f"### {nl['exact_part_export']}"):names.index(f"### {nl['exact_part_articles']}")]}
    assert shown[sample].file_types is None and (shown[row].precision, shown[row].minimum, shown[row].value) == (0, None, None)   # M3, M4
    assert shown[nl["exact_meaning:line_id"]].info == nl["exact_export_help:line_id"]
    assert [shown[label].info for label in labels if label != nl["exact_meaning:line_id"]] == [None] * 11
    assert [(shown[label].choices, shown[label].value) for label in labels] == [([(nl["exact_export_no_column"], NO_COLUMN)], NO_COLUMN)] * 12
    assert shown[numbers].choices == [(nl["exact_numbers:comma"], "comma"), (nl["exact_numbers:point"], "point")]
    assert all(shown[table].interactive is False for table in ("export-head", "export-lines")) and shown["export-head"].label == nl["exact_export_head"]


def test_switching_the_language_relabels_the_export_part_and_keeps_what_is_chosen(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    chosen = [EXPORT_NL_FORM[field] for field in EXPORT_FORM]
    shown = named(RELABELLED_EXPORT, handler(page, "export_relabel")("en", str(EXPORT_NL), 3, *chosen, EXPORT_NL_TITLES, "comma"))
    assert (shown["part"], shown["intro"]) == (f"### {en['exact_part_export']}", en["exact_export_intro"])
    assert (shown["sample"]["label"], shown["row"]["label"], shown["head"]["label"]) == (en["exact_export_sample"], en["exact_export_header_row"],
                                                                                         en["exact_export_head"])
    assert shown["head"]["value"] == {"headers": ["Row", *"ABCDEFGHIJ"], "data": table_head(EXPORT_NL)} and shown["sample_note"] == ""
    assert [shown[name]["label"] for name in CHOSEN] == [field_label(field, "en") for field in EXPORT_FORM]
    assert [shown[name]["choices"] for name in CHOSEN] == [offered(EXPORT_NL_TITLES, "en")] * 12
    assert [shown[name]["value"] for name in CHOSEN] == chosen and shown["field:line_id"]["info"] == en["exact_export_help:line_id"]
    assert (shown["numbers"]["label"], shown["numbers"]["value"]) == (en["exact_export_field:numbers"], "comma")
    assert shown["numbers"]["choices"] == [(en["exact_numbers:comma"], "comma"), (en["exact_numbers:point"], "point")]
    assert (shown["fill_down"]["label"], shown["test"]["value"], shown["save"]["value"]) == (en["exact_export_field:fill_down"], "Test",
                                                                                                          "Save the export columns")
    assert (shown["note"], shown["reading"], shown["lines"]["value"]) == ("", "", {"headers": export_headers(None, "en"), "data": []})
    flat = json.dumps(shown, default=str, ensure_ascii=False)
    assert nl["exact_export_sample"] not in flat and nl["exact_export_no_column"] not in flat and nl["exact_export_help:line_id"] not in flat
    assert (nl["exact_part_export"], en["exact_part_export"]) == ("2. Inkooporders als export uit Exact (voor de controle voor het bestellen)",
                                                                  "2. Purchase orders as an export from Exact (for the check before ordering)")
    assert nl["exact_export_intro"] == ("Voor het bestellen bestaat de pdf van de inkooporder nog niet. Geef de assistent dan een export van de "
                                        "orderregels uit Exact (Excel of csv). Hier stelt u een keer in welke kolom wat bevat.")
    assert en["exact_export_intro"] == ("Before ordering the PDF of the purchase order does not exist yet. Then give the assistant an export of "
                                        "the order lines from Exact (Excel or CSV). Here you set once which column holds what.")
    assert (nl["exact_export_field:numbers"], en["exact_export_field:numbers"]) == ("Getallen die als tekst in het bestand staan",
                                                                                    "Numbers that stand in the file as text")
    assert (nl["exact_export_field:fill_down"], en["exact_export_field:fill_down"]) == (
        "Het inkoopordernummer staat alleen op de eerste regel van elke inkooporder",
        "The purchase order number stands on the first line of each purchase order only")
    assert (nl["exact_export_help:line_id"], en["exact_export_help:line_id"]) == (
        "Zonder kolom telt de assistent de regels van elke inkooporder in de volgorde van het bestand.",
        "Without a column the assistant counts the lines of each purchase order in the order of the file.")
    refused = named(RELABELLED_EXPORT, handler(page, "export_relabel")("en", str(tmp_path / "gone.xls"), None, *NONE_CHOSEN, [], "point"))
    assert refused["sample_note"] == en["exact_export_refused:file_type"] and refused["head"]["value"]["data"] == []


def test_the_export_sample_is_read_where_the_page_library_put_it_and_copied_nowhere(tmp_path, madeup_out):
    """Rule 6: the page library hands the sample over as a file of its own temporary folder (the folder version of Task 30 puts that
    folder inside the aid's folder). Choosing, testing and saving read it there: no copy of it is made, nothing is filed in the PO store
    and no case is opened."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    upload = tmp_path / "gradio" / "1b2c3d4e"
    upload.mkdir(parents=True)
    sample = upload / "EXPORT_nl.csv"
    shutil.copy(EXPORT_NL, sample)
    digest = hashlib.sha256(sample.read_bytes()).hexdigest()
    handler(page, "export_sample_shown")(str(sample), *NONE_CHOSEN, "nl")
    handler(page, "export_header_shown")(str(sample), 3, *NONE_CHOSEN, "nl")
    handler(page, "export_tested")(*export_args(sample))
    assert named(EXPORT_SAVED, handler(page, "export_saved")(*export_args(sample)))["note"] == STRINGS["nl"]["exact_export_saved"]
    copies = [p for p in tmp_path.rglob("*") if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == digest]
    assert copies == [sample] and sorted(p.name for p in upload.iterdir()) == ["EXPORT_nl.csv"]
    assert not (tmp_path / "po_store").exists() and not (tmp_path / "inbox").exists() and not list(tmp_path.glob("cases/2503*"))


def test_after_a_save_the_runner_files_the_export_and_the_state_says_when(tmp_path, madeup_out):
    """With the columns saved, an export in the watched folder is filed as looks at its POs at the next pass (Task 40), and the state
    lines of the block say that the columns are set and when the last export was filed (amendment 3)."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    assert named(EXPORT_SAVED, handler(page, "export_saved")(*export_args(EXPORT_NL)))["note"] == nl["exact_export_saved"]
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    shutil.copy(EXPORT_NL, inbox / "EXPORT_nl.csv")
    store = PoStore(tmp_path / "po_store")
    scanned = scan_folder(inbox, store, tmp_path / "cases", load_settings(path), datetime(2026, 11, 12, 9, 0))
    assert [look.po_number for look in store.snapshots("250301")] == ["250301"] and store.versions("250301") == []
    assert not (inbox / "EXPORT_nl.csv").exists() and scanned.skipped == []
    state = handler(page, "exact_state_shown")("nl")
    moment = store.filed_at("250301", "e1").strftime("%d-%m-%Y %H:%M")
    assert nl["exact_state_columns_set"] in state and nl["exact_state_export"].format(time=moment) in state
    # an export whose column titles differ from those saved is no export to the runner: the digest lists it with this reason
    write_sheet(inbox / "other.csv", [["Order", "Artikel"], ["250301", "KM-3101"]])
    other = scan_folder(inbox, store, tmp_path / "cases", load_settings(path), datetime(2026, 11, 12, 9, 1))
    assert other.skipped == [("other.csv", NOT_AN_EXPORT)]


def test_the_manual_says_how_the_columns_are_set_and_what_the_digest_says_of_another_spreadsheet():
    """Step 6 with amendment 4: MANUAL 3.17 has part 2 (quoting the page word for word, the worked example on EXPORT_nl.csv, the advice
    to compare three lines with Exact, the test walk B4), says that an export whose titles differ from those saved is listed in the
    digest under "Overgeslagen" as a spreadsheet without the export's column titles, and 3.2 says that the block writes the three
    settings. The review round (rulings M1 to M3, M7, M8 and M13): part 2's own advice is asserted within part 2's text; step 5 tells the
    rows passed over apart; the first and the last order are shown, and a "Totaal" line in the last one means a total row; any file
    reaches the block's sentences; each refusal names the column or the row where the reader gives one and says what to do; a purchase
    order known from an export counts among those the assistant knows; and part 1's test walk reports the lines without a count. The
    second review round (rulings M15 to M18): the last order shown is the order of the file's last order line, also the PO the file
    names last when that is another, and a "Totaal" line in it means a total row to which the tick gives the number of the order
    above it; a CSV file is cut at the mark that gives the whole file the most filled cells (ruling M21); the sentence for a file that
    is no PDF says that its name is the cause; and part 2's test walk reports every line the block shows above the table."""
    nl, manual = STRINGS["nl"], manual_sections()
    exact = manual["3.17"]
    part2 = exact[exact.index(f"**Part 2, \"{nl['exact_part_export']}\".**"):]
    for key in ("exact_part_export", "exact_export_sample", "exact_export_head", "exact_export_header_row", "exact_export_field:po_number",
                "exact_export_field:item_code", "exact_export_no_column", "exact_export_help:line_id", "exact_export_field:numbers",
                "exact_numbers:comma", "exact_export_field:fill_down", "exact_test", "exact_export_save", "exact_export_saved", "exact_state_columns_set",
                "exact_state_columns_unset", "exact_state_no_export", "exact_export_first_and_last"):
        assert f"\"{nl[key]}\"" in exact, key                                                # quoted word for word
    assert EXPORT_NL_READ in part2 and "Laatste export opgenomen" in exact
    assert "EXPORT_nl.csv" in part2 and "B4" in part2 and "later parts are to follow" not in exact
    assert "Compare three lines of that order at least with the same order in Exact" in part2                  # M13: part 2's own advice
    assert "Compare three lines of the first and the last order with Exact's screen" in part2
    assert "report the lines under \"Stand van de koppeling\" in words" in exact and "report the three lines" not in exact
    assert f"\"{NOT_AN_EXPORT}\"" in part2 and "\"Overgeslagen\"" in part2                   # amendment 4
    # M1: step 5 tells the rows passed over apart
    assert "the rows without an item code" in part2 and "rows with an item code but no quantity" in part2
    assert "a date, a time or an error value" in part2 and "Excel can turn a code into a date" in part2
    # M2: the first and the last order, and what a "Totaal" line in the last one means
    assert "the first and the last order" in part2 and "make the export without totals" in part2
    # M3: any file reaches the block, which answers by its own sentences
    assert f"\"{nl['exact_export_refused:file_type']}\"" in part2 and f"\"{nl['exact_problem:not_pdf']}\"" in exact
    assert "Invalid file type" not in exact
    # M7: each refusal names the column or the row where the reader gives one, and says what to do
    assert "names the column or the row where the reader gives one, and says what to do" in part2
    assert nl["exact_export_refused:no_column"].format(column="\"Netto\"") in part2
    # M8: a purchase order known from an export counts among those the assistant knows
    assert "not counted there" not in exact and "\"uit een export\"" in exact
    # M15: the order of the file's last order line is shown, also when the file names another PO last
    assert "the order of the file's last order line" in part2 and "the order the file names last when that is another one" in part2
    assert "a total row to which the tick gives the number of the order above it" in part2 and "a total row which the tick" not in part2
    # M16 and M21: the mark that gives the whole file the most filled cells, then the mark of the widest row
    assert "at the mark under which the whole file holds the most filled cells" in part2 and "most rows of three cells" not in part2
    assert "on a tie, at the mark under which the widest row holds the most filled cells" in part2
    # M17: part 1's sentence for a file that is no PDF names the cause, its name
    assert "a file whose name does not end in .pdf" in exact
    # M18: part 2's test walk reports every line above the table
    assert ("report in words every line the block shows above the table: the line \"Gelezen: ...\", the line on rows with an item code "
            "but no quantity, each line \"Niet gelezen\" and each problem (check B4)") in part2
    settings = manual["3.2"]
    assert "`export_columns`, `export_decimal_comma` and `export_fill_down`" in settings
    rest = settings[settings.index("Only the installation sets the rest"):settings.index("Set these in the file")]
    assert "export_" not in rest


# --- the review round of part 2 (rulings M3, M4, M5 and M11) ---

def test_every_file_reaches_the_sentences_of_the_block(tmp_path, madeup_out):
    """Ruling M3 (findings 2 and 9): the sample fields of part 1 and of part 2 take any file, so that the page library refuses none in
    English before a handler runs, and the block answers in the page's language: part 2 with the brief's sentence for a file that is
    neither .xlsx nor .csv, part 1 with its own sentence for a file whose name does not end in .pdf, which says so (ruling M17: it is
    true for a PDF saved without its suffix too, which the runner passes by as well)."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    [part1] = [block for block in page.blocks.values() if isinstance(block, gr.File) and block.label == nl["exact_sample"]]
    [part2] = [block for block in page.blocks.values() if isinstance(block, gr.File) and block.elem_id == "export-sample"]
    before = path.read_bytes()
    for name in ("export.xls", "notes.txt", "order.docx"):
        other = tmp_path / name
        other.write_bytes(b"made-up")
        for field in (part1, part2):                                      # the page library lets the file through to the handler
            assert field.file_types is None and preprocess_file(field, str(other)) == str(other), name
        shown = named(EXPORT_SAMPLE_SHOWN, handler(page, "export_sample_shown")(str(other), *NONE_CHOSEN, "nl"))
        assert shown["sample_note"] == nl["exact_export_refused:file_type"], name
        assert named(EXPORT_TESTED, handler(page, "export_tested")(*export_args(other)))["reading"] == nl["exact_export_refused:file_type"]
        assert named(SAMPLE_SHOWN, handler(page, "exact_sample_shown")(str(other), "en"))["sample_note"] == en["exact_problem:not_pdf"]
        found = named(TITLE_FOUND, handler(page, "exact_title_found")(str(other), "Artikelcode", [], *[None] * SLOTS, "nl"))
        assert found["title_note"] == nl["exact_problem:not_pdf"]
        assert named(TESTED, handler(page, "exact_tested")(*exact_args(other)))["note"] == nl["exact_problem:not_pdf"]
        saved = named(EXACT_SAVED, handler(page, "exact_saved")(*exact_args(other)))
        assert saved["note"] == nl["exact_not_saved"].format(problems=nl["exact_problem:not_pdf"]), name
        relabelled = named(RELABELLED, handler(page, "exact_relabel")("en", str(other), "comma", [], *[None] * SLOTS))
        assert relabelled["sample_note"] == en["exact_problem:not_pdf"]
    assert path.read_bytes() == before
    cut = tmp_path / "cut.pdf"                                            # a .pdf that cannot be opened keeps ruling L11's sentence
    cut.write_bytes(ANDERS_PO.read_bytes()[:1500])
    assert named(SAMPLE_SHOWN, handler(page, "exact_sample_shown")(str(cut), "nl"))["sample_note"] == nl["exact_problem:unopenable"]
    unnamed = tmp_path / "inkooporder"                                    # a PDF saved without its suffix: refused by its name
    unnamed.write_bytes(ANDERS_PO.read_bytes())
    assert named(SAMPLE_SHOWN, handler(page, "exact_sample_shown")(str(unnamed), "nl"))["sample_note"] == nl["exact_problem:not_pdf"]
    assert nl["exact_problem:not_pdf"] == ("Dit bestand is geen pdf-bestand: zijn naam eindigt niet op .pdf. Kies de pdf van een inkooporder "
                                           "zoals Exact die verstuurt.")
    assert en["exact_problem:not_pdf"] == ("This file is no PDF: its name does not end in .pdf. Choose the PDF of a purchase order as Exact "
                                           "sends it.")


def test_the_row_field_takes_no_value_or_0_and_part_2_is_filled_and_relabelled(tmp_path, madeup_out):
    """Ruling M4 (finding 8): the row field has no minimum, and an empty value, 0 or a negative number counts as no row typed, so that
    the row is found by itself. The events that take the row (each select of the settings tab, the language switch and the row's own
    change) run through the page library's own preprocessing with these values, and part 2 is filled again and relabelled."""
    import asyncio

    from gradio.state_holder import SessionState
    path, page, made = tab(tmp_path, madeup_out, **(BUYER | {"export_columns": {"po_number": "Inkooporder", "item_code": "Artikel"}}))
    en = STRINGS["en"]
    [row] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "export-row"]
    assert row.minimum is None and [row.preprocess(value) for value in (None, 0, -2)] == [None, 0, -2]

    def run(name: str, inputs: list) -> list:
        [fn] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
        return asyncio.run(page.process_api(block_fn=fn, inputs=inputs, state=SessionState(page)))["data"]

    for typed in (None, 0, -1):
        opened = dict(zip(EXPORT_OPENED, run("export_opened", [None, typed, "nl"])))          # a select of the settings tab
        assert (opened["field:po_number"]["value"], opened["field:item_code"]["value"]) == ("Inkooporder", "Artikel"), typed
        assert ["Inkooporder", "Inkooporder"] in opened["field:po_number"]["choices"] and opened["numbers"] == "point"
        relabelled = dict(zip(RELABELLED_EXPORT, run("export_relabel", ["en", None, typed, *NONE_CHOSEN, None, "point"])))
        assert relabelled["part"] == f"### {en['exact_part_export']}" and relabelled["row"]["label"] == en["exact_export_header_row"], typed
        assert relabelled["field:line_id"]["info"] == en["exact_export_help:line_id"]
        changed = dict(zip(EXPORT_HEADER_SHOWN, run("export_header_shown", [None, typed, *NONE_CHOSEN, "nl"])))
        assert changed["field:po_number"] == {"__type__": "update"}, typed                     # no sample: nothing to offer, no error
    # with a sample, an empty row and 0 both find the row with the column titles by themselves
    sample = tmp_path / "EXPORT_nl.csv"
    shutil.copy(EXPORT_NL, sample)
    for typed in (None, 0, -1):
        offered = named(EXPORT_HEADER_SHOWN, handler(page, "export_header_shown")(str(sample), typed, *NONE_CHOSEN, "nl"))["offered"]
        assert offered == EXPORT_NL_TITLES, typed


def test_a_sample_cut_at_tabs_or_commas_offers_its_titles_on_row_1(tmp_path, madeup_out):
    """Ruling M5 (findings 3 and 11): a tab-separated export with decimal commas, one in UTF-16 with its byte order mark, and a
    comma-separated one with semicolons in a description: the table of the first rows shows each title in a cell of its own, the row
    field shows 1, the dropdowns offer the titles, and "Testen" reads what the export reader reads."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    tabs, wide, commas = write_cut_samples(tmp_path / "samples")      # the reviewers' three samples, as they hold them
    for sample, shown_titles, form in ((tabs, TABS_TITLES, ("Inkooporder", "Artikel", "Aantal", "comma")),
                                       (wide, WIDE_TITLES, ("Inkooporder", "Artikel", "Aantal", "comma")),
                                       (commas, COMMAS_TITLES, ("PO Number", "Item", "Qty", "point"))):
        shown = named(EXPORT_SAMPLE_SHOWN, handler(page, "export_sample_shown")(str(sample), *NONE_CHOSEN, "nl"))
        assert shown["head"]["data"][0] == ["1", *shown_titles] and shown["row"] == 1 and shown["offered"] == shown_titles, sample.name
        assert shown["field:item_code"]["choices"] == offered(shown_titles)
        po_number, item_code, quantity, numbers = form
        chosen = dict.fromkeys(EXPORT_FORM, NO_COLUMN) | {"po_number": po_number, "item_code": item_code, "quantity": quantity,
                                                          "numbers": numbers, "fill_down": False}
        tested = named(EXPORT_TESTED, handler(page, "export_tested")(*export_args(sample, chosen)))
        reading = read_export(sample, {"po_number": po_number, "item_code": item_code, "quantity": quantity}, numbers == "comma")
        assert [line[:3] for line in tested["lines"]["value"]["data"]] == [
            [doc.po_reference.value, line.line_id, line.item_code.value] for doc in reading.documents[:1] + reading.documents[1:][-1:]
            for line in doc.lines], sample.name
        assert [line[3].split(" (")[0] for line in tested["lines"]["value"]["data"]] == [
            str(line.quantity.value) for doc in reading.documents[:1] + reading.documents[1:][-1:] for line in doc.lines], sample.name
        assert tested["note"] == "" and tested["reading"].startswith("Gelezen: "), sample.name


# --- the second review round of part 2 (rulings M15 to M18) ---

def test_testing_an_export_sorted_by_delivery_date_shows_the_order_that_holds_its_total(tmp_path, madeup_out):
    """Ruling M15 (finding 1 of the check of the fix round): "Testen" on an export sorted by delivery date that ends in a total row, with
    the tick, shows the order that the total row joins, which is neither the first order nor the PO the file names last, beside those
    two; on a longer one too, whose total row stands far below the first rows the block shows."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    chosen = dict.fromkeys(EXPORT_FORM, NO_COLUMN) | SORTED_BY_DATE_COLUMNS | {"numbers": "comma", "fill_down": True}
    for sample, orders, total in ((SORTED_BY_DATE, ["250301", "250302", "250303"], "250302"),
                                  (SORTED_BY_DATE_LONG, ["250301", "250306", "250305"], "250306")):
        tested = named(EXPORT_TESTED, handler(page, "export_tested")(*export_args(sample, chosen)))
        table = tested["lines"]["value"]["data"]
        assert list(dict.fromkeys(row[0] for row in table)) == orders and tested["note"] == "", sample.name
        assert [row[0] for row in table if row[2] == "Totaal"] == [total], sample.name
        assert tested["reading"].endswith(STRINGS["nl"]["exact_export_first_and_last"]), sample.name


def test_a_sample_with_commas_in_its_title_line_or_footer_offers_its_titles(tmp_path, madeup_out):
    """Rulings M16 and M21 (findings 2 and 5 of the check of the fix round): a semicolon export with a title line and a footer that hold
    commas, one with the title line only, a tab export with such a title (also in UTF-16) and a sample whose last title holds two
    commas: the table of the first rows shows each title in a cell of its own, the row field shows the row of the titles, the dropdowns
    offer them, and "Testen" reads what the export reader reads."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    footer, title, tabs, wide, tie = write_title_samples(tmp_path / "samples")      # the checkers' five samples, as they hold them
    for sample, row, titles, fill_down in ((footer, 3, EXPORT_NL_TITLES, True), (title, 3, EXPORT_NL_TITLES, True), (tabs, 3, TITLE_COMMAS, False),
                                           (wide, 3, TITLE_COMMAS, False), (tie, 1, TIE_TITLES, False)):
        shown = named(EXPORT_SAMPLE_SHOWN, handler(page, "export_sample_shown")(str(sample), *NONE_CHOSEN, "nl"))
        assert shown["head"]["data"][row - 1][:len(titles) + 1] == [str(row), *titles], sample.name
        assert shown["row"] == row and shown["offered"] == titles and shown["field:item_code"]["choices"] == offered(titles), sample.name
        chosen = dict.fromkeys(EXPORT_FORM, NO_COLUMN) | {"po_number": "Inkooporder", "item_code": "Artikel", "unit_price": "Prijs",
                                                          "numbers": "comma", "fill_down": fill_down}
        tested = named(EXPORT_TESTED, handler(page, "export_tested")(*export_args(sample, chosen)))
        reading = read_export(sample, {"po_number": "Inkooporder", "item_code": "Artikel", "unit_price": "Prijs"}, True, fill_down)
        assert [row[:3] for row in tested["lines"]["value"]["data"]] == [
            [doc.po_reference.value, line.line_id, line.item_code.value] for doc in reading.documents[:1] + reading.documents[1:][-1:]
            for line in doc.lines] and tested["note"] == "", sample.name


def test_a_select_of_the_tab_or_a_language_switch_with_the_same_sample_reads_it_no_more(tmp_path, madeup_out, monkeypatch):
    """Ruling M11 (finding 5): choosing a sample reads it once, for its first rows and its titles; a select of the settings tab and a
    language switch with the same sample (the same path, size and modification time) use what was read; "Testen" reads it once; a sample
    changed on disk is read again."""
    import aid.readers.po_export as po_export
    import aid.review.exact_settings as exact
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    sample = tmp_path / "EXPORT_nl.csv"
    shutil.copy(EXPORT_NL, sample)
    reads, real = [], po_export.csv_text

    def counted(file):
        reads.append(Path(file).name)
        return real(file)

    for module in (po_export, exact):
        monkeypatch.setattr(module, "csv_text", counted)
    shown = named(EXPORT_SAMPLE_SHOWN, handler(page, "export_sample_shown")(str(sample), *NONE_CHOSEN, "nl"))
    assert reads == ["EXPORT_nl.csv"] and shown["row"] == 3
    opened = named(EXPORT_OPENED, handler(page, "export_opened")(str(sample), shown["row"], "nl"))        # a select of the settings tab
    relabelled = named(RELABELLED_EXPORT, handler(page, "export_relabel")("en", str(sample), shown["row"], *NONE_CHOSEN, shown["offered"],
                                                                          "point"))
    named(EXPORT_OPENED, handler(page, "export_opened")(str(sample), None, "nl"))                        # the row field emptied
    assert reads == ["EXPORT_nl.csv"] and opened["offered"] == EXPORT_NL_TITLES
    assert relabelled["head"]["value"]["data"] == table_head(EXPORT_NL)
    reads.clear()
    handler(page, "export_tested")(*export_args(sample))
    assert reads == ["EXPORT_nl.csv"]                                                                     # one read for a trial
    stamp = sample.stat().st_mtime_ns + 2_000_000_000
    os.utime(sample, ns=(stamp, stamp))                                                                   # the same file saved again
    reads.clear()
    named(EXPORT_OPENED, handler(page, "export_opened")(str(sample), 3, "nl"))
    assert reads == ["EXPORT_nl.csv"]


def test_the_tables_of_part_2_keep_their_titles_whole_and_scroll_inside_the_block(tmp_path, madeup_out):
    """Ruling M12 (as Task 32's ruling L10 for part 1): at 1366 by 768 a column title of part 2's two tables breaks between its words
    only, never inside one ("Rij" stays whole), and a table wider than the block scrolls sideways inside it: a style rule of the page for
    the two tables, which the browser check of the review round measured (no title broken inside a word, both tables scrolling)."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    heads = [block.head for block in page.blocks.values() if isinstance(block, gr.HTML) and block.head and "#export-head" in block.head]
    assert heads == ["<style>#export-head th, #export-head th *, #export-lines th, #export-lines th * { word-break: normal; overflow-wrap: "
                     "normal; }</style>"]
    without = tab(tmp_path / "share", madeup_out, share=True, **BUYER)[1]          # nothing of part 2 on a share link, its style neither
    assert not [block for block in without.blocks.values() if isinstance(block, gr.HTML) and block.head and "#export-head" in block.head]


# --- the part "Proefdraaien" at the end of the block, and the switch of the test mode (Task 33) ---

TRYOUT_OPENED = ("switch", "filled", "why", "controls", "cart", "po", "download", "note")    # the fill of the part, in the order of its outputs
TRYOUT_MADE = ("po", "download", "note")                    # what "Proefbevestiging maken (pdf)" and "... direct aan de assistent geven" give
SWITCHED = ("switch", "filled", "why", "controls", "cart", "po", "note")              # what the switch gives
TRYOUT_RELABELLED = ("title", "intro", "switch", "why", "po", "change", "make", "give", "note")
TRYOUT_HANDLERS = {"tryout_opened", "tryout_refreshed", "tryout_made", "tryout_given", "tryout_chosen", "test_mode_saved", "tryout_relabel",
                   "tryout_cart_made", "tryout_cart_relabel"}
CART_MADE = ("po", "note")                                  # what "Proefwinkelwagen maken" gives
NOW = datetime(2026, 11, 12, 9, 0)                    # the page's clock in these tests (deps())
SHOWN_PART, HIDDEN_PART = {"__type__": "update", "visible": True}, {"__type__": "update", "visible": False}
NO_DOWNLOAD = {"__type__": "update", "value": None, "visible": False}


def files(folder: Path) -> dict[Path, bytes]:
    """Every file under the folder, with its bytes."""
    return {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def test_the_try_out_is_offered_in_the_test_mode_without_a_limit_only(tmp_path, madeup_out, monkeypatch):
    """Rule 1: the part "Proefdraaien" offers a try-out only while test_mode is true and no authorization limit is set; otherwise it
    shows one line that says why, and its two buttons say the same and write nothing. Offered, its dropdown holds the POs the store
    knows; "Proefbevestiging maken (pdf)" makes the PDF for the download in the page library's temporary folder, and "Proefbevestiging
    direct aan de assistent geven" puts it into the watched folder: no other file is written. A PO that gives no try-out is refused
    with its sentence, and nothing is written."""
    monkeypatch.setenv("GRADIO_TEMP_DIR", str(tmp_path / "gradio"))              # the page library's temporary folder of this test
    nl, en = STRINGS["nl"], STRINGS["en"]
    for n, values in enumerate(({}, {"test_mode": False}, {"test_mode": True, "authorization_limit": "5000.00"})):
        folder = tmp_path / f"not_offered_{n}"
        path, page, made = tab(folder, madeup_out, **(BUYER | values))
        PoStore(folder / "po_store").add(madeup_out / "MU08_po_v1.pdf")
        shown = named(TRYOUT_OPENED, handler(page, "tryout_opened")("nl"))
        assert (shown["why"], shown["controls"], shown["note"]) == (nl["tryout_not_offered"], HIDDEN_PART, ""), values
        before = files(tmp_path)
        assert named(TRYOUT_MADE, handler(page, "tryout_made")("250108", "price_small", "nl")) == {
            "po": SAME, "download": NO_DOWNLOAD, "note": nl["tryout_not_offered"]}
        assert named(TRYOUT_MADE, handler(page, "tryout_given")("250108", "price_small", "en"))["note"] == en["tryout_not_offered"]
        assert files(tmp_path) == before, values
    folder = tmp_path / "offered"
    path, page, made = tab(folder, madeup_out, **(BUYER | {"test_mode": True}))
    shown = named(TRYOUT_OPENED, handler(page, "tryout_opened")("nl"))
    assert (shown["switch"], shown["filled"], shown["why"], shown["controls"], shown["cart"]) == (True, True, "", SHOWN_PART, SHOWN_PART)
    assert shown["po"] == {"__type__": "update", "choices": [], "value": None} and shown["note"] == nl["tryout_none_known"]
    assert named(TRYOUT_MADE, handler(page, "tryout_given")(None, "none", "nl")) == {
        "po": {"__type__": "update", "choices": [], "value": None}, "download": NO_DOWNLOAD, "note": nl["tryout_none_known"]}
    po = PoStore(folder / "po_store").add(madeup_out / "MU08_po_v1.pdf")
    shown = named(TRYOUT_OPENED, handler(page, "tryout_opened")("nl"))
    assert shown["po"] == {"__type__": "update", "choices": [("250108 (S08)", "250108")], "value": "250108"} and shown["note"] == ""
    assert shown["download"] == NO_DOWNLOAD
    before = files(tmp_path)
    made_now = named(TRYOUT_MADE, handler(page, "tryout_made")("250108", "price_small", "nl"))
    download = Path(made_now["download"]["value"])
    assert made_now["note"] == nl["tryout_made"] and made_now["download"]["visible"] is True
    assert download.name == "PROEF orderbevestiging 250108 20261112-090000.pdf" and download.parent.parent == tmp_path / "gradio"
    assert download.read_bytes() == confirmation_pdf(po, "price_small", NOW) and made_now["po"] == SAME     # made at the page's clock
    assert set(files(tmp_path)) - set(before) == {download}                     # the read-back's own folder is gone again
    assert named(TRYOUT_MADE, handler(page, "tryout_given")("250108", "price_small", "nl")) == {
        "po": SAME, "download": NO_DOWNLOAD, "note": nl["tryout_given"]}          # the download of the choice before goes (ruling Y14)
    inbox = folder / "inbox"
    assert [p.name for p in inbox.iterdir()] == [download.name] and (inbox / download.name).read_bytes() == download.read_bytes()
    assert set(files(tmp_path)) - set(before) == {download, inbox / download.name}               # the work copy is gone again
    # a PO whose item code is too long for the try-out's column, known from an export: refused with its sentence, nothing written
    export = folder / "long_code.csv"
    export.write_text("po_number,line_id,item_code,description,quantity,unit,unit_price,price_basis,delivery_date\n"
                      "250150,1,KM-0801-WWWWWWWWWWWWWWWWWWWWWWWWWWWWWW,Manometer 0-10 bar,3,st,12.50,1,2026-11-16\n", encoding="utf-8")
    PoStore(folder / "po_store").from_export(export, EXPORT_COLUMNS)
    before = files(tmp_path)
    assert named(TRYOUT_MADE, handler(page, "tryout_made")("250150", "none", "nl")) == {
        "po": SAME, "download": NO_DOWNLOAD, "note": nl["tryout_refused"].format(reason=nl["tryout_reason:item_code"])}
    assert named(TRYOUT_MADE, handler(page, "tryout_given")("250150", "none", "en"))["note"] == en["tryout_refused"].format(
        reason=en["tryout_reason:item_code"])
    assert files(tmp_path) == before
    assert nl["tryout_not_offered"] == "Proefdraaien kan alleen in de proefstand en zolang er geen fiatteringsgrens is ingesteld."
    assert en["tryout_not_offered"] == "Trying out is possible only in the test mode and while no authorization limit is set."
    assert nl["tryout_made"] == ("De proefbevestiging is gemaakt. Stuur haar als bijlage naar uw eigen postvak, naar de map die de assistent "
                                 "leest, of geef haar direct aan de assistent.")
    assert en["tryout_made"] == ("The try-out confirmation was made. Send it as an attachment to your own mailbox, to the folder the assistant "
                                 "reads, or give it to the assistant directly.")
    assert nl["tryout_given"] == ("De proefbevestiging ligt in de bewaakte map. De assistent opent de zaak bij de volgende ronde, binnen een "
                                  "minuut.")
    assert en["tryout_given"] == "The try-out confirmation lies in the watched folder. The assistant opens the case at its next pass, within a minute."
    assert nl["tryout_none_known"] == "De assistent kent nog geen inkooporders. Laat eerst een inkooporder uit Exact binnenkomen."
    assert en["tryout_none_known"] == "The assistant knows no purchase orders yet. Let a purchase order from Exact come in first."
    assert (nl["tryout_refused"], en["tryout_refused"]) == ("Van deze inkooporder kan geen proefdocument worden gemaakt: {reason}.",
                                                            "No try-out document can be made of this purchase order: {reason}.")


def test_the_switch_writes_the_test_mode_only(tmp_path, madeup_out):
    """Rule 10: the switch "Proefstand: de assistent werkt met het test-Exact" writes test_mode into the settings file and nothing else
    while the parser or Copilot reads (cleared while Azure OpenAI or Foundry reads, it writes the parser as the reader as well:
    test_switching_the_test_mode_off_while_a_service_reads_puts_the_parser_back): the key is added at the end of a file that lacks it
    and replaced where it stands after that, every other key keeping its place and its bytes. The part follows the switch: offered
    while the test mode is on (no limit is set here), the line that says why when off."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    before = path.read_text(encoding="utf-8")
    shown = named(TRYOUT_OPENED, handler(page, "tryout_opened")("nl"))
    assert (shown["switch"], shown["filled"], shown["why"], shown["controls"]) == (False, False, nl["tryout_not_offered"], HIDDEN_PART)
    assert shown["cart"] == HIDDEN_PART                                      # the second column of the part follows the first
    on = named(SWITCHED, handler(page, "test_mode_saved")(True, shown["filled"], "nl"))
    assert (on["switch"], on["filled"], on["why"], on["controls"], on["note"]) == (True, True, "", SHOWN_PART, nl["tryout_saved"])
    assert on["cart"] == SHOWN_PART
    after = path.read_text(encoding="utf-8")
    assert after == before[:-2] + ',\n    "test_mode": true\n}' and held(path) == json.loads(before) | {"test_mode": True}
    assert load_settings(path).test_mode is True
    off = named(SWITCHED, handler(page, "test_mode_saved")(False, on["filled"], "en"))
    assert (off["switch"], off["filled"], off["why"], off["controls"], off["note"]) == (False, False, en["tryout_not_offered"], HIDDEN_PART,
                                                                                        en["tryout_saved"])
    assert off["cart"] == HIDDEN_PART
    assert path.read_text(encoding="utf-8") == after.replace('"test_mode": true', '"test_mode": false')
    assert (nl["tryout_switch"], nl["tryout_saved"]) == ("Proefstand: de assistent werkt met het test-Exact", "Opgeslagen.")
    assert (en["tryout_switch"], en["tryout_saved"]) == ("Test mode: the assistant works with the test Exact", "Saved.")
    by_hand(path, reader="llm", test_mode=True)               # Copilot needs no test mode: the switch writes the test mode alone
    copilot = path.read_text(encoding="utf-8")
    off = named(SWITCHED, handler(page, "test_mode_saved")(False, True, "nl"))
    assert off["note"] == nl["tryout_saved"] and path.read_text(encoding="utf-8") == copilot.replace('"test_mode": true', '"test_mode": false')


@pytest.mark.parametrize("value", SERVICES)
def test_switching_the_test_mode_off_while_a_service_reads_puts_the_parser_back(tmp_path, madeup_out, key_log, monkeypatch, value):
    """The review's guard-1: Azure OpenAI and Foundry read in the test mode only. Switching the test mode off while one of them is the
    reader writes the parser as the reader in the same save, so that the runner, which takes the changed settings at its next pass,
    reads without AI from then on instead of keeping its old settings, and a start with these settings is not refused; the note says
    so, and the choice of the reader and the line of what reads now follow (reader_refreshed, after the switch's save)."""
    from aid.runner import _Loop, build_deps
    answering(monkeypatch)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, reader=value, **SERVICE_FIELDS[value])
    keep_key(tmp_path, value)
    (tmp_path / "cases").mkdir(exist_ok=True)
    settings = load_settings(path)
    deps = build_deps(settings, {})
    loop = _Loop(deps, path, lambda held: build_deps(held, {}))
    assert deps.reader.__name__ == "reader"                          # the reader of a model, through the service
    nl, en = STRINGS["nl"], STRINGS["en"]
    before = held(path)
    off = named(SWITCHED, handler(page, "test_mode_saved")(False, True, "nl"))
    service = nl[f"settings_reader:{value}"]
    assert off["note"] == nl["tryout_saved_reader"].format(service=service) == (
        f"Opgeslagen. {service} werkt alleen in de proefstand; de assistent leest vanaf de volgende ronde zonder AI.")
    assert held(path) == before | {"test_mode": False, "reader": "parser"} and list(held(path)) == list(before)
    assert handler(page, "reader_refreshed")("nl") == ("parser", nl["reader_state:parser"], "")   # the answer of the choice emptied
    assert en["tryout_saved_reader"].format(service=en[f"settings_reader:{value}"]).startswith("Saved. ")
    [refresh] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "reader_refreshed"]
    [switched] = [index for index, f in page.fns.items() if getattr(f.fn, "__name__", "") == "test_mode_saved"]
    assert refresh.targets == [(None, "then")] and refresh.trigger_after == switched
    assert [getattr(block, "elem_id", None) for block in refresh.outputs][1:] == ["settings-reader-state", "settings-reader-note"]
    loop.reload()                                                     # the runner's next pass: it reads with the parser now
    assert loop.deps is not deps and loop.deps.reader.__name__ == "read_with_parser"
    assert not (tmp_path / "cases" / "runner.log").exists()


def test_the_switch_refuses_a_save_when_the_file_changed_meanwhile(tmp_path, madeup_out):
    """Amendment 3: the switch keeps the value it was filled with, as Task 32's block keeps its form (ruling L6). When the file no
    longer holds that value (another browser tab, or the file itself, changed it meanwhile), a toggle writes nothing and the switch is
    filled again from the file, which the note says in the switch's own sentence (ruling Y6); so is a switch whose fill the page no
    longer knows (the page was started again), and a file that cannot be read refuses with its line and writes nothing."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    shown = named(TRYOUT_OPENED, handler(page, "tryout_opened")("nl"))
    by_hand(path, test_mode=True)
    before = path.read_bytes()
    refused = named(SWITCHED, handler(page, "test_mode_saved")(True, shown["filled"], "nl"))
    assert (refused["switch"], refused["filled"], refused["note"]) == (True, True, nl["tryout_switch_refilled"]) and path.read_bytes() == before
    assert (refused["why"], refused["controls"], refused["cart"]) == ("", SHOWN_PART, SHOWN_PART)        # the part as the file now gives it
    again = named(SWITCHED, handler(page, "test_mode_saved")(False, None, "nl"))
    assert (again["switch"], again["filled"], again["note"]) == (True, True, nl["tryout_switch_refilled"]) and path.read_bytes() == before
    english = named(SWITCHED, handler(page, "test_mode_saved")(True, False, "en"))
    assert (english["switch"], english["note"]) == (True, STRINGS["en"]["tryout_switch_refilled"]) and path.read_bytes() == before
    # ruling Y6 (finding 8): the switch's own sentence, which asks the buyer to redo nothing
    assert nl["tryout_switch_refilled"] == ("De proefstand is intussen op een andere plek gewijzigd; de schakelaar toont nu wat het "
                                            "instellingenbestand bevat.")
    assert STRINGS["en"]["tryout_switch_refilled"] == "The test mode was changed elsewhere meanwhile; the switch now shows what the settings file holds."
    path.write_text("{ not json", encoding="utf-8")
    broken = named(SWITCHED, handler(page, "test_mode_saved")(False, True, "nl"))
    assert (broken["switch"], broken["note"]) == (True, f"{unreadable('nl')} {STRINGS['nl']['settings_file_slip'].format(line=1, char=3)}")
    assert path.read_text(encoding="utf-8") == "{ not json"


def test_the_try_out_part_stands_at_the_end_of_the_exact_block(tmp_path, madeup_out):
    """Amendment 5: the part is the last of the block "Koppeling met Exact", built by functions of its own, each handler bound as the
    page shows it, with strings of its own in one block after the block's own strings in each language, so that the parts other tasks
    add to the block merge beside it. The language switch relabels it and keeps what is chosen. On a share link and without a settings
    file it is not there."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    exact = section(page, "exact")

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]
    [fill] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "tryout_opened"]
    filled = fill.outputs[1]
    assert isinstance(filled, gr.State)

    def name(component) -> str:
        if component is filled:
            return "filled"
        if isinstance(component, gr.Button):
            return f"button {component.value}"
        if getattr(component, "elem_id", None):
            return component.elem_id
        return getattr(component, "label", None) or str(getattr(component, "value", ""))

    def bound(fn_name: str) -> tuple:
        [f] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == fn_name]
        return (sorted((name(page.blocks[block]) if block != page._id else "page", event) for block, event in f.targets),
                [name(component) for component in f.inputs], [name(component) for component in f.outputs])

    shown = [block for block in inside(exact) if isinstance(block, (gr.Markdown, gr.Checkbox, gr.Dropdown, gr.Radio, gr.Button, gr.File))]
    part = [name(block) for block in shown][[name(block) for block in shown].index(f"### {nl['tryout_title']}"):]
    # finding T1 of the rehearsal of 16 November: the answer of the two buttons of the try-out stands right under them, where it stood
    # under the cart's part, out of view; outside the column tryout-controls, which is hidden while the test mode is off and the note
    # still says what a toggle of the switch did, and the cart's part in a second column after it (tryout-cart), shown with the first
    # the settings redesign (Task 6): the switch of the test mode stands in the last row of the block's overview, before the part
    assert part == [f"### {nl['tryout_title']}", nl["tryout_intro"], "tryout-why", nl["tryout_po"], nl["tryout_change"],
                    f"button {nl['tryout_make']}", f"button {nl['tryout_give']}", "tryout-note", "tryout-download", "tryout-cart-change",
                    f"button {nl['tryout_cart_make']}"]
    assert [name(block) for block in shown].index(nl["tryout_switch"]) < [name(block) for block in shown].index(f"### {nl['exact_part_po']}")
    [controls] = [block for block in inside(exact) if getattr(block, "elem_id", None) == "tryout-controls"]
    assert controls.visible is False and [name(block) for block in inside(controls) if block in shown] == [
        nl["tryout_po"], nl["tryout_change"], f"button {nl['tryout_make']}", f"button {nl['tryout_give']}"]
    [cart_part] = [block for block in inside(exact) if getattr(block, "elem_id", None) == "tryout-cart"]
    assert cart_part.visible is False and [name(block) for block in inside(cart_part) if block in shown] == [
        "tryout-download", "tryout-cart-change", f"button {nl['tryout_cart_make']}"]
    [note] = [block for block in shown if getattr(block, "elem_id", None) == "tryout-note"]
    assert note not in inside(controls) and note not in inside(cart_part) and note.parent is controls.parent is cart_part.parent
    [change] = [block for block in inside(exact) if getattr(block, "label", None) == nl["tryout_change"]]
    assert change.choices == [(nl[f"tryout_change:{value}"], value) for value in CHANGES] and change.value == "none"
    # Task 41: the try-out cart has a choice of its own under a question of its own, with the two changes a cart can show, and one
    # button; the two questions read differently, so that the page says which choice belongs to the cart
    [cart_change] = [block for block in inside(exact) if getattr(block, "label", None) == nl["tryout_cart_change"]]
    assert cart_change.elem_id == "tryout-cart-change" and cart_change.value == "none" and isinstance(cart_change, gr.Radio)
    assert (nl["tryout_cart_change"], en["tryout_cart_change"]) == ("Wat wijkt af in de proefwinkelwagen?", "What differs in the try-out cart?")
    assert nl["tryout_cart_change"] != nl["tryout_change"] and en["tryout_cart_change"] != en["tryout_change"]
    assert cart_change.choices == [(nl[f"tryout_cart_change:{value}"], value) for value in CART_CHANGES] == [
        ("Niets", "none"), ("De prijs van de eerste regel is 1 procent hoger", "price_small")]
    language = nl["language"]
    part_outputs = [nl["tryout_switch"], "filled", "tryout-why", "tryout-controls", "tryout-cart", nl["tryout_po"]]
    assert bound("tryout_opened") == ([(nl["settings_tab"], "select"), ("page", "load")], [language], [*part_outputs, "tryout-download", "tryout-note"])
    assert bound("tryout_made") == ([(f"button {nl['tryout_make']}", "click")], [nl["tryout_po"], nl["tryout_change"], language],
                                    [nl["tryout_po"], "tryout-download", "tryout-note"])
    assert bound("tryout_given") == ([(f"button {nl['tryout_give']}", "click")], [nl["tryout_po"], nl["tryout_change"], language],
                                     [nl["tryout_po"], "tryout-download", "tryout-note"])
    assert bound("tryout_refreshed") == ([(f"button {nl['exact_refresh']}", "click")], [language, nl["tryout_po"]],
                                         [*part_outputs, "tryout-download", "tryout-note"])           # ruling Y7: "Stand vernieuwen"
    assert bound("tryout_chosen") == ([(nl["tryout_po"], "input"), (nl["tryout_change"], "input")], [], ["tryout-download"])   # ruling Y14
    assert bound("test_mode_saved") == ([(nl["tryout_switch"], "input")], [nl["tryout_switch"], "filled", language], [*part_outputs, "tryout-note"])
    assert bound("tryout_relabel")[0] == [(language, "change")]
    assert bound("tryout_relabel")[1] == [language, nl["tryout_change"]]
    assert bound("tryout_cart_made") == ([(f"button {nl['tryout_cart_make']}", "click")], [nl["tryout_po"], "tryout-cart-change", language],
                                         [nl["tryout_po"], "tryout-note"])
    assert bound("tryout_cart_relabel") == ([(language, "change")], [language, "tryout-cart-change"],
                                            ["tryout-cart-change", f"button {nl['tryout_cart_make']}"])
    assert handler(page, "tryout_cart_relabel")("en", "price_small") == (
        {"__type__": "update", "label": en["tryout_cart_change"], "value": "price_small",
         "choices": [("Nothing", "none"), ("The price of the first line is 1 percent higher", "price_small")]},
        {"__type__": "update", "value": "Make try-out cart"})
    relabelled = named(TRYOUT_RELABELLED, handler(page, "tryout_relabel")("en", "price_small"))
    assert (relabelled["title"], relabelled["intro"], relabelled["why"], relabelled["note"]) == (
        f"### {en['tryout_title']}", en["tryout_intro"], en["tryout_not_offered"], "")
    assert (relabelled["switch"]["label"], relabelled["po"]["label"], relabelled["make"]["value"], relabelled["give"]["value"]) == (
        en["tryout_switch"], en["tryout_po"], en["tryout_make"], en["tryout_give"])
    assert relabelled["change"] == {"__type__": "update", "label": en["tryout_change"], "value": "price_small",
                                    "choices": [(en[f"tryout_change:{value}"], value) for value in CHANGES]}
    # the strings: one block of their own right after the block's own strings, in the same order in both languages
    for strings in (nl, en):
        keys = list(strings)
        mine = ["exact_state_to_enter", "hand_test_mode", "hand_tryout", *[key for key in keys if key.startswith("tryout_")]]
        start = keys.index(mine[0])                  # after the block's own strings, those of its parts (part 2 of Task 39) included
        assert keys[start:start + len(mine)] == mine and keys[start - 1].startswith("exact_")
        assert not [key for key in keys[start + len(mine):] if key.startswith("exact_")]
    assert [key for key in nl if key.startswith("tryout_")] == [key for key in en if key.startswith("tryout_")]
    assert [nl[f"tryout_change:{value}"] for value in CHANGES] == [
        "Niets: alles komt overeen", "De prijs van de eerste regel is 1 procent hoger", "De prijs van de eerste regel is 10 procent hoger",
        "De leverdatum van de eerste regel is drie dagen later", "De leverdatum van de eerste regel is zestig dagen later"]
    assert [en[f"tryout_change:{value}"] for value in CHANGES] == [
        "Nothing: everything agrees", "The price of the first line is 1 percent higher", "The price of the first line is 10 percent higher",
        "The delivery date of the first line is three days later", "The delivery date of the first line is sixty days later"]
    assert (nl["tryout_title"], en["tryout_title"]) == ("Proefdraaien met een inkooporder uit Exact", "Trying out with a purchase order from Exact")
    assert nl["tryout_intro"] == ("Maak hier voor een bekende inkooporder een verzonnen bevestiging of winkelwagen met een gekozen "
                                  "afwijking; het proefdocument blijft op deze pc.")
    assert en["tryout_intro"] == ("Make a made-up confirmation or cart with a chosen difference for a known purchase order here; the try-out "
                                  "document stays on this PC.")
    assert (nl["tryout_po"], en["tryout_po"], nl["tryout_change"], en["tryout_change"]) == ("Inkooporder", "Purchase order", "Wat wijkt af?",
                                                                                            "What differs?")
    assert (nl["tryout_make"], en["tryout_make"]) == ("Proefbevestiging maken (pdf)", "Make try-out confirmation (PDF)")
    assert (nl["tryout_give"], en["tryout_give"]) == ("Proefbevestiging direct aan de assistent geven",
                                                      "Give the try-out confirmation to the assistant directly")
    assert (nl["tryout_cart_make"], en["tryout_cart_make"]) == ("Proefwinkelwagen maken", "Make try-out cart")
    assert nl["tryout_cart_made"] == ("De proefwinkelwagen staat klaar. Open {link} in de browser waarin de uitbreiding van de assistent staat: "
                                      "de balk bovenaan de pagina laat de uitkomst zien.")
    assert en["tryout_cart_made"] == ("The try-out cart is ready. Open {link} in the browser that holds the assistant's extension: the bar at "
                                      "the top of the page shows the outcome.")
    for key in [key for key in nl if key.startswith("tryout_")]:
        assert re.findall(r"\{(\w+)\}", nl[key]) == re.findall(r"\{(\w+)\}", en[key]) and not re.search(r"[—–_]", nl[key] + en[key]), key
    # not there on a share link, nor without a settings file
    assert not {getattr(f.fn, "__name__", "") for f in tab(tmp_path / "share", madeup_out, share=True, **BUYER)[1].fns.values()} & TRYOUT_HANDLERS
    assert not {getattr(f.fn, "__name__", "") for f in build_app(deps(tmp_path / "nofile", madeup_out)).fns.values()} & TRYOUT_HANDLERS
    assert TRYOUT_HANDLERS <= {getattr(f.fn, "__name__", "") for f in page.fns.values()}


def test_the_try_out_cart_button_writes_the_page_and_gives_its_link(tmp_path, madeup_out):
    """Task 41, rule 6 and amendment 4: "Proefwinkelwagen maken" writes the try-out cart of the order chosen, as it stands in the
    store, with the change chosen under the cart's own question, "Wat wijkt af in de proefwinkelwagen?", as
    <cases_root>/tryout/<PO>_<change>.html, once the page read back as the order with that change alone; its note gives the link to
    it on the capture server, and nothing else is written. A
    press with no order chosen takes the order filed last. The button is offered where a try-out is, and an order that gives no
    try-out cart is refused with the sentence of its reason, nothing written."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    folder, page = offered_page(tmp_path / "offered", madeup_out)
    store = PoStore(folder / "po_store")
    assert named(CART_MADE, handler(page, "tryout_cart_made")(None, "none", "nl")) == {
        "po": {"__type__": "update", "choices": [], "value": None}, "note": nl["tryout_none_known"]}
    po = store.add(madeup_out / "MU08_po_v1.pdf")
    before = files(tmp_path)
    made = named(CART_MADE, handler(page, "tryout_cart_made")("250108", "price_small", "nl"))
    link = "http://127.0.0.1:7870/tryout/250108_price_small.html"
    assert made == {"po": SAME, "note": nl["tryout_cart_made"].format(link=f"[{link}]({link})")}
    written = folder / "cases" / "tryout" / "250108_price_small.html"
    assert set(files(tmp_path)) - set(before) == {written}                      # the one file written; the read-back's folder is gone
    assert written.read_text(encoding="utf-8") == cart_html(po, "price_small", NOW.date())           # made on the day of the page's clock
    assert "<h1>Proefwinkel (verzonnen pagina)</h1>" in written.read_text(encoding="utf-8")
    again = named(CART_MADE, handler(page, "tryout_cart_made")(None, None, "en"))       # nothing chosen: the order filed last, no change
    link = "http://127.0.0.1:7870/tryout/250108_none.html"
    assert again == {"po": {"__type__": "update", "choices": [("250108 (S08)", "250108")], "value": "250108"},
                     "note": en["tryout_cart_made"].format(link=f"[{link}]({link})")}
    assert (folder / "cases" / "tryout" / "250108_none.html").read_text(encoding="utf-8") == cart_html(po, "none", NOW.date())
    # the cart is made of the order as it stands: a look from an export filed after the PDF, which is what the pre-check compares with
    export_of(folder, "250108,1,KM-0801,Manometer 0-10 bar,3,st,13.00,1,2026-11-16\n250108,2,KM-0802,Pakking,5,st,2.00,1,2026-11-16\n")
    v1 = store.root / "250108" / "v1" / "po.json"
    os.utime(store.root / "250108" / "e1" / "po.json", (v1.stat().st_mtime + 60, v1.stat().st_mtime + 60))
    assert handler(page, "tryout_cart_made")("250108", "none", "nl")[1].startswith("De proefwinkelwagen staat klaar.")
    assert "<td>13,00</td>" in (folder / "cases" / "tryout" / "250108_none.html").read_text(encoding="utf-8")
    # an order that gives no try-out cart: no price to raise, and an order the pre-check would only guess
    export_of(folder, "250160,1,KM-0901,Pakking,5,st,,1,2026-11-16\n250160,2,KM-0902,Sluitring,100,st,,1,2026-11-16\n")
    store.add(ANDERS_PO, ANDERS_LAYOUT)
    before = files(tmp_path)
    for po_number, change, reason in (("250160", "price_small", "no_price"), ("IB-2600417", "none", "not_found")):
        for language, strings in (("nl", nl), ("en", en)):
            assert named(CART_MADE, handler(page, "tryout_cart_made")(po_number, change, language)) == {
                "po": SAME, "note": strings["tryout_refused"].format(reason=strings[f"tryout_reason:{reason}"])}, (po_number, language)
    assert files(tmp_path) == before
    # not offered: the line why, and nothing written
    for n, values in enumerate(({}, {"test_mode": True, "authorization_limit": "5000.00"})):
        closed_folder = tmp_path / f"closed_{n}"
        path, closed, made = tab(closed_folder, madeup_out, **(BUYER | values))
        PoStore(closed_folder / "po_store").add(madeup_out / "MU08_po_v1.pdf")
        before = files(tmp_path)
        assert named(CART_MADE, handler(closed, "tryout_cart_made")("250108", "none", "nl")) == {"po": SAME, "note": nl["tryout_not_offered"]}
        assert files(tmp_path) == before, values
    # a settings file that cannot be read: its line, nothing written
    (folder / "settings.json").write_text("{ not json", encoding="utf-8")
    assert named(CART_MADE, handler(page, "tryout_cart_made")("250108", "none", "nl")) == {
        "po": SAME, "note": f"{unreadable('nl')} {nl['settings_file_slip'].format(line=1, char=3)}"}


def offered_page(tmp_path: Path, madeup_out: Path, **values):
    """The page on a made-up settings file in the test mode without a limit, its PO store empty: (the folder, the page)."""
    path, page, made = tab(tmp_path, madeup_out, **(BUYER | {"test_mode": True} | values))
    return path.parent, page


def export_of(folder: Path, rows: str) -> None:
    """File the rows of an export (with the title row of the made-up exports) in the folder's PO store, as looks."""
    export = folder / "rows.csv"
    export.write_text("po_number,line_id,item_code,description,quantity,unit,unit_price,price_basis,delivery_date\n" + rows, encoding="utf-8")
    PoStore(folder / "po_store").from_export(export, EXPORT_COLUMNS)


def test_the_part_follows_the_store(tmp_path, madeup_out, monkeypatch):
    """Ruling Y7, finding 9: "Stand vernieuwen" fills the part again as the store now stands, the dropdown and its note, keeping the
    order chosen while the store knows it; and a button pressed with no order chosen fills the dropdown from the store before it
    answers, so that it never says that the assistant knows no purchase order while the store holds one."""
    monkeypatch.setenv("GRADIO_TEMP_DIR", str(tmp_path / "gradio"))
    folder, page = offered_page(tmp_path, madeup_out)
    nl = STRINGS["nl"]
    shown = named(TRYOUT_OPENED, handler(page, "tryout_opened")("nl"))
    assert (shown["po"]["choices"], shown["note"]) == ([], nl["tryout_none_known"])
    store = PoStore(folder / "po_store")
    store.add(madeup_out / "MU08_po_v1.pdf")                # the next pass of the runner files a PO
    refreshed = named(TRYOUT_OPENED, handler(page, "tryout_refreshed")("nl", None))
    assert refreshed["po"] == {"__type__": "update", "choices": [("250108 (S08)", "250108")], "value": "250108"} and refreshed["note"] == ""
    assert (refreshed["switch"], refreshed["filled"], refreshed["why"], refreshed["controls"], refreshed["download"]) == (
        True, True, "", SHOWN_PART, NO_DOWNLOAD)
    os.utime(store.root / "250108" / "v1" / "po.json", (1_700_000_000, 1_700_000_000))
    store.add(madeup_out / "MU01_po_v1.pdf")                # filed after 250108: the one filed last, but 250108 stays chosen
    kept = named(TRYOUT_OPENED, handler(page, "tryout_refreshed")("nl", "250108"))
    assert kept["po"]["value"] == "250108" and [number for _, number in kept["po"]["choices"]] == ["250101", "250108"]
    assert kept["download"] == SAME                         # the choice shown is the same, so is the download
    # a press with no order chosen: the dropdown filled from the store (the one filed last chosen) and the try-out of that order
    made = named(TRYOUT_MADE, handler(page, "tryout_made")(None, "none", "nl"))
    assert made["po"] == {"__type__": "update", "choices": [("250101 (S01)", "250101"), ("250108 (S08)", "250108")], "value": "250101"}
    assert made["note"] == nl["tryout_made"] and Path(made["download"]["value"]).name == "PROEF orderbevestiging 250101 20261112-090000.pdf"
    given = named(TRYOUT_MADE, handler(page, "tryout_given")(None, "none", "en"))
    assert given["po"]["value"] == "250101" and given["note"] == STRINGS["en"]["tryout_given"]


def test_the_language_switch_keeps_the_note_that_no_order_is_known(tmp_path, madeup_out):
    """Ruling Y13, finding 14: switching the page's language gives the note that the assistant knows no purchase order in the new
    language, while the part is offered and the store knows none; once the store knows one, the note is emptied as before."""
    folder, page = offered_page(tmp_path, madeup_out)
    for language in ("en", "nl"):
        assert named(TRYOUT_RELABELLED, handler(page, "tryout_relabel")(language, "none"))["note"] == STRINGS[language]["tryout_none_known"]
    PoStore(folder / "po_store").add(madeup_out / "MU08_po_v1.pdf")
    assert named(TRYOUT_RELABELLED, handler(page, "tryout_relabel")("en", "none"))["note"] == ""
    path, closed, made = tab(tmp_path / "off", madeup_out, **BUYER)                   # not offered: the line why, and no note
    relabelled = named(TRYOUT_RELABELLED, handler(closed, "tryout_relabel")("en", "none"))
    assert (relabelled["why"], relabelled["note"]) == (STRINGS["en"]["tryout_not_offered"], "")


def test_the_download_follows_the_choice(tmp_path, madeup_out, monkeypatch):
    """Ruling Y14: a new choice of the order or of the change, by the buyer, and a press of "Proefbevestiging direct aan de assistent
    geven" clear the download shown, so that the file offered is always the one of the choice shown."""
    monkeypatch.setenv("GRADIO_TEMP_DIR", str(tmp_path / "gradio"))
    folder, page = offered_page(tmp_path, madeup_out)
    PoStore(folder / "po_store").add(madeup_out / "MU08_po_v1.pdf")
    made = named(TRYOUT_MADE, handler(page, "tryout_made")("250108", "price_small", "nl"))
    assert made["download"]["visible"] is True
    assert handler(page, "tryout_chosen")() == NO_DOWNLOAD
    assert named(TRYOUT_MADE, handler(page, "tryout_given")("250108", "price_small", "nl"))["download"] == NO_DOWNLOAD


def test_the_order_filed_last_is_chosen(tmp_path, madeup_out):
    """Ruling Y10, mutant M12: with two purchase orders in the store, the dropdown offers both, the one filed last first and chosen."""
    folder, page = offered_page(tmp_path, madeup_out)
    store = PoStore(folder / "po_store")
    store.add(madeup_out / "MU08_po_v1.pdf")
    store.add(madeup_out / "MU01_po_v1.pdf")
    os.utime(store.root / "250108" / "v1" / "po.json", (1_700_000_000, 1_700_000_000))
    os.utime(store.root / "250101" / "v1" / "po.json", (1_700_000_060, 1_700_000_060))
    shown = named(TRYOUT_OPENED, handler(page, "tryout_opened")("nl"))
    assert shown["po"] == {"__type__": "update", "choices": [("250101 (S01)", "250101"), ("250108 (S08)", "250108")], "value": "250101"}
    os.utime(store.root / "250108" / "v1" / "po.json", (1_700_000_120, 1_700_000_120))
    assert named(TRYOUT_OPENED, handler(page, "tryout_opened")("nl"))["po"]["value"] == "250108"


def test_a_try_out_the_read_back_refuses_says_why_and_writes_nothing(tmp_path, madeup_out, monkeypatch):
    """Rulings Y1 and Y12 on the page, findings 1, 12 and 15: a try-out is read back before it leaves the page; one refused says why
    by the sentence of its reason, on both buttons and in both languages, and writes nothing: no download, nothing in the watched
    folder, and nothing left of the read-back. Never does the page say "Dit is niet gelukt (ValueError)." of a try-out the code
    knows."""
    monkeypatch.setenv("GRADIO_TEMP_DIR", str(tmp_path / "gradio"))
    folder, page = offered_page(tmp_path, madeup_out)
    export_of(folder, "260001,1,KM-0801,Manometer,3,st,12.50,1,2026-11-16\n"                     # a unit the font cannot print
                      "260001,2,KM-0802,Bout,3,\u03bcm,0.50,1,2026-11-16\n"
                      "260006,1,KM-0801,Manometer,3,verpakkingseenheid,12.50,1,2026-11-16\n"     # finding 15: a unit too wide
                      "260007,1,KM-0802,Bout,3,st,12.50,10000,2026-11-16\n"                      # and a price basis too wide
                      "IB5,1,KM-5001,Kogelkraan DN25,10,st,12.50,1,2026-11-16\n")                # finding 12: one line, a short number
    reasons = {"260001": "character", "260006": "value", "260007": "value", "IB5": "not_found"}
    before = files(tmp_path)
    for po_number, reason in reasons.items():
        for language in ("nl", "en"):
            strings = STRINGS[language]
            sentence = strings["tryout_refused"].format(reason=strings[f"tryout_reason:{reason}"])
            assert named(TRYOUT_MADE, handler(page, "tryout_made")(po_number, "price_small", language)) == {
                "po": SAME, "download": NO_DOWNLOAD, "note": sentence}, (po_number, language)
            assert named(TRYOUT_MADE, handler(page, "tryout_given")(po_number, "none", language))["note"] == sentence
    assert files(tmp_path) == before and not (folder / "inbox").exists() and not (folder / "cases").exists()


def test_switching_the_test_mode_off_names_the_changes_of_try_outs_still_open(tmp_path, madeup_out):
    """Ruling Y4(d), finding 5 (the reviewers' s3_switch_off.py): when the switch turns the test mode off while the list "In Exact
    invoeren" still holds changes that only try-out documents asked, its note says how many and that they are to be dropped, not
    entered in the real Exact; it still writes test_mode and nothing else (rule 10). It counts the try-out's changes only (ruling Y21):
    a supplier's own confirmation of the same order (MU08's) stands on the list beside them and is not counted. One change is named in
    the singular (ruling Y24). Without such changes the note is "Opgeslagen."."""
    from aid.decider import NoDecider
    from aid.execution.writer import PreparedWriter
    from aid.pipeline import Deps, read_with_parser, run_case
    from aid.sources.upload import open_upload_case
    from aid.tryout import made_from

    folder, page = offered_page(tmp_path, madeup_out)
    path = folder / "settings.json"
    settings = load_settings(path)
    store = PoStore(settings.po_store_root, settings.authorization_limit)
    store.add(madeup_out / "MU08_po_v1.pdf")
    made = folder / "made.pdf"
    made.write_bytes(confirmation_pdf(made_from(store, "250108"), "price_small", NOW))
    d = Deps(settings=settings, store=store, reader=read_with_parser, decider=NoDecider(), writer=PreparedWriter(settings.cases_root / "prepared"),
             mailer=None, clock=lambda: NOW)
    run_case(open_upload_case(settings.cases_root, [madeup_out / "MU08_conf.pdf"], "250108", "confirmation", NOW), d)    # the supplier's own
    run_case(open_upload_case(settings.cases_root, [made], "250108", "confirmation", NOW.replace(minute=1)), d)
    assert len(open_changes(settings.cases_root / "prepared")) == 4                # two of the supplier's, two of the try-out's
    nl, en = STRINGS["nl"], STRINGS["en"]
    shown = named(TRYOUT_OPENED, handler(page, "tryout_opened")("nl"))
    before = held(path)
    off = named(SWITCHED, handler(page, "test_mode_saved")(False, shown["filled"], "nl"))
    assert off["note"] == nl["tryout_saved_open"].format(n=2) and held(path) == before | {"test_mode": False}
    assert off["note"] == ("Opgeslagen. Op de lijst In Exact invoeren staan nog 2 wijzigingen uit proefdocumenten. Voer die niet in het echte "
                           "Exact in; laat ze vallen.")
    on = named(SWITCHED, handler(page, "test_mode_saved")(True, off["filled"], "en"))
    assert on["note"] == en["tryout_saved"]                                     # switched on: nothing to say
    off = named(SWITCHED, handler(page, "test_mode_saved")(False, on["filled"], "en"))
    assert off["note"] == ("Saved. The list Enter in Exact still holds 2 changes from try-out documents. Do not enter them in the real Exact; "
                           "drop them.")
    tryout_ids = [change.ids for change in open_changes(settings.cases_root / "prepared") if change.tryout]
    mark(settings.cases_root / "prepared", tryout_ids[0], "dropped", NOW)        # one of the try-out's two left: the singular
    for language, sentence in (("nl", "Opgeslagen. Op de lijst In Exact invoeren staat nog 1 wijziging uit een proefdocument. Voer die niet in "
                                      "het echte Exact in; laat die vallen."),
                               ("en", "Saved. The list Enter in Exact still holds 1 change from a try-out document. Do not enter it in the real "
                                      "Exact; drop it.")):
        on = named(SWITCHED, handler(page, "test_mode_saved")(True, off["filled"], language))
        off = named(SWITCHED, handler(page, "test_mode_saved")(False, on["filled"], language))
        assert off["note"] == sentence == STRINGS[language]["tryout_saved_open_one"]
    mark(settings.cases_root / "prepared", tryout_ids[1], "dropped", NOW)
    on = named(SWITCHED, handler(page, "test_mode_saved")(True, off["filled"], "nl"))
    assert named(SWITCHED, handler(page, "test_mode_saved")(False, on["filled"], "nl"))["note"] == nl["tryout_saved"]
    assert len(open_changes(settings.cases_root / "prepared")) == 2               # the supplier's own changes stay, to enter


def test_the_documents_say_what_the_second_review_round_of_the_try_out_settled():
    """The rulings of the second review round of Task 33 in the documents: MANUAL 2.1 says how the digest marks a try-out (Y17);
    tryout_mark's docstring and the README say that a try-out writes through the prepared writer only (Y18); 3.17 says how wide an
    item code may be (Y20), names the reason of a version the aid could not choose (Y22), says that the demo folder knows the made-up
    orders already (Y23), and begins the hand-over's step 1 by opening the block, which step 2 no longer does (Y25)."""
    nl, manual = STRINGS["nl"], manual_sections()
    digest, exact = manual["2.1"], manual["3.17"]
    assert '"(proefdocument)"' in digest and '"(zelf in Exact doen)"' in digest and "leaves its changes out" in digest
    mark_doc = " ".join(Path("aid/tryout_mark.py").read_text(encoding="utf-8").split())
    readme = Path("aid/README.md").read_text(encoding="utf-8")
    for text in (mark_doc, readme):
        assert "the prepared writer only, never through the Exact writer" in text
    assert "about 100 points" in exact and '"KM-08-00417-ABC-2026"' in exact and "such as twenty capitals" in exact
    assert "an item code of up to 20 characters prints whole" not in exact
    assert f'"{nl["tryout_reason:version"]}"' in exact
    assert "The demo folder knows the made-up orders already" in exact and 'such as 250108 under "Inkooporder"' in exact
    assert '1. Open "Koppeling met Exact" and switch the test mode off' in exact
    assert '2. Open "Koppeling met Exact' not in exact


def test_the_manual_walks_the_owners_test_and_the_hand_over_starts_empty_with_the_test_mode_off():
    """Step 5 and amendment 4: section 3.17 walks the owner's test (a purchase order from the test Exact, a try-out, the result) and
    names the part's controls as the page does; the hand-over lists of sections 3.16 and 3.17 say that the hand-over starts with an
    empty data folder and the test mode off; section 3.2 describes the setting."""
    nl, manual = STRINGS["nl"], manual_sections()
    exact, folder = manual["3.17"], manual["3.16"]
    for key in ("tryout_title", "tryout_switch", "tryout_po", "tryout_change", "tryout_change:price_small", "tryout_make", "tryout_give",
                "tryout_not_offered", "tryout_given", "hand_test_mode"):
        assert f"\"{nl[key]}\"" in exact, key                                               # quoted word for word
    assert "B3" in exact and "test Exact" in exact and "nothing made up" in exact
    for section in (exact, folder):
        assert "The hand-over starts with an empty data folder and the test mode off" in section
    assert "`test_mode`" in manual["3.2"] and "`test_mode`" in manual["3.16"]


def test_the_documents_say_what_the_review_round_of_the_try_out_settled():
    """The rulings of the review round of Task 33, in the manual, the README and settings.py: the try-out's reasons and notes quoted
    word for word in 3.17 (rulings Y1, Y4, Y6, Y12), the sentence on another number as it is after the read-back (Y5), when the
    dropdown is filled (Y7), the own-PC walk with the launcher and the first cases of a supplier (Y8), the tab's line of the test mode
    whatever the limit, ended by the switch alone (Y11), and switching the test mode off as a step of its own of the hand-over in 3.16
    and 3.17 (Y11)."""
    nl, manual = STRINGS["nl"], manual_sections()
    exact, folder, settings_section, tab_section = manual["3.17"], manual["3.16"], manual["3.2"], manual["2.6"]
    sentence = nl["tryout_refused"].format(reason=nl["tryout_reason:no_lines"])
    assert f"\"{sentence}\"" in exact
    for reason in ("no_price", "no_date", "character", "item_code", "value", "read_back", "not_found"):
        assert f"\"{nl[f'tryout_reason:{reason}']}\"" in exact, reason
    for key in ("tryout_switch_refilled", "tryout_nothing_sent", "tryout_none_known"):
        assert f"\"{nl[key]}\"" in exact, key
    assert f"\"{nl['tryout_saved_open'].format(n=2)}\"" in exact and "\"try-out document outside the test mode\"" in exact
    assert "\"not sent (try-out document: nothing is sent)\"" in exact and "\"(proefdocument)\"" in exact and "(proefdocument)" in tab_section
    for gone in ("Dit is niet gelukt (ValueError).", nl["settings_buyer_refilled"], "another number finds its order by the lines",
                 "so that no request to approve an order again can come of it", "prints wrong, which only the owner's own order shows"):
        assert gone not in exact, gone
    assert "a try-out is made only when the assistant would find its order" in exact and "refused with its reason" in exact     # Y5
    assert "with \"Stand vernieuwen\", so press \"Stand vernieuwen\" once the state names the order" in exact                      # Y7
    assert "python3 -m aid.start --settings live/settings.json" in exact and "section 3.4.1" in exact                               # Y8
    assert f"\"{nl['settings_field:first_cases_review']}\" to 5" in exact and "with 0 the aid takes the price over by itself" in exact
    assert "only its rows on the tab \"In Exact invoeren\" show the change" in exact
    assert "whatever `authorization_limit` holds" in settings_section and "only the switch ends it" in settings_section            # Y11
    assert "whatever the authorization limit" in tab_section
    readme = Path("aid/README.md").read_text(encoding="utf-8")
    assert "whatever the authorization limit" in readme and "only the switch on the settings tab ends it" in readme
    assert "only the switch on the settings tab ends it" in " ".join(Path("aid/settings.py").read_text(encoding="utf-8").split())
    assert "2. Switch the test mode off on the settings tab" in folder
    assert '1. Open "Koppeling met Exact" and switch the test mode off' in exact          # ruling Y25 of the second round
    for section in (exact, folder, settings_section, tab_section):
        assert not re.search(r"[—–]", section)


# --- the connection to Exact, part 3: the columns of an export of articles set from a sample (Task 42) ---

from aid.review.exact_settings import ARTICLE_FORM, article_label, articles_headers  # noqa: E402
from aid.tests.helpers import write_sheet  # noqa: E402

ARTICLE_CHOSEN = tuple(f"field:{field}" for field in ARTICLE_FORM)                             # the three dropdowns, by the field of each
ARTICLES_OPENED = (*ARTICLE_CHOSEN, "numbers", "offered", "articles_filled")                    # the fill of part 3, in its order
ARTICLES_SAMPLE_SHOWN = ("head", "sample_note", "row", *ARTICLE_CHOSEN, "offered", "reading", "rows", "note")
ARTICLES_HEADER_SHOWN = (*ARTICLE_CHOSEN, "offered", "sample_note")
ARTICLES_TESTED = ("reading", "rows", "note")                                                   # what "Testen" gives
ARTICLES_SAVED = ("note", "articles_filled", "reading", "rows")                                 # what "Opslaan" gives
ARTICLES_RELABEL = ("part", "intro", "sample", "head", "sample_note", "row", *ARTICLE_CHOSEN, "numbers", "test", "save", "note", "reading", "rows")
NO_ARTICLES = {"article_columns": {}, "article_decimal_comma": False}                           # a file without the two settings
SAVED_ARTICLES = {"article_columns": {"item_code": "Artikel", "price": "Inkoopprijs"}, "article_decimal_comma": True}
ARTICLES_FORM = {"item_code": "Artikel", "price": "Inkoopprijs", "supplier": NO_COLUMN, "numbers": "comma"}
ARTICLE_TITLES = ["Artikel", "Omschrijving", "Inkoopprijs"]
ARTICLES_MINE = {"articles_opened", "articles_sample_shown", "articles_header_shown", "articles_tested", "articles_saved", "articles_relabel"}


def articles_sample(tmp_path: Path, name: str = "artikelen.csv", titles: list[str] | None = None, rows: list[list] | None = None) -> Path:
    """A made-up export of articles in a folder of its own, as the page library hands a sample over: a title above the row of column
    titles, then three articles of which one has no price that can be read."""
    rows = [["KM-1001", "Slang", "12,50"], ["KM-1002", "Klem", "8,00"], ["KM-1003", "Ring", "op aanvraag"]] if rows is None else rows
    return write_sheet(tmp_path / "gradio" / "articles" / name, [["Artikelen van een leverancier (verzonnen voorbeeld)"], [],
                                                                  titles or ARTICLE_TITLES, *rows])


def articles_args(sample, form: dict | None = None, filled: dict | None = NO_ARTICLES, language: str = "nl") -> list:
    """The inputs of "Testen" and "Opslaan" of part 3: the sample as the page library hands it over (a path), the column chosen in each
    dropdown, the number convention, what the part was filled with (the two settings as the file held them), then the page's language."""
    form = ARTICLES_FORM if form is None else form
    return [None if sample is None else str(sample), *[form[field] for field in ARTICLE_FORM], form["numbers"], filled, language]


def test_part_3_saves_its_columns_and_stores_no_prices(tmp_path, madeup_out):
    """Amendment 3: part 3 sets the columns of the export of articles and tests them on a sample, as part 2 does for the export of order
    lines. "Testen" writes nothing; "Opslaan" writes the two settings and nothing else, and stores no price; the tab Prijslijst then
    takes the export itself."""
    path, page, made = tab(tmp_path, madeup_out, **(BUYER | NO_ARTICLES))
    nl, en = STRINGS["nl"], STRINGS["en"]
    sample = articles_sample(tmp_path)
    none = [NO_COLUMN] * 3
    shown = named(ARTICLES_SAMPLE_SHOWN, handler(page, "articles_sample_shown")(str(sample), *none, "nl"))
    assert shown["head"] == {"headers": ["Rij", "A", "B", "C"], "data": table_head(sample)} and shown["sample_note"] == ""
    assert shown["row"] == 3 and shown["offered"] == ARTICLE_TITLES                         # the row with the column titles, found
    assert [shown[name] for name in ARTICLE_CHOSEN] == [{"__type__": "update", "choices": offered(ARTICLE_TITLES), "value": NO_COLUMN}] * 3
    os.utime(path, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    before = path.read_bytes()
    tested = named(ARTICLES_TESTED, handler(page, "articles_tested")(*articles_args(sample)))
    assert tested["reading"] == "2 artikelen gelezen; 1 rij overgeslagen (prijs niet te lezen: 1)." and tested["note"] == ""
    assert tested["rows"]["value"] == {"headers": ["Rij", "Artikelcode", "Inkoopprijs"],
                                       "data": [["4", "KM-1001", "12.5 (12,50)"], ["5", "KM-1002", "8 (8,00)"]]}
    english = named(ARTICLES_TESTED, handler(page, "articles_tested")(*articles_args(sample, language="en")))
    assert english["reading"] == "2 articles read; 1 row passed over (price cannot be read: 1)."
    assert english["rows"]["value"]["headers"] == ["Row", "Item code", "Purchase price"]
    assert path.read_bytes() == before and path.stat().st_mtime_ns == 1_700_000_000_000_000_000        # "Testen" writes nothing
    text, held_before = path.read_text(encoding="utf-8"), held(path)
    saved = named(ARTICLES_SAVED, handler(page, "articles_saved")(*articles_args(sample)))
    assert saved["note"] == "Opgeslagen." and saved["articles_filled"] == SAVED_ARTICLES and saved["reading"] == tested["reading"]
    after = held(path)
    assert {key: after[key] for key in SAVED_ARTICLES} == SAVED_ARTICLES and list(after) == list(held_before)
    assert path.read_text(encoding="utf-8") == text.replace(
        '"article_columns": {}', '"article_columns": {\n        "item_code": "Artikel",\n        "price": "Inkoopprijs"\n    }').replace(
        '"article_decimal_comma": false', '"article_decimal_comma": true')                 # every other key keeps its place and its bytes
    # no price is stored, nothing is filed and no copy of the sample is made
    assert not (tmp_path / "cases").exists() and not (tmp_path / "po_store").exists() and not (tmp_path / "inbox").exists()
    assert sorted(p.name for p in sample.parent.iterdir()) == ["artikelen.csv"]
    assert "Opslaan en opnemen" not in nl.values() and "Save and file" not in en.values()
    # the same save again, from the part as the first save left it, writes nothing
    os.utime(path, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    again = named(ARTICLES_SAVED, handler(page, "articles_saved")(*articles_args(sample, filled=saved["articles_filled"])))
    assert again["note"] == "Opgeslagen." and path.stat().st_mtime_ns == 1_700_000_000_000_000_000
    # the part opens with the saved columns, and the tab Prijslijst now offers its content
    opened_now = named(ARTICLES_OPENED, handler(page, "articles_opened")(None, None, "nl"))
    assert [opened_now[name]["value"] for name in ARTICLE_CHOSEN] == ["Artikel", "Inkoopprijs", NO_COLUMN]
    assert (opened_now["numbers"], opened_now["offered"], opened_now["articles_filled"]) == ("comma", ["Artikel", "Inkoopprijs"], SAVED_ARTICLES)
    assert handler(page, "pricelist_opened")(None, "nl")[1] == {"__type__": "update", "visible": True}
    assert company_values(load_settings(path)) == ["article_columns is not empty"]
    # an export with a supplier column: the third dropdown takes it
    several = articles_sample(tmp_path, "alle.xlsx", ["Artikel", "Crediteur", "Inkoopprijs"], [["KM-1001", "S01", 12.5], ["KM-2001", "S02", 3.2]])
    form = ARTICLES_FORM | {"supplier": "Crediteur", "numbers": "point"}
    named_save = named(ARTICLES_SAVED, handler(page, "articles_saved")(*articles_args(several, form, saved["articles_filled"])))
    assert named_save["note"] == "Opgeslagen." and named_save["reading"] == "2 artikelen gelezen; 0 rijen overgeslagen."
    assert named_save["rows"]["value"] == {"headers": ["Rij", "Artikelcode", "Inkoopprijs", "Leverancier"],
                                           "data": [["4", "KM-1001", "12.5", "S01"], ["5", "KM-2001", "3.2", "S02"]]}
    assert held(path)["article_columns"] == {"item_code": "Artikel", "price": "Inkoopprijs", "supplier": "Crediteur"}
    assert held(path)["article_decimal_comma"] is False


def test_a_save_of_part_3_is_refused_with_each_problem_and_writes_nothing(tmp_path, madeup_out):
    """Any problem of the form or of the sample refuses "Opslaan", each named in the page's language, and nothing is written; a form that
    another browser tab overtook is refused as part 2's."""
    path, page, made = tab(tmp_path, madeup_out, **(BUYER | NO_ARTICLES))
    nl, en = STRINGS["nl"], STRINGS["en"]
    sample = articles_sample(tmp_path)
    before = path.read_bytes()

    def refused(*args) -> dict:
        result = named(ARTICLES_SAVED, handler(page, "articles_saved")(*args))
        assert path.read_bytes() == before and result["articles_filled"] == args[-2]
        return result

    assert refused(*articles_args(None))["note"] == "Niet opgeslagen: Kies eerst een voorbeeld."
    nothing = refused(*articles_args(sample, {"item_code": NO_COLUMN, "price": None, "supplier": NO_COLUMN, "numbers": "comma"}))
    assert nothing["note"] == "Niet opgeslagen: Kies de kolom met de artikelcode. Kies de kolom met de inkoopprijs."
    assert (nothing["reading"], nothing["rows"]["value"]["data"]) == ("", [])
    twice = refused(*articles_args(sample, ARTICLES_FORM | {"supplier": "Artikel"}, language="en"))
    assert twice["note"] == "Not saved: " + en["exact_export_problem:more_than_once"].format(column="\"Artikel\"")
    wrong = refused(*articles_args(sample, ARTICLES_FORM | {"numbers": "point"}))
    assert wrong["note"] == "Niet opgeslagen: " + nl["exact_problem:convention_comma"].format(column="\"Inkoopprijs\"")
    assert wrong["reading"].startswith("2 artikelen gelezen; 1 rij overgeslagen (prijs niet te lezen: 1).")
    lacking = refused(*articles_args(sample, ARTICLES_FORM | {"price": "Nettoprijs"}))
    assert lacking["note"] == "Niet opgeslagen: " + nl["exact_export_refused:no_column"].format(column="\"Nettoprijs\"")
    old = sample.with_name("artikelen.xls")
    old.write_bytes(sample.read_bytes())
    assert refused(*articles_args(old))["note"] == "Niet opgeslagen: " + nl["exact_export_refused:file_type"]
    empty = articles_sample(tmp_path, "leeg.csv", rows=[[None, "Totaal", "20,50"]])
    assert refused(*articles_args(empty))["note"] == "Niet opgeslagen: " + nl["exact_articles_problem:none"]
    gone = refused(*articles_args(tmp_path / "gone.csv"))
    assert gone["note"] == "Niet opgeslagen: " + nl["exact_export_unopenable"]
    # the same problems under "Testen", in the note or where the reading stands, and still nothing written
    tested = named(ARTICLES_TESTED, handler(page, "articles_tested")(*articles_args(None, ARTICLES_FORM | {"price": NO_COLUMN})))
    assert tested == {"reading": "", "rows": tested["rows"], "note": "Kies de kolom met de inkoopprijs. Kies eerst een voorbeeld."}
    assert named(ARTICLES_TESTED, handler(page, "articles_tested")(*articles_args(old)))["reading"] == nl["exact_export_refused:file_type"]
    assert named(ARTICLES_TESTED, handler(page, "articles_tested")(*articles_args(tmp_path / "gone.csv")))["note"] == nl["exact_export_unopenable"]
    # a form filled before another browser tab saved: refused inside the lock, with the note of part 2
    by_hand(path, article_columns={"item_code": "Code", "price": "Prijs"})
    before = path.read_bytes()
    overtaken = refused(*articles_args(sample))
    assert overtaken["note"] == nl["exact_export_changed"]
    assert refused(*articles_args(sample, filled=None))["note"] == nl["exact_export_changed"]
    assert path.read_bytes() == before


def test_part_3_is_wired_as_the_page_shows_it_and_switches_its_language(tmp_path, madeup_out):
    """The built page: part 3 below part 2 and above the try-out in the block's section, its controls in their order, each
    handler's trigger, inputs and outputs, its buttons 'Testen' and 'Artikelkolommen opslaan', and the part in English after a switch
    of the language. On a share link and without a settings file the part is not on the page (rule 11)."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    exact = section(page, "exact")

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]
    [fill] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "articles_opened"]
    states = {id(fill.outputs[-2]): "offered", id(fill.outputs[-1]): "articles filled"}
    assert all(isinstance(state, gr.State) for state in fill.outputs[-2:])

    def name(component) -> str:
        if id(component) in states:
            return states[id(component)]
        if isinstance(component, gr.Button):
            return f"button {component.value}"
        if component.elem_id:
            return component.elem_id
        return getattr(component, "label", None) or str(getattr(component, "value", ""))

    def bound(fn_name: str) -> tuple:
        [f] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == fn_name]
        return (sorted((name(page.blocks[block]) if block != page._id else "page", event) for block, event in f.targets),
                [name(component) for component in f.inputs], [name(component) for component in f.outputs])

    order = [block for block in inside(exact) if isinstance(block, (gr.Markdown, gr.Textbox, gr.Radio, gr.Button, gr.Dataframe, gr.Dropdown,
                                                                     gr.Checkbox, gr.File, gr.Number))]
    titles = [block.value for block in order if isinstance(block, gr.Markdown) and str(block.value).startswith("### ")]
    assert titles[-3:] == [f"### {nl['exact_part_export']}", f"### {nl['exact_part_articles']}", f"### {nl['tryout_title']}"]
    names = [name(block) for block in order]
    part = names[names.index(f"### {nl['exact_part_articles']}"):names.index(f"### {nl['tryout_title']}")]
    fields = [f"articles-field-{field}" for field in ARTICLE_FORM]
    test, save = f"button {nl['exact_test']}", f"button {nl['exact_articles_save']}"
    # the settings redesign (Task 6): the steps of part 2 (the sample, its line and the row of the titles; the dropdowns; the first rows
    # of the sample below them; the reading) and the save bar at the foot; then the way back of the try-out's view
    assert part == [f"### {nl['exact_part_articles']}", nl["exact_articles_intro"], "articles-sample", "articles-sample-note", "articles-row",
                    *fields, "articles-numbers", "articles-head", "articles-read", "articles-rows", test, save, "articles-note",
                    f"button {nl['exact_title']}"]
    page_language = nl["language"]
    assert bound("articles_opened") == ([(nl["settings_tab"], "select"), ("page", "load")], ["articles-sample", "articles-row", page_language],
                                        [*fields, "articles-numbers", "offered", "articles filled"])
    assert bound("articles_sample_shown") == ([("articles-sample", "change")], ["articles-sample", *fields, page_language],
                                              ["articles-head", "articles-sample-note", "articles-row", *fields, "offered", "articles-read",
                                               "articles-rows", "articles-note"])
    assert bound("articles_header_shown") == ([("articles-row", "input")], ["articles-sample", "articles-row", *fields, page_language],
                                              [*fields, "offered", "articles-sample-note"])
    inputs = ["articles-sample", *fields, "articles-numbers", "articles filled", page_language]
    [tested] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "articles_tested"]
    [saved] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "articles_saved"]
    by_id = {block.elem_id: block for block in order if getattr(block, "elem_id", None)}
    assert tested.targets == [(by_id["articles-test"]._id, "click")] and saved.targets == [(by_id["articles-save"]._id, "click")]
    assert (by_id["articles-test"].value, by_id["articles-save"].value) == ("Testen", "Artikelkolommen opslaan")
    assert [name(component) for component in tested.inputs] == inputs == [name(component) for component in saved.inputs]
    assert [by_id[key] for key in ("articles-read", "articles-rows", "articles-note")] == tested.outputs
    assert saved.outputs == [by_id["articles-note"], fill.outputs[-1], by_id["articles-read"], by_id["articles-rows"]]
    assert bound("articles_relabel")[0] == [(page_language, "change")]
    assert by_id["articles-sample"].file_types is None and by_id["articles-sample"].label == "Voorbeeld: een export van artikelen uit Exact"
    assert [(by_id[field].label, by_id[field].choices, by_id[field].value) for field in fields] == [
        (label, [(nl["exact_export_no_column"], NO_COLUMN)], NO_COLUMN) for label in ("Artikelcode (verplicht)", "Inkoopprijs (verplicht)", "Leverancier")]
    assert by_id["articles-numbers"].choices == [(nl["exact_numbers:comma"], "comma"), (nl["exact_numbers:point"], "point")]
    assert by_id["articles-rows"].interactive is False and by_id["articles-head"].interactive is False
    # the part in English
    sample = articles_sample(tmp_path)
    shown = named(ARTICLES_RELABEL, handler(page, "articles_relabel")("en", str(sample), 3, "Artikel", "Inkoopprijs", NO_COLUMN, ARTICLE_TITLES, "comma"))
    assert shown["part"] == "### 3. Purchase prices of articles as an export from Exact (for the price list)"
    assert shown["intro"] == ("Choose a sample of the Exact article export and map the columns; without a supplier column, you choose the "
                              "supplier on the tab Price list.")
    assert (shown["sample"]["label"], shown["row"]["label"]) == ("Sample: an export of articles from Exact", en["exact_export_header_row"])
    assert shown["head"]["value"] == {"headers": ["Row", "A", "B", "C"], "data": table_head(sample)}
    assert [shown[name]["label"] for name in ARTICLE_CHOSEN] == ["Item code (required)", "Purchase price (required)", "Supplier"]
    assert [shown[name]["value"] for name in ARTICLE_CHOSEN] == ["Artikel", "Inkoopprijs", NO_COLUMN]
    assert [shown[name]["choices"] for name in ARTICLE_CHOSEN] == [offered(ARTICLE_TITLES, "en")] * 3
    assert (shown["numbers"]["value"], shown["test"]["value"], shown["save"]["value"]) == ("comma", "Test", "Save the article columns")
    assert (shown["note"], shown["reading"], shown["rows"]["value"]) == ("", "", {"headers": articles_headers(None, "en"), "data": []})
    assert (nl["exact_part_articles"], nl["exact_articles_intro"]) == (
        "3. Inkoopprijzen van artikelen als export uit Exact (voor de prijslijst)",
        "Kies een voorbeeld van de artikelexport uit Exact en wijs de kolommen aan; ontbreekt een leverancierskolom, dan kiest u die op het "
        "tabblad Prijslijst.")
    assert [article_label(field, "nl") for field in ARTICLE_FORM] == ["Artikelcode (verplicht)", "Inkoopprijs (verplicht)", "Leverancier"]
    # another row with the column titles offers its titles, and a sample of another type is named by its sentence
    first = named(ARTICLES_HEADER_SHOWN, handler(page, "articles_header_shown")(str(sample), 1, NO_COLUMN, NO_COLUMN, NO_COLUMN, "nl"))
    assert first["offered"] == ["Artikelen van een leverancier (verzonnen voorbeeld)"] and first["sample_note"] == ""
    old = sample.with_name("artikelen.xls")
    old.write_bytes(sample.read_bytes())
    refused = named(ARTICLES_SAMPLE_SHOWN, handler(page, "articles_sample_shown")(str(old), NO_COLUMN, NO_COLUMN, NO_COLUMN, "en"))
    assert (refused["sample_note"], refused["head"]["data"], refused["row"]) == (en["exact_export_refused:file_type"], [], None)
    assert [refused[name] for name in (*ARTICLE_CHOSEN, "offered")] == [SAME] * 4
    # rule 11: on a share link and without a settings file the part is not on the page
    for built in (tab(tmp_path / "share", madeup_out, share=True)[1], build_app(deps(tmp_path / "nofile", madeup_out))):
        assert not {getattr(f.fn, "__name__", "") for f in built.fns.values()} & ARTICLES_MINE
    assert ARTICLES_MINE <= {getattr(f.fn, "__name__", "") for f in page.fns.values()}


def test_the_sample_of_part_3_is_read_from_the_sheet_the_buyer_sees(tmp_path, madeup_out):
    """Ruling Z1 of the review round of the price list: the sample of part 3 is read as the export of the articles is read on the tab
    Prijslijst. A hidden sheet is never read; the one visible sheet that holds data is read, whatever its place; a workbook with more
    than one such sheet is refused by the names of those sheets, shown as text, under the sample and under "Testen", and nothing is
    saved. Since ruling Z17 of the second round the sample of part 2 is read by the same rule (the test below)."""
    from openpyxl import Workbook

    from aid.review.exact_settings import sample_head

    def book(name: str, sheets: list[tuple[str, list[list], str]]) -> Path:
        workbook = Workbook()
        workbook.remove(workbook.active)
        for title, rows, state in sheets:
            sheet = workbook.create_sheet(title)
            sheet.sheet_state = state
            for row in rows:
                sheet.append(row)
        made = tmp_path / "gradio" / "articles" / name
        made.parent.mkdir(parents=True, exist_ok=True)
        workbook.save(made)
        return made

    path, page, made = tab(tmp_path, madeup_out, **(BUYER | NO_ARTICLES))
    nl, en = STRINGS["nl"], STRINGS["en"]
    none = [NO_COLUMN] * 3
    seen = book("artikelen.xlsx", [("2025 (oud)", [["Code", "Naam", "Oude prijs"], ["KM-1001", "Slang", 9.99]], "hidden"),
                                   ("Artikelen", [ARTICLE_TITLES, ["KM-1001", "Slang", 12.5], ["KM-1002", "Klem", 8]], "visible")])
    shown = named(ARTICLES_SAMPLE_SHOWN, handler(page, "articles_sample_shown")(str(seen), *none, "nl"))
    assert (shown["sample_note"], shown["row"], shown["offered"]) == ("", 1, ARTICLE_TITLES)
    assert shown["head"]["data"] == [["1", *ARTICLE_TITLES], ["2", "KM-1001", "Slang", "12.5"], ["3", "KM-1002", "Klem", "8"]]
    tested = named(ARTICLES_TESTED, handler(page, "articles_tested")(*articles_args(seen)))
    assert tested["reading"] == "2 artikelen gelezen; 0 rijen overgeslagen." and tested["rows"]["value"]["data"][0] == ["2", "KM-1001", "12.5"]
    assert sample_head(seen)[2] == ARTICLE_TITLES               # one rule for every sample (ruling Z17 of the second round)
    two = book("twee.xlsx", [("Slangen", [ARTICLE_TITLES, ["KM-1001", "Slang", 12.5]], "visible"),
                             ("_Klemmen_", [ARTICLE_TITLES, ["KM-1002", "Klem", 8]], "visible")])
    before = path.read_bytes()
    for language, strings in (("nl", nl), ("en", en)):
        sentence = strings["exact_export_refused:several_sheets"].format(names="Slangen, \\_Klemmen\\_")
        refused = named(ARTICLES_SAMPLE_SHOWN, handler(page, "articles_sample_shown")(str(two), *none, language))
        assert (refused["sample_note"], refused["head"]["data"], refused["row"]) == (sentence, [], None)
        tested = named(ARTICLES_TESTED, handler(page, "articles_tested")(*articles_args(two, language=language)))
        assert tested["reading"] == sentence and tested["rows"]["value"]["data"] == []
    saved = named(ARTICLES_SAVED, handler(page, "articles_saved")(*articles_args(two)))
    assert saved["note"] == "Niet opgeslagen: " + nl["exact_export_refused:several_sheets"].format(names="Slangen, \\_Klemmen\\_") and path.read_bytes() == before
    assert nl["exact_export_refused:several_sheets"].format(names="A, B") == (
        "Dit Excel-bestand heeft meer dan één werkblad met gegevens (A, B). De assistent leest één werkblad: sla het werkblad dat u bedoelt "
        "op als een eigen bestand en geef dat.")


def test_the_sample_of_part_2_is_read_from_the_sheet_the_buyer_sees(tmp_path, madeup_out):
    """Ruling Z17 of the second review round of the price list: part 2's sample, an export of order lines, is read from the one
    visible sheet that holds data, as every Excel file the aid reads. A hidden first sheet was shown and read as the order. A
    workbook with more than one visible sheet with data is refused by the names of those sheets, shown as text, under the sample,
    under "Testen" and at "Opslaan", which writes nothing."""
    from aid.tests.test_po_export import ROWS, TITLES, sheets
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    form = {field: NO_COLUMN for field in EXPORT_FORM} | {"po_number": "Inkooporder", "line_id": "Regel", "item_code": "Artikel",
                                                         "quantity": "Aantal", "numbers": "point", "fill_down": False}
    seen = sheets(tmp_path / "gradio" / "orders" / "export.xlsx", [("vorige week", [TITLES, ROWS[2]], "hidden"),
                                                                    ("Orderregels", [TITLES, ROWS[0], ROWS[1]], "visible")])
    shown = named(EXPORT_SAMPLE_SHOWN, handler(page, "export_sample_shown")(str(seen), *NONE_CHOSEN, "nl"))
    assert (shown["sample_note"], shown["row"], shown["offered"]) == ("", 1, TITLES)
    assert [row[3] for row in shown["head"]["data"]] == ["Artikel", "KM-3101", "KM-3102"]          # the sheet that is seen
    tested = named(EXPORT_TESTED, handler(page, "export_tested")(*export_args(seen, form)))
    assert tested["note"] == "" and "250302" not in json.dumps(tested["lines"], ensure_ascii=False)   # PO 250302 stands on the hidden sheet
    two = sheets(tmp_path / "gradio" / "orders2" / "export.xlsx", [("Open", [TITLES, ROWS[0]], "visible"), ("_Geleverd_", [TITLES, ROWS[2]], "visible")])
    before = path.read_bytes()
    for language, strings in (("nl", nl), ("en", en)):
        sentence = strings["exact_export_refused:several_sheets"].format(names="Open, \\_Geleverd\\_")
        refused = named(EXPORT_SAMPLE_SHOWN, handler(page, "export_sample_shown")(str(two), *NONE_CHOSEN, language))
        assert (refused["sample_note"], refused["head"]["data"], refused["row"]) == (sentence, [], None)
        tested = named(EXPORT_TESTED, handler(page, "export_tested")(*export_args(two, form, language=language)))
        assert tested["reading"] == sentence
    saved = named(EXPORT_SAVED, handler(page, "export_saved")(*export_args(two, form)))
    assert saved["note"] == "Niet opgeslagen: " + nl["exact_export_refused:several_sheets"].format(names="Open, \\_Geleverd\\_") and path.read_bytes() == before



# --- the own addresses of the test mode, and the switch that lifts their guard ---

def test_the_own_addresses_are_on_the_tab_in_the_test_mode_only(tmp_path, madeup_out):
    """"Uw eigen adressen in de proefstand" stands in the group "Dagoverzicht en taal" under "Uw e-mailadres", in a part of its own
    that shows while the test mode is on: the fill gives its visibility from the file, and so does choosing the section "Uw regels",
    since the switch of the test mode stands in another section."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, test_mode=True, **BUYER)
    nl = STRINGS["nl"]
    [part] = [block for block in page.blocks.values() if isinstance(block, gr.Column) and block.elem_id == "settings-own-addresses"]

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]
    [field] = [block for block in inside(part) if isinstance(block, gr.Textbox)]
    assert (field.label, field.info, part.visible) == (nl["settings_field:own_addresses"], nl["settings_short:own_addresses"], False)
    assert handler(page, "buyer_opened")("nl")[-1] == {"__type__": "update", "visible": True}
    by_hand(path, test_mode=False)
    assert handler(page, "own_part_shown")("nl") == {"__type__": "update", "visible": False}
    assert handler(page, "buyer_opened")("nl")[-1] == {"__type__": "update", "visible": False}
    by_hand(path, test_mode=True)
    assert handler(page, "own_part_shown")("en") == {"__type__": "update", "visible": True}
    [shown] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "own_part_shown"]
    assert shown.targets == [(section(page, "regels")._id, "select")] and shown.outputs == [part]
    assert [getattr(block, "label", None) for block in shown.inputs] == [nl["language"]]


def test_a_save_writes_the_own_addresses_and_names_a_wrong_one_by_its_label(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, test_mode=True, **BUYER)
    before = held(path)
    result = changed(page, own_addresses="owner@example.org, BUYER@example.com")
    assert result["note"] == STRINGS["nl"]["settings_buyer_saved"]
    after = held(path)
    assert after["own_addresses"] == ["owner@example.org", "BUYER@example.com"] and list(after) == [*before, "own_addresses"]
    assert {key: after[key] for key in before} == before and result["own_addresses"] == "owner@example.org, BUYER@example.com"
    saved = path.read_bytes()
    refused = changed(page, own_addresses="Owner <owner@example.org>")
    assert refused["note"] == "Niet opgeslagen: Uw eigen adressen in de proefstand: e-mailadressen met een komma ertussen."
    assert path.read_bytes() == saved and "Owner" not in refused["note"]
    # the step of the hand-over (sections 3.16 and 3.17 of the manual): the field emptied and saved writes no address at all
    emptied = changed(page, own_addresses="")
    assert emptied["note"] == STRINGS["nl"]["settings_buyer_saved"] and emptied["own_addresses"] == "" and held(path)["own_addresses"] == []
    assert path.read_bytes().split(b'"own_addresses"')[0] == saved.split(b'"own_addresses"')[0]      # every other key keeps its bytes


def test_outside_the_test_mode_a_save_neither_reads_nor_writes_the_hidden_own_addresses(tmp_path, madeup_out):
    """The form was filled while the test mode was on, and the switch was then cleared (in the section "Koppeling met Exact", here in
    the file), which hides the part of the own addresses; what was typed into its field stays there. A save of another field writes
    that field alone: a valid text in the hidden field is not written, and a wrong one refuses nothing. With nothing else changed the
    save writes nothing and says so. After each save the field shows the own addresses of the file again."""
    path, page, made = tab(tmp_path, madeup_out, test_mode=True, **BUYER)
    nl = STRINGS["nl"]
    for typed, name, note in (("owner@example.org", "A. Buyer", nl["settings_buyer_saved"]),
                              ("Owner <owner@example.org>", "B. Buyer", nl["settings_buyer_saved"]),
                              ("owner@example.org", None, nl["settings_buyer_unchanged"])):
        by_hand(path, test_mode=True)
        shown = opened(page)
        assert shown["own_part"] == {"__type__": "update", "visible": True}
        by_hand(path, test_mode=False)
        assert handler(page, "own_part_shown")("nl") == {"__type__": "update", "visible": False}
        before, typed_in = held(path), {"own_addresses": typed} | ({"buyer_name": name} if name else {})
        result = save(page, [typed_in.get(field, shown[field]) for field in BUYER_FIELDS], shown["filled"])
        after = held(path)
        assert result["note"] == note and "own_addresses" not in after, typed
        assert after == before | ({"buyer_name": name} if name else {}) and after["test_mode"] is False
        assert result["own_addresses"] == "" and result["filled"]["own_addresses"] == ""


def test_the_switch_says_that_switching_the_test_mode_off_lifts_the_guard(tmp_path, madeup_out):
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    [switch] = [block for block in page.blocks.values() if isinstance(block, gr.Checkbox) and block.label == nl["tryout_switch"]]
    assert switch.info == nl["tryout_switch_help"] == ("In de proefstand verstuurt de assistent alleen berichten aan uw eigen adressen "
                                                       "(Instellingen, Uw regels). Zet u de proefstand uit, dan vervalt dat: elk bericht "
                                                       "gaat dan naar het adres dat de instellingen geven.")
    relabelled = named(TRYOUT_RELABELLED, handler(page, "tryout_relabel")("en", None))
    assert relabelled["switch"]["info"] == en["tryout_switch_help"] == (
        "In the test mode the assistant sends messages to your own addresses only (Settings, Your rules). Switching the test mode off "
        "ends that: every message then goes to the address the settings give.")


def test_the_manual_names_the_guard_as_the_page_does():
    nl, manual = STRINGS["nl"], manual_sections()
    assert f"\"{nl['not_sent:test_mode']}\"" in manual["2.2"] and f"\"{nl['row_asks_unrouted:test_mode']}\"" in manual["2.2"]
    for number in ("2.8", "3.14"):
        assert f"\"{nl['settings_field:own_addresses']}\"" in manual[number], number
    assert f"\"{nl['tryout_switch_help']}\"" in manual["3.17"] and "`own_addresses`" in manual["3.2"]
    assert "cases/digests/<YYYY-MM-DD>.txt" in manual["3.8"]
    for number in ("3.16", "3.17"):
        assert "lifts the guard" in manual[number], number


# --- the folder for purchase orders of step 3 of "Postvak en AI" ---

SENT_ITEMS = "AAMkADInbox="                           # the folder of FOLDERS that these tests choose as the folder for orders
LISTED = {"mailbox": "", "folders": {"AAMkADInbox=": "Postvak IN", FOLDER: "Orderbevestigingen"}}      # the folders as a sign-in lists them
NL_HELP = "Kies Verzonden items als Exact de inkooporders via uw Outlook verstuurt: de assistent neemt uit deze map alleen inkooporders."
EN_HELP = ("Choose Sent Items when Exact sends the purchase orders through your Outlook: the assistant takes only purchase orders from "
           "this folder.")
NL_SAME = "Niet opgeslagen: bij Map voor inkooporders staat dezelfde map als bij Map. Kies een andere map, of Geen map voor inkooporders."
NL_ALONE = ("Niet opgeslagen: Map voor inkooporders is een tweede map van het postvak. Kies eerst bij Map de map die de assistent leest, "
            "of kies Geen map voor inkooporders.")


def connection_blocks(page) -> list:
    """The blocks of the part "Postvak en AI", top to bottom."""
    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]
    return inside(section(page, "koppelingen"))


def order_choices(language: str, *folders: tuple[str, str]) -> list[tuple[str, str]]:
    """The choices of the folder for orders: the empty choice in the language, then the folders as (name, id)."""
    return [(STRINGS[language]["settings_order_folder_none"], ""), *folders]


def test_step_3_offers_the_folder_for_orders_from_the_same_folder_list_with_its_sentence(tmp_path, madeup_out):
    """Step 3 holds "Map voor inkooporders" between the row of "Map" and "Verbinding testen", with the sentence that says when to choose
    Sent Items, in both languages. Its first choice is "Geen map voor inkooporders"; its other choices are the folders that "Map" is
    chosen from, listed by a sign-in or "Mappen ophalen". The tab opens with the saved folder chosen, and the folders listed then hold
    it, so that a save without "Mappen ophalen" keeps its name."""
    gr = import_gradio()
    nl, en = STRINGS["nl"], STRINGS["en"]
    assert (nl["settings_order_folder"], nl["settings_order_folder_help"], nl["settings_order_folder_none"]) == (
        "Map voor inkooporders", NL_HELP, "Geen map voor inkooporders")
    assert (en["settings_order_folder"], en["settings_order_folder_help"], en["settings_order_folder_none"]) == (
        "Folder for purchase orders", EN_HELP, "No folder for purchase orders")
    session = FakeSession({("GET", f"{GRAPH}/me/mailFolders?$top=100"): FOLDERS})
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), session=session, **SIX, order_folder=SENT_ITEMS,
                           order_folder_name="Postvak IN")
    shown = [block.label if isinstance(block, gr.Dropdown) else block.value for block in connection_blocks(page)
             if isinstance(block, (gr.Dropdown, gr.Button))]
    at = shown.index(nl["settings_order_folder"])
    assert shown[at - 2:at + 2] == [nl["settings_folder"], nl["settings_folders"], nl["settings_order_folder"], nl["settings_test"]]
    [field] = [block for block in connection_blocks(page) if isinstance(block, gr.Dropdown) and block.label == nl["settings_order_folder"]]
    assert (field.info, field.choices, field.value) == (NL_HELP, order_choices("nl"), "")
    opened = handler(page, "settings_opened")("nl")
    assert (opened[-1]["choices"], opened[-1]["value"]) == (order_choices("nl", ("Postvak IN", SENT_ITEMS)), SENT_ITEMS)
    assert opened[3]["choices"] == [("Orderbevestigingen", FOLDER)] and opened[7] == {"mailbox": "", "folders": {FOLDER: "Orderbevestigingen",
                                                                                                                  SENT_ITEMS: "Postvak IN"}}
    waiting, signed = list(handler(page, "sign_in_browser")(TENANT_ID, CLIENT_ID, "", "nl"))
    assert waiting[-1] == {"__type__": "update"}
    assert (signed[-1]["choices"], signed[-1]["value"]) == (order_choices("nl", ("Postvak IN", SENT_ITEMS), ("Orderbevestigingen", FOLDER)), SENT_ITEMS)
    relabelled = handler(page, "settings_relabel")("en", TENANT_ID, CLIENT_ID, "", "auto", LISTED, SENT_ITEMS)
    assert relabelled[-1] == "" and (relabelled[-2]["label"], relabelled[-2]["info"], relabelled[-2]["value"]) == (
        en["settings_order_folder"], EN_HELP, SENT_ITEMS)
    assert relabelled[-2]["choices"] == order_choices("en", ("Postvak IN", SENT_ITEMS), ("Orderbevestigingen", FOLDER))


def test_postvak_opslaan_writes_the_folder_for_orders_and_refuses_the_same_folder_by_its_field(tmp_path, madeup_out):
    """"Postvak opslaan" writes the folder for orders with its display name from the folders listed. The same folder as "Map", a folder
    for orders without "Map", and a folder listed for another mailbox are refused before anything is written, each with a sentence that
    names the fields and the way out."""
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]))
    save, nl, en = handler(page, "save_settings"), STRINGS["nl"], STRINGS["en"]
    assert (nl["settings_order_same"], nl["settings_order_alone"]) == (NL_SAME, NL_ALONE)
    assert save(TENANT_ID, CLIENT_ID, "", FOLDER, "auto", LISTED, "nl", SENT_ITEMS)[0] == nl["settings_buyer_saved"]
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert (saved["mail_folder"], saved["order_folder"], saved["order_folder_name"]) == (FOLDER, SENT_ITEMS, "Postvak IN")
    before = path.read_bytes()
    assert save(TENANT_ID, CLIENT_ID, "", FOLDER, "auto", LISTED, "nl", FOLDER)[0] == NL_SAME and path.read_bytes() == before
    assert save(TENANT_ID, CLIENT_ID, "", None, "auto", LISTED, "nl", SENT_ITEMS)[0] == NL_ALONE and path.read_bytes() == before
    alone = save(TENANT_ID, CLIENT_ID, "", None, "auto", LISTED, "en", SENT_ITEMS)[0]
    assert alone == en["settings_order_alone"] and en["settings_order_folder_none"] in alone and path.read_bytes() == before
    assert save(TENANT_ID, CLIENT_ID, "orders@example.com", None, "auto", LISTED, "nl", SENT_ITEMS)[0] == nl["settings_folders_first"]
    assert path.read_bytes() == before


def test_a_save_without_a_folder_for_orders_writes_the_file_as_before(tmp_path, madeup_out):
    """A file without the two settings of the folder for orders keeps its bytes, but for the settings saved, exactly as before: a
    save with no folder for orders chosen adds no key. A file that holds a folder for orders gets it emptied (null) by "Geen map voor
    inkooporders"."""
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]))
    reference = tmp_path / "reference"
    reference.mkdir()
    shutil.copy(path, reference / "settings.json")
    update_settings_file(reference / "settings.json", SIX | {"mail_folder_name": "Orderbevestigingen"})
    assert handler(page, "save_settings")(TENANT_ID, CLIENT_ID, "", FOLDER, "auto", LISTED, "nl", "")[0] == STRINGS["nl"]["settings_buyer_saved"]
    assert path.read_bytes() == (reference / "settings.json").read_bytes() and "order_folder" not in path.read_text(encoding="utf-8")
    handler(page, "save_settings")(TENANT_ID, CLIENT_ID, "", FOLDER, "auto", LISTED, "nl", SENT_ITEMS)
    handler(page, "save_settings")(TENANT_ID, CLIENT_ID, "", FOLDER, "auto", LISTED, "nl", "")
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert (saved["order_folder"], saved["order_folder_name"]) == (None, None) and saved["mail_folder"] == FOLDER


def test_a_save_that_empties_the_folder_for_orders_or_names_another_forgets_its_connection_only(tmp_path, madeup_out):
    """Emptying the folder for orders removes its connection and the used marks and leaves the main folder's connection; naming another
    folder for orders, or another mailbox, removes its connection and keeps the used marks; another "Map" with the same folder for
    orders leaves the files of that folder alone."""
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), **SIX)
    root, save = tmp_path / "cases", handler(page, "save_settings")

    def connect(mailbox: str | None = None) -> None:
        root.mkdir(exist_ok=True)
        for name, folder in (("mailbox_state.json", FOLDER), ("mailbox_orders_state.json", SENT_ITEMS)):
            state = {"mailbox": mailbox, "folder": folder, "connected_at": "2026-11-12T08:00:00Z", "delta_link": f"{GRAPH}/made-up",
                     "last_sync": "2026-11-12T09:15:00Z", "saved": 1}
            (root / name).write_text(json.dumps(state), encoding="utf-8")
        for name in ("mailbox_known.json", "mailbox_orders_known.json"):
            (root / name).write_text("[]", encoding="utf-8")
        (root / "mailbox_used.json").write_text(json.dumps({"0123456789ab": "orders"}), encoding="utf-8")

    def stored() -> list[str]:
        return sorted(p.name for p in root.iterdir() if p.name.startswith("mailbox_"))
    every = ["mailbox_known.json", "mailbox_orders_known.json", "mailbox_orders_state.json", "mailbox_state.json", "mailbox_used.json"]
    connect()
    save(TENANT_ID, CLIENT_ID, "", FOLDER, "auto", LISTED, "nl", SENT_ITEMS)
    assert stored() == every                                                            # the same folders: both connections stay
    save(TENANT_ID, CLIENT_ID, "", FOLDER, "auto", LISTED, "nl", "")                    # emptied
    assert stored() == ["mailbox_known.json", "mailbox_state.json"]
    connect()
    save(TENANT_ID, CLIENT_ID, "", FOLDER, "auto", LISTED | {"folders": LISTED["folders"] | {"AAMkADOther=": "Archief"}}, "nl", "AAMkADOther=")
    assert stored() == ["mailbox_known.json", "mailbox_state.json", "mailbox_used.json"]      # another folder for orders
    connect()
    other = {"mailbox": "orders@example.com", "folders": LISTED["folders"]}
    save(TENANT_ID, CLIENT_ID, "orders@example.com", FOLDER, "auto", other, "nl", SENT_ITEMS)
    assert stored() == ["mailbox_used.json"]                                            # another mailbox: both connections go
    connect("orders@example.com")
    save(TENANT_ID, CLIENT_ID, "orders@example.com", "AAMkADOther=", "auto", other | {"folders": other["folders"] | {"AAMkADOther=": "Archief"}},
         "nl", SENT_ITEMS)
    assert stored() == ["mailbox_orders_known.json", "mailbox_orders_state.json", "mailbox_used.json"]     # another "Map" only


def test_the_state_lines_name_the_folder_for_orders_by_counts_and_times_only(tmp_path, madeup_out):
    """Under "Stand van het postvak" and in "Stand van de assistent" the folder for orders has a sentence of its own after the main
    folder's: not connected yet, connected and not read yet, or connected since, last read and the purchase orders fetched. Without a
    folder for orders the text is that of before. The state file's delta link never shows."""
    nl = STRINGS["nl"]
    path, page, made = tab(tmp_path, madeup_out, **SIX, order_folder=SENT_ITEMS, order_folder_name="Postvak IN")
    root = tmp_path / "cases"
    root.mkdir(exist_ok=True)
    main = {"mailbox": None, "folder": FOLDER, "connected_at": "2026-11-12T08:00:00Z", "delta_link": "made-up-main", "last_sync": "2026-11-12T09:15:00Z",
            "saved": 3}
    (root / "mailbox_state.json").write_text(json.dumps(main), encoding="utf-8")
    first = nl["settings_trigger_on"].format(since=local("2026-11-12T08:00:00+00:00"), last=local("2026-11-12T09:15:00+00:00"), saved=3)
    assert handler(page, "settings_opened")("nl")[6] == f"{first} {nl['settings_order_pending']}"
    orders = main | {"folder": SENT_ITEMS, "delta_link": None, "last_sync": None, "saved": 0, "connected_at": "2026-11-12T08:30:00Z"}
    (root / "mailbox_orders_state.json").write_text(json.dumps(orders), encoding="utf-8")
    assert handler(page, "settings_opened")("nl")[6] == f"{first} " + nl["settings_order_unread"].format(since=local("2026-11-12T08:30:00+00:00"))
    orders |= {"delta_link": "made-up-orders", "last_sync": "2026-11-12T09:16:00Z", "saved": 2}
    (root / "mailbox_orders_state.json").write_text(json.dumps(orders), encoding="utf-8")
    sentence = nl["settings_order_on"].format(since=local("2026-11-12T08:30:00+00:00"), last=local("2026-11-12T09:16:00+00:00"), saved=2)
    trigger = handler(page, "settings_opened")("nl")[6]
    assert trigger == f"{first} {sentence}" and "made-up" not in trigger
    day = nl["settings_order_on"].format(since=local("2026-11-12T08:30:00+00:00", "%d-%m-%Y %H:%M"),
                                         last=local("2026-11-12T09:16:00+00:00", "%d-%m-%Y %H:%M"), saved=2)
    [assistant] = [f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "assistant_shown" and f.trigger_after is None]
    assert day in assistant("nl")[0] and "made-up" not in assistant("nl")[0]
    plain_path, plain, _ = tab(tmp_path / "plain", madeup_out, **SIX)
    (tmp_path / "plain" / "cases").mkdir(exist_ok=True)
    (tmp_path / "plain" / "cases" / "mailbox_state.json").write_text(json.dumps(main), encoding="utf-8")
    assert handler(plain, "settings_opened")("nl")[6] == first                         # without a folder for orders: as before


def test_verbinding_testen_covers_the_folder_for_orders_with_counts_and_times_only(tmp_path, madeup_out):
    """"Verbinding testen" gives a paragraph for each folder: the count and the time of the newest message, never a subject or a
    sender. A folder for orders that is gone has its own failure line beside the main folder's count; a lapsed sign-in gives its line
    alone."""
    newest = FakeResponse(json_data={"value": [{"receivedDateTime": "2026-11-12T08:59:00Z", "subject": "Geheim onderwerp",
                                                "from": {"emailAddress": {"address": "s01@example.com"}}}]})
    sent_newest = FakeResponse(json_data={"value": [{"receivedDateTime": "2026-11-12T09:30:00Z", "subject": "Geheim onderwerp"}]})
    order_by = "messages?$top=1&$orderby=receivedDateTime desc&$select=receivedDateTime"
    session = FakeSession({("GET", f"{GRAPH}/me/mailFolders/{FOLDER}"): FakeResponse(json_data={"id": FOLDER, "totalItemCount": 12}),
                           ("GET", f"{GRAPH}/me/mailFolders/{FOLDER}/{order_by}"): newest,
                           ("GET", f"{GRAPH}/me/mailFolders/{SENT_ITEMS}"): FakeResponse(json_data={"id": SENT_ITEMS, "totalItemCount": 7}),
                           ("GET", f"{GRAPH}/me/mailFolders/{SENT_ITEMS}/{order_by}"): sent_newest})
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), session=session)
    nl, en = STRINGS["nl"], STRINGS["en"]
    note = handler(page, "check_connection")(TENANT_ID, CLIENT_ID, "", FOLDER, "nl", SENT_ITEMS)
    assert note == (nl["settings_tested"].format(count=12, newest=local("2026-11-12T08:59:00+00:00")) + "\n\n"
                    + nl["settings_order_tested"].format(count=7, newest=local("2026-11-12T09:30:00+00:00")))
    assert "Geheim" not in note and "s01" not in note
    assert handler(page, "check_connection")(TENANT_ID, CLIENT_ID, "", FOLDER, "nl") == nl["settings_tested"].format(
        count=12, newest=local("2026-11-12T08:59:00+00:00"))                            # without a folder for orders: as before
    gone = FakeSession({("GET", f"{GRAPH}/me/mailFolders/{FOLDER}"): FakeResponse(json_data={"id": FOLDER, "totalItemCount": 0}),
                        ("GET", f"{GRAPH}/me/mailFolders/{FOLDER}/{order_by}"): FakeResponse(json_data={"value": []}),
                        ("GET", f"{GRAPH}/me/mailFolders/{SENT_ITEMS}"): FakeResponse(404, json_data={"error": {"code": "ErrorItemNotFound"}})})
    path, page, made = tab(tmp_path / "gone", madeup_out, app=FakeApp(accounts=[USERNAME]), session=gone)
    assert handler(page, "check_connection")(TENANT_ID, CLIENT_ID, "", FOLDER, "en", SENT_ITEMS) == (
        en["settings_tested_empty"] + "\n\n" + en["settings_order_failed"].format(code="HTTP 404"))
    path, page, made = tab(tmp_path / "lapsed", madeup_out, app=FakeApp(accounts=[USERNAME], silent=None), session=FakeSession())
    assert handler(page, "check_connection")(TENANT_ID, CLIENT_ID, "", FOLDER, "nl", SENT_ITEMS) == nl["settings_lapsed"].format(account=USERNAME)


def test_sign_out_and_the_folder_list_fill_the_folder_for_orders_too(tmp_path, madeup_out):
    """"Afmelden" leaves the folder for orders with its empty choice alone; "Mappen ophalen" and a sign-in give it the empty choice and
    the folders listed."""
    session = FakeSession({("GET", f"{GRAPH}/me/mailFolders?$top=100"): FOLDERS})
    path, page, made = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), session=session)
    signed_out = handler(page, "sign_out")(TENANT_ID, CLIENT_ID, "nl")
    assert (signed_out[-1]["choices"], signed_out[-1]["value"]) == (order_choices("nl"), "")
    path, page, made = tab(tmp_path / "again", madeup_out, app=FakeApp(accounts=[USERNAME]), session=session)
    loaded = handler(page, "load_folders")(TENANT_ID, CLIENT_ID, "", "en")
    folders = (("Postvak IN", SENT_ITEMS), ("Orderbevestigingen", FOLDER))
    assert (loaded[-1]["choices"], loaded[-1]["value"]) == (order_choices("en", *folders), "")
    signed = list(handler(page, "sign_in_browser")(TENANT_ID, CLIENT_ID, "", "nl"))[-1]
    assert (signed[-1]["choices"], signed[-1]["value"]) == (order_choices("nl", *folders), "")


def test_a_public_link_is_refused_while_the_settings_name_a_folder_for_orders():
    settings = SETTINGS.model_copy(update={"authorization_limit": None, "order_folder": SENT_ITEMS})
    assert company_values(settings) == ["order_folder is set"] and SENT_ITEMS not in refuse_share(settings)


def test_the_manual_and_the_readme_say_what_the_folder_for_orders_does():
    """Section 3.14 of the manual quotes the field of the folder for purchase orders, its sentence, its empty choice, the two refusals
    of a save and the three sentences of its state, word for word (the fixed parts around a time or a count); its test of the folder
    says that it works only while no layout is saved; it says what the aid keeps of that folder, a mark of 12 characters of each e-mail
    with an attachment while the folder is connected, that a forward keeps its "FW:", that one without it is a known limit, and that
    check A4 decides whether the folder is needed; section 3.17 says that the sender field holds your own address when Exact sends
    through your Outlook. Section 7 and section 2.7 quote the field and the mark of Bestanden, the README names the settings, and check
    A4 of the try list names the field. No sentence still counts six settings of the mailbox, and no text holds an em dash."""
    nl, manual = STRINGS["nl"], manual_sections()
    mailbox = manual["3.14"]
    for key in ("settings_order_folder", "settings_order_folder_help", "settings_order_folder_none", "settings_order_same",
                "settings_order_alone", "settings_order_pending"):
        assert nl[key] in mailbox, key
    for key in ("settings_order_unread", "settings_order_on"):
        assert all(part in mailbox for part in re.split(r"\{\w+\}", nl[key])), key
    test = mailbox[mailbox.index("A test of the folder for purchase orders"):]
    assert nl["exact_state_unset"].split(". ")[0] + "." in test and "only while no layout is saved" in test
    assert "a mark of 12 characters" in mailbox and "Keep that \"FW:\"" in mailbox
    # the four points settled for the build: check A4 decides whether the folder is needed, a forward without its "FW:" is a known
    # limit, the marks are kept while the folder is connected, and the sender field of part 1 holds your own address
    assert "check A4 of the try list decides" in mailbox and "while the folder is connected" in mailbox and "This is a known limit" in mailbox
    assert "that address is your own (check A4): fill it in" in manual["3.17"]
    assert f"\"{nl['settings_order_folder']}\"" in manual["7"] and nl["files_from_orders"] in manual["7"] and nl["files_from_orders"] in manual["2.7"]
    readme = Path("aid/README.md").read_text(encoding="utf-8")
    assert "`order_folder`" in readme and "`order_folder_name`" in readme
    plan = Path("docs/superpowers/plans/2026-10-26-checking-aid-implementation.md")
    if plan.exists():                                 # the try list stands beside aid/ in the repository, not in a copy of aid/ alone
        text = plan.read_text(encoding="utf-8")
        check = text[text.index("\nA4. "):text.index("\nA5. ")]
        assert f"\"{nl['settings_order_folder']}\"" in check and "Verzonden items" in check
    sixes = ("six settings of the work mailbox", "The six settings are written", "validates the six settings", "gives all six", "writes the six settings",
             "the six of the mailbox", "the six settings of the file", "Validate the six settings")
    for path in ("aid/MANUAL.md", "aid/README.md", "aid/review/page.py", "aid/settings.py"):
        text = Path(path).read_text(encoding="utf-8")
        assert not [phrase for phrase in sixes if phrase in text], path
        assert "\u2014" not in text, path


def test_page_help_texts_stay_concise_and_details_live_in_manual():
    """WP19 item 4: every non-warning help and intro text on the page stays within 200 characters in Dutch and English (one
    sentence, with an example where helpful), warnings/errors/statuses remain intact, and moved detail lives in aid/MANUAL.md."""
    help_keys = (
        "files_intro", "files_intro_export", "pricelist_intro", "settings_ai_needs",
        "settings_help:price_pct", "settings_help:lead_time_tolerance_days",
        "settings_help:buyer_name", "settings_help:own_addresses",
        "settings_suppliers_help", "exact_help:senders", "exact_articles_intro", "tryout_intro", "settings_ai_service_help",
    )
    for lang in ("nl", "en"):
        strings = STRINGS[lang]
        for key in help_keys:
            text = strings[key]
            assert len(text) <= 200, (lang, key, len(text), text)
            assert "\u2014" not in text and "\u2013" not in text, (lang, key)
            # one sentence: no ". " followed by a capitalized word (allowing "J. Jansen")
            stripped = text.replace("J. Jansen", "Jansen")
            assert not re.search(r"\.\s+[A-Z]", stripped), (lang, key, text)
    # Warnings and safety notices are preserved intact
    for warning in ("tryout_switch_help", "pricelist_older", "settings_file_write_route", "waiting_hint:po", "failed_notice", "not_sent:test_mode"):
        assert len(STRINGS["nl"][warning]) >= 180 and len(STRINGS["en"][warning]) >= 180, warning
    # Moved details live in aid/MANUAL.md
    manual = manual_sections()
    assert all(scope in manual["3.15"] for scope in COPILOT_SCOPES)
    assert "does not belong here" in manual["2.8"]
    assert "hoort hier niet" in manual["7"]
    assert "zonder e-mailadres" in manual["7"].lower()
    assert "of \"Purchasing\"" in manual["7"]
    assert "part after the at sign" in manual["3.17"]


def test_item5_suppliers_and_assistant_primary_empty_state_and_answer(tmp_path, madeup_out):
    """WP19 item 5: Leveranciers has one primary save button, a stop remove button, and an empty state in place of an empty
    table; Stand van de assistent has a primary refresh button that gives a visible answer with the refresh time."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]

    def inside(block) -> list:
        return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]

    sup_tab = section(page, "leveranciers")
    sup_blocks = inside(sup_tab)
    [save_btn] = [b for b in sup_blocks if isinstance(b, gr.Button) and b.value == nl["settings_supplier_save"]]
    # the settings redesign (Task 4): "Leverancier verwijderen" asks first; the stop button that removes, "Verwijderen", stands in the question
    [ask_btn] = [b for b in sup_blocks if isinstance(b, gr.Button) and b.value == nl["settings_supplier_remove"]]
    [rem_btn] = [b for b in sup_blocks if isinstance(b, gr.Button) and b.value == nl["suppliers_remove_yes"]]
    assert save_btn.variant == "primary" and rem_btn.variant == "stop" and ask_btn.variant == "secondary"
    assert ask_btn.elem_id == "supplier-remove-ask" and rem_btn.parent.elem_id == "supplier-remove-confirm"
    [sup_table] = [b for b in sup_blocks if isinstance(b, gr.Dataframe)]
    [sup_empty] = [b for b in sup_blocks if getattr(b, "elem_id", None) == "settings-suppliers-empty"]
    assert sup_table.visible is False and sup_empty.visible is True and sup_empty.value == nl["settings_suppliers_empty"]

    toggle = handler(page, "suppliers_table_shown")
    assert toggle({"headers": ["A"], "data": []}, "nl") == (
        {"__type__": "update", "visible": False},
        {"__type__": "update", "value": nl["settings_suppliers_empty"], "visible": True},
    )
    assert toggle({"headers": ["A"], "data": [["S01", "a@example.com", "10", "", ""]]}, "en") == (
        {"__type__": "update", "visible": True},
        {"__type__": "update", "value": en["settings_suppliers_empty"], "visible": False},
    )

    asst_tab = section(page, "assistent")
    asst_blocks = inside(asst_tab)
    [asst_refresh] = [b for b in asst_blocks if getattr(b, "elem_id", None) == "assistant-refresh"]
    [asst_note] = [b for b in asst_blocks if getattr(b, "elem_id", None) == "assistant-note"]
    assert asst_refresh.variant == "primary"
    refreshed = handler(page, "assistant_refreshed")
    assert refreshed("nl") == nl["assistant_refreshed"].format(time="09:00")
    assert refreshed("en") == en["assistant_refreshed"].format(time="09:00")
    [relabelled] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "sections_relabelled"]
    assert asst_note in relabelled.outputs
    assert dict(zip([id(b) for b in relabelled.outputs], relabelled.fn("en")))[id(asst_note)] == ""




# --- the gate of the settings tab of 27 November: the page and the records (P1 to P7, E1 to E5) ---

def test_the_waiting_line_names_the_save_that_tests_the_service_again_and_sends_the_buyer_to_the_researcher(tmp_path, madeup_out, key_log,
                                                                                                            monkeypatch):
    """The gate's P1 and P6. While documents wait for the service that reads, the line told the buyer to "choose the service
    again", which does nothing while that service is the chosen option, and to read runner.log, which the page marks as the
    researcher's. The line now names the block's own save, which tests the service again with the stored key while it reads and
    says what is wrong, and says to pass the matter on to the researcher if that does not help."""
    from aid.review import status as aid_status
    from aid.review.page import _problem_text
    for language in ("nl", "en"):
        words = STRINGS[language]
        for value in SERVICES:
            service = words[f"settings_reader:{value}"]
            for n in (1, 3):
                text = _problem_text(aid_status.Problem("service_wait", n=n), words, service)
                assert words[f"settings_ai_save:{value}"] in text and words["settings_connections"] in text
                assert "runner.log" not in text and "opnieuw kiezen" not in text and "kies de dienst opnieuw" not in text
                assert "choose the service again" not in text
                assert ("onderzoeker" if language == "nl" else "researcher") in text
    assert _problem_text(aid_status.Problem("service_wait", n=1), STRINGS["nl"], "Azure OpenAI (verzonnen documenten)") == (
        "1 document wacht op Azure OpenAI (verzonnen documenten): het lezen lukt nu niet. Controleer de sleutel en de velden bij Azure "
        "OpenAI (verzonnen documenten) onder Postvak en AI en druk daar op Azure OpenAI opslaan: de pagina test de dienst dan opnieuw en "
        "zegt wat er niet klopt. Lukt het daarna nog niet, geef dit dan door aan de onderzoeker.")
    assert _problem_text(aid_status.Problem("service_wait", n=2), STRINGS["en"], "Foundry (made-up documents)") == (
        "2 documents wait for Foundry (made-up documents): reading does not work now. Check the key and the fields of Foundry (made-up "
        "documents) under Mailbox and AI and press Save Foundry there: the page then tests the service again and says what is wrong. If "
        "it still does not work, pass this on to the researcher.")
    # the step the line names does what it says: while the service reads, its save with the box empty tests it with the stored key
    for value in SERVICES:
        made = answering(monkeypatch)
        shared_store(monkeypatch, value, OLD_KEY)
        path, page, accounts = tab(tmp_path / value, madeup_out, test_mode=True, reader=value, **SERVICE_FIELDS[value])
        saved = handler(page, f"save_{value}")(*typed(value), "", "nl")
        assert saved[2] == STRINGS["nl"]["settings_ai_saved_tested"]
        assert [client.given["api_key"] for client in made] == [OLD_KEY] and len(made[0].requests) == 1


def test_the_dutch_help_of_a_service_says_where_the_english_manual_tells_what_is_sent():
    """The gate's P3: the Dutch help under each block pointed to "3.15, The guard", an English heading of a manual that is in
    English only. It now says in Dutch that the manual is in English, and where in it to look."""
    nl, en = STRINGS["nl"]["settings_ai_service_help"], STRINGS["en"]["settings_ai_service_help"]
    assert "(wat er wordt verstuurd: Engelstalige handleiding, paragraaf 3.15, \"The guard\")" in nl
    assert ", 3.15, The guard)" not in nl
    assert "(what exactly goes out: the manual, section 3.15, under \"The guard\")" in en


def test_each_button_and_shared_field_of_the_two_blocks_has_a_name_of_its_own_for_a_screen_reader(tmp_path, madeup_out):
    """The gate's P5: the two buttons "Sleutel verwijderen", the two fields "Deployment" and the two key boxes had the same name for a
    screen reader. The page library sets no aria-label on a button, so the page's load script names each by its service, in the
    language of the page, with the visible text at the start of the name (WCAG 2.5.3), at the load and whenever the page renders
    anew or the language changes."""
    import json as json_module
    from aid.review import look
    gr = import_gradio()
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True)
    removes = [block for block in page.blocks.values() if isinstance(block, gr.Button) and block.value == STRINGS["nl"]["settings_ai_key_remove"]]
    assert sorted(block.elem_id for block in removes) == ["settings-azure_openai-remove", "settings-foundry-remove"]
    names = look.screen_reader_names()
    assert set(names) == {"nl", "en"}
    for language, named in names.items():
        words = STRINGS[language]
        assert len(set(named.values())) == len(named) == 6                      # six names, each its own
        for value, service in (("azure_openai", "Azure OpenAI"), ("foundry", "Foundry")):
            remove = named[f"#settings-{value}-remove"]
            assert remove.startswith(words["settings_ai_key_remove"]) and service in remove
            assert named[f"#settings-{value}-key input"].startswith(words["settings_ai_field:key"])
            assert named[f"#settings-{value}_deployment input, #settings-{value}_deployment textarea"].startswith(
                words[f"settings_ai_field:{value}_deployment"])
    assert names["nl"]["#settings-azure_openai-remove"] == "Sleutel verwijderen bij Azure OpenAI"
    assert names["en"]["#settings-foundry-remove"] == "Remove the key of Foundry"
    script = look.PAGE_JS
    assert json_module.dumps(names, ensure_ascii=False) in script and "__NAMES__" not in script
    assert "element.setAttribute('aria-label', name)" in script
    assert "new MutationObserver(() => { language(); answers(); copies(); keys(); named(); })" in script
    assert "document.addEventListener('change', () => { language(); named(); }, true);" in script


@pytest.mark.parametrize("value", SERVICES)
def test_the_reader_line_says_when_the_service_that_reads_has_no_key_and_what_to_do(tmp_path, madeup_out, key_log, monkeypatch, value):
    """The gate's P7: with the store emptied by hand, the line said that the service reads while the key line under it said that
    no key is stored. The line now adds, while the service that reads has no key, that the assistant cannot read with it without
    a key, and what to do: type the key and press the block's save, or choose the parser. With a key it is the line as before."""
    store = shared_store(monkeypatch)
    path, page, accounts = tab(tmp_path, madeup_out, test_mode=True, reader=value, **SERVICE_FIELDS[value])
    shown = next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "reader_shown")
    for language in ("nl", "en"):
        words = STRINGS[language]
        service = words[f"settings_reader:{value}"]
        missing = words["reader_state:no_key"].format(service=service, field=words["settings_ai_field:key"],
                                                      save=words[f"settings_ai_save:{value}"], parser=words["settings_reader:parser"],
                                                      choice=words["settings_ai_reader"])
        assert shown(language) == f"{words[f'reader_state:{value}']}\n\n{missing}"          # a paragraph of its own
    assert STRINGS["nl"]["reader_state:no_key"].format(service="Azure OpenAI (verzonnen documenten)", field="Sleutel",
                                                        save="Azure OpenAI opslaan", parser="zonder AI (parser)",
                                                        choice="Documenten lezen met") == (
        "Er is geen sleutel van Azure OpenAI (verzonnen documenten) opgeslagen, en zonder sleutel kan de assistent er niet mee lezen. "
        "Typ de sleutel in het veld \"Sleutel\" en druk op Azure OpenAI opslaan, of kies \"zonder AI (parser)\" onder Documenten lezen met.")
    store.set(SERVICE_SECRET[value], OLD_KEY)
    assert shown("nl") == STRINGS["nl"][f"reader_state:{value}"]
    by_hand(path, reader="parser")
    store.delete(SERVICE_SECRET[value])
    assert shown("nl") == STRINGS["nl"]["reader_state:parser"]                 # no key is needed while the parser reads


def test_the_refusals_of_an_address_name_microsoft_s_hosts_and_what_to_do():
    """The first builder's new refusals (the gate's K1 and K2): an endpoint or a full address that is not on Microsoft's own host of
    the service, or that holds a user name, a password or a port, is refused at the save. The sentence says which forms are taken,
    and for an endpoint that Azure shows on cognitiveservices.azure.com, what to type instead."""
    for language in ("nl", "en"):
        words = STRINGS[language]
        endpoint = words["service_why:endpoint_form"]
        assert "https://<resource>.openai.azure.com" in endpoint and "https://<resource>.services.ai.azure.com" in endpoint
        assert "cognitiveservices.azure.com" in endpoint and "{save}" in endpoint and "{field}" in endpoint
        assert ("poort" in endpoint and "gebruikersnaam" in endpoint) if language == "nl" else ("port" in endpoint and "user name" in endpoint)
        full = words["service_why:form"]
        assert "services.ai.azure.com" in full and "{example}" in full and "{save}" in full
        assert ("poort" in full and "gebruikersnaam" in full) if language == "nl" else ("port" in full and "user name" in full)


def test_the_manual_starts_the_two_services_on_the_settings_tab_and_marks_the_window_s_steps_as_the_researcher_s():
    """The gate's P2: the owner decided on 26 November that the services are chosen and their keys typed on the settings tab. The
    manual's order of the work now starts with the tab, and the steps in a PowerShell window, for which no page step exists, follow
    under a heading that marks them as the researcher's, not the buyer's. "Your own Azure account" sends each value to the tab's
    fields first."""
    part = manual_sections()["3.15"]
    order = part[part.index("The work goes in this order"):]
    order = order[:order.index("**On the settings tab.**")]
    tab_step, window = order.index("on the settings tab (\"On the settings tab\")"), order.index("For the researcher only")
    assert tab_step < window and "needs none of the steps below" in order
    for step in ("(\"On your own PC, in a second copy\")", "(\"The variables, for this window only\")", "(\"The one-document check\")",
                 "(\"The bake-off\")"):
        assert order.index(step) > window, step
    assert "PowerShell" not in order[:window]
    account = part[part.index("**Your own Azure account.**"):]
    account = account[:account.index("**What it costs.**")]
    assert "each key only through `Read-Host`" not in account
    assert "into the fields of its block on the settings tab and the key into \"Sleutel\"" in account


def test_the_manual_names_each_refusal_and_limit_of_the_tab_with_what_to_do():
    """The first builder's new refusals and limits, as the page says them, stand in section 3.15 word for word in Dutch: the new
    address that asks for the key again, the forms of an address and of a resource, the key in a store that is not encrypted, the
    waiting documents and what to press, and the service that reads without a key."""
    nl, part = STRINGS["nl"], manual_sections()["3.15"]
    service = nl["settings_reader:azure_openai"]
    filled = {"service": service, "field": nl["settings_ai_field:key"], "save": nl["settings_ai_save:azure_openai"]}
    endpoint = {"service": service, "field": nl["settings_ai_field:azure_openai_endpoint"], "save": nl["settings_ai_save:azure_openai"],
                "example": "https://<resource>.openai.azure.com"}
    for sentence in (nl["settings_ai_key_new_address"].format(**filled), nl["settings_ai_key:stored_plain"],
                     nl["service_why:endpoint_form"].format(**endpoint),
                     nl["problem:service_wait_one"].format(n=1, **filled),
                     nl["reader_state:no_key"].format(parser=nl["settings_reader:parser"], choice=nl["settings_ai_reader"], **filled)):
        assert sentence in part, sentence
    assert "the test mode is off, so the runner reads without AI from this pass; tick the test mode on the settings tab" in part


@pytest.mark.skipif(not (Path("docs/Thesis_Attention_Points.md").is_file() and Path("docs/company-documentation/it-description").is_dir()),
                    reason="the records for the thesis and for IT are not in this repository")
def test_the_records_for_the_thesis_and_for_it_say_what_the_tab_now_offers():
    """The gate's E1, E2, E3 and E5. The thesis attention points say, as dated corrections, that the evaluation run reads through
    Azure OpenAI chosen on the settings tab and that a choice of AI service on the settings tab is built. The functional
    description for IT names the API keys among what stays outside the folder, and the technical description says which readers
    refuse a scan."""
    points = Path("docs/Thesis_Attention_Points.md").read_text(encoding="utf-8")
    assert points.count("Corrected on 27 November 2026:") >= 2
    assert "was no part of the evaluation." not in points and "a choice of AI service in the settings," not in points
    assert "the timed evaluation run reads the unseen made-up cases through Azure OpenAI" in points
    assert "a choice of AI service on the settings tab is built" in points
    # Copilot and the parser are no made-up-only readers: only Azure OpenAI and Foundry read made-up documents in the test mode only
    assert "(Copilot, Azure OpenAI and Foundry for made-up documents in the test mode only" not in points
    assert ("(Copilot or the parser without AI, and Azure OpenAI and Foundry for made-up documents in the test mode only)"
            in points)
    functional = Path("docs/company-documentation/it-description/Functionele_Beschrijving_Inkoopassistent_2026-11-26.md").read_text(encoding="utf-8")
    assert ("de API-sleutels van Azure OpenAI en Foundry die op het tabblad Instellingen zijn opgeslagen (versleuteld per "
            "Windows-gebruiker)") in functional
    technical = Path("docs/company-documentation/it-description/Technische_Beschrijving_Inkoopassistent_2026-11-26.md").read_text(encoding="utf-8")
    assert "Een scan wordt geweigerd door de parser en door Copilot; de testlezers lezen hem wel." in technical
    assert "<br>Een scan wordt geweigerd. |" not in technical


# --- P26: the two switches of "Uw regels" and the two rules of a supplier (design of 4 December 2026) ---

def test_the_two_switches_of_p26_are_filled_off_and_a_save_writes_the_one_set(tmp_path, madeup_out):
    """The fill shows both switches off for a file that holds neither; a save with one ticked writes that one and nothing else, and
    the form then shows it on; taken off again, the file holds it false."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    shown = opened(page)
    assert (shown["always_take_delivery_date"], shown["sender_as_supplier_address"]) == (False, False)
    before = held(path)
    saved = changed(page, always_take_delivery_date=True)
    assert saved["note"] == STRINGS["nl"]["settings_buyer_saved"] and saved["always_take_delivery_date"] is True
    assert held(path) == before | {"always_take_delivery_date": True}
    saved = changed(page, sender_as_supplier_address=True, always_take_delivery_date=False)
    assert held(path) == before | {"always_take_delivery_date": False, "sender_as_supplier_address": True}
    assert changed(page)["note"] == STRINGS["nl"]["settings_buyer_unchanged"]


def test_the_two_rules_of_a_supplier_are_saved_from_its_form(tmp_path, madeup_out):
    """The supplier form fills the two ticks of P26 and a save writes the one changed; a new supplier with one of them and nothing
    else is saved, and a removal takes it out of both lists."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    assert {part: choose(page, "S07")[part] for part in ("incoterm", "price")} == {"incoterm": False, "price": False}
    saved = save_supplier(page, "S07", incoterm=True)
    assert saved["note"] == STRINGS["nl"]["settings_buyer_saved"] and saved["incoterm"] is True
    assert held(path)["incoterm_not_needed_suppliers"] == ["S07"] and held(path)["supplier_emails"] == {"S07": "sales@s07.example.com"}
    save_supplier(page, NEW_SUPPLIER, name="Dienst BV", price=True)
    assert held(path)["price_taken_over_suppliers"] == ["Dienst BV"]
    named(SUPPLIER_SAVED, handler(page, "remove_supplier")("Dienst BV", "nl"))
    assert held(path)["price_taken_over_suppliers"] == [] and held(path)["incoterm_not_needed_suppliers"] == ["S07"]
