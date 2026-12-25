"""Tests of what the section "Postvak" keeps of the settings redesign before round 3 (plan of 3 December 2026, Task 5): the three status
rows (Postvak, Verzenden, Documenten lezen) in one piece of HTML (mailbox-status), and the five steps as folds (mail-step-1 to
mail-step-5) whose label is the step's title with its result in one line and whose class tells its tone. Since round 3 of the redesign
(design of 22 December 2026, section 6.2) they are hidden carriers: their handlers keep their wiring and their words, and the buyer sees
the parts of aid/review/mail_ai.py in their place, which test_view_settings.py tests with their script and their style rules. The
handlers are mailbox_status_shown, mail_steps_labelled, mail_steps_opened, mailbox_followed, mailbox_answer_toned and
mailbox_relabelled, the one listener of the section on the language switch."""
import html
import re

import pytest

from aid.review.i18n import STRINGS
from aid.review.page import MAIL_STEPS, import_gradio, mail_step_marks, mailbox_status_html
from aid.review.rows import ICONS
from aid.tests.conftest import SETTINGS
from aid.tests.fakes import CLIENT_ID, TENANT_ID, USERNAME, FakeApp
from aid.tests.test_settings_tab import FOLDER, SIX, section, tab

SAME = {"__type__": "update"}


def inside(block) -> list:
    return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]


def fns_named(page, name: str) -> list:
    return [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]


def first_named(page, name: str):
    return fns_named(page, name)[0]


def with_id(page, elem_id: str):
    [found] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == elem_id]
    return found


def carried(page) -> list:
    """The hidden carriers of the section "Postvak": in the page, never shown."""
    [column] = [block for block in inside(with_id(page, "mail-view")) if getattr(block, "elem_classes", None) == ["ia-hidden-carrier"]]
    return inside(column)


def folds(page) -> list:
    return [with_id(page, f"mail-step-{n}") for n in range(1, 6)]


def facts(**given) -> dict:
    return {"mailbox": "connected", "account": USERNAME, "trigger": "Verbonden sinds 01-12-2026 09:00; laatst gelezen: 03-12-2026 10:00; "
            "opgeslagen berichten: 4.", "send_via": "auto", "reader": "llm", "reader_tone": "done", "reader_detail": ""} | given


def rows_of(text: str) -> list[str]:
    return re.findall(r'<div class="ia-status-row [^"]*">.*?</div>', text)


def with_class(page, name: str):
    [found] = [block for block in page.blocks.values() if name in (getattr(block, "elem_classes", None) or [])]
    return found


def id_fields(page) -> list:
    """The two numbers of IT in the section "Postvak"; "Documenten lezen" shows the same two in fields of its own."""
    return [with_class(page, "ia-f-tenant"), with_class(page, "ia-f-client")]


def seen_of(page):
    """The gr.State of the labels of the five folds as the page shows them (the last output of mail_steps_opened)."""
    return first_named(page, "mail_steps_opened").outputs[-1]


# --- the status rows ---

