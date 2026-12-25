"""Tests of the tabs "Prijslijst" and "Bestanden" in the layout of round 3 (design of 22 December 2026, sections 9, 10 and 13): what the
page draws itself (aid/review/lists_view.py), where each part and each answer of the tabs stands, the handlers that draw, and the style
rules and the script of the two tabs (aid/review/view_lists.py). What the tabs do with an export, a price list and a file is tested in
test_pricelist_page.py, test_hand_tab.py and test_intake.py."""
import json
import re
import shutil
import subprocess
from collections import Counter
from datetime import datetime
from html import escape
from pathlib import Path

import pandas
import pytest

from aid.pricelist import StoredPrices
from aid.review import i18n, intake, lists_view, look, view_lists
from aid.review.i18n import STRINGS
from aid.review.layout import both
from aid.review.list_checks import said
from aid.review.list_files import Waiting
from aid.review.page import import_gradio
from aid.review.rows import ICONS
from aid.tests import test_hand_tab as hand
from aid.tests.css_rules import rule
from aid.tests.test_hand_tab import inside

NL, EN = STRINGS["nl"], STRINGS["en"]
MORE = ("qty-col", "at-qty", "disc-col", "disc-fixed", "compare-on", "list-from", "list-to", "per-piece")    # the fields behind "Meer keuzes"
MARKED = '<b>Verzonnen</b> & "Zonen"'                    # a made-up supplier whose name holds the marks of HTML


def stored(count: int, file: str = "artikelen.xlsx", at: str = "2026-12-22T00:42:00") -> StoredPrices:
    """Made-up stored purchase prices of one supplier."""
    return StoredPrices(at, file, {f"A-{n}": "1.00" for n in range(count)})


def rows_of(drawn: str) -> list[str]:
    """The names that the rows of a drawn list send, in their order."""
    return re.findall(r'<button type="button" class="ia-item[^"]*" data-value="([^"]*)"', drawn)


# --- the list of suppliers ---

def test_every_supplier_stands_in_one_of_two_groups():
    """The suppliers with stored purchase prices, then every other supplier of the settings, each group by name without regard to
    case; a name that differs from a stored one in capitals or spaces only is that supplier, and a name that is none is left out. The
    supplier chosen stands in the list also when neither names it, since the buyer typed a new one."""
    assert lists_view.suppliers(["s08", "S02"], ["S01", " S02 ", "S08", "s10", "S10", "", "S" * 200], "") == (["S02", "s08"], ["S01", "s10"])
    assert lists_view.suppliers(["S08"], ["S01"], "Nieuw BV") == (["S08"], ["Nieuw BV", "S01"])
    assert lists_view.suppliers(["S08"], ["S01"], " s01 ") == (["S08"], ["S01"])
    assert lists_view.suppliers([], [], None) == ([], [])


def test_the_list_shows_the_articles_and_the_suppliers_without_a_list_this_year():
    """A row says how many purchase prices the aid holds of the supplier, in the singular for one; a supplier with stored prices
    whose last price list is from before this year says so on a second line. The chosen one is marked for a screen reader too, the
    groups say how many they hold, and both languages stand in the page."""
    drawn = lists_view.suppliers_html({"S04": 1, "S08": 8}, ["S01"], {"S04": None}, 2026, "S08", "")
    assert drawn.startswith('<div class="ia-both" data-query="" data-enter="">')
    assert rows_of(drawn) == ["S04", "S08", "S01"]
    assert f'<h3 class="ia-group"><span>{both("pricelist_group:with")}</span><span>2</span></h3>' in drawn
    assert f'<h3 class="ia-group"><span>{both("pricelist_group:without")}</span><span>1</span></h3>' in drawn
    late, held, other = drawn.split('<button type="button"')[1:]
    assert both("pricelist_articles_one") in late
    assert f'<span class="ia-item-b"><span></span><span><span class="lists-late">{both("pricelist_no_list", year=2026)}</span></span></span>' in late
    assert both("pricelist_articles_many", n=8) in held and 'aria-current="true"' in held and "lists-late" not in held
    assert "aria-current" not in late + other and "lists-late" not in other and both("pricelist_articles_many", n=0) not in other


def test_the_search_finds_a_supplier_and_offers_a_new_one():
    """What is typed in the search shows the suppliers whose name holds it, and offers to add it while no supplier has that very name.
    data-query says what the list was drawn for, and data-enter which name Enter takes: the supplier with that name, else the only
    one found, else the new name; none while several are found, so that Enter never makes a supplier of a part of a name."""
    def found(typed: str) -> tuple[list[str], str]:
        drawn = lists_view.suppliers_html({"Bakker Hout": 3}, ["Bakker Metaal", "De Boer"], {}, 2026, "", typed)
        assert f'data-query="{escape(typed)}"' in drawn
        return rows_of(drawn), re.search(r'data-enter="([^"]*)"', drawn)[1]

    assert found("bakker") == (["bakker", "Bakker Hout", "Bakker Metaal"], "")
    assert found("  hout ") == (["hout", "Bakker Hout"], "Bakker Hout")
    assert found("de  boer") == (["De Boer"], "De Boer")
    assert found("Nieuw BV") == (["Nieuw BV"], "Nieuw BV")
    assert found("   ") == (["Bakker Hout", "Bakker Metaal", "De Boer"], "")
    added = lists_view.suppliers_html({}, [], {}, 2026, "", "Nieuw BV")
    assert '<div class="lists-add"><button type="button" class="ia-item is-one" data-value="Nieuw BV">' in added
    assert ICONS["plus"] + both("pricelist_add", name="Nieuw BV") in added


def test_a_name_that_is_none_is_not_offered_and_an_empty_list_says_what_to_do():
    """A name that is too long is refused in the list itself, in words, and Enter takes nothing; a page without any supplier says
    where to type one."""
    long = "x" * 200
    drawn = lists_view.suppliers_html({"S01": 1}, [], {}, 2026, "", long)
    assert rows_of(drawn) == [] and 'data-enter=""' in drawn and both("pricelist_refused:name") in drawn
    assert both("pricelist_suppliers_none") in lists_view.suppliers_html({}, [], {}, 2026, "", "")


def test_a_name_with_marks_shows_as_text_everywhere():
    """A supplier's name comes from an export or from the buyer: in the list, in the search, in the title and in the row that adds it
    the marks of HTML in it are text, and an attribute holds the whole name."""
    safe = escape(MARKED)
    for drawn in (lists_view.suppliers_html({MARKED: 2}, [], {}, 2026, MARKED, ""), lists_view.suppliers_html({}, [], {}, 2026, "", MARKED),
                  lists_view.title_html(MARKED), lists_view.export_step_html(stored(2, MARKED), False), lists_view.list_step_html(MARKED)):
        assert "<b>Verzonnen" not in drawn and safe in drawn
    assert rows_of(lists_view.suppliers_html({MARKED: 2}, [], {}, 2026, "", "")) == [safe]


# --- the head and the steps ---

def test_the_title_is_the_supplier_or_what_the_tab_is_for():
    assert lists_view.title_html("S08") == '<h2 class="ia-both">S08</h2>'
    assert lists_view.title_html("") == f'<h2 class="ia-both">{both("pricelist_title_none")}</h2>'


def test_the_line_of_a_step_says_what_was_read_and_how_to_do_it_again():
    """Step 1 done names the export filed last with its number of articles, step 2 done names the price list; each has a press that
    opens it again. Under the line of each step stands what it asks for, which the style rules show until the step is done; an
    export that names the supplier of each row is asked for in other words, since it needs no supplier chosen."""
    first = lists_view.export_step_html(stored(8, "export S08.xlsx"), False)
    name, done = both("pricelist_step:export"), f'<span class="ia-sr">, {both("stair:ok")}</span>'       # the check is drawn only
    assert (f'<span class="ia-stair-done">{name}<span class="lists-read">export S08.xlsx, <span class="lists-filed">{both("pricelist_articles_many", n=8)} {both("pricelist_filed_at", time="22-12-2026 00:42")}</span>{done}</span></span>') in first
    assert first.startswith('<div class="ia-both"><div class="ia-stair-line" data-step="export">')
    assert 'data-act="pricelist-again:1"' in first and both("pricelist_export_again") in first
    assert f'<p class="ia-text lists-ask">{both("pricelist_export_ask")}</p>' in first
    assert both("pricelist_export_ask_named") in lists_view.export_step_html(None, True)
    assert both("pricelist_articles_one") in lists_view.export_step_html(stored(1), False)
    assert "lists-read" not in lists_view.export_step_html(None, False)
    second = lists_view.list_step_html("lijst S08.csv")
    assert f'<span class="ia-stair-done">{both("pricelist_step:list")}<span class="lists-read"><span class="lists-file-read">lijst S08.csv</span><span class="lists-row-read">, {both("pricelist_row_read")} <span class="lists-row-no"></span></span><span class="lists-column-read"></span>{done}</span></span>' in second
    assert 'data-act="pricelist-again:2"' in second and f'<p class="ia-text lists-ask">{both("pricelist_list_ask")}</p>' in second
    third = lists_view.compare_step_html()
    assert both("pricelist_step:compare") in third and "data-act" not in third and "lists-ask" not in third


@pytest.mark.parametrize("key, tone, press", (("pricelist_unset", "attention", True), ("pricelist_stored_unreadable", "problem", False)))
def test_a_notice_of_the_tab_is_one_of_the_layout(key, tone, press):
    """Design, section 13: that the columns of the export are not set, and that the stored prices cannot be read, are notices as on every
    other tab: the first sentence in bold and the rest behind it, together the page's own text in each language. Only the first one has
    a press, "Instellen"."""
    drawn = lists_view.notice_html(key)
    assert drawn.startswith(f'<div class="ia-both"><div class="ia-notice tone-{tone}">')
    bold, rest = re.search(r"<p><b>(.*?)</b> (.*?)</p>", drawn).groups()
    for language, strings in STRINGS.items():
        first, second = (re.search(f'<span lang="{language}">(.*?)</span>', part)[1] for part in (bold, rest))
        assert f"{first} {second}" == strings[key] and first.endswith(".") and first.count(".") == 1
    assert ('data-act="pricelist-setup"' in drawn and both("other_setup") in drawn) is press


def test_the_facts_of_the_draw_tell_the_script_where_the_steps_stand():
    """The script of the tab decides which step is open by these facts, which come with the draw: what stood in the supplier's field
    when it was made, so that a draw for another supplier is never taken for the one of the supplier chosen now, the supplier that
    this names, whether its purchase prices are stored, whether the export names its suppliers itself, and a stamp that a newly
    filed export changes."""
    first = json.loads(lists_view.facts("s08 ", "S08", stored(8), False))
    assert first["asked"] == "s08 " and first["supplier"] == "S08" and first["stored"] is True and first["named"] is False
    assert json.loads(lists_view.facts("s08 ", "S08", stored(8, at="2026-12-22T00:43:00"), False))["stamp"] != first["stamp"]
    assert json.loads(lists_view.facts("s08 ", "S08", stored(8), True)) == {**first, "named": True}
    assert json.loads(lists_view.facts(None, "", None, False)) == {"asked": "", "supplier": "", "stored": False, "named": False, "stamp": ""}


# --- "Laatst verwerkt" ---

def line(**more) -> intake.Handled:
    """A made-up line of the intake file as the tab tells it."""
    fields = {"time": "22-12-2026 00:42", "file": "MU19_conf.pdf", "label": {"nl": "Zaak geopend", "en": "Case opened"}, "case": "250119_a",
              "state": "review", "now": None, "failed": False}
    return intake.Handled(**{**fields, **more})


NOW = datetime(2026, 12, 22, 10, 15)


def test_a_file_handled_shows_when_what_became_of_it_and_the_case():
    """The time is short, "00:42" for today and "21-12 16:05" for a day before, with the whole time as its title and its hours in
    figures of one width, which would make the hyphen of a date a wide one; under what the assistant did stands what the case waits
    for now, in the colour of a warning, or the word of its state, in red for a failed one and quiet for the others. A case that the
    page can open has its link, which carries the case's id."""
    drawn = lists_view.handled_html([line(), line(time="21-12-2026 16:05", case="250105_b", state="failed", failed=True, now={"nl": "mislukt", "en": "failed"}),
                                     line(case="250114_c", state="closed_itself", now={"nl": "vanzelf afgesloten", "en": "closed by itself"})],
                                    NOW, {"250119_a": 4}, {"250119_a", "250105_b"})
    assert drawn.startswith('<table class="ia-table ia-both lists-handled" aria-labelledby="files-done"><thead>')
    today, before, closed = re.findall(r"<tr><td.*?</tr>", drawn)
    assert '<td class="lists-time" title="22-12-2026 00:42"><span class="ia-num">00:42</span></td><td class="lists-file">MU19_conf.pdf</td>' in today
    assert '<span lang="nl">Zaak geopend</span><span lang="en">Case opened</span>' in today
    assert f'<span class="lists-now tone-attention">{both("files_points", n=4)}</span>' in today
    assert 'data-act="files-case:250119_a"' in today and both("files_open_case") in today
    assert 'title="21-12-2026 16:05">21-12 <span class="ia-num">16:05</span></td>' in before
    assert '<span class="lists-now tone-problem"><span lang="nl">mislukt</span><span lang="en">failed</span></span>' in before
    assert '<span class="lists-now"><span lang="nl">vanzelf afgesloten</span><span lang="en">closed by itself</span></span>' in closed
    assert "data-act" not in closed
    one = lists_view.handled_html([line()], NOW, {"250119_a": 1}, set())
    assert both("files_points_one") in one and "data-act" not in one


def test_a_newer_confirmation_has_its_reason_under_it_and_its_case_beside_it():
    """The reason stands on a quiet line of its own; it asks for a look only where the order was a guess. A line about a case that another
    file opened has the link to that case, and says nothing of what waits in it: that is told where the case was opened."""
    why = {"nl": "Deze bevestiging noemt de oude waarde weer", "en": "This confirmation names the old value again"}
    drawn = lists_view.handled_html([line(why=why, opened=False)], NOW, {"250119_a": 2}, {"250119_a"})
    assert f'<span class="lists-why"><span lang="nl">{why["nl"]}</span><span lang="en">{why["en"]}</span></span></td>' in drawn
    assert "lists-now" not in drawn and 'data-act="files-case:250119_a"' in drawn
    guessed = lists_view.handled_html([line(why=why, asks=True)], NOW, {"250119_a": 2}, set())
    assert 'class="lists-why tone-attention"' in guessed and 'class="lists-now tone-attention"' in guessed


def test_a_file_that_failed_without_a_case_is_red_and_its_name_is_text():
    """A file that could not be read, or that the assistant gave up, has no case to tell of: its own label stands in the colour of a
    problem. A file name with the marks of HTML shows as text."""
    drawn = lists_view.handled_html([line(file=MARKED, case=None, state=None, failed=True, label={"nl": "Kon niet worden gelezen", "en": "Could not be read"})],
                                    NOW, {}, set())
    assert '<span class="tone-problem"><span lang="nl">Kon niet worden gelezen</span>' in drawn and "lists-now" not in drawn
    assert escape(MARKED) in drawn and "<b>Verzonnen" not in drawn
    assert lists_view.handled_html([], NOW, {}, set()) == ""


