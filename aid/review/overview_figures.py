"""The figures on the tab "Overzicht" of the review page (aid/review/overview_tab.py builds it), each a view of the tab: "Wat de assistent
deed" (aid/review/activity.py) and "Cijfers per leverancier" (aid/review/supplier_figures.py). It takes `gr` as a parameter, as the other
tabs of the page do, and imports no page library itself. It only reads, but for the file for Excel that a press writes.

What is read, and when. What stands under the title of a view is a fold of the page library, closed at first and with its label out of
sight; the script of the tab opens it the first time the view is shown, and it stays open (aid/review/overview_page.py). A fold is read when
it is opened, and again after "Lijst vernieuwen" or a choice in it while it is open; never when the page is built or loaded, and never by
the timer. Until the first read is done it holds a waiting line; a read that fails is one line in its place.

"Wat de assistent deed" is counted by week (at first) or by month; at most SHOWN periods are drawn, "Toon alle 20 weken" draws the others
too.

"Cijfers per leverancier" counts the orders sent from a first to a last day, both included, typed as the date of the old orders is: at
first from 1 January of this year to today (an empty field is that day again). One supplier can be chosen among those of the period (at
first all of them). A day that cannot be read, or a first day after the last, is said, and nothing is read.

The file for Excel. "Bewaren voor Excel" writes the table into the folder "overzichten" of the cases folder (the module of the
figures; the activity's file holds all periods, the suppliers' file what is shown), says in words where the file stands and offers a copy
of it to download, which `serve` makes in the page library's own temporary folder (aid/review/page.py, _served). A file that cannot be
written, as when Excel holds it open, is one sentence. A new read takes the offer of the file before away.

The language switch draws what is shown again in the other language, the answer of the last save included, and closes nothing.
"""
from collections.abc import Callable
from datetime import date
from html import escape
from pathlib import Path

from aid.po_store import PoStore
from aid.review import activity, overview, overview_page, supplier_figures
from aid.review.i18n import STRINGS

SHOWN = 12                                       # the periods drawn before "Toon alle 20 weken"
BY = ("week", "month")                           # the ways to count
EVERY = "all"                                    # the value of "alle leveranciers" in the choice of a supplier
UNNAMED = "-"                                    # the value of the orders whose supplier the store does not name
NAMED = "s:"                                     # before a supplier's name, so that no name is taken for the two values above


def unread() -> dict:
    """The state of a fold before it was opened: closed, not read, only the first periods, the choices not read yet, no answer and no file."""
    return {"open": False, "read": False, "all": False, "asked": None, "said": None, "file": None}


def said_html(language: str, said: list | None) -> str:
    """The answer of the last press in the language: [the key of its words, the folder, the class of an error or the example day, whether it
    is a fault]."""
    if said is None:
        return ""
    key, value, _ = said
    return STRINGS[language][key].format(folder=overview.literal(value), code=value, example=value)


def waiting(language: str) -> str:
    return f'<p class="ia-state"><span>{escape(STRINGS[language]["overview_figures_loading"])}</span></p>'


def _view_html(gr, value: str, name: str):
    """HTML of the page itself whose pieces take places of their own in the grid of their view (aid/review/overview_css.py)."""
    return gr.HTML(value, elem_id=name, elem_classes=["ia-ov-through"], apply_default_css=False, container=False, padding=False, js_on_load=None)


def value_of(supplier: str | None) -> str:
    """The value of a supplier in the choice of the fold."""
    return UNNAMED if supplier is None else NAMED + supplier


def supplier_choices(strings: dict, found: list, chosen: str) -> list[tuple[str, str]]:
    """All suppliers, then those of the period by name, and the chosen one when the period holds no order of it."""
    choices = [(strings["overview_figures_all"], EVERY)]
    choices += [(strings["figures_supplier_none"] if one.supplier is None else one.supplier, value_of(one.supplier)) for one in found]
    if chosen not in {value for _, value in choices}:
        label = strings["figures_supplier_none"] if chosen == UNNAMED else chosen.removeprefix(NAMED)
        choices.append((label, chosen))
    return choices


def period(from_text: str | None, to_text: str | None, today: date) -> tuple[date | None, date | None, list | None]:
    """The first and the last day that were typed (an empty field: 1 January of this year, today), and what is wrong with them as the
    answer of the fold, or None."""
    first = overview.parse_day(from_text) if (from_text or "").strip() else date(today.year, 1, 1)
    last = overview.parse_day(to_text) if (to_text or "").strip() else today
    if first is None or last is None:
        return first, last, ["overview_all_unreadable", overview.day_text(today.replace(day=1)), True]
    return first, last, ["overview_figures_order", "", True] if first > last else None


def _no_file(gr) -> dict:
    return gr.update(value=None, visible=False)