@pytest.mark.parametrize("state, tone, nl_word, en_word", [
    ("connected", "done", "Gekoppeld", "Linked"),
    ("lapsed", "problem", "Aanmelding verlopen", "Sign-in lapsed"),
    ("not_connected", "attention", "Nog niet verbonden", "Not connected yet"),
    ("not_read", "problem", "Niet gelezen", "Not read"),
    ("no_mailbox", "info", "Bewaakte map", "Watched folder"),
    ("unknown", "info", "Onbekend", "Unknown"),
])
def test_status_rows_for_connected_lapsed_and_none(state, tone, nl_word, en_word):
    """The first row tells the work mailbox in the words and tones of the rail (rail_marks of aid/review/rail.py, so that the rail and
    the row never disagree), with the signed-in account and today's sentence of the state of the mailbox as its detail; while the
    sign-in has lapsed the detail says so in today's words of a lapse ("Aanmelding van ... verlopen") in place of "Aangemeld als".
    Its action is today's button "Aanmelden bij Microsoft" of step 2 (data-mail-press, pressed in the browser). The second row names
    the way of sending (in the tone info: it is a choice, not a state) and leads to its choice in step 4, a button named after its row
    for a screen reader; the third names what reads the documents, in the tone the line of step 5 gives it, and while Copilot reads,
    its action is today's button "Copilot testen". Every text is escaped; the icon of each tone stands beside its word."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    text = mailbox_status_html(**facts(mailbox=state, account="<b>&" if state == "lapsed" else USERNAME), strings=nl)
    assert text.startswith('<div class="ia-status-rows">') and text.endswith("</div>")
    rows = rows_of(text)
    assert len(rows) == 3
    postvak, verzenden, lezen = rows
    assert postvak.startswith(f'<div class="ia-status-row tone-{tone}">') and ICONS[tone] in postvak
    assert f'<span class="ia-status-label">{nl["mailbox_row:mailbox"]}</span>' in postvak
    assert f'<span class="ia-status-word">{nl_word}</span>' in postvak
    if state == "lapsed":
        signed = html.escape(nl["settings_lapsed"].format(account="<b>&"))
        assert html.escape(nl["settings_signed_in"].format(account="")) not in postvak
    else:
        signed = html.escape(nl["settings_signed_in"].format(account=USERNAME))
    assert f'<span class="ia-status-detail">{signed} · {html.escape(facts()["trigger"])}</span>' in postvak and "<b>" not in text
    assert (f'<button type="button" class="ia-status-go" data-mail-step="2" data-mail-press="sign-in">{nl["settings_sign_in"]}</button>'
            in postvak)
    assert verzenden.startswith('<div class="ia-status-row tone-info">') and nl["mailbox_send:auto"] in verzenden
    assert (f'data-mail-step="4" aria-label="{nl["mailbox_go:change_send"]}">{nl["mailbox_go:change"]}</button>' in verzenden
            and nl["mailbox_row:send"] in verzenden)
    assert lezen.startswith('<div class="ia-status-row tone-done">') and nl["mailbox_read:llm"] in lezen
    assert f'data-mail-step="5" data-mail-press="copilot-test">{nl["settings_ai_test"]}</button>' in lezen and "ia-status-detail" not in lezen
    english = mailbox_status_html(**facts(mailbox=state), strings=en)
    assert f'<span class="ia-status-word">{en_word}</span>' in english and en["mailbox_row:mailbox"] in english
    assert f'>{en["settings_sign_in"]}</button>' in english and f'aria-label="{en["mailbox_go:change_send"]}"' in english


def test_the_reader_row_offers_todays_copilot_test_only_while_copilot_reads():
    """The action of "Documenten lezen" is today's button "Copilot testen" while Copilot reads; for the parser and the two services,
    which that button does not test, it leads to the choice of step 5, a button named after its row; no two actions of the rows
    share a name for a screen reader."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    for reader in ("parser", "azure_openai", "foundry"):
        for strings in (nl, en):
            text = mailbox_status_html(**facts(reader=reader), strings=strings)
            lezen = rows_of(text)[2]
            assert "data-mail-press" not in lezen
            assert f'data-mail-step="5" aria-label="{strings["mailbox_go:change_read"]}">{strings["mailbox_go:change"]}</button>' in lezen
            names = re.findall(r'aria-label="([^"]*)"|data-mail-press="[^"]*">([^<]*)<', text)
            named = [label or words for label, words in names]
            assert len(named) == 3 and len(set(named)) == 3
    assert nl["mailbox_go:change_send"] != nl["mailbox_go:change_read"] and en["mailbox_go:change_send"] != en["mailbox_go:change_read"]


def test_status_rows_without_an_account_and_with_a_reader_that_fails():
    """Without a signed-in account the detail says "Niet aangemeld" before the sentence of the mailbox; a reader whose line tells a
    problem (Copilot down, documents waiting for a service) is a row in the tone of a problem with that line as its detail, and a
    service without its key one in the tone of attention."""
    nl = STRINGS["nl"]
    text = mailbox_status_html(**facts(mailbox="no_mailbox", account=None, trigger=nl["settings_trigger_off"], send_via="file",
                                       reader="llm", reader_tone="problem", reader_detail="Copilot werkt niet <sinds> gisteren."),
                               strings=nl)
    postvak, verzenden, lezen = rows_of(text)
    assert f'{nl["settings_not_signed_in"]} · {html.escape(nl["settings_trigger_off"])}' in postvak
    assert nl["mailbox_send:file"] in verzenden
    assert lezen.startswith('<div class="ia-status-row tone-problem">') and "Copilot werkt niet &lt;sinds&gt; gisteren." in lezen
    keyless = mailbox_status_html(**facts(reader="azure_openai", reader_tone="attention", reader_detail=nl["settings_ai_key:none"]),
                                  strings=nl)
    assert rows_of(keyless)[2].startswith('<div class="ia-status-row tone-attention">') and nl["mailbox_read:azure_openai"] in keyless


