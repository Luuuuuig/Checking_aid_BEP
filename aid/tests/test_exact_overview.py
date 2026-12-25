"""Tests of the section "Koppeling met Exact" of the settings on the page: it opens on an overview (exact-overview) with a row for each
part, the counts of the connection and the switch of the test mode; each part opens as a view of its own with a way back, and parts
1, 2 and 3 are guided in three steps (Voorbeeld kiezen, Kolommen aanwijzen, Testen en opslaan), one shown at a time, with the sample
of part 1 beside its fields and the buttons of the step at the foot. Every handler of today keeps its triggers, inputs and outputs:
each part's view holds its components of today, those that a buyer no longer sees as carriers, and the new parts are new handlers: for
the views and the steps exact_overview_shown, exact_already_shown, exact_view_opened, exact_tryout_opened, exact_view_back,
exact_step_shown, exact_reading_shown and the one listener on the language switch, exact_overview_relabelled; for what a set-up shows of
its sample and its reading, in both languages, exact_sample_drawn, exact_title_marked, exact_test_drawn and exact_save_drawn, and
exact_form_refilled, which takes the reading of another form away; and for the answers exact_switch_answered, which shows the answer of
the switch under it in the overview, exact_numbers_refused, which names the refused fields of the number recognition,
exact_numbers_refilled, which takes that refusal away with the refused words, and exact_answer_toned, which gives an answer line the mark
of what it says. The HTML of the section is tested in aid/tests/test_view_exact.py."""
import re
from datetime import datetime

import pytest

from aid.po_store import PoStore
from aid.review import view_exact
from aid.review.exact_settings import ARTICLE_FORM, EXPORT_FORM, SLOTS, state_lines
from aid.review.exact_view import exact_answer_html, exact_reading_html, exact_step_nav_html, exact_stepper_html
from aid.review.i18n import STRINGS
from aid.review.page import (_EXACT_FIELDS, _EXACT_IF_TRIED_JS, _EXACT_TRIED_JS, _ONLY_GIVEN_JS, EXACT_FORM, EXACT_PARTS, EXACT_STEPPED, build_app,
                             import_gradio)
from aid.settings import load_settings
from aid.tests.conftest import deps
from aid.tests.css_rules import selectors
from aid.tests.helpers import EXPORT_COLUMNS
from aid.tests.test_settings_tab import (ANDERS_PO, ARTICLES_FORM, BUYER, EXPORT_NL, EXPORT_NL_FORM, articles_args, articles_sample, by_hand, exact_args,
                                         export_args, held, section, tab, unreadable)
from aid.tests.test_state_section import rows, said, words

NEW_HANDLERS = {"exact_overview_shown", "exact_already_shown", "exact_view_opened", "exact_tryout_opened", "exact_view_back", "exact_step_shown",
                "exact_reading_shown", "exact_overview_relabelled", "exact_switch_answered", "exact_answer_toned", "exact_numbers_refused",
                "exact_sample_drawn", "exact_title_marked", "exact_test_drawn", "exact_save_drawn", "exact_form_refilled", "exact_numbers_refilled"}
VIEWS = {"po": "exact-view-po", "numbers": "exact-view-numbers", "export": "exact-view-export", "articles": "exact-view-articles",
         "tryout": "exact-view-tryout"}


def fn_of(page, name: str):
    """The one listener of the page whose function has this name and that is bound to an event of its own (not after another)."""
    [found] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name and f.trigger_after is None]
    return found


def inside(block) -> list:
    return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]


def by_id(page, elem_id: str):
    [found] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == elem_id]
    return found


def ids(blocks) -> list:
    return [getattr(block, "elem_id", None) for block in blocks]


def clicked(**data):
    gr = import_gradio()
    return gr.EventData(None, data)


def shown_of(update) -> bool:
    return update["visible"]


def name_of(f) -> str:
    return getattr(f.fn, "__name__", "")


def after(page, first: str, then: str) -> list:
    """The listeners of the page with the name `then` that are bound after an event of the function `first`."""
    return [f for f in page.fns.values() if name_of(f) == then and f.trigger_after is not None and name_of(page.fns[f.trigger_after]) == first]


def behind(page, first: str, then: str) -> list[tuple]:
    """The listeners with the name `then` behind a script that stands after an event of the function `first` and may stop them, each with
    that script (_ONLY_GIVEN_JS and _EXACT_IF_TRIED_JS of the page)."""
    pairs = [(f, page.fns[f.trigger_after]) for f in page.fns.values() if name_of(f) == then and f.trigger_only_on_success]
    return [(f, step) for f, step in pairs if step.fn is None and step.js and name_of(page.fns[step.trigger_after]) == first]


# --- the overview ---

def test_the_section_opens_on_the_overview(tmp_path, madeup_out):
    """The section shows the overview first and no part: the overview column is shown, the five views hidden, and the state of the
    view says "overview". The overview's rows are filled at the page's load, at each select of the settings tab and by "Stand
    vernieuwen", as the state lines of today are, and again after each save of a part and after the switch of the test mode."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    exact = section(page, "exact")
    overview = by_id(page, "exact-overview")
    assert isinstance(overview, gr.Column) and overview.visible is True and overview.parent is exact
    assert [by_id(page, elem_id).visible for elem_id in VIEWS.values()] == [False] * 5
    assert [by_id(page, elem_id).parent for elem_id in VIEWS.values()] == [exact] * 5
    assert [child.elem_id for child in exact.children] == ["exact-overview", *VIEWS.values()]
    assert all("ia-fit" in child.elem_classes for child in exact.children)      # as wide as the work of every tab, so that the eye does not travel
    view = fn_of(page, "exact_view_back").outputs[-1]
    assert isinstance(view, gr.State) and view.value == "overview"
    shown = fn_of(page, "exact_overview_shown")
    assert ids(shown.outputs) == ["exact-overview-state", "exact-overview-parts"]
    refresh = [block for block in inside(overview) if isinstance(block, gr.Button) and block.value == STRINGS["nl"]["exact_refresh"]]
    settings_tab = [block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == STRINGS["nl"]["settings_tab"]]
    assert sorted(shown.targets) == sorted([(page._id, "load"), (settings_tab[0]._id, "select"), (refresh[0]._id, "click")])
    followers = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "exact_overview_shown" and f.targets == [(None, "then")]]
    after = {getattr(page.fns[f.trigger_after].fn, "__name__", "") for f in followers}
    assert after == {"exact_saved", "export_saved", "articles_saved", "exact_numbers_saved", "test_mode_saved"}
    state, parts = shown.fn("nl")
    assert STRINGS["nl"]["exact_title"] in state and STRINGS["nl"]["exactview:row:po"] in parts


def test_the_overview_tells_what_the_state_lines_tell(tmp_path, madeup_out):
    """The numbers and the times of today's state lines stand in the overview, read at the same moment from the same files, in both
    languages at once: the handler gives the same HTML whatever the page's language is. Left out are the changes still to enter, which the
    bar counts, a count that is zero, and the version of the order filed last."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    settings = load_settings(path)
    store = PoStore(settings.po_store_root, settings.authorization_limit)
    store.add(madeup_out / "MU08_po_v1.pdf")
    settings.watched_folder.mkdir(parents=True, exist_ok=True)
    (settings.watched_folder / "refused.pdf").write_bytes(b"made-up")
    shown = fn_of(page, "exact_overview_shown").fn
    assert shown("nl") == shown("en")
    state, parts = shown("nl")
    told = words(said(state + parts, "nl"))
    lines = state_lines(settings, store, datetime(2026, 11, 12, 9, 0), "nl")               # the time that the page's clock gives
    known = lines[1]
    assert "250108" in known and "1 inkooporder bekend, de laatste 250108 op " in told
    for line in lines:
        for number in re.findall(r"\d+-\d+-\d+ \d+:\d+|\d{2,}", line):
            assert number in told, line
    assert STRINGS["nl"]["exact_state_to_enter"].split("{")[0] not in told


