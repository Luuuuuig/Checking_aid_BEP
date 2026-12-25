"""Tests of the settings sections "Postvak" and "Documenten lezen" of the page layout of round 3 (aid/review/mail_ai.py, the pure HTML,
aid/review/view_settings.py, its rules and its script, and their layout and handlers in aid/review/page.py), and of what they read: the
permissions of a sign-in and the questions that did not go out. The list of the sections is tested in test_rail.py. Everything is made
up; no test reaches Microsoft."""
import html
import json
import re
import shutil
import subprocess
import time
from datetime import timedelta
from html.parser import HTMLParser

import msal
import pytest

from aid.case import load_case
from aid.connections.microsoft import COPILOT_SCOPES, GRAPH, MAIL_SCOPES, SIGN_IN_AGAIN, MicrosoftAccount, mail_scopes
from aid.connections.secrets import SecretStore
from aid.messaging import SentRecord, SmtpMailer, record_sent
from aid.messaging.microsoft_mailer import OUTBOX, PASSWORD_ENV, AutoMailer, MicrosoftMailer, mailer_of
from aid.review import look, mail_ai, view_rules, view_settings
from aid.review.i18n import STRINGS
from aid.review.page import _order_choices, _sending_now, build_app
from aid.settings import load_settings
from aid.tests.conftest import SETTINGS, deps
from aid.tests.css_rules import rule
from aid.tests.fakes import CLIENT_ID, TENANT_ID, USERNAME, FakeApp, FakeSession, sign_in_event
from aid.tests.test_settings_tab import FOLDER, FOLDERS, SIX, handler, settings_file, tab
from aid.tests.test_status import NOW, folder


# --- which permissions the sign-in holds ---

class CacheOnly:
    """A store with a token cache in memory."""

    def __init__(self):
        self.cache = msal.TokenCache()

    def token_cache(self):
        return self.cache


def signed_with(scopes, client_id: str = CLIENT_ID, username: str = USERNAME) -> dict:
    """What msal adds to its cache after a sign-in for these scopes, with the resource before them as Microsoft gives them back."""
    return sign_in_event(username) | {"client_id": client_id, "scope": [f"https://graph.microsoft.com/{scope}" for scope in scopes]}


def test_the_permissions_of_the_sign_in_are_read_from_the_cache_without_the_network():
    app = FakeApp()
    account = MicrosoftAccount(TENANT_ID, CLIENT_ID, CacheOnly(), app=app)
    assert account.granted() == frozenset()
    account.store.cache.add(signed_with(MAIL_SCOPES))
    assert account.granted() == {scope.lower() for scope in MAIL_SCOPES}
    account.store.cache.add(signed_with([*MAIL_SCOPES, *COPILOT_SCOPES]))
    assert account.granted() == {scope.lower() for scope in [*MAIL_SCOPES, *COPILOT_SCOPES]}
    # A sign-in through another app registration says nothing about this one.
    assert MicrosoftAccount(TENANT_ID, "00000000-0000-0000-0000-000000000009", account.store, app=app).granted() == frozenset()
    assert app.calls == []
    assert MicrosoftAccount(TENANT_ID, CLIENT_ID, Unreadable(), app=app).granted() == frozenset()


class Unreadable:
    """A store whose token cache cannot be read."""

    def token_cache(self):
        raise OSError("made up")


def test_the_time_of_the_sign_in_is_read_from_the_cache_without_the_network():
    """From it the page tells that the buyer signed in again after the assistant noted a lapse, before its next pass says so."""
    app = FakeApp()
    account = MicrosoftAccount(TENANT_ID, CLIENT_ID, CacheOnly(), app=app)
    assert account.renewed() is None
    before = int(time.time())
    account.store.cache.add(signed_with(MAIL_SCOPES))
    assert before <= account.renewed() <= time.time()
    account.store.cache.add(signed_with(MAIL_SCOPES), now=before + 500)
    assert account.renewed() == before + 500
    assert MicrosoftAccount(TENANT_ID, "00000000-0000-0000-0000-000000000009", account.store, app=app).renewed() is None
    assert MicrosoftAccount(TENANT_ID, CLIENT_ID, Unreadable(), app=app).renewed() is None
    assert app.calls == []


# --- the facts of "Postvak" in words and steps ---

def text_of(drawn: str, language: str = "nl", aloud: bool = False) -> str:
    """What the page shows of a part in a language: the other language and the shapes left out, and the words for a screen reader too,
    unless it is read `aloud`."""
    class Reader(HTMLParser):
        def __init__(self):
            super().__init__()
            self.hidden, self.out = [], []

        def handle_starttag(self, tag, attrs):
            given = dict(attrs)
            if tag in ("path", "rect", "circle", "br", "input"):
                return
            silent = "ia-sr" in given.get("class", "").split() and not aloud
            self.hidden.append(given.get("lang", language) != language or silent or "hidden" in given)
            self.out.append("" if tag == "span" else " ")

        def handle_endtag(self, tag):
            if tag not in ("path", "rect", "circle", "br", "input"):
                self.hidden.pop()
                self.out.append("" if tag == "span" else " ")

        def handle_data(self, data):
            if not any(self.hidden):
                self.out.append(data)

    reader = Reader()
    reader.feed(drawn)
    assert not reader.hidden, "an element is not closed"
    return " ".join("".join(reader.out).split())


def facts_of(drawn: str) -> dict:
    """The facts the script reads from the marker of a head."""
    return json.loads(html.unescape(re.search(r'data-facts="([^"]*)"', drawn)[1]))


LINKED = mail_ai.MailFacts(ids=(TENANT_ID, CLIENT_ID), account=USERNAME, folder="Bevestigingen", folder_id="f1",
                           reads={"nl": "Verbonden sinds 1-12.", "en": "Connected since 1-12."}, out="microsoft")
BARE = mail_ai.MailFacts(reads={"nl": "Hij werkt met de bewaakte map.", "en": "It works from the watched folder."})
MISSING, DENIED = mail_ai.Trouble("mailbox_error", "missing", "16:44"), mail_ai.Trouble("orders_error", "denied", "17:39")
FILED_ONE = f'{STRINGS["nl"]["mailview:filed_one"].format(n=1)} {STRINGS["nl"]["mailview:filed_do_one"].format(folder="")}'.strip()
WHY = {"nl": "De opslag (C:\\opslag) is van een ander.", "en": "The store (C:\\opslag) is another's."}


@pytest.mark.parametrize("facts, state, lines, link", [
    (BARE, "no_mailbox", [("info", "Hij werkt met de bewaakte map. Er gaan nu geen berichten weg: er is geen postvak gekoppeld en geen "
                                   "SMTP-server ingesteld.")], "Koppelen"),
    (LINKED, "connected", [("done", "Verbonden sinds 1-12. Berichten gaan weg via het postvak.")], "Wijzigen"),
    (LINKED._replace(pending=True), "not_connected", [("info", "Verbonden sinds 1-12. Berichten gaan weg via het postvak.")], "Wijzigen"),
    (LINKED._replace(known=False), "unknown", [("info", "Verbonden sinds 1-12. Berichten gaan weg via het postvak.")], "Wijzigen"),
    (LINKED._replace(out="none_smtp"), "connected", [
        ("done", "Verbonden sinds 1-12."), ("attention", "Er gaan nu geen berichten weg: er is geen SMTP-server ingesteld.")], "Wijzigen"),
    (LINKED._replace(lapsed=True), "lapsed", [("problem", f"Aanmelding van {USERNAME} verlopen: meld u opnieuw aan")], "Opnieuw aanmelden"),
    (LINKED._replace(account=None), "signed_out", [("problem", "De assistent kan de map niet lezen: er is niemand aangemeld.")], "Opnieuw aanmelden"),
    (BARE._replace(refused=WHY), "store", [("problem", "Aanmelden bij Microsoft kan niet: de beveiligde opslag op deze pc is geweigerd. Bij het "
                                                       "Microsoft-postvak, stap 2, staat waarom.")], "Koppelen"),
    (LINKED._replace(troubles=(MISSING,)), "not_read", [
        ("problem", "De assistent leest uw postvak niet. Sinds 16:44: de map bestaat niet meer. Is hij in Outlook verplaatst of verwijderd?")],
     "Wijzigen"),
    (LINKED._replace(orders="Verzonden", troubles=(DENIED,)), "orders_not_read", [
        ("problem", "De assistent leest de map met inkooporders niet. Verzonden, sinds 17:39: geen toegang meer tot het postvak.")], "Wijzigen"),
    (LINKED._replace(orders="Verzonden", pending=True, filed=1, troubles=(MISSING, DENIED)), "not_read", [
        ("problem", "De assistent leest uw postvak niet. Sinds 16:44: de map bestaat niet meer. Is hij in Outlook verplaatst of verwijderd?"),
        ("problem", "De assistent leest de map met inkooporders niet. Verzonden, sinds 17:39: geen toegang meer tot het postvak."),
        ("attention", FILED_ONE)], "Wijzigen"),
    (LINKED._replace(lapsed=True, troubles=(MISSING,)), "lapsed", [("problem", f"Aanmelding van {USERNAME} verlopen: meld u opnieuw aan")],
     "Opnieuw aanmelden"),
])
def test_the_head_of_postvak_says_what_stops_the_mailbox_or_how_mail_goes(facts, state, lines, link):
    """One line says how mail comes in and goes out now, or what is wrong, with the icon and the colour of its tone; the row of the
    mailbox carries the same state and the one thing to do."""
    assert mail_ai.mailbox_state(facts) == state
    assert [(tone, text_of(text)) for tone, text in mail_ai.mail_states(facts)] == lines
    drawn = mail_ai.mail_head_html(facts)
    assert [tone for tone, _ in lines] == re.findall(r'<p class="ia-state tone-(\w+)">', drawn)
    assert text_of(drawn).endswith(f" {link} Verzenden")
    assert drawn.count("data-act=") == 1 and 'data-act="view:connect"' in drawn


