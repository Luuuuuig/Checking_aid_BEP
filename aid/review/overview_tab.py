"""The content of the tab "Overzicht" of the review page and its events, inside the tab: what still waits for the buyer, read from the files
of this PC when the tab is opened (aid/review/page.py makes the tab and calls build; aid/review/overview.py has the HTML of the two lists,
aid/review/overview_page.py the list at the left and the script of the tab, aid/unconfirmed.py and aid/changed_orders.py the lists and the
e-mails, aid/review/i18n.py the words). It takes `gr` as a parameter, as the other tabs of the page do, and imports no page library itself.

The place. The tab is a list at the left, with the field that finds a case again and a row for each view, and the work beside it, which
shows one view at a time (aid/review/overview_page.py). A control that the new list or its script presses for the buyer stays in the page out
of sight (ia-hidden-carrier): "Lijst vernieuwen", "Zoeken", the two buttons that close what a search found, and the first sentence and the
help of the old orders, whose words the message and the line of the date say now.

The parts. Each view is a part of its own, in its own gr.HTML and read on its own, so that a part that fails shows one line and leaves the
rest standing: "Zonder bevestiging" (open_orders) and "Veranderd na bevestiging" (changed_orders). Nothing of them is read when the page is
built or loaded: each part is drawn as its title and a line that says it is being read until the tab is selected or "Lijst vernieuwen" is
pressed, and the language switch changes the words of a part only once it was read. Each part keeps its state in a gr.State: the line that is
open, the language of the message and whether it was read.

The presses. A press on a line of a part, or on a button in it, reaches the page as the click of its gr.HTML with the act and the number
of the order (aid/review/overview.py, SCRIPT). For the orders without a confirmation (overview_open_pressed) the acts are "open" (the line
opens, or closes when it was open; one line is open at a time), "lang" (the language of the message: "nl", "en" or "de"), "asked" ("Ik
heb deze verstuurd": the note "asked", the line then says "herinnerd op 22-12-2026" and stays on the list), "not_needed" ("Geen bevestiging
nodig": the note "not_needed") and "back" ("Weer tonen": the note "back" takes the last "not_needed" of an order back). The notes are those
of aid/unconfirmed.py (mark), the only thing the tab writes, at the time of the page's clock, one line of <cases_root>/unconfirmed_marks.jsonl.
For the orders that changed (overview_changed_pressed) the acts are "open", "lang", "seen" ("Gezien": the note "seen" of aid/changed_orders.py
(mark_seen), at the version and print that the line was drawn for, which the button's key holds: when the order has changed again since, the
note is not written, the line stays open with the new changes and the note says so) and "back" ("Weer tonen": mark_back takes the last "seen"
of the order back).
A press is checked against the list as it is read at that moment: a number that is not in it (a confirmation came meanwhile, or the press is
not one of ours) writes nothing, and a press that names an order that is no longer listed says so in the note and draws the list again.
The answer of a press is a line that the page's script reads out, the number of the order in it as Markdown shows it as it is: for the orders
without a confirmation the note overview-note, for the orders that changed overview-changed-note, each in the place of the line under the
title of its own view; an error is a notice between that line and the table. Selecting the tab, "Lijst vernieuwen" and a switch of the
language clear both. A note that cannot be written says "Dit is niet gelukt" with the class of the error and changes nothing.
The tab sends nothing: "Openen in Outlook" is a link that the buyer's own mail program takes.

The other parts. Each is made by a module of its own, in a column of its own (elem_id "overview-<name>"), with its own events and its own
words: the cases that a search found and the file of one of them (aid/review/overview_find.py, "results"), the suggestions for a fixed rule
(aid/review/overview_habits.py, "habits"), read after the two lists, and "Wat de assistent deed" ("activity") and "Cijfers per
leverancier" ("suppliers") of aid/review/overview_figures.py, each read when its view is first shown. None of them reads anything when the
page is built. One that cannot be built is one line in its place, and the rest of the tab stands (see _part).

The label. The label of the tab counts the orders that wait longer than the setting ask_wait_working_days, "Overzicht (4)", as the label of
"In Exact invoeren" counts the open changes; no number stands while none is known or none waits. The number is the count of the list of the
first part (the changed orders are not in it), so an order whose day of sending is unknown is counted with it once the setting has passed
since it was read. A read of the first part (the tab selected, "Lijst vernieuwen", a press, the date of the old orders) gives the label its
number at once, since it has read the list anyway. Besides, the page's timer counts (overview_label_ticked), and reads the files for it at
most once in COUNT_EVERY seconds by the clock of the page: a tick within that time gives the number that is known, a tick while another is
counting waits for nothing, a clock that went back counts again, and a count that cannot be made leaves the label as it is. Nothing is
counted when the page is built or loaded, so that a PC with thousands of orders starts as quickly as without them, and the first count is
the first tick, TICK_SECONDS after the load.

The old orders. At the first use hundreds of old orders may stand without a confirmation. The other side of the switch above the first
list, "Weggelaten", holds one line, "Alles van vóór [a date] niet meer tonen", with "Weglaten" (overview_all_marked, also on Enter in the
field); the date is typed as the page writes one (22-12-2026, also 22.12.2026, 22/12/2026 and 2026-12-22). The orders sent before that day
are left out of the list, as the note "all_until" does for the day before it (the first day to be shown is the day chosen; that day may not
be after today); the field is emptied and the list drawn again. Under it stands which day is left out now ("Nu weggelaten: alles van vóór
01-12-2026.") and, while one is, "Alles weer tonen" (overview_all_undone), which takes the last such note back with mark_all_back (the one
before it counts again). A date that cannot be read, or is after today, writes nothing and the line under it says why. The line is the page
library's own fold, open for good and its label out of sight (overview-all).

The assistant sends none of these messages by itself and no press on the tab sends one, and each message says so under its buttons ("U
verstuurt het bericht zelf."): the e-mail is a text to copy and a link that the buyer's own mail program takes, and the notes a press writes
are the only thing written (test_overview_tab.py holds a mailer that must stay unused through every press).

The page of this PC only. On a public share link, and without a settings file, the tab says only that it is not available, as the settings
tab does, and offers nothing, since the lists hold the company's orders.
"""
import threading
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

