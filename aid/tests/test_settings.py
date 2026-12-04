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
