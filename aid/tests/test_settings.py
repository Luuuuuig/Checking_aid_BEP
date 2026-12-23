import json
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from aid.readers.po_layout import PoLayout
from aid.settings import WRITE_ROUTE_SET, Settings, SettingsInvalid, load_settings, read_settings, update_settings_file


def test_example_settings_load(tmp_path):
    s = load_settings(Path("aid/settings.example.json"))
    assert s.price_pct == Decimal("2.0") and s.price_abs == Decimal("25.00")
    assert s.ask_wait_working_days == 3 and s.first_cases_review == 5
    assert s.authorization_limit is None and s.language == "nl"


def test_missing_buyer_email_fails(tmp_path):
    p = tmp_path / "s.json"; p.write_text('{"aid_email": "a@example.com", "approver_email": "b@example.com", "cases_root": ".", "po_store_root": ".", "watched_folder": "."}')
    with pytest.raises(ValueError, match="settings"): load_settings(p)


# The tests below cover what the brief's rulings add to the two above.

ADDRESSES_AND_FOLDERS = {"buyer_email", "aid_email", "approver_email", "cases_root", "po_store_root", "watched_folder"}
PLACEHOLDERS = {"model"}                              # the example names no model: the one default is in settings.py


def test_example_settings_hold_the_defaults():
    """The example file shows every default, so it must not drift from the model."""
    example = load_settings(Path("aid/settings.example.json"))
    defaults = Settings(buyer_email="b@example.com", aid_email="a@example.com", approver_email="p@example.com",
                        cases_root=".", po_store_root=".", watched_folder=".")
    for name in Settings.model_fields.keys() - ADDRESSES_AND_FOLDERS - PLACEHOLDERS:
        assert getattr(example, name) == getattr(defaults, name), name
    assert example.model == "<model id>"


def test_the_example_holds_the_export_settings_with_their_defaults():
    """The two settings of the export's form stand in the example beside export_columns, each with its default: the decimal point, and
    a PO number on every row."""
    values = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    names = list(values)
    assert names[names.index("export_columns"):][:3] == ["export_columns", "export_decimal_comma", "export_fill_down"]
    assert (values["export_columns"], values["export_decimal_comma"], values["export_fill_down"]) == ({}, False, False)
    example, fields = load_settings(Path("aid/settings.example.json")), Settings.model_fields
    assert (example.export_decimal_comma, example.export_fill_down) == (False, False)
    assert (fields["export_decimal_comma"].default, fields["export_fill_down"].default) == (False, False)


def test_the_example_holds_the_test_mode_off():
    """The test mode (Task 33) stands in the example with its default, off: a settings file made from the example is a real one. The
    first settings file of the folder version turns it on (aid/portable.py)."""
    values = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    assert values["test_mode"] is False and list(values)[-1] == "test_mode"
    assert load_settings(Path("aid/settings.example.json")).test_mode is False and Settings.model_fields["test_mode"].default is False


def test_relative_paths_resolve_against_the_settings_file(tmp_path, monkeypatch):
    drive = tmp_path / "drive"; drive.mkdir()
    elsewhere = tmp_path / "elsewhere"; elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)                      # the working directory must not matter
    inbox = tmp_path / "absolute_inbox"
    p = drive / "settings.json"
    p.write_text(json.dumps({"buyer_email": "b@example.com", "aid_email": "a@example.com", "approver_email": "p@example.com",
                             "cases_root": "cases", "po_store_root": "../store", "watched_folder": str(inbox)}))
    s = load_settings(p)
    assert s.cases_root == drive / "cases"
    assert s.po_store_root == tmp_path / "store"
    assert s.watched_folder == inbox                  # an absolute path stays as it is


def test_a_misspelled_setting_is_rejected(tmp_path):
    values = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    values["authorisation_limit"] = "1"               # British spelling: must not be ignored silently
    p = tmp_path / "s.json"; p.write_text(json.dumps(values))
    with pytest.raises(ValueError, match="settings"): load_settings(p)


