"""A case found again, on the tab "Overzicht" of the review page (aid/review/overview_tab.py builds it): the field at the top of its list
(field), a search (aid/review/finder.py), the cases it finds and the case file of one that is pressed (aid/review/dossier.py) with its
documents, each a view of the tab of its own, and the way to the tab "Beoordelen" for a case that the page has open (build). It takes `gr` as
a parameter, as the other tabs of the page do, and imports no page library itself. A closed or waiting case of the start page of
"Beoordelen" opens its case file here as well. All of it only reads.

What is read, and when. Nothing when the page is built or loaded or when the tab is opened: the cases are searched on Enter in the field
(and on the sign in it, which presses "Zoeken") and when another period is chosen, a case file when a result or a case of the start page
is pressed, its pages when
"Documenten bekijken" is pressed. Each of the three shows its waiting line first. A search closes the case file that was open. A search, or
a case file, that cannot be read is one line in its place.

The presses. A press on a result sends the id of its case, which is checked against the results that were last shown (the state holds
them): any other value opens nothing. The case file takes the place of the results, with the way back to them above its title; a case that
the page has open ("Beoordelen" offers it) has "Openen bij Beoordelen" as well, which chooses it there as the page opens a case itself (the
value of "Zaak"), after a look at whether the case is still offered, and the page's case list follows (Review.follow). "Documenten
bekijken", in the place of the pages, draws the pages of each document with _pages of aid/review/app.py, each document by itself, so that
one that cannot be drawn is named in a line and the others are shown.

A press on a closed or waiting case of the start page (Review.start) opens this tab with the case file of that case, by the same steps as a
press on a result and without a search: the results of an earlier search stay as they are behind it. A case that cannot be read is the
line of its case file. The mark that comes with it (overview_page.opened_mark) tells the script of the tab that the way back leads to the
start page.

What comes late. Reading a case file and drawing the pages of a long document take their time, and the buyer may have opened another case
when they are done. Each press that opens or closes a case gets a number ("press"), and the state holds one object that all its copies share
("now"), where the last number stands at once. A step that took long looks there at its end, and leaves the page and the state as they are when
the number is not that of its own copy any more. Each press has a step of its own (trigger_mode), also while that of an earlier one is under way.

The language switch draws what is shown again in the other language (the results, the case file, the line of a document that could not be
drawn) and closes nothing that is open; the pages that were drawn stay as they are (their captions are the names of the files).
"""
import io
import time
from collections.abc import Callable
from html import escape
from pathlib import Path
from typing import NamedTuple

from aid.readers.ocr_text import PICTURE_SUFFIXES
from aid.review import app as review_app          # the pages of a document as the page draws them (_pages)
from aid.review import dossier, finder, layout, overview, overview_page
from aid.review.i18n import STRINGS

PERIODS = {"month": 30, "year": 365, "all": None}           # the periods of the search, by their value: the days before now (None: any)
PICTURES = (".pdf", ".png", *PICTURE_SUFFIXES)              # the files that pages are drawn of (_pages of aid/review/app.py)

# A press on a row of the results sends the id of its case (data-case); its case file then takes the place of the results.
FOUND_SCRIPT = """
element.addEventListener('click', (event) => {
  const target = event.target instanceof Element ? event.target : null;
  const row = target ? target.closest('tr[data-case]') : null;
  if (!row || !element.contains(row)) return;
  event.preventDefault();
  trigger('click', { case: row.dataset.case });
});
"""


class Review(NamedTuple):
    """What a press needs to open a case on the tab "Beoordelen", and one there to open its case file here, as the page has it
    (aid/review/page.py)."""
    tabs: object                                 # the page's gr.Tabs
    tab_id: str                                  # the id of the tab "Beoordelen"
    case: object                                 # the gr.Dropdown "Zaak", whose value is the case that the tab shows
    choices: Callable[[str], list]               # the case list of the tab in a language: (label, case id) pairs
    follow: dict                                 # what the page chains after every listener that sets "Zaak": its case list follows
    start: object                                # the gr.HTML of the table of the start page, which sends a press on a row as "submit"
    here: str                                    # the id of this tab