@pytest.mark.parametrize("key", ("files_page", "files_points_one", "files_points", "files_open_case"))
def test_the_new_texts_of_bestanden_stand_in_both_languages(key):
    texts = {"files_page": ("Bestanden", "Files"), "files_points_one": ("1 punt te besluiten", "1 point to decide"),
             "files_points": ("{n} punten te besluiten", "{n} points to decide"), "files_open_case": ("Zaak openen", "Open the case")}
    assert (NL[key], EN[key]) == texts[key]


# --- the two tabs on the page ---

S01_ROWS = [["KM-1001", "Slang", "12,50"], ["KM-1002", "Klem", "8,00"]]


def parts_of(tab) -> dict:
    """The parts of a tab by their names (elem_id)."""
    return {block.elem_id: block for block in inside(tab) if getattr(block, "elem_id", None)}


def file_prices(page, tmp_path, supplier: str, rows: list[list] = S01_ROWS) -> str:
    """The made-up purchase prices of a supplier given on the tab; the name of the export."""
    export = hand.articles_export(tmp_path, f"artikelen {supplier}.csv", rows)
    hand.called(page, "prices_filed", hand.PRICES_FILED, export, supplier, "nl", None)
    return f"artikelen {supplier}.csv"


def bound(page, name: str) -> list:
    """The bindings of a handler of the page, in the order in which the page makes them."""
    return [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]


def test_prijslijst_is_a_list_beside_the_work_and_bestanden_is_the_work_alone(tmp_path, madeup_out):
    """Design, section 5: the views stand on the parts of the skeleton, with nothing of their own around them: the list of suppliers
    under its title and its search, the work beside it, and on "Bestanden" the work alone. The three steps are one stair, each with its
    line first."""
    gr = import_gradio()
    page, d, clock = hand.pricelist_page(tmp_path, madeup_out)
    lists, files = parts_of(hand.pricelist_tab(page)), parts_of(hand.files_tab(page))
    view, side, work = (lists[f"pricelist-{part}"] for part in ("view-row", "side", "work"))
    assert (view.elem_classes, side.elem_classes, work.elem_classes) == (["ia-view"], ["ia-list"], ["ia-work"])
    head, form, rows = side.children                 # the page library puts a field that has its container in a form of its own
    assert view.children == [side, work] and (head.elem_id, rows.elem_id) == ("pricelist-side-head", "pricelist-suppliers")
    assert [block.elem_id for block in form.children] == ["pricelist-search"]
    stair = lists["pricelist-stair"]
    assert stair.elem_classes == ["ia-stair"] and [block.elem_id for block in stair.children] == [
        "pricelist-step-1", "pricelist-step-2", "pricelist-step-3"]
    for number in (1, 2, 3):
        step = lists[f"pricelist-step-{number}"]
        assert step.elem_classes == ["ia-stair-step"] and step.children[0] is lists[f"pricelist-line-{number}"], number
    assert files["files-view"].elem_classes == ["ia-view", "ia-single"] and files["files-view"].children == [files["files-work"]]
    assert files["files-work"].elem_classes == ["ia-work"]
    assert all(isinstance(block, (gr.Row, gr.Column)) for block in (view, side, work, stair, files["files-view"], files["files-work"]))


def test_each_state_and_answer_has_its_place(tmp_path, madeup_out):
    """Design, section 13. The notice that the columns of the export are not set stands with "Instellen" in the place of the steps, under
    the tab's title; that the stored prices cannot be read, and the question of a removal, stand right under the head. The page
    library's own notice and button, which the handlers show and which the drawn notices stand for, are out of sight. What the tab says
    of an export stands inside step 1. Step 2 holds, under each other, the file, what the tab says of it with its sign, the two fields
    that only some lists ask for (the row of the titles and the sheet), the five column fields, "Meer keuzes" as one link with its fields
    behind it, the check of the currency and "Bekijken". On "Bestanden" what the tab says of a file, a refusal too, and "Opnieuw
    controleren" stand right under the drop zone, above "Aan de assistent geven"."""
    page, d, clock = hand.pricelist_page(tmp_path, madeup_out)
    lists, files = parts_of(hand.pricelist_tab(page)), parts_of(hand.files_tab(page))
    work, body, empty = (lists[f"pricelist-{part}"] for part in ("work", "body", "empty"))
    assert work.children == [empty, body]
    assert [block.elem_id for block in empty.children] == ["pricelist-unset-title", "pricelist-unset", "pricelist-notice", "pricelist-setup"]
    assert lists["pricelist-notice"].elem_classes == ["ia-hidden-carrier"] == lists["pricelist-setup"].elem_classes
    assert (lists["pricelist-unset"].value, lists["pricelist-unreadable"].value) == tuple(map(lists_view.notice_html, ("pricelist_unset", "pricelist_stored_unreadable")))
    assert [block.elem_id for block in body.children] == ["pricelist-head", "pricelist-remove-confirm", "pricelist-remove-note", "pricelist-unreadable", "pricelist-intro",
                                                          "pricelist-waits-all", "pricelist-stair", "pricelist-record", "pricelist-open-waiting"]
    assert lists["pricelist-stair"].scale == 0                      # the page library lets a column grow otherwise, whatever the style rules say
    first, second = (inside(lists[f"pricelist-step-{number}"]) for number in (1, 2))
    assert lists["pricelist-export"] in first and lists["pricelist-export-note"] in first and lists["pricelist-file-prices"] in first
    fields = [lists[f"pricelist-column-{column}"] for column in ("item_code", "price", "basis", "valid_from", "valid_to")]
    order = [second.index(block) for block in (lists["pricelist-list"], lists["pricelist-said-sign"], lists["pricelist-note"], lists["pricelist-header-row"],
                                               lists["pricelist-sheet"], *fields, lists["pricelist-columns-hint"], lists["pricelist-tier"], lists["pricelist-more-press"],
                                               *(lists[f"pricelist-{field}"] for field in MORE), lists["list-detailed"], lists["pricelist-view"])]
    assert order == sorted(order)
    assert lists["pricelist-more-press"].value == lists_view.more_press_html() and lists["pricelist-open-waiting"].elem_classes == ["ia-hidden-carrier"]
    assert [block.elem_id for block in files["files-give-part"].children] == ["files-title", "files-upload", "files-note", "files-recheck", "files-give"]
    assert files["files-give-part"].parent is files["files-halves"] is files["files-done-part"].parent


def test_what_a_list_asks_stands_at_the_top_of_step_3(tmp_path, madeup_out):
    """The questions of a list (which price column, at which quantity, whether its discount is off the price already) stand in one place:
    under the line of step 3 and above the comparison, one under the other, so that they are there before anything was compared. Under
    them stands that the prices are being compared, and what the tab says of a list that it keeps for its first day."""
    page, d, clock = hand.pricelist_page(tmp_path, madeup_out)
    lists = parts_of(hand.pricelist_tab(page))
    third, ask = lists["pricelist-step-3"], lists["pricelist-ask"]
    assert [block.elem_id for block in third.children] == ["pricelist-line-3", "pricelist-table-empty", "pricelist-ask", "pricelist-compare"]
    questions = [block.elem_id for block in inside(ask)[1:] if block.elem_id]
    assert questions == ["pricelist-tier-choice", "pricelist-quantity-choice", "pricelist-discount-choice", "pricelist-asking", "pricelist-remember-note"]
    assert ask.scale == 0 and lists["pricelist-asking"].value == lists_view.asking_html()
    css, state = view_lists.CSS, "#pricelist-view-row"
    # out of sight only while there is nothing to answer: before the list is read, and once its prices stand on the list
    assert rule(css, state + ':not([data-phase="ask"]):not([data-table]) #pricelist-ask') == {"display": "none"} == rule(css, state + '[data-table="done"] #pricelist-ask')
    assert rule(css, state + "[data-table] #pricelist-ask")["grid-row"] == "5" and rule(css, state + "[data-table] #pricelist-compare")["grid-row"] == "6"


def test_an_open_question_is_a_sentence_with_a_row_for_each_answer_and_an_answered_one_a_line():
    """An open question shows the name of each answer, how far it lies from Exact and what is to be known of it in columns of their own,
    each row as high as a press asks; the answers of an answered one stand beside each other, with the one given pressed. The words come
    from the label of the answer, which a screen reader reads whole."""
    css, field = view_lists.CSS, "#pricelist-ask fieldset"
    row, answered = rule(css, field + " > .wrap > label"), field + ":has(input:checked)"
    assert (row["min-height"], row["grid-template-columns"]) == ("40px", "subgrid")
    assert rule(css, "#pricelist-ask label > span[data-name]::before")["content"] == 'attr(data-name) / ""'
    assert rule(css, "#pricelist-ask label > span[data-name]::after")["content"] == 'attr(data-far) / ""'
    assert rule(css, "#pricelist-ask label[data-mark]::after")["content"] == 'attr(data-mark) / ""'
    assert rule(css, answered + " .info-text") == {"display": "none"} == rule(css, answered + " label > input")
    assert int(rule(css, answered + " > .wrap > label")["min-height"].removesuffix("px")) >= 24
    assert rule(css, answered + " > .wrap > label:has(input:checked)")["box-shadow"] == "inset 0 0 0 1px var(--ia-control)"


def test_the_first_letters_of_a_text_and_the_words_of_a_column_field_are_whole():
    """A text of the page library scrolls inside its block, which cuts what stands at its edge and, in the looks with round corners, the
    foot of the first letter of the last line: the block has no corner here, and 2 px beside the text that take no place. In a column field the words end before the arrow, which is 20 px wide."""
    css = view_lists.CSS
    # the record stands under a line of its own, as wide as the steps, and what became of a kept list on a ground of its own
    for work in ("#pricelist-work .block:not(#pricelist-record, #pricelist-remember-note)", "#files-work .block"):
        assert rule(css, work + ":has(> div > .prose)") == {"left": "-2px", "padding-left": "2px", "border-radius": "0"}, work
    assert rule(css, "#pricelist-record")["border-radius"] == "0"
    arrow, field = rule(css, "#pricelist-columns-row .icon-wrap")["right"], rule(css, "#pricelist-columns-row .wrap-inner input")["padding"].split()
    assert int(arrow.removesuffix("px")) + 20 < int(field[1].removesuffix("px"))


@pytest.mark.parametrize("part, room", (("#pricelist-search", (4, 0, 0, 0)), ("#pricelist-columns-row .block", (0, 3, 3, 3)),
                                        ("#list-confirmed", (4, 4, 4, 4))))
def test_the_ring_of_the_focus_is_whole(part, room):
    """The page library cuts what stands out of the block of a field (it writes the overflow on the block itself).
    So each has the room that the ring of the focus takes round what stands at its edge, 3 px round a field and 4 px round a box, and
    lies that much further out: nothing moves."""
    def sides(value: str) -> list[int]:
        """Top, right, bottom and left of a margin or a padding, which names one to four of them."""
        found = [int(one.removesuffix("px")) for one in value.split()]
        return [*found, found[1]] if len(found) == 3 else (found * 4)[:4]
    css = view_lists.CSS
    padding, margin = sides(rule(css, part)["padding"]), sides(rule(css, part)["margin"])
    assert all(kept >= wanted and out == -wanted for kept, out, wanted in zip(padding, margin, room))


def test_the_search_over_the_suppliers_is_a_field_as_any_other(tmp_path, madeup_out):
    """The page library draws a field that stands in its container with the ground, the edge and the ring that the look gives every
    field; the style rules give the search only its size, and take away what the container itself draws around it."""
    page, d, clock = hand.pricelist_page(tmp_path, madeup_out)
    search = parts_of(hand.pricelist_tab(page))["pricelist-search"]
    assert (search.container, search.show_label) == (True, False)
    assert set(rule(view_lists.CSS, "#pricelist-search input")) == {"box-sizing", "height", "padding", "font-size", "line-height"}
    around = rule(view_lists.CSS, "#pricelist-search")
    assert (around["background"], around["border"], around["box-shadow"]) == ("none", "0", "none")


def test_every_variable_of_the_two_tabs_has_a_value_in_the_look_of_the_start():
    """The page starts in "Standaard", whose variables stand in :root of PAGE_CSS. One that only the other looks have has no value there,
    and what it colours is not drawn: the field that finds a supplier had the grey ground of the list."""
    own = {"--ia-files-drop", "--ia-files-types", "--ia-day-w", "--ia-list-hover"}      # the words of the drop zones, set by the page (files_words_styled), and two of the frame (layout.py)
    assert set(re.findall(r"var\((--ia-[\w-]+)", view_lists.CSS)) - own <= set(rule(look.PAGE_CSS, ":root"))


def test_the_list_and_the_comparison_show_in_the_contrast_themes_of_windows():
    """In forced colours the browser drops every ground. The row of the supplier chosen stands on the theme's ground of what is chosen
    (aid/review/layout.py), where the grey and the amber of its words would be hard to read, and so does the group that the comparison
    shows. The tick of the approval is a white picture of the page library, which nobody sees on a white ground: there the browser draws
    the box itself."""
    css, forced = view_lists.CSS, "(forced-colors: active)"
    assert rule(css, '#pricelist-suppliers .ia-item[aria-current="true"] span', forced) == {"color": "HighlightText"}
    assert rule(css, '#list-confirmed input[type="checkbox"]', forced) == {"appearance": "auto"}
    assert rule(css, '.lists-shows > button[aria-pressed="true"]', forced) == {"color": "HighlightText", "background": "Highlight", "forced-color-adjust": "none"}


def test_the_comparison_is_whole_on_paper():
    """On paper each row of the comparison stays on one page, and the presses that leave one group of its rows have no use."""
    assert rule(view_lists.CSS, ".lists-compared tr", "print") == {"break-inside": "avoid"}
    assert rule(view_lists.CSS, ".lists-shows", "print") == {"display": "none"}


def test_the_rows_that_can_go_on_the_list_are_ticked_where_they_stand():
    """The comparison is one table with its own tick boxes (lists_view.compared_html). What the handlers of today fill stays in the page
    as it was, out of sight: the page library's table, the two groups of tick boxes and the presses for all of them. The approval
    stands above the press at the foot, and only while a price is ticked. A press above the table leaves the rows of one group."""
    css, view = view_lists.CSS, "#pricelist-view-row"
    assert rule(css, view + ':not([data-picked="prices"]) #list-selection') == {"display": "none"}
    # the approval has a line of its own above the count and the press, which so keep their place whatever is ticked
    assert rule(css, "#list-selection")["flex"] == "1 1 100%" and "order" not in rule(css, "#pricelist-carry-out")
    for group in lists_view.SHOWN[1:]:
        assert rule(css, f'.lists-compare[data-show="{group}"] tbody > tr:not([data-group="{group}"])') == {"display": "none"}, group
    said = rule(css, view + '[data-table="compare"]:has(#pricelist-rows [data-said]) #pricelist-said')         # a screen reader still hears the note
    assert (said["position"], said["width"], said["height"], said["overflow"]) == ("absolute", "1px", "1px", "clip")


