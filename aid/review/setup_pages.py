"""The parts of "Stand van de assistent" and of the head of the settings tab that serve whoever sets the assistant up, as page components,
without importing the page library (the page hands over `gr`, as for aid/review/extras_section.py):

- build_top: "Klaar voor gebruik" (aid/review/ready.py), one row under the rows of the assistant, which opens a page of its own with a way
  back (the fold of before and its line stay in the page, hidden, for the handlers that write them); and the three rows under the heading
  "Hulp", of which it fills "Zelftest" (aid/selftest.py), one press that runs a few made-up cases through the chain in a temporary folder and
  answers "5 van 5 goed" or what failed and what to do;
- build_foot: the other two rows of "Hulp": "Wie helpt u", whose field (help_contact) is saved when it is left, and "Hulpbestand"
  (aid/support.py), whose answer says where the file is and that it holds no documents, passwords or keys. An answer stands in its row, in the
  place of the line that says what the row is for;
- the words of a settings file with a slip (slip_words), and its restoring (restore_press).

The block never makes a web call. The self-test is one handler that runs in a thread of the page's queue, so that the other tabs keep
answering while it runs; it takes at most about a minute (aid/selftest.py) and touches nothing of the assistant's own folders.
"""
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from aid import selftest, support
from aid.review import ready
from aid.review.i18n import STRINGS
from aid.review.layout import both, button, fact
from aid.settings import LAST_WORKING, SettingsInvalid, Slip, restore_last_working, slip

def slip_words(found: Slip | None, strings: dict[str, str]) -> str:
    """The words that say where a settings file that is no JSON is wrong (": regel 78, teken 19 klopt niet"), in the place of the fields in
    the line of an unreadable file; "" for any other state of the file."""
    if found is None or found.kind != "json" or found.line is None:
        return ""
    return strings["settings_file_slip"].format(line=found.line, char=found.char)


def restore_available(path: Path | None) -> bool:
    """Whether the button that puts the last working version back is offered: the file cannot be read now and a copy is kept."""
    if path is None:
        return False
    try:
        return slip(path) is not None and Path(path).resolve().with_name(LAST_WORKING).is_file()
    except OSError:
        return False


def restore_press(path: Path) -> tuple[str, bool]:
    """Put the last working copy back in the place of the settings file: (the answer, whether it was done). The file with the slip
    stays beside it as settings.met-fout.json. The answer says of which date and time the copy is, in both languages: it stays in sight
    after the press (restore_shown of aid/review/page.py), so it goes with a press on the language."""
    def said(key: str, **values) -> str:
        return f'<span class="ia-both">{both(key, **values)}</span>'

    try:
        when = datetime.fromtimestamp(Path(path).resolve().with_name(LAST_WORKING).stat().st_mtime)
        restore_last_working(path)
    except (FileNotFoundError, SettingsInvalid, ValueError):
        return said("settings_restore_none"), False
    except OSError as error:
        return said("settings_restore_failed", code=type(error).__name__), False
    return said("settings_restored", when=f"{when:%d-%m-%Y %H:%M}"), True


def _toned(gr, text: str, tone: str):
    return gr.update(value=text, elem_classes=["answer", "ia-answer", f"tone-{tone}"])


def _drawn_row(gr, elem_id: str, name: str, line: str, action: str = "") -> None:
    """The name of a row under "Hulp", the line that says what it is for, and its button, in both languages. The button presses that of
    before, which stays in the page as a hidden carrier (exactPresses of aid/review/view_exact.py)."""
    gr.HTML(f'<div class="ia-both">{fact("info", both(name), both(line), "", action)}</div>', elem_id=elem_id, apply_default_css=False,
            container=False, padding=False, js_on_load=None)