# --- a part as a view of its own ---

def test_a_part_opens_and_back_returns(tmp_path, madeup_out):
    """The link of a part's row opens its part (exact_view_opened): the overview goes, that part's view shows, the others stay hidden, and the
    state of the view names the part. A part the page does not know changes nothing. The way back of each view (exact_view_back)
    shows the overview again. Nothing is written into the settings file."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    before = held(path)
    opened, back = fn_of(page, "exact_view_opened"), fn_of(page, "exact_view_back")
    assert ids(opened.outputs) == ids(back.outputs) == ["exact-overview", *VIEWS.values(), None]
    assert opened.targets == [(by_id(page, "exact-overview-parts")._id, "click")]
    tryout = fn_of(page, "exact_tryout_opened")                  # "Proefdraaien" beside the switch opens its part in the same way
    assert tryout.targets == [(by_id(page, "exact-overview-mode")._id, "click")] and ids(tryout.outputs) == ids(opened.outputs)
    assert tryout.fn() == opened.fn(clicked(part="tryout"))
    backs = [by_id(page, f"exact-back-{part}") for part in EXACT_PARTS]
    assert sorted(back.targets) == sorted((button._id, "click") for button in backs)
    assert {button.value for button in backs} == {STRINGS["nl"]["exact_title"]}
    for part in EXACT_PARTS:
        overview, *views, view = opened.fn(clicked(part=part))
        assert shown_of(overview) is False and [shown_of(update) for update in views] == [name == part for name in EXACT_PARTS]
        assert view == part
        assert by_id(page, f"exact-back-{part}") in inside(by_id(page, VIEWS[part]))
    unknown = opened.fn(clicked(part="nothing"))
    assert all(update == {"__type__": "update"} for update in unknown[:-1]) and unknown[-1] == {"__type__": "update"}
    overview, *views, view = back.fn()
    assert shown_of(overview) is True and [shown_of(update) for update in views] == [False] * 5 and view == "overview"
    assert held(path) == before


def test_each_part_keeps_its_components_and_handlers(tmp_path, madeup_out):
    """Each view holds the components of today of its part, so that their handlers keep their triggers, inputs and outputs. What the
    buyer sees in another form now stays in the page as the carrier of what those handlers show or hang on, hidden by a class: the state
    lines in the overview, and in the parts guided in steps the title, the tables, the reading, the note and the two buttons. The switch
    of the test mode stands in the overview's last row."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]

    def labels(elem_id: str) -> set:
        return {getattr(block, "label", None) for block in inside(by_id(page, elem_id))} | set(ids(inside(by_id(page, elem_id))))

    overview = labels("exact-overview")
    assert {nl["tryout_switch"], "exact-state", "exact-overview-state", "exact-overview-parts"} <= overview
    assert "ia-hidden-carrier" in by_id(page, "exact-state").elem_classes
    assert {nl["exact_sample"], "exact-page", "exact-sample-note", nl["exact_field:po_label"], nl["exact_field:senders"], "exact-note",
            "exact-summary", "exact-header", "exact-lines", "exact-problems"} <= labels("exact-view-po")
    assert {nl["exact_field:po_words"], nl["exact_field:po_digits_least"], "exact-number-note"} <= labels("exact-view-numbers")
    assert {"export-part", "export-sample", "export-head", "export-row", "export-note", "export-lines"} <= labels("exact-view-export")
    assert {"articles-part", "articles-sample", "articles-head", "articles-note", "articles-rows"} <= labels("exact-view-articles")
    assert {"tryout-why", "tryout-controls", "tryout-note", "tryout-cart", "tryout-download"} <= labels("exact-view-tryout")
    assert nl["tryout_switch"] not in labels("exact-view-tryout")
    switch = fn_of(page, "test_mode_saved").inputs[0]
    assert isinstance(switch, gr.Checkbox) and switch in inside(by_id(page, "exact-overview"))
    for name, view in (("exact_saved", "exact-view-po"), ("exact_numbers_saved", "exact-view-numbers"), ("export_saved", "exact-view-export"),
                       ("articles_saved", "exact-view-articles"), ("tryout_made", "exact-view-tryout")):
        [button] = [page.blocks[block] for block, event in fn_of(page, name).targets]
        assert button in inside(by_id(page, view)), name
    for elem_id in ("exact-po-savebar", "exact-numbers-savebar", "export-savebar", "articles-savebar"):
        assert by_id(page, elem_id).elem_classes == ["ia-foot"], elem_id
    carriers = ["exact-page", "exact-summary", "exact-header", "exact-lines", "exact-problems"]
    carriers += [f"{part}-{name}" for part in ("export", "articles") for name in ("head", "read", "test", "save")] + ["export-lines", "articles-rows"]
    for elem_id in carriers:
        assert by_id(page, elem_id).elem_classes == ["ia-hidden-carrier"], elem_id
    for elem_id in ("exact-note", "export-note", "articles-note"):       # out of sight, and read out by a screen reader (test_view_exact.py)
        assert by_id(page, elem_id).elem_classes == ["answer"], elem_id
    for part, titles in (("po", ["exact_part_po", "exact_reading"]), ("numbers", ["exact_numbers_title"]), ("export", ["exact_part_export"]),
                         ("articles", ["exact_part_articles"]), ("tryout", ["tryout_title"])):
        for key in titles:
            [title] = [block for block in inside(by_id(page, VIEWS[part])) if getattr(block, "value", None) == f"### {nl[key]}"]
            assert title.elem_classes == ["ia-hidden-carrier"], key