def test_the_example_names_no_model():
    """A model identifier is kept in one place, the default of settings.py; the example shows a placeholder."""
    assert not re.search(r"claude-[a-z]", Path("aid/settings.example.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("change, value", [({"authorization_limit": "12,345.67"}, "12,345.67"), ({"authorisation_limit": 777777}, "777777")])
def test_a_settings_file_that_fails_names_the_field_and_never_the_value(tmp_path, change, value):
    """A wrong amount or a misspelt key stops the aid with the field and the problem, never the value, which may be the buyer's
    authorization amount: the error is a plain ValueError, without pydantic's error (and its input) as its context."""
    values = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8")) | change
    p = tmp_path / "s.json"; p.write_text(json.dumps(values))
    with pytest.raises(ValueError) as info:
        load_settings(p)
    error = info.value
    assert type(error) is ValueError and error.__cause__ is None and error.__suppress_context__
    assert next(iter(change)) in str(error) and value not in str(error) and "input_value" not in str(error)


# --- the layout of the PO PDF and the senders of the PO e-mails ---

LAYOUT = {"po_label": "Bestelnummer", "date_label": "Besteldatum", "supplier_line": 3,       # a made-up layout, as the settings hold one
          "title_row": ["Hoeveelheid", "Artikelcode", "Stuksprijs"], "columns": ["quantity", "item_code", "unit_price"],
          "prices_per_piece": True}


def test_the_example_holds_no_layout_and_no_senders_and_a_settings_file_may_hold_both(tmp_path):
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    assert example["po_layout"] is None and example["po_senders"] == []
    settings = load_settings(Path("aid/settings.example.json"))
    assert settings.po_layout is None and settings.po_senders == []
    p = tmp_path / "s.json"; p.write_text(json.dumps(example | {"po_layout": LAYOUT, "po_senders": ["inkoop@example.org", "example.com"]}))
    settings = load_settings(p)
    assert settings.po_layout == PoLayout.model_validate(LAYOUT)
    assert settings.po_layout.table_end is None and settings.po_layout.decimal_comma
    assert settings.po_senders == ["inkoop@example.org", "example.com"]


@pytest.mark.parametrize("change, field", [
    ({"title_row": ["Artikelcode"], "columns": ["item_code"]}, "po_layout.title_row"),         # fewer than two words
    ({"columns": ["quantity", "item_code"]}, "po_layout.columns"),                              # one meaning too few
    ({"columns": ["quantity", "description", "unit_price"]}, "po_layout.columns"),              # no item code
    ({"po_label": ""}, "po_layout.po_label"),
    ({"supplier_label": "Crediteur"}, "po_layout.supplier_line"),                               # a label and a line for the supplier
    ({"kolommen": ["quantity"]}, "po_layout.kolommen"),                                         # a key the layout does not know
    ({"title_row": "Hoeveelheid Artikelcode Stuksprijs"}, "po_layout.title_row"),               # a text where a list is asked
    ({"title_row": ["Hoeveelheid", "Artikel code", "Stuksprijs"]}, "po_layout.title_row"),      # two printed words in one entry
])
def test_a_layout_that_does_not_validate_is_named_by_its_field(tmp_path, change, field):
    """A layout at fault stops the aid as any setting does: the error names the field of the layout and its problem, and never a
    word of the layout, which is the company's. A save of such a layout is refused in the same way and leaves the file as it was."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    p = tmp_path / "s.json"; p.write_text(json.dumps(example | {"po_layout": LAYOUT | change}))
    with pytest.raises(ValueError) as info:
        load_settings(p)
    error = str(info.value)
    assert type(info.value) is ValueError and info.value.__cause__ is None and field in error and "input_value" not in error
    for word in ("Bestelnummer", "Besteldatum", "Hoeveelheid", "Artikelcode", "Artikel code", "Stuksprijs", "Crediteur"):
        assert word not in error, word
    p.write_text(json.dumps(example, indent=2))
    before = p.read_text()
    with pytest.raises(SettingsInvalid) as refused:
        update_settings_file(p, {"po_layout": LAYOUT | change})
    assert field in refused.value.fields and p.read_text() == before
    assert update_settings_file(p, {"po_layout": LAYOUT, "po_senders": ["example.org"]}).po_layout == PoLayout.model_validate(LAYOUT)
    saved = json.loads(p.read_text())
    assert (saved["po_layout"], saved["po_senders"]) == (LAYOUT, ["example.org"]) and list(saved) == list(example)   # each key in its place



@pytest.mark.parametrize("entry", ["", " ", "Inkoop <inkoop@example.org>", "inkoop@example.org,", "inkoop@example.org;erp@example.org",
                                   "inkoop@example.org erp@example.org", "inkoop", "inkoop@", "@", "example", "inkoop@example"])
def test_a_sender_that_is_no_address_or_domain_is_refused_by_its_place(tmp_path, entry):
    """Each entry of po_senders is, after its outer spaces, an e-mail address or a domain (the part after the at sign, with or without
    the at sign). Anything else is refused by its place in the list, po_senders.<n>, and never by what it holds: a blank entry, the
    form a mail program shows (a name with the address in angle brackets), two addresses in one entry, a trailing comma. A save of
    such a list is refused in the same way and leaves the file as it was."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    p = tmp_path / "s.json"
    p.write_text(json.dumps(example | {"po_senders": ["erp@example.org", entry]}))
    with pytest.raises(ValueError) as info:
        load_settings(p)
    error = str(info.value)
    assert "po_senders.1" in error and "po_senders.0" not in error and "input_value" not in error
    assert not entry.strip() or entry.strip() not in error.split("s.json is not valid: ", 1)[1], error
    p.write_text(json.dumps(example, indent=2))
    before = p.read_text()
    with pytest.raises(SettingsInvalid) as refused:
        update_settings_file(p, {"po_senders": [entry]})
    assert refused.value.fields == ["po_senders.0"] and p.read_text() == before


def test_a_sender_list_of_addresses_and_domains_loads(tmp_path):
    """Addresses and domains load, with their outer spaces taken off; an empty list is any sender."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    senders = ["Inkoop@Example.ORG", " example.org ", "@example.com", "mail.example.org", "a.b-c@x.example.org"]
    p = tmp_path / "s.json"
    p.write_text(json.dumps(example | {"po_senders": senders}))
    assert load_settings(p).po_senders == ["Inkoop@Example.ORG", "example.org", "@example.com", "mail.example.org", "a.b-c@x.example.org"]


def test_the_settings_load_without_the_pdf_libraries():
    """The layout's model is pydantic only: a process that reads the settings, as the review page's command does first, does not load
    the PDF libraries for it."""
    code = "import sys, aid.settings; print(sorted(name for name in ('pdfplumber', 'pypdfium2', 'reportlab') if name in sys.modules))"
    root = Path(__file__).resolve().parents[2]
    done = subprocess.run([sys.executable, "-B", "-c", code], cwd=root, capture_output=True, text=True, timeout=120)
    assert done.returncode == 0 and done.stdout.strip() == "[]", done.stderr


# --- no command builds the write route into Exact (ruling V10) ---

ROUTE_SENTENCE = ('exact_base_url is set, but this version of the aid writes nothing in Exact: every change is prepared for the tab '
                  '"In Exact invoeren". Remove exact_base_url from the settings file.')
PACKAGE = Path(__file__).resolve().parents[1]


def test_a_settings_file_in_which_exact_base_url_is_set_is_refused_with_one_sentence(tmp_path):
    """A settings file that sets exact_base_url is refused wherever a file is read: load_settings and read_settings raise the one
    sentence, which names the key and what to do and never the address, and a save refuses and leaves the file as it was. So does a
    save that would set the key in a file that holds none."""
    assert WRITE_ROUTE_SET == ROUTE_SENTENCE
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    p = tmp_path / "s.json"
    p.write_text(json.dumps(example | {"exact_base_url": "https://exact.example.com/api"}, indent=2))
    before = p.read_bytes()
    with pytest.raises(ValueError) as info:
        load_settings(p)
    assert str(info.value) == ROUTE_SENTENCE and "exact.example.com" not in str(info.value)
    with pytest.raises(SettingsInvalid) as refused:
        read_settings(p)
    assert str(refused.value) == ROUTE_SENTENCE and refused.value.fields == ["exact_base_url"]
    with pytest.raises(SettingsInvalid) as refused:
        update_settings_file(p, {"price_pct": "3.0"})
    assert str(refused.value) == ROUTE_SENTENCE and p.read_bytes() == before
    p.write_text(json.dumps(example, indent=2))
    before = p.read_bytes()
    with pytest.raises(SettingsInvalid) as refused:
        update_settings_file(p, {"exact_base_url": "https://exact.example.com/api"})
    assert str(refused.value) == ROUTE_SENTENCE and p.read_bytes() == before


@pytest.mark.parametrize("held", [{"exact_base_url": None}, {"exact_base_url": ""}, {},
                                  {"exact_endpoints": {"po_line": "po/{po}/lines/{line}"}, "exact_fields": {"po_line_price": "NetPrice"}}])
def test_a_settings_file_with_exact_base_url_empty_or_absent_loads_as_before(tmp_path, held):
    """The key null, empty or absent loads, also in an older file that still holds the paths and the field names of a route; and the
    model itself keeps the three keys, for the writer's own tests, which build the settings in code."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    example.pop("exact_base_url")
    p = tmp_path / "s.json"
    p.write_text(json.dumps(example | held))
    settings = load_settings(p)
    assert not settings.exact_base_url and settings.exact_endpoints == held.get("exact_endpoints", {})
    assert update_settings_file(p, {"price_pct": "3.0"}).price_pct == Decimal("3.0")
    in_code = Settings.model_validate(json.loads(settings.model_dump_json()) | {"exact_base_url": "https://exact.example.com/api"})
    assert in_code.exact_base_url == "https://exact.example.com/api" and {"exact_endpoints", "exact_fields"} <= set(Settings.model_fields)


def test_no_command_builds_the_route_or_reads_its_token():
    """Outside its own module no part of the aid makes an ExactApiWriter, and none names the environment variable of its token: the
    route is built by the tests of the writer only."""
    sources = {path.relative_to(PACKAGE).as_posix(): path.read_text(encoding="utf-8")
               for path in PACKAGE.rglob("*.py") if "tests" not in path.relative_to(PACKAGE).parts}
    assert len(sources) > 20 and "execution/exact_api.py" in sources
    assert [name for name, source in sources.items() if "AID_EXACT_TOKEN" in source] == []
    assert [name for name, source in sources.items() if "ExactApiWriter" in source and name != "execution/exact_api.py"] == []


@pytest.mark.parametrize("entry", ["Owner <owner@example.org>", "<owner@example.org>", "a,b@example.org", "owner@example.org, inkoop@example.org",
                                   "", "example.org"])
def test_own_addresses_are_one_address_each_and_a_wrong_one_is_named_by_its_place(tmp_path, entry):
    """The owner's own addresses of the test mode stand in the example, empty, right before test_mode, which stays the last key. Each
    entry is one e-mail address with nothing around it, taken without its outer spaces; any other entry is refused by its place in the
    list, own_addresses.<n>, and never by what it holds."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    assert example["own_addresses"] == [] and list(example)[-2:] == ["own_addresses", "test_mode"]
    p = tmp_path / "s.json"
    p.write_text(json.dumps(example | {"own_addresses": ["owner@example.org", entry]}), encoding="utf-8")
    with pytest.raises(ValueError) as info:
        load_settings(p)
    error = str(info.value)
    assert "own_addresses.1" in error and "own_addresses.0" not in error and "input_value" not in error
    assert not entry.strip() or entry.strip() not in error.split("s.json is not valid: ", 1)[1], error
    p.write_text(json.dumps(example | {"own_addresses": [" owner@example.org "]}), encoding="utf-8")
    assert load_settings(p).own_addresses == ["owner@example.org"]


@pytest.mark.parametrize("entry", ["x:y@example.org", "mailto:owner@example.org", "a:b:c@example.org", "x:@example.org"])
def test_an_own_address_with_a_colon_is_refused_by_its_place(tmp_path, entry):
    """A colon makes an entry a group to a mail program: "x:y@example.org" is read as the group "x:" with y@example.org in it, so the
    SMTP mailer would give the message to y@example.org, an address that the guard of the test mode never compared. The settings file
    refuses such an entry by its place, own_addresses.0, never by what it holds, and is_own_address, by which the settings tab reads
    the field, refuses it too."""
    from email.utils import getaddresses

    from aid.settings import is_own_address
    assert getaddresses([entry]) != [("", entry)]
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    p = tmp_path / "s.json"
    p.write_text(json.dumps(example | {"own_addresses": [entry]}), encoding="utf-8")
    with pytest.raises(ValueError) as info:
        load_settings(p)
    error = str(info.value)
    assert "own_addresses.0" in error and "input_value" not in error and entry not in error.split("s.json is not valid: ", 1)[1], error
    assert not is_own_address(entry)


SENT_ITEMS = "AAMkADMadeUpSentItems0001="          # a made-up id of the folder Sent Items, as Graph gives one
INBOX_FOLDER = "AAMkADMadeUpFolder0001="


def test_the_folder_for_orders_is_another_folder_of_the_same_mailbox_and_needs_the_main_folder(tmp_path):
    """order_folder names a second folder of the mailbox the aid reads, for purchase orders only: it is refused when it is the folder
    of mail_folder and when mail_folder is empty, by its field and its reason and never by the id it holds. An empty text is null,
    for it and for its display name."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    for values, reason in (({"mail_folder": INBOX_FOLDER, "order_folder": INBOX_FOLDER}, "must be another folder than mail_folder"),
                           ({"order_folder": SENT_ITEMS}, "needs mail_folder"), ({"mail_folder": " ", "order_folder": SENT_ITEMS}, "needs mail_folder")):
        path.write_text(json.dumps(example | values), encoding="utf-8")
        with pytest.raises(SettingsInvalid) as refused:
            read_settings(path)
        assert refused.value.fields == ["order_folder"] and reason in str(refused.value), values
        assert "AAMkADMadeUp" not in str(refused.value)
    path.write_text(json.dumps(example | {"mail_folder": INBOX_FOLDER, "order_folder": SENT_ITEMS, "order_folder_name": "Verzonden items"}),
                    encoding="utf-8")
    settings = load_settings(path)
    assert (settings.mail_folder, settings.order_folder, settings.order_folder_name) == (INBOX_FOLDER, SENT_ITEMS, "Verzonden items")
    path.write_text(json.dumps(example | {"mail_folder": INBOX_FOLDER, "order_folder": "", "order_folder_name": " "}), encoding="utf-8")
    assert (load_settings(path).order_folder, load_settings(path).order_folder_name) == (None, None)


def test_the_example_holds_the_folder_for_orders_empty_after_the_folder():
    """The two settings of the folder for orders stand in the example right after mail_folder_name, null: no second folder is read.
    test_mode stays the last key."""
    values = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    names = list(values)
    assert names[names.index("mail_folder_name"):][:3] == ["mail_folder_name", "order_folder", "order_folder_name"]
    assert (values["order_folder"], values["order_folder_name"]) == (None, None) and names[-1] == "test_mode"
    example = load_settings(Path("aid/settings.example.json"))
    assert (example.order_folder, example.order_folder_name) == (None, None)


# --- the readers of the two exploration services, chosen on the settings tab ---

SERVICE_SETTINGS = ("azure_openai_endpoint", "azure_openai_deployment", "foundry_resource", "foundry_base_url", "foundry_deployment")


def test_the_reader_takes_the_two_services_and_their_five_settings(tmp_path):
    """reader takes "azure_openai" and "foundry" beside "llm" and "parser", and the five settings of the two services (their addresses
    and deployments, no key) are texts, null by default and in the example, where they stand right after effort; an empty text, or
    spaces only, is null. A key is no setting: a settings file that holds one is refused by its name, never by its value."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    names = list(example)
    assert names[names.index("effort"):][:6] == ["effort", *SERVICE_SETTINGS] and names[-1] == "test_mode"
    assert all(example[name] is None for name in SERVICE_SETTINGS)
    assert all(Settings.model_fields[name].default is None for name in SERVICE_SETTINGS)
    path = tmp_path / "settings.json"
    given = {"azure_openai_endpoint": "https://made-up.openai.azure.com", "azure_openai_deployment": "made-up-deployment",
             "foundry_resource": "made-up-resource", "foundry_base_url": " ", "foundry_deployment": ""}
    for reader in ("llm", "parser", "azure_openai", "foundry"):
        path.write_text(json.dumps(example | given | {"reader": reader}), encoding="utf-8")
        settings = load_settings(path)
        assert settings.reader == reader
    assert [getattr(settings, name) for name in SERVICE_SETTINGS] == [
        "https://made-up.openai.azure.com", "made-up-deployment", "made-up-resource", None, None]
    for refused, field in (({"reader": "azure"}, "reader"), ({"azure_openai_api_key": "made-up-key-0001"}, "azure_openai_api_key"),
                           ({"foundry_api_key": "made-up-key-0001"}, "foundry_api_key")):
        path.write_text(json.dumps(example | refused), encoding="utf-8")
        with pytest.raises(SettingsInvalid) as raised:
            read_settings(path)
        assert raised.value.fields == [field] and "made-up-key-0001" not in str(raised.value)


# --- P26: the rules per supplier, the delivery date and the supplier's address (design of 4 December 2026) ---

P26 = {"incoterm_not_needed_suppliers": [], "price_taken_over_suppliers": [], "always_take_delivery_date": False,
       "sender_as_supplier_address": False}


def test_the_four_settings_of_p26_are_off_by_default_and_the_example_shows_them():
    """Each of the four settings of P26 is off by default (today's behaviour), and the example shows it with that default."""
    defaults = Settings(buyer_email="b@example.com", aid_email="a@example.com", approver_email="p@example.com",
                        cases_root=".", po_store_root=".", watched_folder=".")
    assert {name: getattr(defaults, name) for name in P26} == P26
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    assert {name: example[name] for name in P26} == P26


def test_the_four_settings_of_p26_are_left_out_of_a_dump_at_their_default_and_in_it_when_set():
    """At its default a setting of P26 is left out of a dump, so that the audit record and the freeze record of a case stay as they
    were before the settings existed; set, it is in the dump with its value."""
    defaults = load_settings(Path("aid/settings.example.json"))
    assert not P26.keys() & defaults.model_dump(mode="json").keys()
    changed = defaults.model_copy(update={"incoterm_not_needed_suppliers": ["S02"], "price_taken_over_suppliers": ["S03"],
                                          "always_take_delivery_date": True, "sender_as_supplier_address": True})
    dumped = changed.model_dump(mode="json")
    assert {name: dumped[name] for name in P26} == {"incoterm_not_needed_suppliers": ["S02"], "price_taken_over_suppliers": ["S03"],
                                                    "always_take_delivery_date": True, "sender_as_supplier_address": True}


@pytest.mark.parametrize("field, value", [("incoterm_not_needed_suppliers", "S02"), ("price_taken_over_suppliers", {"S03": True}),
                                          ("always_take_delivery_date", "sometimes"), ("sender_as_supplier_address", [True])])
def test_a_setting_of_p26_of_the_wrong_kind_is_refused_by_its_name(tmp_path, field, value):
    data = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8")) | {field: value}
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(SettingsInvalid) as refused:
        read_settings(path)
    assert refused.value.fields == [field]


# --- P31: scan_reading and pack_size_conversion (design of 7 December 2026) ---

P31 = {"scan_reading": True, "pack_size_conversion": False}


def test_scan_reading_is_on_by_default_and_always_written_and_pack_size_conversion_is_left_out_while_off():
    """scan_reading is on by default (Yijie, 22 December 2026), and the example shows it with that default; a dump of the settings always
    holds it, on or off, so that a record without it is one of an earlier version, which did not read scans unless it said so.
    pack_size_conversion is off by default and left out of a dump while off, as the four settings of P26 are."""
    defaults = Settings(buyer_email="b@example.com", aid_email="a@example.com", approver_email="p@example.com",
                        cases_root=".", po_store_root=".", watched_folder=".")
    assert {name: getattr(defaults, name) for name in P31} == P31
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    assert {name: example[name] for name in P31} == P31
    loaded = load_settings(Path("aid/settings.example.json"))
    assert {name: getattr(loaded, name) for name in P31} == P31
    for dumped in (loaded.model_dump(mode="json"), json.loads(loaded.model_dump_json())):
        assert dumped["scan_reading"] is True and "pack_size_conversion" not in dumped
    other = loaded.model_copy(update={"pack_size_conversion": True, "scan_reading": False})
    dumped = other.model_dump(mode="json")
    assert dumped["pack_size_conversion"] is True and dumped["scan_reading"] is False
    assert Settings.model_validate(dumped).scan_reading is False                         # off stays off when a dump is read again


def test_a_settings_file_without_the_key_reads_scans_and_one_that_says_false_does_not(tmp_path):
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({key: value for key, value in example.items() if key != "scan_reading"}, indent=2), encoding="utf-8")
    assert load_settings(path).scan_reading is True
    path.write_text(json.dumps(example | {"scan_reading": False}, indent=2), encoding="utf-8")
    assert load_settings(path).scan_reading is False


def test_the_two_settings_are_read_and_written_when_on(tmp_path):
    """A settings file that holds a setting of P31 as true is read with it on, and a dump of the settings then holds it, with
    pack_size_conversion, still off, left out. update_settings_file writes the other one into the file as a JSON true where its key stands
    and changes no other key, and writing false turns both off again: the keys stay in the file."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(example | {"scan_reading": True}, indent=2), encoding="utf-8")
    settings = load_settings(path)
    assert (settings.scan_reading, settings.pack_size_conversion) == (True, False)
    dumped = settings.model_dump(mode="json")
    assert dumped["scan_reading"] is True and "pack_size_conversion" not in dumped
    both = update_settings_file(path, {"pack_size_conversion": True})
    assert (both.scan_reading, both.pack_size_conversion) == (True, True)
    assert json.loads(path.read_text(encoding="utf-8")) == example | {"scan_reading": True, "pack_size_conversion": True}
    off = update_settings_file(path, dict.fromkeys(P31, False))
    assert (off.scan_reading, off.pack_size_conversion) == (False, False)
    assert json.loads(path.read_text(encoding="utf-8")) == example | {"scan_reading": False}
    assert off.model_dump(mode="json")["scan_reading"] is False and "pack_size_conversion" not in off.model_dump(mode="json")


@pytest.mark.parametrize("field, value", [("scan_reading", "sometimes"), ("pack_size_conversion", [True])])
def test_a_setting_of_p31_of_the_wrong_kind_is_refused_by_its_name(tmp_path, field, value):
    """A true is read as the setting's value, and a value of another kind is refused by the name of the setting, never by the value."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(example | {field: True}), encoding="utf-8")
    assert getattr(read_settings(path), field) is True                   # the key is one the settings know, so the refusal below is about its kind
    path.write_text(json.dumps(example | {field: value}), encoding="utf-8")
    with pytest.raises(SettingsInvalid) as refused:
        read_settings(path)
    assert refused.value.fields == [field] and str(value) not in str(refused.value)


def test_the_manual_names_the_two_settings_of_p31_in_the_table_of_section_3_2():
    """Section 3.2 of the manual holds a row of the table for each setting of P31, with its default and a meaning in words, and
    names both among the settings that only the file sets, since the settings tab does not show them."""
    manual = Path("aid/MANUAL.md").read_text(encoding="utf-8")
    section = manual.split("### 3.2 The settings file")[1].split("### 3.3")[0]
    rows = [line for line in section.splitlines() if line.startswith("| `")]
    for name, default in P31.items():
        [row] = [line for line in rows if line.startswith(f"| `{name}` |")]
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        assert cells[1] == f"`{str(default).lower()}`" and len(cells[2]) > 100 and not {chr(8212), chr(8211)} & set(row), name
        assert f"`{name}`" in section.split("Only the installation sets the rest:")[1].split("Set these in the file")[0], name

# --- P31, Task 12d: the messages that are followed up (design of 7 December 2026, rows 4.39 to 4.41 of its table) ---

def test_follow_up_messages_is_off_by_default_and_the_example_shows_it():
    """follow_up_messages is off by default (today's behaviour: a message that cannot be sent, a bounce and a silence go to the buyer
    as they did), and the example shows it with that default, right after sender_as_supplier_address, which it works with."""
    defaults = Settings(buyer_email="b@example.com", aid_email="a@example.com", approver_email="p@example.com",
                        cases_root=".", po_store_root=".", watched_folder=".")
    assert defaults.follow_up_messages is False and Settings.model_fields["follow_up_messages"].default is False
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    names = list(example)
    assert example["follow_up_messages"] is False and names[names.index("sender_as_supplier_address") + 1] == "follow_up_messages"
    assert load_settings(Path("aid/settings.example.json")).follow_up_messages is False


def test_follow_up_messages_is_left_out_of_a_dump_while_off_and_in_it_when_on(tmp_path):
    """While it is off the setting is left out of a dump, as the four settings of P26 are, so that the audit record and the freeze
    record of a case are what they were before the setting existed; on, it is in the dump, in its place among the settings, and a
    settings file that holds it reads back as on and is written back as off."""
    defaults = load_settings(Path("aid/settings.example.json"))
    assert "follow_up_messages" not in defaults.model_dump(mode="json") and "follow_up_messages" not in defaults.model_dump_json()
    dumped = defaults.model_copy(update={"follow_up_messages": True}).model_dump(mode="json")
    names = [name for name in dumped if name != "scan_reading"]                  # always in a dump
    assert dumped["follow_up_messages"] is True and names[names.index("supplier_emails") + 1] == "follow_up_messages"
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8")) | {"follow_up_messages": True}),
                    encoding="utf-8")
    assert load_settings(path).follow_up_messages is True
    assert update_settings_file(path, {"follow_up_messages": False}).follow_up_messages is False
    assert json.loads(path.read_text(encoding="utf-8"))["follow_up_messages"] is False