def build_top(gr, app, language, section, ticker, snapshot: Callable) -> tuple:
    """"Klaar voor gebruik" and the rows of "Hulp", made inside the section "Stand van de assistent" (see the module docstring).
    snapshot(language) gives (the settings, the state of the assistant, its case lines, its problems, the time of the page's clock) as the
    section reads them. Returns the two rows that build_foot fills: (that of "Wie helpt u", that of "Hulpbestand")."""
    first = STRINGS["nl"]

    def ready_view(language_now: str):
        settings, state, _, problems, now = snapshot(language_now)
        reading = any(problem.kind in ("copilot_down", "copilot_refused", "service_wait") for problem in problems)
        facts = ready.facts(settings, now)
        return {code: ready.lines(settings, ready.Assistant(state.mailbox, reading), facts, strings) for code, strings in STRINGS.items()}

    def ready_shown(language_now: str, open_it: bool = False) -> tuple:
        """The label of the fold of before, and the row and the page with its lines, which hold both languages; with `open_it` also whether
        that fold is open (the load): open while something needed is missing."""
        try:
            found = ready_view(language_now)
        except (OSError, ValueError):
            return gr.update(), gr.update()
        now = found[language_now]
        fold = gr.update(label=ready.label(now, STRINGS[language_now]), **({"open": ready.is_open(now)} if open_it else {}))
        return fold, ready.html(found)

    def ready_opened(language_now: str) -> tuple:
        return ready_shown(language_now, open_it=True)

    with gr.Accordion(first["ready_label_done"], open=False, elem_id="ready-fold", elem_classes=["ia-hidden-carrier"]) as fold:
        lead = gr.Markdown(first["ready_lead"], elem_id="ready-lead")
    body = gr.HTML("", elem_id="ready-rows", apply_default_css=False, container=False, padding=False, js_on_load=None)
    with gr.Column(elem_id="assistant-help"):
        gr.HTML(f'<div class="ia-both"><h3 class="ia-sub">{both("help_sign")}</h3></div>', elem_id="assistant-help-head", apply_default_css=False,
                container=False, padding=False, js_on_load=None)
        contact_row = gr.Column(elem_id="help-contact-block", elem_classes=["ia-help-row"])
        with gr.Column(elem_id="selftest-block", elem_classes=["ia-help-row"]):
            _drawn_row(gr, "selftest-row", "selftest_title", "selftest_line", button(both("selftest_button"), act="selftest-start"))
            heading = gr.Markdown(f"### {first['selftest_title']}", elem_classes=["ia-hidden-carrier"])
            intro = gr.Markdown(first["selftest_intro"], elem_classes=["ia-hidden-carrier"])
            press = gr.Button(first["selftest_button"], elem_id="selftest-button", elem_classes=["ia-hidden-carrier"], scale=0)
            answer = gr.Markdown("", elem_id="selftest-answer", elem_classes=["answer"])
        support_row = gr.Column(elem_id="support-block", elem_classes=["ia-help-row"])

    def selftest_run(language_now: str):
        """The button: first the line that the test runs, then its result in words (aid/selftest.py)."""
        strings = STRINGS[language_now]
        yield _toned(gr, strings["selftest_running"], "info")
        try:
            result = selftest.run()
        except Exception as error:               # a fault of the test itself is told by its class and never stops the page
            yield _toned(gr, strings["selftest_failed"].format(code=type(error).__name__), "problem")
            return
        yield _toned(gr, selftest.sentence(result, strings), "done" if result.good == len(result.done) else "problem")

    def selftest_relabelled(language_now: str) -> tuple:
        strings = STRINGS[language_now]
        return strings["ready_lead"], f"### {strings['selftest_title']}", strings["selftest_intro"], gr.update(value=strings["selftest_button"]), ""

    app.load(ready_opened, inputs=language, outputs=[fold, body], show_progress="hidden")
    gr.on(triggers=[section.select], fn=ready_shown, inputs=language, outputs=[fold, body], show_progress="hidden")
    language.change(ready_shown, inputs=language, outputs=[fold, body], show_progress="hidden", queue=False)
    if ticker is not None:
        ticker.tick(ready_shown, inputs=language, outputs=[fold, body], show_progress="hidden")
    press.click(selftest_run, inputs=language, outputs=answer, show_progress="hidden", trigger_mode="once")
    language.change(selftest_relabelled, inputs=language, outputs=[lead, heading, intro, press, answer], show_progress="hidden", queue=False)
    return contact_row, support_row