def test_the_sample_of_part_1_stands_beside_its_fields(tmp_path, madeup_out):
    """In step 2 of part 1 the first page of the sample stands beside the fields that name words of it; the table under them, with a
    dropdown for each word of the title row, has the whole width. The samples of parts 2 and 3, wide tables, stand below their fields.
    The buttons of a step stand at the foot of the part, under all of it."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    work = by_id(page, "exact-po-work")
    assert isinstance(work, gr.Row) and [child.elem_id for child in work.children] == ["exact-po-main", "exact-po-sample"]
    assert by_id(page, "exact-po-lines") in inside(by_id(page, "exact-po-sample"))
    fields = [block.label for block in inside(by_id(page, "exact-po-main")) if isinstance(block, gr.Textbox)]
    assert fields == [STRINGS["nl"][f"exact_field:{field}"] for field in _EXACT_FIELDS]
    step = by_id(page, "exact-po-step-2")
    assert [child.elem_id for child in step.children] == ["exact-po-work", "exact-po-table", "exact-po-title", "exact-po-slots", "exact-po-more"]
    assert len([block for block in inside(by_id(page, "exact-po-slots")) if isinstance(block, gr.Dropdown)]) == SLOTS
    for part in ("export", "articles"):
        drawn = "export-rows" if part == "export" else "articles-rows-drawn"
        assert by_id(page, drawn) in inside(by_id(page, f"exact-{part}-sample"))
        assert not isinstance(by_id(page, f"exact-{part}-sample").parent, gr.Row)
    for part, whole, bar in (("po", "exact-view-po", "exact-po-savebar"), ("export", "export-part", "export-savebar"),
                             ("articles", "articles-part", "articles-savebar")):
        last = [child for child in by_id(page, whole).children if not isinstance(child, gr.State)][-1]
        assert last is by_id(page, bar) and by_id(page, f"exact-step-nav-{part}") in inside(last), part


# --- the steps ---

def test_the_stepper_shows_one_step_at_a_time(tmp_path, madeup_out):
    """Parts 1, 2 and 3 open on their first step; a step of the stepper, or a button under the steps, shows that step alone
    (exact_step_shown), with the stepper and the buttons of that step, and keeps it for the part. The sample beside or below the fields
    shows in steps 1 and 2 and gives its room to the reading of step 3."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    stepped = fn_of(page, "exact_step_shown")
    groups = [f"exact-{part}-{name}" for part in EXACT_STEPPED for name in ("step-1", "step-2", "step-3", "sample")]
    for elem_id in groups:
        assert by_id(page, elem_id).visible is ("step-1" in elem_id or "sample" in elem_id), elem_id
    per_part = [[f"exact-{part}-step-1", f"exact-{part}-step-2", f"exact-{part}-step-3", f"exact-{part}-sample", f"exact-stepper-{part}",
                 f"exact-step-nav-{part}"] for part in EXACT_STEPPED]
    assert ids(stepped.outputs) == [*sum(per_part, []), None]
    assert sorted(stepped.targets) == sorted((by_id(page, f"exact-{kind}-{part}")._id, "click") for part in EXACT_STEPPED
                                             for kind in ("stepper", "step-nav"))
    for part in EXACT_STEPPED:
        assert by_id(page, f"exact-stepper-{part}").value == exact_stepper_html(part, 1)
        assert by_id(page, f"exact-step-nav-{part}").value == exact_step_nav_html(part, 1)
    outputs = stepped.fn(clicked(part="po", step=2), {}, "nl")
    po, export, articles, steps = outputs[0:6], outputs[6:12], outputs[12:18], outputs[18]
    assert [shown_of(update) for update in po[:4]] == [False, True, False, True]
    assert po[4:] == (exact_stepper_html("po", 2), exact_step_nav_html("po", 2))
    assert all(update == {"__type__": "update"} for update in export + articles) and steps == {"po": 2}
    third = stepped.fn(clicked(part="export", step=3), {"po": 2}, "en")
    assert [shown_of(update) for update in third[6:10]] == [False, False, True, False] and third[18] == {"po": 2, "export": 3}
    assert third[10:12] == (exact_stepper_html("export", 3), exact_step_nav_html("export", 3))
    for wrong in (clicked(part="numbers", step=2), clicked(part="po", step=4), clicked(part="po", step="x"), clicked()):
        nothing = stepped.fn(wrong, {"po": 2}, "nl")
        assert all(update == {"__type__": "update"} for update in nothing[:-1]) and nothing[-1] == {"__type__": "update"}


