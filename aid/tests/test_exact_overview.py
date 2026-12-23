"""Tests of the section "Koppeling met Exact" of the settings redesign (plan of 3 December 2026, Task 6): the section opens on an
overview (exact-overview) with the state lines of today as rows and one row per part with its state and a button, the switch of the
test mode in its last row; each part opens as a view of its own with a way back, and parts 1, 2 and 3 are guided in three steps
(Voorbeeld kiezen, Kolommen aanwijzen, Testen en opslaan), one shown at a time, with the sample of part 1 beside its fields. Every
handler of today keeps its triggers, inputs and outputs: each part's view holds its components of today, and the new parts are new
handlers (exact_overview_shown, exact_view_opened, exact_view_back, exact_step_shown, exact_reading_shown and the one listener on the
language switch, exact_overview_relabelled), and exact_switch_answered, which shows the answer of the switch under it in the
overview."""
import re
from html import escape

import pytest

from aid.madeup.generate import TRYOUT_PO_LAYOUT
from aid.review import look
from aid.review.i18n import STRINGS
from aid.review.page import (_EXACT_FIELDS, EXACT_PARTS, EXACT_STEPPED, build_app, exact_parts_html, exact_state_html, exact_step_nav_html,
                             exact_stepper_html, import_gradio)
from aid.settings import Settings
from aid.tests.conftest import deps
from aid.tests.helpers import EXPORT_COLUMNS
from aid.tests.test_settings_tab import BUYER, by_hand, held, section, tab, unreadable

NEW_HANDLERS = {"exact_overview_shown", "exact_view_opened", "exact_view_back", "exact_step_shown", "exact_reading_shown",
                "exact_overview_relabelled", "exact_switch_answered"}
NEW_WORDS = ("exactview:setup", "exactview:row:po", "exactview:row:numbers", "exactview:row:export", "exactview:row:articles", "exactview:row:tryout",
             "exactview:open:set", "exactview:open:change", "exactview:open:tryout", "exactview:mode:on", "exactview:mode:off", "exactview:steps", "exactview:step:1",
             "exactview:step:2", "exactview:step:3", "exactview:next", "exactview:previous", "exactview:short:label",
             "exactview:short:table_end", "exactview:short:senders")
VIEWS = {"po": "exact-view-po", "numbers": "exact-view-numbers", "export": "exact-view-export", "articles": "exact-view-articles",
         "tryout": "exact-view-tryout"}


def fn_of(page, name: str):
    """The one listener of the page whose function has this name and that is bound to an event of its own (not after another)."""
    [found] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name and f.trigger_after is None]
    return found


def made_up(**values) -> Settings:
    return Settings(buyer_email="buyer@example.com", aid_email="aid@example.com", approver_email="approver@example.com",
                    cases_root="cases", po_store_root="po_store", watched_folder="inbox", **values)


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


