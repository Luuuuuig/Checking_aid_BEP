"""Tests of round 2 of the page redesign, Task 4 (plan of 4 December 2026): the settings tab made compact, so that each section fits
one window of 1366 x 768. "Uw regels" under three headings, with its save bar shown only while something is changed; "Leveranciers"
with its form hidden until a row is picked or "Leverancier toevoegen" is pressed, and a close button; the help behind a "?". The
layout of the sections has its tests in test_view_rules.py, test_view_settings.py and test_view_exact.py. The handlers of today keep their wiring; the new ones are rules_bar_shown,
supplier_form_opened, supplier_form_closed and compact_relabelled (COMPACT_CSS of aid/review/look.py)."""
import re
from html import escape as escape_html

from aid.review import look
from aid.review.buyer_settings import BUYER_FIELDS
from aid.review.i18n import STRINGS
from aid.review.page import COMPACT_GROUPS, import_gradio
from aid.tests.helpers import shown_headings
from aid.tests.test_settings_tab import BUYER, SHOWN, section, tab

FILLED = dict(zip(BUYER_FIELDS, SHOWN))
NL, EN = STRINGS["nl"], STRINGS["en"]
GROUPS = ("handle", "messages", "digest")
# merged with P26: its two switches stand after the margin of the delivery date and under the wait for an answer
ORDER = ("price_pct", "price_abs", "lead_time_tolerance_days", "always_take_delivery_date", "first_cases_review",
         "ask_wait_working_days", "sender_as_supplier_address", "buyer_name", "buyer_email", "language", "approver_email",
         "own_addresses", "digest", "digest_time")


def inside(block) -> list:
    return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]


def fns_named(page, name: str) -> list:
    return [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]


def bound(page, name: str):
    [found] = fns_named(page, name)
    return found


def by_id(page, elem_id: str):
    [found] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == elem_id]
    return found


def built(tmp_path, madeup_out):
    return tab(tmp_path, madeup_out, **BUYER)[1]


def questions_js() -> str:
    """The part of PAGE_JS about the help behind a "?" and the rule field typed in last, from its comment to its end."""
    return look.PAGE_JS[look.PAGE_JS.index('// The help behind a "?"'):]


# --- Uw regels ---

def test_rules_stand_under_three_headings_in_order(tmp_path, madeup_out):
    """The section shows three headings of its own, in Dutch and English, each over its rules: what the assistant may handle by itself,
    then questions and approval (the language of the messages under the buyer's name and address, and the own addresses of the test mode
    among them), then the digest with its time in one sentence and the look. Today's four headings stay as hidden carriers of their
    relabel; the control "Uiterlijk" stands last."""
    gr = import_gradio()
    page = built(tmp_path, madeup_out)
    assert [NL[f"compact_group:{group}"] for group in GROUPS] == [
        "Zelf afhandelen", "Vragen en fiattering", "Dagoverzicht en uiterlijk"]
    assert [EN[f"compact_group:{group}"] for group in GROUPS] == [
        "Handle by itself", "Questions and approval", "Digest and look"]
    assert [group for group, _ in COMPACT_GROUPS] == list(GROUPS)
    assert tuple(field for _, names in COMPACT_GROUPS for field in names) == ORDER and sorted(ORDER) == sorted(BUYER_FIELDS)
    rules = section(page, "regels")
    assert shown_headings(rules) == [f"## {NL[f'compact_group:{group}']}" for group in GROUPS]
    old = [block for block in inside(rules) if isinstance(block, gr.Markdown) and block.visible is False]
    assert [block.value for block in old] == [f"## {NL[f'settings_group:{group}']}" for group in ("handled", "questions", "digest", "approval")]
    labels = {NL[f"settings_field:{field}"]: field for field in BUYER_FIELDS} | {NL["look_choice"]: "look"}
    order = [labels[block.label] for block in inside(rules) if getattr(block, "label", None) in labels]
    assert order == [*ORDER, "look"]
    heads = [block for block in inside(rules) if isinstance(block, gr.Markdown) and block.visible is not False
             and str(block.value).startswith("## ")]
    assert [block.elem_id for block in heads] == [f"rules-head-{group}" for group in GROUPS]          # each named in the wiring dump
    shown = [block for block in inside(rules) if getattr(block, "label", None) in labels]
    flat = inside(rules)
    for at, (group, names) in enumerate(COMPACT_GROUPS):       # each heading before its own rules and after those of the group before
        first = shown[ORDER.index(names[0])]
        assert flat.index(heads[at]) < flat.index(first)
        if at:
            assert flat.index(shown[ORDER.index(COMPACT_GROUPS[at - 1][1][-1])]) < flat.index(heads[at])
    sentences = [[labels[block.label] for block in inside(row) if getattr(block, "label", None) in labels]
                 for row in flat if getattr(row, "elem_classes", None) == ["ia-rule-say"]]
    assert ["digest", "digest_time"] in sentences and len(sentences) == 10                    # the look has a row without a sentence
    assert by_id(page, "look-part") in flat and flat.index(by_id(page, "look-part")) > flat.index(shown[ORDER.index("language")])