def test_the_status_rows_are_filled_on_the_triggers_of_todays_state_line(tmp_path, madeup_out):
    """mailbox_status_shown fills the rows (mailbox-status, a gr.HTML that is a hidden carrier) when the page loads and when the section
    is chosen, as today's line of the state of the mailbox, and once more after each save and sign-in that changes what the rows tell:
    "Postvak opslaan", the three sign-in buttons, "Aanmelden voor Copilot", the choice of the reader and the save and the removal of a
    service's key. When the page loads it takes the language only and reads the IDs of the settings file, since the fields are filled
    by the same load; else it takes the tenant and the client typed in step 1, as today's line of the account does, so that the row and
    that line never disagree. It reads the settings file, the account in the token cache and the files of the assistant; nothing is
    asked of Microsoft."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), **SIX)
    nl = STRINGS["nl"]
    status = with_id(page, "mailbox-status")
    connections = section(page, "koppelingen")
    assert isinstance(status, gr.HTML) and status in carried(page) and status.js_on_load is None
    language = first_named(page, "review_texts").inputs[0]
    shown = fns_named(page, "mailbox_status_shown")
    [own] = [f for f in shown if f.targets == [(page._id, "load")]]
    [chosen] = [f for f in shown if f.targets == [(connections._id, "select")]]
    assert own.inputs == [language] and chosen.inputs == [language, *id_fields(page)]
    after = sorted(getattr(page.fns[f.trigger_after].fn, "__name__", "") for f in shown if f.targets == [(None, "then")])
    assert after == sorted(["save_settings", "sign_in_browser", "sign_in_code", "sign_out", "sign_in_copilot", "reader_shown",
                            "save_azure_openai", "save_foundry", "remove_azure_openai_key", "remove_foundry_key"])
    assert len(shown) == 12
    for f in shown:
        assert f.outputs == [status] and f.show_progress == "hidden"
        assert f is own or f.inputs == [language, *id_fields(page)]
    text = own.fn("nl")
    assert chosen.fn("nl", TENANT_ID, CLIENT_ID) == text
    postvak, verzenden, lezen = rows_of(text)
    assert nl["settings_signed_in"].format(account=USERNAME) in postvak and nl["mailbox_send:auto"] in verzenden
    assert nl["mailbox_read:parser"] in lezen and "tone-done" in lezen
    assert nl["mailbox_row:mailbox"] not in own.fn("en") and STRINGS["en"]["mailbox_row:mailbox"] in own.fn("en")
    path.write_text("{ no json", encoding="utf-8")                  # a file that cannot be read: the settings in use, no error
    assert len(rows_of(own.fn("nl"))) == 3


# --- the folds of the steps ---

def test_each_step_is_a_fold_with_its_result_in_its_label(tmp_path, madeup_out):
    """The five steps each have a gr.Accordion of their own (mail-step-1 to mail-step-5, after the heading "Inrichting"), a hidden
    carrier, closed, that holds nothing but the step's heading, itself the carrier of its relabel and hidden. Its label reads as the
    title and the result of the step: "1. Gegevens van de app-registratie: ingevuld", with the class ia-step-done or
    ia-step-attention. The fields of the steps stand in the parts that the buyer sees, in no fold."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), **SIX)
    nl = STRINGS["nl"]
    steps = folds(page)
    connections = section(page, "koppelingen")
    order = inside(connections)
    assert all(isinstance(fold, gr.Accordion) and fold in order and fold in carried(page) and fold.open is False for fold in steps)
    assert [fold.label for fold in steps] == [nl[f"mail_step:{step}"] for step in MAIL_STEPS]
    assert [order.index(fold) for fold in steps] == sorted(order.index(fold) for fold in steps)
    heading = with_id(page, "mailbox-setup")
    assert isinstance(heading, gr.Markdown) and heading.value == f"## {nl['mailbox_setup']}"
    assert order.index(heading) < order.index(steps[0])
    carriers = first_named(page, "sections_relabelled").outputs[:5]
    for fold, carrier in zip(steps, carriers):
        assert inside(fold) == [fold, carrier] and carrier.visible is False
    *marks, seen = first_named(page, "mail_steps_labelled").fn("nl", TENANT_ID, CLIENT_ID)
    result = [nl["mail_result:ids"], nl["mail_result:signed_in"].format(account=USERNAME), "Orderbevestigingen",
              nl["mail_result:send_auto"], nl["settings_reader:parser"]]
    assert [mark["label"] for mark in marks] == [f"{nl[f'mail_step:{step}']}: {found}" for step, found in zip(MAIL_STEPS, result)]
    assert [mark["elem_classes"] for mark in marks] == [["ia-step", "ia-step-done"]] * 5
    assert all("open" not in mark for mark in marks)                # the buyer's own open fold stays open
    assert all(fold.elem_classes == ["ia-step"] for fold in steps)


