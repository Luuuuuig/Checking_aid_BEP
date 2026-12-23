"""Tests of the block "Klaar voor gebruik?" (aid/review/ready.py): what is done and what is not for whoever sets the assistant up, each
line with its state and the place where it is done, open while something needed is missing and one closed line when all is done."""
from datetime import datetime, timedelta

import pytest

from aid.review import ready
from aid.review.i18n import STRINGS
from aid.review.status import Mailbox, MailboxError
from aid.settings import Settings
from aid.tests.conftest import SETTINGS

NOW = datetime(2026, 12, 22, 10, 0)
FRESH = {"buyer_email": "buyer@example.com", "approver_email": "approver@example.com", "authorization_limit": None, "reader": "llm"}
DONE = {"buyer_email": "inkoop@bedrijf.example.net".replace("example.net", "nl"), "approver_email": "fiatteur@bedrijf.nl",
        "authorization_limit": "5000.00", "reader": "llm", "ms_tenant_id": "contoso.onmicrosoft.com",
        "ms_client_id": "11111111-2222-3333-4444-555555555555", "mail_folder": "AAMk=", "send_via": "microsoft", "article_columns": {"item_code": "Art"},
        "help_contact": "IT-helpdesk, 088 123 45 67", "test_mode": False}
GOOD = ready.Facts(last_po=NOW - timedelta(days=2), autostart=True, now=NOW)
BARE = ready.Facts(last_po=None, autostart=False, now=NOW)


def settings(**values) -> Settings:
    return Settings.model_validate(SETTINGS.model_dump() | values)


def by_key(found: list[ready.Line]) -> dict[str, ready.Line]:
    return {line.key: line for line in found}


def test_a_fresh_installation_has_each_thing_to_do_and_the_block_opens_itself():
    found = ready.lines(settings(**FRESH), None, BARE, STRINGS["nl"])
    lines = by_key(found)
    assert [line.key for line in found] == ["addresses", "limit", "mailbox", "send", "read", "orders", "export", "autostart", "advised", "help"]
    for key in ("addresses", "limit", "mailbox", "send", "orders", "autostart"):
        assert lines[key].tone == "attention" and lines[key].needed, key
    assert ready.is_open(found) and ready.missing(found) >= 6


def test_a_finished_installation_is_one_closed_line():
    state = ready.Facts(last_po=NOW - timedelta(days=1), autostart=True, now=NOW)
    found = ready.lines(settings(**DONE), None, state, STRINGS["nl"])
    assert all(line.tone in ("done", "info") for line in found) and not ready.is_open(found) and ready.missing(found) == 0
    assert ready.label(found, STRINGS["nl"]) == "Klaar voor gebruik? Alles is gedaan"
    assert ready.label(found, STRINGS["en"]) == "Ready for use? All done"


def test_the_label_counts_what_is_still_to_do():
    found = ready.lines(settings(**FRESH), None, BARE, STRINGS["nl"])
    assert ready.label(found, STRINGS["nl"]) == f"Klaar voor gebruik? Nog {ready.missing(found)} te doen"


@pytest.mark.parametrize("buyer, approver, done", [("a@example.com", "b@bedrijf.nl", False), ("a@bedrijf.nl", "b@example.org", False),
                                                    ("a@bedrijf.nl", "b@bedrijf.nl", True)])
def test_an_address_that_is_still_an_example_is_not_done(buyer, approver, done):
    line = by_key(ready.lines(settings(**(DONE | {"buyer_email": buyer, "approver_email": approver})), None, GOOD, STRINGS["nl"]))["addresses"]
    assert (line.tone == "done") is done and line.place == "regels"


def test_the_limit_is_told_by_its_state_and_never_by_its_amount():
    set_line = by_key(ready.lines(settings(**DONE), None, GOOD, STRINGS["nl"]))["limit"]
    assert set_line.tone == "done" and "5000" not in set_line.detail and "5000" not in set_line.word
    unset = by_key(ready.lines(settings(**(DONE | {"authorization_limit": None})), None, GOOD, STRINGS["nl"]))["limit"]
    assert unset.tone == "attention" and unset.detail == STRINGS["nl"]["settings_limit_unset"]
    assert ready.limit_text(settings(**DONE), STRINGS["nl"]) == STRINGS["nl"]["settings_limit_set"]
    assert ready.limit_text(settings(authorization_limit=None), STRINGS["en"]) == STRINGS["en"]["settings_limit_unset"]


def test_the_mailbox_line_follows_the_connection_and_what_the_runner_found():
    base = settings(**DONE)
    assert by_key(ready.lines(base, None, GOOD, STRINGS["nl"]))["mailbox"].tone == "done"
    lapsed = Mailbox("read", NOW, NOW, 0, NOW)
    broken = Mailbox("read", NOW, NOW, 0, None, MailboxError(NOW, "missing", "404"))
    assert by_key(ready.lines(base, ready.Assistant(lapsed), GOOD, STRINGS["nl"]))["mailbox"].tone == "problem"
    line = by_key(ready.lines(base, ready.Assistant(broken), GOOD, STRINGS["nl"]))["mailbox"]
    assert line.tone == "problem" and "de map bestaat niet meer" in line.detail
    none = by_key(ready.lines(settings(**(DONE | {"mail_folder": None, "send_via": "file"})), None, GOOD, STRINGS["nl"]))
    assert none["mailbox"].tone == "attention" and none["send"].tone == "attention" and "bestand" in none["send"].detail


