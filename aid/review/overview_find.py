"""A case found again: the part "Een zaak terugvinden" of the tab "Overzicht" of the review page (aid/review/overview_tab.py builds it, above
the two lists): a search (aid/review/finder.py), the cases it finds, the case file of one that is pressed (aid/review/dossier.py) with its
documents, and the way to the tab "Beoordelen" for a case that the page has open. It takes `gr` as a parameter, as the other tabs of the
page do, and imports no page library itself. All of it only reads.

What is read, and when. Nothing when the page is built or loaded or when the tab is opened: the cases are searched on "Zoeken" (and on
Enter in the field) only, a case file when a result is pressed, its pages when "Documenten bekijken" is pressed. Each of the three shows
its waiting line first. A search closes the case file that was open. A search, or a case file, that cannot be read is one line in its
place.

The presses. A press on a result sends the id of its case, which is checked against the results that were last shown (the state holds
them): any other value opens nothing. The case file stands under the results, with "Sluiten"; a case that the page has open ("Beoordelen"
offers it) has "Openen op het tabblad Beoordelen" as well, which chooses it there as the page opens a case itself (the value of "Zaak"),
after a look at whether the case is still offered, and the page's case list follows (Review.follow). "Documenten bekijken" draws the
pages of each document with _pages of aid/review/app.py, each document by itself, so that one that cannot be drawn is named in a line
and the others are shown.

The language switch draws what is shown again in the other language (the results, the case file, the line of a document that could not be
drawn) and closes nothing that is open; the pages that were drawn stay as they are (their captions are the names of the files).
"""
import io
from collections.abc import Callable
from html import escape
from pathlib import Path
from typing import NamedTuple

from aid.readers.ocr_text import PICTURE_SUFFIXES
from aid.review import app as review_app          # the pages of a document as the page draws them (_pages)
from aid.review import dossier, finder, overview
from aid.review.i18n import STRINGS

PERIODS = {"month": 30, "year": 365, "all": None}           # the periods of the search, by their value: the days before now (None: any)
PICTURES = (".pdf", ".png", *PICTURE_SUFFIXES)              # the files that pages are drawn of (_pages of aid/review/app.py)

# A press on a row of the results sends the id of its case (data-case) and marks the row. The mark stays on that case when the list is
# drawn again (a switch of the language), and goes with a new search and with "Sluiten" of the case file.
FOUND_SCRIPT = """
let pressed = '';
const mark = () => element.querySelectorAll('tr[data-case]').forEach((row) => row.classList.toggle('ia-open', row.dataset.case === pressed));
element.addEventListener('click', (event) => {
  const target = event.target instanceof Element ? event.target : null;
  const row = target ? target.closest('tr[data-case]') : null;
  if (!row || !element.contains(row)) return;
  event.preventDefault();
  pressed = row.dataset.case;
  mark();
  trigger('click', { case: row.dataset.case });
});
document.addEventListener('click', (event) => {
  if (event.target instanceof Element && event.target.closest('#overview-case-close')) { pressed = ''; mark(); }
});
watch('value', () => { if (!element.querySelector('tr[data-case]')) pressed = ''; mark(); });
"""

# A case file that opens (another case than the one before) is scrolled into view when hardly any of it would show.
CASE_SCRIPT = """
let shown = '';
const show = () => {
  const file = element.querySelector('[data-case]');
  const id = file ? file.dataset.case : '';
  if (id && id !== shown) {
    const panel = element.closest('#overview-case') || element;
    setTimeout(() => {
      if (panel.getBoundingClientRect().top > window.innerHeight - 240) panel.scrollIntoView({ block: 'start', behavior: 'smooth' });
    }, 60);
  }
  shown = id;
};
show();
watch('value', show);
"""


class Review(NamedTuple):
    """What a press needs to open a case on the tab "Beoordelen", as the page has it (aid/review/page.py)."""
    tabs: object                                 # the page's gr.Tabs
    tab_id: str                                  # the id of the tab "Beoordelen"
    case: object                                 # the gr.Dropdown "Zaak", whose value is the case that the tab shows
    choices: Callable[[str], list]               # the case list of the tab in a language: (label, case id) pairs
    follow: dict                                 # what the page chains after every listener that sets "Zaak": its case list follows


def unsearched() -> dict:
    """The state before a search: nothing found, no case open or about to be read, no document that could not be drawn, no search that
    failed."""
    return {"found": None, "case": None, "pending": False, "unshown": [], "failed": None}


def unshown_note(language: str, unshown: list) -> str:
    """The line that names the documents that could not be drawn, each (file name, class of the error), as Markdown shows it as it is."""
    return " ".join(STRINGS[language]["overview_find_unshown"].format(name=overview.literal(name), code=code) for name, code in unshown)


def _title(language: str) -> str:
    return f'<div class="ia-ov"><h2 class="ia-ov-title">{escape(STRINGS[language]["overview_find_title"])}</h2></div>'