def test_the_step_marks_tell_what_is_missing():
    """mail_step_marks gives each step its label and its tone: step 1 done once the tenant and the client are valid IDs, step 2 once an
    account is signed in and its sign-in has not lapsed, step 3 once a folder is chosen (with the mailbox, the folder and the folder
    for orders as its result), step 4 always (the way of sending, in small letters as the other results), step 5 once the reader can
    read (a service without its key is not)."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    begun = SETTINGS.model_copy(update={"ms_tenant_id": TENANT_ID, "ms_client_id": CLIENT_ID, "mail_folder": None, "order_folder": None,
                                        "reader": "parser", "send_via": "file"})
    marks = mail_step_marks(begun, None, False, nl)
    assert [tone for _, tone in marks] == ["done", "attention", "attention", "done", "done"]
    assert [label for label, _ in marks] == [f"{nl['mail_step:ids']}: {nl['mail_result:ids']}",
                                             f"{nl['mail_step:sign_in']}: {nl['mail_result:not_signed_in']}",
                                             f"{nl['mail_step:mailbox']}: {nl['mail_result:no_folder']}",
                                             f"{nl['mail_step:send']}: {nl['mail_result:send_file']}",
                                             f"{nl['mail_step:read']}: {nl['settings_reader:parser']}"]
    full = SETTINGS.model_copy(update={"ms_tenant_id": TENANT_ID, "ms_client_id": CLIENT_ID, "mailbox": "inkoop@example.com",
                                       "mail_folder": FOLDER, "mail_folder_name": "Inkoopassistent", "order_folder": "AAMkADOrders=",
                                       "order_folder_name": "Verzonden items", "reader": "azure_openai", "send_via": "microsoft"})
    marks = mail_step_marks(full, USERNAME, True, en)
    assert marks[2] == (f"{en['mail_step:mailbox']}: inkoop@example.com · Inkoopassistent · "
                        f"{en['mail_result:orders'].format(folder='Verzonden items')}", "done")
    assert marks[3] == (f"{en['mail_step:send']}: {en['mail_result:send_microsoft']}", "done")
    assert marks[4] == (f"{en['mail_step:read']}: {en['settings_reader:azure_openai']}, {en['mail_result:no_key']}", "attention")
    assert [tone for _, tone in marks] == ["done", "done", "done", "done", "attention"]
    nameless = full.model_copy(update={"mail_folder_name": None, "order_folder": None})
    assert mail_step_marks(nameless, USERNAME, False, nl)[2] == (f"{nl['mail_step:mailbox']}: inkoop@example.com · {FOLDER}", "done")
    wrong = full.model_copy(update={"ms_tenant_id": "not-a-tenant"})
    assert mail_step_marks(wrong, USERNAME, False, nl)[0] == (f"{nl['mail_step:ids']}: {nl['mail_result:ids_missing']}", "attention")
    for via in ("auto", "file", "smtp", "microsoft"):              # the result of step 4 in small letters, in both languages
        for strings in (nl, en):
            result = mail_step_marks(full.model_copy(update={"send_via": via}), USERNAME, False, strings)[3][0].split(": ", 1)[1]
            assert result == strings[f"mail_result:send_{via}"] and result[0].islower()


def test_a_lapsed_sign_in_is_a_problem_in_the_row_and_in_step_2():
    """A sign-in that has lapsed is told in one tone in both places: the row "Postvak" in the words and tone of the rail (a problem)
    and step 2 in the tone of a problem (ia-step-problem), with "aanmelding van ... verlopen" as its result;
    the row's detail says that the sign-in lapsed in today's words, never "Aangemeld als" under "Aanmelding verlopen"."""
    nl = STRINGS["nl"]
    full = SETTINGS.model_copy(update={"ms_tenant_id": TENANT_ID, "ms_client_id": CLIENT_ID, "mail_folder": FOLDER, "send_via": "auto"})
    assert mail_step_marks(full, USERNAME, False, nl, lapsed=True)[1] == (
        f"{nl['mail_step:sign_in']}: {nl['mail_result:lapsed'].format(account=USERNAME)}", "problem")
    postvak = rows_of(mailbox_status_html(**facts(mailbox="lapsed"), strings=nl))[0]
    assert postvak.startswith('<div class="ia-status-row tone-problem">')
    assert html.escape(nl["settings_lapsed"].format(account=USERNAME)) in postvak
    assert html.escape(nl["settings_signed_in"].format(account=USERNAME)) not in postvak


def test_a_watched_folder_set_up_is_not_marked_unfinished(tmp_path, madeup_out):
    """While the assistant reads no mailbox (no folder chosen) and no tenant, client or account is given, it works from the watched
    folder, a complete way of working: steps 1 to 3 then say that they are not needed for it, in the tone info (ia-step-info,
    never a warning), and the load opens none of them. Once an ID is typed, the set-up of a mailbox has begun and the
    missing steps need the buyer again."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    watched = SETTINGS.model_copy(update={"ms_tenant_id": None, "ms_client_id": None, "mail_folder": None, "order_folder": None,
                                          "reader": "parser", "send_via": "file"})
    for strings in (nl, en):
        marks = mail_step_marks(watched, None, False, strings)
        assert marks[:3] == [(f"{strings['mail_step:ids']}: {strings['mail_result:ids_optional']}", "info"),
                             (f"{strings['mail_step:sign_in']}: {strings['mail_result:sign_in_optional']}", "info"),
                             (f"{strings['mail_step:mailbox']}: {strings['mail_result:folder_optional']}", "info")]
        assert [tone for _, tone in marks[3:]] == ["done", "done"]
    typed = mail_step_marks(watched, None, False, nl, ids=(TENANT_ID, ""))
    assert [tone for _, tone in typed[:3]] == ["attention", "attention", "attention"]
    path, page, _ = tab(tmp_path, madeup_out, app=FakeApp(accounts=[]), ms_tenant_id=None, ms_client_id=None, mail_folder=None)
    *marks, seen = first_named(page, "mail_steps_opened").fn("nl")
    assert [mark["open"] for mark in marks] == [False] * 5
    assert [mark["elem_classes"] for mark in marks[:3]] == [["ia-step", "ia-step-info"]] * 3


