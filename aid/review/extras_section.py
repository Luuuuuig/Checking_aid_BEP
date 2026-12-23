"""The section "Extra functies" of the settings tab as page components (see aid/review/extras.py for the table, the needs and the values).

It does not import the page library: build is given `gr`, the page's own handle on it, as the other sections of aid/review/page.py are.
Every row is made from the table: a tick (gr.Checkbox) that saves at once, the number of documents read together (gr.Radio, 1 to 4) that
saves at once, the days that do not count (gr.Textbox, one entry to a line, saved when the field is left, with the button that adds the
Dutch public holidays), and under the tick of standard_charges its list of words and its largest amount, shown while it is on. Under each
row stands what it needs with its live state, and a closed "?" holds the longer help. A tick saves only its own key through the page's
write (update_settings_file keeps every other character of the file) and answers in one line under the heading; a tick whose need is
missing is refused with the reason and what to do, and is never switched on without working. The answer of the section is one line, the
one that the other switches of the page give.

At the top stands the block "Aanbevolen voor de start": the advised functions (extras.ADVISED) that are off, and one button that turns
them on in one save, with what did not go on and why, and beside its answer the button that turns exactly those off again while the page
stays open. Each advised row carries the chip "Aanbevolen" (the class ia-advised). Under the safe mode stands the button that says what
it would have changed (aid/safety_check.py), which runs only on its press, in the page's queue.

The rows come from extras.present(): a row whose setting the class Settings does not have is not made. build returns the section's tab and
the events whose saves change the state word of the rail (the page reads the rail again after them).
"""
from collections.abc import Callable
from datetime import date
from html import escape