def saved(gr, strings: dict, write: Callable[[], Path], serve: Callable[[Path, str], str]) -> tuple[list, dict]:
    """A file written with `write` and offered: (what to say, the button that downloads it). A file that cannot be written says the
    sentence about Excel holding it open, and nothing is offered."""
    try:
        path = write()
        copy = serve(path, path.name)
    except OSError:
        return ["figures_file_failed", "", True], _no_file(gr)
    except Exception as error:
        return ["settings_failed", type(error).__name__, True], _no_file(gr)
    return (["overview_figures_saved", str(path.parent), False],
            gr.update(value=copy, label=strings["overview_figures_download"].format(name=path.name), visible=True))


def build_activity(gr, language, live, cases_root: Path, refresh, serve: Callable[[Path, str], str]) -> None:
    """The fold "Wat de assistent deed" with its events. `live` gives the Deps as they are now, `cases_root` is the folder of the cases,
    `refresh` the button "Lijst vernieuwen" and `serve` gives a copy of a file that the page library may serve."""
    first = STRINGS["nl"]
    cases = Path(cases_root)

    def ways(strings: dict) -> list[tuple[str, str]]:
        return [(strings[f"figures_by:{by}"], by) for by in BY]

    def drawn(language_now: str, st: dict, by: str | None) -> tuple:
        """(The table as the files are now, "Toon alle 20 weken" shown while there are more periods than drawn, the state)."""
        try:
            deps = live.now()
            found = activity.periods(cases, deps.clock(), by if by in BY else "week")
            markup = activity.html(found if st["all"] else found[:SHOWN], STRINGS[language_now])
        except Exception as error:
            return overview.failed_line(language_now, type(error).__name__), gr.update(visible=False), {**st, "read": True}
        words = STRINGS[language_now][f"overview_figures_more:{by if by in BY else 'week'}"].format(n=len(found))
        return markup, gr.update(visible=not st["all"] and len(found) > SHOWN, value=words), {**st, "read": True}

    def again(language_now: str, st: dict, by: str | None) -> tuple:
        """The table read again, the offer of the file before taken away."""
        table, more, st = drawn(language_now, st, by)
        return table, more, "", _no_file(gr), {**st, "said": None, "file": None}

    def unchanged(st: dict) -> tuple:
        return gr.update(), gr.update(), gr.update(), gr.update(), st

    def overview_activity_opened(language_now: str, st: dict | None, by: str | None) -> tuple:
        """The fold opened: read."""
        return again(language_now, {**unread(), **(st or {}), "open": True}, by)

    def overview_activity_closed(st: dict | None) -> dict:
        return {**unread(), **(st or {}), "open": False}

    def overview_activity_refreshed(language_now: str, st: dict | None, by: str | None) -> tuple:
        """"Lijst vernieuwen": read again while the fold is open."""
        st = {**unread(), **(st or {})}
        return again(language_now, st, by) if st["open"] else unchanged(st)

    def overview_activity_counted(language_now: str, st: dict | None, by: str | None) -> tuple:
        """Per week or per month chosen: the first periods of that way."""
        return overview_activity_refreshed(language_now, {**unread(), **(st or {}), "all": False}, by)

    def overview_activity_all(language_now: str, st: dict | None, by: str | None) -> tuple:
        """"Toon alle 20 weken": the older periods too."""
        st = {**unread(), **(st or {}), "all": True}
        if not st["open"]:
            return unchanged(st)
        table, more, st = drawn(language_now, st, by)
        return table, more, gr.update(), gr.update(), st

    def overview_activity_saved(language_now: str, st: dict | None, by: str | None) -> tuple:
        """"Bewaren voor Excel": the table of all periods written and offered: (the answer, the download, the state)."""
        strings = STRINGS[language_now]
        st = {**unread(), **(st or {})}

        def write() -> Path:
            now = live.now().clock()
            return activity.save(cases, activity.periods(cases, now, by if by in BY else "week"), strings, now)

        said, download = saved(gr, strings, write, serve)
        return said_html(language_now, said), download, {**st, "said": said, "file": download.get("value")}

    def overview_activity_relabel(language_now: str, st: dict | None, by: str | None) -> tuple:
        """The language switched: the fold's words, and the table and the answer drawn again in it once it was read."""
        strings = STRINGS[language_now]
        st = {**unread(), **(st or {})}
        table, more, st = drawn(language_now, st, by) if st["read"] else (gr.update(), gr.update(), st)
        download = gr.update(label=strings["overview_figures_download"].format(name=Path(st["file"]).name)) if st["file"] else gr.update()
        return (gr.update(label=strings["figures_title"]), gr.update(choices=ways(strings), label=strings["overview_figures_by"]),
                gr.update(value=strings["overview_figures_save"]), said_html(language_now, st["said"]), download, table, more, st)

    with gr.Accordion(first["figures_title"], open=False, elem_id="overview-activity-fold") as fold, \
            gr.Column(elem_classes=["ia-ov-view"]):
        _view_html(gr, overview_page.activity_head(), "overview-activity-head")
        save = gr.Button(first["overview_figures_save"], elem_id="overview-activity-save", elem_classes=["ia-ov-save"], scale=0, min_width=0)
        with gr.Row(elem_classes=["ia-ov-kept"]):
            note = gr.Markdown("", elem_id="overview-activity-note", elem_classes=["answer", "ia-ov-note"])
            download = gr.DownloadButton("", elem_id="overview-activity-download", scale=0, min_width=0, visible=False,
                                         elem_classes=["ia-ov-word"])
        with gr.Row(elem_classes=["ia-ov-bar"]):
            by = gr.Radio(ways(first), value="week", label=first["overview_figures_by"], elem_id="overview-activity-by", elem_classes=["ia-seg"])
            more = gr.Button("", elem_id="overview-activity-more", scale=0, min_width=0, visible=False, elem_classes=["ia-ov-word"])
        table = _view_html(gr, waiting("nl"), "overview-activity-table")
    state = gr.State(unread())
    read = {"inputs": [language, state, by], "outputs": [table, more, note, download, state], "show_progress_on": [table]}
    fold.expand(overview_activity_opened, **read)
    fold.collapse(overview_activity_closed, inputs=state, outputs=state, show_progress="hidden", queue=False)
    refresh.click(overview_activity_refreshed, **read)
    by.input(overview_activity_counted, **read)
    more.click(overview_activity_all, **read)
    save.click(overview_activity_saved, inputs=[language, state, by], outputs=[note, download, state], show_progress_on=[note])
    language.change(overview_activity_relabel, inputs=[language, state, by],
                    outputs=[fold, by, save, note, download, table, more, state], show_progress="hidden", queue=False)


