"""The section "Extra functies" of the settings tab as page components (see aid/review/extras.py for the table, the needs, the values and
the HTML of a row).

It does not import the page library: build is given `gr`, the page's own handle on it, as the other sections of aid/review/page.py are.
The functions stand in two columns under their group names. A row is made from the table: a switch (gr.Checkbox) that saves at once, and its
short name, a press on which shows what the function does and switches nothing. The explanation of the function that is chosen stands in one
pane beside the columns, or under its row in a narrow window: its full name and sentence, what it needs with its live state, the longer
help, and the fields that belong to it: the number of documents read together (gr.Radio, 1 to 4), which saves at once, the days that do
not count (gr.Textbox, one entry to a line, saved when the field is left, with the button that adds the Dutch public holidays), and for
standard_charges its list of words and its largest amount, while it is on. All explanations are in the page; aid/review/view_extras.py
lays them out and its script keeps which one is chosen, so that the server is asked nothing.

A switch saves only its own key through the page's write (update_settings_file keeps every other character of the file) and answers in one
line at the foot of the pane, which carries the setting it is about (ia-of-<setting>) and shows with that function alone; a switch whose
need is missing is refused with the reason and what to do, and is never turned on without working.

The head says how the advised functions stand (extras.ADVISED, a star in the list) and holds one button that turns on, in one save, those
that are off. What did not go on and why, and what still lacks something, comes in the pane; then the button that turns exactly
those off again takes its place while the page stays open. With the safe mode stands the button that says what it would have changed
(aid/safety_check.py), which runs only on its press, in the page's queue.

The rows come from extras.present(): a row whose setting the class Settings does not have is not made. build returns the section's tab and
the events whose saves change the state word of the rail (the page reads the rail again after them).
"""
from collections.abc import Callable
from datetime import date
from html import escape

from aid.review import extras
from aid.review.i18n import STRINGS
from aid.review.layout import both
from aid.settings import Settings

COLUMNS = (("read", "compare"), ("decide", "messages", "exact", "warn"))        # the groups of the two columns