@pytest.mark.parametrize("value", ["sometimes", [True], {"on": True}, 7.5])
def test_follow_up_messages_of_the_wrong_kind_is_refused_by_its_name(tmp_path, value):
    """The setting is a switch: a text that is no truth value, a list and an object are refused by the name of the setting, never by
    the value. A file that holds a true or a false reads, so that the refusal is the setting's own and no unknown key's."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    for good in (True, False):
        path.write_text(json.dumps(example | {"follow_up_messages": good}), encoding="utf-8")
        assert read_settings(path).follow_up_messages is good
    path.write_text(json.dumps(example | {"follow_up_messages": value}), encoding="utf-8")
    with pytest.raises(SettingsInvalid) as refused:
        read_settings(path)
    assert refused.value.fields == ["follow_up_messages"] and "sometimes" not in str(refused.value)


# --- P31, Task 13: combined_lines (two order lines confirmed as one line; Yijie's decision of 7 December 2026) ---

def test_combined_lines_is_off_by_default_and_the_example_shows_it():
    """combined_lines is off by default (today's behaviour: one document line with the sum of the quantities of two order lines is an
    uncertain pair, and its case goes to the buyer), and the example shows it with that default, right after pack_size_conversion, the
    other setting of P31 that works before the comparison."""
    defaults = Settings(buyer_email="b@example.com", aid_email="a@example.com", approver_email="p@example.com",
                        cases_root=".", po_store_root=".", watched_folder=".")
    assert defaults.combined_lines is False and Settings.model_fields["combined_lines"].default is False
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    names = list(example)
    assert example["combined_lines"] is False and names[names.index("pack_size_conversion") + 1] == "combined_lines"
    assert load_settings(Path("aid/settings.example.json")).combined_lines is False


def test_combined_lines_is_left_out_of_a_dump_while_off_and_in_it_when_on(tmp_path):
    """While it is off the setting is left out of a dump, as the settings of P26 and the other settings of P31 are, so that the audit
    record and the freeze record of a case are what they were before the setting existed; on, it is in the dump, in its place among
    the settings, and a settings file that holds it reads back as on and is written back as off, the key staying in the file."""
    defaults = load_settings(Path("aid/settings.example.json"))
    assert "combined_lines" not in defaults.model_dump(mode="json") and "combined_lines" not in defaults.model_dump_json()
    dumped = defaults.model_copy(update={"combined_lines": True}).model_dump(mode="json")
    names = [name for name in dumped if name != "scan_reading"]                  # always in a dump
    assert dumped["combined_lines"] is True and names[names.index("reader") + 1:names.index("reader") + 3] == ["combined_lines", "model"]
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(example | {"combined_lines": True}, indent=2), encoding="utf-8")
    assert load_settings(path).combined_lines is True
    assert update_settings_file(path, {"combined_lines": False}).combined_lines is False
    assert json.loads(path.read_text(encoding="utf-8")) == example


@pytest.mark.parametrize("value", ["sometimes", [True], {"on": True}, 7.5])
def test_combined_lines_of_the_wrong_kind_is_refused_by_its_name(tmp_path, value):
    """The setting is a switch: a text that is no truth value, a list and an object are refused by the name of the setting, never by
    the value. A file that holds a true or a false reads, so that the refusal is the setting's own and no unknown key's."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    for good in (True, False):
        path.write_text(json.dumps(example | {"combined_lines": good}), encoding="utf-8")
        assert read_settings(path).combined_lines is good
    path.write_text(json.dumps(example | {"combined_lines": value}), encoding="utf-8")
    with pytest.raises(SettingsInvalid) as refused:
        read_settings(path)
    assert refused.value.fields == ["combined_lines"] and "sometimes" not in str(refused.value)