def test_a_question_that_did_not_go_out_waits_in_the_head_of_postvak():
    """Two kinds, each with its line: written as a file, with where it stands; and refused, with why. They stand under what stops the
    mailbox, and in the place of how mail goes when nothing does."""
    asked = BARE._replace(filed=1, outbox="cases/outbox")
    assert [(tone, text_of(text)) for tone, text in mail_ai.mail_states(asked)] == [
        ("attention", "1 vraag staat als bestand klaar en is niet verstuurd. Verstuur de vraag zelf uit cases/outbox. Kies hieronder hoe "
                      "nieuwe vragen weggaan.")]
    both_kinds = LINKED._replace(account=None, filed=4, failed=2, cause="unreachable", outbox="cases/outbox")
    lines = [(tone, text_of(text)) for tone, text in mail_ai.mail_states(both_kinds)]
    assert [tone for tone, _ in lines] == ["problem", "attention", "attention"]
    assert lines[1][1].startswith("4 vragen staan als bestand klaar en zijn niet verstuurd. Verstuur ze zelf uit cases/outbox.")
    assert lines[2][1] == f"2 vragen konden niet worden verstuurd. {STRINGS['nl']['not_sent:unreachable']}"
    for cause in (None, "a cause of an older version"):
        assert text_of(mail_ai.unsent_lines(LINKED._replace(failed=1, cause=cause))[0], "en") == "1 question could not be sent."


def test_the_steps_that_link_a_mailbox():
    """Numbers, sign-in, folder. A step is done by what the settings file and the sign-in hold; a sign-in that lapsed, a store that
    refuses, or the folders of another mailbox than the saved one open their step again."""
    assert mail_ai.mail_done(BARE) == {"app": False, "signed": False, "box": False}
    assert mail_ai.mail_done(BARE._replace(ids=(TENANT_ID, ""))) == {"app": False, "signed": False, "box": False}
    assert mail_ai.mail_done(LINKED) == {"app": True, "signed": True, "box": True}
    assert mail_ai.mail_done(LINKED._replace(lapsed=True))["signed"] is False
    assert mail_ai.mail_done(LINKED._replace(refused=WHY))["signed"] is False
    listed = LINKED._replace(listed=True, listed_for="inkoop@example.com")
    assert mail_ai.mail_done(listed)["box"] is False and mail_ai.mail_done(listed._replace(mailbox="inkoop@example.com"))["box"] is True
    app, signed, box = mail_ai.mail_lines(LINKED)
    assert text_of(signed).count(f"Aangemeld als {USERNAME}") == 1 and text_of(signed).endswith(" Wijzigen Afmelden")
    assert text_of(box, "en").endswith("The assistant reads the folder Bevestigingen Change Unlink") and 'data-act="press:unlink"' in box
    assert [re.search(r'data-step="(\w+)"', line)[1] for line in (app, signed, box)] == ["app", "signed", "box"]


def test_a_press_names_its_step_for_a_screen_reader():
    """"Wijzigen" stands in the line of every done step. In a list of the buttons, without their lines, each says which step it changes;
    what is seen of it stays the one word."""
    def presses(lines, language="nl", aloud=True):
        return [text_of(found, language, aloud) for found in re.findall(r"<button .*?</button>", "".join(lines))]
    mail, read = mail_ai.mail_lines(LINKED), mail_ai.read_lines(SIGNED)[:4]
    assert presses(mail) == ["Wijzigen (App-registratie van IT)", "Wijzigen (Aanmelden)", "Afmelden", "Wijzigen (Map kiezen)", "Loskoppelen"]
    assert presses(read, "en") == ["Change (App registration from IT)", "Change (Sign in for Copilot)", "Sign out", "Change (Connection)",
                                   "Change (Connection)"]
    assert presses(mail, aloud=False) == ["Wijzigen", "Wijzigen", "Afmelden", "Wijzigen", "Loskoppelen"]


def test_the_script_finds_the_facts_of_postvak_in_its_head():
    """The marker of the head holds the steps, the way of sending of the file, the values "Annuleren" puts back, and which save was
    answered last."""
    found = facts_of(mail_ai.mail_head_html(LINKED._replace(mailbox="inkoop@example.com", send_via="file", orders="Verzonden", orders_id="f2"),
                                            ("12.5", "box")))
    assert found["steps"] == {"connect": [["app", 1], ["signed", 1], ["box", 1]]} and found["send"] == "file"
    assert found["held"] == {"app": {".ia-f-tenant": TENANT_ID, ".ia-f-client": CLIENT_ID}, "signed": {".ia-f-mailbox": "inkoop@example.com"},
                             "box": {".ia-f-mailbox": "inkoop@example.com"}}
    assert found["folders"] == {"folder": ["Bevestigingen", "f1"], "orders": ["Verzonden", "f2"]} and found["after"] == ["12.5", "box"]


def test_nobody_has_to_sign_in_to_sign_out_or_to_unlink():
    """A sign-in that lapsed opens its step, whose line held "Afmelden": the step offers it then itself, since the account is still on this
    PC. And while nobody is signed in, the line of the folder waits, and offers "Loskoppelen" alone while the settings file holds one."""
    assert [facts_of(mail_ai.mail_head_html(facts))["lapsed"] for facts in (LINKED, LINKED._replace(lapsed=True), BARE)] == [0, 1, 0]
    assert re.search(r'<div class="ia-only is-lapsed"><button [^>]*data-act="press:sign_out">', mail_ai.mail_signed_html())
    assert '#mail-view[data-lapsed="1"] .ia-only.is-lapsed' in view_settings.CSS and "'data-lapsed', facts.lapsed ? '1' : '0'" in view_settings.JS
    assert '#mail-view[data-linked="1"] #mail-stair-box[data-state="later"] .ia-stair-back { display: inline-flex; }' in view_settings.CSS
    assert '#mail-stair-box[data-state="later"] [data-act="edit:box"] { display: none; }' in view_settings.CSS
    assert "'data-linked', facts.folders.folder[1] ? '1' : '0'" in view_settings.JS


def test_the_page_that_links_a_mailbox_says_what_it_is_for_or_what_is_wrong():
    def head(facts, language="nl"):
        return text_of(mail_ai.connect_head_html(facts), language)
    assert head(BARE).startswith("Postvak Microsoft-postvak koppelen Daarna leest de assistent zelf een map van het postvak.")
    assert STRINGS["nl"]["settings_intro"] in head(BARE) and STRINGS["en"]["settings_intro"] in head(BARE, "en")      # behind the "?"
    assert f"De assistent leest de map Bevestigingen van {USERNAME}." in head(LINKED) and "koppelen" not in head(LINKED)
    assert "De assistent leest de map" not in head(LINKED._replace(lapsed=True))
    assert "Signing in is not possible: step 2 says why." in head(BARE._replace(refused=WHY), "en")
    # a folder that cannot be read now is named without saying that the assistant reads it
    assert "Map Bevestigingen." in text_of(mail_ai.mail_head_html(LINKED._replace(account=None)))
    assert f"Map Bevestigingen van {USERNAME}." in text_of(mail_ai.mail_head_html(LINKED._replace(lapsed=True)))
    assert "Inkooporders komen uit de map Verzonden items." in text_of(mail_ai.mail_head_html(LINKED._replace(orders="Verzonden items")))


def test_the_folders_are_fetched_by_a_press():
    """Opening the page asks Microsoft nothing: a press fetches the folders, and the sign-in does so by itself."""
    assert text_of(mail_ai.folders_say_html(BARE)) == "Haal de mappen van dit postvak op. Mappen ophalen"
    assert text_of(mail_ai.folders_say_html(LINKED)).startswith("Haal de mappen van dit postvak op om een andere map te kiezen.")
    assert text_of(mail_ai.folders_say_html(LINKED._replace(listed=True))) == "De mappen van dit postvak zijn opgehaald. Mappen opnieuw ophalen"


def test_the_code_of_the_extension_with_its_copy_button():
    drawn = mail_ai.code_html("made-up<token>")
    assert '<code class="ia-code" id="mail-code">made-up&lt;token&gt;</code>' in drawn and 'data-act="copy"' in drawn
    assert text_of(drawn).count(STRINGS["nl"]["settings_extension_code_help"]) == 1
    assert "Er is nog geen code ingesteld." in text_of(mail_ai.code_html(None)) and "data-act" not in mail_ai.code_html("")


# --- the facts of "Documenten lezen" in words and steps ---

SET = {"azure_openai": {"azure_openai_endpoint": "https://made-up.openai.azure.com", "azure_openai_deployment": "m"},
       "foundry": {"foundry_resource": "", "foundry_base_url": "https://made-up.services.ai.azure.com/anthropic", "foundry_deployment": "m"}}
SIGNED = mail_ai.ReadFacts(use="llm", ids=(TENANT_ID, CLIENT_ID), account=USERNAME, copilot_signed=True)
KEYED = mail_ai.ReadFacts(use="azure_openai", fields=SET, keys=frozenset({"azure_openai", "foundry"}), test_mode=True)
LAPSED = mail_ai.Down("sign_in", None, "08:12")