def test_a_part_that_is_set_opens_on_its_columns(tmp_path, madeup_out):
    """"Wijzigen" is for the columns: the link of a part that is set opens it on its second step, with the columns saved, and its first
    step stays one press away for another example. "Instellen" opens a part on its first step, and a part without steps as it is."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER | {"article_columns": {"item_code": "Artikel", "price": "Inkoopprijs"}})
    opened, stepped = fn_of(page, "exact_columns_opened"), fn_of(page, "exact_step_shown")
    assert opened.targets == fn_of(page, "exact_view_opened").targets and opened.outputs == stepped.outputs and opened.queue is False
    shown = opened.fn(clicked(part="articles"), {"po": 3}, "nl")
    assert [shown_of(update) for update in shown[12:16]] == [False, True, False, True] and shown[18] == {"po": 3, "articles": 2}
    assert shown[16:18] == (exact_stepper_html("articles", 2), exact_step_nav_html("articles", 2)) and "exact-step-articles-1" in shown[16]
    assert all(update == {"__type__": "update"} for update in shown[:12])
    for other in (clicked(part="po"), clicked(part="numbers"), clicked(part="x"), clicked()):
        assert all(update == {"__type__": "update"} for update in opened.fn(other, {"po": 3}, "nl"))


def test_the_set_up_of_the_articles_says_its_one_fact_where_it_counts(tmp_path, madeup_out):
    """The paragraph of the first step and the line that says that the part is set are out of sight, as carriers of what their handlers
    write. What to do when the export names no supplier stands under that column in the second step."""
    page = tab(tmp_path, madeup_out, **BUYER)[1]
    first, fields = by_id(page, "exact-articles-step-1"), by_id(page, "articles-fields")
    [intro] = [block for block in inside(first) if getattr(block, "value", None) == STRINGS["nl"]["exact_articles_intro"]]
    assert intro.elem_classes == by_id(page, "exact-articles-already").elem_classes == ["ia-hidden-carrier"]
    line = by_id(page, "articles-no-supplier")
    assert fields.children[-1] is line and words(said(line.value, "nl")) == "Geen kolom? Dan kiest u de leverancier op Prijslijst."
    assert words(said(line.value, "en")) == "No column? Then you choose the supplier on Price list."


def test_the_set_up_of_the_export_says_once_what_to_choose(tmp_path, madeup_out):
    """The line under the title says what to choose and the drop zone which files. The paragraph between them said both once more, without a
    style of its own and against the zone; it is out of sight, as that of the articles is, as a carrier of what its handlers write."""
    page = tab(tmp_path, madeup_out, **BUYER)[1]
    [intro] = [block for block in inside(by_id(page, "exact-export-step-1")) if getattr(block, "value", None) == STRINGS["nl"]["exact_export_intro"]]
    assert intro.elem_classes == ["ia-hidden-carrier"]


def test_testen_shows_the_step_of_the_reading(tmp_path, madeup_out):
    """After "Testen" of parts 1, 2 and 3 the open part shows its step 3, where the reading stands (exact_reading_shown, bound
    after each of the three presses of today, which stay as they are), when the press gave a reading: part 1's summary or its
    problems of the reading, the text of part 2's or part 3's trial read."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    followers = {getattr(page.fns[f.trigger_after].fn, "__name__", ""): f for f in page.fns.values()
                 if getattr(f.fn, "__name__", "") == "exact_reading_shown"}
    assert set(followers) == {"exact_tested", "export_tested", "articles_tested"}
    assert all(f.targets == [(None, "then")] for f in followers.values())
    view = fn_of(page, "exact_view_back").outputs[-1]
    readings = {"exact_tested": ["exact-summary", "exact-problems"], "export_tested": ["export-read"], "articles_tested": ["articles-read"]}
    for name, f in followers.items():
        assert f.inputs[0] is view and ids(f.inputs[3:]) == readings[name], name
    outputs = followers["articles_tested"].fn("articles", {"po": 2}, "nl", "Gelezen: 3 artikelen.")
    assert [shown_of(update) for update in outputs[12:16]] == [False, False, True, False] and outputs[18] == {"po": 2, "articles": 3}
    outputs = followers["exact_tested"].fn("po", {}, "nl", "", "- De pdf heeft geen tekst.")
    assert [shown_of(update) for update in outputs[0:4]] == [False, False, True, False] and outputs[18] == {"po": 3}
    assert all(update == {"__type__": "update"} for update in followers["exact_tested"].fn("overview", {}, "nl", "Gelezen", "")[:-1])


def test_a_refused_testen_leaves_the_part_on_its_step(tmp_path, madeup_out):
    """A "Testen" that gives no reading (a form or a sample refused, the refusal in the save bar) leaves the part on the step it
    was on, so that the field the refusal names stays in view; nothing is changed, the step kept neither."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    followers = {getattr(page.fns[f.trigger_after].fn, "__name__", ""): f for f in page.fns.values()
                 if getattr(f.fn, "__name__", "") == "exact_reading_shown"}
    for name, part, empty in (("exact_tested", "po", ("", "")), ("export_tested", "export", ("",)), ("articles_tested", "articles", ("",))):
        kept = followers[name].fn(part, {part: 2}, "nl", *empty)
        assert all(update == {"__type__": "update"} for update in kept), name
    # part 1 refused for real: a label typed, the title row not looked for; "Testen" gives the refusal and an empty reading
    tested = fn_of(page, "exact_tested")
    given = []
    for component in tested.inputs:
        label = getattr(component, "label", None)
        given.append("nl" if component is tested.inputs[-1] else "Ordernummer" if label == STRINGS["nl"]["exact_field:po_label"] else
                     [] if isinstance(getattr(component, "value", None), list) else getattr(component, "value", None))
    summary, header, lines, problems, note = tested.fn(*given)
    assert note and not summary and not problems
    assert all(update == {"__type__": "update"} for update in followers["exact_tested"].fn("po", {"po": 2}, "nl", summary, problems))


# --- what a set-up shows of its sample and of its reading ---

PARTS = {"po": ("exact_sample_shown", "exact_tested", "exact_saved", ["exact-po-lines", "exact-po-reading", "exact-po-answer"], 1 + len(EXACT_FORM) + 1 + SLOTS),
         "export": ("export_sample_shown", "export_tested", "export_saved", ["export-rows", "export-reading", "export-answer"], 1 + len(EXPORT_FORM) + 2),
         "articles": ("articles_sample_shown", "articles_tested", "articles_saved", ["articles-rows-drawn", "articles-reading", "articles-answer"],
                      1 + len(ARTICLE_FORM) + 1)}


def drawn_with(page, part: str, name: str):
    """The new listener `name` of a part guided in steps: the one that draws into that part's own HTML."""
    [found] = [f for f in page.fns.values() if name_of(f) == name and f.outputs[0].elem_id in PARTS[part][3]]
    return found


@pytest.mark.parametrize("part", EXACT_STEPPED)
def test_what_a_set_up_draws_hangs_on_the_presses_of_before(tmp_path, madeup_out, part):
    """What the steps show of the sample and of its reading is drawn by handlers beside those that read it, which keep their triggers,
    inputs and outputs: at another sample beside the handler that reads it, at "Testen" beside the trial read, and after the save, with
    its answer. Each takes the inputs of the handler beside it, and none stands in the page's queue."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    chosen, tested, saved, places, count = PARTS[part]
    sampled, tried, written = (drawn_with(page, part, name) for name in ("exact_sample_drawn", "exact_test_drawn", "exact_save_drawn"))
    assert sampled.targets == fn_of(page, chosen).targets and ids(sampled.outputs) == places
    assert tried.targets == fn_of(page, tested).targets and tried.inputs == fn_of(page, tested).inputs and ids(tried.outputs) == [*places[1:], None]
    assert written in after(page, saved, "exact_save_drawn") and written.outputs == tried.outputs
    note = {"po": "exact-note", "export": "export-note", "articles": "articles-note"}[part]
    assert written.inputs[0].elem_id == note and written.inputs[1:] == fn_of(page, saved).inputs and len(tried.inputs) == count + (3 if part == "po" else 2)
    marks = [f for f in page.fns.values() if name_of(f) == "exact_title_marked" and ids(f.outputs) == places[:1]]
    if part == "po":                                     # "Kopregel zoeken", and the fill of the form with the title row of the file
        [(filled, step)] = behind(page, "exact_opened", "exact_title_marked")                    # only while there is a sample
        assert [step.js, step.inputs] == [_ONLY_GIVEN_JS, sampled.inputs[:1]] and set(marks) == {filled, *after(page, "exact_title_found", "exact_title_marked")}
    else:                                                # another row typed as the row with the column titles
        assert [f.targets for f in marks] == [fn_of(page, chosen.replace("sample", "header")).targets]
    for f in (sampled, tried, written, *marks):
        assert f.queue is False and f.show_progress == "hidden"


def test_the_sample_of_part_1_is_drawn_with_its_title_row(tmp_path, madeup_out):
    """Another sample draws its first page line by line and takes the reading and the answer of the earlier one away; the title row that
    "Kopregel zoeken" found is marked in it. A sample that cannot be read says why where its lines would stand, in both languages."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    sampled, marked = drawn_with(page, "po", "exact_sample_drawn").fn, drawn_with(page, "po", "exact_sample_drawn")
    lines, reading, answer = sampled(str(ANDERS_PO), [])
    assert lines.count("<li>") == lines.count("<li") > 10 and "Proefleverancier S23" in lines
    assert (reading, answer) == (exact_reading_html(), exact_answer_html())
    mark = [f for f in page.fns.values() if name_of(f) == "exact_title_marked" and f.outputs == marked.outputs[:1]][0].fn
    found = mark(str(ANDERS_PO), fn_of(page, "exact_title_found").fn(str(ANDERS_PO), "Artikelcode", [], *[None] * SLOTS, "nl")[0])
    [row] = re.findall(r'<li aria-current="true">(.*?)</li>', found)
    assert "Artikelcode" in row and found.replace(' aria-current="true"', "") == lines
    scan, *_ = sampled(str(madeup_out / "MU05_conf.pdf"), [])
    for language, strings in STRINGS.items():
        assert strings["exact_problem:scan"] in words(said(scan, language)) and "<li" not in scan


