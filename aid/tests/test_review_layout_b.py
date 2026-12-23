"""Tests of Beoordelen in layout B (round 2 of the page redesign, plan of 4 December 2026, Task 2): three columns in one row, the case
list (a radio list that feeds today's dropdown "Zaak", which stays as a hidden carrier), the documents stacked in the middle with the
comparison folded under them, and the decision panel on the right with "Zaak afsluiten" at its foot; the short decision words, the line
of what is left, the case title, the view without a case, and the language switch. Every handler of today keeps its wiring: what is
new is new handlers, chained after today's or bound beside them."""
import json
import re
from datetime import timedelta

import gradio
import pytest

from aid.review import look
from aid.review.app import FlagRow, build_app, close_case, decide
from aid.review.i18n import STRINGS
from aid.review.page import _decision_choices
from aid.tests.conftest import deps
from aid.tests.test_review import LATER, NOW, by_elem_id, decision_rows, laid_out, name_of, run, sending_page, shown_state
from aid.tests.test_round2_frame import _rule

SHORT = {"nl": ("Overnemen", "Houden", "Vragen", "Onopgelost"), "en": ("Take over", "Keep", "Ask", "Unresolved")}
DECISIONS = ("confirm", "keep", "ask", "unresolved")


def handler_of(page, name: str):
    """The page's handler of that name: the one bound to a trigger of its own where it is also chained after others (.then)."""
    found = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
    return ([f for f in found if f.trigger_after is None] or found)[0]


def called(page, name: str, *args) -> dict:
    """What the page's handler of that name gives for the inputs, by the name of each output (name_of)."""
    f = handler_of(page, name)
    given = f.fn(*args)
    return dict(zip([name_of(block) for block in f.outputs], given if len(f.outputs) > 1 else (given,), strict=True))


def bound(page, name: str) -> tuple:
    """The triggers of the page's handler of that name, sorted, with the names of its inputs and of its outputs."""
    f = handler_of(page, name)
    return (sorted((name_of(page.blocks[block]) if block != page._id else "page", event) for block, event in f.targets),
            [name_of(block) for block in f.inputs], [name_of(block) for block in f.outputs])


def review_tab(page):
    [tab] = [block for block in page.blocks.values() if isinstance(block, gradio.Tab) and block.id == "beoordelen"]
    return tab


def ids(block) -> list[str]:
    """The elem_ids of the blocks inside `block`, top to bottom."""
    return [found.elem_id for found in laid_out(block) if getattr(found, "elem_id", None)]


def case_choice(page):
    [dropdown] = [block for block in page.blocks.values() if isinstance(block, gradio.Dropdown) and block.label == STRINGS["nl"]["case"]]
    return dropdown


def followers(page, name: str) -> dict[str, list[str]]:
    """For each handler of that name, the names of the handlers chained after it (.then), by the key of the handler in the page."""
    named = {key: getattr(f.fn, "__name__", "") for key, f in page.fns.items()}
    return {key: [named[after] for after, f in page.fns.items() if f.trigger_after == key] for key, n in named.items() if n == name}


def test_the_work_row_has_cases_docs_and_panel_in_that_order(tmp_path, madeup_out):
    """Design section 6: under the strip one row (#review-work) of three columns, the case list (#review-cases, about 220 px), the
    documents (#review-docs) and the decision panel (#review-panel, 388 px); the view without a case (#review-none) stands where the
    documents and the panel stand while no case is chosen. The case list holds its heading "Zaken" with "Lijst vernieuwen", the list
    itself and today's dropdown "Zaak", hidden as a carrier; the documents hold the case's evidence (#review-evidence); the panel holds
    the case title, the case's decisions (#review-case) and, at its foot, "Zaak afsluiten" with its answer (#review-close). The page
    library's own minimum width of a column and its growth are set per column, so that the style rules set the widths."""
    _, _, page, _ = sending_page(tmp_path, madeup_out)
    parts = by_elem_id(page)
    work = parts["review-work"]
    assert isinstance(work, gradio.Row) and work in laid_out(review_tab(page))
    columns = [child.elem_id for child in work.children]
    assert columns == ["review-cases", "review-none", "review-docs", "review-panel"]
    assert all(isinstance(parts[name], gradio.Column) and parts[name].min_width == 0 for name in columns)
    assert (parts["review-cases"].scale, parts["review-none"].scale, parts["review-docs"].scale, parts["review-panel"].scale) == (0, 1, 1, 0)
    cases = laid_out(parts["review-cases"])
    refresh = [block for block in cases if isinstance(block, gradio.Button) and block.value == STRINGS["nl"]["refresh"]]
    assert parts["review-cases-title"] in cases and refresh and parts["review-case-list"] in cases and case_choice(page) in cases
    assert cases.index(parts["review-cases-title"]) < cases.index(refresh[0]) < cases.index(parts["review-case-list"])
    assert "ia-hidden-carrier" in case_choice(page).elem_classes
    assert parts["review-evidence"] in laid_out(parts["review-docs"])
    panel = parts["review-panel"]
    assert [child.elem_id for child in panel.children] == ["review-gone", "review-case-title", "review-case", "review-close"]
    assert "review-left" in ids(parts["review-close"])
    css = look.REVIEW_CSS
    assert _rule(css, "#review-work")["flex"] == "1 1 0" and _rule(css, "#review-work")["flex-wrap"] == "nowrap"
    assert _rule(css, "#review-cases")["flex"] == "0 0 220px"
    assert _rule(css, "#review-panel")["flex"] == "0 0 388px"
    assert _rule(css, "#review-docs")["flex"] == _rule(css, "#review-none")["flex"] == "1 1 0"
    assert _rule(css, "#review-cases .ia-hidden-carrier")["display"] == "none"