def test_the_step_that_needs_the_buyer_opens_when_the_page_loads(tmp_path, madeup_out):
    """When the page loads, mail_steps_opened labels the folds as mail_steps_labelled does and opens the first step that needs the
    buyer (in the tone of attention or of a problem), closing the others; with nothing missing every fold stays closed. Only the
    load opens or closes a fold, so that a save, the language switch, the section's choice or the timer never closes the fold the
    buyer opened. It reads the IDs of the settings file, since the same load fills the fields of step 1."""
    path, page, _ = tab(tmp_path, madeup_out, app=FakeApp(accounts=[]), **SIX)
    language = first_named(page, "review_texts").inputs[0]
    [opened] = fns_named(page, "mail_steps_opened")
    assert opened.targets == [(page._id, "load")] and opened.inputs == [language] and opened.outputs == [*folds(page), seen_of(page)]
    *marks, seen = opened.fn("nl")
    assert [mark["open"] for mark in marks] == [False, True, False, False, False]             # nobody signed in: step 2
    assert marks[1]["elem_classes"] == ["ia-step", "ia-step-attention"]
    assert seen == [[mark["label"], mark["elem_classes"][1].removeprefix("ia-step-")] for mark in marks]
    done = tab(tmp_path / "done", madeup_out, app=FakeApp(accounts=[USERNAME]), **SIX)[1]
    assert [mark["open"] for mark in first_named(done, "mail_steps_opened").fn("nl")[:5]] == [False] * 5
    lapsed_path, lapsed, _ = tab(tmp_path / "lapsed", madeup_out, app=FakeApp(accounts=[USERNAME]), **SIX)
    cases = lapsed_path.parent / "cases"
    cases.mkdir(parents=True, exist_ok=True)
    (cases / "digest_state.json").write_text('{"mailbox_lapsed": {"since": "2026-12-02T15:57:00"}}', encoding="utf-8")
    marks = first_named(lapsed, "mail_steps_opened").fn("nl")[:5]    # a lapsed sign-in: step 2 again, and the row says so
    assert [mark["open"] for mark in marks] == [False, True, False, False, False]
    assert marks[1]["label"].endswith(STRINGS["nl"]["mail_result:lapsed"].format(account=USERNAME))
    assert marks[1]["elem_classes"] == ["ia-step", "ia-step-problem"]
    assert "tone-problem" in rows_of(first_named(lapsed, "mailbox_status_shown").fn("nl"))[0]
    for name in ("mail_steps_labelled", "mailbox_relabelled", "mailbox_followed"):
        for f in fns_named(page, name):
            given = [""] * (len(f.inputs) - 1)
            assert all("open" not in update for update in f.fn("nl", TENANT_ID, CLIENT_ID, *given[2:]) if isinstance(update, dict))