def test_a_refused_testen_says_why_beside_its_button_and_names_the_fields(tmp_path, madeup_out):
    """A "Testen" of a form that says too little gives no reading: the reasons stand beside the button that was pressed, in both
    languages, one for each field at fault, and the fields by their names, by which the style rules give them their red edge."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    before = path.read_bytes()
    empty = dict.fromkeys(EXPORT_FORM, "")
    for part, given, refused in (
            ("po", exact_args(ANDERS_PO, {field: [] if field == "title_row" else "comma" if field == "numbers" else False if field == "per_piece" else ""
                                          for field in (*EXACT_FORM, "title_row")}, []), ["po_label", "title_row"]),
            ("export", export_args(None, EXPORT_NL_FORM | empty), ["po_number", "item_code", "sample"]),
            ("articles", articles_args(None, ARTICLES_FORM | dict.fromkeys(ARTICLE_FORM, "")), ["item_code", "price", "sample"])):
        reading, answer, _ = drawn_with(page, part, "exact_test_drawn").fn(*given)
        assert re.search(r'data-refused="([^"]*)"', answer)[1].split() == refused, part
        tested = fn_of(page, PARTS[part][1]).fn
        for language in STRINGS:                         # what stands beside the button is what the note of the set-up says in that language
            told = "".join(words(said(answer, language)).split())
            assert told and told == "".join(tested(*given[:-1], language)[-1].split()), (part, language)
    assert path.read_bytes() == before


def test_a_reading_and_a_save_give_their_verdict_in_the_last_step(tmp_path, madeup_out):
    """The last step of a set-up says on top what became of the press: a trial read that found nothing wrong is a success that asks for the
    save; a save that wrote is a success that says so; a save of a form that another browser tab overtook is a refusal that says that
    nothing was saved and why. Every answer stands in both languages, and no refusal has the mark of a success."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    sample = articles_sample(tmp_path)
    given = {"po": exact_args(ANDERS_PO), "export": export_args(EXPORT_NL), "articles": articles_args(sample)}
    for part, (_, tested, saved, _, _) in PARTS.items():
        reading, answer, _ = drawn_with(page, part, "exact_test_drawn").fn(*given[part])
        assert "tone-done" in reading and "tone-problem" not in reading and answer == exact_answer_html(), part
        assert not held(path).get({"po": "po_layout", "export": "export_columns", "articles": "article_columns"}[part])
        note = fn_of(page, saved).fn(*given[part])[0]
        written, answer, _ = drawn_with(page, part, "exact_save_drawn").fn(note, *given[part])
        assert "tone-done" in written and answer == exact_answer_html()
        for language, strings in STRINGS.items():
            assert strings["exactview:saved"] in words(said(written, language)), (part, language)
        assert held(path)[{"po": "po_layout", "export": "export_columns", "articles": "article_columns"}[part]]
        # the same press again: what the part was filled with is no longer what the file holds
        note = fn_of(page, saved).fn(*given[part])[0]
        refused, answer, _ = drawn_with(page, part, "exact_save_drawn").fn(note, *given[part])
        assert "tone-done" not in refused and "tone-problem" in refused, part
        for language, strings in STRINGS.items():
            told, why = words(said(refused, language)).lower(), strings["exact_changed" if part == "po" else "exact_export_changed"].lower()
            assert told.startswith(strings["exactview:not_saved"].lower()) and why.partition(": ")[2] in told, (part, language)


def test_a_form_filled_again_takes_the_reading_of_another_form_away(tmp_path, madeup_out):
    """Each visit to the settings tab fills the forms from the settings file again. What stands in the last step and beside the buttons is of
    the form that was tested, and it goes when the file gives another one, so that a save never writes a form that the reading above it is
    not of. A form that is the one tested, as after its save, keeps them, and so does a page on which nothing was tested. The state that
    keeps the form tested stands inside the section: one made beside the sections made the list draw its last section twice."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    [sections] = [block for block in page.blocks.values() if isinstance(block, gr.Tabs) and block.elem_id == "settings-sections"]
    assert all(isinstance(child, gr.Tab) for child in sections.children)
    given = {"po": exact_args(ANDERS_PO), "export": export_args(EXPORT_NL), "articles": articles_args(articles_sample(tmp_path))}
    for part, opened in (("po", "exact_opened"), ("export", "export_opened"), ("articles", "articles_opened")):
        fill, tested = fn_of(page, opened), drawn_with(page, part, "exact_test_drawn")
        [(again, step)] = behind(page, opened, "exact_form_refilled")
        assert step.js == _EXACT_IF_TRIED_JS
        presses = [f for f in page.fns.values() if f.js == _EXACT_TRIED_JS and f.fn is None]                  # "Testen" and the save
        assert {source for f in presses for source, _ in f.targets} >= {source for name in PARTS[part][1:3] for source, _ in fn_of(page, name).targets}
        note = {"po": "exact-note", "export": "export-note", "articles": "articles-note"}[part]
        assert again.queue is False and again.show_progress == "hidden" and ids(again.outputs) == [*PARTS[part][3][1:], note, None]
        assert again.inputs == [tested.outputs[-1], *tested.inputs[1:-2]] and again.outputs[-1] is tested.outputs[-1]

        def filled() -> list:
            """The form as the settings file fills it: the values that the page then holds in the inputs of `again` after the first."""
            shown = dict(zip([block._id for block in fill.outputs], fill.fn(*([None] * (len(fill.inputs) - 1)), "nl")))
            values = [shown[block._id] for block in again.inputs[1:]]
            return [value["value"] if isinstance(value, dict) else value for value in values]

        kept = [{"__type__": "update"}] * 4
        assert list(again.fn(None, *filled())) == kept, part                       # nothing was tested yet
        tried = tested.fn(*given[part])[-1]
        assert list(again.fn(tried, *given[part][1:-2])) == kept, part
        assert again.fn(tried, *filled()) == (exact_reading_html(), exact_answer_html(), "", None), part
        note = fn_of(page, PARTS[part][2]).fn(*given[part])[0]
        written = drawn_with(page, part, "exact_save_drawn").fn(note, *given[part])[-1]
        assert list(again.fn(written, *filled())) == kept, part


def test_a_part_that_is_set_says_so_above_its_sample(tmp_path, madeup_out):
    """A part that the settings file holds says in its first step that it is set already and that a save replaces it; one that is not set
    says nothing. The line is filled where the overview's rows are, and after the save of a part guided in steps."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    shown = fn_of(page, "exact_already_shown")
    assert ids(shown.outputs) == ["exact-po-already", "exact-export-already", "exact-articles-already"]
    assert sorted(shown.targets) == sorted(fn_of(page, "exact_overview_shown").targets) and shown.queue is False
    for part in EXACT_STEPPED:
        assert len(after(page, PARTS[part][2], "exact_already_shown")) == 1, part
    assert shown.fn("nl") == ("", "", "")
    by_hand(path, export_columns=EXPORT_COLUMNS)
    po, export, articles = shown.fn("nl")
    assert po == articles == ""
    for language, strings in STRINGS.items():
        assert words(said(export, language)) == strings["exactview:already"]