@pytest.mark.parametrize("facts, state, tone, text", [
    (mail_ai.ReadFacts(), "works", "done", "De assistent leest documenten nu zonder AI."),
    (SIGNED, "works", "done", "De assistent leest documenten nu met Copilot."),
    (SIGNED._replace(down=LAPSED, waiting=3), "down", "problem",
     "Copilot werkt niet sinds 08:12: de aanmelding is verlopen. 3 zaken wachten en gaan vanzelf verder."),
    (SIGNED._replace(down=LAPSED, waiting=1), "down", "problem",
     "Copilot werkt niet sinds 08:12: de aanmelding is verlopen. 1 zaak wacht en gaat vanzelf verder."),
    (SIGNED._replace(down=LAPSED, waiting=3, mended=True), "works", "info",
     "U bent weer aangemeld. De assistent probeert de wachtende zaken bij de volgende ronde."),
    (SIGNED._replace(down=mail_ai.Down("code", "403", "08:12")), "down", "problem",
     "Copilot werkt niet sinds 08:12: Copilot gaf een fout terug (code 403)."),
    (SIGNED._replace(down=mail_ai.Down("unreachable", None, "08:12")), "down", "problem", "Copilot werkt niet sinds 08:12: Copilot is niet bereikbaar."),
    (SIGNED._replace(down=mail_ai.Down("other", None, "08:12")), "down", "problem",
     "Copilot werkt niet sinds 08:12: Copilot gaf geen bruikbaar antwoord."),
    (SIGNED._replace(copilot_signed=False), "down", "problem", "Copilot kan niet lezen: er is niemand aangemeld voor Copilot."),
    (SIGNED._replace(ids=("", "")), "down", "problem", "Copilot kan niet lezen: er is niemand aangemeld voor Copilot."),
    (SIGNED._replace(ids=("", ""), account=None, copilot_signed=False, stand_in=True), "works", "done", "De assistent leest documenten nu met Copilot."),
    (SIGNED._replace(refused=2), "refused", "attention",
     "De assistent leest documenten nu met Copilot, maar Copilot weigert documenten. Mislukt in de laatste 7 dagen: 2."),
    (SIGNED._replace(refused=0), "refused", "attention", "De assistent leest documenten nu met Copilot, maar Copilot weigert documenten."),
    (KEYED, "works", "done", "De assistent leest documenten nu met Azure OpenAI."),
    (KEYED._replace(keys=frozenset()), "no_key", "problem", "Azure OpenAI kan niet lezen: er is geen sleutel opgeslagen."),
    (KEYED._replace(waiting=1), "down", "problem",
     "Lezen met Azure OpenAI lukt nu niet: 1 zaak wacht. Controleer de verbinding en de sleutel."),
    (KEYED._replace(use="foundry", waiting=5), "down", "problem",
     "Lezen met Foundry lukt nu niet: 5 zaken wachten. Controleer de verbinding en de sleutel."),
])
def test_the_head_of_documenten_lezen_says_how_documents_are_read_or_what_is_wrong(facts, state, tone, text):
    """In red with since when, why and how many cases wait when the way in use fails; the way then says so too, and a way out stands
    beside the repair."""
    assert mail_ai.reading(facts) == state
    assert (mail_ai.read_state(facts)[0], text_of(mail_ai.read_state(facts)[1])) == (tone, text)
    drawn = mail_ai.read_head_html(facts)
    broken = state in ("down", "no_key")
    assert facts_of(drawn)["broken"] == int(broken) and text_of(drawn).count("Werkt niet") == int(broken)
    assert text_of(drawn).count("In gebruik") == int(not broken)


def steps(way: str, facts) -> str:
    return " ".join(f"{step}:{int(ok)}" for step, ok in mail_ai.read_done(way, facts).items())


def test_the_steps_of_each_way_and_which_one_opens_again():
    nothing = mail_ai.ReadFacts(fields=SET)
    assert [steps(way, nothing) for way in mail_ai.WAYS] == ["", "app:0 signed:0 swap:0", "azure_openai:0 swap:0", "foundry:0 swap:0"]
    assert steps("llm", nothing._replace(ids=(TENANT_ID, CLIENT_ID))) == "app:1 signed:0 swap:0"
    # signed in for the mailbox alone: the step for Copilot is still to do
    assert steps("llm", SIGNED._replace(use="parser", copilot_signed=False)) == "app:1 signed:0 swap:0"
    assert steps("llm", SIGNED._replace(use="parser")) == "app:1 signed:1 swap:0" and steps("llm", SIGNED) == "app:1 signed:1 swap:1"
    # a sign-in that lapsed, or that Copilot does not accept, opens the sign-in; any other failure the last step, with what to do
    assert steps("llm", SIGNED._replace(down=LAPSED)) == steps("llm", SIGNED._replace(down=mail_ai.Down("code", "401", "x"))) == "app:1 signed:0 swap:1"
    assert steps("llm", SIGNED._replace(down=LAPSED, mended=True)) == "app:1 signed:1 swap:1"
    for down in (mail_ai.Down("code", "403", "x"), mail_ai.Down("code", "400", "x"), mail_ai.Down("unreachable", None, "x"), mail_ai.Down("other", None, "x")):
        assert steps("llm", SIGNED._replace(down=down)) == "app:1 signed:1 swap:0", down
    assert steps("llm", SIGNED._replace(refused_store=WHY)) == "app:1 signed:0 swap:1"
    assert steps("llm", nothing._replace(stand_in=True)) == "app:1 signed:1 swap:0"
    assert steps("azure_openai", KEYED) == "azure_openai:1 swap:1" and steps("foundry", KEYED) == "foundry:1 swap:0"
    assert steps("azure_openai", KEYED._replace(waiting=2)) == steps("azure_openai", KEYED._replace(keys=frozenset())) == "azure_openai:0 swap:1"
    assert steps("foundry", KEYED._replace(waiting=2)) == "foundry:1 swap:0"          # the cases wait for the way in use alone
    for field in ("foundry_base_url", "foundry_deployment"):
        less = SET["foundry"] | {field: ""}
        assert steps("foundry", KEYED._replace(fields={"foundry": less})) == "foundry:0 swap:0", field


def test_what_to_do_when_copilot_fails_for_a_reason_no_sign_in_mends():
    for code, key in (("400", "400"), ("403", "403"), ("500", "other")):
        drawn = mail_ai.read_lines(SIGNED._replace(down=mail_ai.Down("code", code, "x")))[-1]
        assert STRINGS["nl"][f"copilot_hint:{key}"] in text_of(drawn), code
    for facts in (SIGNED, SIGNED._replace(down=LAPSED), SIGNED._replace(down=LAPSED, mended=True), SIGNED._replace(use="parser")):
        assert "ia-hint" not in mail_ai.read_lines(facts)[-1]


def test_the_word_of_each_way():
    def ways(facts):
        drawn = mail_ai.read_head_html(facts)
        return [text_of(re.search(rf'id="read-way-{way}".*?</b>(.*?)<small>', drawn)[1]) for way in mail_ai.WAYS]
    assert ways(mail_ai.ReadFacts()) == ["In gebruik", "Niet ingesteld", "Niet ingesteld", "Niet ingesteld"]
    assert ways(mail_ai.ReadFacts(ids=(TENANT_ID, CLIENT_ID)))[1] == "Nog aanmelden"
    assert ways(SIGNED._replace(use="parser"))[1] == "Klaar voor gebruik" and ways(SIGNED)[:2] == ["Klaar voor gebruik", "In gebruik"]
    assert ways(KEYED._replace(use="parser"))[2:] == ["Klaar voor gebruik", "Klaar voor gebruik"]
    assert ways(KEYED._replace(use="parser", test_mode=False))[2:] == ["Alleen in de proefstand", "Alleen in de proefstand"]
    assert ways(KEYED._replace(use="parser", test_mode=False, keys=frozenset()))[2:] == ["Niet ingesteld", "Niet ingesteld"]
    assert ways(SIGNED._replace(down=LAPSED))[1] == "Werkt niet"


def test_the_ways_are_one_tab_list_that_changes_nothing():
    """A press on a way shows it (data-act way:<way>) and is no save: only "Lezen met ..." and "Lezen zonder AI" make the choice."""
    drawn = mail_ai.read_head_html(SIGNED)
    assert drawn.count('role="tablist"') == 1 and drawn.count('role="tab"') == 4 and drawn.count('aria-controls="read-pane"') == 4
    assert re.findall(r'id="read-way-(\w+)" data-act="way:(\w+)"[^>]*aria-selected="(\w+)" tabindex="(-?\d)"', drawn) == [
        ("parser", "parser", "false", "-1"), ("llm", "llm", "true", "0"), ("azure_openai", "azure_openai", "false", "-1"),
        ("foundry", "foundry", "false", "-1")]
    assert "use:" not in re.sub(r'data-facts="[^"]*"', "", drawn) and "press:" not in drawn
    assert 'aria-labelledby="read-ways-name"' in drawn and "Way of reading" in drawn


def test_a_contrast_theme_of_windows_tells_the_chosen_way_a_refused_value_and_the_focus():
    """In forced colours the browser draws no shadow and gives every edge one colour, by which the page tells these three elsewhere. There
    each has an edge of 2 px, as wide as its padding gives up, and that of the focus weighs more, so that it shows on a refused value too."""
    css, forced = view_settings.CSS, "(forced-colors: active)"
    assert rule(css, '.ia-way[aria-selected="true"]', forced) == {"border-bottom-color": "Highlight"}
    refused, focus = {"padding": "6px 10px", "border": "2px solid CanvasText"}, {"padding": "6px 10px", "border": "2px solid Highlight"}
    for view, field in (("#mail-view", "textarea"), ("#read-view", "textarea"), ("#read-view", "input")):
        assert rule(css, f'{view} .ia-fields {field}[aria-invalid="true"]', forced) == refused, (view, field)
        typed = f'{field}[type="password"]' if field == "input" else field
        assert rule(css, f"{view * 2} .ia-fields {typed}:focus-visible", forced) == focus, (view, field)
    choice = ".wrap.wrap:has(> .wrap-inner"
    assert rule(css, f'#mail-connect {choice} [aria-invalid="true"])', forced)["outline"] == "2px solid CanvasText"
    assert rule(css, f"#mail-connect#mail-connect {choice}):focus-within", forced)["outline"] == "2px solid Highlight"


