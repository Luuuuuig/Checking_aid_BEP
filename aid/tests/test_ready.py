"""Tests of "Klaar voor gebruik" (aid/review/ready.py): what is done and what is not for whoever sets the assistant up, each line with its
state and the place where it is done: one row of "Stand van de assistent" with the number of things still to do, and the page it opens."""
import html
import re
from datetime import datetime, timedelta

import pytest

from aid.review import ready
from aid.review.i18n import STRINGS
from aid.review.rail import SECTIONS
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


def drawn(values: Settings, facts: ready.Facts, state: ready.Assistant | None = None, language: str = "nl") -> tuple[str, str]:
    """The row and the page as they are drawn, with the texts of one language, as the style rules show them."""
    text = ready.html({code: ready.lines(values, state, facts, strings) for code, strings in STRINGS.items()})
    [other] = set(STRINGS) - {language}
    assert f'<span lang="{other}">' in text                                        # both stand in it: the language switch asks nothing
    row, page = re.sub(rf'<span lang="{other}">[^<]*</span>', "", text).split('<div class="ia-ready-page">')
    return row, page


def words(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def rows(text: str) -> list[tuple[str, str, str, str, str]]:
    """The rows of a part: (name, tone, what about it, how it stands, what its link opens)."""
    return [(words(name), tone, words(about), words(how), "".join(re.findall(r'data-(?:ia-go|act)="([\w-]+)"', do)))
            for tone, name, about, how, do in re.findall(r'<div class="ia-fact tone-(\w+)"><svg.*?</svg><div class="ia-fact-what"><b>(.*?)</b>'
                                                         r'(.*?)</div><div class="ia-fact-how">(.*?)</div><div class="ia-fact-do">(.*?)</div></div>', text)]


def test_a_fresh_installation_has_each_thing_to_do():
    found = ready.lines(settings(**FRESH), None, BARE, STRINGS["nl"])
    lines = by_key(found)
    assert [line.key for line in found] == ["addresses", "limit", "mailbox", "send", "read", "orders", "export", "autostart", "advised", "help"]
    for key in ("addresses", "limit", "mailbox", "send", "orders", "autostart"):
        assert lines[key].tone == "attention" and lines[key].needed, key
    assert ready.is_open(found) and ready.missing(found) >= 6


def test_a_finished_installation_says_that_all_is_done():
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
    assert unset.tone == "attention" and unset.detail == STRINGS["nl"]["ready_detail:limit"] and "nooit" in unset.detail
    assert ready.limit_text(settings(**DONE), STRINGS["nl"]) == STRINGS["nl"]["settings_limit_set"]
    assert ready.limit_text(settings(authorization_limit=None), STRINGS["en"]) == STRINGS["en"]["settings_limit_unset"]


def test_the_mailbox_line_follows_the_connection_and_what_the_runner_found():
    base = settings(**DONE)
    assert by_key(ready.lines(base, None, GOOD, STRINGS["nl"]))["mailbox"].tone == "done"
    lapsed = Mailbox("read", NOW, NOW, 0, NOW)
    broken = Mailbox("read", NOW, NOW, 0, None, MailboxError(NOW, "missing", "404"))
    assert by_key(ready.lines(base, ready.Assistant(lapsed), GOOD, STRINGS["nl"]))["mailbox"].tone == "problem"
    line = by_key(ready.lines(base, ready.Assistant(broken), GOOD, STRINGS["nl"]))["mailbox"]
    assert line.tone == "problem" and line.detail == "Sinds 10:00: de map bestaat niet meer. Is hij in Outlook verplaatst of verwijderd?"
    # it counts as a thing to do, as it did before: what the block decides did not change with its place
    assert line.needed and ready.missing(ready.lines(base, ready.Assistant(broken), GOOD, STRINGS["nl"])) == 1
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
    assert on.tone == "attention" and on.needed and on.place == "proefstand"             # the switch itself, as the sign of the bar opens it
    assert ready.is_open(ready.lines(settings(**(DONE | {"test_mode": True})), None, GOOD, nl))


def test_a_line_names_its_place_and_the_places_are_sections_of_the_tab():
    found = ready.lines(settings(**(FRESH | {"test_mode": True})), None, BARE, STRINGS["nl"])
    assert {line.place for line in found} - {""} == set(ready.PLACES)                    # "": nothing on the page does it
    assert set(ready.PLACES) - {"proefstand"} <= set(SECTIONS) and by_key(found)["read"].place == "lezen"
    # a link says the name of the place, as the list at the left has it
    assert [STRINGS["nl"][ready.PLACES[place]] for place in ("regels", "koppelingen", "lezen", "exact", "extras")] == [
        "Uw regels", "Postvak", "Documenten lezen", "Koppeling met Exact", "Extra functies"]


@pytest.mark.parametrize("language, title, todo, look", [("nl", "Klaar voor gebruik", "Nog 6 te doen", "Bekijken"),
                                                         ("en", "Ready for use", "6 still to do", "View")])
def test_the_row_counts_and_names_what_is_still_to_do_and_opens_the_page(language, title, todo, look):
    """In "Stand van de assistent" one row stands for all: how many things are still to do and which, or that all is done. It asks for
    attention and never says that something is wrong: a mailbox that fails is told by the verdict above it."""
    strings = STRINGS[language]
    row, _ = drawn(settings(**(FRESH | {"reader": "parser"})), BARE, language=language)
    names = [strings[f"ready_row:{key}"] for key in ("addresses", "limit", "mailbox", "send", "orders", "autostart")]
    assert rows(row) == [(title, "attention", ", ".join(names) + ".", todo, "ready-open")]
    assert words(re.search(r'<button type="button" class="ia-go" data-act="ready-open">(.*?)</button>', row)[1]) == look
    row, _ = drawn(settings(**DONE), GOOD, language=language)
    assert rows(row) == [(title, "done", strings["ready_all"], strings["ready_all_word"], "ready-open")]
    broken = ready.Assistant(Mailbox("read", NOW, NOW, 0, None, MailboxError(NOW, "missing", "404")))
    assert rows(drawn(settings(**DONE), GOOD, broken)[0])[0][1:4] == ("attention", "Postvak.", "Nog 1 te doen")


def test_the_page_has_what_is_to_do_then_what_may_wait_and_names_what_is_done_in_one_line():
    """The page has a way back, a heading over what is still to do with its number, one over what may wait, and what is done as one line of
    names, with the day of the last purchase order. A row links to the place where the thing is done."""
    _, page = drawn(settings(**(FRESH | {"reader": "parser"})), BARE._replace(last_po=GOOD.last_po))
    assert page.startswith('<button type="button" class="ia-back" data-act="ready-close">') and words(page).startswith("Stand van de assistentKlaar voor gebruik")
    first, second = page.split('<h3 class="ia-sub">')[1:]
    assert words(first).startswith("Nog te doen (5)") and words(second).startswith("Mag ook later")
    assert [(name, tone, place) for name, tone, _, _, place in rows(first)] == [
        ("Adressen van inkoper en fiatteur", "attention", "regels"), ("Fiatteringsgrens", "attention", "regels"), ("Postvak", "attention", "koppelingen"),
        ("Berichten versturen", "attention", "koppelingen"), ("Starten met Windows", "attention", "")]
    assert [(name, tone, place) for name, tone, _, _, place in rows(second)] == [
        ("Documenten lezen", "info", "lezen"), ("Export voor de prijslijst", "info", "exact"), ("Aanbevolen functies", "info", "extras"),
        ("Wie helpt u", "info", "ready-help")]
    assert all(about and how for _, _, about, how, _ in rows(first) + rows(second))
    assert words(second.split('<div class="ia-ready-done">')[1]) == "Klaar: Inkooporders (de laatste kwam binnen op 20-12-2026)."
    _, page = drawn(settings(**DONE), GOOD)
    assert "Nog te doen" not in words(page) and "Alles wat de assistent nodig heeft, is ingesteld." in words(page)
    assert "Fiatteringsgrens" in words(page.split('<div class="ia-ready-done">')[1]) and "5000" not in page
    # what a copilot needs is said though it is done, as before
    assert words(page).endswith(STRINGS["nl"]["ready_detail:copilot"])


def test_what_the_page_shows_is_escaped():
    line = ready.Line("addresses", "info", "<b>", "<i>detail</i>", "regels", False)
    assert "<i>" not in ready.html({language: [line] for language in STRINGS}) and "&lt;b&gt;" in ready.html({language: [line] for language in STRINGS})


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