def test_each_answer_of_the_section_gets_the_mark_of_what_it_says(tmp_path, madeup_out):
    """Every answer line that stands in the section gets its mark, done, information or a refusal, right after the event that fills it."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    toned = {(name_of(page.fns[f.trigger_after]), f.outputs[0].elem_id) for f in page.fns.values() if name_of(f) == "exact_answer_toned"}
    assert toned == {("exact_switch_answered", "exact-switch-note"), ("exact_sample_shown", "exact-sample-note"), ("exact_title_found", "exact-title-note"),
                     ("exact_opened", "exact-title-note"), ("export_sample_shown", "export-sample-note"), ("export_header_shown", "export-sample-note"),
                     ("articles_sample_shown", "articles-sample-note"), ("articles_header_shown", "articles-sample-note"),
                     ("exact_numbers_saved", "exact-number-note"), ("test_mode_saved", "tryout-note"), ("tryout_made", "tryout-note"),
                     ("tryout_given", "tryout-note"), ("tryout_cart_made", "tryout-note")}
    for f in page.fns.values():
        if name_of(f) == "exact_answer_toned":
            assert f.inputs == f.outputs and f.queue is False


def test_the_refused_fields_of_the_number_recognition_are_named(tmp_path, madeup_out):
    """A refused save of the number recognition names the fields at fault by data, for their red edge; its answer names them by their
    labels, the two fields of the digits by one name. Another answer names none, nor does the page after the language switch, which
    empties the answer."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    refused = fn_of(page, "exact_numbers_refused")
    assert refused.targets == [(by_id(page, "exact-number-note")._id, "change")] and refused.queue is False
    fields_of = lambda *values: re.fullmatch(r'<span hidden data-refused="([^"]*)"></span>', refused.fn(*values))[1].split()
    saved, opened = fn_of(page, "exact_numbers_saved").fn, fn_of(page, "exact_numbers_opened").fn
    for most, (language, strings) in zip(("7", "9"), STRINGS.items()):
        filled = opened("nl")[-1]
        note = saved("", "9", "4", filled, language)[0]
        assert strings["exact_field:po_words"] in note and strings["exactview:digits"] in note
        assert fields_of(note, "", "9", "4") == ["words", "digits"] and fields_of(note, "PO", "9", "4") == ["digits"]
        note = saved("PO, Order", "5", most, "another pattern", language)[0]            # another browser tab saved: no field is at fault
        assert fields_of(note, "PO, Order", "5", most) == []
        note = saved("PO, Order", "5", most, filled, language)[0]
        assert note == strings["settings_buyer_saved"] and fields_of(note, "", "", "") == []
        assert fields_of("", "", "", "") == [] == fields_of(None, "", "", "")


def test_a_refusal_of_the_number_recognition_goes_with_the_refused_words(tmp_path, madeup_out):
    """Each visit to the settings tab fills the two fields from the settings file again: a refusal of the words that stood there goes, and
    with it the red edge of its field, while another answer stays."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    [(again, step)] = behind(page, "exact_numbers_opened", "exact_numbers_refilled")
    assert [step.js, step.inputs] == [_ONLY_GIVEN_JS, again.inputs]
    assert ids(again.inputs) == ids(again.outputs) == ["exact-number-note"] and again.queue is False and again.show_progress == "hidden"
    saved, filled = fn_of(page, "exact_numbers_saved").fn, fn_of(page, "exact_numbers_opened").fn("nl")[-1]
    for language, strings in STRINGS.items():
        assert again.fn(saved("", "9", "4", filled, language)[0]) == "" == again.fn("") == again.fn(None)
        assert again.fn(strings["settings_buyer_saved"]) == strings["settings_buyer_saved"]


# --- the language switch and the timer ---

def test_the_view_survives_the_language_switch(tmp_path, madeup_out):
    """One listener of this lane on the language switch, outside the queue (exact_overview_relabelled): the overview's rows and the ways
    back in the other language. It leaves the steppers and the buttons under the steps as they are, since they hold both languages: an
    answer that comes late would show the step of before. No listener of the switch, nor of the page's timer, changes which view or step
    is shown, so that the part open stays open, nor what a set-up shows of its sample and of its reading."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    relabelled = fn_of(page, "exact_overview_relabelled")
    language = fn_of(page, "exact_relabel").inputs[0]
    assert relabelled.targets == [(language._id, "change")] and relabelled.queue is False
    assert ids(relabelled.outputs) == ["exact-overview-state", "exact-overview-parts", *[f"exact-back-{part}" for part in EXACT_PARTS],
                                       *[f"exact-stepper-{part}" for part in EXACT_STEPPED], *[f"exact-step-nav-{part}" for part in EXACT_STEPPED],
                                       "exact-switch-note"]
    en = STRINGS["en"]
    state, parts, *rest = relabelled.fn("en", {"po": 2, "articles": 3})
    backs, drawn, switch_note = rest[:5], rest[5:11], rest[11]
    assert switch_note == ""                             # the answer of the switch emptied, as the try-out's own note is
    assert en["exact_title"] in state and en["exactview:row:po"] in parts
    assert all(back == {"__type__": "update", "value": en["exact_title"]} for back in backs)
    assert all(left == {"__type__": "update"} for left in drawn)
    held_open = {by_id(page, elem_id)._id for elem_id in ["exact-overview", *VIEWS.values()]}
    held_open |= {by_id(page, f"exact-{part}-{name}")._id for part in EXACT_STEPPED for name in ("step-1", "step-2", "step-3", "sample")}
    held_open |= {fn_of(page, "exact_view_back").outputs[-1]._id, fn_of(page, "exact_step_shown").outputs[-1]._id}
    held_open |= {by_id(page, elem_id)._id for _, _, _, places, _ in PARTS.values() for elem_id in places}
    [ticker] = [block for block in page.blocks.values() if isinstance(block, gr.Timer)]
    for f in page.fns.values():
        if (language._id, "change") in f.targets or (ticker._id, "tick") in f.targets:
            assert not {block._id for block in f.outputs} & held_open, getattr(f.fn, "__name__", "")