def test_the_manual_names_combined_lines_in_the_table_of_section_3_2():
    """Section 3.2 of the manual holds a row of the table for combined_lines, with the default false and a meaning in words that says
    what the buyer sees and when the line stays with him, and names it among the settings that only the file sets, since the settings
    tab does not show it."""
    manual = Path("aid/MANUAL.md").read_text(encoding="utf-8")
    section = manual.split("### 3.2 The settings file")[1].split("### 3.3")[0]
    rows = [line for line in section.splitlines() if line.startswith("| `")]
    [row] = [line for line in rows if line.startswith("| `combined_lines` |")]
    cells = [cell.strip() for cell in row.strip("|").split("|")]
    assert cells[1] == "`false`" and len(cells[2]) > 300 and not {chr(8212), chr(8211)} & set(row)
    assert "regel 1 en 2 samen bevestigd op één regel" in cells[2] and "match uncertain" not in cells[2]
    assert "`combined_lines`" in section.split("Only the installation sets the rest:")[1].split("Set these in the file")[0]


# --- P31, Task 12b: templates_after_service_failure (design of 7 December 2026, row 2.3 of its table) ---

def test_templates_after_service_failure_is_off_by_default_and_the_example_shows_it():
    """templates_after_service_failure is off by default (today's behaviour: a document the AI service could not read fails its case),
    and the example shows it with that default, right after template_first, which it works beside."""
    defaults = Settings(buyer_email="b@example.com", aid_email="a@example.com", approver_email="p@example.com",
                        cases_root=".", po_store_root=".", watched_folder=".")
    assert defaults.templates_after_service_failure is False
    assert Settings.model_fields["templates_after_service_failure"].default is False
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    names = list(example)
    assert example["templates_after_service_failure"] is False
    assert names[names.index("template_first") + 1] == "templates_after_service_failure"
    assert load_settings(Path("aid/settings.example.json")).templates_after_service_failure is False