def unsearched() -> dict:
    """The state before a search: nothing found and no text that found it, no case open or about to be read, no document that could not be
    drawn, no search that failed. "now" is the one object that the copies of a state share (see "What comes late" in the module docstring)."""
    return {"found": None, "text": "", "case": None, "pending": False, "unshown": [], "failed": None, "press": 0,
            "now": {"press": 0, "drawn": False}}


def _opened(st: dict, case_id: str | None) -> dict:
    """The state after a press that opened this case, its case file about to be read, or closed the one that was open (None)."""
    st["now"].update(press=st["now"]["press"] + 1, drawn=False)
    return {**st, "case": case_id, "pending": case_id is not None, "unshown": [], "press": st["now"]["press"]}


def _left(st: dict) -> bool:
    """Whether a case was opened or closed since a step began with this state."""
    return st["now"]["press"] != st["press"]


def unshown_note(language: str, unshown: list) -> str:
    """The line that names the documents that could not be drawn, each (file name, class of the error), as Markdown shows it as it is."""
    return " ".join(STRINGS[language]["overview_find_unshown"].format(name=overview.literal(name), code=code) for name, code in unshown)


def _title(language: str) -> str:
    """The title of the view of the cases that a search found."""
    return f'<div class="ia-ov">{layout.head(escape(STRINGS[language]["find_aria"]))}</div>'


def _line(text: str) -> str:
    """A line that says that something is being read, in the place of the line under the title."""
    return f'<p class="ia-state"><span>{escape(text)}</span></p>'


def _pages_of(paths: list[Path]) -> tuple[list, list]:
    """The pages of the documents, each with a caption (the file's name, and the number of the page where there is more than one), and the
    documents that could not be drawn (see unshown_note); a file that pages are not drawn of is passed over."""
    from PIL import Image

    pages, unshown = [], []
    for path in paths:
        if path.suffix.lower() not in PICTURES:
            continue
        try:
            drawn = [Image.open(io.BytesIO(page)) for page in review_app._pages(path)]
            for image in drawn:
                image.load()                             # read whole now, so that a damaged picture fails here and not when it is saved
        except Exception as error:
            unshown.append((path.name, type(error).__name__))
            continue
        pages += [(image, f"{path.name} ({number}/{len(drawn)})" if len(drawn) > 1 else path.name) for number, image in enumerate(drawn, 1)]
    return pages, unshown


def field(gr) -> tuple:
    """The field at the top of the list of the tab, and "Zoeken", which stays out of sight: the sign in the field presses it."""
    first = STRINGS["nl"]
    return (gr.Textbox(show_label=False, label=first["overview_find_field"], placeholder=first["overview_find_placeholder"], lines=1, max_lines=1,
                       container=False, elem_id="overview-find-text"),
            gr.Button(first["overview_find_go"], elem_id="overview-find-go", elem_classes=["ia-hidden-carrier"]))