def test_the_new_words_exist_in_both_languages():
    keys = [key for key in STRINGS["nl"] if key.startswith("exactview:")]
    assert len(keys) > 60 and keys == [key for key in STRINGS["en"] if key.startswith("exactview:")]
    for key in keys:
        for language in ("nl", "en"):
            assert STRINGS[language][key], (language, key)
            assert "\u2014" not in STRINGS[language][key] and "\u2013" not in STRINGS[language][key], key
    assert [STRINGS["nl"][f"exactview:step:{n}"] for n in (1, 2, 3)] == ["Voorbeeld kiezen", "Kolommen aanwijzen", "Testen en opslaan"]
    assert (STRINGS["nl"]["exactview:open:set"], STRINGS["nl"]["exactview:open:change"]) == ("Instellen", "Wijzigen")


# --- the test mode ---

def test_the_test_mode_switch_still_saves_when_toggled(tmp_path, madeup_out):
    """The switch stands at the foot of the overview; its toggle saves as today (test_mode_saved, bound to the buyer's toggle with the
    inputs and outputs of today)."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    saved = fn_of(page, "test_mode_saved")
    switch = saved.inputs[0]
    assert saved.targets == [(switch._id, "input")] and (switch.label, switch.info) == (nl["tryout_switch"], nl["tryout_switch_help"])
    place = by_id(page, "exact-overview-switch")
    assert switch in inside(place) and place.parent is by_id(page, "exact-overview")
    filled = fn_of(page, "tryout_opened").fn("nl")[1]
    saved.fn(True, filled, "nl")
    assert held(path)["test_mode"] is True


def test_the_answer_of_the_switch_stands_under_it_in_the_overview(tmp_path, madeup_out):
    """Every answer of the switch stands right under it, in the overview where it stands (the try-out's own note, which
    test_mode_saved fills as today, lies in the view of Proefdraaien, hidden while the overview shows): a new line
    (exact-switch-note) filled after each toggle by exact_switch_answered with that note. A toggle that saves says so; one that
    another tab or the file overtook says that the switch now shows the file; one on a settings file that cannot be read gives the
    file's line."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    saved = fn_of(page, "test_mode_saved")
    [answered] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "exact_switch_answered"]
    assert page.fns[answered.trigger_after] is saved and answered.targets == [(None, "then")]
    assert ids(answered.inputs) == ["tryout-note"] and ids(answered.outputs) == ["exact-switch-note"]
    line = by_id(page, "exact-switch-note")
    assert isinstance(line, gr.Markdown) and "answer" in line.elem_classes
    place = by_id(page, "exact-overview-switch")
    shown = [block for block in inside(place) if not isinstance(block, (gr.Column, gr.layouts.Form))]
    assert shown == [saved.inputs[0], by_id(page, "exact-overview-mode"), line]            # the switch, what it does, and its answer
    [toned] = after(page, "exact_switch_answered", "exact_answer_toned")
    assert page.fns[toned.trigger_after] is answered and ids(toned.inputs) == ids(toned.outputs) == ["exact-switch-note"]
    for answer, classes in ((nl["tryout_saved"], ["answer", "ia-answer", "tone-done"]), (nl["tryout_switch_refilled"], ["answer", "ia-answer", "tone-problem"]),
                            ("", ["answer"]), (None, ["answer"])):
        assert toned.fn(answer) == {"__type__": "update", "elem_classes": classes}
    assert by_id(page, "tryout-note") in inside(by_id(page, "exact-view-tryout"))
    filled = fn_of(page, "tryout_opened").fn("nl")[1]
    note = saved.fn(True, filled, "nl")[-1]
    assert answered.fn(note) == note and note.startswith(nl["tryout_saved"]) and held(path)["test_mode"] is True
    by_hand(path, test_mode=False)                                    # another tab, or the file itself, turned it off meanwhile
    note = saved.fn(False, True, "nl")[-1]
    assert answered.fn(note) == nl["tryout_switch_refilled"]
    path.write_text('{"language": "nl", ', encoding="utf-8")          # a settings file cut short
    note = saved.fn(True, False, "nl")[-1]
    assert answered.fn(note) == note == unreadable("nl", slip=(1, 20))
    assert answered.fn(None) == ""