def test_the_save_bar_shows_only_with_a_change(tmp_path, madeup_out):
    """The save bar of round 1 stands at the foot of the section, hidden while nothing is changed: rules_bar_shown, chained after each
    of round 1's four handlers that give the count of the changes, shows it while the count says something and hides it
    while the count is empty and the answer line is empty. A key typed, a value pasted (the change of a field), "Ongedaan maken" and
    a refused save, each as round 1's handler answers it."""
    gr = import_gradio()
    page = built(tmp_path, madeup_out)
    bar, changes, note = by_id(page, "rules-savebar"), by_id(page, "rules-changes"), by_id(page, "settings-buyer-note")
    assert isinstance(bar, gr.Row) and bar.visible is False
    shown = fns_named(page, "rules_bar_shown")
    befores = {bound(page, name)._id: name for name in ("rules_typed", "rules_settled", "rules_undone", "rules_checked")}
    assert sorted(befores[f.trigger_after] for f in shown if f.trigger_after in befores) == [
        "rules_checked", "rules_settled", "rules_typed", "rules_undone"]
    assert all(f.inputs == [changes, note] and f.outputs == [bar] and f.queue is False and f.show_progress == "hidden" for f in shown)
    fn = shown[0].fn
    assert fn("", "") == {"__type__": "update", "visible": False} and fn(None, None)["visible"] is False
    values = [FILLED[field] if field != "price_pct" else "4" for field in BUYER_FIELDS]
    typed = bound(page, "rules_typed").fn(*values, FILLED, {}, "", "nl")
    assert fn(typed[len(BUYER_FIELDS)]["value"], "") == {"__type__": "update", "visible": True}
    pasted = bound(page, "rules_settled").fn(*values, FILLED, {}, "", "nl")
    assert fn(pasted[len(BUYER_FIELDS)]["value"], "")["visible"] is True
    undone = bound(page, "rules_undone").fn("nl")
    assert fn(undone[len(BUYER_FIELDS) + 1]["value"], undone[len(BUYER_FIELDS) + 3]["value"])["visible"] is False
    refused = [FILLED[field] if field != "price_pct" else "veel" for field in BUYER_FIELDS]
    checked = bound(page, "rules_checked").fn(*refused, FILLED, NL["settings_refused"], "nl")
    assert fn(checked[len(BUYER_FIELDS)]["value"], NL["settings_refused"])["visible"] is True


def test_a_save_keeps_its_answer_in_view(tmp_path, madeup_out):
    """A save that succeeds empties the count of the changes; the bar stays in view while its answer line holds an answer
    ("Opgeslagen...", or a refusal), so that the answer of the save is read and the focused "Wijzigingen opslaan" stays in the page,
    until the next change empties a saved answer, "Ongedaan maken" empties it, or the language switch clears it (rules_bar_shown
    chained after today's relabel too), when the form is filled anew as the tab is chosen, and when own addresses that were typed leave the
    count with the test mode (rules_own_left)."""
    page = built(tmp_path, madeup_out)
    fn = bound(page, "rules_typed")
    shown = fns_named(page, "rules_bar_shown")
    show = shown[0].fn
    assert show("", NL["settings_buyer_saved"]) == {"__type__": "update", "visible": True}
    assert show("", EN["settings_buyer_saved"])["visible"] is True and show("  ", "  ")["visible"] is False
    values = [FILLED[field] if field != "price_pct" else "5" for field in BUYER_FIELDS]
    typed = fn.fn(*values, FILLED, {}, NL["settings_buyer_saved"], "nl")         # the next change empties a saved answer
    assert typed[-1]["value"] == "" and show(typed[len(BUYER_FIELDS)]["value"], "")["visible"] is True
    befores = {bound(page, name)._id: name for name in ("buyer_relabel", "rules_after_fill", "rules_own_left")}
    assert sorted(befores[f.trigger_after] for f in shown if f.trigger_after in befores) == ["buyer_relabel", "rules_after_fill",
                                                                                             "rules_own_left"]
    assert len(shown) == 7


def test_undo_puts_the_focus_back_on_the_field(tmp_path, madeup_out):
    """"Ongedaan maken" hides the bar with the button that had the focus; a script of the browser, chained after the bar's
    rules_bar_shown that follows rules_undone, puts the focus on the field typed in last (which the page's script notes as keys
    come), or on the first rule field, so that a keyboard keeps its place."""
    page = built(tmp_path, madeup_out)
    undone = bound(page, "rules_undone")
    [after_undo] = [f for f in fns_named(page, "rules_bar_shown") if f.trigger_after == undone._id]
    [back] = [f for f in page.fns.values() if f.fn is None and f.trigger_after == after_undo._id]
    assert "#rules-compact" in back.js and ".focus(" in back.js and "iaRuleTyped" in back.js and back.queue is False
    js = questions_js()
    assert "iaRuleTyped" in js and "#rules-compact" in js