def test_templates_after_service_failure_is_left_out_of_a_dump_while_off_and_in_it_when_on(tmp_path):
    """While it is off the setting is left out of a dump, as the settings of P26 and the other settings of P31 are, so that the audit
    record and the freeze record of a case are what they were before the setting existed; on, it is in the dump, in its place among
    the settings, and a settings file that holds it reads back as on and is written back as off."""
    defaults = load_settings(Path("aid/settings.example.json"))
    assert "templates_after_service_failure" not in defaults.model_dump(mode="json")
    assert "templates_after_service_failure" not in defaults.model_dump_json()
    dumped = defaults.model_copy(update={"templates_after_service_failure": True}).model_dump(mode="json")
    names = [name for name in dumped if name != "scan_reading"]                  # always in a dump
    assert dumped["templates_after_service_failure"] is True and names[names.index("reader") + 1] == "templates_after_service_failure"
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
                               | {"templates_after_service_failure": True}), encoding="utf-8")
    assert load_settings(path).templates_after_service_failure is True
    assert update_settings_file(path, {"templates_after_service_failure": False}).templates_after_service_failure is False
    assert json.loads(path.read_text(encoding="utf-8"))["templates_after_service_failure"] is False


@pytest.mark.parametrize("value", ["sometimes", [True], {"on": True}, 7.5])
def test_templates_after_service_failure_of_the_wrong_kind_is_refused_by_its_name(tmp_path, value):
    """The setting is a switch: a text that is no truth value, a list and an object are refused by the name of the setting, never by
    the value. A file that holds a true or a false reads, so that the refusal is the setting's own and no unknown key's."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    for good in (True, False):
        path.write_text(json.dumps(example | {"templates_after_service_failure": good}), encoding="utf-8")
        assert read_settings(path).templates_after_service_failure is good
    path.write_text(json.dumps(example | {"templates_after_service_failure": value}), encoding="utf-8")
    with pytest.raises(SettingsInvalid) as refused:
        read_settings(path)
    assert refused.value.fields == ["templates_after_service_failure"] and "sometimes" not in str(refused.value)


def test_the_manual_names_templates_after_service_failure_in_the_table_of_section_3_2():
    """Section 3.2 of the manual holds a row of the table for the setting, with the default false and a meaning in words, names it among
    the settings that only the file sets (the settings tab does not show it), and section 3.12 says what it does, after "Known layouts
    first", with the step it writes. No text of them holds an em dash or an en dash."""
    manual = Path("aid/MANUAL.md").read_text(encoding="utf-8")
    section = manual.split("### 3.2 The settings file")[1].split("### 3.3")[0]
    rows = [line for line in section.splitlines() if line.startswith("| `")]
    [row] = [line for line in rows if line.startswith("| `templates_after_service_failure` |")]
    cells = [cell.strip() for cell in row.strip("|").split("|")]
    assert cells[1] == "`false`" and len(cells[2]) > 100 and not {chr(8212), chr(8211)} & set(row)
    assert "`templates_after_service_failure`" in section.split("Only the installation sets the rest:")[1].split("Set these in the file")[0]
    layouts = manual.split("**Templates after a failure of the service.**")[1].split("\n\n")[0]
    assert "templates_after_service_failure" in layouts and "02_template_after_failure.json" in layouts
    assert not {chr(8212), chr(8211)} & set(layouts)