def _line(text: str) -> str:
    return f'<p class="ia-ov-count">{escape(text)}</p>'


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


def build(gr, app, language, live, tab, cases_root: Path, review: Review) -> None:
    """The finder, the list it shows and the case file under it, with their events. `live` gives the Deps as they are now (the settings and
    the clock), `cases_root` is the folder of the cases, and `review` what a press needs to open a case on the tab "Beoordelen"."""
    first = STRINGS["nl"]
    cases = Path(cases_root)

    def periods(strings: dict) -> list[tuple[str, str]]:
        return [(strings[f"overview_find_{value}"], value) for value in PERIODS]

    def case_file_html(case_id: str, language_now: str) -> str:
        """The case file of the case, inside an element with its id (which the script scrolls into view)."""
        try:
            markup = dossier.dossier(cases, case_id, live.now().settings, language_now)
        except Exception as error:
            markup = overview.failed_line(language_now, type(error).__name__)
        return f'<div class="ia-case" data-case="{escape(case_id, quote=True)}">{markup}</div>'

    def overview_find_waiting(language_now: str) -> tuple:
        """"Zoeken" or Enter: the waiting line in the place of the results, the case file closed (the search itself follows)."""
        return gr.update(visible=True), _line(STRINGS[language_now]["overview_find_searching"]), gr.update(visible=False)

    def overview_find_search(language_now: str, st: dict | None, text: str | None, period_now: str | None) -> tuple:
        """The cases that the text finds in the period, newest first (finder.find), or one line when they cannot be read."""
        st = {**unsearched(), **(st or {}), "case": None, "pending": False, "unshown": []}
        try:
            found = finder.find(cases, text or "", PERIODS.get(period_now), live.now().clock())
            markup, failed = finder.html(found, STRINGS[language_now]), None
        except Exception as error:
            found, failed = None, type(error).__name__
            markup = overview.failed_line(language_now, failed)
        return gr.update(visible=True), markup, gr.update(visible=False), {**st, "found": found, "failed": failed}

    def overview_find_press(language_now: str, st: dict | None, evt: gr.EventData) -> tuple:
        """A press on a result (see "The presses" in the module docstring): the case panel with its waiting line, and "Openen op het
        tabblad Beoordelen" for a case that the page has open; the case file follows (overview_find_case). An id that is not among the
        results changes nothing."""
        st = {**unsearched(), **(st or {})}
        data = getattr(evt, "_data", None)
        case_id = data.get("case") if isinstance(data, dict) else None
        found = st["found"]
        case = next((one for one in found.cases if one.case_id == case_id), None) if found is not None and isinstance(case_id, str) else None
        if case is None:
            return (*(gr.update() for _ in range(7)), {**st, "pending": False})
        return (gr.update(visible=True), gr.update(visible=case.open), _line(STRINGS[language_now]["overview_find_reading"]),
                gr.update(visible=False), "", "", gr.update(value=None, visible=False), {**st, "case": case.case_id, "pending": True, "unshown": []})

    def overview_find_case(language_now: str, st: dict | None) -> tuple:
        """The case file of the case that was pressed, and "Documenten bekijken" for one that has pages to draw."""
        st = {**unsearched(), **(st or {})}
        if not st["pending"]:
            return gr.update(), gr.update(), st
        try:
            drawable = any(path.suffix.lower() in PICTURES for path in dossier.documents(cases, st["case"]))
        except Exception:                            # the case file says what cannot be read
            drawable = False
        return case_file_html(st["case"], language_now), gr.update(visible=drawable), {**st, "pending": False}

    def overview_find_drawing(language_now: str) -> str:
        """"Documenten bekijken": the waiting line (the pages follow)."""
        return STRINGS[language_now]["overview_find_drawing"]

    def overview_find_documents(language_now: str, st: dict | None) -> tuple:
        """The pages of the documents of the case that is open, each document by itself; the button goes once they are drawn."""
        st = {**unsearched(), **(st or {})}
        if not st["case"]:
            return gr.update(), gr.update(), gr.update(), st
        try:
            pages, unshown = _pages_of(dossier.documents(cases, st["case"]))
        except Exception as error:
            return gr.update(), STRINGS[language_now]["settings_failed"].format(code=type(error).__name__), gr.update(), st
        return gr.update(visible=False), unshown_note(language_now, unshown), gr.update(value=pages, visible=bool(pages)), {**st, "unshown": unshown}

    def overview_find_open_review(language_now: str, st: dict | None) -> tuple:
        """"Openen op het tabblad Beoordelen": the tab, and the case chosen in its case list as the page chooses one; a case that left the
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
        """"Resultaten sluiten" under the results: the results and the case file taken away; the words typed stay."""
        return gr.update(visible=False), gr.update(visible=False), unsearched()

    def overview_find_case_close(st: dict | None) -> tuple:
        """"Sluiten" of the case file: the case file and its pages taken away; the results stay."""
        st = {**unsearched(), **(st or {}), "case": None, "pending": False, "unshown": []}
        return gr.update(visible=False), "", gr.update(value=None, visible=False), "", "", st

    def overview_find_relabel(language_now: str, st: dict | None) -> tuple:
        """The language switched: the words of the finder and of the case file, and what is shown drawn again in the language, without
        showing or hiding anything; the answer of the last press cleared."""
        strings = STRINGS[language_now]
        st = {**unsearched(), **(st or {})}
        results_now = gr.update()
        if st["found"] is not None:
            try:
                results_now = finder.html(st["found"], strings)
            except Exception as error:
                results_now = overview.failed_line(language_now, type(error).__name__)
        elif st["failed"]:
            results_now = overview.failed_line(language_now, st["failed"])
        return (_title(language_now), gr.update(placeholder=strings["overview_find_placeholder"]),
                gr.update(choices=periods(strings), label=strings["overview_find_period"]), gr.update(value=strings["overview_find_go"]),
                results_now, gr.update(value=strings["overview_find_close_results"]),
                gr.update(value=strings["overview_find_review"].format(tab=strings["review_tab"])), gr.update(value=strings["overview_find_close"]),
                "", case_file_html(st["case"], language_now) if st["case"] else gr.update(),
                gr.update(value=strings["overview_find_documents"]), unshown_note(language_now, st["unshown"]))

    title = gr.HTML(_title("nl"), elem_id="overview-find-title", apply_default_css=False, container=False, padding=False, js_on_load=None)
    with gr.Row(elem_id="overview-find-row"):
        field = gr.Textbox(show_label=False, placeholder=first["overview_find_placeholder"], lines=1, max_lines=1, container=False, scale=0,
                           min_width=320, elem_id="overview-find-text")
        period = gr.Radio(periods(first), value="all", label=first["overview_find_period"], show_label=False, container=False, scale=0,
                          elem_id="overview-find-period")
        go = gr.Button(first["overview_find_go"], elem_id="overview-find-go", size="sm", scale=0, min_width=0)
    with gr.Column(visible=False, elem_id="overview-found") as found_part:
        results = gr.HTML("", elem_id="overview-found-list", apply_default_css=False, container=False, padding=False, js_on_load=FOUND_SCRIPT)
        found_close = gr.Button(first["overview_find_close_results"], elem_id="overview-found-close", size="sm", scale=0, min_width=0)
    with gr.Column(visible=False, elem_id="overview-case") as case_part:
        with gr.Row(elem_id="overview-case-head"):
            open_review = gr.Button(first["overview_find_review"].format(tab=first["review_tab"]), elem_id="overview-case-open", size="sm",
                                    scale=0, min_width=0, visible=False)
            case_close = gr.Button(first["overview_find_close"], elem_id="overview-case-close", size="sm", scale=0, min_width=0)
        case_note = gr.Markdown("", elem_id="overview-case-note", elem_classes=["answer"])
        case_file = gr.HTML("", elem_id="overview-case-file", apply_default_css=False, container=False, padding=False, js_on_load=CASE_SCRIPT)
        docs = gr.Button(first["overview_find_documents"], elem_id="overview-case-docs", size="sm", scale=0, min_width=0, visible=False)
        pages_note = gr.Markdown("", elem_id="overview-case-unshown", elem_classes=["answer"])
        pages = gr.Gallery(show_label=False, columns=1, height=720, object_fit="contain", elem_id="overview-case-pages",
                           elem_classes=["doc-view"], visible=False)
    state = gr.State(unsearched())

    searching = gr.on(triggers=[go.click, field.submit], fn=overview_find_waiting, inputs=language,
                      outputs=[found_part, results, case_part], show_progress="hidden", queue=False)
    searching.then(overview_find_search, inputs=[language, state, field, period], outputs=[found_part, results, case_part, state],
                   show_progress_on=[results])
    results.click(overview_find_press, inputs=[language, state],
                  outputs=[case_part, open_review, case_file, docs, case_note, pages_note, pages, state], show_progress="hidden", queue=False).then(
        overview_find_case, inputs=[language, state], outputs=[case_file, docs, state], show_progress_on=[case_file])
    docs.click(overview_find_drawing, inputs=language, outputs=pages_note, show_progress="hidden", queue=False).then(
        overview_find_documents, inputs=[language, state], outputs=[docs, pages_note, pages, state], show_progress_on=[pages_note])
    open_review.click(overview_find_open_review, inputs=[language, state], outputs=[review.tabs, review.case, open_review, case_note],
                      show_progress="hidden").then(**review.follow)
    found_close.click(overview_find_close, inputs=state, outputs=[found_part, case_part, state], show_progress="hidden", queue=False)
    case_close.click(overview_find_case_close, inputs=state, outputs=[case_part, case_file, pages, case_note, pages_note, state],
                     show_progress="hidden", queue=False)
    language.change(overview_find_relabel, inputs=[language, state],
                    outputs=[title, field, period, go, results, found_close, open_review, case_close, case_note, case_file, docs, pages_note],
                    show_progress="hidden", queue=False)