def test_the_documents_stand_before_the_decisions_in_the_page(tmp_path, madeup_out):
    """P25 point 1: the documents first. In the page's order (the reading order of a narrow window) the purchase order stands above the
    supplier's document, both before the decisions and the close; the two frames are stacked in a column (#review-documents), each as
    high as the column gives it (the gallery's height 100 percent), and the lists of the comparison stand in the fold under them."""
    _, _, page, _ = sending_page(tmp_path, madeup_out)
    parts = by_elem_id(page)
    tab = laid_out(review_tab(page))
    po, doc = (block for block in tab if isinstance(block, gradio.Gallery))
    assert (po.label, doc.label) == (STRINGS["nl"]["po_document"], STRINGS["nl"]["document"])
    assert tab.index(parts["review-cases"]) < tab.index(po) < tab.index(doc) < tab.index(parts["review-case"]) < tab.index(parts["review-close"])
    assert isinstance(parts["review-documents"], gradio.Column) and parts["review-documents"].children == [po, doc]
    assert po.height == doc.height == "100%"
    docs = laid_out(parts["review-docs"])
    assert docs.index(doc) < docs.index(parts["review-comparison"]) and parts["review-record"] in laid_out(parts["review-comparison"])
    css = look.REVIEW_CSS
    assert _rule(css, "#review-documents .doc-view")["flex"] == "1 1 0"


def test_the_case_list_feeds_the_hidden_case_choice(tmp_path, madeup_out):
    """The case list (#review-case-list, a radio list) is fed with the choices of today's dropdown "Zaak", in the same order with the
    same values, each named on two short lines. A pick in the list (its input, which the page's own updates do not fire) sets the
    dropdown by the new handler case_list_picked, so that show, case_framed and every other listener of "Zaak" keep their wiring."""
    _, d, page, _ = sending_page(tmp_path, madeup_out)
    parts = by_elem_id(page)
    assert isinstance(parts["review-case-list"], gradio.Radio) and "ia-scroll" in parts["review-case-list"].elem_classes
    assert bound(page, "case_list_picked") == ([("review-case-list", "input")], ["review-case-list"], ["Zaak"])
    assert handler_of(page, "case_list_picked").queue is False
    one, _ = run(d, madeup_out, "MU07", "250107")
    failed, _ = run(d, madeup_out, "MU05", "250105", now=LATER)
    assert called(page, "case_list_picked", one.case_id) == {"Zaak": one.case_id}
    followed = called(page, "case_list_followed", one.case_id, "nl")["review-case-list"]
    dropdown = called(page, "queue_ticked", "nl", one.case_id, None)["Zaak"]["choices"]
    assert [value for _, value in followed["choices"]] == [value for _, value in dropdown] == [one.case_id, failed.case_id]
    assert followed["value"] == one.case_id
    nl, en = STRINGS["nl"], STRINGS["en"]
    labels = [label for label, _ in followed["choices"]]
    assert labels[0] == "Inkooporder 250107\nS07 · 1 punt · 12-11 09:00"
    assert labels[1] == f"Inkooporder 250105\nS05 · {nl['case_failed_look']}"
    english = [label for label, _ in called(page, "case_list_followed", None, "en")["review-case-list"]["choices"]]
    assert english == ["Purchase order 250107\nS07 · 1 item · 12-11 09:00", f"Purchase order 250105\nS05 · {en['case_failed_look']}"]
    assert called(page, "case_list_followed", None, "nl")["review-case-list"]["value"] is None