def test_the_style_rules_that_show_a_state_and_divide_the_window():
    """The script writes only what the state is, on the element that holds the tab; these rules turn it into what the buyer sees, so
    each state that a rule reads is one that the script writes. The work is as wide as each table of the day; beside the list the comparison takes the height of the window and only its own parts scroll, and a window of
    less than 1100 px has everything under each other."""
    css, state = view_lists.CSS, "#pricelist-view-row"
    read = set(re.findall(r"\[(data-[a-z]+)", " ".join(re.findall(re.escape(state) + r"((?::not\(|\[)[^ ]+)", css))))
    assert read == {"data-phase", "data-stored", "data-export", "data-file", "data-table", "data-old", "data-again", "data-wait", "data-picked",
                    "data-pdf", "data-where", "data-more", "data-refused", "data-said"}
    assert all(f"pricelistSet(view, '{name}'" in view_lists.JS for name in read - {"data-picked"}) and "pricelistSet(pricelistView(), 'data-picked'" in view_lists.JS
    for hidden in (":not([data-stored]) #pricelist-remove", ':not([data-phase="none"]) #pricelist-intro', ":not([data-again]) #pricelist-stair .lists-cancel",
                   ":not([data-file]) #pricelist-columns-row", ":not([data-file]) #pricelist-columns-hint", ":not([data-file]) #pricelist-tier",
                   ":not([data-file]) #pricelist-list-part > .form", ":not([data-table]) #pricelist-compare", '[data-table="done"] #pricelist-choose',
                   "[data-table] #pricelist-table-empty", "[data-table] #pricelist-export-note", "[data-export] #pricelist-export-note",
                   "[data-old] #pricelist-said", "[data-again] #pricelist-said", ":not([data-file]) #pricelist-more-press",
                   ":not([data-more]) #pricelist-more", ":not([data-where]):not([data-more]) #pricelist-where", "[data-pdf] #pricelist-where",
                   '[data-phase="ask"] #pricelist-table-empty'):
        assert rule(css, state + hidden) == {"display": "none"}, hidden
    assert rule(css, state + ":has(#pricelist-setup)") == {"grid-template-columns": "minmax(0, 1fr)"}       # the notice alone, without the list
    assert rule(css, state + ":has(#pricelist-setup) #pricelist-side") == {"display": "none"} == rule(css, "#pricelist-empty:not(:has(#pricelist-setup))")
    assert rule(css, state + ":not(:has(#pricelist-notice)) #pricelist-unreadable") == {"display": "none"}
    for answer in ("#pricelist-remove-note:not(:has(p))", "#pricelist-export-note:not(:has(p))", "#pricelist-said:not(:has(#pricelist-note p))",
                   "#pricelist-remember-note:not(:has(p))", "#files-note:not(:has(p))"):                   # an answer that is empty takes no room
        assert rule(css, answer) == {"display": "none"}, answer
    for said in ("#pricelist-export-note", "#pricelist-table-empty"):                                      # under the words of the steps, and no wider than the work
        assert (rule(css, said)["margin"].split()[-1], rule(css, said)["width"]) == ("40px", "auto"), said
    assert rule(css, "#pricelist-body")["max-width"] == rule(css, "#pricelist-empty")["max-width"] == "var(--ia-day-w)"
    assert rule(css, state + "[data-file] #pricelist-step-2 .lists-ask") == {"display": "none"}               # what the step asks for is there
    beside, narrow = "(min-width: 1100px)", "(max-width: 1099.98px)"
    assert rule(css, state + "[data-table] #pricelist-body", beside)["flex"] == "1 1 0" and rule(css, ".lists-frame")["overflow"] == "auto"
    assert rule(css, state + "[data-table] #pricelist-stair", beside) == {"flex": "0 1 auto", "min-height": "0"}
    for box in ("#pricelist-rows", "#pricelist-rows > .html-container", "#pricelist-rows > .html-container > div", ".lists-compare"):
        assert (rule(css, box)["display"], rule(css, box)["flex"], rule(css, box)["min-height"]) == ("flex", "0 1 auto", "0"), box    # each gives way, so the table scrolls
    # what is about all suppliers stands on the start of the tab only, and what step 1 says is not said twice
    assert rule(css, state + ':not([data-phase="none"]) #pricelist-record') == rule(css, state + "[data-stored] #pricelist-state") == {"display": "none"}
    # a file that was checked before has one press: the other one would do nothing with it
    assert rule(css, "#files-give-part:has(#files-recheck) #files-give") == {"display": "none"}
    assert rule(css, "#files-halves") | {"max-width": "1212px", "grid-template-columns": "400px minmax(0, 1fr)"} == rule(css, "#files-halves")
    # where the layout makes the list of a view narrower, the drop zone and the names of the files give way as well: what became of a file
    # is then one line in both languages and in each look, with its state under it
    small = "(max-width: 1319.98px)"
    assert rule(css, "#files-halves", small) == {"grid-template-columns": "360px minmax(0, 1fr)", "gap": "40px"}
    assert rule(css, ".lists-handled .lists-file", small) == {"width": "150px", "max-width": "150px"}
    assert css.index(f"@media {small}") < css.index(f"@media {narrow}")                                    # a narrow window has one column all the same
    assert rule(css, "#files-refresh-press button") == {"margin-right": "-9px"}                            # its words end where the table does
    assert rule(css, "#files-list > .html-container")["overflow"] == "auto" == rule(css, "#pricelist-suppliers > .html-container")["overflow"]
    assert rule(css, "#files-halves", narrow)["grid-template-columns"] == "minmax(0, 1fr)"
    # the question of a removal stands beside its two answers, which take 160 px each, or above both of them
    assert rule(css, "#pricelist-remove-confirm > .column")["flex"] == "1 1 270px"
    assert rule(css, "#pricelist-remove-confirm > .column", "(max-width: 760px)") == {"flex-basis": "100%"}


def test_the_list_of_suppliers_shows_what_the_aid_holds(tmp_path, madeup_out):
    """The handler that draws the list, the title, the line of step 1 and the facts for the script: the suppliers with stored prices
    with their numbers, one without a price list this year named as such, and the other suppliers of the settings; the supplier
    chosen by its stored name, whatever capitals the field holds. It writes nothing, and it draws the list also when the record of the
    price lists cannot be read."""
    page, d, clock = hand.pricelist_page(tmp_path, madeup_out, supplier_emails={"S07": "sales@s07.example.com"}, supplier_lead_times={"S01": 10})
    root, draw = d.settings.cases_root, handler_of(page, "pricelist_drawn")
    rows, title, step, facts = draw("", None)
    assert rows_of(rows) == ["S01", "S07"] and title == lists_view.title_html("") and step == lists_view.export_step_html(None, False)
    assert json.loads(facts) == {"asked": "", "supplier": "", "stored": False, "named": False, "stamp": ""}
    file = file_prices(page, tmp_path, "S01")
    kept = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
    rows, title, step, facts = draw("", "s01 ")
    held, without = rows.split(both("pricelist_group:without"))
    assert rows_of(held) == ["S01"] and rows_of(without) == ["S07"]
    assert both("pricelist_articles_many", n=2) in held and both("pricelist_no_list", year=2026) in held and 'aria-current="true"' in held
    assert title == lists_view.title_html("S01") and f'{file}, <span class="lists-filed">{both("pricelist_articles_many", n=2)}' in step
    assert json.loads(facts)["asked"] == "s01 " and json.loads(facts)["supplier"] == "S01" and json.loads(facts)["stored"] is True
    assert rows_of(draw("s07", "S01")[0]) == ["S07"] and draw(None, "S01")[0] == rows
    assert draw("", "x" * 200)[1] == lists_view.title_html("")                                  # a name that is none is no supplier chosen
    assert {path: path.read_bytes() for path in root.rglob("*") if path.is_file()} == kept
    (root / "pricelists" / "record.jsonl").mkdir(parents=True)
    assert rows_of(draw("", None)[0]) == ["S01", "S07"]


def test_the_list_is_drawn_at_the_load_and_each_time_the_script_asks(tmp_path, madeup_out):
    """One handler draws the list of suppliers and the supplier chosen: at the load, and behind the one field with which the script asks
    for it (pulse). It answers the last of several quick questions too. That field is its only event besides the load, because the
    page library, when it asks a handler again that it kept back, asks every handler of the running event again: bound to another
    supplier it would have that one's column fields filled twice, the second time over those of a list given in between."""
    page, d, clock = hand.pricelist_page(tmp_path, madeup_out)
    lists = parts_of(hand.pricelist_tab(page))
    loaded, asked = sorted(bound(page, "pricelist_drawn"), key=lambda one: one.targets != [(page._id, "load")])
    assert loaded.targets == [(page._id, "load")] and asked.targets == [(lists["pricelist-pulse"]._id, "change")]
    for one, word in ((loaded, "loaded"), (asked, "drawn")):
        assert [part.elem_id for part in one.inputs] == ["pricelist-search", "pricelist-supplier"]
        assert [part.elem_id for part in one.outputs] == ["pricelist-suppliers", "pricelist-title", "pricelist-line-1", "pricelist-facts"]
        assert (one.queue, one.show_progress) == (False, "hidden")
        told, gave_up = (f for f in page.fns.values() if f.trigger_after == one._id)
        assert told.fn is None and f'["in", "{word}"]' in told.js and [part.elem_id for part in told.inputs] == ["pricelist-facts"]
        assert f'["failed", "{word}"]' in gave_up.js and gave_up.trigger_only_on_failure
    assert asked.trigger_mode == "always_last"
    assert not [f for f in page.fns.values() if (lists["pricelist-search"]._id, "change") in f.targets]


def test_the_script_hears_what_was_asked_before_the_answer_and_each_answer(tmp_path, madeup_out):
    """The script of the tab decides which step is open by what the buyer did last, so it must hear of a change before the server
    does: the step that runs in the browser alone stands before today's handler of the same event. For another supplier and for a
    file it can give an answer of its own: both file fields emptied, a file taken out again. After each handler that answers a press
    the script hears that the answer is in."""
    page, d, clock = hand.pricelist_page(tmp_path, madeup_out)
    tab = hand.pricelist_tab(page)
    lists = parts_of(tab)

    def told(*words: str) -> list:
        return [f for f in page.fns.values() if f.fn is None and f'...{json.dumps(words)}' in (f.js or "")]

    def names(parts: list) -> list[str]:
        return [part.elem_id for part in parts]

    fields = [f"pricelist-column-{column}" for column in ("item_code", "price", "basis", "valid_from", "valid_to")]
    more = [f"pricelist-{field}" for field in ("header-row", "sheet", *MORE)]
    for word, handled, asked in (("supplier", "pricelist_supplier_chosen", [("pricelist-supplier", "change")]),
                                 ("export", "pricelist_export_chosen", [("pricelist-export", "change")]),
                                 ("list", "pricelist_file_chosen", [("pricelist-list", "change")]),
                                 ("column", "pricelist_column_chosen", [(name, "input") for name in (*fields, "list-detailed", *more)])):
        [step] = told("ask", word)
        assert sorted((page.blocks[block].elem_id, event) for block, event in step.targets) == sorted(asked), word
        assert step._id < min(f._id for f in bound(page, handled)) and step.queue is False, word
    [opened] = told("ask", "opened")
    assert sorted(opened.targets) == sorted([(page._id, "load"), (tab._id, "select")]) and opened._id < bound(page, "pricelist_opened")[0]._id
    # another supplier empties both file fields, whatever they hold; a file given for another supplier is taken out again
    [other], [export], [listed] = told("ask", "supplier"), told("ask", "export"), told("ask", "list")
    assert names(other.outputs) == ["pricelist-export", "pricelist-list"] and "if (refused) return [null, null];" in other.js
    assert names(export.outputs) == ["pricelist-export"] and names(listed.outputs) == ["pricelist-list"]
    assert all("if (refused) return null;" in step.js for step in (export, listed))
    # each answer that the script waits for
    after = {"opened": "pricelist_opened", "supplier": "pricelist_supplier_chosen", "filed": "prices_filed", "remove": "remove_asked",
             "removed": "removal_shown", "column": "pricelist_column_chosen", "language": "pricelist_relabel", "ended": "pricelist_view_ended",
             "ticked": "pricelist_ticks_kept", "choices": "pricelist_choices_shown", "kept": "remove_kept", "view": "pricelist_shown",
             "list": "pricelist_file_chosen", "ready": "pricelist_view_ready", "drawn": "pricelist_drawn", "compared": "pricelist_compared", "picked": "pricelist_picked"}
    # the questions of a list are those of the list chosen after each run that ends with them: a list, a supplier, a column, a row, a sheet, a view
    asked = [page.fns[f.trigger_after].fn.__name__ for f in told("in", "asked")]
    ends = {"pricelist_tiers_shown", "pricelist_tiers_viewed", "pricelist_choice_shown"}
    assert set(asked) == ends and len(asked) == sum(len(bound(page, name)) for name in ends)
    for word, name in after.items():
        assert {page.fns[f.trigger_after].fn.__name__ for f in told("in", word)} == {name}, word
        gave_up = told("failed", word)
        assert name in {page.fns[f.trigger_after].fn.__name__ for f in gave_up} and all(f.trigger_only_on_failure for f in gave_up), word
    assert [names(f.inputs) for f in told("in", "view")] == [["pricelist-table"]] * 4           # "Bekijken", the price column, the quantity, and "Vergelijk per"
    assert [names(f.inputs) for f in told("in", "carried")] == [["pricelist-outcome"]]


def test_a_supplier_pressed_in_the_list_becomes_the_suppliers_field(tmp_path, madeup_out):
    """The script gives the name behind a number, so that the same supplier can be pressed twice; the step takes the name out in the
    browser, a name with spaces whole, into the hidden field of the supplier, and empties the notes of the supplier before it."""
    page, d, clock = hand.pricelist_page(tmp_path, madeup_out)
    lists = parts_of(hand.pricelist_tab(page))
    [picked] = [f for f in page.fns.values() if (lists["pricelist-pick"]._id, "change") in f.targets]
    assert picked.fn is None and [part.elem_id for part in picked.outputs] == ["pricelist-supplier", "pricelist-export-note", "pricelist-remove-note"]
    assert picked.js == "(text) => [text.slice(text.indexOf(' ') + 1), '', '']"
    assert lists["pricelist-supplier"].elem_classes == ["ia-hidden-carrier"] and lists["pricelist-supplier"].value is None