from aid.changed_orders import changed_orders, mark_back, mark_seen, update_request
from aid.messaging.working_days import days_off
from aid.order_reads import notes
from aid.review import layout, overview, overview_figures, overview_find, overview_habits, overview_page
from aid.review.i18n import STRINGS
from aid.unconfirmed import LANGUAGES, mark, mark_all_back, open_orders, reminder

TAB = overview.TAB                               # the id of the tab on the page
COUNT_EVERY = 60                                 # the seconds, by the clock of the page, before the timer counts the waiting orders again
# The step of the browser after a press on a changed order: the line under the title of that list, which answers it, comes into view when a
# low window does not show it. It runs in the page alone and names no address.
_ANSWER_INTO_VIEW = ("() => { setTimeout(() => { const line = document.getElementById('overview-changed-note'); "
                     "if (line && line.textContent.trim()) line.scrollIntoView({ block: 'nearest' }); }, 100); }")


def _unread() -> dict:
    """The state of a part before the tab is opened: nothing open, the language of the e-mail Dutch, and not read yet."""
    return {"open": None, "lang": "nl", "read": False}


def _payload(evt) -> tuple:
    """What a press sent (aid/review/overview.py, SCRIPT): (the act, the order's number, the language, the key of the button); each as the
    browser sent it, which the handler checks before it uses it, and None for what was not sent. A press that is not a dictionary sends none."""
    data = getattr(evt, "_data", None)
    data = data if isinstance(data, dict) else {}
    return data.get("act"), data.get("po"), data.get("lang"), data.get("key")


def _not_open(st: dict, po: str) -> dict:
    """The state with the line of the order `po` closed when it is the open one."""
    return {**st, "open": None if st["open"] == po else st["open"]}