def test_a_number_of_it_fits_its_field_in_a_narrow_window(tmp_path, madeup_out):
    """At a zoom of 200 percent half of the row is narrower than the 36 characters of a number, or than the address of a service, of which
    the field would show the first line alone: there each field has a line of its own. The rule goes by where the fields stand."""
    _, page, _ = tab(tmp_path, madeup_out, **SIX)
    for step, names in (("mail-stair-app", ["ia-f-tenant", "ia-f-client"]), ("read-stair-app", ["ia-f-read-tenant", "ia-f-read-client"]),
                        ("read-stair-azure_openai", ["settings-azure_openai_endpoint"]), ("read-stair-foundry", ["settings-foundry_resource"])):
        for name in names:
            [field] = [block for block in page.blocks.values() if name in (getattr(block, "elem_id", None), *(getattr(block, "elem_classes", None) or []))]
            form, row, body = field.parent, field.parent.parent, field.parent.parent.parent
            assert [type(form).__name__, type(row).__name__, body.parent.elem_id] == ["Form", "Row", step] and "ia-stair-body" in body.elem_classes
    for place in ("#mail-connect", "#read-view"):
        for part in ("> *", "> .form > .block"):
            assert rule(view_settings.CSS, f"{place} .ia-stair-body > .row {part}", "(max-width: 759.98px)") == {"flex-basis": "100%"}


def test_what_stands_under_each_way():
    about = mail_ai.read_about_html(mail_ai.ReadFacts())
    assert [re.search(rf'data-for="{way}">.*?</div>', about) is not None for way in mail_ai.WAYS] == [True] * 4
    assert "De assistent leest nu zo. Er valt niets in te stellen." in text_of(about) and "use:parser" not in about
    other = mail_ai.read_about_html(SIGNED)
    assert "De assistent leest nu met Copilot." in text_of(other) and 'data-act="use:parser"' in other
    # today's whole help texts stand word for word behind the "?"
    for key in ("settings_ai_needs", "settings_ai_service_help"):
        assert html.escape(STRINGS["nl"][key]) in about and html.escape(STRINGS["en"][key]) in about
    mail_only = mail_ai.signed_say_html(SIGNED._replace(copilot_signed=False))
    assert f"{USERNAME} is aangemeld voor het postvak, nog niet voor Copilot." in text_of(mail_only)
    assert "nog niet voor Copilot" not in text_of(mail_ai.signed_say_html(SIGNED))
    assert text_of(mail_ai.signed_say_html(SIGNED._replace(refused_store=WHY))) == WHY["nl"]
    assert text_of(mail_ai.key_say_html("foundry", KEYED)) == STRINGS["nl"]["stair:key_say"]
    assert 'class="ia-state tone-attention"' in mail_ai.key_say_html("foundry", KEYED._replace(key_say={"foundry": WHY}))


def test_a_connection_saved_in_part_says_what_it_still_needs():
    """The step stays open after a save that left something out: a line names the fields. None stands there while nothing was saved yet,
    while all of it is, or while a service in use misses its key alone, since the head then says so."""
    say, facts = STRINGS["nl"]["stair:key_say"], mail_ai.ReadFacts
    no_place = SET["foundry"] | {"foundry_resource": "", "foundry_base_url": ""}
    for way, given, needs in (("azure_openai", facts(fields=SET), "Sleutel"), ("foundry", facts(fields={"foundry": no_place}), "Naam van de resource, Sleutel"),
                              ("foundry", facts(fields={"foundry": no_place}, keys=frozenset({"foundry"})), "Naam van de resource")):
        assert text_of(mail_ai.key_say_html(way, given)) == f"Nog in te vullen: {needs}."
    assert text_of(mail_ai.key_say_html("azure_openai", facts(fields=SET)), "en") == "Still to fill in: Key."
    # a key stored without protection is told as well
    given = facts(fields={"foundry": no_place}, keys=frozenset({"foundry"}), key_say={"foundry": WHY})
    assert text_of(mail_ai.key_say_html("foundry", given)) == f"Nog in te vullen: Naam van de resource. {WHY['nl']}"
    for given in (facts(), KEYED, KEYED._replace(keys=frozenset())):
        assert text_of(mail_ai.key_say_html("azure_openai", given)) == say
    # a settings file changed by hand can take the address from the service that reads: its step opens, and says what it misses
    given = KEYED._replace(use="azure_openai", fields={"azure_openai": {"azure_openai_deployment": "m"}})
    assert mail_ai.read_done("azure_openai", given)["azure_openai"] is False
    assert text_of(mail_ai.key_say_html("azure_openai", given)) == "Nog in te vullen: Endpoint van de resource."


def test_the_permissions_for_it_are_those_the_sign_in_asks_for():
    """Every permission that the sign-in for Copilot asks for, once, in two rows: those the user can consent to, and those for an
    administrator, as many of each as the sentence over them says. The press ends that sentence, and the list opens in the step, where it
    covers nothing."""
    drawn = mail_ai.scopes_html()
    assert f"</p> {drawn}</div>" in mail_ai.read_app_html()
    assert drawn.startswith('<details class="ia-scopes">') and "position" not in rule(view_settings.CSS, ".ia-scopes dl")
    own, admin = [re.findall(r"<code>([^<]+)</code>", part) for part in drawn.split("<dt>")[1:]]
    assert sorted(own + admin) == sorted(COPILOT_SCOPES) and sorted(admin) == sorted(mail_ai.ADMIN_CONSENT) and len(admin) == 4
    assert re.findall(r"Uw eigen toestemming is genoeg|Toestemming van een beheerder nodig", text_of(drawn)) == [
        "Uw eigen toestemming is genoeg", "Toestemming van een beheerder nodig"]
    assert STRINGS["nl"]["stair:app_copilot"].startswith("Voor Copilot heeft de registratie zeven Graph-machtigingen nodig, vier met")
    assert not mail_ai.COPILOT_ONLY & {scope.lower() for scope in MAIL_SCOPES}


# --- names from outside ---

def test_a_name_with_marks_is_text_everywhere():
    """An account, a mailbox, a folder and a code come from Microsoft, the settings file and the buyer: they stand as text, and in the
    data of the marker, and never as code."""
    nasty = '<b>"x"&\'</b>'
    mail = LINKED._replace(ids=(nasty, nasty), account=nasty, folder=nasty, folder_id=nasty, orders=nasty, orders_id=nasty, mailbox=nasty,
                           reads={"nl": nasty, "en": nasty}, outbox=nasty, filed=1, failed=1, cause=nasty, code=nasty)
    read = SIGNED._replace(ids=(nasty, nasty), account=nasty, copilot_signed=False, down=mail_ai.Down("code", nasty, nasty), waiting=1,
                           fields={"foundry": {"foundry_resource": nasty}}, refused_store=None, key_say={"foundry": {"nl": nasty, "en": nasty}})
    drawn = [mail_ai.mail_head_html(mail, (nasty, nasty)), mail_ai.mail_head_html(mail._replace(filed=0, failed=0)),
             mail_ai.mail_head_html(mail._replace(lapsed=True)), mail_ai.connect_head_html(mail), mail_ai.connect_head_html(mail._replace(lapsed=True)),
             mail_ai.connect_head_html(mail._replace(refused={"nl": nasty, "en": nasty})), *mail_ai.mail_lines(mail), mail_ai.folders_say_html(mail),
             mail_ai.code_html(nasty), mail_ai.read_head_html(read, (nasty,)), mail_ai.read_about_html(read), *mail_ai.read_lines(read),
             mail_ai.signed_say_html(read), mail_ai.signed_say_html(read._replace(refused_store={"nl": nasty, "en": nasty})),
             mail_ai.key_say_html("foundry", read)]
    for part in drawn:
        assert nasty not in part and '<b>"' not in part and '"x"&' not in part
        text_of(part), text_of(part, "en")                      # every element is closed
    assert facts_of(drawn[0])["held"]["app"][".ia-f-tenant"] == nasty and nasty in text_of(drawn[7]) and nasty in text_of(mail_ai.code_html(nasty))


def test_every_part_stands_in_both_languages():
    """The language switch asks the server for nothing: each part has as many Dutch as English texts, and shows the one of the page."""
    parts = [mail_ai.mail_head_html(LINKED), mail_ai.connect_head_html(BARE), *mail_ai.mail_lines(LINKED), mail_ai.folders_say_html(BARE),
             mail_ai.code_html("x"), mail_ai.send_say_html(), mail_ai.mail_app_html(), mail_ai.mail_signed_html(), mail_ai.mail_box_html(),
             mail_ai.read_head_html(SIGNED), mail_ai.read_about_html(SIGNED), *mail_ai.read_lines(SIGNED), mail_ai.signed_say_html(SIGNED),
             mail_ai.key_say_html("foundry", KEYED), mail_ai.read_app_html(), mail_ai.read_signed_html(), *map(mail_ai.service_html, mail_ai.SERVICES),
             mail_ai.swap_html()]
    for part in parts:
        assert part.startswith('<div class="ia-both">') and part.count('lang="nl"') == part.count('lang="en"') > 0
        assert text_of(part) and text_of(part, "en") and not re.search(r"[{}]", re.sub(r'data-facts="[^"]*"', "", part))
        assert "http" not in re.sub(r'data-facts="[^"]*"', "", part)


def test_the_ways_and_the_choices_are_those_of_the_settings():
    """The order side by side is that of the design; nothing of the settings is missing in it."""
    from typing import get_args

    from aid.readers import exploration
    from aid.review import rail
    from aid.settings import Settings
    assert set(mail_ai.WAYS) == set(get_args(Settings.model_fields["reader"].annotation)) and mail_ai.SERVICES == tuple(exploration.SERVICES)
    assert set(mail_ai.SEND_ORDER) == set(get_args(Settings.model_fields["send_via"].annotation))
    for facts in (SIGNED, KEYED, KEYED._replace(use="foundry")):
        mark = rail.rail_marks(mailbox="unknown", exact_set=0, exact_total=0, assistant="unknown", reader=facts.use, reading="down")["lezen"]
        for language, strings in STRINGS.items():
            assert rail.SERVICE_NAMES[facts.use] == strings[f"readview:name:{facts.use}"] and rail.mark_word(mark, strings).startswith(rail.SERVICE_NAMES[facts.use])