def build_suppliers(gr, language, live, cases_root: Path, refresh, serve: Callable[[Path, str], str]) -> None:
    """The fold "Cijfers per leverancier" with its events (see build_activity for what it is given)."""
    first = STRINGS["nl"]
    cases = Path(cases_root)

    def figures_of(deps, first_day: date, last_day: date) -> list:
        return supplier_figures.figures(PoStore(deps.settings.po_store_root), cases, deps.settings, first_day, last_day, deps.clock().date())

    def chosen_of(found: list, chosen: str) -> list:
        return found if chosen == EVERY else [one for one in found if value_of(one.supplier) == chosen]

    def drawn(language_now: str, st: dict, from_text: str | None, to_text: str | None, chosen: str | None) -> tuple:
        """(The first day, the last day, the choice of a supplier, the answer, the offer of a file, the table, the state), read again."""
        strings = STRINGS[language_now]
        chosen = chosen if isinstance(chosen, str) and chosen else EVERY
        st = {**st, "said": None, "file": None}
        try:
            deps = live.now()
            first_day, last_day, problem = period(from_text, to_text, deps.clock().date())
            days = [overview.day_text(day) if day is not None else gr.update() for day in (first_day, last_day)]
            if problem is not None:
                return (*days, gr.update(), said_html(language_now, problem), _no_file(gr), gr.update(), {**st, "said": problem})
            found = figures_of(deps, first_day, last_day)
            markup = supplier_figures.html(chosen_of(found, chosen), strings, first_day, last_day)
        except Exception as error:
            return (gr.update(), gr.update(), gr.update(), "", _no_file(gr), overview.failed_line(language_now, type(error).__name__),
                    {**st, "read": True, "asked": None})
        return (*days, gr.update(choices=supplier_choices(strings, found, chosen), value=chosen), "", _no_file(gr), markup,
                {**st, "read": True, "asked": [days[0], days[1], chosen]})

    def unchanged(st: dict) -> tuple:
        return (gr.update(),) * 6 + (st,)

    def overview_suppliers_opened(language_now: str, st: dict | None, from_text: str, to_text: str, chosen: str) -> tuple:
        """The fold opened: the two days filled in while they are empty, and read."""
        return drawn(language_now, {**unread(), **(st or {}), "open": True}, from_text, to_text, chosen)

    def overview_suppliers_closed(st: dict | None) -> dict:
        return {**unread(), **(st or {}), "open": False}

    def overview_suppliers_read(language_now: str, st: dict | None, from_text: str, to_text: str, chosen: str) -> tuple:
        """"Tonen", Enter in a day, a supplier chosen or "Lijst vernieuwen": read again while the fold is open."""
        st = {**unread(), **(st or {})}
        return drawn(language_now, st, from_text, to_text, chosen) if st["open"] else unchanged(st)

    def overview_suppliers_saved(language_now: str, st: dict | None, from_text: str, to_text: str, chosen: str) -> tuple:
        """"Bewaren voor Excel": the table of the period and the supplier written and offered: (answer, download, state)."""
        strings = STRINGS[language_now]
        st = {**unread(), **(st or {})}
        chosen = chosen if isinstance(chosen, str) and chosen else EVERY
        try:
            deps = live.now()
            first_day, last_day, problem = period(from_text, to_text, deps.clock().date())
        except Exception as error:
            deps, problem = None, ["settings_failed", type(error).__name__, True]
        if problem is not None:
            return said_html(language_now, problem), _no_file(gr), {**st, "said": problem, "file": None}

        def write() -> Path:
            return supplier_figures.save(cases, chosen_of(figures_of(deps, first_day, last_day), chosen), strings, first_day, last_day)

        said, download = saved(gr, strings, write, serve)
        return said_html(language_now, said), download, {**st, "said": said, "file": download.get("value")}

    def overview_suppliers_relabel(language_now: str, st: dict | None) -> tuple:
        """The language switched: the fold's words, and the table, the choices and the answer drawn again in it once it was read."""
        strings = STRINGS[language_now]
        st = {**unread(), **(st or {})}
        supplier_now, table = gr.update(label=strings["overview_figures_supplier"], choices=supplier_choices(strings, [], EVERY)), gr.update()
        if st["asked"] is not None:
            from_text, to_text, chosen = st["asked"]
            try:
                deps = live.now()
                first_day, last_day, _ = period(from_text, to_text, deps.clock().date())
                found = figures_of(deps, first_day, last_day)
                table = supplier_figures.html(chosen_of(found, chosen), strings, first_day, last_day)
                supplier_now = gr.update(label=strings["overview_figures_supplier"], choices=supplier_choices(strings, found, chosen))
            except Exception as error:
                table = overview.failed_line(language_now, type(error).__name__)
        download = gr.update(label=strings["overview_figures_download"].format(name=Path(st["file"]).name)) if st["file"] else gr.update()
        return (gr.update(label=strings["figures_sup_title"]), gr.update(label=strings["overview_figures_from"]),
                gr.update(label=strings["overview_figures_to"]), supplier_now, gr.update(value=strings["overview_figures_show"]),
                gr.update(value=strings["overview_figures_save"]), said_html(language_now, st["said"]), download, table)

    with gr.Accordion(first["figures_sup_title"], open=False, elem_id="overview-suppliers-fold") as fold, \
            gr.Column(elem_classes=["ia-ov-view"]):
        _view_html(gr, overview_page.suppliers_head(), "overview-suppliers-head")
        save = gr.Button(first["overview_figures_save"], elem_id="overview-suppliers-save", elem_classes=["ia-ov-save"], scale=0, min_width=0)
        with gr.Row(elem_classes=["ia-ov-kept"]):
            note = gr.Markdown("", elem_id="overview-suppliers-note", elem_classes=["answer", "ia-ov-note"])
            download = gr.DownloadButton("", elem_id="overview-suppliers-download", scale=0, min_width=0, visible=False,
                                         elem_classes=["ia-ov-word"])
        with gr.Row(elem_id="overview-suppliers-row", elem_classes=["ia-ov-bar"]):
            from_day = gr.Textbox("", label=first["overview_figures_from"], lines=1, max_lines=1, scale=0, min_width=0,
                                  elem_id="overview-suppliers-from", elem_classes=["ia-inline"])
            to_day = gr.Textbox("", label=first["overview_figures_to"], lines=1, max_lines=1, scale=0, min_width=0,
                                elem_id="overview-suppliers-to", elem_classes=["ia-inline"])
            supplier = gr.Dropdown([(first["overview_figures_all"], EVERY)], value=EVERY, label=first["overview_figures_supplier"], scale=0,
                                   min_width=0, elem_id="overview-suppliers-supplier", elem_classes=["ia-inline"])
            show = gr.Button(first["overview_figures_show"], elem_id="overview-suppliers-show", scale=0, min_width=0)
        table = _view_html(gr, waiting("nl"), "overview-suppliers-table")
    state = gr.State(unread())
    asked = [language, state, from_day, to_day, supplier]
    read = {"inputs": asked, "outputs": [from_day, to_day, supplier, note, download, table, state], "show_progress_on": [table]}
    fold.expand(overview_suppliers_opened, **read)
    fold.collapse(overview_suppliers_closed, inputs=state, outputs=state, show_progress="hidden", queue=False)
    gr.on(triggers=[show.click, from_day.submit, to_day.submit, supplier.input, refresh.click], fn=overview_suppliers_read, **read)
    save.click(overview_suppliers_saved, inputs=asked, outputs=[note, download, state], show_progress_on=[note])
    language.change(overview_suppliers_relabel, inputs=[language, state],
                    outputs=[fold, from_day, to_day, supplier, show, save, note, download, table], show_progress="hidden", queue=False)