def test_the_steps_and_the_row_read_the_ids_typed_in_step_1(tmp_path, madeup_out):
    """The first set-up, in its own order: the IDs typed in step 1, not saved yet, and "Aanmelden bij Microsoft" pressed. The labels
    and the rows then follow the fields, as today's line of the account under them does: step 1 "ingevuld, nog niet opgeslagen" in
    the tone of attention (the save is still to come), step 2 signed in, the row "Aangemeld als ..."; IDs typed that are no valid IDs
    are "nog niet ingevuld". Leaving a field of step 1 reads them again (mailbox_followed on its blur)."""
    path, page, _ = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]))           # nothing of the sign-in saved
    nl = STRINGS["nl"]
    connections = section(page, "koppelingen")
    [labelled] = [f for f in fns_named(page, "mail_steps_labelled") if f.targets == [(connections._id, "select")]]
    [chosen] = [f for f in fns_named(page, "mailbox_status_shown") if f.targets == [(connections._id, "select")]]
    *marks, seen = labelled.fn("nl", f" {TENANT_ID} ", CLIENT_ID)
    assert marks[0]["label"] == f"{nl['mail_step:ids']}: {nl['mail_result:ids_unsaved']}"
    assert marks[0]["elem_classes"] == ["ia-step", "ia-step-attention"]
    assert marks[1]["label"] == f"{nl['mail_step:sign_in']}: {nl['mail_result:signed_in'].format(account=USERNAME)}"
    assert marks[1]["elem_classes"] == ["ia-step", "ia-step-done"]
    assert html.escape(nl["settings_signed_in"].format(account=USERNAME)) in rows_of(chosen.fn("nl", TENANT_ID, CLIENT_ID))[0]
    loaded = [f for f in fns_named(page, "mailbox_status_shown") if f.targets == [(page._id, "load")]][0]
    assert nl["settings_not_signed_in"] in rows_of(loaded.fn("nl"))[0]           # the load: the file's IDs, none
    *wrong, _ = labelled.fn("nl", "not-a-tenant", CLIENT_ID)
    assert wrong[0]["label"] == f"{nl['mail_step:ids']}: {nl['mail_result:ids_missing']}"
    assert wrong[1]["label"] == f"{nl['mail_step:sign_in']}: {nl['mail_result:not_signed_in']}"
    [followed] = fns_named(page, "mailbox_followed")
    tenant, client = id_fields(page)
    assert {(tenant._id, "blur"), (client._id, "blur")} <= set(followed.targets)