# --- the answers of a press ---

# What the handlers of the two sections answer while nothing was done, besides why a service, or Copilot, does not read.
REFUSALS = ("settings_ids_needed", "settings_ai_ids_needed", "settings_folder_needed", "settings_folders_first", "settings_order_same",
            "settings_order_alone", "settings_not_signed_in", "settings_lapsed", "settings_sign_in_failed", "settings_browser_timeout",
            "settings_failed", "settings_graph_failed", "settings_order_failed", "settings_store_refused", "settings_store_refused_see",
            "settings_key_refused", "settings_not_saved", "settings_buyer_refused", "settings_file_unreadable", "settings_file_fields",
            "settings_ai_failed", "settings_ai_switch_refused", "settings_ai_key_new_address", "settings_ai_key_kept",
            "settings_ai_key_still_stored")


def test_the_tone_of_every_answer_in_both_languages():
    """A press was done, asks for something, or was refused: the page tells by how the answer begins, up to its first value, so that an
    answer that nobody listed counts as a refusal, in red, and never as done."""
    class Any(dict):
        def __missing__(self, name):
            return "made-up"
    for language, strings in STRINGS.items():
        for tone, keys in mail_ai.ANSWERS.items():
            assert [key for key in keys if mail_ai.answer_tone(strings[key].format_map(Any())) != tone] == [], (language, tone)
        whys = [key for key in strings if key.startswith(("service_why:", "copilot_why:"))]
        assert [key for key in (*REFUSALS, *whys) if mail_ai.answer_tone(strings[key].format_map(Any())) != "problem"] == [], language
        assert mail_ai.answer_tone("") == mail_ai.answer_tone(None) == ""
        # the sign-in of "Postvak" fetches the folders after it: two answers in one, of which a refusal counts
        signed, failed = strings["settings_folders_loaded"].format_map(Any()), strings["settings_graph_failed"].format_map(Any())
        assert mail_ai.answer_tone(f"{signed}\n\n{failed}") == "problem"
        assert mail_ai.step_did("signed", signed) and mail_ai.step_did("signed", failed) and not mail_ai.step_did("box", failed)
        assert not mail_ai.step_did("signed", strings["settings_sign_in_failed"].format(code="AADSTS50105"))
    # the script compares the text that stands on the page: a start that holds a mark of the text would never be found there
    assert not [start for starts in mail_ai.answer_starts().values() for start in starts if len(start) < 5 or set(start) & set("*_`[<")]


# --- what sending comes to ---

@pytest.mark.parametrize("send_via, folder, server, password, signed, out", [
    ("file", True, True, True, True, "file"),
    ("microsoft", False, False, False, True, "microsoft"),
    ("microsoft", True, True, True, False, "none_microsoft"),
    ("auto", True, False, False, True, "microsoft"),
    ("auto", True, True, True, True, "microsoft"),
    ("auto", False, False, False, True, "none_auto"),                 # signed in, and no folder chosen
    ("auto", True, False, False, False, "none_auto"),
    ("auto", True, True, True, False, "smtp"),
    ("auto", False, True, False, False, "none_password"),
    ("smtp", False, False, True, True, "none_smtp"),
    ("smtp", False, True, True, True, "smtp"),
    ("smtp", True, True, False, True, "none_password"),
])
def test_what_the_way_of_sending_comes_to_now(tmp_path, send_via, folder, server, password, signed, out):
    """The head of "Postvak" says how a message would leave now, or why none does: what mailer_of and its mailer would do with it."""
    values = {"send_via": send_via, "cases_root": tmp_path, "test_mode": False, "ms_tenant_id": TENANT_ID, "ms_client_id": CLIENT_ID,
              "mail_folder": FOLDER if folder else None, "smtp_host": "smtp.example.com" if server else None, "smtp_user": "aid" if server else None}
    settings, environ = SETTINGS.model_copy(update=values), {PASSWORD_ENV: "x"} if password else {}
    assert _sending_now(settings, environ, signed) == out in mail_ai.OUT
    assert STRINGS["nl"][f"mailview:out:{out}"] and STRINGS["en"][f"mailview:out:{out}"]
    app = FakeApp(accounts=[USERNAME] if signed else [])
    store = SecretStore(tmp_path / "secrets")
    mailer = mailer_of(settings, environ, lambda: MicrosoftAccount(TENANT_ID, CLIENT_ID, store, app=app.bind(store.token_cache())))
    mailer = mailer.current() if isinstance(mailer, AutoMailer) else mailer
    named_so = "microsoft" if isinstance(mailer, MicrosoftMailer) else "smtp" if isinstance(mailer, SmtpMailer) else "file"
    assert named_so == {"none_microsoft": "microsoft", "none_auto": "file", "none_smtp": "file", "none_password": "file"}.get(out, out)
    if named_so == "file":                                            # a mailer that sends nothing is marked with why
        assert (mailer.unrouted is None) == (out == "file") and (mailer.unrouted == "no_password") == (out == "none_password")


# --- the two sections on the page ---

def named(block) -> str:
    """A component by its elem_id, else by the class by which the script finds it, else by its kind."""
    return block.elem_id or next((name for name in block.elem_classes or [] if name.startswith(("ia-f-", "ia-c-", "ia-reader"))), type(block).__name__)


def given_by(page, name: str, *given) -> dict:
    """What a handler of the page gives, by the names of its outputs."""
    [one] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
    found = one.fn(*given)
    return dict(zip([named(block) for block in one.outputs], found if len(one.outputs) > 1 else [found]))


def untouched(part) -> bool:
    return isinstance(part, dict) and set(part) == {"__type__"}


def test_the_page_tells_both_sections_from_the_files_of_this_pc(tmp_path, madeup_out):
    """The parts are drawn after the page's load, from the settings file, the token cache and the files of the assistant, and Microsoft
    is asked nothing. Later only what changed is drawn again, so that nothing the buyer looks at is disturbed."""
    app = FakeApp(accounts=[USERNAME])
    path, page, _ = tab(tmp_path, madeup_out, app=app, **SIX)
    calls = list(app.calls)
    drawn = given_by(page, "mail_reading_opened", {"mailbox": "", "folders": {FOLDER: "Orderbevestigingen"}})
    assert list(drawn) == ["mail-head", "mail-connect-head", "mail-line-app", "mail-line-signed", "mail-line-box", "mail-folders-say", "mail-code-part",
                           "read-head", "read-about", "read-line-app", "read-line-signed", "read-line-azure_openai", "read-line-foundry", "read-line-swap",
                           "read-signed-say", "read-key-azure_openai", "read-key-foundry", "ia-reader-choice", "State"]
    head = facts_of(drawn["mail-head"])
    assert head["held"]["app"] == {".ia-f-tenant": TENANT_ID, ".ia-f-client": CLIENT_ID} and head["folders"]["folder"] == ["Orderbevestigingen", FOLDER]
    assert (head["listed"], head["store"], head["after"][1]) == (0, 0, "") and "Orderbevestigingen" in text_of(drawn["mail-head"])
    assert "De assistent leest documenten nu zonder AI." in text_of(drawn["read-head"]) and drawn["ia-reader-choice"] == "parser"
    seen = drawn["State"]
    assert all(untouched(part) for part in given_by(page, "mail_reading_followed", {"mailbox": "", "folders": {FOLDER: "x"}}, seen).values())
    held = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(held | {"send_via": "file"}), encoding="utf-8")
    after = given_by(page, "mail_reading_followed", {"mailbox": "", "folders": {FOLDER: "x"}}, seen)
    assert [name for name, part in after.items() if not untouched(part)] == ["mail-head", "State"]
    assert facts_of(after["mail-head"])["send"] == "file" and facts_of(after["mail-head"])["after"] == head["after"]
    # folders of a mailbox that were fetched here open the choice of a folder, until it is saved
    listed = given_by(page, "mail_reading_followed", {"mailbox": "inkoop@example.com", "folders": {"AAMkOther=": "Anders"}}, after["State"])
    assert facts_of(listed["mail-head"])["listed"] == 1 and dict(facts_of(listed["mail-head"])["steps"]["connect"])["box"] == 0
    assert app.calls == calls


def test_a_refused_store_is_named_with_its_folders_as_they_are(tmp_path, madeup_out):
    """The sentence names two folders. "Postvak" shows it as Markdown, which wants a backslash before every mark; "Documenten lezen" draws
    it as HTML, where such a backslash would stand in the folder's name."""
    _, page, _ = tab(tmp_path, madeup_out, test_mode=True, **SIX)
    (tmp_path / ".git").mkdir()
    drawn = given_by(page, "mail_reading_opened", None)
    folders = {"store": str((tmp_path / "default-secrets").resolve()), "work_tree": str(tmp_path.resolve())}
    for language, strings in STRINGS.items():
        for part, key in (("read-signed-say", "settings_store_refused_git"), ("read-key-azure_openai", "settings_key_refused_git"),
                          ("read-key-foundry", "settings_key_refused_git")):
            assert strings[key].format(**folders) in text_of(drawn[part], language), (language, part)


def asked_of(root, po_number: str, minute: int, record: str, **more) -> str:
    """A made-up case with a question about its line 1 that the result records as `record`; gives the case's id."""
    about = {"po_line_ids": "1", "doc_line_ids": "1", "field": "quantity", "po_value": "10", "doc_value": "12"}
    at = NOW - timedelta(hours=1, minutes=minute)
    message = {"rule_id": "R06", "template": "quantity_unit", "items": [about], "finding_ids": ["F1"], "status": record, "timestamp": at.isoformat()}
    return folder(root, po_number, at, "waiting", messages=[message | more]).name