# --- P31, Task 12e: the lines a reading left out, asked once more (design of 7 December 2026, row 4.2 of its table) ---

def test_reread_missing_lines_is_off_by_default_and_the_example_shows_it():
    """reread_missing_lines is off by default (today's behaviour: a reading that left out lines is read once more as a whole and then
    goes to the buyer), and the example shows it with that default, right after combined_lines, the setting of P31 that was there before
    it (which stands right after pack_size_conversion)."""
    defaults = Settings(buyer_email="b@example.com", aid_email="a@example.com", approver_email="p@example.com",
                        cases_root=".", po_store_root=".", watched_folder=".")
    assert defaults.reread_missing_lines is False and Settings.model_fields["reread_missing_lines"].default is False
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    names = list(example)
    assert example["reread_missing_lines"] is False and names[names.index("combined_lines") + 1] == "reread_missing_lines"
    assert load_settings(Path("aid/settings.example.json")).reread_missing_lines is False


def test_reread_missing_lines_is_left_out_of_a_dump_while_off_and_in_it_when_on(tmp_path):
    """While it is off the setting is left out of a dump, as the settings of P26 and the other settings of P31 are, so that the audit
    record and the freeze record of a case are what they were before the setting existed; on, it is in the dump, in its place among
    the settings, and a settings file that holds it reads back as on and is written back as off, the key staying in the file."""
    defaults = load_settings(Path("aid/settings.example.json"))
    assert "reread_missing_lines" not in defaults.model_dump(mode="json") and "reread_missing_lines" not in defaults.model_dump_json()
    dumped = defaults.model_copy(update={"reread_missing_lines": True}).model_dump(mode="json")
    names = [name for name in dumped if name != "scan_reading"]                  # always in a dump
    assert dumped["reread_missing_lines"] is True and names[names.index("reader") + 1] == "reread_missing_lines"
    path = tmp_path / "settings.json"
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path.write_text(json.dumps(example | {"reread_missing_lines": True}), encoding="utf-8")
    assert load_settings(path).reread_missing_lines is True
    assert update_settings_file(path, {"reread_missing_lines": False}).reread_missing_lines is False
    assert json.loads(path.read_text(encoding="utf-8")) == example