def test_the_rows_and_labels_follow_the_timer_and_the_settings_tab(tmp_path, madeup_out):
    """mailbox_followed reads the rows and the labels again at the page's timer, when the settings tab is chosen and when a field of
    step 1 is left, so that they never stay behind the rail, which follows the same timer: a sign-in that lapses while the section is
    open turns the row and step 2 within a tick. It gives the rows and the labels only when they changed against what the page shows
    (the rows' HTML and the labels seen), and otherwise an update that changes nothing, so that a row's button that holds the focus
    is not drawn again; it never opens or closes a fold. Without the queue, as the rail's listener on the timer."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), **SIX)
    nl = STRINGS["nl"]
    language = first_named(page, "review_texts").inputs[0]
    [settings_tab] = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == nl["settings_tab"]]
    [timer] = [block for block in page.blocks.values() if isinstance(block, gr.Timer)]
    tenant, client = id_fields(page)
    status = with_id(page, "mailbox-status")
    [followed] = fns_named(page, "mailbox_followed")
    assert sorted(followed.targets, key=str) == sorted([(timer._id, "tick"), (settings_tab._id, "select"), (tenant._id, "blur"),
                                                        (client._id, "blur")], key=str)
    assert followed.inputs == [language, tenant, client, status, seen_of(page)]
    assert followed.outputs == [status, *folds(page), seen_of(page)]
    assert followed.queue is False and followed.show_progress == "hidden"
    [loaded] = [f for f in fns_named(page, "mailbox_status_shown") if f.targets == [(page._id, "load")]]
    rows, seen = loaded.fn("nl"), first_named(page, "mail_steps_opened").fn("nl")[-1]
    assert list(followed.fn("nl", TENANT_ID, CLIENT_ID, rows, seen)) == [SAME] * 7                  # nothing changed: nothing redrawn
    cases = path.parent / "cases"
    cases.mkdir(parents=True, exist_ok=True)
    (cases / "digest_state.json").write_text('{"mailbox_lapsed": {"since": "2026-12-02T15:57:00"}}', encoding="utf-8")
    now_rows, *marks, now_seen = followed.fn("nl", TENANT_ID, CLIENT_ID, rows, seen)
    assert "tone-problem" in rows_of(now_rows)[0] and nl["rail_state:lapsed"] in now_rows
    assert marks[1]["label"].endswith(nl["mail_result:lapsed"].format(account=USERNAME))
    assert marks[1]["elem_classes"] == ["ia-step", "ia-step-problem"] and all("open" not in mark for mark in marks)
    assert now_seen == [[mark["label"], mark["elem_classes"][1].removeprefix("ia-step-")] for mark in marks]
    rows_only = followed.fn("nl", TENANT_ID, CLIENT_ID, rows, now_seen)          # the labels shown already: the rows alone
    assert rows_only[0] == now_rows and list(rows_only[1:]) == [SAME] * 6
    assert list(followed.fn("en", TENANT_ID, CLIENT_ID, now_rows, now_seen))[0] != SAME            # another language: new words


def test_the_answer_of_postvak_opslaan_carries_the_tone_of_what_it_says(tmp_path, madeup_out):
    """After "Postvak opslaan" its answer in the save bar gets the look of what it says, with an icon and its words, as the answer of
    "Uw regels" (ia-answer): "Opgeslagen" in the tone done, a refusal in the tone of a problem. A new listener after the save,
    mailbox_answer_toned, sets the class only; the save's own handler is unchanged."""
    path, page, _ = tab(tmp_path, madeup_out, **SIX)
    nl = STRINGS["nl"]
    language = first_named(page, "review_texts").inputs[0]
    [toned] = fns_named(page, "mailbox_answer_toned")
    saved = first_named(page, "save_settings")
    note = saved.outputs[0]
    assert toned.targets == [(None, "then")] and page.fns[toned.trigger_after] is saved
    assert toned.inputs == [note, language] and toned.outputs == [note] and toned.show_progress == "hidden"
    assert toned.fn(nl["settings_buyer_saved"], "nl") == {"__type__": "update", "elem_classes": ["answer", "ia-answer", "tone-done"]}
    refused = nl["settings_not_saved"].format(fields=nl["settings_tenant"])
    assert toned.fn(refused, "nl") == {"__type__": "update", "elem_classes": ["answer", "ia-answer", "tone-problem"]}
    assert toned.fn(STRINGS["en"]["settings_buyer_saved"], "en")["elem_classes"][-1] == "tone-done"
    assert toned.fn("", "nl") == {"__type__": "update", "elem_classes": ["answer"]}


def test_the_step_labels_follow_a_save_and_the_language(tmp_path, madeup_out):
    """mail_steps_labelled labels the folds again when the section is chosen and after each save and sign-in (the same as the status
    rows), with the tenant and the client typed in step 1; the language switch relabels every new word of the section through one
    listener without the queue, mailbox_relabelled: the heading "Inrichting", the status rows and the five labels, in the language.
    Each of them keeps the labels it gave in a gr.State (the labels seen), which the timer's listener compares with. A save that
    changes the file changes the label; the result of step 4 is written in small letters, as the other steps' results."""
    path, page, _ = tab(tmp_path, madeup_out, app=FakeApp(accounts=[USERNAME]), **SIX)
    nl, en = STRINGS["nl"], STRINGS["en"]
    language = first_named(page, "review_texts").inputs[0]
    connections = section(page, "koppelingen")
    labelled = fns_named(page, "mail_steps_labelled")
    [own] = [f for f in labelled if f.targets != [(None, "then")]]
    assert own.targets == [(connections._id, "select")]
    after = sorted(getattr(page.fns[f.trigger_after].fn, "__name__", "") for f in labelled if f.targets == [(None, "then")])
    assert after == sorted(["save_settings", "sign_in_browser", "sign_in_code", "sign_out", "sign_in_copilot", "reader_shown",
                            "save_azure_openai", "save_foundry", "remove_azure_openai_key", "remove_foundry_key"])
    assert all(f.inputs == [language, *id_fields(page)] and f.outputs == [*folds(page), seen_of(page)] and f.show_progress == "hidden"
               for f in labelled)
    [relabelled] = fns_named(page, "mailbox_relabelled")
    assert relabelled.targets == [(language._id, "change")] and relabelled.inputs == [language, *id_fields(page)]
    assert relabelled.outputs == [with_id(page, "mailbox-setup"), with_id(page, "mailbox-status"), *folds(page), seen_of(page)]
    assert relabelled.queue is False and relabelled.show_progress == "hidden"
    heading, status, *marks, seen = relabelled.fn("en", TENANT_ID, CLIENT_ID)
    assert heading == f"## {en['mailbox_setup']}" and en["mailbox_row:send"] in status and nl["mailbox_row:send"] not in status
    assert marks[0]["label"] == f"{en['mail_step:ids']}: {en['mail_result:ids']}"
    assert seen == [[mark["label"], mark["elem_classes"][1].removeprefix("ia-step-")] for mark in marks]
    path.write_text(path.read_text(encoding="utf-8").replace('"send_via": "auto"', '"send_via": "file"'), encoding="utf-8")
    assert own.fn("nl", TENANT_ID, CLIENT_ID)[3]["label"] == f"{nl['mail_step:send']}: {nl['mail_result:send_file']}"