def test_the_questions_that_did_not_go_out_are_told_in_postvak_and_in_the_list(tmp_path, madeup_out):
    """A question that was written as a file, and one that could not be sent: each has its line in the head of "Postvak", the last with
    its cause, and the list counts both, until their cases end."""
    path, page, _ = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), **SIX)
    root = load_settings(path).cases_root
    words = next(f.fn for f in page.fns.values() if getattr(f.fn, "__name__", "") == "rail_filled")       # of the list
    assert "niet verstuurd" not in text_of(given_by(page, "mail_reading_opened", None)["mail-head"]) + words("nl")[0]
    filed = asked_of(root, "250101", 1, "sent")
    record_sent(load_case(root, filed), SentRecord(message_id="m1", to=["supplier@example.com"], subject="Vraag", sent_at=NOW.isoformat(),
                                                   template="quantity_unit"))
    (root / OUTBOX).mkdir()
    (root / OUTBOX / "m1.eml").write_text("Subject: Vraag\n\nmade up\n", encoding="utf-8")
    failed = asked_of(root, "250102", 2, "not sent (mailer failed)", cause="unreachable")
    head = text_of(given_by(page, "mail_reading_opened", None)["mail-head"])
    assert "1 vraag staat als bestand klaar" in head and "1 vraag kon niet worden verstuurd" in head
    assert "2 vragen niet verstuurd" in words("nl")[0]
    for case_id in (filed, failed):
        shutil.rmtree(root / case_id)
    assert "niet verstuurd" not in text_of(given_by(page, "mail_reading_opened", None)["mail-head"]) + words("nl")[0]


def test_a_sign_in_after_the_lapse_asks_nobody_to_sign_in_again(tmp_path, madeup_out):
    """The assistant notes that the sign-in lapsed at its pass, and takes the note back at the next one. In between, a newer sign-in in
    the token cache tells the page that the buyer did his part: no red line, for the mailbox and for Copilot."""
    path = settings_file(tmp_path, reader="llm", **SIX)
    d = deps(tmp_path, madeup_out).model_copy(update={"settings": load_settings(path)})
    root = d.settings.cases_root
    root.mkdir(parents=True, exist_ok=True)
    since = "2026-11-12T08:15:00"
    (root / "digest_state.json").write_text(json.dumps({"last_sent": None, "reported": [], "skipped": [], "mailbox_lapsed": {"since": since, "logged": since},
                                                        "copilot": {"since": since, "error": f"no Microsoft account is signed in: {SIGN_IN_AGAIN}", "waiting": 0}}), encoding="utf-8")
    at = (root / "digest_state.json").stat().st_mtime
    store = SecretStore(tmp_path / "secrets")
    page = build_app(d, settings_file=path, account_factory=lambda tenant, client: MicrosoftAccount(tenant, client, store), session=FakeSession())
    head = given_by(page, "mail_reading_opened", None)["mail-head"]          # after "Afmelden" there is no account whose sign-in lapsed
    assert "De assistent kan de map niet lezen: er is niemand aangemeld." in text_of(head) and facts_of(head)["lapsed"] == 0
    cache = store.token_cache()
    cache.add(signed_with([*MAIL_SCOPES, *COPILOT_SCOPES]), now=int(at) - 3600)
    drawn = given_by(page, "mail_reading_opened", None)
    assert "verlopen: meld u opnieuw aan" in text_of(drawn["mail-head"]) and "Copilot werkt niet sinds" in text_of(drawn["read-head"])
    assert facts_of(drawn["read-head"])["steps"]["llm"] == [["app", 1], ["signed", 0], ["swap", 1]] and facts_of(drawn["read-head"])["broken"] == 1
    cache.add(signed_with([*MAIL_SCOPES, *COPILOT_SCOPES]), now=int(at) + 60)
    drawn = given_by(page, "mail_reading_opened", None)
    assert "verlopen" not in text_of(drawn["mail-head"]) and facts_of(drawn["read-head"])["broken"] == 0
    assert "U bent weer aangemeld." in text_of(drawn["read-head"])
    assert facts_of(drawn["read-head"])["steps"]["llm"] == [["app", 1], ["signed", 1], ["swap", 1]]


def pressed_names(drawn: str) -> list[str]:
    return re.findall(r'data-act="press:(\w+)"', drawn)


def drawn_parts() -> list[str]:
    """Every part of the two sections, in each state that shows other presses."""
    listed = LINKED._replace(listed=True)
    return [part for facts in (BARE, LINKED, listed) for part in mail_ai.mail_parts(facts)] + [
        part for facts in (mail_ai.ReadFacts(), SIGNED, KEYED) for part in mail_ai.read_parts(facts)] + [
        mail_ai.send_say_html(), mail_ai.mail_app_html(), mail_ai.mail_signed_html(), mail_ai.mail_box_html(), mail_ai.read_app_html(),
        mail_ai.read_signed_html(), mail_ai.swap_html(), *map(mail_ai.service_html, mail_ai.SERVICES)]


def test_every_press_of_the_two_sections_finds_its_hidden_button(tmp_path, madeup_out):
    """A press on the page presses the hidden button of the class ia-c-<name>, which its one handler answers in the answer line where the
    script looks for it. A press that names no button would do nothing, without a word."""
    _, page, _ = tab(tmp_path, madeup_out, **SIX)
    names = {name for part in drawn_parts() for name in pressed_names(part)} | {"folders_back"}          # which "Annuleren" presses
    buttons = {}
    for block in page.blocks.values():
        for one in getattr(block, "elem_classes", None) or []:
            if one.startswith("ia-c-"):
                assert one not in buttons, one
                buttons[one] = block
    assert set(buttons) == {f"ia-c-{name}" for name in names}
    clicked = {name: [f for f in page.fns.values() if (buttons[f"ia-c-{name}"]._id, "click") in f.targets] for name in names}
    assert {name: [f.fn.__name__ for f in found] for name, found in clicked.items()} == {
        "sign_in": ["sign_in_browser"], "sign_code": ["sign_in_code"], "sign_out": ["sign_out"], "folders": ["load_folders"],
        "mail_test": ["check_connection"], "mail_save": ["save_settings"], "mail_ids": ["mail_ids_saved"], "send_save": ["sending_saved"],
        "unlink": ["mailbox_unlinked"], "folders_back": ["folders_put_back"], "copilot": ["sign_in_copilot"],
        "copilot_code": ["sign_in_copilot_code"], "copilot_test": ["test_copilot"], "read_sign_out": ["read_signed_out"], "read_ids": ["read_ids_saved"],
        "azure_openai_save": ["save_azure_openai"], "azure_openai_remove": ["remove_azure_openai_key"], "foundry_save": ["save_foundry"],
        "foundry_remove": ["remove_foundry_key"]}
    answers = dict(re.findall(r"(\w+): '([^']+)'", view_settings.JS.partition("const settingsAnswer = {")[2].partition("};")[0]))
    assert answers.pop("use") == "#settings-reader-note" and set(answers) == names - {"folders_back"}
    for name, place in answers.items():
        [event] = clicked[name]
        places = [f"#{block.elem_id}" for block in event.outputs if block.elem_id] + [
            f".{one}" for block in event.outputs for one in getattr(block, "elem_classes", None) or []]
        assert place in places or (place == "#mail-stair-box > .answer:not(#settings-folder-note)" and ".answer" in places), (name, places)
    uses = {way for part in drawn_parts() for way in re.findall(r'data-act="use:(\w+)"', part)}
    [choice] = [block for block in page.blocks.values() if "ia-reader-choice" in (getattr(block, "elem_classes", None) or [])]
    assert uses == set(mail_ai.WAYS) == {value for _, value in choice.choices}


def test_the_mark_of_an_answer_names_the_press_it_answers(tmp_path, madeup_out):
    """A press can be made while an earlier one still runs. The script then ends the busy state of the press that the mark names, and shows
    its answer again when it says the same as before, so that the answer of the earlier press never stands for the later one."""
    _, page, _ = tab(tmp_path, madeup_out, **SIX)
    marks = {}
    for one in page.fns.values():
        if re.fullmatch(r"(mail|read)_\w+_answered", getattr(one.fn, "__name__", "")):
            pressed = page.fns[one.trigger_after]
            while pressed.trigger_after is not None:                  # the choice of the reader is answered after the line of what reads
                pressed = page.fns[pressed.trigger_after]
            [(block, _)] = pressed.targets
            press = next(name.removeprefix("ia-c-") for name in page.blocks[block].elem_classes if name.startswith(("ia-c-", "ia-reader-choice")))
            drawn = one.fn("", {}, {})
            marks[press] = facts_of(drawn[0 if one.fn.__name__.startswith("mail") else 7])["after"][2]
    assert marks.pop("ia-reader-choice") == "use" and len(marks) == 19 and all(mark == press for press, mark in marks.items())


def test_every_step_that_a_press_opens_or_closes_stands_on_the_page(tmp_path, madeup_out):
    """"Wijzigen" and "Annuleren" name a step, which the script finds by its elem_id, as it does with the steps of the marker."""
    _, page, _ = tab(tmp_path, madeup_out, **SIX)
    ids = {getattr(block, "elem_id", None) for block in page.blocks.values()}
    for section, head in (("mail", mail_ai.mail_head_html(LINKED)), ("read", mail_ai.read_head_html(SIGNED))):
        steps_of = {step for way in facts_of(head)["steps"].values() for step, _ in way}
        assert {f"{section}-{part}-{step}" for part in ("stair", "line") for step in steps_of} <= ids
    named_steps = {(what, step) for part in drawn_parts() for what, step in re.findall(r'data-act="(edit|cancel):(\w+)"', part)}
    assert named_steps == {(what, step) for what in ("edit", "cancel") for step in ("app", "signed", "box", *mail_ai.SERVICES)}


