"""The parts of the review page that show that a press is at work (aid/review/progress.py, package P32).

The page library follows the loading status of every output of a listener and writes it again at each step of a press, which cost most of the
time of a click on this page. Each listener names the parts that show it: none for a listener that hides its loading animation, at most two
for a press of the buyer, the pages of the documents for a case that is opened, and none for what the page reads by itself."""
from types import SimpleNamespace

import pytest

from aid.comparison import Findings
from aid.pipeline import ReviewItem
from aid.review.app import build_app, import_gradio
from aid.review.progress import quiet, where_waited
from aid.schema import DocLine
from aid.tests.conftest import deps
from aid.tests.test_hand_tab import tab_page
from aid.tests.test_price_basis_page import FLAG, made_case, rendered, shown_state


@pytest.fixture()
def page(tmp_path, madeup_out):
    built = tab_page(tmp_path, madeup_out, cases=())
    return built[0]


def by_name(page, name: str) -> list:
    return [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]


def test_a_listener_without_an_animation_follows_nothing(page):
    """A listener bound with show_progress="hidden" shows nothing, so the page library follows no component for it."""
    hidden = [f for f in page.fns.values() if f.show_progress == "hidden"]
    assert len(hidden) > 200 and all(f.show_progress_on == [] for f in hidden)


def test_a_press_shows_it_on_at_most_two_of_its_own_parts(page):
    """A press that shows its animation names one or two components: outputs of its own that can show one, the text of its answer first."""
    gr = import_gradio()
    for f in page.fns.values():
        assert f.show_progress_on is not None, f.fn
        if f.show_progress == "hidden":
            continue
        assert len(f.show_progress_on) <= 2 and set(b._id for b in f.show_progress_on) <= set(b._id for b in f.outputs), f.fn
        assert not any(isinstance(b, (gr.State, gr.Tab, gr.Tabs, gr.Row, gr.Column, gr.Button)) for b in f.show_progress_on), f.fn
    parts = {name: [getattr(b, "elem_id", None) for b in by_name(page, name)[0].show_progress_on] for name in
             ("save_buyer", "pricelist_shown", "file_given", "changes_entered", "exact_tested")}
    assert parts["pricelist_shown"] == ["pricelist-note", "pricelist-table"]
    assert parts["file_given"] == ["files-note", "files-table"] and parts["changes_entered"] == ["hand-intro", "hand-rows"]
    assert parts["save_buyer"][0] == "settings-buyer-note" and parts["exact_tested"][0] == "exact-summary"


def test_a_case_that_is_opened_shows_it_on_the_documents(page):
    """Opening a case may draw the pages of two documents, which is what the buyer waits for."""
    gr = import_gradio()
    [shown] = by_name(page, "show")
    assert [type(block) for block in shown.show_progress_on] == [gr.Gallery, gr.Gallery]
    assert all(any(block is output for output in shown.outputs) for block in shown.show_progress_on)


def test_what_the_page_reads_by_itself_shows_none(page):
    """The language switch, the load of the page, a tab that is opened and a step after another follow no component, also those that never
    said that they hide the animation; a file or a name that the buyer chooses does show it."""
    language = next(b for b in page.blocks.values() if type(b).__name__ == "Radio" and b.choices == [("Nederlands", "nl"), ("English", "en")])
    for name in ("hand_relabel", "buyer_relabel", "export_relabel", "settings_relabel", "relabel", "buyer_opened", "services_opened", "settings_opened"):
        for f in by_name(page, name):
            assert f.show_progress_on == [], name
    assert by_name(page, "hand_relabel")[0].targets == [(language._id, "change")]
    for name in ("pricelist_file_chosen", "pricelist_supplier_chosen", "exact_sample_shown"):
        assert by_name(page, name)[0].show_progress_on, name


def test_the_points_of_a_case_follow_nothing_either(tmp_path, madeup_out):
    """The listeners of the points are made when a case is drawn (gr.render), after the page was built: the draw itself names their parts."""
    d = deps(tmp_path, madeup_out)
    findings = Findings(version=None, flags=[FLAG], matches=[], uncompared=[])
    items = [ReviewItem(item_id="RI1", finding_id="F1", reason="price above threshold", field="price", po_value=FLAG.po_value,
                        doc_value=FLAG.doc_value)]
    case = made_case(d.settings.cases_root, [DocLine(line_id="1")], findings, items, {})
    page = build_app(d)
    rendered(page, shown_state(page, case, "nl"), "nl")
    [renderable] = page.default_config.renderables
    made = [f for f in page.default_config.fns.values() if getattr(f, "rendered_in", None) is renderable]
    assert len(made) >= 4 and all(f.show_progress == "hidden" and f.show_progress_on == [] for f in made)


def test_the_browser_is_told_so(page):
    """The configuration that the browser gets holds the empty list as an empty list (a missing one would mean every output)."""
    told = {dep["id"]: dep["show_progress_on"] for dep in page.config["dependencies"]}
    assert told and all(isinstance(value, list) for value in told.values())
    assert sum(len(value) for value in told.values()) < 200                    # before package P32: about 1,900, every output of each


def test_a_listener_that_names_its_parts_keeps_them():
    """where_waited fills in only what is not named; quiet gives back what the draw gave, also outside a page."""
    kinds = {name: type(name, (), {}) for name in ("Button", "Markdown", "Textbox", "Dataframe", "File", "Radio", "Tab", "State")}
    button, text, field, table, file, choice, tab, state = (kinds[name]() for name in kinds)
    blocks = dict(enumerate((button, text, field, table, file, choice, tab, state)))

    def listener(source: int, event: str, outputs: list, named=None, progress: str = "full") -> SimpleNamespace:
        return SimpleNamespace(targets=[(source, event)], outputs=outputs, show_progress=progress, show_progress_on=named)

    listeners = [listener(0, "click", [text, field, table], named=[table]), listener(0, "click", [text, field, table], named=[]),
                 listener(0, "click", [state, field, text, table]), listener(0, "click", [text, field], progress="hidden"),
                 listener(4, "change", [table, text]), listener(5, "change", [text, field]), listener(6, "select", [text, table]),
                 listener(3, "select", [text]), listener(99, "load", [text, field]), listener(99, "then", [text]), listener(0, "click", [tab, state])]
    where_waited(SimpleNamespace(fns=dict(enumerate(listeners)), blocks=blocks))
    assert [each.show_progress_on for each in listeners] == [
        [table], [], [text, field], [], [text, table], [], [], [text], [], [], []]
    assert quiet(lambda one, two: (one, two))(1, 2) == (1, 2)