@pytest.mark.parametrize("value", ["sometimes", [True], {"on": True}, 7.5])
def test_reread_missing_lines_of_the_wrong_kind_is_refused_by_its_name(tmp_path, value):
    """The setting is a switch: a text that is no truth value, a list and an object are refused by the name of the setting, never by
    the value. A file that holds a true or a false reads, so that the refusal is the setting's own and no unknown key's."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    for good in (True, False):
        path.write_text(json.dumps(example | {"reread_missing_lines": good}), encoding="utf-8")
        assert read_settings(path).reread_missing_lines is good
    path.write_text(json.dumps(example | {"reread_missing_lines": value}), encoding="utf-8")
    with pytest.raises(SettingsInvalid) as refused:
        read_settings(path)
    assert refused.value.fields == ["reread_missing_lines"] and "sometimes" not in str(refused.value)


def test_the_manual_names_reread_missing_lines_in_section_3_2_and_where_the_reading_is_described():
    """Section 3.2 holds a row of the table for the setting, with the default false and a meaning in words, and names it among the
    settings that only the file sets, since the settings tab does not show it; the paragraph of section 3.15 on a reading that leaves
    out lines says what the setting adds to it."""
    manual = Path("aid/MANUAL.md").read_text(encoding="utf-8")
    section = manual.split("### 3.2 The settings file")[1].split("### 3.3")[0]
    [row] = [line for line in section.splitlines() if line.startswith("| `reread_missing_lines` |")]
    cells = [cell.strip() for cell in row.strip("|").split("|")]
    assert cells[1] == "`false`" and len(cells[2]) > 100 and not {chr(8212), chr(8211)} & set(row)
    assert "`reread_missing_lines`" in section.split("Only the installation sets the rest:")[1].split("Set these in the file")[0]
    paragraph = manual.split("**A reading that leaves out lines.**")[1].split("**Back to the parser.**")[0]
    assert "`reread_missing_lines`" in paragraph and not {chr(8212), chr(8211)} & set(paragraph)


# --- P31, Task 12a: body_as_confirmation (design of 7 December 2026, row 1.6 of its table) ---

def test_body_as_confirmation_is_off_by_default_and_the_example_shows_it():
    """body_as_confirmation is off by default (today's behaviour: an e-mail without an attachment is skipped as "no attachment"), and
    the example shows it with that default, among the other settings of P31 and right after reread_missing_lines, the last of them that
    was there before it."""
    defaults = Settings(buyer_email="b@example.com", aid_email="a@example.com", approver_email="p@example.com",
                        cases_root=".", po_store_root=".", watched_folder=".")
    assert defaults.body_as_confirmation is False and Settings.model_fields["body_as_confirmation"].default is False
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    names = list(example)
    assert example["body_as_confirmation"] is False and names[names.index("reread_missing_lines") + 1] == "body_as_confirmation"
    assert load_settings(Path("aid/settings.example.json")).body_as_confirmation is False


def test_body_as_confirmation_is_left_out_of_a_dump_while_off_and_in_it_when_on(tmp_path):
    """While it is off the setting is left out of a dump, as the other settings of P31 are, so that the audit record and the freeze
    record of a case are what they were before the setting existed; on, it is in the dump, in its place among the settings, and a
    settings file that holds it reads back as on, writes back as off, and leaves the other settings of P31 as they were."""
    defaults = load_settings(Path("aid/settings.example.json"))
    assert "body_as_confirmation" not in defaults.model_dump(mode="json") and "body_as_confirmation" not in defaults.model_dump_json()
    dumped = defaults.model_copy(update={"body_as_confirmation": True}).model_dump(mode="json")
    names = [name for name in dumped if name != "scan_reading"]                  # always in a dump
    assert dumped["body_as_confirmation"] is True and names[names.index("reader") + 1] == "body_as_confirmation"
    assert "pack_size_conversion" not in dumped
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8")) | {"body_as_confirmation": True}),
                    encoding="utf-8")
    assert load_settings(path).body_as_confirmation is True
    assert update_settings_file(path, {"body_as_confirmation": False}).body_as_confirmation is False
    assert json.loads(path.read_text(encoding="utf-8"))["body_as_confirmation"] is False
    assert update_settings_file(path, {"body_as_confirmation": True, "scan_reading": True}).body_as_confirmation is True
    assert load_settings(path).scan_reading is True


@pytest.mark.parametrize("value", ["sometimes", [True], {"on": True}, 7.5])
def test_body_as_confirmation_of_the_wrong_kind_is_refused_by_its_name(tmp_path, value):
    """The setting is a switch: a text that is no truth value, a list and an object are refused by the name of the setting, never by
    the value. A file that holds a true or a false reads, so that the refusal is the setting's own and no unknown key's."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    for good in (True, False):
        path.write_text(json.dumps(example | {"body_as_confirmation": good}), encoding="utf-8")
        assert read_settings(path).body_as_confirmation is good
    path.write_text(json.dumps(example | {"body_as_confirmation": value}), encoding="utf-8")
    with pytest.raises(SettingsInvalid) as refused:
        read_settings(path)
    assert refused.value.fields == ["body_as_confirmation"] and "sometimes" not in str(refused.value)


def test_the_manual_names_body_as_confirmation_in_the_table_of_section_3_2():
    """Section 3.2 of the manual holds a row of the table for the setting, with the default false and a meaning in words that says
    what is read (an e-mail without an attachment whose text names a held order and an item code of it), and names the setting among
    those that only the file sets, since the settings tab does not show it. The settings docstring names it too."""
    manual = Path("aid/MANUAL.md").read_text(encoding="utf-8")
    section = manual.split("### 3.2 The settings file")[1].split("### 3.3")[0]
    [row] = [line for line in section.splitlines() if line.startswith("| `body_as_confirmation` |")]
    cells = [cell.strip() for cell in row.strip("|").split("|")]
    assert cells[1] == "`false`" and len(cells[2]) > 100 and not {chr(8212), chr(8211)} & set(row)
    assert "item code" in cells[2] and "without an attachment" in cells[2] and "PDF" in cells[2]
    assert "`body_as_confirmation`" in section.split("Only the installation sets the rest:")[1].split("Set these in the file")[0]
    assert "body_as_confirmation" in Path("aid/settings.py").read_text(encoding="utf-8").split("class Settings")[0]


# --- P31, Task 14: proven_by_amounts (a price proven by its line total, and a transport charge; the reviewer's sweep of 7 December 2026) ---

def test_proven_by_amounts_is_off_by_default_and_the_example_shows_it():
    """proven_by_amounts is off by default (today's behaviour: a line that prints a line total and no unit price is "total only", and a
    transport charge that states no quantity and no unit goes to the buyer), and the example shows it with that default, among the other settings
    of P31 that work on the lines (combined_lines before it) and right after body_as_confirmation, the last of them that was there before it."""
    defaults = Settings(buyer_email="b@example.com", aid_email="a@example.com", approver_email="p@example.com",
                        cases_root=".", po_store_root=".", watched_folder=".")
    assert defaults.proven_by_amounts is False and Settings.model_fields["proven_by_amounts"].default is False
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    names = list(example)
    assert example["proven_by_amounts"] is False and names[names.index("body_as_confirmation") + 1] == "proven_by_amounts"
    assert load_settings(Path("aid/settings.example.json")).proven_by_amounts is False


def test_proven_by_amounts_is_left_out_of_a_dump_while_off_and_in_it_when_on(tmp_path):
    """While it is off the setting is left out of a dump, as the settings of P26 and the other settings of P31 are, so that the audit
    record and the freeze record of a case are what they were before the setting existed; on, it is in the dump, in its place among
    the settings, and a settings file that holds it reads back as on and is written back as off, the key staying in the file."""
    defaults = load_settings(Path("aid/settings.example.json"))
    assert "proven_by_amounts" not in defaults.model_dump(mode="json") and "proven_by_amounts" not in defaults.model_dump_json()
    dumped = defaults.model_copy(update={"proven_by_amounts": True}).model_dump(mode="json")
    names = [name for name in dumped if name != "scan_reading"]                  # always in a dump
    assert dumped["proven_by_amounts"] is True and names[names.index("reader") + 1:names.index("reader") + 3] == ["proven_by_amounts", "model"]
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(example | {"proven_by_amounts": True}, indent=2), encoding="utf-8")
    assert load_settings(path).proven_by_amounts is True
    assert update_settings_file(path, {"proven_by_amounts": False}).proven_by_amounts is False
    assert json.loads(path.read_text(encoding="utf-8")) == example