def test_an_open_question_closes_on_escape_and_on_a_click_elsewhere():
    """The help behind the "?" of a rule, of the suppliers and of their exceptions (details.ia-question) closes on Escape, with the
    focus back on its "?", and on a click elsewhere, by the page's script."""
    js = questions_js()
    assert "details.ia-question[open]" in js and "closest('details.ia-question')" in js
    assert "const summary = question.querySelector('summary');" in js and "if (summary) summary.focus();" in js


# --- Leveranciers ---

def test_the_supplier_form_opens_on_a_row_and_on_add_and_closes(tmp_path, madeup_out):
    """The form of one supplier is hidden until a row of the table is picked or "Leverancier toevoegen" is pressed:
    supplier_form_opened, chained after round 1's supplier_row_picked and supplier_added, shows it, and supplier_form_closed, on the
    form's own close button beside its title, hides it again. Neither reads or writes the settings file."""
    gr = import_gradio()
    page = built(tmp_path, madeup_out)
    form, close = by_id(page, "supplier-form"), by_id(page, "supplier-form-close")
    assert isinstance(form, gr.Column) and form.visible is False and isinstance(close, gr.Button)
    assert close.value == NL["compact_close"] and close in inside(form)
    opened = fns_named(page, "supplier_form_opened")
    befores = {bound(page, name)._id: name for name in ("supplier_row_picked", "supplier_added")}
    assert sorted(befores[f.trigger_after] for f in opened) == ["supplier_added", "supplier_row_picked"]
    assert all(f.inputs == [] and f.outputs == [form] and f.queue is False for f in opened)
    assert opened[0].fn() == {"__type__": "update", "visible": True}
    closed = bound(page, "supplier_form_closed")
    assert closed.targets == [(close._id, "click")] and closed.inputs == [] and closed.outputs == [form] and closed.queue is False
    assert closed.fn() == {"__type__": "update", "visible": False}
    head = by_id(page, "supplier-form-head")
    assert head.children[0] is by_id(page, "supplier-form-title") and head.children[-1] is close
    [after_add] = [f for f in opened if f.trigger_after == bound(page, "supplier_added")._id]
    focus = [f for f in page.fns.values() if f.fn is None and f.trigger_after == after_add._id]
    assert len(focus) == 1 and "ia-supplier-name" in focus[0].js                # the name's field, once the form shows


def test_the_supplier_help_stands_behind_a_question_mark(tmp_path, madeup_out):
    """Today's help line of the section stays as the hidden carrier of its relabel; its words, in both languages, stand behind the
    "?" beside the title of the section, as a fold whose language follows the page's."""
    gr = import_gradio()
    page = built(tmp_path, madeup_out)
    head = by_id(page, "suppliers-head")
    [title] = [block for block in inside(head) if isinstance(block, gr.HTML) and "ia-question" in (block.value or "")]
    for code in STRINGS:
        assert escape_html(STRINGS[code]["settings_suppliers_help"]) in title.value and STRINGS[code]["settings_section:suppliers"] in title.value
    [carrier] = [block for block in inside(section(page, "leveranciers")) if isinstance(block, gr.Markdown)
                 and block.value == NL["settings_suppliers_help"]]
    assert carrier.visible is False
    ids = [getattr(block, "elem_id", None) for block in inside(head)]
    assert ids.index("suppliers-count") < ids.index("suppliers-search") < ids.index("suppliers-add")


# --- both languages ---

def test_the_language_switch_relabels_the_compact_words(tmp_path, madeup_out):
    """One listener of this lane on the language switch, outside the queue, gives its three headings and the form's close button in
    the other language, and the folds hold both languages."""
    page = built(tmp_path, madeup_out)
    relabel = bound(page, "compact_relabelled")
    [language] = relabel.inputs
    assert relabel.targets == [(language._id, "change")] and relabel.queue is False and language.label == NL["language"]
    heads = [block for block in inside(section(page, "regels")) if str(getattr(block, "value", "")).startswith("## ")
             and getattr(block, "visible", True) is not False]
    assert relabel.outputs == [*heads, by_id(page, "supplier-form-close")]
    for code in ("en", "nl"):
        *words, close = relabel.fn(code)
        assert words == [f"## {STRINGS[code][f'compact_group:{group}']}" for group in GROUPS]
        assert close == {"__type__": "update", "value": STRINGS[code]["compact_close"]}
    css = look.PAGE_CSS
    for code, root in (("nl", ":root {"), ("en", ':root[lang="en"] {')):
        assert root in css