def build(gr, app, language, settings_tab, read: Callable, write: Callable, ticker=None) -> tuple:
    """Make the section (see the module docstring); `read(strings)` gives (the settings, the line of a file that cannot be read) and
    `write(build, strings)` saves as in aid/review/page.py. Returns (the tab, the events of the saves)."""
    first = STRINGS["nl"]
    rows = extras.present()
    saves: list = []
    controls: dict[str, object] = {}          # setting -> its component
    needs: dict[str, object] = {}             # setting -> the html of its need
    heads: dict[str, object] = {}             # group -> its heading
    unders: dict[str, tuple[object, dict]] = {}   # setting -> (the column under its tick, {sub setting: its component})
    holiday_button = None

    trial_button = trial_answer = None

    def facts_now() -> extras.Facts:
        return extras.facts()

    def shown_value(extra: extras.Extra, settings: Settings):
        value = getattr(settings, extra.setting)
        if extra.kind == "tick":
            return bool(value)
        if extra.kind == "number":
            return str(value)
        return extras.shown_lines(settings)

    def need_html(extra: extras.Extra, settings: Settings, facts: extras.Facts) -> str:
        return extras.need_html(extras.need(extra, settings, facts), extra)

    def toned(text: str, ok: bool | None, about: str = "", more: tuple = ()):
        """An answer with its tone, that of information for ok None; about a function, by its setting, the answer shows with that one alone.
        `more` holds the classes of an answer whose parts have a tone of their own (ia-went, ia-lacks: aid/review/view_extras.py)."""
        tone = "info" if ok is None else "done" if ok else "problem"
        return gr.update(value=text, elem_classes=["answer", "ia-answer", f"tone-{tone}", *([f"ia-of-{about}"] if about else []), *more])

    def drawn(value: str, **more):
        """A part of the page that is the section's own HTML, without the frame of the page library."""
        return gr.HTML(value, apply_default_css=False, container=False, padding=False, js_on_load=None, **more)

    def two(key: str) -> str:
        """A fixed text in both languages, of which the page shows its own."""
        return f'<span class="ia-both">{both(key)}</span>'

    def row(extra: extras.Extra) -> None:
        """One function: its row in the list, and its explanation with what belongs to it."""
        nonlocal holiday_button, trial_button, trial_answer
        name = extra.setting
        label, sentence = first[f"extra:{name}:label"], first[f"extra:{name}:sentence"]
        with gr.Column(elem_classes=["ia-extra"], min_width=0):
            with gr.Row(elem_classes=["ia-extra-row"]):
                if extra.kind == "tick":             # its own label and sentence are for a screen reader
                    controls[name] = gr.Checkbox(value=False, label=label, info=sentence, elem_classes=["ia-tick", "ia-switch"], min_width=0,
                                                 elem_id=f"extra-{name}")
                drawn(extras.name_html(extra, name in starred), elem_classes=["ia-extra-named"])
            with gr.Column(elem_classes=["ia-extra-about", "ia-fields"], elem_id=f"extra-about-{name}", min_width=0):
                drawn(extras.about_html(extra))
                needs[name] = drawn("", elem_id=f"extra-need-{name}")
                drawn(extras.help_html(extra))
                if extra.kind == "number":
                    controls[name] = gr.Radio(choices=[str(n) for n in range(extras.PARALLEL[0], extras.PARALLEL[1] + 1)], value=str(extras.PARALLEL[0]),
                                              label=label, info=sentence, elem_classes=["ia-seg"], min_width=0, elem_id=f"extra-{name}")
                elif extra.kind == "lines":
                    controls[name] = gr.Textbox(label=label, info=first["extra_days_info"], placeholder="25-12-2026", lines=4, max_lines=8,
                                                min_width=0, elem_id=f"extra-{name}")
                    holiday_button = gr.Button(first["extra_holidays_button"], elem_id="extra-holidays")
                if name == "safety_mode":
                    trial_button = gr.Button(first["safety_trial_button"], elem_id="safety-trial")
                    trial_answer = gr.Markdown("", elem_id="safety-trial-answer", elem_classes=["answer"])
                if sub := extras.under_present(extra):
                    with gr.Column(visible=False, elem_classes=["ia-extra-under"], elem_id=f"extra-under-{name}", min_width=0) as column:
                        parts = {}
                        for part in sub:
                            words = part.endswith("_words")
                            parts[part] = gr.Textbox(label=first["extra_words_label" if words else "extra_max_label"], lines=5 if words else 1,
                                                     max_lines=8 if words else 1, min_width=0, elem_id=f"extra-{part}")
                        unders[name] = (column, parts)

    with gr.Tab(first["settings_section:extras"], id="extras") as tab:
        with gr.Row(elem_id="extras-head", elem_classes=["ia-head"]):
            with gr.Column(scale=1, min_width=0, elem_classes=["ia-head-text"]):
                drawn(f'<h2 class="ia-both">{both("settings_section:extras")}</h2>')
                with gr.Row(elem_classes=["ia-extras-line"]):
                    intro = gr.Markdown(two("extra_intro"), elem_id="extras-intro")
                    advised_unchanged = gr.Markdown(two("advised_unchanged"))
                with gr.Row(elem_id="extras-advised", elem_classes=["ia-extras-line"]):
                    drawn(f'<span class="ia-extra-star">{extras.STAR}</span>')
                    advised_title = gr.Markdown(two("advised_title"))
                    advised_list = gr.Markdown("", elem_id="advised-list")
                    advised_safety = gr.Markdown(two("advised_safety"), visible=False)
            with gr.Row(elem_classes=["ia-acts"]):
                advised_button = gr.Button(first["advised_button_one"], elem_id="advised-button", visible=False)
                back_button = gr.Button(first["advised_put_back"], elem_id="advised-back", visible=False)
        put_on = gr.State([])
        starred = {extra.setting for extra in extras.advised(facts_now())}
        with gr.Column(elem_id="extras-rows", min_width=0):
            for groups in COLUMNS:
                with gr.Column(elem_classes=["ia-extra-side"], min_width=0):
                    for group in groups:
                        members = [extra for extra in rows if extra.group == group]
                        if members:
                            heads[group] = gr.Markdown(f"### {two(f'extra_group:{group}')}", elem_classes=["ia-extra-head"])
                        for extra in members:
                            row(extra)
            with gr.Column(elem_id="extras-pane", min_width=0):          # the hint while nothing is chosen, and the answers
                advised_answer = gr.Markdown("", elem_id="advised-answer", elem_classes=["answer"])
                drawn(extras.hint_html(), elem_id="extras-hint")
                note = gr.Markdown("", elem_id="extras-note", elem_classes=["answer"])

    # --- reading what the file holds ---

    def sub_value(settings: Settings, name: str, language_now: str) -> str:
        return extras.words_text(settings, name) if name.endswith("_words") else extras.amount_text(settings, name, language_now)

    def extras_opened(language_now: str) -> tuple:
        """The section chosen, or the page loaded: every control as the file holds it (the settings in use while the file cannot be read),
        the columns under the ticks shown while their tick is on, and what each row needs."""
        strings = STRINGS[language_now]
        settings, _ = read(strings)
        facts = facts_now()
        out = [shown_value(extra, settings) for extra in rows]
        for extra in rows:
            if extra.setting in unders:
                out += [gr.update(visible=bool(getattr(settings, extra.setting)))]
                out += [sub_value(settings, name, language_now) for name in unders[extra.setting][1]]
        return (*out, *[need_html(extra, settings, facts) for extra in rows])

    watched = [controls[extra.setting] for extra in rows]
    under_outputs = []
    for extra in rows:
        if extra.setting in unders:
            under_outputs += [unders[extra.setting][0], *unders[extra.setting][1].values()]
    need_outputs = [needs[extra.setting] for extra in rows]

    def extras_needs_shown(language_now: str) -> tuple:
        """What each row needs, with its live state, read again from the file and this PC (the timer, the language switch)."""
        settings, _ = read(STRINGS[language_now])
        facts = facts_now()
        return tuple(need_html(extra, settings, facts) for extra in rows)

    # --- saving ---

    def refused_note(strings: dict, refused: str | None, about: str = ""):
        return toned(refused or strings["extra_refused_unreadable"], False, about)

    def make_tick(extra: extras.Extra):
        under = extra.setting in unders

        def extra_tick_saved(value, language_now: str) -> tuple:
            """A tick: written at once, alone. Refused, with the reason and what to do, while its need is missing. Gives the tick, the
            answer, the need and, for a tick with fields under it, whether they are shown."""
            strings = STRINGS[language_now]
            before, line = read(strings)
            current = shown_value(extra, before)
            facts = facts_now()
            if line is not None:
                out = (current, toned(line, False, extra.setting), need_html(extra, before, facts), gr.update())
            elif value and extras.need(extra, before, facts).refuses:
                why = strings[extras.refusal_key(extra, extras.need(extra, before, facts))]
                out = (False, toned(why, False, extra.setting), need_html(extra, before, facts), gr.update())
            else:
                saved, refused, _ = write(lambda held: extras.tick_values(extra, value), strings)
                if saved is None:
                    out = (current, refused_note(strings, refused, extra.setting), need_html(extra, before, facts), gr.update())
                else:
                    words = strings["extra_saved"]
                    idle = extras.IDLE_WITHOUT.get(extra.setting)
                    if idle and not value and getattr(saved, idle, False):
                        words = f"{words} {strings[f'extra_idle:{idle}']}"
                    out = (bool(getattr(saved, extra.setting)), toned(words, True, extra.setting), need_html(extra, saved, facts),
                           gr.update(visible=bool(getattr(saved, extra.setting))))
            return out if under else out[:3]
        return extra_tick_saved

    def make_number(extra: extras.Extra):
        def extra_number_saved(value, language_now: str) -> tuple:
            """The number of documents read together: written at once."""
            strings = STRINGS[language_now]
            before, line = read(strings)
            current = shown_value(extra, before)
            facts = facts_now()
            if line is not None:
                return current, toned(line, False, extra.setting), need_html(extra, before, facts)
            values, why = extras.number_values(extra, value)
            if why:
                return current, toned(strings[why], False, extra.setting), need_html(extra, before, facts)
            saved, refused, _ = write(lambda held: values, strings)
            if saved is None:
                return current, refused_note(strings, refused, extra.setting), need_html(extra, before, facts)
            return shown_value(extra, saved), toned(strings["extra_saved"], True, extra.setting), need_html(extra, saved, facts)
        return extra_number_saved

    def make_lines(extra: extras.Extra):
        def extra_lines_saved(text, language_now: str) -> tuple:
            """The days that do not count: written when the field is left, one entry to a line; a line the settings refuse is named by the
            label of the setting, never by its value."""
            strings = STRINGS[language_now]
            before, line = read(strings)
            if line is not None:
                return text, toned(line, False, extra.setting)
            held = extras.lines_values(extra.setting, text)
            if held[extra.setting] == list(getattr(before, extra.setting) or []):
                return gr.update(), gr.update()
            saved, refused, _ = write(lambda state: held, strings)
            if saved is None:
                return text, refused_note(strings, refused, extra.setting)
            return shown_value(extra, saved), toned(strings["extra_saved"], True, extra.setting)
        return extra_lines_saved

    def make_sub(extra: extras.Extra, name: str):
        def extra_sub_saved(text, language_now: str) -> tuple:
            """A list of words or an amount under a tick: written when the field is left."""
            strings = STRINGS[language_now]
            before, line = read(strings)
            if line is not None:
                return text, toned(line, False, extra.setting)
            if name.endswith("_words"):
                values, why = extras.lines_values(name, text), None
                if values[name] == list(getattr(before, name) or []):
                    return gr.update(), gr.update()
            else:
                values, why = extras.amount_values(name, text)
                if why:
                    return text, toned(strings[why], False, extra.setting)
                if values[name] == (None if getattr(before, name) in (None, "") else str(getattr(before, name))):
                    return gr.update(), gr.update()
            saved, refused, _ = write(lambda held: values, strings)
            if saved is None:
                return text, refused_note(strings, refused, extra.setting)
            return sub_value(saved, name, language_now), toned(strings["extra_saved"], True, extra.setting)
        return extra_sub_saved

    # --- the advised functions, in the head ---

    def short(strings: dict, names: list) -> str:
        return ", ".join(strings[f"extra:{name}:short"] for name in names)

    def advised_shown(language_now: str) -> tuple:
        """The line of the advised functions as the file stands: how many are off, or which when it is a few, and the button that turns them on,
        filled while most of them are off; or that all are on. What the assistant never does stands there always."""
        strings = STRINGS[language_now]
        settings, _ = read(strings)
        facts = facts_now()
        off = [extra.setting for extra in extras.advised_off(settings, facts)]
        words = strings["advised_button_one"] if len(off) == 1 else strings["advised_button_many"].format(n=len(off))
        return (extras.advised_words(off, len(extras.advised(facts))),
                gr.update(value=words, visible=bool(off), variant="primary" if len(off) > extras.NAMED else "secondary"),
                gr.update(value=two("advised_safety"), visible="safety_mode" in off), two("advised_unchanged"), two("advised_title"))

    def advised_pressed(held_on: list, language_now: str) -> tuple:
        """The one press: every advised function that is off, and whose need does not refuse it, in one save of those keys alone."""
        strings = STRINGS[language_now]
        _, line = read(strings)
        if line is not None:
            return toned(line, False), held_on or []
        facts = facts_now()
        went, refused_rows = [], []

        def values(held: Settings) -> dict:
            went.clear()
            refused_rows.clear()
            for extra in extras.advised_off(held, facts):
                found = extras.need(extra, held, facts)
                if found.refuses:
                    refused_rows.append((extra.setting, strings[extras.refusal_key(extra, found)]))
                else:
                    went.append(extra.setting)
            return {name: True for name in went}

        saved, refused, _ = write(values, strings)
        if saved is None:
            return refused_note(strings, refused), held_on or []
        words = []
        if went:
            many = len(went) > extras.NAMED
            words.append(strings["advised_on_many"].format(n=len(went)) if many else strings["advised_on"].format(names=short(strings, went)))
        words += [strings["advised_not"].format(name=strings[f"extra:{name}:short"], why=why) for name, why in refused_rows]
        lacking = [extra.setting for extra in extras.present() if extra.setting in went and extras.need(extra, saved, facts).state == "partly"]
        if lacking:
            words.append(strings["advised_partly"].format(names=short(strings, lacking)))
        parts = (*(("ia-went",) if went else ()), *(("ia-lacks",) if lacking else ()))
        return toned("\n\n".join(words), not refused_rows, more=parts), list(dict.fromkeys([*(held_on or []), *went]))

    def advised_put_back(held_on: list, language_now: str) -> tuple:
        """"Zet ze weer uit": the functions that the press turned on and that are on still, in one save, each counted once."""
        strings = STRINGS[language_now]
        _, line = read(strings)
        if line is not None:
            return toned(line, False), held_on
        back: list[str] = []

        def values(held: Settings) -> dict:
            back[:] = [name for name in dict.fromkeys(held_on) if getattr(held, name, False)]
            return {name: False for name in back}

        saved, refused, _ = write(values, strings)
        if saved is None:
            return refused_note(strings, refused), held_on
        key = "advised_put_back_done_one" if len(back) == 1 else "advised_put_back_done"
        return toned(strings[key].format(n=len(back)), True), []

    def advised_back_shown(held_on: list):
        return gr.update(visible=bool(held_on))

    advised_outputs = [advised_list, advised_button, advised_safety, advised_unchanged, advised_title]

    for extra in rows:
        control = controls[extra.setting]
        if extra.kind == "tick":
            column = [unders[extra.setting][0]] if extra.setting in unders else []
            event = control.input(make_tick(extra), inputs=[control, language], outputs=[control, note, needs[extra.setting], *column],
                                  show_progress="hidden")
            saves.append(event)
            if extra.setting in extras.IDLE_WITHOUT:          # the row that works with this one says at once what it lacks
                event.then(extras_needs_shown, inputs=language, outputs=need_outputs, show_progress="hidden")
            if extra.setting in extras.ADVISED:
                event.then(advised_shown, inputs=language, outputs=advised_outputs, show_progress="hidden")
        elif extra.kind == "number":
            saves.append(control.input(make_number(extra), inputs=[control, language], outputs=[control, note, needs[extra.setting]],
                                       show_progress="hidden"))
        else:
            saves.append(control.blur(make_lines(extra), inputs=[control, language], outputs=[control, note], show_progress="hidden"))
        for name, part in unders.get(extra.setting, (None, {}))[1].items():
            saves.append(part.blur(make_sub(extra, name), inputs=[part, language], outputs=[part, note], show_progress="hidden"))

    if holiday_button is not None:
        days = controls["non_working_days"]

        def extras_holidays_saved(text, language_now: str) -> tuple:
            """The button: the Dutch public holidays of this year and the next are put in the field after what stands there, and saved at
            once like any entry, with the sentence that says which days are left out."""
            strings = STRINGS[language_now]
            before, line = read(strings)
            if line is not None:
                return text, toned(line, False, "non_working_days")
            added = extras.with_holidays(text, date.today())
            saved, refused, _ = write(lambda held: extras.lines_values("non_working_days", added), strings)
            if saved is None:
                return added, refused_note(strings, refused, "non_working_days")
            return extras.shown_lines(saved), toned(f"{strings['extra_holidays_added']} {strings['extra_holidays_note']}", True, "non_working_days")

        saves.append(holiday_button.click(extras_holidays_saved, inputs=[days, language], outputs=[days, note], show_progress="hidden"))

    for button, fn in ((advised_button, advised_pressed), (back_button, advised_put_back)):
        event = button.click(fn, inputs=[put_on, language], outputs=[advised_answer, put_on], show_progress="hidden", trigger_mode="once")
        saves.append(event)
        event.then(advised_back_shown, inputs=put_on, outputs=back_button, show_progress="hidden")
        event.then(advised_shown, inputs=language, outputs=advised_outputs, show_progress="hidden")
        event.then(extras_opened, inputs=language, outputs=[*watched, *under_outputs, *need_outputs], show_progress="hidden")

    if trial_button is not None:
        def safety_trial(language_now: str):
            """The button under the safe mode: first the line to wait, then the one sentence of the trial (it changes nothing)."""
            from aid import safety_check
            strings = STRINGS[language_now]
            yield toned(strings["safety_trial_wait"], None)
            settings, line = read(strings)
            yield toned(line, False) if line is not None else toned(escape(safety_check.page_sentence(settings, language_now)), None)

        trial_button.click(safety_trial, inputs=language, outputs=trial_answer, show_progress="hidden", trigger_mode="once")

    # --- opening, the timer and the language ---

    outputs = [*watched, *under_outputs, *need_outputs]
    gr.on(triggers=[app.load, tab.select, settings_tab.select, *([ticker.tick] if ticker is not None else [])], fn=advised_shown,
          inputs=language, outputs=advised_outputs, show_progress="hidden")
    language.change(advised_shown, inputs=language, outputs=advised_outputs, show_progress="hidden", queue=False)
    gr.on(triggers=[app.load, tab.select, settings_tab.select], fn=extras_opened, inputs=language, outputs=outputs, show_progress="hidden")
    gr.on(triggers=[language.change, *([ticker.tick] if ticker is not None else [])], fn=extras_needs_shown, inputs=language, outputs=need_outputs,
          show_progress="hidden", queue=False)

    def extras_relabelled(language_now: str) -> tuple:
        """The language switch: the texts of the section in the language, the answer emptied."""
        strings = STRINGS[language_now]
        out = [two("extra_intro"), ""]
        out += [f"### {two(f'extra_group:{group}')}" for group in heads]
        for extra in rows:
            info = strings["extra_days_info" if extra.kind == "lines" else f"extra:{extra.setting}:sentence"]
            out.append(gr.update(label=strings[f"extra:{extra.setting}:label"], info=info))
        for extra in rows:
            for name in unders.get(extra.setting, (None, {}))[1]:
                out.append(gr.update(label=strings["extra_words_label" if name.endswith("_words") else "extra_max_label"]))
        if holiday_button is not None:
            out.append(gr.update(value=strings["extra_holidays_button"]))
        out += [gr.update(value=strings["advised_put_back"]), ""]
        if trial_button is not None:
            out += [gr.update(value=strings["safety_trial_button"]), ""]
        return tuple(out)

    relabel_outputs = [intro, note, *heads.values(), *watched]
    for extra in rows:
        relabel_outputs += list(unders.get(extra.setting, (None, {}))[1].values())
    if holiday_button is not None:
        relabel_outputs.append(holiday_button)
    relabel_outputs += [back_button, advised_answer]
    if trial_button is not None:
        relabel_outputs += [trial_button, trial_answer]
    language.change(extras_relabelled, inputs=language, outputs=relabel_outputs, show_progress="hidden", queue=False)

    def extras_tab_labelled(language_now: str) -> dict:
        """The language switch: the label of the section."""
        return gr.update(label=STRINGS[language_now]["settings_section:extras"])

    language.change(extras_tab_labelled, inputs=language, outputs=tab, show_progress="hidden", queue=False)
    return tab, saves, controls