def test_the_answers_that_the_script_needs(tmp_path, madeup_out):
    """What the small handlers behind today's give: "Bekijken" active once a price list is chosen; after a view the line of step 2 with
    the list and whether there is a comparison; after a press whether the comparison is still the one it was made for; an old view
    ended with the note as the chosen list has it; and after the language switch the ticks of before it, as far as they are still
    offered, with the approval asked again."""
    page, d, clock = hand.pricelist_page(tmp_path, madeup_out)
    file_prices(page, tmp_path, "S01")
    ready, answered, ended, ticks = (handler_of(page, name) for name in ("pricelist_view_ready", "pricelist_answered", "pricelist_view_ended",
                                                                         "pricelist_ticks_kept"))
    active, inactive = {"__type__": "update", "interactive": True}, {"__type__": "update", "interactive": False}
    assert (ready("lijst.csv"), ready(None)) == (active, inactive)
    rows, none = {"headers": ["Artikel"], "data": [["KM-1001"]]}, {"headers": ["Artikel"], "data": []}
    assert answered("/map/lijst <b>S01 & co.csv", rows, "1 prijs verandert.", "nl") == (
        lists_view.list_step_html("lijst <b>S01 & co.csv"), json.dumps({"rows": True, "same": True}))
    assert answered("/map/lijst.csv", none, "Kies de kolom met de prijs.", "nl") == (lists_view.list_step_html(""), json.dumps({"rows": False, "same": True}))
    for language, strings in STRINGS.items():
        for note in (strings["pricelist_changed"], strings["settings_failed"].format(code="PermissionError")):
            assert json.loads(answered("/map/lijst.csv", rows, note, language)[1]) == {"rows": True, "same": False}, note
    wrong = hand.uploaded(tmp_path, "lijst.docx", b"x")
    table, note, press, view = ended(wrong, "S01", "nl")
    assert (table["data"], press, view) == ([], inactive, None) and note == NL["pricelist_refused:list_type"].format(name=r"lijst\.docx")
    assert ended(None, "S01", "nl")[1] == ""
    state = {"eligible": {"KM-1": {}, "KM-2": {}}, "checks": {"missing:KM-9": {"kind": "new"}}}
    then = json.dumps({"prices": ["KM-2", "KM-7"], "tasks": ["missing:KM-9"], "turn": 4})
    assert ticks(then, state) == (["KM-2"], ["missing:KM-9"], inactive)                  # a price change waits for the approval
    assert ticks(json.dumps({"prices": [], "tasks": ["missing:KM-9"]}), state) == ([], ["missing:KM-9"], active)
    assert ticks("", state) == ([], [], inactive) and ticks(then, None) == ([], [], inactive)


def handler_of(page, name: str):
    """A handler of the page by name, which the page may bind to more than one event."""
    [found] = {f.fn for f in bound(page, name)}
    return found


def test_bestanden_tells_what_waits_behind_each_file_and_opens_its_case(tmp_path, madeup_out):
    """The handler that draws "Laatst verwerkt", at the load, at the page's timer, when the tab is selected, with "Lijst vernieuwen" and
    after each press of the tab: a file that became a case in review has the points left to decide and a link to that case, a case
    settled by itself its state and no link, and a file without a case only its line. An intake file that cannot be read leaves the
    list as it was."""
    page, prepared, d = hand.tab_page(tmp_path, madeup_out, cases=("MU14",))                             # settled by itself
    root, draw = d.settings.cases_root, handler_of(page, "files_list_drawn")
    assert draw() == ""
    waiting = hand.open_upload_case(root, [madeup_out / "MU06_conf.pdf"], "250106", "confirmation", datetime(2026, 11, 12, 9, 5))
    hand.record_dispositions(waiting, hand.run_case(waiting, d))                                         # waits for the buyer
    [open_case], [closed_case] = (list(root.glob(f"{number}_*")) for number in ("250106", "250114"))
    lines = [("250106_v1.pdf", "po", "250106 v1"), ("MU14_conf.pdf", "case", closed_case.name), ("MU06_conf.pdf", "case", open_case.name)]
    root.joinpath(intake.INTAKE_FILE).write_text("".join(json.dumps({"time": f"2026-11-12T09:0{n}:00", "file": file, "outcome": outcome, "detail": detail})
                                                         + "\n" for n, (file, outcome, detail) in enumerate(lines)), encoding="utf-8")
    first, second, third = re.findall(r"<tr><td.*?</tr>", draw())
    assert "MU06_conf.pdf" in first and f'data-act="files-case:{open_case.name}"' in first and "tone-attention" in first
    assert re.search(r'<span lang="nl">\d+ punt(en)? te besluiten</span>', first)
    assert "MU14_conf.pdf" in second and "tone-attention" not in second
    assert "250106_v1.pdf" in third and "data-act" not in third and "lists-now" not in third
    root.joinpath(intake.INTAKE_FILE).unlink()
    root.joinpath(intake.INTAKE_FILE).mkdir()
    assert draw() == {"__type__": "update"}
    files = parts_of(hand.files_tab(page))
    [timer] = [block for block in page.blocks.values() if isinstance(block, import_gradio().Timer)]
    read, *after = bound(page, "files_list_drawn")
    assert sorted(read.targets) == sorted([(page._id, "load"), (timer._id, "tick"), (hand.files_tab(page)._id, "select"), (files["files-refresh"]._id, "click")])
    assert {page.fns[f.trigger_after].fn.__name__ for f in after} == {"file_given", "file_rechecked"}
    assert all([part.elem_id for part in f.outputs] == ["files-list"] and f.queue is False for f in (read, *after))


# --- the script of "Prijslijst" ---

# The script of the two tabs in node, on a small page of its own: the parts that the script reads or writes, by their names, with a clock
# that only the steps move. A step is one of: ["ask" | "in" | "failed", name, value] what the page tells (pricelist-heard); ["press", name]
# a button; ["row", name] a supplier of the list, or ["row", name, other] when the list is drawn anew between the pointer going down on
# the one and its click on the other; ["act", name] a link of "Bestanden"; ["give", field] a file given in a field; ["switch"] the language
# switch; ["go", selector] a press that this selector names; ["type", text] a search, and ["enter", text] one sent with Enter; ["set", {...}] parts of the page changed as an answer of the
# server would; ["wait", ms] time that goes by; and ["look"], for which the answer holds how the steps stand and, since the look before
# it, what reached the page library and how many attributes were written.
SCRIPT_HARNESS = r"""
const vm = require('node:vm');
const { script, steps, page } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const heard = {}, timers = [], answers = [];
let clock = 0, said = [], written = 0;
class Element {
  constructor(id, more = {}) { Object.assign(this, { id, kept: {}, disabled: false, hidden: false, inside: [], value: '' }, more);
    this.dataset = new Proxy({}, { get: (_, key) => this.kept['data-' + String(key).replace(/[A-Z]/g, (one) => '-' + one.toLowerCase())] }); }
  getAttribute(name) { return name in this.kept ? this.kept[name] : null; }
  setAttribute(name, value) { written += 1; this.kept[name] = String(value); }
  removeAttribute(name) { written += 1; delete this.kept[name]; }
  toggleAttribute(name, on) { if (on) this.kept[name] = ''; else delete this.kept[name]; }
  matches(selector) { return this.inside[0] === selector; }
  closest(selector) { return this.inside.includes(selector) ? this : null; }
  contains(other) { return other === this; }
  querySelector() { return null; }
  querySelectorAll() { return []; }
  focus() { document.activeElement = this; tell('focusin', { target: this }); }
  click() { pressed(this, 0); }
}
class HTMLInputElement extends Element {}
const box = new Element('box', { at: 0, getBoundingClientRect: () => ({ top: 0, bottom: page.tall ?? 240 }) });   // the list of suppliers scrolls inside itself: 240 px of it are in sight
Object.defineProperty(box, 'scrollTop', { get: () => box.at, set: (to) => { box.at = Math.max(0, to); }, enumerable: true });
const more = new Element('pricelist-more', { inside: ['#pricelist-view-row button'], kept: { 'data-act': 'pricelist-more' }, querySelector: () => more.words, words: { textContent: '' } });
const ids = { box }, rows = page.rows.map((name, index) => { const row = new Element('row ' + name, { inside: ['.ia-item', '#pricelist-suppliers .ia-item', '#pricelist-view-row button'] });
  row.kept['data-value'] = name; row.closest = (selector) => selector === '.html-container' ? box : row.inside.includes(selector) ? row : null;
  row.getBoundingClientRect = () => { const top = (page.tops?.[name] ?? index * 24) - box.at; return { top, bottom: top + 24 }; };
  row.previousElementSibling = { getBoundingClientRect: () => ({ top: row.getBoundingClientRect().top - 24 }) }; return row; });             // another row, or the title of the group
for (const id of ['view-row', 'body', 'step-1', 'step-2', 'step-3', 'columns-row', 'waits', 'waits-all']) ids['pricelist-' + id] = new Element('pricelist-' + id);
ids['list-selection'] = new Element('list-selection');
ids['pricelist-note'] = { kept: {}, get textContent() { return page.note ?? ''; } };
ids['pricelist-rows'] = new Element('pricelist-rows');
const boxes = page.boxes.map((key) => new HTMLInputElement('box ' + key, { inside: ['#pricelist-rows'], checked: false, kept: { [key.includes(':') ? 'data-task' : 'data-pick']: key } }));
for (const id of ['file-prices', 'remove', 'remove-yes', 'view', 'carry-out']) {
  ids['pricelist-' + id] = new Element('pricelist-' + id, { inside: ['button', '#pricelist-view-row button', '#pricelist-work'], disabled: page.off.includes(id) });
}
const perPiece = new Element('per-piece', { checked: false, click: () => { perPiece.checked = !perPiece.checked; said.push('per-piece'); } });
const list = new Element('list'), search = new HTMLInputElement('search', { inside: ['#pricelist-search'] }), title = new Element('title');
const document = { body: new Element('body'), documentElement: { lang: 'nl' }, addEventListener: (name, run) => { (heard[name] ??= []).push(run); },
  getElementById: (id) => page.gone?.includes(id) ? null : ids[id] ?? null,
  querySelector: (selector) => ({ '#pricelist-per-piece input': perPiece, '.lists-ready-for': page.ready ? { innerHTML: page.ready } : null, '#pricelist-search input': search, '#pricelist-suppliers [data-query]': list, '#pricelist-title h2': title,
                                  '#pricelist-suppliers .ia-item:not(.lists-add *)': rows[0], '#pricelist-asking [data-first]': { dataset: { first: page.first } },
                                  '#pricelist-note em:first-child': page.tells ? {} : null, '#pricelist-note strong ~ em': page.names ? {} : null, '#pricelist-more [data-testid="accordion-content"]': { style: { display: page.fold ? 'block' : 'none' } },
                                  '#pricelist-header-row input, #pricelist-header-row textarea': { value: page.row ?? '' },
                                  '.lists-more': page.words ? { dataset: { words: page.words, none: '["(geen)", "(none)"]' }, querySelector: () => more } : null })[selector]
    ?? (page.case && clock >= page.case.from && selector === '#review-case-list input[value="' + page.case.id + '"]' ? new Element('pricelist-case ' + page.case.id) : null),
  querySelectorAll: (selector) => selector === '#pricelist-suppliers .ia-item' ? rows
    : selector === '#pricelist-rows tbody input' ? boxes
    : selector === '#pricelist-ask fieldset' ? (page.questions ?? []).map((answers) => ({ querySelectorAll: () => answers.map((checked) => ({ checked })) }))
    : selector.startsWith('#pricelist-more-fields') ? (page.fields ?? []).map((value) => ({ type: typeof value === 'boolean' ? 'checkbox' : 'text', value, checked: value === true, closest: () => null })) : [] };
document.activeElement = document.body;
const tell = (name, event) => { for (const run of heard[name] ?? []) { run(event); if (event.stopped) return false; } return true; };
const pressed = (target, detail) => {
  const event = { target, detail, preventDefault() {}, stopPropagation() {}, stopImmediatePropagation() { this.stopped = true; } };
  if (!target.disabled && tell('click', event) && target.id.startsWith('pricelist-')) said.push(target.id);
};
const context = { document, Element, HTMLInputElement, performance: { now: () => clock }, CSS: { escape: (text) => text },
  orderSought: (text, listed) => { said.push('sought ' + text + (listed ? ' listed' : '')); },
  shownNow: (found) => Boolean(found) && !found.hidden && !(found.id === 'list-selection' && ids['pricelist-view-row'].kept['data-again']), placeOpened: (place) => { said.push('to ' + place); },
  carrierPressed: (selector) => { said.push(selector); return true; }, carrierFilled: (selector, value) => { said.push((selector + ' ' + value.replace(/^\d+ ?/, '')).trim()); return true; },
  setTimeout: (run, ms = 0) => timers.push({ run, at: clock + ms }), clearTimeout: (id) => { if (id) timers[id - 1].run = null; } };
vm.createContext(context);
vm.runInContext('(() => {' + script + '})()', context);
const view = ids['pricelist-view-row'];
for (const [what, one, value] of steps) {
  if (['ask', 'in', 'failed'].includes(what)) {
    const event = { detail: [what, one, value], preventDefault() { this.refused = true; } };
    tell('pricelist-heard', event);
    if (event.refused) said.push('refused ' + one);
  }
  if (what === 'press') { const target = one === 'more' ? more : ids['pricelist-' + one] ?? new Element(one, { inside: ['#pricelist-view-row button'], kept: { 'data-act': 'pricelist-' + one, 'data-value': value } }); tell('pointerdown', { target }); pressed(target, 1); }
  if (what === 'row') { const [down, up] = [one, value ?? one].map((name) => rows.find((row) => row.kept['data-value'] === name)); tell('pointerdown', { target: down }); pressed(up, 1); }
  if (what === 'go') tell('click', { target: new Element('go', { inside: [one, '#pricelist-view-row button'] }), detail: 1, stopPropagation() {} });
  if (what === 'act') tell('click', { target: new Element(one, { inside: ['[data-act^="files-"]'], kept: { 'data-act': one } }), detail: 1 });
  if (what === 'give') tell('change', { target: new HTMLInputElement('pricelist-' + one, { type: 'file', inside: ['#pricelist-export, #pricelist-list'] }) });
  if (what === 'tick') { const target = boxes.find((box) => box.id === 'box ' + one); target.checked = !target.checked; tell('change', { target }); }
  if (what === 'switch') tell('change', { target: new HTMLInputElement('language', { inside: ['.language-switch'] }) });
  if (what === 'type' || what === 'enter') { search.value = one; tell('input', { target: search }); }
  if (what === 'enter') tell('keydown', { target: search, key: 'Enter' });
  if (what === 'set') { for (const [id, more] of Object.entries(one)) Object.assign(id === 'list' ? list.kept : ids[id], more); if (value) Object.assign(page, value); }
  if (what === 'wait') { const until = clock + one;
    for (;;) { const due = timers.filter((timer) => timer.run && timer.at <= until).sort((a, b) => a.at - b.at)[0]; if (!due) break; const { run } = due; clock = Math.max(clock, due.at); due.run = null; run(); }
    clock = until; }
  if (what === 'look') {
    const state = Object.fromEntries(['phase', 'again', 'table', 'export', 'file', 'wait', 'old', 'picked', 'pdf', 'where', 'more', 'refused', 'said'].map((name) => [name, view.kept['data-' + name] ?? '']));
    if (state.said) state.beside = state.said;
    answers.push({ ...state, waiting: ['waits-all', 'waits'].map((id) => ids['pricelist-' + id].innerHTML ?? ''), words: more.words.textContent, ticks: boxes.filter((box) => box.checked).map((box) => box.id.slice(4)), written, focus: document.activeElement.id, steps: [1, 2, 3].map((number) => ids['pricelist-step-' + number].kept['data-state']).join(' '), said, scrolled: box.at,
                   busy: Object.keys(ids).filter((id) => ids[id].kept['aria-busy'] === 'true'), inert: Object.keys(ids).filter((id) => 'inert' in ids[id].kept) });
    [said, written] = [[], 0];
  }
}
process.stdout.write(JSON.stringify(answers));
"""


BOXES = ("KM-0401", "KM-0402", "missing:KM-0400")                     # two prices and a task that a comparison offers