def test_the_script_writes_the_words_that_the_page_gives_its_fields(tmp_path, madeup_out):
    """At a press on the language the script writes the names of the sections and the words of the fields at once, and their own handlers
    follow seconds later: both must say the same, and every field the script names must stand on the page."""
    _, page, _ = tab(tmp_path, madeup_out, **SIX)
    blocks = list(page.blocks.values())
    words = view_settings._words()
    sections = {block.id: block.label for block in blocks if type(block).__name__ == "Tab" and block.id in view_settings.SECTION_NAMES}
    assert sections == {section: text["nl"] for section, text in words["names"].items()}

    def found(place: str):
        name = place.split()[0]
        [block] = [block for block in blocks if (f"#{getattr(block, 'elem_id', None)}" == name if name.startswith("#")
                                                  else name[1:] in (getattr(block, "elem_classes", None) or []))]
        return block
    for place, text in words["parts"]:
        block = found(place)
        if ".info-text" in place:
            assert block.info == text["nl"], place
        elif 'value="' in place:
            assert dict((value, name) for name, value in block.choices)[re.search(r'value="([\w-]+)"', place)[1]] == text["nl"], place
        else:
            assert (block.value if type(block).__name__ in ("Button", "Markdown") else block.label) == text["nl"], place
    for place, text in words["empty"]:
        assert found(place) if place.startswith(".ia-f-folder") else found(place).placeholder == text["nl"], place
    for place, choices in words["chosen"]:                                       # a choice as its field shows it
        listed = [block for block in [found(place), *getattr(found(place), "children", [])] if type(block).__name__ in ("Dropdown", "Form")]
        listed = [one for block in listed for one in ([block] if type(block).__name__ == "Dropdown" else block.children)]
        assert listed and all({choice["nl"] for choice in choices} <= {name for name, _ in block.choices} for block in listed), place
    for place, one, many in words["counted"]:
        assert found(place).value == one["nl"] and all(text.count("{n}") == 1 for text in many.values()), place
    for place in words["keys"].values():
        found(place)
    # "Postvak opslaan" asks for a folder only while none of the two is chosen, which the script tells by these words of the empty choice
    assert words["none"] == [_order_choices(strings, {})[0][0] for strings in STRINGS.values()] and found(".ia-f-orders").choices[0][0] == words["none"][0]


def test_a_part_that_is_made_after_the_press_on_the_language_is_named_too():
    """The page library makes a section when it is first opened, in the language that the page started in: after EN on "Beoordelen" the names
    of the looks stayed Dutch until the next press on the language, and the choices of the digest until the server had filled them."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    [watched] = re.findall(r"  const settingsWatched = .*?\n  };\n", view_settings.JS, re.S)
    script = """
class Element { constructor(own) { this.own = own; } closest() { return this.own ? this : null; } matches() { return this.own; } querySelector() { return null; } }
const said = []; let seen = null;
global.MutationObserver = class { constructor(call) { seen = call; } observe() {} };
const settingsDrawn = () => said.push('drawn'), settingsNamed = () => said.push('named');
""" + watched + """
settingsWatched(new Element(false)); said.length = 0;
const change = (own, ...addedNodes) => ({ target: new Element(own), addedNodes });
seen([change(false, new Element(false))]); seen([change(false)]); seen([change(false, { text: true })]); seen([change(true)]); seen([change(true), change(false, new Element(false))]);
process.stdout.write(JSON.stringify(said));
"""
    done = subprocess.run([node, "-e", script], capture_output=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == ["named", "drawn", "drawn"]              # and nothing at a text that changed, or it would call itself
    assert {"#look-choice .info-text", "#settings-digest" + view_rules.CHOICE.format("daily")} <= view_rules.WORDS.keys()


def test_words_of_more_than_one_line_go_to_the_line_that_each_has():
    """The page library breaks a help of two lines in two pieces of text, once it was drawn anew. The whole help in the first piece said its
    second line twice under the field of the free days."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    [written] = re.findall(r"  const settingsText = .*?\n  };\n", view_settings.JS, re.S)
    script = "const Node = { TEXT_NODE: 3 };\n" + written + """
const drawn = (...texts) => ({ childNodes: texts.map((text) => ({ nodeType: text === null ? 1 : 3, nodeValue: text })) });
const cases = [[drawn('Een', null, 'twee'), 'One\\ntwo'], [drawn('Een\\ntwee'), 'One\\ntwo'], [drawn(' ', 'Naam', null), 'Name'], [drawn('Naam', null, '(3)'), 'Name']];
process.stdout.write(JSON.stringify(cases.map(([element, words]) => { settingsText(element, words); return element.childNodes.map((one) => one.nodeValue); })));
"""
    done = subprocess.run([node, "-e", script], capture_output=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [["One", None, "two"], ["One\ntwo"], [" ", "Name", None], ["Name", None, "(3)"]]


def test_the_headings_of_the_two_sections_stand_in_their_order(tmp_path, madeup_out):
    """One h2, the name of the section or of the page that links a mailbox, and an h3 for each part under it."""
    def headings(*parts):
        return [(level, text_of(text)) for part in parts for level, text in re.findall(r"<h(\d)[^>]*>(.*?)</h\1>", part)]
    mail, read = mail_ai.mail_parts(LINKED), mail_ai.read_parts(SIGNED)
    assert headings(mail[0], mail[-1]) == [("2", "Postvak"), ("3", "Binnenkomen"), ("3", "Verzenden"), ("3", "Uitbreiding in de browser")]
    assert headings(mail[1]) == [("2", "Microsoft-postvak")] and headings(mail_ai.connect_head_html(BARE)) == [("2", "Microsoft-postvak koppelen")]
    assert headings(*read) == [("2", "Documenten lezen"), ("3", "Zonder AI"), ("3", "Copilot"), ("3", "Azure OpenAI"), ("3", "Foundry")]
    assert not headings(*mail[2:-1])
    _, page, _ = tab(tmp_path, madeup_out, **SIX)
    order = [block.elem_id for block in page.blocks.values() if getattr(block, "elem_id", None)]
    places = [order.index(name) for name in ("mail-head", "mail-send-say", "mail-code-part", "mail-connect-head", "mail-line-app", "mail-line-signed",
                                             "mail-line-box", "read-head", "read-about", "read-line-app", "read-line-swap")]
    assert places == sorted(places)


def test_each_step_has_one_filled_button():
    """At most one step is open, so that a screen shows one filled button: what the buyer does next."""
    filled = {name: re.findall(r'class="ia-btn is-primary"[^>]*data-act="([^"]+)"', part) for name, part in {
        "send": mail_ai.send_say_html(), "app": mail_ai.mail_app_html(), "signed": mail_ai.mail_signed_html(), "box": mail_ai.mail_box_html(),
        "read_app": mail_ai.read_app_html(), "read_signed": mail_ai.read_signed_html(), "azure_openai": mail_ai.service_html("azure_openai"),
        "foundry": mail_ai.service_html("foundry"), "swap": mail_ai.swap_html(), "folders": mail_ai.folders_say_html(LINKED),
        "folders_first": mail_ai.folders_say_html(BARE), "listed": mail_ai.folders_say_html(LINKED._replace(listed=True)),
        "none": mail_ai.read_about_html(SIGNED), "head": mail_ai.mail_head_html(BARE) + mail_ai.connect_head_html(BARE) + mail_ai.read_head_html(SIGNED),
        "lines": "".join(mail_ai.mail_lines(LINKED) + mail_ai.read_lines(SIGNED))}.items()}
    assert filled == {"send": ["press:send_save"], "app": ["press:mail_ids"], "signed": ["press:sign_in"], "box": ["press:mail_save"],
                      "read_app": ["press:read_ids"], "read_signed": ["press:copilot"], "azure_openai": ["press:azure_openai_save"],
                      "foundry": ["press:foundry_save"], "swap": ["use:llm", "use:azure_openai", "use:foundry"],     # of which its own way shows
                      "folders": [], "folders_first": ["press:folders"], "listed": [], "none": ["use:parser"], "head": [], "lines": []}
    # until the folders are fetched for the first time, the fields and "Postvak opslaan" wait
    assert '#mail-view[data-first="1"] #mail-stair-box .row, #mail-view[data-first="1"] #mail-box-say { display: none; }' in view_settings.CSS


def test_the_tick_that_lets_a_template_go_first_stands_in_the_last_step(tmp_path, madeup_out):
    """With its short line under it and its whole help behind the "?" beside it."""
    _, page, _ = tab(tmp_path, madeup_out, **SIX)
    [tick] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "settings-template-first"]
    nl = STRINGS["nl"]
    assert (tick.label, tick.info) == (nl["settings_template_first"], nl["stair:first_say"]) and "ia-tick" in tick.elem_classes
    row = tick.parent if "ia-tick-row" in (tick.parent.elem_classes or []) else tick.parent.parent
    assert "ia-tick-row" in row.elem_classes and [block.elem_id for block in row.children if block.elem_id] == ["read-first-help"]
    step = row
    while step.elem_id is None:
        step = step.parent
    assert step.elem_id == "read-stair-swap"
    assert html.escape(nl["settings_template_first_help"]) in mail_ai.first_help_html()


# --- what has a save of its own ---