def build(gr, app, language, live, tab, cases_root: Path, review: Review, field, go) -> None:
    """The cases that a search with `field` and `go` (see field) finds and the case file of one of them, each a view of the tab, with their
    events. `live` gives the Deps as they are now (the settings and the clock), `cases_root` is the folder of the cases, and `review` what a
    press needs to open a case on the tab "Beoordelen"."""
    first = STRINGS["nl"]
    cases = Path(cases_root)

    def periods(strings: dict) -> list[tuple[str, str]]:
        return [(strings[f"overview_find_{value}"], value) for value in PERIODS]

    def case_file_html(case_id: str, language_now: str) -> str:
        """The case file of the case, inside an element with its id."""
        try:
            markup = dossier.dossier(cases, case_id, live.now().settings, language_now)
        except Exception as error:
            markup = overview.failed_line(language_now, type(error).__name__)
        return f'<div class="ia-ov-case" data-of-case="{escape(case_id, quote=True)}">{markup}</div>'

    def overview_find_waiting(language_now: str) -> tuple:
        """"Zoeken" or Enter: the waiting line in the place of the results, the case file closed (the search itself follows)."""
        return gr.update(visible=True), _line(STRINGS[language_now]["overview_find_searching"]), gr.update(visible=False)

    def overview_find_search(language_now: str, st: dict | None, text: str | None, period_now: str | None) -> tuple:
        """The cases that the text finds in the period, newest first (finder.find), or one line when they cannot be read."""
        st = {**unsearched(), **(st or {})}
        try:
            found = finder.find(cases, text or "", PERIODS.get(period_now), live.now().clock())
            markup, failed = finder.html(found, STRINGS[language_now], text or ""), None
        except Exception as error:
            found, failed = None, type(error).__name__
            markup = overview.failed_line(language_now, failed)
        return gr.update(visible=True), markup, gr.update(visible=False), {**_opened(st, None), "found": found, "text": text or "", "failed": failed}

    def overview_find_press(language_now: str, st: dict | None, evt: gr.EventData) -> tuple:
        """A press on a result (see "The presses" in the module docstring): the case panel with its waiting line, and "Openen
        bij Beoordelen" for a case that the page has open; the case file follows (overview_find_case). An id that is not among the
        results changes nothing."""
        st = {**unsearched(), **(st or {})}
        data = getattr(evt, "_data", None)
        case_id = data.get("case") if isinstance(data, dict) else None
        found = st["found"]
        case = next((one for one in found.cases if one.case_id == case_id), None) if found is not None and isinstance(case_id, str) else None
        if case is None:
            return (*(gr.update() for _ in range(7)), {**st, "pending": False})
        return (gr.update(visible=True), gr.update(visible=case.open), _line(STRINGS[language_now]["overview_find_reading"]),
                gr.update(visible=False), "", "", gr.update(value=None, visible=False), _opened(st, case.case_id))

    def overview_find_opened(language_now: str, st: dict | None, evt: gr.EventData) -> tuple:
        """A press on a closed or waiting case of the start page: this tab with the case panel and its waiting line, "Openen bij Beoordelen"
        for a case that the page has open, and the mark of the press; the case file follows (overview_find_opened_case)."""
        st = {**unsearched(), **(st or {})}
        data = getattr(evt, "_data", None)
        case_id = data.get("case") if isinstance(data, dict) else None
        if not isinstance(case_id, str) or not case_id:
            return (*(gr.update() for _ in range(9)), {**st, "pending": False})
        try:
            on_page = finder.is_open(cases, case_id)
        except Exception:                            # the case file says what cannot be read
            on_page = False
        return (gr.update(selected=review.here), gr.update(visible=True), gr.update(visible=on_page),
                _line(STRINGS[language_now]["overview_find_reading"]), gr.update(visible=False), "", "", gr.update(value=None, visible=False),
                overview_page.opened_mark(case_id, time.time_ns()), _opened(st, case_id))

    def overview_find_case(language_now: str, st: dict | None) -> tuple:
        """The case file of the case that was pressed, and "Documenten bekijken" for one that has pages to draw; nothing when another case was
        opened meanwhile, or this one closed."""
        st = {**unsearched(), **(st or {})}
        if not st["pending"]:
            return gr.update(), gr.update(), st
        try:
            drawable = any(path.suffix.lower() in PICTURES for path in dossier.documents(cases, st["case"]))
        except Exception:                            # the case file says what cannot be read
            drawable = False
        markup = case_file_html(st["case"], language_now)
        if _left(st):
            return gr.update(), gr.update(), gr.update()
        return markup, gr.update(visible=drawable), {**st, "pending": False}

    def overview_find_opened_case(language_now: str, st: dict | None) -> tuple:
        """After overview_find_opened: the case file, as overview_find_case gives it after a press on a result."""
        return overview_find_case(language_now, st)[:2]

    def overview_find_drawing(language_now: str, st: dict | None) -> str:
        """"Documenten bekijken": the waiting line (the pages follow). Each press asks anew, as pages that were drawn may not have arrived: a
        picture that is too large to save is an error of the page library after they were given."""
        {**unsearched(), **(st or {})}["now"]["drawn"] = False
        return STRINGS[language_now]["overview_find_drawing"]

    def overview_find_documents(language_now: str, st: dict | None) -> tuple:
        """The pages of the documents of the case that is open, each document by itself; the button goes once they are drawn. They are drawn
        once for a press that came twice, and not shown when another case was opened meanwhile, or this one closed."""
        st = {**unsearched(), **(st or {})}
        nothing = (gr.update(), gr.update(), gr.update(), gr.update())
        if not st["case"] or _left(st):
            return nothing
        if st["now"]["drawn"]:
            return gr.update(), unshown_note(language_now, st["unshown"]), gr.update(), gr.update()
        try:
            pages, unshown = _pages_of(dossier.documents(cases, st["case"]))
        except Exception as error:
            return nothing if _left(st) else (gr.update(), STRINGS[language_now]["settings_failed"].format(code=type(error).__name__), gr.update(), st)
        if _left(st):
            return nothing
        st["now"]["drawn"] = True
        return gr.update(visible=False), unshown_note(language_now, unshown), gr.update(value=pages, visible=bool(pages)), {**st, "unshown": unshown}

    def overview_find_open_review(language_now: str, st: dict | None) -> tuple:
        """"Openen bij Beoordelen": the tab, and the case chosen in its case list as the page chooses one; a case that left the
        list meanwhile (closed, or noted as handled) stays here, and the buyer is told."""
        strings = STRINGS[language_now]
        case_id = (st or {}).get("case")
        if not case_id:
            return gr.update(), gr.update(), gr.update(), gr.update()
        try:
            offered = review.choices(language_now)
        except Exception as error:
            return gr.update(), gr.update(), gr.update(), strings["settings_failed"].format(code=type(error).__name__)
        if case_id not in {value for _, value in offered}:
            return gr.update(), gr.update(), gr.update(visible=False), strings["overview_find_gone"].format(tab=strings["review_tab"])
        return gr.update(selected=review.tab_id), gr.update(choices=offered, value=case_id), gr.update(), ""

    def overview_find_close(st: dict | None) -> tuple:
        """Another view chosen, or the field emptied: the results and the case file taken away; the words typed stay."""
        st = _opened({**unsearched(), **(st or {})}, None)
        return gr.update(visible=False), gr.update(visible=False), {**unsearched(), "press": st["press"], "now": st["now"]}

    def overview_find_case_close(st: dict | None) -> tuple:
        """The way back above the case file: the case file and its pages taken away; the results stay."""
        return gr.update(visible=False), "", gr.update(value=None, visible=False), "", "", _opened({**unsearched(), **(st or {})}, None)

    def overview_find_relabel(language_now: str, st: dict | None) -> tuple:
        """The language switched: the words of the finder and of the case file, and what is shown drawn again in the language, without
        showing or hiding anything; the answer of the last press cleared."""
        strings = STRINGS[language_now]
        st = {**unsearched(), **(st or {})}
        results_now = gr.update()
        if st["found"] is not None:
            try:
                results_now = finder.html(st["found"], strings, st["text"])
            except Exception as error:
                results_now = overview.failed_line(language_now, type(error).__name__)
        elif st["failed"]:
            results_now = overview.failed_line(language_now, st["failed"])
        file, unshown = case_file_html(st["case"], language_now) if st["case"] else gr.update(), unshown_note(language_now, st["unshown"])
        if _left(st):
            file = unshown = gr.update()
        return (_title(language_now), gr.update(placeholder=strings["overview_find_placeholder"], label=strings["overview_find_field"]),
                gr.update(choices=periods(strings), label=strings["overview_find_period"]), gr.update(value=strings["overview_find_go"]),
                results_now, gr.update(value=strings["compact_close"]),
                gr.update(value=strings["overview_find_review"].format(tab=strings["review_tab"])), gr.update(value=strings["compact_close"]),
                "", file,
                gr.update(value=strings["overview_find_documents"]), unshown)

    def through(value: str, name: str, js: str | None):
        """HTML of the page itself whose pieces take places of their own in the grid of their view (aid/review/overview_css.py)."""
        return gr.HTML(value, elem_id=name, elem_classes=["ia-ov-through"], apply_default_css=False, container=False, padding=False, js_on_load=js)

    with gr.Column(visible=False, elem_id="overview-found", elem_classes=["ia-ov-view"]) as found_part:
        title = through(_title("nl"), "overview-find-title", None)
        period = gr.Radio(periods(first), value="all", label=first["overview_find_period"], elem_id="overview-find-period", elem_classes=["ia-seg"])
        results = through("", "overview-found-list", FOUND_SCRIPT)
        found_close = gr.Button(first["compact_close"], elem_id="overview-found-close", elem_classes=["ia-hidden-carrier"])
    with gr.Column(visible=False, elem_id="overview-case", elem_classes=["ia-ov-view"]) as case_part:
        gr.HTML(overview_page.back(), elem_id="overview-case-back", apply_default_css=False, container=False, padding=False, js_on_load=None)
        mark = gr.HTML("", elem_id="overview-case-from", elem_classes=["ia-hidden-carrier"], apply_default_css=False, container=False, padding=False,
                       js_on_load=None)
        open_review = gr.Button(first["overview_find_review"].format(tab=first["review_tab"]), variant="primary", elem_id="overview-case-open",
                                scale=0, min_width=0, visible=False)
        case_close = gr.Button(first["compact_close"], elem_id="overview-case-close", elem_classes=["ia-hidden-carrier"])
        case_note = gr.Markdown("", elem_id="overview-case-note", elem_classes=["answer", "ia-ov-note"])
        case_file = through("", "overview-case-file", None)
        with gr.Column(elem_id="overview-case-papers"):
            docs = gr.Button(first["overview_find_documents"], elem_id="overview-case-docs", scale=0, min_width=0, visible=False)
            pages_note = gr.Markdown("", elem_id="overview-case-unshown", elem_classes=["answer", "ia-ov-told"])
            pages = gr.Gallery(show_label=False, columns=1, height="100%", object_fit="contain", elem_id="overview-case-pages",
                               elem_classes=["doc-view"], visible=False, allow_preview=False, buttons=[])    # as at an open case
    state = gr.State(unsearched())

    searching = gr.on(triggers=[go.click, field.submit], fn=overview_find_waiting, inputs=language,
                      outputs=[found_part, results, case_part], show_progress="hidden", queue=False)
    searching.then(overview_find_search, inputs=[language, state, field, period], outputs=[found_part, results, case_part, state],
                   show_progress_on=[results])
    results.click(overview_find_press, inputs=[language, state],
                  outputs=[case_part, open_review, case_file, docs, case_note, pages_note, pages, state], show_progress="hidden", queue=False).then(
        overview_find_case, inputs=[language, state], outputs=[case_file, docs, state], show_progress_on=[case_file], trigger_mode="multiple")
    review.start.submit(overview_find_opened, inputs=[language, state],
                        outputs=[review.tabs, case_part, open_review, case_file, docs, case_note, pages_note, pages, mark, state],
                        show_progress="hidden", queue=False).then(
        overview_find_opened_case, inputs=[language, state], outputs=[case_file, docs], show_progress_on=[case_file], trigger_mode="multiple")
    docs.click(overview_find_drawing, inputs=[language, state], outputs=pages_note, show_progress="hidden", queue=False).then(
        overview_find_documents, inputs=[language, state], outputs=[docs, pages_note, pages, state], show_progress_on=[pages_note],
        trigger_mode="multiple")
    open_review.click(overview_find_open_review, inputs=[language, state], outputs=[review.tabs, review.case, open_review, case_note],
                      show_progress="hidden").then(**review.follow)
    found_close.click(overview_find_close, inputs=state, outputs=[found_part, case_part, state], show_progress="hidden", queue=False)
    case_close.click(overview_find_case_close, inputs=state, outputs=[case_part, case_file, pages, case_note, pages_note, state],
                     show_progress="hidden", queue=False)
    language.change(overview_find_relabel, inputs=[language, state],
                    outputs=[title, field, period, go, results, found_close, open_review, case_close, case_note, case_file, docs, pages_note],
                    show_progress="hidden", queue=False)