def test_the_case_list_follows_refresh_timer_oldest_and_close(tmp_path, madeup_out):
    """Review Focus 1: the case list and the hidden dropdown never disagree. case_list_followed gives the list the dropdown's choices and
    its value, on the change of "Zaak" and chained after every listener whose output is "Zaak": the page's load, "Lijst vernieuwen",
    the language switch, the timer (with the tab's select), "Oudste zaak openen" and "Volgende zaak openen", "Zaak afsluiten", "Als
    afgehandeld noteren", "Als bevestiging bij deze inkooporder openen" (package P31, Task 7), "Openen op het tabblad Beoordelen" on
    "Overzicht" and the reads after those presses. It takes the case as the browser sent it, as the timer does, so that a
    case a close has just taken out of the list is no refusal; and it skips the queue."""
    _, _, page, _ = sending_page(tmp_path, madeup_out)
    follow = handler_of(page, "case_list_followed")
    assert bound(page, "case_list_followed") == ([("Zaak", "change")], ["Zaak", "Taal"], ["review-case-list"])
    assert follow.queue is False and follow.preprocess is False and follow.show_progress == "hidden"
    dropdown = case_choice(page)
    feeding = {getattr(f.fn, "__name__", "") for f in page.fns.values() if dropdown in f.outputs} - {"case_list_picked", "all_cases_opened"}
    assert feeding == {"opened", "refreshed", "relabel", "queue_ticked", "close", "oldest_opened", "handled_marked", "queue_after_close",
                       "case_rechecked",
                       "auto_opened",               # the facts round: the next case opened by itself after a close (review_shortcuts)
                       "item_placed",                     # "Als bevestiging bij deze inkooporder openen" (package P31, Task 7)
                       "overview_find_open_review"}       # "Openen op het tabblad Beoordelen" of a case found again on "Overzicht"
    for name in feeding:
        for key, after in followers(page, name).items():
            if dropdown in page.fns[key].outputs:
                assert "case_list_followed" in after, name
    chained = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == "case_list_followed" and f.trigger_after is not None]
    assert all(f.queue is False and f.preprocess is False and [name_of(block) for block in f.inputs] == ["Zaak", "Taal"] for f in chained)


def test_a_case_that_left_the_list_stays_chosen_in_the_list(tmp_path, madeup_out):
    """A case on screen that left the list (closed in another browser tab) stays chosen in the case list until another case is
    chosen, in the same place as in today's dropdown (kept), named on two short lines as any case of the list, its status saying
    why it left ("S07 · 1 punt · 12-11 09:00, afgesloten"); the dropdown's line of a case that left the list says why, as today."""
    _, d, page, _ = sending_page(tmp_path, madeup_out)
    one, _ = run(d, madeup_out, "MU07", "250107")
    decide(one, "RI1", "keep")
    assert close_case(one, d).status == "closed"
    followed = called(page, "case_list_followed", one.case_id, "nl")["review-case-list"]
    ticked = called(page, "queue_ticked", "nl", one.case_id, None)
    assert followed["value"] == one.case_id and [value for _, value in followed["choices"]] == [one.case_id]
    assert [value for _, value in followed["choices"]] == [value for _, value in ticked["Zaak"]["choices"]]
    assert followed["choices"] == [(f"Inkooporder 250107\nS07 · 1 punt · 12-11 09:00, {STRINGS['nl']['status:closed']}", one.case_id)]
    assert ticked["review-gone"]["visible"] is True