def test_the_overview_follows_a_change_of_the_file(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    shown = fn_of(page, "exact_overview_shown").fn
    state, parts = shown("nl")
    assert rows(parts)[1][:3] == (nl["exactview:row:export"], "attention", nl["rail_state:not_set"])
    assert nl["exactview:left:many"].format(n=3) in state
    by_hand(path, export_columns=EXPORT_COLUMNS)
    state, parts = shown("nl")
    assert rows(parts)[1][:3] == (nl["exactview:row:export"], "done", nl["rail_state:set"])
    assert nl["exactview:left:many"].format(n=2) in state


def test_on_a_public_link_and_without_a_file_the_new_handlers_are_not_there_either(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, share=True, **BUYER)
    assert not {getattr(f.fn, "__name__", "") for f in page.fns.values()} & NEW_HANDLERS
    assert not {getattr(f.fn, "__name__", "") for f in build_app(deps(tmp_path / "nofile", madeup_out)).fns.values()} & NEW_HANDLERS
    path, page, made = tab(tmp_path / "file", madeup_out, **BUYER)
    assert NEW_HANDLERS <= {getattr(f.fn, "__name__", "") for f in page.fns.values()}


def test_the_focus_moves_with_the_view(tmp_path, madeup_out):
    """After a part opens, the focus goes to its way back, and after the way back to the link that opened it; after a step is shown,
    to that step in the stepper; each by a script in the browser bound after the handler."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    for name, found in (("exact_view_opened", "exact-back-"), ("exact_tryout_opened", "exact-back-"), ("exact_view_back", "exact-open-"),
                        ("exact_step_shown", 'aria-current="step"')):
        scripts = [f.js for f in page.fns.values() if f.trigger_after == fn_of(page, name)._id and f.fn is None]
        assert scripts and found in scripts[0], name


# --- the style rules ---

def test_the_ids_of_the_rules_and_the_script_stand_on_the_page(tmp_path, madeup_out):
    """Every id that a rule or the script of the view looks for is that of a block of the page or of its HTML: a block that gets another
    name does not lose its look unseen."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    there = {block.elem_id for block in page.blocks.values() if getattr(block, "elem_id", None)}
    there |= {name for block in page.blocks.values() if isinstance(getattr(block, "value", None), str) for name in re.findall(r' id="([\w-]+)"', block.value)}
    named = set(re.findall(r"#([a-z][\w-]*)", view_exact.CSS + view_exact.JS))
    assert len(named) > 40 and not named - there


def test_the_rules_name_the_two_sections_and_nothing_else():
    """Every rule of the view names a part of "Koppeling met Exact" or of "Stand van de assistent", so that it changes no other tab."""
    heads = [head.strip() for head in re.findall(r"^\s*([^{}@/\n][^{}\n]*)\{", view_exact.CSS, re.M)]
    assert len(heads) > 100
    for head in heads:
        for one in selectors(head):
            assert re.search(r"exact-|#export-|#articles-|#tryout-|#assistant-|#exact|\.ia-steps", one), one


@pytest.mark.parametrize("look_id", ["standaard", "grootboek", "glas", "glas-donker"])
def test_the_marks_of_the_overview_and_the_stepper_hold_their_contrast_in_every_look(look_id):
    """The state words and the refusals are drawn in the colour of their tone on the section's surface, the shown step's number in the
    colour on the accent, its word in the ink and those of the other steps in the muted ink on the surface, the marked row of a sample in
    the ink on the accent's tint, and the links and the ways back in the colour of the focus ring on the surface: text, 4.5:1."""
    from aid.review.looks import look_tokens
    from aid.tests.test_settings_tab import contrast
    tokens = look_tokens(look_id)
    for tone in ("done", "attention", "problem"):
        assert contrast(tokens[f"--ia-{tone}"], tokens["--ia-surface"]) >= 4.5, tone
    assert contrast(tokens["--ia-on-accent"], tokens["--ia-accent"]) >= 4.5
    assert contrast(tokens["--ia-ink"], tokens["--ia-accent-tint"]) >= 4.5
    assert contrast(tokens["--ia-ink"], tokens["--ia-surface"]) >= 4.5 and contrast(tokens["--ia-muted"], tokens["--ia-surface"]) >= 4.5
    assert contrast(tokens["--ia-ring"], tokens["--ia-surface"]) >= 4.5            # the links and the way back


# --- the helps and the headings of the parts ---

HELPS = {"exact-po-senders": ("exact_help:senders",),
         "exact-po-main": ("exact_help:po_label", "exact_help:label", "exactview:help:version", "exactview:help:supplier_line"),
         "exact-po-table": ("exactview:help:title_word", "exact_help:table_end", "exactview:help:per_piece"),
         "exact-export-step-2": ("exact_export_help:line_id",)}


def test_every_help_of_the_parts_stands_whole_behind_a_question_mark(tmp_path, madeup_out):
    """The fields of the parts carry no help under them: a "?" beside their heading or their label opens the helps of those fields, whole and
    in both languages, so that they need no listener and stay open through the language switch. No help of the section is lost: the one
    of the number recognition, which is short, stands under its field."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    drawn = []
    for place, keys in HELPS.items():
        [found] = [block for block in inside(by_id(page, place)) if isinstance(block, gr.HTML) and "ia-question" in (block.value or "")]
        drawn.append(found)
        [told] = re.findall(r'<details class="ia-more ia-question">.*?</summary>(.*?)</details>', found.value)
        for language, strings in STRINGS.items():
            assert strings["rules_more"] in words(said(found.value, language))
            assert words(re.search(rf'<p lang="{language}">(.*?)</p>', told)[1]) == "".join(strings[key] for key in keys), (place, language)
    assert not [f for f in page.fns.values() if any(block in drawn for block in f.outputs)]
    words_of_number = [block for block in inside(by_id(page, "exact-view-numbers")) if getattr(block, "info", None)]
    assert [block.info for block in words_of_number] == [STRINGS["nl"]["exact_help:po_words"]]
    held_back = {key for keys in HELPS.values() for key in keys} | {"exact_help:po_words"}
    assert {key for key in STRINGS["nl"] if key.startswith(("exact_help:", "exact_export_help:", "exactview:help:"))} == held_back
    fields = [block for part in EXACT_STEPPED for block in inside(by_id(page, VIEWS[part])) if isinstance(block, (gr.Textbox, gr.Dropdown, gr.Radio, gr.Checkbox))]
    assert len(fields) > 40 and not [block.label for block in fields if block.info]


def test_an_example_in_a_field_follows_the_language_switch(tmp_path, madeup_out):
    """What stands in an empty field cannot hold two languages: today's handler of the language switch writes it with the field's label."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    relabel = fn_of(page, "exact_relabel")
    outputs = relabel.fn("en", None, "comma", [], *[None] * (len(relabel.inputs) - 4))
    given = {block.label: update for block, update in zip(relabel.outputs, outputs) if isinstance(update, dict) and getattr(block, "label", None)}
    [table_end] = [block for block in relabel.outputs if getattr(block, "label", None) == nl["exact_field:table_end"]]
    assert table_end.placeholder == nl["exactview:empty_end"]
    assert (given[table_end.label]["placeholder"], given[table_end.label]["label"]) == (en["exactview:empty_end"], en["exact_field:table_end"])
    assert nl["exactview:senders_example"] == en["exactview:senders_example"]                 # an address, the same in both


def test_each_part_view_has_its_title_as_its_heading(tmp_path, madeup_out):
    """Each part has one heading, its name, in both languages, right under the way back."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    titles = {"po": "exact_part_po", "numbers": "exact_numbers_title", "export": "exact_part_export", "articles": "exact_part_articles", "tryout": "tryout_title"}
    assert tuple(titles) == EXACT_PARTS
    for part, key in titles.items():
        drawn = [block.value for block in inside(by_id(page, VIEWS[part])) if isinstance(block, gr.HTML) and "<h2>" in (block.value or "")]
        assert len(drawn) == 1 and drawn[0].count("<h2>") == 1, part
        for language, strings in STRINGS.items():
            assert words(re.search(r"<h2>(.*?)</h2>", said(drawn[0], language))[1]) == strings[key], (part, language)