def saved_file(path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", ["mail_ids_saved", "read_ids_saved"])
def test_the_two_numbers_are_saved_alone(tmp_path, madeup_out, name):
    """"Nummers opslaan" writes the two numbers and nothing else, both or neither; anything else is refused and writes nothing. With nothing
    typed while none are stored it said "Opgeslagen" with a green sign; it asks for both numbers now, as it does for one of the two
    alone, and emptying the numbers that are stored still saves. What was saved then stands in the fields of both sections: "Aanmelden voor Copilot" signs in with those of "Postvak"."""
    path, page, _ = tab(tmp_path, madeup_out, mailbox="inkoop@example.com", send_via="file")
    before = saved_file(path)
    [saving] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
    assert [box.elem_classes[0] for box in saving.outputs[1:]] == ["ia-f-tenant", "ia-f-client", "ia-f-read-tenant", "ia-f-read-client"]
    save = saving.fn
    for tenant, client, asks in ((TENANT_ID, "", "first"), ("", CLIENT_ID, "first"), ("", None, "first"), ("  ", "", "first"),
                                 ("not a number", CLIENT_ID, "needed"), (TENANT_ID, "not a number", "needed")):
        for language, strings in STRINGS.items():
            answer, *fields = save(tenant, client, language)
            assert answer == strings[f"settings_ids_{asks}"] and all(map(untouched, fields)) and saved_file(path) == before
            assert mail_ai.answer_tone(answer) == "problem"
    assert STRINGS["nl"]["settings_ids_first"] == "Vul eerst beide nummers in." and STRINGS["en"]["settings_ids_first"] == "Fill in both numbers first."
    assert save(f" {TENANT_ID} ", f"{CLIENT_ID}\n", "en") == (STRINGS["en"]["settings_buyer_saved"], *[TENANT_ID, CLIENT_ID] * 2)
    assert saved_file(path) == before | {"ms_tenant_id": TENANT_ID, "ms_client_id": CLIENT_ID}
    drawn = given_by(page, "mail_app_answered" if name == "mail_ids_saved" else "read_app_answered", STRINGS["en"]["settings_buyer_saved"], {}, {})
    head = facts_of(drawn["mail-head" if name == "mail_ids_saved" else "read-head"])
    assert head["after"][1] == "app" and dict(head["steps"].get("connect") or head["steps"]["llm"])["app"] == 1
    assert save("", None, "nl") == (STRINGS["nl"]["settings_buyer_saved"], *[""] * 4)
    assert saved_file(path)["ms_tenant_id"] is None and saved_file(path)["ms_client_id"] is None
    assert save("", "", "nl")[0] == STRINGS["nl"]["settings_ids_first"]                  # and now none are stored
    path.write_text("{", encoding="utf-8")
    answer, *fields = save(TENANT_ID, CLIENT_ID, "nl")
    assert mail_ai.answer_tone(answer) == "problem" and all(map(untouched, fields)) and path.read_text(encoding="utf-8") == "{"


def test_the_way_of_sending_is_saved_alone(tmp_path, madeup_out):
    path, page, _ = tab(tmp_path, madeup_out, **SIX)
    before = saved_file(path)
    assert handler(page, "sending_saved")("file", "nl") == STRINGS["nl"]["settings_buyer_saved"]
    assert saved_file(path) == before | {"send_via": "file"}
    path.write_text("{", encoding="utf-8")
    assert mail_ai.answer_tone(handler(page, "sending_saved")("auto", "nl")) == "problem" and path.read_text(encoding="utf-8") == "{"


def test_unlinking_takes_the_folders_out_and_leaves_the_sign_in(tmp_path, madeup_out):
    """"Loskoppelen": the assistant reads the watched folder alone from its next pass, forgets what it kept of the connection, and stays
    signed in; the numbers and the mailbox stay in the settings file for a next time."""
    app = FakeApp(accounts=[USERNAME])
    path, page, _ = tab(tmp_path, madeup_out, app=app, **SIX | {"mailbox": "inkoop@example.com", "order_folder": "AAMkOrders=", "order_folder_name": "Verzonden"})
    before, root = saved_file(path), load_settings(path).cases_root
    root.mkdir(parents=True, exist_ok=True)
    (root / "mailbox_state.json").write_text("{}", encoding="utf-8")
    answer, folder, orders = handler(page, "mailbox_unlinked")("nl")
    assert answer == STRINGS["nl"]["stair:unlinked"] and folder["value"] is None and orders["value"] == ""
    assert saved_file(path) == before | {"mail_folder": None, "mail_folder_name": None, "order_folder": None, "order_folder_name": None}
    assert not (root / "mailbox_state.json").exists() and app.accounts and not [call for call in app.calls if call[0] == "remove_account"]
    drawn = given_by(page, "mail_reading_opened", {})
    assert dict(facts_of(drawn["mail-head"])["steps"]["connect"]) == {"app": 1, "signed": 1, "box": 0}
    path.write_text("{", encoding="utf-8")
    answer, folder, orders = handler(page, "mailbox_unlinked")("nl")
    assert mail_ai.answer_tone(answer) == "problem" and untouched(folder) and untouched(orders)


def test_folders_that_did_not_come_are_told_under_their_own_step(tmp_path, madeup_out):
    """The sign-in of "Postvak" fetches the folders after it. That Microsoft gave none stands under the step of the folders, at the press
    that fetches them again, and not under the sign-in, which was made; every other answer of a sign-in stays under it."""
    _, page, _ = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), ms_tenant_id=TENANT_ID, ms_client_id=CLIENT_ID)
    afters = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "mail_signed_answered"]      # in the browser, and with a code
    assert [[named(block) for block in one.outputs][-2:] for one in afters] == [["settings-sign-note", "settings-folder-note"]] * 2
    for strings in STRINGS.values():
        for one in afters:
            missed = strings["settings_graph_failed"].format(code="HTTP 403")
            head, *_, sign, folders = one.fn(missed, {}, {})
            assert (sign, folders) == ("", missed) and facts_of(head)["after"][1:] in (["signed", press, "folders"] for press in ("sign_in", "sign_code"))
            for answer, did in ((strings["settings_folders_loaded"].format(count=3), "signed"), (strings["settings_browser_timeout"], "")):
                head, *_, sign, folders = one.fn(answer, {}, {})
                assert untouched(sign) and untouched(folders) and facts_of(head)["after"][1] == did and len(facts_of(head)["after"]) == 3


def test_annuleren_puts_the_saved_folders_back(tmp_path, madeup_out):
    """After the folders of another mailbox were fetched and not saved: the mailbox, the two folders and their choices as the settings
    file holds them, as at the page's load."""
    path, page, _ = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), session=FakeSession({
        ("GET", f"{GRAPH}/users/inkoop@example.com/mailFolders?$top=100"): FOLDERS}), **SIX | {"order_folder": "AAMkOrders=", "order_folder_name": "Verzonden"})
    folder, listed, answer, _ = handler(page, "load_folders")(TENANT_ID, CLIENT_ID, "inkoop@example.com", "nl")
    assert listed["mailbox"] == "inkoop@example.com" and mail_ai.answer_tone(answer) == "done"
    assert facts_of(given_by(page, "mail_reading_opened", listed)["mail-head"])["listed"] == 1
    mailbox, folder, listed, orders = handler(page, "folders_put_back")("nl")
    opened = handler(page, "settings_opened")("nl")
    assert (mailbox, folder, listed, orders) == (opened[2], opened[3], opened[7], opened[8])
    assert facts_of(given_by(page, "mail_reading_opened", listed)["mail-head"])["listed"] == 0
    assert dict(facts_of(given_by(page, "mail_reading_opened", listed)["mail-head"])["steps"]["connect"])["box"] == 1


# --- the sign-in of "Documenten lezen" ---

def test_the_sign_in_for_copilot_with_a_code(tmp_path, madeup_out):
    """For a PC on which no window opens: the address and the code first, then the account; it asks for the permissions of the mailbox and
    of Copilot together, as the sign-in in the browser does, and for a shared mailbox its own."""
    app = FakeApp()
    _, page, _ = tab(tmp_path, madeup_out, app=app, **SIX)
    shown = list(handler(page, "sign_in_copilot_code")(TENANT_ID, CLIENT_ID, "", "nl"))
    assert shown[0][1] == STRINGS["nl"]["settings_code"].format(address=app.flow["verification_uri"], code=app.flow["user_code"])
    assert shown[-1] == (STRINGS["nl"]["settings_signed_in"].format(account=USERNAME), STRINGS["nl"]["settings_ai_signed_in"])
    assert [call[1] for call in app.calls if call[0] == "initiate_device_flow"] == [MAIL_SCOPES + COPILOT_SCOPES]
    list(handler(page, "sign_in_copilot_code")(TENANT_ID, CLIENT_ID, "inkoop@example.com", "nl"))
    assert [call[1] for call in app.calls if call[0] == "initiate_device_flow"][-1] == mail_scopes("inkoop@example.com") + COPILOT_SCOPES
    app.result = {"error": "invalid_grant", "error_codes": [50105], "error_description": "AADSTS50105: made-up tenant details"}
    refused = list(handler(page, "sign_in_copilot_code")(TENANT_ID, CLIENT_ID, "", "nl"))[-1][1]
    assert mail_ai.answer_tone(refused) == "problem" and "made-up tenant details" not in refused
    assert list(handler(page, "sign_in_copilot_code")("no", "ids", "", "nl"))[0][1] == STRINGS["nl"]["settings_ids_needed"]


def test_signing_out_on_documenten_lezen_says_that_it_is_the_mailbox_too(tmp_path, madeup_out):
    """One sign-in serves both sections: the answer says so, and the step of the sign-in opens again on both."""
    app = FakeApp(accounts=[USERNAME])
    _, page, _ = tab(tmp_path, madeup_out, app=app, **SIX)
    account, folder, listed, answer, _ = handler(page, "read_signed_out")(TENANT_ID, CLIENT_ID, "nl")
    assert (account, answer, listed) == (STRINGS["nl"]["settings_not_signed_in"], "Afgemeld, ook voor het postvak.",
                                         {"mailbox": None, "folders": {}}) and not app.accounts
    drawn = given_by(page, "mail_reading_opened", listed)
    assert dict(facts_of(drawn["mail-head"])["steps"]["connect"])["signed"] == 0 and dict(facts_of(drawn["read-head"])["steps"]["llm"])["signed"] == 0
    app.accounts, app.remove_account = [{"home_account_id": "made-up", "username": USERNAME}], None          # any other answer is given as it is
    assert mail_ai.answer_tone(handler(page, "read_signed_out")(TENANT_ID, CLIENT_ID, "nl")[3]) == "problem"