def played(*steps, off=(), rows=("S04", "S05"), case=None) -> list[dict]:
    """The answers of SCRIPT_HARNESS for these steps, played on a page on which the presses named in `off` are out of use, with these
    suppliers in the list, the tick boxes of BOXES in the comparison, and a case that "Beoordelen" lists from a moment on."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    given = {"script": view_lists.JS, "steps": steps, "page": {"off": list(off), "rows": list(rows), "boxes": BOXES, "case": case, "first": json.dumps(FIRST)}}
    done = subprocess.run([node, "-e", SCRIPT_HARNESS], input=json.dumps(given), capture_output=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


FIRST = [STRINGS[language][f"pricelist_tier:{key}"].partition(".")[0].replace("*", "") for language in STRINGS for key in ("first", "first_quantity")]


def facts_of(supplier: str, stored: bool = True, stamp: str = "2026-11-20", named: bool = False) -> str:
    """The facts of a supplier as pricelist_drawn gives them to the script."""
    return json.dumps({"asked": supplier, "supplier": supplier, "stored": stored, "named": named, "stamp": stamp if stored else ""})


def chosen(supplier: str, stored: bool = True) -> list:
    """The steps from a press on a supplier of the list until its facts are in."""
    return [["row", supplier], ["wait", 30], ["ask", "supplier", supplier], ["in", "supplier"], ["in", "drawn", facts_of(supplier, stored)], ["wait", 30]]


LISTED = [["give", "list"], ["ask", "list", {"path": "lijst.xlsx"}], ["in", "list"], ["in", "ready"], ["wait", 30]]
ROWS, NO_ROWS = {"data": [["KM-0401", "0,42"]]}, {"data": [["", ""]]}
COMPARED = [*LISTED, ["press", "view"], ["in", "view", ROWS], ["wait", 30]]
TICKED = [["tick", "KM-0401"], ["tick", "missing:KM-0400"], ["in", "picked"], ["in", "picked"], ["wait", 30]]


def test_no_supplier_is_chosen_when_the_tab_opens():
    """The work then says what the three steps do and none of them is open; when the export itself names its suppliers, step 1 takes one
    without a supplier chosen. Another visit of the tab changes nothing about the supplier chosen or the step that is open."""
    opened = [["in", "mounted"], ["ask", "opened"], ["in", "opened"]]
    [none] = played(*opened, ["in", "drawn", facts_of("", False)], ["wait", 30], ["look"])
    assert (none["phase"], none["steps"], none["file"], none["wait"], none["inert"]) == ("none", "later later later", "", "", [])
    [named] = played(*opened, ["in", "drawn", facts_of("", False, named=True)], ["wait", 30], ["look"])
    assert (named["phase"], named["steps"]) == ("none", "on later later")
    [again] = played(*chosen("S04"), *COMPARED, *opened, ["in", "drawn", facts_of("S04")], ["wait", 30], ["look"])
    assert (again["phase"], again["table"], again["steps"]) == ("compare", "compare", "ok ok on")


def test_the_press_above_the_prices_that_were_put_on_the_list_leads_to_that_price_list():
    """"In Exact invoeren" above the table opens that tab with the supplier in its search and the price list of that supplier in view
    (orderSought of order_blocks_look.py)."""
    [look] = played(*chosen("S04"), *COMPARED, ["look"], ["go", '.lists-top [data-ia-go="invoeren"]'], ["look"])[1:]
    assert look["said"] == ["sought S04 listed"]


def test_the_step_that_is_open_follows_the_supplier_and_its_stored_prices():
    """A supplier without stored prices opens step 1 and one with them step 2. A step that is done opens again with its link and
    closes with "Annuleren"; a list or an export that comes in closes it too."""
    without, with_prices, first, cancelled = played(*chosen("S05", False), ["look"], *chosen("S04"), ["look"], ["press", "again:1"], ["look"], ["press", "cancel"], ["look"])
    assert (without["phase"], without["steps"]) == ("export", "on later later") and (with_prices["phase"], with_prices["steps"]) == ("list", "ok on later")
    assert (first["again"], first["steps"]) == ("1", "on later later") and (cancelled["again"], cancelled["steps"]) == ("", "ok on later")
    compared, second, listed = played(*chosen("S04"), *COMPARED, ["look"], ["press", "again:2"], ["look"], ["ask", "list", {"path": "tweede.xlsx"}], ["in", "list"],
                                      ["in", "ready"], ["wait", 30], ["look"])
    assert (compared["steps"], second["again"], second["steps"], second["table"]) == ("ok ok on", "2", "ok on later", "")
    assert (listed["again"], listed["phase"], listed["steps"]) == ("", "list", "ok on later")
    [filed] = played(*chosen("S04"), *COMPARED, ["press", "again:1"], ["press", "file-prices"], ["in", "filed"], ["in", "drawn", facts_of("S04", stamp="2026-11-21")],
                     ["wait", 30], ["look"])
    assert (filed["again"], filed["phase"], filed["table"]) == ("", "list", "") and "#pricelist-view-end" in filed["said"]


OPEN, ANSWERED = {"questions": [[False, False, False]]}, {"questions": [[False, True, False]]}
READ = [["give", "list"], ["ask", "list", {"path": "drie niveaus.xlsx"}], ["in", "list"], ["in", "ready"]]


def test_a_list_that_asks_which_price_applies_opens_step_3_before_anything_was_compared():
    """The question then stands at the top of step 3 and step 2 is done, whatever the tab said of the list there. An answer is a press on
    "Bekijken": the question stays where it is while the comparison is made, and stands above it afterwards. The questions in the page
    while a list is read are those of the list before it, so none is shown until those of this one are in."""
    read, asked, busy, done = played(*chosen("S04"), ["set", {}, OPEN], *READ, ["wait", 30], ["look"], ["in", "asked"], ["wait", 30], ["look"],
                                     ["set", {}, ANSWERED], ["ask", "view"], ["wait", 30], ["look"], ["in", "view", ROWS], ["in", "asked"], ["wait", 30], ["look"])
    assert (read["phase"], read["steps"]) == ("list", "ok on later") and (asked["phase"], asked["steps"], asked["table"]) == ("ask", "ok ok on", "")
    assert (busy["phase"], busy["steps"]) == ("ask", "ok ok on") and (done["phase"], done["table"]) == ("compare", "compare")
    # a list that asks nothing, and one whose question is answered as last time, stay at step 2, where "Bekijken" stands
    for given in ({"questions": []}, ANSWERED):
        [stays] = played(*chosen("S04"), ["set", {}, given], *READ, ["in", "asked"], ["wait", 30], ["look"])
        assert (stays["phase"], stays["steps"]) == ("list", "ok on later"), given


def test_a_question_waits_while_the_buyer_changes_a_field_of_step_2_and_stays_open_after_a_view_without_an_answer():
    """A field that is changed is not taken away under the buyer's hands: the question comes back with the next "Bekijken". A comparison
    that says only that a question is open leaves that question open, also when the row of the answer before it is still ticked."""
    first, again, column = played(*chosen("S04"), ["set", {}, OPEN], *READ, ["in", "asked"], ["wait", 30], ["press", "again:2"], ["wait", 30], ["look"], ["press", "cancel"],
                                  ["wait", 30], ["look"], ["press", "again:2"], ["ask", "column"], ["in", "column"], ["in", "asked"], ["wait", 30], ["look"])
    assert (first["again"], first["steps"], again["phase"]) == ("2", "ok on later", "ask") and (column["phase"], column["steps"]) == ("list", "ok on later")
    [viewed] = played(*chosen("S04"), ["set", {}, OPEN], *READ, ["in", "asked"], ["ask", "column"], ["in", "column"], ["press", "view"],
                      ["set", {}, {**ANSWERED, "note": NL["pricelist_tier:first"].replace("*", "")}], ["in", "view", NO_ROWS], ["wait", 30], ["look"])
    assert (viewed["phase"], viewed["table"], viewed.get("beside", "")) == ("ask", "", "")


def test_step_2_shows_a_field_only_when_the_list_asks_for_it():
    """The row of the titles and the sheet come when one of them is asked or filled; a file that no field can help (an old Excel file, one
    with a password) shows only what is wrong with it; for a pdf the fields of a spreadsheet are gone. A sentence that only tells, such as
    that a scan takes a while, is no refusal."""
    listed = [["give", "list"], ["ask", "list", {"path": "lijst.xlsx"}], ["in", "list"], ["in", "ready"], ["wait", 30], ["look"]]
    states = {name: played(*chosen("S04"), ["set", {}, page], *listed)[0] for name, page in (
        ("plain", {}), ("row", {"row": "4", "names": True, "note": "De titels staan niet in rij 1."}), ("sheet", {"names": True, "note": "Dit bestand heeft meer werkbladen."}),
        ("password", {"note": "Dit bestand heeft een wachtwoord."}), ("scan", {"note": "Dit is een scan.", "tells": True}))}
    assert {name: (state["where"], state["refused"]) for name, state in states.items()} == {
        "plain": ("", ""), "row": ("yes", ""), "sheet": ("yes", ""), "password": ("", "yes"), "scan": ("", "")}
    # what a comparison says of a field afterwards is no refusal of the list; a list refused stays so, whatever is pressed
    wrong, stays = (played(*chosen("S04"), ["set", {}, first], *listed, ["press", "view"], ["in", "view", NO_ROWS], ["set", {}, {"note": "Kies de kolom met de prijs."}], ["wait", 30], ["look"])[1]
                    for first in ({"note": ""}, {"note": "Dit bestand heeft een wachtwoord."}))
    assert (wrong["refused"], stays["refused"]) == ("", "yes")
    pdf, sheet = (played(*chosen("S04"), ["give", "list"], ["ask", "list", {"path": "x", "orig_name": name}], ["in", "list"], ["in", "ready"], ["wait", 30], ["look"])[0]["pdf"]
                  for name in ("lijst.PDF", "lijst.xlsx"))
    assert (pdf, sheet) == ("yes", "")


def test_a_notice_does_what_it_offers():
    """"Omrekenen naar een prijs per stuk" is one press: its box under "Meer keuzes" is ticked, and once the page has handled that the list
    is compared again, with step 3 open meanwhile; with the box ticked already it is compared at once, and a step that fails leaves it at
    that. The two presses about the day are the page library's own. A press that leads to a field opens step 2 again, with "Meer keuzes"
    open when the field stands there."""
    ticked, runs, back = played(*chosen("S04"), *COMPARED, ["look"], ["press", "per-piece"], ["ask", "column"], ["wait", 30], ["look"], ["in", "column"], ["ask", "view"],
                                ["wait", 30], ["look"], ["in", "ended"], ["in", "view", ROWS], ["wait", 30], ["look"])[1:]
    assert ticked["said"] == ["per-piece", "#pricelist-view-end"] and (ticked["phase"], ticked["steps"]) == ("ask", "ok ok on")
    assert runs["said"] == ["#pricelist-view"] and runs["steps"] == "ok ok on" and (back["phase"], back["table"]) == ("compare", "compare")
    [again] = played(*chosen("S04"), *COMPARED, ["press", "per-piece"], ["failed", "column"], ["press", "per-piece"], ["wait", 30], ["look"])
    assert again["said"][-2:] == ["per-piece", "#pricelist-view"]
    [day] = played(*chosen("S04"), *COMPARED, ["set", {}, {}], ["press", "day"], ["press", "remember"], ["wait", 30], ["look"])
    assert day["said"][-2:] == ["#pricelist-compare-day", "#pricelist-remember"] and day["phase"] == "compare"
    price, more = (played(*chosen("S04"), *COMPARED, ["press", f"field:{field}"], ["wait", 100], ["look"])[0] for field in ("price", "list_from"))
    assert (price["again"], price["steps"], price["more"]) == ("2", "ok on later", "") and (more["again"], more["more"]) == ("2", "yes")


def test_a_kept_list_is_ready_in_the_list_at_the_start_and_with_its_supplier():
    """A list that the buyer kept and whose first day is here: its supplier says so in the list of suppliers, in place of that it has no list
    this year; at the start of the tab a notice names each of them, at most three, and for the supplier chosen step 2 names its own. Both
    have the press that opens it, and a name is text."""
    waits = [Waiting("2026-12-20T10:00:00", name, "lijst 2027.xlsx", "2027-01-01", "ab", "copy", None) for name in ("S04", MARKED, "S05", "S06")]
    drawn = lists_view.suppliers_html({"S04": 1, "S08": 8}, ["S01"], ["S04", "S08"], 2027, "", "", [one.supplier for one in waits])
    assert f'<span class="lists-ready">{both("pricelist_list_ready")}</span>' in drawn and drawn.count("lists-late") == 1 and drawn.count("lists-ready") == 1
    start = lists_view.title_html("", waits)
    assert start.count('data-act="pricelist-open"') == 3 and 'data-value="S04"' in start and "S06" not in start and MARKED not in start
    assert "S04: de lijst die vanaf 01-01-2027 geldt, staat klaar." in start and '<div class="lists-ready-for" hidden>' in start
    own = lists_view.title_html("S05", waits)
    assert own.count('data-act="pricelist-open"') == 1 and "De lijst die vanaf 01-01-2027 geldt, staat klaar." in own and "lijst 2027.xlsx" in own
    assert "lists-ready" not in lists_view.title_html("S08", waits) and "lists-ready" not in lists_view.title_html("", [])


def test_a_kept_list_opens_with_one_press_for_any_supplier():
    """The script puts the notice where it belongs: at the start of the tab, or in step 2 of the supplier chosen. "Openen" chooses the supplier
    of that list first, as a press in the list does, and then presses the page library's own button, once; for the supplier that is chosen
    already it presses at once. Another supplier pressed meanwhile takes its place."""
    start = [["set", {}, {"ready": "S05 klaar"}], ["in", "mounted"], ["ask", "opened"], ["in", "opened"], ["in", "drawn", facts_of("", False)], ["wait", 30]]
    comes = [["ask", "supplier", "S05"], ["in", "supplier"], ["in", "drawn", facts_of("S05")], ["wait", 30]]
    none, asked, opened = played(*start, ["look"], ["press", "open", "S05"], ["wait", 30], ["look"], *comes, ["look"])
    assert none["waiting"] == ["S05 klaar", ""] and [text for text in asked["said"] if "S05" in text] == ["#pricelist-pick S05"]
    assert "#pricelist-open-waiting" not in asked["said"] and opened["said"].count("#pricelist-open-waiting") == 1 and opened["waiting"] == ["", "S05 klaar"]
    [own] = played(*chosen("S05"), ["press", "open", "S05"], ["wait", 30], ["look"])
    assert own["said"][-1] == "#pricelist-open-waiting" and "#pricelist-pick S05" in own["said"]
    [other] = played(*start, ["press", "open", "S05"], ["row", "S04"], *comes, ["ask", "supplier", "S04"], ["in", "supplier"], ["in", "drawn", facts_of("S04")], ["wait", 30], ["look"])
    assert "#pricelist-open-waiting" not in other["said"]


def test_the_link_meer_keuzes_opens_its_fields_and_says_how_many_are_filled():
    """The fields that a list seldom needs stand behind one link, closed again for another list. The link says how many of them hold a
    value, so that no choice counts unseen; the empty choice of a column is none."""
    words = {language: {"none": strings["pricelist_more"], "one": strings["pricelist_filled_one"], "many": strings["pricelist_filled_many"]} for language, strings in STRINGS.items()}
    given = {"words": json.dumps(words), "fields": ["(geen)", "", "(none)", False]}
    shut, opened, two, one, another = played(
        *chosen("S04"), ["set", {}, given], *LISTED, ["look"], ["press", "more"], ["wait", 30], ["look"], ["set", {}, {"fields": ["Aantal", "100", "", False]}], ["in", "column"],
        ["wait", 30], ["look"], ["set", {}, {"fields": ["(geen)", "", "", True]}], ["in", "column"], ["wait", 30], ["look"], *READ, ["wait", 30], ["look"])
    assert (shut["more"], shut["words"], opened["more"], two["more"], another["more"]) == ("", NL["pricelist_more"], "yes", "yes", "")
    assert (two["words"], one["words"]) == (NL["pricelist_filled_many"].format(n=2), NL["pricelist_filled_one"])


def test_the_script_writes_only_what_is_another_state():
    """The page has watchers that see each attribute that is written, so what stands there already is not written again."""
    first, same = played(*chosen("S04"), ["look"], ["in", "drawn", facts_of("S04")], ["wait", 30], ["look"])
    assert first["written"] and not same["written"] and same["steps"] == first["steps"] == "ok on later"


NEWER = {"another list": ([["ask", "list", {"path": "tweede.xlsx"}], ["in", "list"], ["in", "ready"]], "list"),
         "the list taken out": ([["ask", "list", None], ["in", "list"], ["in", "ready"]], "list"),
         "a column": ([["ask", "column"], ["in", "column"]], "list"),
         "another supplier": (chosen("S05", False), "export"),
         "a new export": ([["press", "file-prices"], ["in", "filed"], ["in", "drawn", facts_of("S04", stamp="2026-11-21")]], "list")}


@pytest.mark.parametrize("newer", NEWER)
def test_a_comparison_is_shown_only_while_nothing_newer_was_pressed(newer):
    """What the buyer did last decides, whatever order the answers come in. "Bekijken" is slow and something newer is done meanwhile: the
    comparison that comes in is taken away and the step of the newer press stays. The other way round, a comparison that stands goes with
    the newer press at once. Either way the page is ready for the next press."""
    steps, phase = NEWER[newer]
    newest, late = played(*chosen("S04"), *LISTED, ["press", "view"], *steps, ["wait", 30], ["look"], ["in", "view", ROWS], ["wait", 30], ["look"])
    assert (newest["phase"], newest["table"]) == (phase, "") and (late["phase"], late["table"], late["steps"]) == (phase, "", newest["steps"])
    assert "#pricelist-view-end" in late["said"] and late["old"] == "yes"
    shown, gone, rested = played(*chosen("S04"), *COMPARED, ["look"], *steps, ["wait", 30], ["look"], ["in", "ended"], ["wait", 30], ["look"])
    assert shown["table"] == "compare" and (gone["phase"], gone["table"]) == (phase, "") and (rested["old"], rested["busy"], rested["inert"]) == ("", [], [])


def test_an_answer_stands_only_with_what_it_is_about():
    """What the tab said of an export goes once another export is given, and comes with the answer about that one. The sentence of the
    comparison, or of a price list, is out of sight while a step is opened again. A column changed there ends the comparison, so the
    second step is then the open one as it always is, without "Annuleren", since there is nothing to go back to."""
    given, filed = played(*chosen("S05", False), ["ask", "export", {"path": "nieuw.xlsx"}], ["wait", 30], ["look"], ["press", "file-prices"], ["ask", "export", None],
                          ["in", "filed"], ["wait", 30], ["look"])
    assert (given["export"], filed["export"]) == ("yes", "")
    [late] = played(*chosen("S05", False), ["give", "export"], *chosen("S04", False), ["ask", "export", {"path": "van S05.xlsx"}], ["wait", 30], ["look"])
    assert late["export"] == "" and late["said"][-1] == "refused export"
    opened, column = played(*chosen("S04"), *COMPARED, ["press", "again:2"], ["wait", 30], ["look"], ["ask", "column"], ["in", "column"], ["wait", 30], ["look"])
    assert (opened["again"], opened["phase"]) == ("2", "compare") and (column["again"], column["phase"], column["steps"]) == ("", "list", "ok on later")
    [first] = played(*chosen("S04"), *COMPARED, ["press", "again:1"], ["ask", "column"], ["in", "column"], ["wait", 30], ["look"])
    assert (first["again"], first["steps"]) == ("1", "on later later")


def test_the_page_says_that_a_list_is_being_read():
    """Reading a price list may take minutes, a pdf by the AI service above all. While a list is read, for its columns or for a
    comparison, the press of its step is marked as busy, and the sentence beside it, which the page library would write in English, shows
    (the style rules, after a moment, so that a quick answer shows nothing). A list that is taken out is not read."""
    reading, read, out, comparing = played(*chosen("S04"), ["give", "list"], ["ask", "list", {"path": "lijst.pdf"}], ["wait", 30], ["look"], ["in", "list"], ["in", "ready"], ["wait", 30],
                                           ["look"], ["ask", "list", None], ["wait", 30], ["look"], ["in", "list"], ["in", "ready"], *LISTED, ["press", "view"], ["wait", 30], ["look"])
    assert [one["busy"] for one in (reading, read, out, comparing)] == [["pricelist-view"], [], [], ["pricelist-view"]]
    for step in ("export", "list", "compare"):
        assert f'<p class="ia-both lists-busy">{both(f"pricelist_busy:{step}")}</p>' in lists_view.beside_press_html(step), step
    assert 'data-act="pricelist-cancel"' in lists_view.beside_press_html("list") and "data-act" not in lists_view.beside_press_html("compare")
    assert '.lists-busy { visibility: hidden;' in view_lists.CSS


def test_a_supplier_that_goes_to_the_other_group_of_the_list_stays_in_sight():
    """An export that is filed brings its supplier to the group at the top. The list scrolls inside itself: it follows the supplier
    chosen, with what stands right above it, and stays where the buyer has it at any other drawing. In a low window, where the list has
    no room for two rows, the row itself is the one that is whole."""
    names = [f"S{number:02}" for number in range(1, 41)]
    filed = [["press", "file-prices"], ["set", {}, {"tops": {"S30": 24}}], ["in", "filed"], ["in", "drawn", facts_of("S30")], ["wait", 30], ["look"]]
    again = [["set", {"box": {"scrollTop": 100}}], ["in", "drawn", facts_of("S30")], ["wait", 30], ["look"]]
    looks = played(*chosen("S30", False), ["look"], *filed, *again, rows=names)
    assert [one["scrolled"] for one in looks] == [480, 0, 100]
    low = played(["set", {}, {"tall": 30}], *chosen("S30", False), ["look"], *filed, rows=names)
    assert [one["scrolled"] for one in low] == [690, 18]               # 24 px of the row in the 30 that are in sight


def test_a_second_press_while_the_first_one_runs_changes_nothing():
    """Two quick presses on "Bekijken" are one: the page library does nothing with the second one, and the script does not take the
    first answer for an old one. When a handler gives up, the press is free again and the page stays with the step of before."""
    twice, shown = played(*chosen("S04"), *LISTED, ["press", "view"], ["press", "view"], ["wait", 0], ["look"], ["in", "view", ROWS], ["wait", 30], ["look"])
    assert twice["busy"] == ["pricelist-view"] and (shown["phase"], shown["busy"]) == ("compare", [])
    gave_up, shown = played(*chosen("S04"), *LISTED, ["press", "view"], ["failed", "view"], ["wait", 30], ["look"], ["press", "view"], ["in", "view", ROWS], ["wait", 30], ["look"])
    assert (gave_up["phase"], gave_up["busy"]) == ("list", []) and shown["phase"] == "compare"
    [nothing] = played(*chosen("S04"), *LISTED, ["press", "view"], ["in", "view", NO_ROWS], ["wait", 30], ["look"])
    assert (nothing["phase"], nothing["table"], nothing["steps"]) == ("list", "", "ok on later")          # the sentence of why stands under step 2


@pytest.mark.parametrize("field", ["export", "list"])
def test_a_file_never_goes_with_another_supplier_than_the_one_it_was_given_for(field):
    """An export or a price list belongs to the supplier that was chosen when the buyer gave it. The file is still on its way to the page
    when he presses another supplier: it is taken out again when it lands, before and after that supplier is in the field, and another
    supplier empties both fields, if one of them holds a file. A file for the supplier still chosen stays."""
    file, other = ["ask", field, {"path": "S04.xlsx"}], [["row", "S05"], ["wait", 30], ["ask", "supplier", "S05"]]
    [late] = played(*chosen("S04"), ["give", field], *other, ["in", "supplier"], ["in", "drawn", facts_of("S05")], ["wait", 30], file, ["look"])
    assert late["said"][-1] == f"refused {field}" and "refused supplier" not in late["said"] and (late["file"], late["export"]) == ("", "")
    [between] = played(*chosen("S04"), ["give", field], ["press", "remove"], ["row", "S05"], ["wait", 30], file, ["look"])      # S05 waits for the answer about S04
    assert between["said"][-1] == f"refused {field}" and between["wait"] == "yes" and not any("S05" in one for one in between["said"])
    [first] = played(*chosen("S04"), ["give", field], file, *other, ["look"])
    assert first["said"][-1] == "refused supplier" and f"refused {field}" not in first["said"]
    _, kept = played(*chosen("S04"), ["look"], ["give", field], file, ["wait", 30], ["look"])
    assert kept["said"] == []


def test_nothing_of_the_supplier_before_it_can_be_used_from_the_moment_another_one_is_in_the_field():
    """The steps take no press and no file as soon as the supplier's field changes, also when the page changed it itself (a removal
    leaves no supplier), and they do again once the facts of that supplier are in."""
    at_once, later = played(*chosen("S04"), ["ask", "supplier", None], ["look"], ["in", "supplier"], ["in", "drawn", facts_of("", False)], ["wait", 30], ["look"])
    assert (at_once["wait"], at_once["inert"]) == ("yes", ["pricelist-body"]) and (later["wait"], later["inert"], later["phase"]) == ("", [], "none")


def test_another_supplier_waits_for_an_answer_that_could_put_the_old_one_back():
    """A press that changes the supplier's field itself ("Inkoopprijzen opnemen", "Ja, weghalen") is still being answered when the buyer
    presses another supplier: that one is marked at once and goes into the field behind the answer. Of several suppliers pressed the last
    one counts, and the page shows its steps only once its own facts are in."""
    held, sent, early, shown = played(*chosen("S04"), ["press", "file-prices"], ["row", "S05"], ["wait", 200], ["look"], ["in", "filed"], ["wait", 30], ["look"],
                                      ["ask", "supplier", "S05"], ["in", "supplier"], ["in", "drawn", facts_of("S04")], ["wait", 30], ["look"],
                                      ["in", "drawn", facts_of("S05", False)], ["wait", 30], ["look"])
    assert held["said"][-1] == "pricelist-file-prices" and (held["wait"], held["inert"]) == ("yes", ["pricelist-body"])
    assert "#pricelist-pick S05" in sent["said"] and (early["wait"], early["phase"]) == ("yes", "list")
    assert (shown["wait"], shown["phase"], shown["inert"]) == ("", "export", [])
    [last] = played(*chosen("S04"), ["press", "remove"], ["row", "S05"], ["row", "S06"], ["in", "remove"], ["wait", 30], ["look"], rows=("S04", "S05", "S06"))
    assert [one for one in last["said"] if one.startswith("#pricelist-pick")] == ["#pricelist-pick S04", "#pricelist-pick S06"]


def test_the_script_asks_for_a_new_drawing_after_all_that_can_change_the_list():
    """The list of suppliers and the facts of the one chosen are asked for when the tab is opened, once its content is on the page,
    for another supplier, for each character of the search, after an export was stored and after a carry-out. Facts that were drawn for
    the load of the page and come in late never stand in for those of the supplier chosen since."""
    asks = ["#pricelist-pulse"]
    opened, mounted = played(["ask", "opened"], ["look"], ["in", "opened"], ["in", "loaded", facts_of("", False)], ["wait", 30], ["in", "mounted"], ["look"])
    assert opened["said"] == mounted["said"] == asks
    supplier, typed, filed = played(["ask", "supplier", "S04"], ["look"], ["in", "supplier"], ["in", "drawn", facts_of("S04")], ["wait", 30], ["type", "s0"], ["look"],
                                    ["press", "file-prices"], ["in", "filed"], ["look"])
    assert supplier["said"] == asks and typed["said"] == asks and filed["said"] == ["pricelist-file-prices", *asks]
    late, right = played(*chosen("S04")[:3], ["in", "supplier"], ["look"], ["in", "loaded", facts_of("", False)], ["wait", 30], ["look"])
    assert right["wait"] == "yes" and right["said"] == asks


def test_a_supplier_is_the_one_that_the_buyer_saw_and_enter_takes_the_one_found():
    """The list may be drawn anew between the pointer going down on a supplier and its click: the one under the pointer counts, and none
    when it is no longer in the list. Enter in the search takes the supplier that the list offers for exactly what was typed, once
    that list is in; when it holds more than one, the focus goes to the first of them, not to the press that adds what was typed."""
    [other] = played(["row", "S04", "S05"], ["wait", 30], ["look"])
    assert other["said"] == ["#pricelist-pick S04"]
    waits, found = played(["enter", "s05"], ["in", "drawn", facts_of("", False)], ["look"], ["set", {"list": {"data-query": "s05", "data-enter": "S05"}}],
                          ["in", "drawn", facts_of("", False)], ["wait", 30], ["look"])
    assert waits["said"] == ["#pricelist-pulse"] and found["said"] == ["#pricelist-search", "#pricelist-pick S05"]
    [many] = played(["enter", "s0"], ["set", {"list": {"data-query": "s0", "data-enter": ""}}], ["in", "drawn", facts_of("", False)], ["wait", 30], ["look"])
    assert (many["said"], many["focus"]) == (["#pricelist-pulse"], "row S04")


def test_the_case_of_a_file_opens_in_beoordelen():
    """The link of "Laatst verwerkt" goes to "Beoordelen" and presses the case there, as soon as that tab lists it."""
    [opened] = played(["act", "files-case:250108_v1"], ["wait", 1000], ["look"], case={"id": "250108_v1", "from": 450})
    assert opened["said"] == ["to beoordelen", "pricelist-case 250108_v1"]
    [refreshed] = played(["act", "files-refresh"], ["look"])
    assert refreshed["said"] == ["#files-refresh"]


def test_instellen_of_the_notice_is_the_page_librarys_own_button():
    """"Instellen" of the drawn notice presses the button out of sight, whose handler opens the page of the columns."""
    [pressed] = played(["press", "setup"], ["look"])
    assert pressed["said"] == ["#pricelist-setup"]


def test_a_press_waits_for_the_answer_about_the_file_that_the_buyer_sees():
    """A list taken out and another one given while the first change is still being read: the page library keeps the second change back
    and asks the server again behind the first answer. The first answer is not the one about the list on the page, so "Bekijken", pressed
    in the meantime, waits for the second one; else that one would take the new comparison away again."""
    second = ["ask", "list", {"path": "tweede.xlsx"}]
    looks = played(*chosen("S04"), *LISTED, ["look"], ["ask", "list", None], second, ["press", "view"], ["look"],
                   ["in", "list"], second, ["in", "ready"], ["wait", 200], ["look"], ["in", "list"], ["wait", 200], ["look"], ["in", "ready"], ["wait", 30], ["look"],
                   ["in", "view", ROWS], ["wait", 30], ["look"])
    ready, pressed, first, answer, active, shown = looks
    assert (ready["phase"], ready["steps"], ready["file"], ready["busy"]) == ("list", "ok on later", "yes", [])
    assert pressed["said"] == [] and pressed["busy"] == ["pricelist-view"]
    assert (first["said"], first["busy"]) == ([], ["pricelist-view"]) == (answer["said"], answer["busy"])
    assert active["said"] == ["pricelist-view"] and active["phase"] == "list"
    assert (shown["phase"], shown["table"], shown["steps"], shown["busy"]) == ("compare", "compare", "ok ok on", [])


def test_a_press_waits_also_when_the_second_question_is_heard_before_the_first_answer():
    """The same two changes with the two messages the other way round: the page library asks again before the script has heard that the
    first answer is in. The press still waits for the second answer, and for no third one."""
    second = ["ask", "list", {"path": "tweede.xlsx"}]
    _, first, answer = played(*chosen("S04"), *LISTED, ["look"], ["ask", "list", None], second, ["press", "view"], second, ["in", "list"], ["in", "ready"], ["wait", 200],
                              ["look"], ["in", "list"], ["in", "ready"], ["wait", 30], ["look"])
    assert (first["said"], first["busy"]) == ([], ["pricelist-view"]) and answer["said"] == ["pricelist-view"]


def test_a_press_waits_until_bekijken_is_active_for_the_last_list():
    """"Bekijken" becomes active behind each answer about the list (pricelist_view_ready). When that step still runs for the list that was
    taken out, the page library asks it once more for the new one: the press waits for that answer too, since the button is out of use
    until then."""
    second = ["ask", "list", {"path": "tweede.xlsx"}]
    early, late = played(*chosen("S04"), ["give", "list"], ["ask", "list", {"path": "lijst.xlsx"}], ["in", "list"], ["ask", "list", None], ["in", "list"],
                         ["give", "list"], second, ["press", "view"], ["in", "list"], ["set", {"pricelist-view": {"disabled": True}}], ["in", "ready"],
                         ["wait", 200], ["look"], ["set", {"pricelist-view": {"disabled": False}}], ["in", "ready"], ["wait", 30], ["look"])[-2:]
    assert "pricelist-view" not in early["said"] and early["busy"] == ["pricelist-view"] and late["said"] == ["pricelist-view"]


DONE = json.dumps({"rows": True, "same": True})


@pytest.mark.parametrize("newer", [["ask", "list", None], ["ask", "list", {"path": "tweede.xlsx"}], ["ask", "column"]], ids=["taken out", "another list", "a column"])
def test_a_finished_comparison_is_not_shown_for_a_newer_list_or_column(newer):
    """"Op de lijst In Exact invoeren zetten" runs while the buyer opens step 2 again and takes the list out, gives another one or
    changes a column: the prices are on the list, but the table that comes in belongs to what was there before, so the page takes it
    away and stays with step 2."""
    shown, done = played(*chosen("S04"), *COMPARED, ["look"], ["press", "carry-out"], ["press", "again:2"], newer, ["in", newer[1]], ["in", "ready"],
                         ["in", "carried", DONE], ["wait", 30], ["look"])
    assert (shown["phase"], shown["table"]) == ("compare", "compare")
    assert (done["phase"], done["table"], done["steps"], done["old"]) == ("list", "", "ok on later", "yes") and "#pricelist-view-end" in done["said"]


def test_a_finished_comparison_stays_with_its_three_steps_done():
    """Without a newer press the comparison stays on the page after "Op de lijst In Exact invoeren zetten", with the three steps
    done, and the page draws the supplier's facts again. When the press found something else than the view, or failed, the page
    goes back to step 2, where the sentence of the press stands."""
    [done] = played(*chosen("S04"), *COMPARED, ["press", "carry-out"], ["in", "carried", DONE], ["wait", 30], ["look"])
    assert (done["phase"], done["table"], done["steps"]) == ("done", "done", "ok ok ok") and "#pricelist-pulse" in done["said"]
    [refused] = played(*chosen("S04"), *COMPARED, ["press", "carry-out"], ["in", "carried", json.dumps({"rows": True, "same": False})], ["wait", 30], ["look"])
    assert (refused["phase"], refused["table"], refused["steps"]) == ("list", "", "ok on later")


def test_a_tick_goes_to_the_server_as_all_that_is_ticked():
    """Each tick sends all ticks, so that of many quick ones the last tells the server the whole; until it answers the approval waits, and
    the rows do not. What is ticked decides whether the approval shows: for a price, not for a task. The choices of a new comparison
    come in empty, and the ticks with them, except one that the buyer set before they were in: that one is sent again."""
    [sent, answered, task, none] = played(*chosen("S04"), *COMPARED, ["look"], ["tick", "KM-0401"], ["tick", "missing:KM-0400"], ["look"], ["in", "picked"], ["in", "picked"], ["wait", 30],
                                          ["look"], ["tick", "KM-0401"], ["in", "picked"], ["wait", 30], ["look"], ["in", "choices"], ["wait", 30], ["look"])[1:]
    whole = [json.loads(one.removeprefix("#pricelist-picked ")) for one in sent["said"]]
    assert [(one["prices"], one["tasks"]) for one in whole] == [(["KM-0401"], []), (["KM-0401"], ["missing:KM-0400"])] and whole[0]["turn"] != whole[1]["turn"]
    assert (sent["inert"], sent["picked"], answered["inert"], answered["ticks"]) == (["list-selection"], "prices", [], ["KM-0401", "missing:KM-0400"])
    assert (task["picked"], task["ticks"]) == ("tasks", ["missing:KM-0400"]) and (none["picked"], none["ticks"], none["said"]) == ("", [], [])
    [early] = played(*chosen("S04"), *COMPARED, ["tick", "KM-0402"], ["in", "choices"], ["wait", 30], ["look"])
    assert early["ticks"] == ["KM-0402"] and [json.loads(one.split(" ", 1)[1])["prices"] for one in early["said"][-2:]] == [["KM-0402"]] * 2


def test_the_language_switch_makes_the_comparison_again_with_the_same_ticks():
    """The page empties a comparison at the language switch, since its sentences are in one language: the script has it made again at
    once, and gives back the ticks that the buyer had set, also when he had opened step 2 again. Until those are back nothing can be
    ticked, so that no tick of the buyer is lost, and without a tick there is nothing to give back."""
    switched = [["switch"], ["in", "language"], ["wait", 30], ["look"], ["in", "view", ROWS], ["in", "choices"], ["wait", 30], ["look"], ["in", "ticked"], ["wait", 30], ["look"]]
    _, again, back, done = played(*chosen("S04"), *COMPARED, *TICKED, ["look"], *switched)
    assert (again["said"], again["phase"], again["busy"]) == (["pricelist-view"], "compare", ["pricelist-view"])
    [given] = back["said"]
    assert given.startswith("#pricelist-ticked ") and json.loads(given.split(" ", 1)[1]) | {"turn": 0} == {"prices": ["KM-0401"], "tasks": ["missing:KM-0400"], "turn": 0}
    assert (back["phase"], back["inert"], done["inert"], done["ticks"]) == ("compare", ["list-selection", "pricelist-rows"], [], ["KM-0401", "missing:KM-0400"])
    _, again, back, done = played(*chosen("S04"), *COMPARED, ["look"], *switched)
    assert again["said"] == ["pricelist-view"] and (back["said"], back["inert"], back["phase"]) == ([], [], "compare")
    _, again, back, done = played(*chosen("S04"), *COMPARED, *TICKED, ["press", "again:2"], ["look"], *switched)
    assert (again["again"], back["again"], back["phase"], back["table"]) == ("2", "2", "compare", "") and back["said"] == [given]
    # the choices of the comparison before the switch come in right after it: they are not yet those of the new one
    _, again, back, done = played(*chosen("S04"), *COMPARED, *TICKED, ["look"], ["switch"], ["in", "choices"], *switched[1:])
    assert again["said"] == ["pricelist-view"] and back["said"][0].startswith("#pricelist-ticked ")
    # nor are those of the emptied one, which come in behind the answer of the new one: with nothing to choose, they are not in the page
    _, late, back = played(*chosen("S04"), *COMPARED, *TICKED, ["look"], *switched[:3], ["in", "view", ROWS], ["set", {}, {"gone": ["list-selection"]}], ["in", "choices"], ["wait", 30], ["look"],
                           ["set", {}, {"gone": []}], ["in", "choices"], ["wait", 30], ["look"])
    assert late["said"] == ["pricelist-view"] and back["said"] == [given]
    # a second switch while the ticks are on their way back: they come back in the comparison after that one
    [first, second] = played(*chosen("S04"), *COMPARED, *TICKED, *switched[:3], ["in", "view", ROWS], ["in", "choices"], ["wait", 30], ["look"], ["switch"],
                             ["in", "ticked"], ["in", "language"], ["wait", 30], ["in", "view", ROWS], ["in", "choices"], ["wait", 30], ["look"])
    assert first["said"][-1] == given and [one.split(" ")[0] for one in second["said"]] == ["pricelist-view", "#pricelist-ticked"]
    assert json.loads(second["said"][-1].split(" ", 1)[1])["prices"] == ["KM-0401"]
    # the page library goes through all handlers of a switch one by one, so that of three quick switches each may have its own answer: a
    # comparison that such a late one empties is made again as well, with the ticks as they are by then
    [_, late, whole] = played(*chosen("S04"), *COMPARED, *TICKED, *switched, ["in", "language"], ["wait", 30], ["look"], ["in", "view", ROWS], ["in", "choices"], ["wait", 30],
                              ["look"])[-3:]
    assert (late["said"], late["phase"]) == (["pricelist-view"], "compare") and whole["said"][0].startswith("#pricelist-ticked ")


def test_a_comparison_that_is_not_made_again_goes_at_the_language_switch():
    """The table of a pdf is not read again by itself in the other language, since a reading may be a paid request, and what was put on
    the list is not put there twice. The server empties both, which may take a moment: from the switch on step 2 is open, without the
    sentence in the old language, and "Bekijken" compares when the buyer asks for it."""
    switched = [["switch"], ["wait", 30], ["look"], ["in", "language"], ["wait", 30], ["look"]]
    pdf = [["set", {}, {"gone": ["pricelist-columns-row"]}], *chosen("S04"), *COMPARED]
    for before in (pdf, [*chosen("S04"), *COMPARED, ["press", "carry-out"], ["in", "carried", DONE], ["wait", 30]]):
        shown, at_once, answered = played(*before, ["look"], *switched)
        assert shown["table"] in ("compare", "done") and shown["old"] == ""
        assert (at_once["phase"], at_once["table"], at_once["steps"], at_once["old"], at_once["said"]) == ("list", "", "ok on later", "yes", [])
        assert (answered["phase"], answered["table"], answered["old"], answered["said"]) == ("list", "", "", [])
    [again] = played(*pdf, ["press", "again:2"], ["switch"], ["wait", 30], ["look"])                 # there is no comparison left to go back to
    assert (again["again"], again["phase"], again["steps"]) == ("", "list", "ok on later")
    # one that is being read at the switch is shown when it is in, in the language of its press
    [read] = played(["set", {}, {"gone": ["pricelist-columns-row"]}], *chosen("S04"), *LISTED, ["press", "view"], ["switch"], ["in", "language"], ["wait", 30], ["in", "view", ROWS], ["wait", 30], ["look"])
    assert (read["phase"], read["table"]) == ("compare", "compare")


def test_a_press_after_a_language_switch_does_not_take_the_place_of_the_comparison():
    """The comparison in the new language waits for the answers that are on their way, and so does a press of the buyer in that moment:
    both go on, the comparison first. A press on "Bekijken" is the comparison itself, made once, and another list, another column or
    another supplier leaves none to be made again."""
    early = [*chosen("S04"), *COMPARED, ["ask", "opened"], ["look"], ["switch"], ["in", "language"], ["wait", 30]]
    _, waits, both_gone = played(*early, ["press", "remove"], ["look"], ["in", "opened"], ["wait", 30], ["look"])
    assert (waits["said"], waits["busy"], both_gone["said"]) == ([], ["pricelist-remove", "pricelist-view"], ["pricelist-view", "pricelist-remove"])
    _, once = played(*early, ["press", "again:2"], ["press", "view"], ["in", "opened"], ["wait", 30], ["look"])
    assert once["said"] == ["pricelist-view"]
    for newer in ([["ask", "list", None], ["in", "list"], ["in", "ready"]], [["ask", "column"], ["in", "column"], ["in", "ended"]], chosen("S05")):
        _, after = played(*early, *newer, ["in", "opened"], ["wait", 30], ["look"])
        assert "pricelist-view" not in after["said"] and (after["phase"], after["busy"]) == ("list", []), newer


# --- the comparison as the page draws it ---

def view_of(**more) -> dict:
    """What a full comparison keeps of its rows (price_review.inspect_list), for the table of TABLE."""
    def row(group, pick="", task="", place="", advisory=False):
        return dict(group=group, pick=pick, task=task, place=place, advisory=advisory)
    rows = [row("up", pick="KM-1", place="rij 4"), row("up", place="rij 6"), row("same", place="rij 5"), row("new", task="aa11", place="rij 7", advisory=True),
            row("new", place="rij 8"), row("absent", task="bb22")]
    return {"rows": rows, "notices": [], "facts": ["Gelezen op deze pc, zonder AI."], "cols": {"price": "Netto"}, "start": "", "discount_ask": False} | more


TABLE = {"headers": ["Artikel / leverancier", "Exact", "Prijslijst", "Verschil (bedrag en %)", "Uitkomst"],
         "data": [["KM-1", "0,68 EUR", "0,70", "+0,02 EUR (+2,94%)", "↑ Hoger · rij 4"],
                  ["KM-2 <b>", "2,85 EUR", "28,50", "+25,65 EUR (+900,00%)", "↑ Hoger · Controleer leverancier, prijs of eerdere keuze · rij 6"],
                  ["KM-3", "0,42 EUR", "0,42", "0,00 EUR", "Gelijk · rij 5"], ["KM-4", "", "0,39", "", "Niet in Exact-export · rij 7"],
                  ["KM-5", "", "0,39", "", "Niet in Exact-export · rij 8"], ["KM-6", "1,95 EUR", "", "", "Niet op prijslijst"]]}


def drawn_rows(drawn: str) -> list[tuple[str, str, str]]:
    """The group, the words and what the tick box chooses of each row of a drawn comparison."""
    found = re.findall(r'<tr data-group="(\w*)">(.*?)</tr>', drawn)
    return [(group, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r'<td class="ia-enter-box">.*?</td>', "", row))).strip(),
             "".join(re.findall(r'data-(?:pick|task)="[^"]*"', row))) for group, row in found]


def test_each_row_that_can_go_on_the_list_has_its_own_tick_box():
    """A price to be changed and a task have a tick box that says what it chooses; a row that the buyer must check, one that is equal and one
    that is on the list already have none, and the last one says so. What is to be known of a row stands under its outcome, its place in
    the list in a column of its own, and what comes from a file is text."""
    drawn = lists_view.compared_html(TABLE, lists_view.view_rows(view_of()), "nl")
    assert drawn_rows(drawn) == [
        ("price", "KM-1 0,68 EUR 0,70 +0,02 EUR (+2,94%) ↑ Hoger rij 4", 'data-pick="KM-1"'),
        ("price", "KM-2 &lt;b&gt; 2,85 EUR 28,50 +25,65 EUR (+900,00%) ↑ Hoger Controleer leverancier, prijs of eerdere keuze rij 6", ""),
        ("new", "KM-4 0,39 Niet in Exact-export adviesprijs rij 7", 'data-task="aa11"'), ("new", "KM-5 0,39 Niet in Exact-export Staat al op de lijst rij 8", ""),
        ("absent", "KM-6 1,95 EUR Niet op prijslijst", 'data-task="bb22"'), ("same", "KM-3 0,42 EUR 0,42 0,00 EUR Gelijk rij 5", "")]      # in the order of the presses
    assert re.findall(r'<th[^>]*>(.*?)</th>', drawn)[1:] == [*TABLE["headers"], "Plaats"]
    assert '<span class="ia-sr">KM-1 kiezen: ↑ Hoger</span>' in drawn and '<span class="ia-sr">Alles wat u ziet kiezen</span>' in drawn
    shows = re.findall(r'data-act="pricelist-show:(\w+)" aria-pressed="(\w+)">([^<]+) <b>(\d+)</b>', drawn)
    assert shows == [("all", "true", "Alles", "6"), ("price", "false", "Prijsverschil", "2"), ("new", "false", "Niet in Exact", "2"),
                     ("absent", "false", "Niet op de prijslijst", "1"), ("same", "false", "Gelijk", "1")]      # no press for a group without a row


def test_what_is_to_be_known_of_a_comparison_stands_above_its_table():
    """The warnings stand in one notice, a line each; the facts, how the list was read among them, are one small line. A row without an item code is a
    row of the table (package P32), so that no line counts it. After the press the same rows stand there without their tick boxes and without those lines."""
    about = lists_view.view_rows(view_of(notices=["Wisselkoersen **niet** beschikbaar."]))
    drawn = lists_view.compared_html(TABLE, about, "nl")
    assert "<li><p>Wisselkoersen <b>niet</b> beschikbaar.</p></li>" in drawn and drawn.count("ia-notice") == 1 and ' data-said data-column="kolom Netto">' in drawn
    assert '<p class="lists-facts">Gelezen op deze pc, zonder AI. ' in drawn
    done = lists_view.compared_html(TABLE, about, "nl", done=True)
    assert "<input" not in done and "ia-notice" not in done and "lists-facts" not in done and 'data-ia-go="invoeren"' in done and [row[:2] for row in drawn_rows(done)] == [
        (group, words.replace(" adviesprijs", "").replace(" Staat al op de lijst", "")) for group, words, _ in drawn_rows(drawn)]
    assert re.search(r'<div class="lists-top">(?:(?!</div><div).)*<button[^>]* data-ia-go="invoeren"', done) and lists_view.compared_html({"headers": ["", ""], "data": [["", ""]]}, None, "nl") == ""
    unknown = lists_view.compared_html(TABLE, None, "nl", done=True)                        # nothing is known of the rows: the table alone
    assert "data-act" not in unknown and "<input" not in unknown and unknown.count("<tr data-group") == 6
    assert "pricelist-show:all" not in lists_view.compared_html(TABLE, lists_view.view_rows(view_of(rows=[])), "nl")      # nor is it when the rows are not those


def test_no_text_of_the_two_tabs_is_written_twice():
    """A text written twice under one key is silently the last one: a wrong day at one field was told as that of another one."""
    source = Path(i18n.__file__).read_text(encoding="utf-8")
    keys = re.findall(r"""^\s*(?:PRICES_(?:NL|EN)\[)?["']((?:pricelist|files)_[^"']+)["'](?:\]\s*=|:)""", source, re.M)
    assert len(keys) > 400 and {key for key, count in Counter(keys).items() if count != 2} == set()


def notices_of(drawn: str) -> list[tuple[str, bool, list[str]]]:
    """The notices above a drawn comparison: the words of each, whether it waits behind the press that shows them all, and its presses."""
    return [(re.sub(r"<[^>]+>", "", words), " data-more" in marks, re.findall(r'data-act="([^"]+)"', presses))
            for marks, words, presses in re.findall(r'<li([^>]*)><p>(.*?)</p>(.*?)</li>', drawn)]


def test_two_notices_are_in_sight_and_the_others_behind_one_press():
    """What is wrong with the list as a whole comes first, then the rows that one choice brings into the comparison, then the warnings; from
    the third on they wait behind "Nog 2 opmerkingen". What holds prices back never does: it says why they cannot be chosen. A sentence
    without a key stands last, and one that the page draws nowhere is no notice."""
    lines = [said("pricelist_check_shift_up", "Hoger."), "Zonder sleutel.", said("pricelist_check_same_file", "Zelfde bestand."),
             said("pricelist_per_other_many", "Per 100.", "Per 100, kort.")]
    drawn = lists_view.compared_html(TABLE, lists_view.view_rows(view_of(notices=lines)), "nl")
    assert notices_of(drawn) == [("Zelfde bestand.", False, ["pricelist-again:2"]), ("Per 100, kort.", False, ["pricelist-per-piece"]),
                                 ("Hoger.", True, ["pricelist-field:price"]), ("Zonder sleutel.", True, [])]
    assert 'aria-expanded="false" data-less="Minder tonen"><span>Nog 2 opmerkingen</span>' in drawn
    held = [said("pricelist_taxed", "Met btw."), said("pricelist_two_currencies", "Twee munten."), said("pricelist_exact_per", "Per 100 in Exact."), "Nog een."]
    drawn = lists_view.compared_html(TABLE, lists_view.view_rows(view_of(notices=[held[3], *held[:3]])), "nl")
    assert [(text, away) for text, away, _ in notices_of(drawn)] == [("Met btw.", False), ("Twee munten.", False), ("Per 100 in Exact.", False), ("Nog een.", True)]
    assert "<span>Nog 1 opmerking</span>" in drawn
    few = lists_view.compared_html(TABLE, lists_view.view_rows(view_of(notices=[*lines[:2], said("pricelist_check_supplier", "Weg.", "")])), "en")
    assert len(notices_of(few)) == 2 and "lists-notices-more" not in few
    # a list on paper has no columns to choose from: no press that would lead to them
    paper = lists_view.compared_html(TABLE, lists_view.view_rows(view_of(notices=lines, paper=True)), "nl")
    assert [presses for _, _, presses in notices_of(paper)] == [["pricelist-again:2"], ["pricelist-per-piece"], [], []]
    # two lines that the same press helps have it once
    both_lists = [said("pricelist_check_supplier", "Van wie?"), said("pricelist_check_same_file", "Zelfde bestand.")]
    drawn = lists_view.compared_html(TABLE, lists_view.view_rows(view_of(notices=both_lists)), "nl")
    assert [presses for _, _, presses in notices_of(drawn)] == [["pricelist-again:2"], []]


def test_a_list_for_a_later_day_has_its_two_presses_in_its_own_notice():
    """The notice of the day offers the comparison on that day, the filled press while nothing else can be chosen, and to keep the list
    until then; a list compared on such a day offers the second alone. Without a price that applies today the foot says from when the
    list applies, and while the question about the discount is open that it comes first."""
    later = {"start": "2027-01-01", "notices": [said("pricelist_from_many", "**2 prijzen gelden pas vanaf 01-01-2027.**")]}
    drawn = lists_view.compared_html(TABLE, lists_view.view_rows(view_of(**later)), "nl")
    assert notices_of(drawn) == [("2 prijzen gelden pas vanaf 01-01-2027.", False, ["pricelist-day", "pricelist-remember"])] and "<li data-day>" in drawn
    assert '<button type="button" class="ia-btn is-quiet" data-act="pricelist-day">Vergelijk per 01-01-2027</button>' in drawn and "data-foot" not in drawn
    none = [dict(row, pick="", task="") for row in view_of()["rows"]]
    drawn = lists_view.compared_html(TABLE, lists_view.view_rows(view_of(rows=none, **later)), "nl")
    assert '<button type="button" class="ia-btn is-primary" data-act="pricelist-day">' in drawn and 'data-foot="Deze prijzen kunnen vanaf 01-01-2027 op de lijst."' in drawn
    on_day = lists_view.compared_html(TABLE, lists_view.view_rows(view_of(start="2027-01-01", notices=[said("pricelist_compared_on", "Vergeleken per 01-01-2027.")])), "nl")
    assert [presses for _, _, presses in notices_of(on_day)] == [["pricelist-remember"]]
    more = {"start": "2027-02-01", "notices": [said("pricelist_from_many", "**2 prijzen gelden pas vanaf 01-02-2027.**"), said("pricelist_compared_on", "Vergeleken per 01-01-2027.")]}
    both_days = lists_view.compared_html(TABLE, lists_view.view_rows(view_of(**more)), "nl")
    assert [presses for _, _, presses in notices_of(both_days)] == [["pricelist-day", "pricelist-remember"], []]      # keeping the list is offered once
    asks = lists_view.compared_html(TABLE, lists_view.view_rows(view_of(rows=none, discount_ask=True)), "nl")
    assert 'data-foot="Kies eerst wat met de korting gebeurt."' in asks
    assert 'data-foot="Hier is niets om op de lijst In Exact invoeren te zetten."' in lists_view.compared_html(TABLE, lists_view.view_rows(view_of(rows=none)), "nl")


def test_a_column_that_was_chosen_is_not_asked_for_again():
    """The sentence about prices per pack says to choose the column at "Prijs per". Once that one is chosen the count of the prices per
    another quantity, with its press to convert them, says all there is to say of those rows. Another column leaves it as it was."""
    lines = [said("pricelist_per_other_many", "5 rijen per ander aantal."), said("pricelist_pack_line", "**Niet aangeboden: 5.** De kolom VPE noemt meer dan één stuk.")]
    for per, told in (("", 2), ("Eenheid", 2), ("VPE", 1)):
        drawn = lists_view.compared_html(TABLE, lists_view.view_rows(view_of(notices=lines, cols={"price": "Netto", "basis": per})), "nl")
        assert len(notices_of(drawn)) == told, per


def test_a_price_that_was_worked_out_says_how_under_it():
    """The price that is compared stands in its cell, and under it how it came from the one on the list: per another quantity, after a
    discount. The other prices stay as they are."""
    rows = view_of()["rows"]
    rows[0] = {**rows[0], "price": "0,70", "how": ["70,00 per 100", "7,35 min 5 %"]}
    drawn = lists_view.compared_html(TABLE, lists_view.view_rows(view_of(rows=rows)), "nl")
    assert '<td class="ia-end-num">0,70<small class="lists-how">70,00 per 100<br>7,35 min 5 %</small></td>' in drawn and drawn.count("lists-how") == 1


def test_how_many_of_the_differences_can_be_chosen_is_told_with_the_facts():
    """The count above the table is that of all differences. When not all of them can go on the list, the small line says how many can."""
    drawn = lists_view.compared_html(TABLE, lists_view.view_rows(view_of()), "nl")
    assert '<p class="lists-facts">Gelezen op deze pc, zonder AI. <b>1 van de 2 prijsverschillen</b> kunt u aanvinken; bij de andere staat waarom niet.</p>' in drawn


def test_the_page_draws_the_comparison_and_takes_its_ticks(tmp_path, madeup_out):
    """The plain comparison and the full one through the page's own handlers: the drawing of a view, the same one after its press, and what the
    ticks give. Only what the view offers can be chosen. Another choice of prices takes the approval back, a task does not."""
    page, d, clock = hand.pricelist_page(tmp_path, madeup_out)
    lists = parts_of(hand.pricelist_tab(page))
    compared, picked = hand.handler(page, "pricelist_compared"), hand.handler(page, "pricelist_picked")
    [bound_drawn], [bound_picked] = bound(page, "pricelist_compared"), bound(page, "pricelist_picked")

    def names(parts):
        return [getattr(part, "elem_id", None) for part in parts]

    def ticks(prices, tasks):
        return json.dumps({"prices": prices, "tasks": tasks, "turn": 1})

    assert bound_drawn.trigger_mode == bound_picked.trigger_mode == "always_last" and (bound_drawn.queue, bound_picked.queue) == (False, False)
    assert names(bound_drawn.outputs)[0] == "pricelist-rows" and (lists["pricelist-table"]._id, "change") in bound_drawn.targets
    assert names(bound_picked.outputs) == ["list-selected-prices", "list-selected-checks", "list-confirmed", "pricelist-carry-out"]
    for carrier in ("pricelist-table", "list-all-prices", "list-selected-prices", "list-selected-checks", "missing-tools"):
        assert "ia-hidden-carrier" in lists[carrier].elem_classes, carrier
    view = view_of(eligible={"KM-1": {}}, checks={"aa11": {"kind": "new"}, "bb22": {"kind": "price"}})
    first, kept = compared(TABLE, view, None, "nl")
    assert first.startswith('<div class="lists-compare" lang="nl"') and kept["done"] is False
    again, same = compared(TABLE, view, kept, "nl")
    assert again == {"__type__": "update"} and same == kept                                 # the table and the view each tell of it: drawn once
    done, kept = compared(TABLE, None, kept, "nl")
    assert "<input" not in done and "pricelist-show:price" in done and kept["done"] is True
    framed = pandas.DataFrame([[cell or None for cell in row] for row in TABLE["data"]], columns=TABLE["headers"])       # as the browser gives the table
    assert compared(framed, None, kept, "nl") == ({"__type__": "update"}, kept)
    emptied, kept = compared({"headers": ["a"], "data": [[""]]}, None, kept, "nl")
    assert emptied == "" and kept == {"table": {"headers": [], "data": []}, "about": None, "done": True}
    on, off = {"__type__": "update", "interactive": True}, {"__type__": "update", "interactive": False}
    assert picked(ticks(["KM-1", "KM-9"], ["bb22", "x"]), view, [], False) == (["KM-1"], ["bb22"], False, off)
    assert picked(ticks(["KM-1"], ["aa11", "bb22"]), view, ["KM-1"], True) == (["KM-1"], ["aa11", "bb22"], True, on)
    assert picked(ticks([], ["aa11"]), view, ["KM-1"], True) == ([], ["aa11"], False, on)
    assert picked(ticks(["KM-1"], []), None, [], False) == ([], [], False, off) and picked("", view, [], False) == ([], [], False, off)


@pytest.mark.parametrize("field", ("#files-upload", "#pricelist-export", "#pricelist-list"))
def test_the_name_of_a_file_that_was_chosen_has_the_room_beside_its_size(field):
    """The page library keeps 128 pixels for the size, so that a name of 25 letters was cut in the middle; its press to take the file out
    is 24 pixels wide and high, as every press of the page."""
    size = rule(view_lists.CSS, f"{field} .file .download")
    assert (size["width"], size["min-width"]) == ("auto", "0")
    taken_out = rule(view_lists.CSS, f"{field} .icon-button")
    assert (taken_out["min-width"], taken_out["min-height"]) == ("24px", "24px")