def _part(gr, name: str, make: Callable[[], None], *, views: bool = False) -> None:
    """A part of the tab that another module makes (`make` builds its components and binds its events), in a column of its own
    (elem_id "overview-<name>"), which is a view of the tab, or holds views (`views`); one that cannot be built is one line in its place, and
    the page and the rest of the tab are built all the same."""
    with gr.Column(elem_id=f"overview-{name}", elem_classes=None if views else ["ia-ov-view"]):
        try:
            make()
        except Exception as error:
            gr.Markdown(STRINGS["nl"]["overview_failed"].format(code=type(error).__name__))


def build(gr, app, language, overview_block, live, tab, cases_root: Path, ticker, review: overview_find.Review,
          serve: Callable[[Path, str], str]) -> None:
    """The parts of the tab and their events, inside the tab `overview_block`. `live` gives the Deps as they are now (the settings, the PO
    store and the clock), `tab` says whether the page is a public link or has no settings file, `cases_root` is the folder of the cases
    and of the buyer's notes, `ticker` is the page's gr.Timer, `review` what a press needs to open a case on the tab "Beoordelen", and
    `serve` gives a copy of a file that the page library may serve (aid/review/page.py, _served). Nothing is returned."""
    first = STRINGS["nl"]
    if tab.share or tab.file is None:
        key = "settings_share" if tab.share else "settings_no_file"
        notice = gr.Markdown(first[key])
        language.change(lambda language_now: (STRINGS[language_now][key], gr.update(label=STRINGS[language_now]["overview_tab"])),
                        inputs=language, outputs=[notice, overview_block])
        return
    cases = Path(cases_root)
    counted: dict = {"at": None, "n": None}          # when the orders that wait were counted last (the page's clock), and how many
    held = threading.Lock()                          # one look at `counted`, or change of it, at a time
    counting = threading.Lock()                      # one count by the timer at a time

    def count_known(count: int | None = None) -> int | None:
        """Keep `count` when it is given, with the time of the page's clock, and give the number that is known now (None until one was counted)."""
        with held:
            if count is not None:
                counted.update(at=live.now().clock(), n=count)
            return counted["n"]

    def tab_label(language_now: str, count: int | None = None) -> dict:
        """The label of the tab in the language with the number that a read gave (`count`) or, when it gave none, the number that is known;
        the label as it is when no number was ever counted and a read gave none."""
        number = count_known(count)
        return gr.update(label=overview.label(language_now, number)) if number is not None else gr.update()

    def drawn_open(language_now: str, st: dict | None, result=None) -> tuple[str, dict, int | None]:
        """The part "Orders zonder bevestiging" as the files are now (or as `result`, a list read a moment ago), with the line open that
        the state names, its state read, and how many orders it lists (None when it could not be read); a list that cannot be read is one
        line (the class of the error, never its text), and the part counts as read all the same, so that the language switch draws it again."""
        st = {**_unread(), **(st or {})}
        count = None
        try:
            deps = live.now()
            today = deps.clock().date()
            if result is None:
                result = open_orders(deps.store, cases, deps.settings, today)
            if st["open"] not in {order.po_number for order in result.orders}:          # an order that left the list is not open any more
                st = {**st, "open": None}
            html = overview.open_part(result, today, deps.settings.ask_wait_working_days, language_now, st["open"], st["lang"],
                                      lambda order, mail_language: reminder(order, deps.settings, mail_language),
                                      days_off(deps.settings.non_working_days))
            count = len(result.orders)
        except Exception as error:
            html = overview.failed_part("open", language_now, error)
        return html, {**st, "read": True}, count

    def drawn_changed(language_now: str, st: dict | None, result=None) -> tuple[str, dict]:
        """The part "Orders die na hun bevestiging veranderden" as the files are now (or as `result`, a list read a moment ago), with the
        line open that the state names, and its state read (see drawn_open)."""
        st = {**_unread(), **(st or {})}
        try:
            deps = live.now()
            if result is None:
                result = changed_orders(deps.store, cases, deps.settings, deps.clock().date())
            if st["open"] not in {order.po_number for order in result.orders}:
                st = {**st, "open": None}
            html = overview.changed_part(result, language_now, st["open"], st["lang"],
                                         lambda order, mail_language: update_request(order, deps.settings, mail_language))
        except Exception as error:
            html = overview.failed_part("changed", language_now, error)
        return html, {**st, "read": True}

    def all_shown(language_now: str, said: str = "", when_none: str = "") -> tuple[str, dict]:
        """What the line of the old orders says: `said`, then the day that is left out now ("Nu weggelaten: alles van vóór 01-12-2026."),
        or `when_none` when no day is; and the button that takes it back, shown while a day is left out. The day shown is the first day
        that is not left out, the one after the day of the note."""
        strings = STRINGS[language_now]
        try:
            until = notes(cases).until
        except Exception:                            # the notes cannot be read: nothing is said of them
            return said, gr.update(visible=False)
        line = strings["overview_all_now"].format(day=overview.day_text(until + timedelta(days=1))) if until is not None else when_none
        return " ".join(part for part in (said, line) if part), gr.update(value=strings["overview_all_back"], visible=until is not None)

    def overview_open_read(language_now: str, st: dict | None) -> tuple[str, dict, str, str, dict, dict]:
        """The tab selected, or "Lijst vernieuwen" pressed: the part "Orders zonder bevestiging", read from the files, the answer of the
        last press cleared, the line of the old orders (the day that is left out now) with the button that takes it back, and
        the label of the tab with the number of orders that the read listed."""
        html, st, count = drawn_open(language_now, st)
        return html, st, "", *all_shown(language_now), tab_label(language_now, count)

    def overview_label_ticked(language_now: str) -> dict:
        """The page's timer ticked: the label of the tab with the number of orders that wait longer than the setting (see "The label" in
        the module docstring). The files are read for it only when the last count is COUNT_EVERY seconds old or more, or was made
        by a clock that is ahead of this one; a tick while another is counting, and a count that cannot be made, change nothing."""
        if not counting.acquire(blocking=False):
            return gr.update()
        try:
            deps = live.now()
            now = deps.clock()
            with held:
                at = counted["at"]
            if at is None or not 0 <= (now - at).total_seconds() < COUNT_EVERY:
                count_known(len(open_orders(deps.store, cases, deps.settings, now.date()).orders))
            return tab_label(language_now)
        except Exception:
            return gr.update()
        finally:
            counting.release()

    def overview_all_marked(day_text: str | None, language_now: str, st: dict | None) -> tuple:
        """"Alles van vóór deze datum niet meer tonen" (see "The old orders" in the module docstring): (the part drawn again, its state,
        the note of the last press cleared, the line of the old orders, the button that takes the day back, the field for the date, the label of
        the tab). The day
        that was typed is the first day to be shown; the note holds the day before it. Nothing is written for a field that is empty, a
        date that cannot be read or one after today, and the line says why."""
        strings = STRINGS[language_now]
        st = {**_unread(), **(st or {})}
        try:
            deps = live.now()
            now = deps.clock()
            today = now.date()
            example = overview.day_text(today.replace(day=1))
            first_day = overview.parse_day(day_text)
            if not (day_text or "").strip():
                said = strings["overview_all_empty"].format(example=example)
            elif first_day is None:
                said = strings["overview_all_unreadable"].format(example=example)
            elif first_day > today:
                said = strings["overview_all_future"]
            else:
                mark(cases, "all_until", [], now, day=first_day - timedelta(days=1))
                html, st, count = drawn_open(language_now, st)
                return (html, st, "", *all_shown(language_now, strings["overview_all_done"]), gr.update(value=""), tab_label(language_now, count))
        except Exception as error:                   # the note is not written, or the clock fails: nothing changes, and the buyer is told
            said = strings["settings_failed"].format(code=type(error).__name__)
        return gr.update(), st, "", *all_shown(language_now, said)[:1], gr.update(), gr.update(), gr.update()

    def overview_all_undone(language_now: str, st: dict | None) -> tuple:
        """"Alles weer tonen": the last note of the old orders taken back (mark_all_back; the one before it counts again), the part drawn
        again, and its line. With no day left out nothing is written."""
        strings = STRINGS[language_now]
        st = {**_unread(), **(st or {})}
        try:
            if notes(cases).until is not None:
                mark_all_back(cases, live.now().clock())
            html, st, count = drawn_open(language_now, st)
        except Exception as error:
            return gr.update(), st, "", strings["settings_failed"].format(code=type(error).__name__), gr.update(), gr.update()
        return (html, st, "", *all_shown(language_now, strings["overview_all_undone"], strings["overview_all_nothing"]), tab_label(language_now, count))

    def overview_changed_read(language_now: str, st: dict | None) -> tuple[str, dict]:
        """The tab selected, or "Lijst vernieuwen" pressed: the part "Orders die na hun bevestiging veranderden", read from the files."""
        return drawn_changed(language_now, st)

    def overview_open_pressed(language_now: str, st: dict | None, evt: gr.EventData) -> tuple[str, dict, str, dict]:
        """A press in the part "Orders zonder bevestiging" (see "The presses" in the module docstring): (the part drawn again, its state,
        the note that answers the press, the label of the tab with the number of orders now listed). A press that is not one of ours, or
        names an order that is not in the list, writes nothing."""
        strings = STRINGS[language_now]
        st = {**_unread(), **(st or {})}
        act, po, mail_language, _ = _payload(evt)
        said = ""
        try:
            deps = live.now()
            now = deps.clock()
            today = now.date()
            result = open_orders(deps.store, cases, deps.settings, today)
            listed = {order.po_number for order in result.orders}
            noted = {order.po_number for order in result.noted}
            if act == "open" and isinstance(po, str) and po in listed:
                st = {**st, "open": None if st["open"] == po else po}
            elif act == "lang" and mail_language in LANGUAGES:
                st = {**st, "lang": mail_language}
            elif act in ("asked", "not_needed", "back") and isinstance(po, str):
                if po in (noted if act == "back" else listed):
                    try:
                        mark(cases, act, [po], now)
                    except Exception as error:               # the note is not written: nothing changes, and the buyer is told
                        said = strings["settings_failed"].format(code=type(error).__name__)
                    else:
                        st = _not_open(st, po)
                        said = strings[f"overview_said_{act}"].format(po=overview.literal(po), day=overview.day_text(today))
                        result = open_orders(deps.store, cases, deps.settings, today)
                else:
                    st = _not_open(st, po)
                    said = strings["overview_said_gone"]
        except Exception as error:
            return overview.failed_part("open", language_now, error), {**st, "read": True}, "", gr.update()
        html, st, count = drawn_open(language_now, st, result)
        return html, st, said, tab_label(language_now, count)

    def overview_changed_pressed(language_now: str, st: dict | None, evt: gr.EventData) -> tuple[str, dict, str]:
        """A press in the part "Orders die na hun bevestiging veranderden" (see "The presses" in the module docstring): (the part drawn
        again, its state, the note that answers the press). A press that is not one of ours, or names an order that is not in the list,
        writes nothing; "Gezien" writes nothing either when the order has changed again since its line was drawn."""
        strings = STRINGS[language_now]
        st = {**_unread(), **(st or {})}
        act, po, mail_language, key = _payload(evt)
        said = ""
        try:
            deps = live.now()
            now = deps.clock()
            today = now.date()
            result = changed_orders(deps.store, cases, deps.settings, today)
            listed = {order.po_number: order for order in result.orders}
            noted = {order.po_number for order in result.noted}
            if act == "open" and isinstance(po, str) and po in listed:
                st = {**st, "open": None if st["open"] == po else po}
            elif act == "lang" and mail_language in LANGUAGES:
                st = {**st, "lang": mail_language}
            elif act in ("seen", "back") and isinstance(po, str):
                order = listed.get(po)
                if (order is None) if act == "seen" else (po not in noted):
                    st = _not_open(st, po)
                    said = strings["overview_said_gone"]
                elif act == "seen" and key != f"{order.version}:{order.print_id or ''}":      # it changed again after the line was drawn
                    st = {**st, "open": po}
                    said = strings["overview_said_changed_again"].format(po=overview.literal(po))
                else:
                    try:
                        if act == "seen":
                            mark_seen(cases, order, now)
                        else:
                            mark_back(cases, po, now)
                    except Exception as error:               # the note is not written: nothing changes, and the buyer is told
                        said = strings["settings_failed"].format(code=type(error).__name__)
                    else:
                        st = _not_open(st, po)
                        said = strings["overview_said_seen" if act == "seen" else "overview_said_back"].format(po=overview.literal(po))
                        result = changed_orders(deps.store, cases, deps.settings, today)
        except Exception as error:
            return overview.failed_part("changed", language_now, error), {**st, "read": True}, ""
        return (*drawn_changed(language_now, st, result), said)

    def overview_changed_note_cleared() -> str:
        """The tab selected, or "Lijst vernieuwen" pressed: the answer of the last press on a changed order is cleared, as the note at the
        top is (overview_open_read)."""
        return ""

    def overview_relabel(language_now: str, open_st: dict | None, changed_st: dict | None) -> tuple:
        """The language switched: the tab's label (with the number that is known), its first sentence, its button and the line of the old
        orders in the language, each part drawn again in it once it was read (the line that is open stays open), and the answers of the
        last presses cleared; a part not read yet stays as it is, so that nothing is read before the tab is opened."""
        strings = STRINGS[language_now]
        again_open, count = gr.update(), None
        if (open_st or {}).get("read"):
            again_open, _, count = drawn_open(language_now, open_st)
        again_changed = drawn_changed(language_now, changed_st)[0] if (changed_st or {}).get("read") else gr.update()
        return (gr.update(label=overview.label(language_now, count_known(count))), strings["overview_intro"], again_open, again_changed,
                gr.update(value=strings["refresh"]), "",
                gr.update(label=strings["overview_all_title"]), strings["overview_all_help"],
                gr.update(label=strings["overview_all_day"], placeholder=strings["overview_all_placeholder"]),
                gr.update(value=strings["overview_all_go"]), *all_shown(language_now), "")

    def drawn(value: str, name: str, js: str | None = None, *, through: bool = False):
        """A part of the tab that holds the page's own HTML and nothing of the page library around it; with `through` its pieces take places of
        their own in the grid of their view (aid/review/overview_css.py)."""
        return gr.HTML(value, elem_id=name, elem_classes=["ia-ov-through"] if through else None, apply_default_css=False, container=False,
                       padding=False, js_on_load=js)

    def view(name: str):
        """A view of the tab, of which one is on screen at a time."""
        return gr.Column(elem_id=name, elem_classes=["ia-ov-view"])

    with gr.Row(elem_id="overview-page", elem_classes=["ia-view"]):
        with gr.Column(elem_id="overview-side", elem_classes=["ia-list"]):
            drawn(overview_page.list_head(), "overview-side-head")
            intro = gr.Markdown(first["overview_intro"], elem_id="overview-intro", elem_classes=["ia-hidden-carrier"])      # the message says it now
            refresh = gr.Button(first["refresh"], elem_id="overview-refresh", elem_classes=["ia-hidden-carrier"])
            with gr.Row(elem_id="overview-find"):
                field, go = overview_find.field(gr)
                drawn(overview_page.search_sign(), "overview-find-sign")
            drawn(overview_page.rows(), "overview-rows", overview_page.SCRIPT)
        with gr.Column(elem_id="overview-work", elem_classes=["ia-work"]):
            with view("overview-view-open"):
                note = gr.Markdown("", elem_id="overview-note", elem_classes=["answer", "ia-ov-note"])       # the answer of every press of the list
                open_html = drawn(overview.loading_part("open", "nl"), "overview-open", overview.SCRIPT, through=True)
                with gr.Accordion(first["overview_all_title"], open=True, elem_id="overview-all") as all_fold:      # the old orders, open for good
                    all_help = gr.Markdown(first["overview_all_help"], elem_id="overview-all-help", elem_classes=["ia-hidden-carrier"])
                    with gr.Row(elem_id="overview-all-row"):
                        drawn(f'<span class="ia-both">{layout.both("overview_all_before")}</span>', "overview-all-before")
                        all_day = gr.Textbox(label=first["overview_all_day"], placeholder=first["overview_all_placeholder"], lines=1, max_lines=1,
                                             scale=0, min_width=0, elem_id="overview-all-day", elem_classes=["ia-inline"])
                        drawn(f'<span class="ia-both">{layout.both("overview_all_after")}</span>', "overview-all-after")
                        all_go = gr.Button(first["overview_all_go"], elem_id="overview-all-go", scale=0, min_width=0)
                    with gr.Row(elem_id="overview-all-said"):
                        all_now = gr.Markdown("", elem_id="overview-all-now", elem_classes=["answer", "ia-ov-told"])    # the day left out, and why not
                        all_back = gr.Button(first["overview_all_back"], elem_id="overview-all-back", visible=False, scale=0, min_width=0,
                                             elem_classes=["is-quiet"])
            with view("overview-view-changed"):
                changed_note = gr.Markdown("", elem_id="overview-changed-note", elem_classes=["answer", "ia-ov-note"])
                changed_html = drawn(overview.loading_part("changed", "nl"), "overview-changed", overview.SCRIPT, through=True)
            _part(gr, "results", lambda: overview_find.build(gr, app, language, live, tab, cases, review, field, go), views=True)
            open_state, changed_state = gr.State(_unread()), gr.State(_unread())
            opening = [overview_block.select, refresh.click]
            gr.on(triggers=opening, fn=overview_open_read, inputs=[language, open_state],
                  outputs=[open_html, open_state, note, all_now, all_back, overview_block], show_progress="hidden")
            changed_read = gr.on(triggers=opening, fn=overview_changed_read, inputs=[language, changed_state], outputs=[changed_html, changed_state],
                                 show_progress="hidden")
            open_html.click(overview_open_pressed, inputs=[language, open_state], outputs=[open_html, open_state, note, overview_block],
                            show_progress="hidden")
            changed_html.click(overview_changed_pressed, inputs=[language, changed_state], outputs=[changed_html, changed_state, changed_note],
                               show_progress="hidden").then(None, js=_ANSWER_INTO_VIEW, show_progress="hidden")
            gr.on(triggers=opening, fn=overview_changed_note_cleared, outputs=changed_note, show_progress="hidden")
            gr.on(triggers=[all_go.click, all_day.submit], fn=overview_all_marked, inputs=[all_day, language, open_state],
                  outputs=[open_html, open_state, note, all_now, all_back, all_day, overview_block], show_progress="hidden")
            all_back.click(overview_all_undone, inputs=[language, open_state],
                           outputs=[open_html, open_state, note, all_now, all_back, overview_block], show_progress="hidden")
            ticker.tick(overview_label_ticked, inputs=language, outputs=overview_block, show_progress="hidden")
            _part(gr, "habits", lambda: overview_habits.build(gr, language, live, tab, cases, changed_read))
            _part(gr, "activity", lambda: overview_figures.build_activity(gr, language, live, cases, refresh, serve), views=True)
            _part(gr, "suppliers", lambda: overview_figures.build_suppliers(gr, language, live, cases, refresh, serve), views=True)
    language.change(overview_relabel, inputs=[language, open_state, changed_state],
                    outputs=[overview_block, intro, open_html, changed_html, refresh, note, all_fold, all_help, all_day, all_go, all_now, all_back,
                             changed_note],
                    show_progress="hidden", queue=False)
