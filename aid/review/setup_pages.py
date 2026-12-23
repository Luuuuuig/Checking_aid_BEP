"""The parts of "Stand van de assistent" and of the head of the settings tab that serve whoever sets the assistant up, as page components,
without importing the page library (the page hands over `gr`, as for aid/review/extras_section.py):

- build_top: the block "Klaar voor gebruik?" (aid/review/ready.py), one closed fold of one line that opens by itself while something
  needed is missing, each line with a button that opens the place where it is done, and under it the "Zelftest" (aid/selftest.py), one
  press that runs a few made-up cases through the chain in a temporary folder and answers "5 van 5 goed" or what failed and what to do;
- build_foot: "Hulp nodig?", the field "Wie helpt u als er iets misgaat?" (help_contact), saved when the field is left, and the button
  "Hulpbestand maken" (aid/support.py), whose answer says where the file is and that it holds no documents, passwords or keys;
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
from aid.settings import LAST_WORKING, SettingsInvalid, Slip, restore_last_working, slip

# The script of the block: a button of a line opens the section of the settings tab where the line is done (the id of its tab in the
# rail), or, for a line done in this very section, brings the field to the middle of the window.
READY_JS = """
element.addEventListener('click', (event) => {
  const go = event.target.closest('button[data-ready-place]');
  if (!go) return;
  const place = go.dataset.readyPlace;
  const tab = document.querySelector('#settings-sections [role="tab"][data-tab-id="' + place + '"]');
  if (tab && place !== 'assistent') { tab.click(); return; }
  const target = document.getElementById('help-contact-block');
  if (target) { target.scrollIntoView({ block: 'center' }); const field = target.querySelector('input, textarea'); if (field) field.focus(); }
});
"""


def slip_words(found: Slip | None, strings: dict[str, str]) -> str:
    """The sentence that says where a settings file that is no JSON is wrong ("Regel 78, teken 19 van het bestand klopt niet."); "" for
    any other state of the file."""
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


def restore_press(path: Path, strings: dict[str, str]) -> tuple[str, bool]:
    """Put the last working copy back in the place of the settings file: (the answer, whether it was done). The file with the slip
    stays beside it as settings.met-fout.json. The answer says of which date and time the copy is."""
    try:
        when = datetime.fromtimestamp(Path(path).resolve().with_name(LAST_WORKING).stat().st_mtime)
        restore_last_working(path)
    except FileNotFoundError:
        return strings["settings_restore_none"], False
    except (SettingsInvalid, ValueError):
        return strings["settings_restore_none"], False
    except OSError as error:
        return strings["settings_restore_failed"].format(code=type(error).__name__), False
    return strings["settings_restored"].format(when=f"{when:%d-%m-%Y %H:%M}"), True


def _toned(gr, text: str, tone: str):
    return gr.update(value=text, elem_classes=["answer", "ia-answer", f"tone-{tone}"])


def build_top(gr, app, language, section, ticker, snapshot: Callable) -> tuple:
    """The fold "Klaar voor gebruik?" and the "Zelftest" under it, made inside the section "Stand van de assistent" (see the module
    docstring). snapshot(language) gives (the settings, the state of the assistant, its case lines, its problems, the time of the page's
    clock) as the section reads them. Returns (the fold, [the events that read the block again])."""
    first = STRINGS["nl"]

    def ready_view(language_now: str):
        strings = STRINGS[language_now]
        settings, state, _, problems, now = snapshot(language_now)
        reading = any(problem.kind in ("copilot_down", "copilot_refused", "service_wait") for problem in problems)
        found = ready.lines(settings, ready.Assistant(state.mailbox, reading), ready.facts(settings, now), strings)
        return found, strings

    def ready_shown(language_now: str, open_it: bool = False) -> tuple:
        """The label of the fold and its lines; with `open_it` also whether it is open (the load): open while something needed is missing."""
        try:
            found, strings = ready_view(language_now)
        except (OSError, ValueError):
            return gr.update(), gr.update()
        fold = gr.update(label=ready.label(found, strings), **({"open": ready.is_open(found)} if open_it else {}))
        return fold, ready.html(found, strings)

    def ready_opened(language_now: str) -> tuple:
        return ready_shown(language_now, open_it=True)

    with gr.Accordion(first["ready_label_done"], open=False, elem_id="ready-fold", elem_classes=["ia-ready-fold"]) as fold:
        lead = gr.Markdown(first["ready_lead"], elem_classes=["ia-state-lead"], elem_id="ready-lead")
        body = gr.HTML("", elem_id="ready-rows", apply_default_css=False, container=False, padding=False, js_on_load=READY_JS)
    with gr.Column(elem_id="selftest-block", elem_classes=["ia-selftest"]):
        heading = gr.Markdown(f"### {first['selftest_title']}", elem_classes=["ia-compact-head"])
        intro = gr.Markdown(first["selftest_intro"], elem_classes=["ia-state-lead"])
        with gr.Row():
            button = gr.Button(first["selftest_button"], elem_id="selftest-button", scale=0)
            answer = gr.Markdown("", elem_id="selftest-answer", elem_classes=["answer"])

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

    events = [app.load(ready_opened, inputs=language, outputs=[fold, body], show_progress="hidden")]
    gr.on(triggers=[section.select], fn=ready_shown, inputs=language, outputs=[fold, body], show_progress="hidden")
    language.change(ready_shown, inputs=language, outputs=[fold, body], show_progress="hidden", queue=False)
    if ticker is not None:
        ticker.tick(ready_shown, inputs=language, outputs=[fold, body], show_progress="hidden")
    button.click(selftest_run, inputs=language, outputs=answer, show_progress="hidden", trigger_mode="once")

    def selftest_relabelled(language_now: str) -> tuple:
        strings = STRINGS[language_now]
        return strings["ready_lead"], f"### {strings['selftest_title']}", strings["selftest_intro"], gr.update(value=strings["selftest_button"]), ""

    language.change(selftest_relabelled, inputs=language, outputs=[lead, heading, intro, button, answer], show_progress="hidden", queue=False)
    return fold, events


def build_foot(gr, app, language, section, read: Callable, write: Callable, file: Path | None) -> list:
    """"Hulp nodig?": the field of who helps and the button that makes the help file, made at the foot of "Stand van de assistent".
    `read(strings)` and `write(build, strings)` are those of the settings tab. Returns the events of the save of the field, after which the
    head of the page is read again."""
    first = STRINGS["nl"]
    with gr.Column(elem_id="help-contact-block", elem_classes=["ia-help-block"]):
        heading = gr.Markdown(f"### {first['support_title']}", elem_classes=["ia-compact-head"])
        field = gr.Textbox(label=first["help_contact_label"], info=first["help_contact_hint"], max_lines=1, elem_id="help-contact",
                           elem_classes=["ia-row"])
        field_note = gr.Markdown("", elem_id="help-contact-note", elem_classes=["answer"])
        intro = gr.Markdown(first["support_intro"], elem_classes=["ia-state-lead"])
        with gr.Row():
            button = gr.Button(first["support_button"], elem_id="support-button", scale=0)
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
        return saved.help_contact or "", _toned(gr, strings["help_contact_saved"], "done")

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
    button.click(support_file_made, inputs=language, outputs=answer, show_progress="hidden", trigger_mode="once")

    def support_relabelled(language_now: str) -> tuple:
        strings = STRINGS[language_now]
        return (f"### {strings['support_title']}", gr.update(label=strings["help_contact_label"], info=strings["help_contact_hint"]), "",
                strings["support_intro"], gr.update(value=strings["support_button"]), "")

    language.change(support_relabelled, inputs=language, outputs=[heading, field, field_note, intro, button, answer], show_progress="hidden",
                    queue=False)
    return [saved]