@pytest.mark.parametrize("value", ["sometimes", [True], {"on": True}, 7.5])
def test_proven_by_amounts_of_the_wrong_kind_is_refused_by_its_name(tmp_path, value):
    """The setting is a switch: a text that is no truth value, a list and an object are refused by the name of the setting, never by
    the value. A file that holds a true or a false reads, so that the refusal is the setting's own and no unknown key's."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    for good in (True, False):
        path.write_text(json.dumps(example | {"proven_by_amounts": good}), encoding="utf-8")
        assert read_settings(path).proven_by_amounts is good
    path.write_text(json.dumps(example | {"proven_by_amounts": value}), encoding="utf-8")
    with pytest.raises(SettingsInvalid) as refused:
        read_settings(path)
    assert refused.value.fields == ["proven_by_amounts"] and "sometimes" not in str(refused.value)


def test_the_manual_names_proven_by_amounts_in_the_table_of_section_3_2():
    """Section 3.2 of the manual holds a row of the table for proven_by_amounts, with the default false and a meaning in words that says
    the two things it does, when the line stays with the buyer and that the order's price is never taken for a price that differs, and
    names it among the settings that only the file sets, since the settings tab does not show it."""
    manual = Path("aid/MANUAL.md").read_text(encoding="utf-8")
    section = manual.split("### 3.2 The settings file")[1].split("### 3.3")[0]
    rows = [line for line in section.splitlines() if line.startswith("| `")]
    [row] = [line for line in rows if line.startswith("| `proven_by_amounts` |")]
    cells = [cell.strip() for cell in row.strip("|").split("|")]
    assert cells[1] == "`false`" and len(cells[2]) > 300 and not {chr(8212), chr(8211)} & set(row)
    assert "line total" in cells[2] and "transport" in cells[2] and "to the cent" in cells[2]
    assert "`proven_by_amounts`" in section.split("Only the installation sets the rest:")[1].split("Set these in the file")[0]


# --- P31, Task 12a, row 1.7: stuck_files_to_review (a file that stays as an error for three passes becomes a review item; second reading of the package) ---

def test_stuck_files_to_review_is_off_by_default_and_the_example_shows_it():
    """stuck_files_to_review is off by default (today's behaviour: a file that stays in the watched folder as an error is no review item, whatever the number of passes), and the example shows it with that default, right after proven_by_amounts, the last of the settings of P31 that stood there before it."""
    defaults = Settings(buyer_email="b@example.com", aid_email="a@example.com", approver_email="p@example.com",
                        cases_root=".", po_store_root=".", watched_folder=".")
    assert defaults.stuck_files_to_review is False and Settings.model_fields["stuck_files_to_review"].default is False
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    names = list(example)
    assert example["stuck_files_to_review"] is False and names[names.index("proven_by_amounts") + 1] == "stuck_files_to_review"
    assert load_settings(Path("aid/settings.example.json")).stuck_files_to_review is False


def test_stuck_files_to_review_is_left_out_of_a_dump_while_off_and_in_it_when_on(tmp_path):
    """While it is off the setting is left out of a dump, as the settings of P26 and the other settings of P31 are, so that the audit
    record and the freeze record of a case are what they were before the setting existed; on, it is in the dump, in its place among
    the settings, and a settings file that holds it reads back as on and is written back as off, the key staying in the file."""
    defaults = load_settings(Path("aid/settings.example.json"))
    assert "stuck_files_to_review" not in defaults.model_dump(mode="json") and "stuck_files_to_review" not in defaults.model_dump_json()
    dumped = defaults.model_copy(update={"stuck_files_to_review": True}).model_dump(mode="json")
    names = [name for name in dumped if name != "scan_reading"]                  # always in a dump
    assert dumped["stuck_files_to_review"] is True and names[names.index("reader") + 1:names.index("reader") + 3] == ["stuck_files_to_review", "model"]
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(example | {"stuck_files_to_review": True}, indent=2), encoding="utf-8")
    assert load_settings(path).stuck_files_to_review is True
    assert update_settings_file(path, {"stuck_files_to_review": False}).stuck_files_to_review is False
    assert json.loads(path.read_text(encoding="utf-8")) == example


@pytest.mark.parametrize("value", ["sometimes", [True], {"on": True}, 7.5])
def test_stuck_files_to_review_of_the_wrong_kind_is_refused_by_its_name(tmp_path, value):
    """The setting is a switch: a text that is no truth value, a list and an object are refused by the name of the setting, never by
    the value. A file that holds a true or a false reads, so that the refusal is the setting's own and no unknown key's."""
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    for good in (True, False):
        path.write_text(json.dumps(example | {"stuck_files_to_review": good}), encoding="utf-8")
        assert read_settings(path).stuck_files_to_review is good
    path.write_text(json.dumps(example | {"stuck_files_to_review": value}), encoding="utf-8")
    with pytest.raises(SettingsInvalid) as refused:
        read_settings(path)
    assert refused.value.fields == ["stuck_files_to_review"] and "sometimes" not in str(refused.value)


def test_the_manual_names_stuck_files_to_review_in_the_table_of_section_3_2():
    """Section 3.2 of the manual holds a row of the table for stuck_files_to_review, with the default false and a meaning in words that says
    what the item is, after how many passes it comes and that nothing changes while the setting is off, and names it among the settings that only the file sets, since the settings tab does not show it."""
    manual = Path("aid/MANUAL.md").read_text(encoding="utf-8")
    section = manual.split("### 3.2 The settings file")[1].split("### 3.3")[0]
    rows = [line for line in section.splitlines() if line.startswith("| `")]
    [row] = [line for line in rows if line.startswith("| `stuck_files_to_review` |")]
    cells = [cell.strip() for cell in row.strip("|").split("|")]
    assert cells[1] == "`false`" and len(cells[2]) > 200 and not {chr(8212), chr(8211)} & set(row)
    assert "three passes" in cells[2] and "review item" in cells[2] and "passes" in cells[2] and "as before" in cells[2]
    assert "`stuck_files_to_review`" in section.split("Only the installation sets the rest:")[1].split("Set these in the file")[0]


# --- standard charges (aid/charges.py): a carriage or packing line the order lacks is taken over without a question ---

def test_the_standard_charge_settings_are_off_by_default_with_a_word_list():
    """standard_charges is off, standard_charge_words holds the default words of aid/charges.py (Dutch, English, German and French) and
    standard_charge_max is none, which means always (the owner's word)."""
    from aid.charges import DEFAULT_WORDS
    defaults = load_settings(Path("aid/settings.example.json"))
    assert defaults.standard_charges is False and defaults.standard_charge_max is None
    assert tuple(defaults.standard_charge_words) == DEFAULT_WORDS and {"carriage", "vracht", "versand", "emballage"} <= set(defaults.standard_charge_words)


def test_the_standard_charge_settings_leave_a_dump_and_a_file_as_they_were_while_untouched(tmp_path):
    """Untouched, none of the three is in a dump, so that the audit record and the freeze record of a case are what they were; a changed
    one is in it, and a file that sets one reads back, and is written back to what it was when it is put back."""
    defaults = load_settings(Path("aid/settings.example.json"))
    assert not {"standard_charges", "standard_charge_words", "standard_charge_max"} & set(defaults.model_dump(mode="json"))
    assert "standard_charge" not in defaults.model_dump_json()
    changed = defaults.model_copy(update={"standard_charges": True, "standard_charge_words": ["hafen"], "standard_charge_max": Decimal("50")})
    dumped = changed.model_dump(mode="json")
    assert dumped["standard_charges"] is True and dumped["standard_charge_words"] == ["hafen"] and dumped["standard_charge_max"] == "50"
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(example | {"standard_charges": True, "standard_charge_max": "50"}), encoding="utf-8")
    assert load_settings(path).standard_charges is True and load_settings(path).standard_charge_max == Decimal("50")
    assert update_settings_file(path, {"standard_charges": False, "standard_charge_max": None}).standard_charges is False
    assert json.loads(path.read_text(encoding="utf-8")) == example | {"standard_charge_max": None}      # a key that was set stays


@pytest.mark.parametrize("name,value", [("standard_charges", "sometimes"), ("standard_charge_words", "carriage"), ("standard_charge_max", "lots"),
                                        ("standard_charge_max", "-5")])
def test_the_standard_charge_settings_of_the_wrong_kind_are_refused_by_their_name(tmp_path, name, value):
    example = json.loads(Path("aid/settings.example.json").read_text(encoding="utf-8"))
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(example | {name: value}), encoding="utf-8")
    with pytest.raises(SettingsInvalid) as refused:
        read_settings(path)
    assert refused.value.fields == [name]