# --- the words ---

def test_the_new_words_exist_in_both_languages():
    """Every word of the rows and the folds in Dutch and English; no em dash. The way "Via het postvak" is named as in the design of
    22 December 2026 (section 6.2), which the choice of "Verzenden" shows too."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    words = {"mailbox_setup": ("Inrichting", "Set-up"),
             "mailbox_row:mailbox": ("Postvak", "Mailbox"), "mailbox_row:send": ("Verzenden", "Sending"),
             "mailbox_row:read": ("Documenten lezen", "Reading documents"),
             "mailbox_send:auto": ("Automatisch", "Automatic"), "mailbox_send:file": ("Niets verzenden", "Send nothing"),
             "mailbox_send:smtp": ("Via de SMTP-server", "Through the SMTP server"),
             "mailbox_send:microsoft": ("Via het postvak", "Through the mailbox"),
             "mailbox_read:parser": ("Zonder AI", "Without AI"), "mailbox_read:llm": ("Met Copilot", "With Copilot"),
             "mailbox_read:azure_openai": ("Met Azure OpenAI", "With Azure OpenAI"), "mailbox_read:foundry": ("Met Foundry", "With Foundry"),
             "mailbox_go:change": ("Wijzigen", "Change"), "mailbox_go:change_send": ("Verzenden wijzigen", "Change sending"),
             "mailbox_go:change_read": ("Documenten lezen wijzigen", "Change reading documents"),
             "mail_result:ids": ("ingevuld", "filled in"), "mail_result:ids_missing": ("nog niet ingevuld", "not filled in yet"),
             "mail_result:ids_unsaved": ("ingevuld, nog niet opgeslagen", "filled in, not saved yet"),
             "mail_result:ids_optional": ("niet ingevuld, niet nodig voor de bewaakte map",
                                          "not filled in, not needed for the watched folder"),
             "mail_result:sign_in_optional": ("niet aangemeld, niet nodig voor de bewaakte map",
                                              "not signed in, not needed for the watched folder"),
             "mail_result:folder_optional": ("geen map, de assistent werkt met de bewaakte map",
                                             "no folder, the assistant works from the watched folder"),
             "mail_result:send_auto": ("automatisch", "automatic"), "mail_result:send_file": ("niets verzenden", "send nothing"),
             "mail_result:send_smtp": ("via de SMTP-server", "through the SMTP server"),
             "mail_result:send_microsoft": ("via het postvak van de aanmelding", "through the mailbox of the sign-in"),
             "mail_result:signed_in": ("aangemeld als {account}", "signed in as {account}"),
             "mail_result:not_signed_in": ("niet aangemeld", "not signed in"),
             "mail_result:lapsed": ("aanmelding van {account} verlopen", "sign-in of {account} lapsed"),
             "mail_result:no_folder": ("nog geen map gekozen", "no folder chosen yet"),
             "mail_result:orders": ("inkooporders uit {folder}", "purchase orders from {folder}"),
             "mail_result:no_key": ("geen sleutel opgeslagen", "no key stored")}
    assert {key: (nl[key], en[key]) for key in words} == words
    assert all("\u2014" not in text and "\u2013" not in text for key in words for text in (nl[key], en[key]))
    gone = ("mailbox_go:sign_in", "mailbox_go:sign_in_again", "mailbox_go:set_up")        # the rows press today's buttons instead
    assert not [key for key in gone if key in nl or key in en]