def test_the_case_list_tells_the_page_the_group_of_each_case(tmp_path, madeup_out):
    """After the second reader: the page's script drew the headings of the case list from the words of each label's second line in
    the language of the switch, so that during a switch, while the labels were still in the old language, failed cases counted as
    cases for review; and a case that left the list kept the one-line name of the dropdown and counted as a case for review, under a
    second heading "Ter beoordeling". The list now tells its groups itself, in its classes, which come in the same answer as its
    labels: ia-groups- with one letter per case in the list's order (r a case for review, f a failed case, l a document left to the
    buyer, g a case on screen that left the list) and ia-lang- with the language of its labels. A case that left the list reads on
    two lines as any case, its state on the second ("S05 · mislukt, door u afgehandeld"), under a heading of its own without a
    count ("Niet meer op de lijst"); the case title says the state too, read again after the timer and "Lijst vernieuwen" as the
    list is. The list's frame fades out at its foot (ia-fade)."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    _, d, page, _ = sending_page(tmp_path, madeup_out)
    parts = by_elem_id(page)
    assert {"ia-scroll", "ia-fade"} <= set(parts["review-case-list"].elem_classes)
    one, _ = run(d, madeup_out, "MU07", "250107")
    failed, _ = run(d, madeup_out, "MU05", "250105", now=LATER)
    followed = called(page, "case_list_followed", one.case_id, "en")["review-case-list"]
    assert followed["elem_classes"] == ["ia-scroll", "ia-fade", "ia-groups-rf", "ia-lang-en"]
    called(page, "handled_marked", failed.case_id, "nl")                                     # another browser tab
    kept = called(page, "case_list_followed", failed.case_id, "nl")["review-case-list"]
    assert kept["value"] == failed.case_id
    assert kept["choices"] == [("Inkooporder 250107\nS07 · 1 punt · 12-11 09:00", one.case_id),
                               (f"Inkooporder 250105\nS05 · {nl['case_failed_handled']}", failed.case_id)]
    assert kept["elem_classes"] == ["ia-scroll", "ia-fade", "ia-groups-rg", "ia-lang-nl"]
    assert called(page, "case_list_followed", None, "nl")["review-case-list"]["elem_classes"][2] == "ia-groups-r"
    assert (nl["review_list_gone"], en["review_list_gone"]) == ("Niet meer op de lijst", "No longer on the list")
    title = called(page, "case_titled", failed.case_id, None, "en")["review-case-title"]
    assert title.startswith("## Purchase order 250105 · S05\n\n") and en["case_failed_handled"] in title
    [ticked] = followers(page, "queue_ticked").values()            # the timer and "Lijst vernieuwen" bring the title up to date
    assert "case_titled" in ticked and "case_list_followed" in ticked
    block = look.PAGE_JS[look.PAGE_JS.index("// layout B of Beoordelen"):]
    assert "ia-groups-" in block and "ia-lang-" in block and json.dumps(nl["review_list_gone"], ensure_ascii=False) in block


def test_the_panel_stacks_its_parts_and_scrolls_up_and_down(tmp_path, madeup_out):
    """The decision body fills the remaining space and scrolls between the title and close controls."""
    _, _, page, _ = sending_page(tmp_path, madeup_out)
    parts = by_elem_id(page)
    assert (parts["review-case"].scale, parts["review-case"].min_width) == (1, 0)
    assert (parts["review-close"].scale, parts["review-close"].min_width) == (0, 0)
    css = look.REVIEW_CSS
    assert _rule(css, "#review-panel")["flex-wrap"] == "nowrap"
    assert _rule(css, "#review-panel #review-close")["margin-top"] == "auto"
    assert _rule(css, "#review-panel #review-gone")["padding"] == "12px 16px 0"
    assert _rule(look.BUYER_WORKSPACE_CSS, "#review-panel #review-case")["overflow-y"] == "auto"


def test_the_case_list_is_one_stop_for_the_keyboard():
    """After the second reader: the page library gives each radio of the case list a name of its own, so that each case was a stop of
    the Tab key and the arrow keys did nothing. The page's script makes the list one stop, as a radio group of the browser is: only
    the chosen case (or the first) takes the Tab key (tabIndex 0, the others -1), and the arrow keys move to the case above or under
    it and choose it. A long name (a document's file, a supplier's name without spaces) wraps inside the list's width, so that the
    list does not scroll sideways."""
    block = look.PAGE_JS[look.PAGE_JS.index("// layout B of Beoordelen"):]
    assert "keydown" in block and "ArrowDown" in block and "ArrowUp" in block and "tabIndex" in block
    assert _rule(look.REVIEW_CSS, "#review-case-list .wrap > label")["overflow-wrap"] == "break-word"


def test_the_all_cases_table_scrolls_inside_its_frame():
    """Found in the repair after the second reader: the table of all cases never scrolled inside itself. The page library holds the
    fold's content as a plain block and keeps each block from scrolling by a style of its own, so the table's frame had no height
    and ran on under the fold, which scrolled with the table's head, and the fade of ia-fade on that frame hid the table. The frame
    of the table now fills the fold (its column 100 percent of the fold's content, the frame and the table's own box as flex
    columns), and the inner box of the table, which carries ia-scroll and ia-fade as well, scrolls under its fixed head and fades out
    at its foot; the outer frame neither fades nor holds a padding. Under 1100 px, where the fold is as high as what it holds, the
    frame has a height of its own, and the fold's content and the frame's column are as high as the frame."""
    css = look.REVIEW_CSS
    assert _rule(css, "#review-none #review-all > div:has(#review-all-table) > .column")["height"] == "100%"
    frame = _rule(css, "#review-none #review-all-table")
    assert (frame["display"], frame["flex-direction"], frame["padding"], frame["mask-image"]) == ("flex", "column", "0", "none")
    assert _rule(css, "#review-all-table > .html-container")["flex"] == "1 1 0"
    assert _rule(css, "#review-all-table .html-container > div")["flex"] == "1 1 0"
    assert _rule(css, "#review-none #review-all-table", "(max-width: 1099.98px)")["height"] == "60vh"
    assert _rule(css, "#review-none #review-all > div:has(#review-all-table) > .column", "(max-width: 1099.98px)")["height"] == "auto"
    assert _rule(css, "#review-none #review-all > div:has(#review-all-table)", "(max-width: 1099.98px)")["flex"] == "none"


def test_the_comparison_tables_scroll_sideways_in_the_fold():
    """After the second reader: in the middle column the eight columns of a list of the comparison were squeezed into about 670 px,
    their heads cut ("P", "Re", "Inkoop"). Each table keeps the width it had under the documents before layout B, so that no head is
    cut, and the fold scrolls sideways (the page library's block of the table scrolls by itself)."""
    assert _rule(look.REVIEW_CSS, "#review-comparison .table-container")["min-width"] == "1240px"


def test_a_decided_point_names_its_decision():
    """The design and the picture beoordelen-b show the decision taken as a point's state word ("Overnemen"), not a general word: the
    block holds a word of its own in the state of a decided point (ia-point-word, "Besloten" until the page's script writes the short
    word of the chosen choice in it, at the load, whenever the page renders anew and at a choice)."""
    from aid.review.page import _point_html
    row = FlagRow(item_id="RI1", field="price", line="1", po_value="1", doc_value="2", po_source="", doc_source="", thumbnail=None,
                  reason="price above threshold")
    html = _point_html(row, "nl", 1)
    assert f'<span class="ia-point-word">{STRINGS["nl"]["point_decided"]}</span>' in html
    block = look.PAGE_JS[look.PAGE_JS.index("// layout B of Beoordelen"):]
    assert ".ia-point-word" in block


def test_the_short_words_keep_the_stored_values(tmp_path, madeup_out):
    """The choice of a point shows short words, "Overnemen", "Houden", "Vragen", "Onopgelost" ("Take over", "Keep", "Ask",
    "Unresolved"); the values the page stores stay confirm, keep, ask and unresolved, as label and value pairs."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    page = build_app(d)
    [row] = shown_state(page, c)["lists"]["flags"]
    for language in ("nl", "en"):
        strings = STRINGS[language]
        assert tuple(strings[f"short:{decision}"] for decision in DECISIONS) == SHORT[language]
        assert _decision_choices(row, c.kind, strings) == list(zip(SHORT[language], DECISIONS))
        shown = decision_rows(page, shown_state(page, c, language), language)["RI1"]
        assert shown.radio.choices == list(zip(SHORT[language], DECISIONS))


def test_each_short_word_carries_its_full_sentence():
    """Each short word has today's full sentence as its title ("Waarde van de leverancier overnemen", ...), in the page's language:
    the page's script (its block of layout B at the end of PAGE_JS) sets the title of each choice of a point in the decision panel
    from the full sentences of both languages, which i18n.py gives it, at the load, whenever the page renders anew and at the
    language switch. The stored values stay the keys."""
    block = look.PAGE_JS[look.PAGE_JS.index("// layout B of Beoordelen"):]
    titles = {language: {decision: STRINGS[language][decision] for decision in (*DECISIONS, "sent", "resend")} for language in ("nl", "en")}
    assert json.dumps(titles, ensure_ascii=False) in block
    assert "#review-panel .decision-row" in block and "setAttribute('title'" in block and "MutationObserver" in block
    assert STRINGS["nl"]["confirm"] == "Waarde van de leverancier overnemen" and STRINGS["en"]["unresolved"] == "Leave unresolved"
    assert look.PAGE_JS.rstrip().endswith("}")


def test_the_left_line_counts_after_each_choice(tmp_path, madeup_out):
    """The line under "Zaak afsluiten" (#review-left) says what is left to decide on the case: "Nog 3 punten te besluiten.", "Nog 1 punt
    te besluiten.", and once all is decided "Alles is besloten: u kunt de zaak afsluiten."; nothing without a case, on a document left
    to the buyer, and on a case that is not in review. It is filled by the new handler left_counted, chained after show and after the
    save of each point's choice, so that no output is added to today's save."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    _, d, page, _ = sending_page(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU06", "250106")
    state = shown_state(page, c)
    assert called(page, "left_counted", c.case_id, state, "nl") == {"review-left": nl["row_left_many"].format(n=3)}
    decide(c, "RI1", "keep")
    decide(c, "RI2", "confirm")
    assert called(page, "left_counted", c.case_id, state, "en") == {"review-left": en["row_left_one"]}
    decide(c, "RI3", "unresolved")
    assert called(page, "left_counted", c.case_id, state, "nl") == {"review-left": nl["row_all_decided"]}
    assert called(page, "left_counted", None, None, "nl") == {"review-left": ""}
    [shown] = followers(page, "show").values()
    assert "left_counted" in shown
    rows = decision_rows(page, shown_state(page, c))
    rendered = [f for f in page.default_config.fns.values() if getattr(f.fn, "__name__", "") == "left_counted" and f.rendered_in is not None]
    saves = {key for key, f in page.default_config.fns.items() for row in rows.values() if f is row.radio_save}
    assert {f.trigger_after for f in rendered} >= saves and len(saves) == 3
    assert all([name_of(block) for block in f.outputs] == ["review-left"] for f in rendered)


def test_the_comparison_fold_counts_the_three_lists(tmp_path, madeup_out):
    """Under the documents the three lists stand in one closed fold (#review-comparison), whose label counts them: "Vergelijking ·
    Afwijkingen 0 · Niet te vergelijken 3 · Overeenkomsten 13", in the page's language, by the new handler comparison_counted, chained
    after show; a case that was not compared and no case show no fold."""
    _, d, page, _ = sending_page(tmp_path, madeup_out)
    parts = by_elem_id(page)
    fold = parts["review-comparison"]
    assert isinstance(fold, gradio.Accordion) and fold.open is False
    c, _ = run(d, madeup_out, "MU06", "250106")
    state = shown_state(page, c)
    assert called(page, "comparison_counted", state, "nl")["review-comparison"] == {
        "__type__": "update", "label": "Vergelijking · Afwijkingen 0 · Niet te vergelijken 3 · Overeenkomsten 13", "visible": True}
    assert called(page, "comparison_counted", state, "en")["review-comparison"]["label"] == (
        "Comparison · Differences 0 · Could not compare 3 · Matches 13")
    assert called(page, "comparison_counted", None, "nl")["review-comparison"]["visible"] is False
    assert called(page, "comparison_counted", dict(state, compared=False), "nl")["review-comparison"]["visible"] is False
    [shown] = followers(page, "show").values()
    assert "comparison_counted" in shown


def test_no_case_shows_the_all_cases_table_and_oldest(tmp_path, madeup_out):
    """With no case chosen the middle and the right join (#review-none): one line "Kies een zaak in de lijst, of open de oudste." with
    "Oudste zaak openen", and under it the table of "Alle zaken van de laatste 7 dagen", open, its head fixed and its rows scrolling
    (ia-scroll). The documents and the panel stand only with a case (the style rules read it from the case's part in the page); the
    panel stands without one while it holds the answer of a close. At the foot of the case list "Alle zaken van de laatste 7 dagen
    (22)" leads back to that view (all_cases_opened), and the strip's last line stands there in small type (cases_foot_shown)."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    _, d, page, _ = sending_page(tmp_path, madeup_out)
    parts = by_elem_id(page)
    none = ids(parts["review-none"])
    assert none.index("review-pick-row") < none.index("review-all") and "review-oldest" in none and "review-all-table" in none
    assert parts["review-all"].open is True and {"ia-scroll", "ia-fade"} <= set(parts["review-all-table"].elem_classes)
    assert (nl["review_pick"], en["review_pick"]) == ("Kies een zaak in de lijst, of open de oudste.", "Choose a case in the list, or open the oldest.")
    assert (nl["todo:review"], en["todo:review"]) == ("Kies de zaak in de lijst.", "Choose the case in the list.")
    css = look.REVIEW_CSS
    assert _rule(css, "#review-work:has(#review-case) #review-none")["display"] == "none"
    assert _rule(css, "#review-docs:not(:has(#review-evidence))")["display"] == "none"
    assert _rule(css, "#review-panel:not(:has(#review-case)):not(:has(#review-answer-text .prose p))")["display"] == "none"
    assert _rule(css, "#review-work:has(#review-next:not(.hidden)) #review-pick-row")["display"] == "none"
    assert bound(page, "all_cases_opened") == ([("review-all-open", "click")], [], ["Zaak"])
    assert called(page, "all_cases_opened") == {"Zaak": {"__type__": "update", "value": None}}
    run(d, madeup_out, "MU07", "250107")
    strip = called(page, "strip_ticked", "nl")
    foot = called(page, "cases_foot_shown", "nl", strip["review-strip"])
    assert foot["review-all-open"] == {"__type__": "update", "value": nl["review_all"].format(n=1)}
    assert foot["review-cases-meta"].startswith('<p class="meta">') and nl["strip_updated"].format(time="09:00") in foot["review-cases-meta"]
    assert called(page, "cases_foot_shown", "en", "")["review-cases-meta"] == ""
    [ticked] = followers(page, "strip_ticked").values()
    assert "cases_foot_shown" in ticked
    assert _rule(css, "#review-strip-row #review-strip-meta")["display"] == "none"


def test_a_long_case_keeps_the_close_in_view(tmp_path, madeup_out):
    """Review Focus 3: a case of eight points. The decision panel is a frame that scrolls inside itself (ia-scroll) and holds the
    points; "Zaak afsluiten" and the line of what is left stand outside the points, at the panel's foot, sticky, so that they stay
    in view while the points scroll; the page does not scroll."""
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    page = build_app(d)
    parts = by_elem_id(page)
    state = shown_state(page, c)
    [row] = state["lists"]["flags"]
    state["lists"]["flags"] = [row.model_copy(update={"item_id": f"RI{n}", "line": str(n)}) for n in range(1, 9)]
    rows = decision_rows(page, state)
    assert len(rows) == 8
    assert "ia-scroll" in parts["review-panel"].elem_classes
    assert parts["review-panel"].children[-1] is parts["review-close"]
    assert all(found.row not in laid_out(parts["review-close"]) for found in rows.values())
    close = _rule(look.REVIEW_CSS, "#review-close")
    assert (close["position"], close["bottom"]) == ("sticky", "0") and close["background"].startswith("var(--ia-")
    panel = _rule(look.REVIEW_CSS, "#review-panel")
    assert panel["min-height"] == "0" and panel["align-self"] == "stretch"


def test_a_point_shows_its_number_heading_state_values_and_source(tmp_path, madeup_out):
    """Each point's block in the panel (the picture beoordelen-b): its number, its heading and its state word ("Te besluiten", or
    "Besloten" once a choice stands, which the style rules read from the checked choice), the values in one line, the reason, and a
    fold "Bron" that holds today's two source lines. Every text of a document is escaped."""
    nl = STRINGS["nl"]
    d = deps(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU07", "250107")
    page = build_app(d)
    shown = decision_rows(page, shown_state(page, c))["RI1"]
    what = shown.what.value
    assert isinstance(shown.what, gradio.HTML) and shown.what.elem_classes == ["decision-what"]
    text = lambda html: re.sub(r"<[^>]+>", "", html)
    head, values, reason = re.findall(r'<p class="ia-point-(?:head|values|reason)">(.*?)</p>', what)
    assert '<span class="ia-point-no">1</span>' in head and text(head).startswith("1 Prijs, regel 1")
    assert '<span class="ia-point-state ia-point-open">' in head and '<span class="ia-point-state ia-point-decided">' in head
    assert text(head).endswith(f"{nl['point_open']}{nl['point_decided']}")
    assert text(values) == "Inkooporder 12,50 → Leverancier 14,00" and text(reason) == "Prijsverschil boven de drempel"
    source = re.search(r'<details class="ia-point-source"><summary>(.*?)</summary>(.*?)</details>', what)
    assert source.group(1) == nl["review_source"] and text(source.group(2)).startswith(nl["source_po"]) and nl["source_doc"] in source.group(2)
    css = look.REVIEW_CSS
    assert _rule(css, "#review-panel .decision-row:has(input:checked) .ia-point-open")["display"] == "none"
    assert _rule(css, "#review-panel .decision-row:not(:has(input:checked)) .ia-point-decided")["display"] == "none"
    tricky = FlagRow(item_id="RI1", field="price", line="1", po_value="1", doc_value="2", po_source="p1 r8: <b>&x", doc_source="",
                     thumbnail=None, reason="price above threshold")
    from aid.review.page import _point_html
    assert "<b>" not in _point_html(tricky, "nl", 1) and "&lt;b&gt;&amp;x" in _point_html(tricky, "nl", 1)


def test_the_case_title_names_the_order_and_its_points(tmp_path, madeup_out):
    """The panel's title (#review-case-title): "Inkooporder 250106 · S06" and under it "3 punten · binnengekomen 12-11-2026 09:00", by
    the new handler case_titled, chained after show; nothing without a case."""
    _, d, page, _ = sending_page(tmp_path, madeup_out)
    c, _ = run(d, madeup_out, "MU06", "250106")
    state = shown_state(page, c)
    assert called(page, "case_titled", c.case_id, state, "nl") == {
        "review-case-title": "## Inkooporder 250106 · S06\n\n3 punten · binnengekomen 12-11-2026 09:00"}
    assert called(page, "case_titled", c.case_id, state, "en") == {
        "review-case-title": "## Purchase order 250106 · S06\n\n3 items · came in 12-11-2026 09:00"}
    assert called(page, "case_titled", None, None, "nl") == {"review-case-title": ""}
    [shown] = followers(page, "show").values()
    assert "case_titled" in shown


def test_the_language_switch_relabels_layout_b(tmp_path, madeup_out):
    """The words of layout B follow the language switch by one new listener (review_b_relabelled, without the queue, taking the case
    as the browser sent it), which answers in one request, as the switch has many listeners already: the heading of the case list,
    the case title, the comparison's label and the line of what is left; the case list follows the relabel of "Zaak"; the points'
    short words follow the rendering of the rows, which reads the language."""
    _, d, page, _ = sending_page(tmp_path, madeup_out)
    assert bound(page, "review_b_relabelled") == ([("Taal", "change")], ["Taal", "Zaak", "State"],
                                                  ["review-cases-title", "review-case-title", "review-comparison", "review-left",
                                                   "review-recheck-pick", "review-all-recheck", "review-recheck-note", "review-case-recheck"])
    relabelled = handler_of(page, "review_b_relabelled")
    assert relabelled.queue is False and relabelled.preprocess is False and relabelled.show_progress == "hidden"
    assert called(page, "review_b_relabelled", "nl", None, None) == {
        "review-cases-title": "## Zaken", "review-case-title": "",
        "review-comparison": {"__type__": "update", "label": "Vergelijking · Afwijkingen 0 · Niet te vergelijken 0 · Overeenkomsten 0", "visible": False},
        "review-left": "",
        "review-recheck-pick": {"__type__": "update", "choices": [], "label": STRINGS["nl"]["review_recheck_pick"]},
        "review-all-recheck": {"__type__": "update", "value": STRINGS["nl"]["review_recheck"]},
        "review-recheck-note": "",
        "review-case-recheck": {"__type__": "update", "value": STRINGS["nl"]["review_recheck"], "visible": False}}
    c, _ = run(d, madeup_out, "MU06", "250106", now=NOW + timedelta(minutes=2))
    state = shown_state(page, c)
    english = called(page, "review_b_relabelled", "en", c.case_id, state)
    assert english["review-cases-title"] == "## Cases" and english["review-case-title"].startswith("## Purchase order 250106 · S06")
    assert english["review-comparison"]["label"].startswith("Comparison · ") and english["review-left"] == STRINGS["en"]["row_left_many"].format(n=3)
    [relabel] = followers(page, "relabel").values()
    assert "case_list_followed" in relabel
    rows = decision_rows(page, shown_state(page, c, "en"), "en")
    assert rows["RI1"].radio.choices == list(zip(SHORT["en"], DECISIONS))


@pytest.mark.parametrize("name", ["REVIEW_CSS"])
def test_review_css_keeps_the_bans(name):
    """The bans of PAGE_CSS hold for layout B's rules: no hex colour, no !important, no overflow: hidden, no clip-path, no
    prefers-color-scheme and nothing fetched; every colour, ground and shadow a style variable, and every corner (border-radius) a
    style variable or none; a rule inside @media names no root."""
    css = getattr(look, name)
    assert css.strip() and css in look.PAGE_CSS
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", re.sub(r"#[a-z][\w-]*", "", css))
    for banned in ("!important", "overflow: hidden", "clip-path", "prefers-color-scheme", "http", "url(", "rgb(", "rgba(", "@import", "hsl("):
        assert banned not in css, banned
    from aid.tests.test_round2_frame import _blocks
    for media, rules in _blocks(css).items():
        for head, body in rules:
            for key, value in body.items():
                if key == "border-radius":
                    assert value.startswith("var(--ia-") or value == "0", (head, key, value)
                if key in ("color", "background", "background-color", "border-color", "outline-color"):
                    assert value.startswith("var(--ia-") or value in ("none", "transparent", "inherit"), (head, key, value)
            if media:
                assert not head.startswith((".gradio-container", ":root", "html", "body")), head


def test_a_delivery_week_shows_its_days_and_the_check_in_the_point_and_the_table_row():
    """A delivery date that is a week shows its days where the page shows a value: in the point's block of the decision panel
    (_point_html) and in the row of a table of the tab Beoordelen (page_rows); and where the order's date stands beside it, one
    sentence says whether it falls in the week, as a paragraph of the block (ia-point-check, after the basis, pack and scan
    sentences) and as the last note of the row's notes column. A row whose values are no delivery dates has none."""
    from aid.review.page import _point_html, page_rows
    row = FlagRow(item_id="RI1", field="delivery_date", line="1", po_value="2027-01-18", doc_value="2027-W04", po_source="", doc_source="",
                  thumbnail=None, reason="")
    html = _point_html(row, "nl", 1)
    assert "<strong>18-01-2027</strong>" in html and "<strong>week 4 (2027): 25-01-2027 t/m 29-01-2027</strong>" in html
    assert '<p class="ia-point-check">18-01-2027 valt niet in week 4 (2027): 7 dagen ervoor.</p>' in html
    assert ('<p class="ia-point-check">18-01-2027 does not fall in week 4 (2027): 7 days before.</p>' in _point_html(row, "en", 1)
            and "week 4 (2027): 25-01-2027 to 29-01-2027" in _point_html(row, "en", 1))
    inside = row.model_copy(update={"po_value": "2027-01-27"})
    assert '<p class="ia-point-check">27-01-2027 valt in week 4 (2027).</p>' in _point_html(inside, "nl", 1)
    for language, said, days in (("nl", "18-01-2027 valt niet in week 4 (2027): 7 dagen ervoor.", "25-01-2027 t/m 29-01-2027"),
                                 ("en", "18-01-2027 does not fall in week 4 (2027): 7 days before.", "25-01-2027 to 29-01-2027")):
        cells = page_rows([row], language)[0]
        assert cells[3] == "18-01-2027" and cells[4] == f"week 4 (2027): {days}"
        assert cells[5].split(" · ")[-1] == said
    printed = row.model_copy(update={"doc_value": "eind november"})
    assert "ia-point-check" not in _point_html(printed, "nl", 1) and "valt" not in page_rows([printed], "nl")[0][5]
    price = row.model_copy(update={"field": "price"})
    assert "ia-point-check" not in _point_html(price, "nl", 1)                                     # only a delivery date is checked