def build_foot(gr, app, language, section, read: Callable, write: Callable, file: Path | None, rows: tuple) -> list:
    """What stands in the two rows of build_top, "Wie helpt u" and "Hulpbestand" (see the module docstring). `read(strings)` and
    `write(build, strings)` are those of the settings tab. The headings, the introductions and the button of before stay in the page, hidden, for
    the handlers that write them and hang on them. Returns the events of the save of the field, after which the head of the page is read again."""
    first = STRINGS["nl"]
    contact_row, support_row = rows
    with contact_row:
        _drawn_row(gr, "help-contact-row", "ready_row:help", "help_contact_line")
        heading = gr.Markdown(f"### {first['support_title']}", elem_classes=["ia-hidden-carrier"])
        field = gr.Textbox(label=first["help_contact_label"], info=first["help_contact_hint"], max_lines=1, elem_id="help-contact",
                           elem_classes=["ia-inline"])
        field_note = gr.Markdown("", elem_id="help-contact-note", elem_classes=["answer"])
    with support_row:
        _drawn_row(gr, "support-row", "support_name", "support_line", button(both("support_button"), act="support-make"))
        intro = gr.Markdown(first["support_intro"], elem_classes=["ia-hidden-carrier"])
        press = gr.Button(first["support_button"], elem_id="support-button", elem_classes=["ia-hidden-carrier"], scale=0)
        answer = gr.Markdown("", elem_id="support-answer", elem_classes=["answer"])

    def help_contact_opened(language_now: str):
        return read(STRINGS[language_now])[0].help_contact or ""

    def help_contact_saved(text, language_now: str) -> tuple:
        """The field left: written when it differs from the file; one line of at most 200 characters, without braces."""
        strings = STRINGS[language_now]
        before, line = read(strings)
        if line is not None:
            return text, _toned(gr, line, "problem")
        wanted = (text or "").strip() or None
        if wanted == before.help_contact:
            return gr.update(), gr.update()
        saved, refused, _ = write(lambda held: {"help_contact": wanted}, strings)
        if saved is None:
            return text, _toned(gr, strings["help_contact_refused"], "problem")
        return saved.help_contact or "", _toned(gr, strings["help_contact_saved" if saved.help_contact else "help_contact_cleared"], "done")

    def support_file_made(language_now: str):
        """The button: the help file is made (aid/support.py) and the answer says where it stands and what it holds."""
        strings = STRINGS[language_now]
        try:
            path = support.build_help_file(file)
        except Exception as error:
            return _toned(gr, strings["support_failed"].format(code=type(error).__name__), "problem")
        return _toned(gr, strings["support_done"].format(folder=path.parent, contact=strings["support_contact_default"]), "done")

    app.load(help_contact_opened, inputs=language, outputs=field, show_progress="hidden")
    gr.on(triggers=[section.select], fn=help_contact_opened, inputs=language, outputs=field, show_progress="hidden")
    saved = field.blur(help_contact_saved, inputs=[field, language], outputs=[field, field_note], show_progress="hidden")
    press.click(support_file_made, inputs=language, outputs=answer, show_progress="hidden", trigger_mode="once")

    def support_relabelled(language_now: str) -> tuple:
        strings = STRINGS[language_now]
        return (f"### {strings['support_title']}", gr.update(label=strings["help_contact_label"], info=strings["help_contact_hint"]), "",
                strings["support_intro"], gr.update(value=strings["support_button"]), "")

    language.change(support_relabelled, inputs=language,
                    outputs=[heading, field, field_note, intro, press, answer], show_progress="hidden", queue=False)
    return [saved]