from aid.review import extras
from aid.review.i18n import STRINGS
from aid.settings import Settings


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

    def need_html(extra: extras.Extra, settings: Settings, language_now: str, facts: extras.Facts) -> str:
        return extras.need_html(extras.need(extra, settings, facts), extra, STRINGS[language_now])

    def toned(text: str, ok: bool):
        classes = ["answer", "ia-answer", f"tone-{'done' if ok else 'problem'}"]
        return gr.update(value=text, elem_classes=classes)

    with gr.Tab(first["settings_section:extras"], id="extras") as tab:
        intro = gr.Markdown(first["extra_intro"], elem_id="extras-intro", elem_classes=["ia-extras-intro"])
        with gr.Column(elem_id="advised-block", elem_classes=["ia-advised-block"]):
            advised_title = gr.Markdown(f"### {first['advised_title']}", elem_classes=["ia-compact-head", "ia-extra-head"])
            advised_list = gr.Markdown("", elem_id="advised-list", elem_classes=["ia-advised-list"])
            advised_safety = gr.Markdown(first["advised_safety"], elem_classes=["ia-advised-line"], visible=False)
            with gr.Row():
                advised_button = gr.Button(first["advised_button_one"], elem_id="advised-button", scale=0, visible=False)
                back_button = gr.Button(first["advised_put_back"], elem_id="advised-back", scale=0, visible=False)
            advised_answer = gr.Markdown("", elem_id="advised-answer", elem_classes=["answer"])
            advised_unchanged = gr.Markdown(first["advised_unchanged"], elem_classes=["ia-advised-line"], visible=False)
            put_on = gr.State([])
        note = gr.Markdown("", elem_id="extras-note", elem_classes=["answer"])
        chipped = {extra.setting for extra in extras.advised(facts_now())}
        with gr.Column(elem_id="extras-rows"):
            for group in extras.GROUPS:
                members = [extra for extra in rows if extra.group == group]
                if not members:
                    continue
                heads[group] = gr.Markdown(f"### {first[f'extra_group:{group}']}", elem_classes=["ia-compact-head", "ia-extra-head"])
                for extra in members:
                    label, sentence = first[f"extra:{extra.setting}:label"], first[f"extra:{extra.setting}:sentence"]
                    classes = ["ia-row", "ia-check-row", "ia-extra-row", *(["ia-advised"] if extra.setting in chipped else [])]
                    if extra.kind == "tick":
                        controls[extra.setting] = gr.Checkbox(value=False, label=label, info=sentence, elem_classes=classes,
                                                              elem_id=f"extra-{extra.setting}")
                    elif extra.kind == "number":
                        controls[extra.setting] = gr.Radio(choices=[str(n) for n in range(extras.PARALLEL[0], extras.PARALLEL[1] + 1)],
                                                           value=str(extras.PARALLEL[0]), label=label, info=sentence,
                                                           elem_classes=["ia-row", "ia-extra-row"], elem_id=f"extra-{extra.setting}")
                    else:
                        controls[extra.setting] = gr.Textbox(label=label, info=f"{sentence} {first['extra_days_info']}", lines=4, max_lines=8,
                                                             elem_classes=["ia-row", "ia-extra-row"], elem_id=f"extra-{extra.setting}")
                        holiday_button = gr.Button(first["extra_holidays_button"], size="sm", elem_id="extra-holidays", elem_classes=["ia-extra-button"])
                    needs[extra.setting] = gr.HTML("", elem_classes=["ia-need-block"], apply_default_css=False, container=False, padding=False,
                                                   js_on_load=None, elem_id=f"extra-need-{extra.setting}")
                    gr.HTML(extras.help_fold_html(extra.setting), elem_classes=["ia-more-block"], apply_default_css=False, container=False,
                            padding=False, js_on_load=None)
                    if extra.setting == "safety_mode":
                        trial_button = gr.Button(first["safety_trial_button"], size="sm", elem_id="safety-trial", elem_classes=["ia-extra-button"])
                        trial_answer = gr.Markdown("", elem_id="safety-trial-answer", elem_classes=["answer"])
                    if sub := extras.under_present(extra):
                        with gr.Column(visible=False, elem_classes=["ia-extra-under"], elem_id=f"extra-under-{extra.setting}") as column:
                            parts = {}
                            for name in sub:
                                kind_words = name.endswith("_words")
                                parts[name] = gr.Textbox(label=first["extra_words_label" if kind_words else "extra_max_label"],
                                                         lines=3 if kind_words else 1, max_lines=8 if kind_words else 1,
                                                         elem_classes=["ia-row", "ia-extra-row"], elem_id=f"extra-{name}")
                            unders[extra.setting] = (column, parts)

    # --- reading what the file holds ---

    def sub_value(settings: Settings, name: str) -> str:
        return extras.words_text(settings, name) if name.endswith("_words") else extras.amount_text(settings, name)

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
                out += [sub_value(settings, name) for name in unders[extra.setting][1]]
        return (*out, *[need_html(extra, settings, language_now, facts) for extra in rows])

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
        return tuple(need_html(extra, settings, language_now, facts) for extra in rows)

    # --- saving ---

    def refused_note(strings: dict, refused: str | None):
        return toned(refused or strings["extra_refused_unreadable"], False)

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
                out = (current, toned(line, False), need_html(extra, before, language_now, facts), gr.update())
            elif value and extras.need(extra, before, facts).refuses:
                why = strings[extras.refusal_key(extra, extras.need(extra, before, facts))]
                out = (False, toned(why, False), need_html(extra, before, language_now, facts), gr.update())
            else:
                saved, refused, _ = write(lambda held: extras.tick_values(extra, value), strings)
                if saved is None:
                    out = (current, refused_note(strings, refused), need_html(extra, before, language_now, facts), gr.update())
                else:
                    words = strings["extra_saved"]
                    idle = extras.IDLE_WITHOUT.get(extra.setting)
                    if idle and not value and getattr(saved, idle, False):
                        words = f"{words} {strings[f'extra_idle:{idle}']}"
                    out = (bool(getattr(saved, extra.setting)), toned(words, True), need_html(extra, saved, language_now, facts),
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
                return current, toned(line, False), need_html(extra, before, language_now, facts)
            values, why = extras.number_values(extra, value)
            if why:
                return current, toned(strings[why], False), need_html(extra, before, language_now, facts)
            saved, refused, _ = write(lambda held: values, strings)
            if saved is None:
                return current, refused_note(strings, refused), need_html(extra, before, language_now, facts)
            return shown_value(extra, saved), toned(strings["extra_saved"], True), need_html(extra, saved, language_now, facts)
        return extra_number_saved

    def make_lines(extra: extras.Extra):
        def extra_lines_saved(text, language_now: str) -> tuple:
            """The days that do not count: written when the field is left, one entry to a line; a line the settings refuse is named by the
            label of the setting, never by its value."""
            strings = STRINGS[language_now]
            before, line = read(strings)
            if line is not None:
                return text, toned(line, False)
            held = extras.lines_values(extra.setting, text)
            if held[extra.setting] == list(getattr(before, extra.setting) or []):
                return gr.update(), gr.update()
            saved, refused, _ = write(lambda state: held, strings)
            if saved is None:
                return text, refused_note(strings, refused)
            return shown_value(extra, saved), toned(strings["extra_saved"], True)
        return extra_lines_saved

    def make_sub(extra: extras.Extra, name: str):
        def extra_sub_saved(text, language_now: str) -> tuple:
            """A list of words or an amount under a tick: written when the field is left."""
            strings = STRINGS[language_now]
            before, line = read(strings)
            if line is not None:
                return text, toned(line, False)
            if name.endswith("_words"):
                values, why = extras.lines_values(name, text), None
                if values[name] == list(getattr(before, name) or []):
                    return gr.update(), gr.update()
            else:
                values, why = extras.amount_values(name, text)
                if why:
                    return text, toned(strings[why], False)
                if values[name] == (None if getattr(before, name) in (None, "") else str(getattr(before, name))):
                    return gr.update(), gr.update()
            saved, refused, _ = write(lambda held: values, strings)
            if saved is None:
                return text, refused_note(strings, refused)
            return sub_value(saved, name), toned(strings["extra_saved"], True)
        return extra_sub_saved

    # --- the block of the advised functions ---

    def short(strings: dict, names: list) -> str:
        return ", ".join(strings[f"extra:{name}:short"] for name in names)

    def advised_shown(language_now: str) -> tuple:
        """The block as the file stands: the advised functions that are off, the button with their number, or the one line that all are on."""
        strings = STRINGS[language_now]
        settings, _ = read(strings)
        off = [extra.setting for extra in extras.advised_off(settings, facts_now())]
        shown = strings["advised_off"].format(names=short(strings, off)) if off else strings["advised_all_on"]
        words = strings["advised_button_one"] if len(off) == 1 else strings["advised_button_many"].format(n=len(off))
        return (shown, gr.update(value=words, visible=bool(off)), gr.update(value=strings["advised_safety"], visible="safety_mode" in off),
                gr.update(value=strings["advised_unchanged"], visible=bool(off)), gr.update(value=f"### {strings['advised_title']}", visible=bool(off)))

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
        words = [strings["advised_on"].format(names=short(strings, went))] if went else []
        words += [strings["advised_not"].format(name=strings[f"extra:{name}:short"], why=why) for name, why in refused_rows]
        if any(extras.need(extra, saved, facts).state == "partly" for extra in extras.present() if extra.setting in went):
            words.append(strings["advised_partly"])
        return toned(" ".join(words), not refused_rows), list(dict.fromkeys([*(held_on or []), *went]))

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
                return text, toned(line, False)
            added = extras.with_holidays(text, date.today())
            saved, refused, _ = write(lambda held: extras.lines_values("non_working_days", added), strings)
            if saved is None:
                return added, refused_note(strings, refused)
            return extras.shown_lines(saved), toned(f"{strings['extra_holidays_added']} {strings['extra_holidays_note']}", True)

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
            yield toned(strings["safety_trial_wait"], True)
            settings, line = read(strings)
            yield toned(line, False) if line is not None else toned(escape(safety_check.page_sentence(settings, language_now)), True)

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
        out = [strings["extra_intro"], ""]
        out += [f"### {strings[f'extra_group:{group}']}" for group in heads]
        for extra in rows:
            label, sentence = strings[f"extra:{extra.setting}:label"], strings[f"extra:{extra.setting}:sentence"]
            if extra.kind == "lines":
                sentence = f"{sentence} {strings['extra_days_info']}"
            out.append(gr.update(label=label, info=sentence))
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