def text_of(markup: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", markup)).strip()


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
    assert STRINGS["nl"]["exact_layout"] in state and STRINGS["nl"]["exactview:row:po"] in parts


def test_the_overview_rows_follow_the_state_lines(tmp_path, madeup_out):
    """The state lines of today, each as a row: the words before its colon as the label, the words after it as the value, a line
    without a colon whole. The layout of the PO and the columns of the export are a state, with the icon and the word of their
    tone; the counts are values. Whatever the state lines say stands in the rows, in the page's language."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    unset = made_up()
    lines = [nl["exact_state_unset"], nl["exact_state_none"], nl["exact_state_columns_unset"], nl["exact_state_no_export"],
             nl["exact_state_unread"].format(n=2), nl["exact_state_waiting"].format(n=1), nl["exact_state_to_enter"].format(n=3)]
    rows = exact_state_html(unset, lines, nl)
    assert rows.count('class="ia-status-row') == 7
    assert rows.count("tone-attention") == 2 and "tone-done" not in rows
    words = text_of(rows).casefold()
    for line in lines:                                   # every word of today's lines stands in the rows
        for word in re.findall(r"\w+", line):
            assert word.casefold() in words, word
    assert nl["rail_state:not_set"] in text_of(rows) and "ia-icon-attention" in rows
    assert '<span class="ia-status-label">Bestanden in de bewaakte map die de assistent niet kon lezen</span>' in rows
    assert '<span class="ia-status-value">2</span>' in rows
    set_up = unset.model_copy(update={"export_columns": EXPORT_COLUMNS, "po_layout": None})
    lines_set = [nl["exact_state_unset"], nl["exact_state_none"], nl["exact_state_columns_set"], *lines[3:]]
    assert exact_state_html(set_up, lines_set, nl).count("tone-done") == 1
    english = exact_state_html(unset, [en["exact_state_unset"], *lines[1:]], en)
    assert en["rail_state:not_set"] in text_of(english) and en["exact_layout"] in english


def test_the_overview_rows_escape_what_the_state_lines_hold():
    nl = STRINGS["nl"]
    rows = exact_state_html(made_up(), ['Opmaak van de inkooporder: <b>&', "Een regel <i>zonder</i> dubbele punt."], nl)
    assert "<b>" not in rows and "<i>" not in rows and "&lt;i&gt;zonder&lt;/i&gt;" in rows


@pytest.mark.parametrize("language", ["nl", "en"])
def test_each_part_has_a_row_with_its_state_and_a_button(language):
    """One row per part, in the order of the views: part 1, the number recognition, part 2, part 3 and the test mode. A part that is
    set says so with the icon and the word "Ingesteld" and offers "Wijzigen"; one that is not says "Nog niet ingesteld" and offers
    "Instellen"; the number recognition always has a pattern; the test mode says "Aan" or "Uit" and offers "Proefdraaien". Each
    button names its part in data-part, which its click sends, and carries the part's name for a screen reader."""
    words = STRINGS[language]
    parts = exact_parts_html(made_up(), words)
    assert re.findall(r'id="(exact-part-[a-z]+)"', parts) == ["exact-part-po", "exact-part-numbers", "exact-part-export",
                                                              "exact-part-articles", "exact-part-tryout"]
    assert re.findall(r'data-part="([a-z]+)"', parts) == list(EXACT_PARTS)
    assert words["exactview:setup"] in parts
    rows = re.findall(r'<div class="ia-status-row[^"]*" id="exact-part-[a-z]+">.*?</div>', parts, re.S)
    po, numbers, export, articles, tryout = rows
    assert words["rail_state:not_set"] in po and "tone-attention" in po and f">{words['exactview:open:set']}<" in po
    assert "tone-done" in numbers and f">{words['exactview:open:change']}<" in numbers
    assert words["rail_state:not_set"] in export and words["rail_state:not_set"] in articles
    assert f">{words['exactview:mode:off']}<" in tryout and f">{words['exactview:open:tryout']}<" in tryout and "tone-info" in tryout
    assert f'aria-label="{words["exactview:open:set"]}: {words["exactview:row:po"]}"' in po
    done = made_up(po_layout=TRYOUT_PO_LAYOUT, export_columns=EXPORT_COLUMNS, article_columns={"item_code": "Code", "price": "Prijs"},
                    test_mode=True)
    po, numbers, export, articles, tryout = re.findall(r'<div class="ia-status-row[^"]*" id="exact-part-[a-z]+">.*?</div>',
                                                       exact_parts_html(done, words), re.S)
    for row in (po, export, articles):
        assert words["rail_state:set"] in row and "tone-done" in row and f">{words['exactview:open:change']}<" in row
    assert f">{words['exactview:mode:on']}<" in tryout and "tone-attention" in tryout


def test_the_number_recognition_row_names_its_words_or_an_own_pattern():
    nl = STRINGS["nl"]
    numbers = re.search(r'id="exact-part-numbers">.*?</div>', exact_parts_html(made_up(), nl), re.S).group(0)
    assert "Inkooporder" in numbers and "PO" in numbers
    own = re.search(r'id="exact-part-numbers">.*?</div>', exact_parts_html(made_up(po_number_pattern=r"X-(\d{5})"), nl), re.S).group(0)
    assert nl["exact_po_number_own"] in own


# --- a part as a view of its own ---

def test_a_part_opens_and_back_returns(tmp_path, madeup_out):
    """A row's button opens its part (exact_view_opened): the overview goes, that part's view shows, the others stay hidden, and the
    state of the view names the part. A part the page does not know changes nothing. The way back of each view (exact_view_back)
    shows the overview again. Nothing is written into the settings file."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    before = held(path)
    opened, back = fn_of(page, "exact_view_opened"), fn_of(page, "exact_view_back")
    assert ids(opened.outputs) == ids(back.outputs) == ["exact-overview", *VIEWS.values(), None]
    assert opened.targets == [(by_id(page, "exact-overview-parts")._id, "click")]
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
    """Each view holds the components of today of its part, so that their handlers keep their triggers, inputs and outputs; the
    state lines of today stay in the overview as the carrier of what their handlers show, hidden by a class; and the switch of the
    test mode stands in the overview's last row."""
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
        assert "ia-savebar" in by_id(page, elem_id).elem_classes


def test_the_sample_of_part_1_stands_beside_its_fields(tmp_path, madeup_out):
    """Part 1's first page of the sample stands in a column of its own beside the steps' column (a row that wraps where the window
    has no room for both); the samples of parts 2 and 3, wide tables, stand below their fields."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    work = by_id(page, "exact-po-work")
    assert isinstance(work, gr.Row) and [child.elem_id for child in work.children] == ["exact-po-main", "exact-po-sample"]
    assert by_id(page, "exact-page") in inside(by_id(page, "exact-po-sample"))
    # the buttons under the steps stand under the fields, at the foot of the main column, not under the sample
    assert by_id(page, "exact-po-main").children[-1] is by_id(page, "exact-step-nav-po")
    for part in ("export", "articles"):
        assert by_id(page, f"{part}-head") in inside(by_id(page, f"exact-{part}-sample"))
        assert not isinstance(by_id(page, f"exact-{part}-sample").parent, gr.Row)


# --- the steps ---

def test_the_stepper_shows_one_step_at_a_time(tmp_path, madeup_out):
    """Parts 1, 2 and 3 open on their first step; a step of the stepper, or "Vorige stap" and "Volgende stap" under the steps,
    shows that step alone (exact_step_shown), marks it in the stepper for the eye and for a screen reader, and keeps it for the
    part. The sample beside or below the fields shows in steps 1 and 2 and gives its room to the reading of step 3."""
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
    assert 'aria-current="step"' in by_id(page, "exact-stepper-po").value and by_id(page, "exact-stepper-po").value.count("aria-current") == 1
    outputs = stepped.fn(clicked(part="po", step=2), {}, "nl")
    po, export, articles, steps = outputs[0:6], outputs[6:12], outputs[12:18], outputs[18]
    assert [shown_of(update) for update in po[:4]] == [False, True, False, True]
    assert re.search(r'<button[^>]*data-step="2"[^>]*aria-current="step"', po[4]) and po[4].count("aria-current") == 1
    assert re.findall(r'data-step="(\d)"', po[5]) == ["1", "3"]
    assert all(update == {"__type__": "update"} for update in export + articles) and steps == {"po": 2}
    third = stepped.fn(clicked(part="export", step=3), {"po": 2}, "en")
    assert [shown_of(update) for update in third[6:10]] == [False, False, True, False] and third[18] == {"po": 2, "export": 3}
    assert STRINGS["en"]["exactview:step:3"] in third[10] and re.findall(r'data-step="(\d)"', third[11]) == ["2"]
    for wrong in (clicked(part="numbers", step=2), clicked(part="po", step=4), clicked(part="po", step="x"), clicked()):
        nothing = stepped.fn(wrong, {"po": 2}, "nl")
        assert all(update == {"__type__": "update"} for update in nothing[:-1]) and nothing[-1] == {"__type__": "update"}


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


def test_the_stepper_and_its_buttons_as_html():
    nl, en = STRINGS["nl"], STRINGS["en"]
    stepper = exact_stepper_html("export", 1, nl)
    assert re.findall(r'data-step="(\d)"', stepper) == ["1", "2", "3"] and stepper.count('data-part="export"') == 3
    assert [nl[f"exactview:step:{n}"] in stepper for n in (1, 2, 3)] == [True] * 3 and f'aria-label="{nl["exactview:steps"]}"' in stepper
    assert "<ol" in stepper and stepper.count("<button") == 3
    assert re.findall(r'data-step="(\d)"', exact_step_nav_html("po", 1, nl)) == ["2"] and nl["exactview:next"] in exact_step_nav_html("po", 1, nl)
    middle = exact_step_nav_html("po", 2, en)
    assert en["exactview:previous"] in middle and en["exactview:next"] in middle and en["exactview:step:3"] in middle
    assert nl["exactview:next"] not in exact_step_nav_html("po", 3, nl) and nl["exactview:previous"] in exact_step_nav_html("po", 3, nl)


# --- the language switch and the timer ---

def test_the_view_survives_the_language_switch(tmp_path, madeup_out):
    """One listener of this lane on the language switch, outside the queue (exact_overview_relabelled): the overview's rows, the
    ways back, the steppers and the buttons under the steps in the other language, each stepper on the step of its part. No
    listener of the switch, nor of the page's timer, changes which view or step is shown, so that the part open stays open."""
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
    backs, steppers, navs, switch_note = rest[:5], rest[5:8], rest[8:11], rest[11]
    assert switch_note == ""                             # the answer of the switch emptied, as the try-out's own note is
    assert en["exact_layout"] in state and en["exactview:row:po"] in parts
    assert all(back == {"__type__": "update", "value": en["exact_title"]} for back in backs)
    assert re.search(r'data-step="2"[^>]*aria-current="step"', steppers[0]) and en["exactview:step:2"] in steppers[0]
    assert re.search(r'data-step="1"[^>]*aria-current="step"', steppers[1]) and re.search(r'data-step="3"[^>]*aria-current="step"', steppers[2])
    assert re.findall(r'data-step="(\d)"', navs[2]) == ["2"]
    held_open = {by_id(page, elem_id)._id for elem_id in ["exact-overview", *VIEWS.values()]}
    held_open |= {by_id(page, f"exact-{part}-{name}")._id for part in EXACT_STEPPED for name in ("step-1", "step-2", "step-3", "sample")}
    held_open |= {fn_of(page, "exact_view_back").outputs[-1]._id, fn_of(page, "exact_step_shown").outputs[-1]._id}
    [ticker] = [block for block in page.blocks.values() if isinstance(block, gr.Timer)]
    for f in page.fns.values():
        if (language._id, "change") in f.targets or (ticker._id, "tick") in f.targets:
            assert not {block._id for block in f.outputs} & held_open, getattr(f.fn, "__name__", "")


def test_the_new_words_exist_in_both_languages():
    for key in NEW_WORDS:
        for language in ("nl", "en"):
            assert STRINGS[language][key], (language, key)
            assert "\u2014" not in STRINGS[language][key] and "\u2013" not in STRINGS[language][key], key
    assert [STRINGS["nl"][f"exactview:step:{n}"] for n in (1, 2, 3)] == ["Voorbeeld kiezen", "Kolommen aanwijzen", "Testen en opslaan"]
    assert (STRINGS["nl"]["exactview:open:set"], STRINGS["nl"]["exactview:open:change"]) == ("Instellen", "Wijzigen")


# --- the test mode ---

def test_the_test_mode_switch_still_saves_when_toggled(tmp_path, madeup_out):
    """The switch stands in the overview's last row with its warning sentence as today; its toggle saves as today
    (test_mode_saved, bound to the buyer's toggle with the inputs and outputs of today), and the overview's row then says "Aan"."""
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
    tryout = re.search(r'id="exact-part-tryout">.*?</div>', fn_of(page, "exact_overview_shown").fn("nl")[1], re.S).group(0)
    assert f">{nl['exactview:mode:on']}<" in tryout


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
    assert [block for block in shown if not isinstance(block, gr.HTML)] == [saved.inputs[0], line]   # under the switch
    assert [block.elem_classes for block in shown if isinstance(block, gr.HTML)] == [["ia-more-block"]]  # round 2: its help behind "?"
    assert by_id(page, "tryout-note") in inside(by_id(page, "exact-view-tryout"))
    filled = fn_of(page, "tryout_opened").fn("nl")[1]
    note = saved.fn(True, filled, "nl")[-1]
    assert answered.fn(note) == note and note.startswith(nl["tryout_saved"]) and held(path)["test_mode"] is True
    by_hand(path, test_mode=False)                                    # another tab, or the file itself, turned it off meanwhile
    note = saved.fn(False, True, "nl")[-1]
    assert answered.fn(note) == nl["tryout_switch_refilled"]
    path.write_text('{"language": "nl", ', encoding="utf-8")          # a settings file cut short
    note = saved.fn(True, False, "nl")[-1]
    assert answered.fn(note) == note == f"{unreadable('nl')} {nl['settings_file_slip'].format(line=1, char=20)}"
    assert answered.fn(None) == ""


def test_the_overview_follows_a_change_of_the_file(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    shown = fn_of(page, "exact_overview_shown").fn
    assert nl["rail_state:not_set"] in re.search(r'id="exact-part-export">.*?</div>', shown("nl")[1], re.S).group(0)
    by_hand(path, export_columns=EXPORT_COLUMNS)
    assert nl["rail_state:set"] in re.search(r'id="exact-part-export">.*?</div>', shown("nl")[1], re.S).group(0)
    assert shown("nl")[0].count("tone-done") == 1                 # the columns of the export: set


def test_on_a_public_link_and_without_a_file_the_new_handlers_are_not_there_either(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, share=True, **BUYER)
    assert not {getattr(f.fn, "__name__", "") for f in page.fns.values()} & NEW_HANDLERS
    assert not {getattr(f.fn, "__name__", "") for f in build_app(deps(tmp_path / "nofile", madeup_out)).fns.values()} & NEW_HANDLERS
    path, page, made = tab(tmp_path / "file", madeup_out, **BUYER)
    assert NEW_HANDLERS <= {getattr(f.fn, "__name__", "") for f in page.fns.values()}


def test_the_focus_moves_with_the_view(tmp_path, madeup_out):
    """After a part opens, the focus goes to its way back, and after the way back to the button of that part's row; after a step
    is shown, to that step in the stepper; each by a script in the browser bound after the handler."""
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    for name, words in (("exact_view_opened", "exact-back-"), ("exact_view_back", "data-part"), ("exact_step_shown", 'aria-current="step"')):
        scripts = [f.js for f in page.fns.values() if f.trigger_after == fn_of(page, name)._id and f.fn is None]
        assert scripts and words in scripts[0], name


# --- the style rules ---

def test_exact_css_is_written_in_style_variables_under_the_bans():
    css = look.EXACT_CSS
    assert css.strip() and css in look.PAGE_CSS
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", re.sub(r"#[a-z][\w-]*", "", css))
    for banned in ("!important", "overflow: hidden", "clip-path", "prefers-color-scheme", "http", "url(", "rgb(", "rgba(", "@import"):
        assert banned not in css, banned
    for selector in re.findall(r"^([^{}@/\n][^{}\n]*)\{", css, re.M):
        for part in selector.split(","):
            # a rule of the page's language starts on the root: the help line shared by the labels of part 1 in one language
            assert re.match(r'\s*(:root\[lang="en"\] |:root:not\(\[lang="en"\]\) )?(#exact-|#export-|#articles-|\.ia-exact|\.ia-stepper|\.ia-step-nav)',
                            part), part
    for token in ("var(--ia-accent)", "var(--ia-line)", "var(--ia-ring)", "var(--ia-done)", "var(--ia-attention)"):
        assert token in css, token


@pytest.mark.parametrize("look_id", ["standaard", "grootboek", "glas", "glas-donker"])
def test_the_marks_of_the_overview_and_the_stepper_hold_their_contrast_in_every_look(look_id):
    """The state words are drawn in the colour of their tone on the section's surface, the shown step's number in the colour on the
    accent and its word in the ink on the accent's tint, and the buttons of the rows and the ways back in the colour of the focus
    ring on the surface: text, 4.5:1."""
    from aid.review.looks import look_tokens
    from aid.tests.test_settings_tab import contrast
    tokens = look_tokens(look_id)
    for tone in ("done", "attention", "problem"):
        assert contrast(tokens[f"--ia-{tone}"], tokens["--ia-surface"]) >= 4.5, tone
    assert contrast(tokens["--ia-on-accent"], tokens["--ia-accent"]) >= 4.5
    assert contrast(tokens["--ia-ink"], tokens["--ia-accent-tint"]) >= 4.5
    assert contrast(tokens["--ia-ring"], tokens["--ia-surface"]) >= 4.5            # the links and the way back


# --- the form rows of the parts (design 7.2) ---

SHORT = {"table_end": "exactview:short:table_end", "senders": "exactview:short:senders"}
FULL = {"table_end": "exact_help:table_end", "senders": "exact_help:senders"}


def test_the_fields_of_part_1_are_form_rows_with_a_short_help_and_their_full_help_folded(tmp_path, madeup_out):
    """Each field of part 1 and of the number recognition is a form row (ia-row: the label at the left, the field at the right; a
    number in a narrow field). The six labels and the supplier's line share one short help line above them, as the target picture
    of part 1 shows, with today's two helps of the labels folded under it; table_end and senders show a short line of their help
    beside their label and today's whole help right after the field. Each fold holds "Meer uitleg" and the help in both languages,
    of which the page's language shows, so that it needs no listener and stays open through the language switch."""
    gr = import_gradio()
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    view = inside(by_id(page, "exact-view-po")) + inside(by_id(page, "exact-view-numbers"))
    by_label = {block.label: block for block in view if getattr(block, "label", None)}
    for field in (*_EXACT_FIELDS, "table_end", "senders", "numbers"):
        block = by_label[nl[f"exact_field:{field}"]]
        assert "ia-row" in block.elem_classes, field
        assert block.info == (nl[SHORT[field]] if field in SHORT else None), field
    assert "ia-row-narrow" in by_label[nl["exact_field:supplier_line"]].elem_classes
    for field in ("po_words", "po_digits_least", "po_digits_most"):
        assert "ia-row" in by_label[nl[f"exact_field:{field}"]].elem_classes, field
    assert {"ia-row-narrow"} <= set(by_label[nl["exact_field:po_digits_least"]].elem_classes) & set(by_label[nl["exact_field:po_digits_most"]].elem_classes)
    assert by_label[nl["exact_field:po_words"]].info == nl["exact_help:po_words"]      # already short; the mockup keeps it verbatim
    flat = [block for block in view if not isinstance(block, (gr.Column, gr.Row, gr.layouts.Form))]
    shared = by_id(page, "exact-labels-help")
    assert isinstance(shared, gr.HTML) and flat[flat.index(shared) + 1] is by_label[nl["exact_field:po_label"]]     # right above the labels
    folds = {"labels": (shared, ("exact_help:po_label", "exact_help:label"))}
    for field, key in FULL.items():
        block = by_label[nl[f"exact_field:{field}"]]
        fold = flat[flat.index(block) + 1]                               # right after its field
        assert isinstance(fold, gr.HTML) and "ia-more-block" in fold.elem_classes, field
        folds[field] = (fold, (key,))
    for name, (fold, keys) in folds.items():
        assert fold.value.count('<details class="ia-more">') == 1, name
        for code, strings in STRINGS.items():
            assert strings["rules_more"] in fold.value, (name, code)
            for key in keys:
                assert f'<p lang="{code}">{escape(strings[key])}</p>' in fold.value, (name, code, key)
    for code, strings in STRINGS.items():
        assert f'<p class="ia-help" lang="{code}">{escape(strings["exactview:short:label"])}</p>' in shared.value
    every = [block for block in view if isinstance(block, gr.HTML) and "ia-more-block" in (block.elem_classes or [])]
    assert len(every) == len(folds)
    assert not [f for f in page.fns.values() if any(block in every for block in f.outputs)]      # the folds need no listener


def test_the_short_helps_are_short_and_follow_the_language_switch(tmp_path, madeup_out):
    """The short lines exist in both languages, at most twelve words, without a dash; today's handlers of the language switch give
    them in place of today's whole help, which stays in its fold, and give the labels none."""
    for language in ("nl", "en"):
        for key in ("exactview:short:label", *SHORT.values()):
            words = STRINGS[language][key]
            assert words and len(words.split()) <= 12 and "\u2014" not in words and "\u2013" not in words, (language, key)
    assert STRINGS["nl"]["exactview:short:label"] == "De tekst die op de pdf direct voor de waarde staat."
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl, en = STRINGS["nl"], STRINGS["en"]
    relabel = fn_of(page, "exact_relabel")
    outputs = relabel.fn("en", None, "comma", [], *[None] * (len(relabel.inputs) - 4))
    infos = {getattr(block, "label", None): update.get("info") for block, update in zip(relabel.outputs, outputs)
             if isinstance(update, dict) and "info" in update}
    for field, key in SHORT.items():
        assert infos[nl[f"exact_field:{field}"]] == en[key], field
    assert [infos[nl[f"exact_field:{field}"]] for field in _EXACT_FIELDS] == [None] * len(_EXACT_FIELDS)


def test_the_headings_of_the_section_stand_in_one_scale():
    """The two headings of the overview ("Stand van de koppeling" and "Inrichting") in one size, under the title of a part's view;
    the rows' strong top rule is the only rule under "Stand van de koppeling", in every look."""
    css = look.EXACT_CSS
    assert re.search(r"#exact-block #exact-state-head \.prose h3[^{]*\{[^}]*border-bottom: 0;[^}]*padding-bottom: 0;", css)
    heads = re.search(r"#exact-block #exact-state-head \.prose h3, #exact-block \.ia-exact-subhead \{([^}]*)\}", css).group(1)
    title = re.search(r"#exact-block \.ia-exact-title h3 \{([^}]*)\}", css).group(1)
    size = lambda rule: int(re.search(r"font-size: (\d+)px", rule).group(1))
    assert size(heads) < size(title)


def test_each_part_view_has_its_title_as_its_heading(tmp_path, madeup_out):
    path, page, made = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    titles = [block for block in page.blocks.values() if "ia-exact-title" in (getattr(block, "elem_classes", None) or [])]
    assert sorted(block.value for block in titles) == sorted(f"### {nl[key]}" for key in ("exact_part_po", "exact_numbers_title",
                                                                                          "exact_part_export", "exact_part_articles",
                                                                                          "tryout_title"))
    for part in EXACT_PARTS:
        assert len([block for block in titles if block in inside(by_id(page, VIEWS[part]))]) == 1, part