def test_a_mailbox_that_is_chosen_and_never_connected_is_not_done():
    pending = Mailbox("pending", None, None, 0, None)
    found = by_key(ready.lines(settings(**DONE), ready.Assistant(pending), GOOD, STRINGS["nl"]))["mailbox"]
    assert found.tone == "attention" and found.detail == STRINGS["nl"]["settings_trigger_pending"]


def test_how_documents_are_read_says_in_words_what_still_stops_it():
    nl = STRINGS["nl"]
    llm = by_key(ready.lines(settings(**DONE), None, GOOD, nl))["read"]
    assert llm.tone == "done" and "licentie" in llm.detail and "toestaat" in llm.detail
    stopped = by_key(ready.lines(settings(**DONE), ready.Assistant(None, reading_problem=True), GOOD, nl))["read"]
    assert stopped.tone == "problem"
    parser = by_key(ready.lines(settings(**(DONE | {"reader": "parser"})), None, GOOD, nl))["read"]
    assert parser.tone == "info" and not parser.needed
    for reader in ("azure_openai", "foundry"):
        service = by_key(ready.lines(settings(**(DONE | {"reader": reader})), None, GOOD, nl))["read"]
        assert service.tone == "attention" and service.needed and "verzonnen" in service.detail


def test_the_purchase_orders_line_says_when_the_last_one_came_in():
    line = by_key(ready.lines(settings(**DONE), None, GOOD, STRINGS["nl"]))["orders"]
    assert line.tone == "done" and "20-12-2026" in line.detail
    none = by_key(ready.lines(settings(**DONE), None, BARE, STRINGS["nl"]))["orders"]
    assert none.tone == "attention" and none.needed


def test_the_export_the_autostart_and_the_test_mode():
    nl = STRINGS["nl"]
    assert by_key(ready.lines(settings(**(DONE | {"article_columns": {}})), None, GOOD, nl))["export"].tone == "info"
    assert by_key(ready.lines(settings(**DONE), None, GOOD, nl))["export"].tone == "done"
    assert by_key(ready.lines(settings(**DONE), None, BARE, nl))["autostart"].tone == "attention"
    unknown = by_key(ready.lines(settings(**DONE), None, GOOD._replace(autostart=None), nl))["autostart"]
    assert unknown.tone == "info" and not unknown.needed
    assert "test" not in by_key(ready.lines(settings(**DONE), None, GOOD, nl))
    on = by_key(ready.lines(settings(**(DONE | {"test_mode": True})), None, GOOD, nl))["test"]
    assert on.tone == "attention" and on.needed and on.place == "exact"
    assert ready.is_open(ready.lines(settings(**(DONE | {"test_mode": True})), None, GOOD, nl))


def test_a_line_names_its_place_and_the_places_are_sections_of_the_tab():
    found = ready.lines(settings(**(FRESH | {"test_mode": True})), None, BARE, STRINGS["nl"])
    assert {line.place for line in found} <= {"regels", "koppelingen", "exact", "assistent", "extras", ""}   # "": no button
    for language in ("nl", "en"):
        for place in ("regels", "koppelingen", "exact", "assistent", "extras"):
            assert STRINGS[language][f"ready_go:{place}"].strip()


def test_the_html_has_a_button_for_each_line_and_escapes_what_it_shows():
    found = ready.lines(settings(**FRESH), None, BARE, STRINGS["nl"])
    html = ready.html(found, STRINGS["nl"])
    assert html.count("data-ready-place=") == sum(1 for line in found if line.place) and 'data-ready-place="regels"' in html and "tone-attention" in html
    assert ready.html([ready.Line("addresses", "info", "<b>", "<i>detail</i>", "regels", False)], STRINGS["nl"]).count("<i>") == 0


def test_it_never_makes_a_web_call(monkeypatch):
    import socket

    def refuse(*args, **kwargs):
        raise OSError("no network in the tests")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    assert ready.lines(settings(**DONE), None, GOOD, STRINGS["nl"])


def test_the_facts_of_this_pc_are_looked_up_without_a_fault(tmp_path):
    (tmp_path / "po_store").mkdir()
    (tmp_path / "po_store" / "250101.json").write_text("{}", encoding="utf-8")
    facts = ready.facts(settings(po_store_root=tmp_path / "po_store"), NOW)
    assert facts.last_po is not None and facts.now == NOW
    assert ready.facts(settings(po_store_root=tmp_path / "none"), NOW).last_po is None


def test_the_advised_functions_have_one_line_that_never_counts_as_not_done():
    nl = STRINGS["nl"]
    none = by_key(ready.lines(settings(**DONE), None, GOOD, nl))["advised"]
    assert (none.place, none.needed, none.tone) == ("extras", False, "info") and none.word == "0 van 10 aan"
    some = by_key(ready.lines(settings(**DONE, safety_mode=True, scan_reading=True), None, GOOD._replace(ocr=True), nl))["advised"]
    assert some.word == "2 van 11 aan"
    found = ready.lines(settings(**DONE), None, GOOD, nl)
    assert ready.missing(found) == 0 and ready.label(found, nl) == "Klaar voor gebruik? Alles is gedaan"
