"""Tests of the section "Uw regels" in the settings redesign (plan of 3 December 2026, Task 3): each rule as a form row with its
short help line and its full help folded under "Meer uitleg", the marks of a changed and of a refused field, the count of the
changes and "Ongedaan maken" in the save bar at the foot of the section, the look of the answer of the save, and their style rules
(RULES_CSS of aid/review/look.py). The handlers of today (buyer_opened, save_buyer, buyer_relabel) keep their wiring; the new ones
are rules_typed, rules_undone, rules_checked, rules_after_fill and rules_relabelled, and a script in the browser that keeps the
focus in the save bar when "Ongedaan maken" goes."""
import html
import re

import pytest

from aid.review import look
from aid.review.buyer_settings import BUYER_FIELDS, BUYER_SWITCHES
from aid.review.i18n import STRINGS
from aid.review.page import COMPACT_GROUPS, build_app, import_gradio
from aid.tests.conftest import deps
from aid.tests.test_settings_tab import BUYER, SHOWN, by_hand, handler, section, tab

SHORT = ("price_pct", "price_abs", "lead_time_tolerance_days", "first_cases_review", "ask_wait_working_days", "digest_time")
UNITS = {"price_pct": "percent", "price_abs": "euro", "lead_time_tolerance_days": "days", "first_cases_review": "cases",
         "ask_wait_working_days": "working-days"}
FILLED = dict(zip(BUYER_FIELDS, SHOWN))
N = len(BUYER_FIELDS)                                  # the fields of the form: fourteen since P26
SAME = {"__type__": "update"}
NEW = ("rules_typed", "rules_undone", "rules_checked", "rules_after_fill", "rules_relabelled", "rules_settled")
SAVED, UNCHANGED = STRINGS["nl"]["settings_buyer_saved"], STRINGS["nl"]["settings_buyer_unchanged"]
KINDS = ("percent", "amount", "decimals", "days", "cases", "wait", "digest", "time", "address", "addresses", "name", "language")


def inside(block) -> list:
    return [block, *[found for child in getattr(block, "children", []) for found in inside(child)]]


def fns_named(page, name: str) -> list:
    return [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]


def bound(page, name: str):
    [found] = fns_named(page, name)
    return found


def fields_of(page) -> dict:
    """The twelve fields of "Uw regels" by their names."""
    nl = STRINGS["nl"]
    labels = {nl[f"settings_field:{field}"]: field for field in BUYER_FIELDS}
    return {labels[block.label]: block for block in inside(section(page, "regels")) if getattr(block, "label", None) in labels}


def classes(field: str, *marks: str) -> list[str]:
    """The classes of a field's block: a form row, short where it holds a number or a time, with its unit, and its marks."""
    found = ["ia-row"]
    if field in SHORT:
        found += ["short-field", "ia-row-narrow"]
    if field in UNITS:
        found += ["ia-unit", f"ia-unit-{UNITS[field]}"]
    return found + list(marks)


def refusal(field: str, kind: str) -> list[str]:
    """The classes of a refused field: changed, refused, and the kind of its problem, whose words the style rules draw under it."""
    return classes(field, "ia-changed", "ia-refused", f"ia-problem-{kind}")


def typed(**changes) -> list:
    """The twelve texts of the form, BUYER as the page shows it with the changes typed over it."""
    return [changes.get(field, FILLED[field]) for field in BUYER_FIELDS]


# --- the rows and their help ---

def test_each_rule_field_has_a_short_help_and_its_full_help_folded(tmp_path, madeup_out):
    """Each field of "Uw regels" is a form row (ia-row): its label as today, one short help line in place of today's paragraph, and
    today's full help right after the field, folded under "Meer uitleg" in a <details> of its own (ia-more), which the page library
    cannot put into a field's help; the own addresses' fold stands with its field in the part of the test mode."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    fields = fields_of(page)
    # round 2, Task 4 (Instellingen compact): the rules stand in the order of the three headings of the design, with the two
    # switches of P26 under the margin of the delivery date and under the wait for an answer
    assert list(fields) == [field for group, grouped in COMPACT_GROUPS for field in grouped]
    assert list(fields) == ["price_pct", "price_abs", "lead_time_tolerance_days", "always_take_delivery_date", "first_cases_review",
                            "ask_wait_working_days", "sender_as_supplier_address", "buyer_name", "buyer_email", "approver_email",
                            "own_addresses", "digest", "digest_time", "language"]
    order = inside(section(page, "regels"))
    for field, block in fields.items():
        assert block.label == nl[f"settings_field:{field}"] and block.info == nl[f"settings_short:{field}"], field
        assert block.elem_classes == classes(field), field
        fold = order[order.index(block) + 1]
        assert isinstance(fold, gr.HTML) and fold.elem_classes == ["ia-more-block"], field
        assert fold.value.startswith('<details class="ia-more">') and "http" not in fold.value.replace("http://www.w3.org", "")
        for code, strings in STRINGS.items():                                   # both languages; the root's language shows one
            assert f'<span lang="{code}">{strings["rules_more"]}</span>' in fold.value.split("</summary>")[0], (field, code)
            assert f'<p lang="{code}">{html.escape(strings[f"settings_help:{field}"])}</p>' in fold.value, (field, code)
    [own] = [block for block in order if getattr(block, "elem_id", None) == "settings-own-addresses"]
    assert {type(child).__name__ for child in inside(own)[1:]} >= {"Textbox", "HTML"}


def test_the_short_helps_exist_in_both_languages():
    """A short help line for each of the twelve rules, in Dutch and English, of at most twelve words, written from today's help
    with its meaning kept (the Dutch ones of the mockups, mockup-content/regels.ts of the design's folder); no em dash, no code of a
    rule and no name of a setting. The new words of the section exist in both languages."""
    nl, en = STRINGS["nl"], STRINGS["en"]
    for field in BUYER_FIELDS:
        for strings in (nl, en):
            short = strings[f"settings_short:{field}"]
            assert short and len(short.split()) <= 12 and "—" not in short and "–" not in short and "_" not in short, (field, short)
        assert nl[f"settings_short:{field}"] != en[f"settings_short:{field}"], field
    assert nl["settings_short:price_pct"] == "De assistent wijzigt de prijs binnen dit percentage en het bedrag hieronder."
    assert nl["settings_short:ask_wait_working_days"] == "Zonder antwoord binnen deze tijd komt de zaak naar u."
    words = {"rules_more": ("Meer uitleg", "More explanation"), "rules_undo": ("Ongedaan maken", "Undo"),
             "rules_changed": ("Gewijzigd, nog niet opgeslagen", "Changed, not saved yet"), "rules_refused": ("Niet opgeslagen", "Not saved"),
             "rules_count:one": ("1 wijziging in Uw regels", "1 change in Your rules"),
             "rules_count:many": ("{count} wijzigingen in Uw regels", "{count} changes in Your rules"),
             "rules_unit:percent": ("%", "%"), "rules_unit:euro": ("euro", "euro"), "rules_unit:days": ("dagen", "days"),
             "rules_unit:cases": ("zaken", "cases"), "rules_unit:working-days": ("werkdagen", "working days"), "rules_empty": ("leeg", "empty")}
    assert {key: (nl[key], en[key]) for key in words} == words
    assert nl["rules_one_change"] == en["rules_one_change"] == "{field}: {old} → {new}"


# --- the marks of a change ---

def test_a_typed_change_marks_the_field_and_counts_it(tmp_path, madeup_out):
    """Every key typed into a field of the rules runs rules_typed, which compares the form with what it was filled with: a changed
    field carries the mark ia-changed, and the save bar says how many fields changed (with the old and the new value when one did)
    and offers "Ongedaan maken". It never sends a value to a field, so that nothing typed is lost; it runs without the queue and with
    the trigger mode that keeps only the last of quick keys."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    fields = fields_of(page)
    f = bound(page, "rules_typed")
    save = bound(page, "save_buyer")
    language = fns_named(page, "review_texts")[0].inputs[0]
    assert sorted(f.targets) == sorted((fields[field]._id, "input") for field in BUYER_FIELDS)
    assert f.inputs[:N] == [fields[field] for field in BUYER_FIELDS] and f.inputs[N] is save.inputs[N]
    assert f.inputs[N + 1] is bound(page, "rules_checked").outputs[-1] and f.inputs[N + 2] is save.outputs[0] and f.inputs[N + 3:] == [language]
    assert f.outputs[:N] == [fields[field] for field in BUYER_FIELDS]
    assert [block.elem_id for block in f.outputs[N:]] == ["rules-changes", "rules-undo", "settings-buyer-note"]
    assert (f.queue, f.trigger_mode, f.show_progress) == (False, "always_last", "hidden")
    *marks, changes, undo, note = f.fn(*typed(ask_wait_working_days="4"), FILLED, {}, "", "nl")
    assert all("value" not in mark for mark in marks) and note == SAME
    assert [mark["elem_classes"] for mark in marks] == [classes(field, *(["ia-changed"] if field == "ask_wait_working_days" else []))
                                                        for field in BUYER_FIELDS]
    assert changes["visible"] is True and nl["rules_count:one"] in changes["value"] and undo == {"__type__": "update", "visible": True}
    assert html.escape(f"{nl['settings_field:ask_wait_working_days']}: 3 → 4") in changes["value"]
    *marks, changes, undo, note = f.fn(*typed(price_pct="3", buyer_name="<b>A & B</b>", digest="per_case"), FILLED, {}, "", "en")
    assert [i for i, mark in enumerate(marks) if "ia-changed" in mark["elem_classes"]] == [0, 5, 6]
    assert "3 changes in Your rules" in changes["value"] and "<b>" not in changes["value"] and "→" not in changes["value"]
    assert html.escape(f"{nl['settings_field:digest']}: {nl['settings_digest:daily']} → {nl['settings_digest:per_case']}") in (
        f.fn(*typed(digest="per_case"), FILLED, {}, "", "nl")[N]["value"])
    assert html.escape(f"{nl['settings_field:buyer_name']}: {nl['rules_empty']} → <b>") in f.fn(*typed(buyer_name="<b>"), FILLED, {}, "", "nl")[N]["value"]
    *marks, changes, undo, note = f.fn(*typed(price_pct=" 2 "), FILLED, {}, "", "nl")      # a space around a text is no change, as a save reads it
    assert not [mark for mark in marks if "ia-changed" in mark["elem_classes"]] and changes["visible"] is False and undo["visible"] is False
    *marks, changes, undo, note = f.fn(*typed(), None, None, None, "nl")                    # a form whose fill the page no longer knows: no marks
    assert changes["visible"] is False and [mark["elem_classes"] for mark in marks] == [classes(field) for field in BUYER_FIELDS]


def test_a_pasted_change_marks_the_field_and_counts_it(tmp_path, madeup_out):
    """A value pasted into a field (Ctrl+V, or the menu of the right mouse button) sends no key, and the page library's input event
    of a text field does not come for it; its change event does, as for any new value. So rules_settled, bound to the change of
    every field of the rules, runs the same comparison as rules_typed, with the same inputs and outputs, so that the bar always shows
    the true count. rules_typed keeps its own triggers. A change that the page itself makes (a fill, a save, "Ongedaan maken") is
    compared as well and leaves the form unmarked, since the form then holds what it is filled with."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    fields = fields_of(page)
    f, typing = bound(page, "rules_settled"), bound(page, "rules_typed")
    assert sorted(f.targets) == sorted((fields[field]._id, "change") for field in BUYER_FIELDS)
    assert sorted(typing.targets) == sorted((fields[field]._id, "input") for field in BUYER_FIELDS)
    assert f.inputs == typing.inputs and f.outputs == typing.outputs
    assert (f.queue, f.trigger_mode, f.show_progress, f.js) == (False, "always_last", "hidden", None)
    for given in (typed(price_pct="4"), typed(price_pct="200", buyer_name="X"), typed()):
        for answer in ("", SAVED):
            assert f.fn(*given, FILLED, {"price_pct": ["200", "percent"]}, answer, "nl") == typing.fn(
                *given, FILLED, {"price_pct": ["200", "percent"]}, answer, "nl")
    *marks, changes, undo, note = f.fn(*typed(price_pct="4"), FILLED, {}, "", "nl")
    assert marks[0]["elem_classes"] == classes("price_pct", "ia-changed") and nl["rules_count:one"] in changes["value"]
    assert all("value" not in mark for mark in marks)                               # nothing pasted is sent back
    *marks, changes, undo, note = f.fn(*typed(), FILLED, {}, SAVED, "nl")           # the page filled the form: no mark, the answer stays
    assert changes["visible"] is False and note == SAME


def test_a_refused_field_keeps_its_mark_and_words_while_another_field_is_typed(tmp_path, madeup_out):
    """The refused fields of the last save are held in a state (field: the refused text and the kind of its problem). A key typed in
    another field leaves a refused field marked, with the kind of its problem, as long as it holds the text that was refused; the
    field being changed loses its mark of a refusal (and keeps its mark of a change). The words under the field are drawn by the style
    rules from that kind, so that no event of the page library can clear them."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    f = bound(page, "rules_typed")
    held = {"price_pct": ["200", "percent"], "price_abs": ["abc", "amount"]}
    *marks, changes, undo, note = f.fn(*typed(price_pct="200", price_abs="abc", buyer_name="X"), FILLED, held, "", "nl")
    assert marks[0]["elem_classes"] == refusal("price_pct", "percent") and marks[1]["elem_classes"] == refusal("price_abs", "amount")
    assert marks[5]["elem_classes"] == classes("buyer_name", "ia-changed") and "3 wijzigingen" in changes["value"]
    *marks, changes, undo, note = f.fn(*typed(price_pct=" 200 ", price_abs="ab", buyer_name="X"), FILLED, held, "", "nl")
    assert marks[0]["elem_classes"] == refusal("price_pct", "percent")              # a space around it is the same text
    assert marks[1]["elem_classes"] == classes("price_abs", "ia-changed")           # being changed: no longer the refused text
    *marks, changes, undo, note = f.fn(*typed(), FILLED, held, "", "nl")            # typed back to the file's value: no mark at all
    assert [mark["elem_classes"] for mark in marks] == [classes(field) for field in BUYER_FIELDS]
    assert f.fn(*typed(price_pct="200"), FILLED, {"price_pct": "not a pair"}, "", "nl")[0]["elem_classes"] == classes("price_pct", "ia-changed")


def test_a_change_after_a_save_takes_away_the_answer_that_says_saved(tmp_path, madeup_out):
    """The bar never says saved beside a change it has not saved: a key that changes a field after "Opgeslagen" (or after "niets
    gewijzigd") empties the answer line and takes away its tone. An answer of a refusal stays, since it says what is still wrong, and
    so does any answer while nothing is changed."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    f = bound(page, "rules_typed")
    for answer in (SAVED, UNCHANGED, STRINGS["en"]["settings_buyer_saved"]):
        assert f.fn(*typed(buyer_name="Piet"), FILLED, {}, answer, "nl")[-1] == {"__type__": "update", "value": "", "elem_classes": ["answer"]}
        assert f.fn(*typed(), FILLED, {}, answer, "nl")[-1] == SAME
    refused_answer = bound(page, "save_buyer").fn(*typed(price_pct="200"), FILLED, "nl")[0]
    assert refused_answer.startswith("Niet opgeslagen") and f.fn(*typed(price_pct="200", buyer_name="P"), FILLED, {}, refused_answer, "nl")[-1] == SAME


def test_undo_brings_back_the_file_values(tmp_path, madeup_out):
    """"Ongedaan maken" fills the form again with the values of the file as it is now, and what the form is filled with, so that
    the marks, the refusals, the count and the answer of an earlier save go; it writes nothing. A script in the browser, bound to the
    same press, first puts the focus on "Regels opslaan", so that the focus does not fall to the page when the pressed button goes."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    fields = fields_of(page)
    f = bound(page, "rules_undone")
    [undo] = [block for block in inside(section(page, "regels")) if getattr(block, "elem_id", None) == "rules-undo"]
    save = bound(page, "save_buyer")
    assert f.targets == [(undo._id, "click")] and len(f.inputs) == 1 and f.inputs[0] is fns_named(page, "review_texts")[0].inputs[0]
    assert f.outputs[:N] == [fields[field] for field in BUYER_FIELDS] and f.outputs[N] is save.inputs[N]          # what it was filled with
    assert [block.elem_id for block in f.outputs[N + 1:N + 4]] == ["rules-changes", "rules-undo", "settings-buyer-note"]
    assert f.outputs[N + 4] is bound(page, "rules_checked").outputs[-1]                                              # the refusals held
    by_hand(path, price_pct="3.5", buyer_name="A. Buyer")
    shown = f.fn("nl")
    assert [update["value"] for update in shown[:N]] == ["3,5", "25,00", "7", "0", "3", "A. Buyer", *SHOWN[6:]]
    assert [update["elem_classes"] for update in shown[:N]] == [classes(field) for field in BUYER_FIELDS]
    assert shown[N] == dict(zip(BUYER_FIELDS, ["3,5", "25,00", "7", "0", "3", "A. Buyer", *SHOWN[6:]]))
    assert shown[N + 1]["visible"] is False and shown[N + 2]["visible"] is False
    assert shown[N + 3] == {"__type__": "update", "value": "", "elem_classes": ["answer"]} and shown[N + 4] == {}
    after = path.read_bytes()
    f.fn("en")
    assert path.read_bytes() == after                                            # nothing written
    [focus] = [g for g in page.fns.values() if (undo._id, "click") in g.targets and g.fn is None]
    assert focus.js and "#rules-savebar" in focus.js and ".focus(" in focus.js and focus.inputs == [] and focus.outputs == []
    assert focus.queue is False and "http" not in focus.js


def test_a_refused_field_is_marked_and_the_answer_says_why(tmp_path, madeup_out):
    """After a press of "Regels opslaan" the save of today still refuses and says why in the answer line; then rules_checked marks
    each refused field (ia-refused, beside its mark of a change, and ia-problem-<kind>, the kind of its problem, whose words of today
    the style rules draw under the field in the page's language), keeps the refusals in a state for rules_typed, and gives the
    answer line the tone of a problem. Fields that are not changed are not checked, as the save does not read them; nor are the own
    addresses while the test mode is off. The page library's validator is not used: it clears its words at a field whenever another
    event that reads the field starts (a key typed elsewhere, the language switch)."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    fields = fields_of(page)
    save = bound(page, "save_buyer")
    checked = bound(page, "rules_checked")
    assert checked.trigger_after == save._id and checked.validator is None and (checked.queue, checked.show_progress) == (False, "hidden")
    assert checked.inputs == [*save.inputs[:N + 1], save.outputs[0], save.inputs[N + 1]]
    assert checked.outputs[:N] == [fields[field] for field in BUYER_FIELDS]
    assert [block.elem_id for block in checked.outputs[N:N + 3]] == ["rules-changes", "rules-undo", "settings-buyer-note"]
    assert type(checked.outputs[N + 3]).__name__ == "State" and len(checked.outputs) == N + 4
    assert not fns_named(page, "rules_after_save") and not fns_named(page, "rules_refused_fields")
    form = typed(price_pct="200", digest_time="25:00", buyer_name="A. Koper", own_addresses="not an address")
    answer = save.fn(*form, FILLED, "nl")[0]
    assert answer.startswith("Niet opgeslagen: ") and nl["settings_problem:percent"] in answer
    *marks, changes, undo, note, held = checked.fn(*form, FILLED, answer, "nl")
    marked = {BUYER_FIELDS[i]: mark["elem_classes"] for i, mark in enumerate(marks) if mark["elem_classes"] != classes(BUYER_FIELDS[i])}
    assert marked == {"price_pct": refusal("price_pct", "percent"), "buyer_name": classes("buyer_name", "ia-changed"),
                      "digest_time": refusal("digest_time", "time"), "own_addresses": classes("own_addresses", "ia-changed")}
    assert held == {"price_pct": ["200", "percent"], "digest_time": ["25:00", "time"]}
    assert note == {"__type__": "update", "elem_classes": ["answer", "ia-answer", "tone-problem"]} and "4 wijzigingen" in changes["value"]
    by_hand(path, test_mode=True)
    *marks, changes, undo, note, held = checked.fn(*form, FILLED, answer, "en")          # the own addresses are read in the test mode
    assert marks[11]["elem_classes"] == refusal("own_addresses", "addresses") and held["own_addresses"] == ["not an address", "addresses"]
    assert checked.fn(*typed(price_abs="1,234"), FILLED, "x", "nl")[-1] == {"price_abs": ["1,234", "decimals"]}
    assert checked.fn(*typed(), FILLED, "", "nl")[-1] == {}
    assert checked.fn(*form, None, "", "nl")[-1] == {}                                  # a form the page refills: nothing to mark


def test_save_clears_the_marks(tmp_path, madeup_out):
    """After a save that writes, the form holds the file's values and what it is filled with, so rules_checked takes every mark
    away, hides the count and "Ongedaan maken", holds no refusal, and gives the answer the tone of done; "nothing changed" has the
    tone of info; a save the file refused keeps the marks of a change and the typed values."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    save, after = bound(page, "save_buyer"), bound(page, "rules_checked")
    form = typed(ask_wait_working_days="4")
    note, line, *values, filled = save.fn(*form, FILLED, "nl")
    assert note == SAVED and values[4] == "4"
    *marks, changes, undo, answer, held = after.fn(*values, filled, note, "nl")
    assert [mark["elem_classes"] for mark in marks] == [classes(field) for field in BUYER_FIELDS] and held == {}
    assert changes["visible"] is False and undo["visible"] is False and answer["elem_classes"] == ["answer", "ia-answer", "tone-done"]
    assert after.fn(*values, filled, STRINGS["en"]["settings_buyer_unchanged"], "en")[-2]["elem_classes"] == ["answer", "ia-answer", "tone-info"]
    assert after.fn(*values, filled, "", "nl")[-2]["elem_classes"] == ["answer"]
    path.write_text("{ no json", encoding="utf-8")                              # a file that cannot be read refuses the save
    note, line, *kept, filled_kept = save.fn(*typed(ask_wait_working_days="5"), filled, "nl")
    assert kept == [SAME] * N and filled_kept == SAME
    *marks, changes, undo, answer, held = after.fn(*typed(ask_wait_working_days="5"), filled, note, "nl")
    assert "ia-changed" in marks[4]["elem_classes"] and changes["visible"] is True and answer["elem_classes"][-1] == "tone-problem"
    assert held == {} and "ia-refused" not in marks[4]["elem_classes"]


def test_the_marks_are_cleared_when_the_form_is_filled_again(tmp_path, madeup_out):
    """When the page loads and the settings tab is chosen, the fill of today (buyer_opened) gives the form the file's values; then
    rules_after_fill takes the marks, the refusals and the count away."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    fill, after, typed_fn = bound(page, "buyer_opened"), bound(page, "rules_after_fill"), bound(page, "rules_typed")
    assert after.trigger_after == fill._id and after.inputs == [*fill.outputs[1:N + 2], typed_fn.inputs[N + 3]]
    assert after.outputs == [*typed_fn.outputs[:N + 2], typed_fn.inputs[N + 1]] and (after.queue, after.show_progress) == (False, "hidden")
    *marks, changes, undo, held = after.fn(*SHOWN, FILLED, "nl")
    assert changes["visible"] is False and [mark["elem_classes"] for mark in marks] == [classes(field) for field in BUYER_FIELDS]
    assert held == {}


# --- the save bar ---

def test_the_save_button_and_answer_stand_in_the_savebar(tmp_path, madeup_out):
    """The section's own save button and its answer line stand in a bar at the foot of the section (ia-savebar), the last part of
    the section, which stays in view while the section scrolls; beside them the count of the changes and "Ongedaan maken", hidden
    while nothing is changed. The save keeps its name and its listener. Since round 2 (Task 4, Instellingen compact) the bar stands
    beside the first heading (rules-first-head), shown only while a rule is changed (rules_bar_shown, test_round2_compact.py)."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    rules = section(page, "regels")
    [bar] = [block for block in inside(rules) if getattr(block, "elem_id", None) == "rules-savebar"]
    assert isinstance(bar, gr.Row) and bar.elem_classes == ["ia-savebar"] and bar.parent.elem_id == "rules-first-head"
    held = inside(bar)
    [save] = [block for block in held if isinstance(block, gr.Button) and block.value == nl["settings_buyer_save"]]
    [undo] = [block for block in held if isinstance(block, gr.Button) and block.elem_id == "rules-undo"]
    [changes] = [block for block in held if getattr(block, "elem_id", None) == "rules-changes"]
    [note] = [block for block in held if getattr(block, "elem_id", None) == "settings-buyer-note"]
    assert save.variant == "primary" and undo.variant == "secondary" and undo.value == nl["rules_undo"] and undo.visible is False
    assert isinstance(changes, gr.HTML) and changes.visible is False and note.elem_classes == ["answer"]
    assert bound(page, "save_buyer").targets == [(save._id, "click")]
    assert [type(block).__name__ for block in held if isinstance(block, (gr.Button, gr.Markdown, gr.HTML))] == ["HTML", "Markdown", "Button", "Button"]
    buttons = [block for block in inside(rules) if isinstance(block, gr.Button)]
    assert [block.variant for block in buttons].count("primary") == 1                     # one filled button in the section


def test_the_section_is_relabelled_by_one_listener(tmp_path, madeup_out):
    """The new words of the section turn English and back with the page's language by one listener on the switch, without the
    queue: the count of the changes and "Ongedaan maken"; the answer loses its tone as the relabel of today empties it. The short
    help lines follow the fields' own relabel (buyer_relabel), and what is typed stays. The folds of the full help hold both
    languages and the style rules show the one of the root, so the switch sends them nothing and an open fold stays open; the words
    of the marks, the refusals and the units follow the root's language as well."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    en = STRINGS["en"]
    f = bound(page, "rules_relabelled")
    language = fns_named(page, "review_texts")[0].inputs[0]
    assert f.targets == [(language._id, "change")] and f.queue is False and f.show_progress == "hidden"
    assert f.inputs == [language, *bound(page, "rules_typed").inputs[:N + 1]]
    assert [block.elem_id for block in f.outputs] == ["rules-changes", "rules-undo", "settings-buyer-note"]
    folds = [block for block in inside(section(page, "regels")) if getattr(block, "elem_classes", None) == ["ia-more-block"]]
    assert len(folds) == N + 1 and not [g for g in page.fns.values() for block in folds if block in g.outputs]     # round 2: and the look's
    changes, undo, note = f.fn("en", *typed(price_pct="3"), FILLED)
    assert en["rules_count:one"] in changes["value"] and changes["visible"] is True
    assert undo == {"__type__": "update", "value": en["rules_undo"], "visible": True} and note == {"__type__": "update", "elem_classes": ["answer"]}
    relabel = handler(page, "buyer_relabel")("en", "daily", "nl", "(new supplier)")
    infos = [update.get("info") for update in relabel if isinstance(update, dict) and update.get("info")]
    assert infos == [*[en[f"settings_short:{field}"] for field in BUYER_FIELDS], en["settings_supplier_language_info"]]   # the supplier form's one help line
    assert all("value" not in update for update in relabel if isinstance(update, dict) and update.get("info") and update.get("label") != en["settings_field:digest"]
               and update.get("label") != en["settings_field:language"])
    css = look.RULES_CSS
    assert ':root[lang="en"] .ia-more [lang="nl"]' in css and ':root:not([lang="en"]) .ia-more [lang="en"]' in css


def test_on_a_public_link_and_without_a_file_the_rules_have_no_new_handler(tmp_path, madeup_out):
    shared = tab(tmp_path / "share", madeup_out, share=True, **BUYER)[1]
    without = build_app(deps(tmp_path / "nofile", madeup_out))
    for other in (shared, without):
        assert not set(NEW) & {getattr(f.fn, "__name__", "") for f in other.fns.values()}
    own = tab(tmp_path / "own", madeup_out, **BUYER)[1]
    for name in NEW:
        assert len(fns_named(own, name)) == 1, name


# --- the style rules ---

def test_rules_css_is_written_in_style_variables_under_the_bans():
    """The rules of the section name colours, corners and shadows only as --ia-* variables, so that a look restyles them; they hold
    no hex colour, no !important, no overflow: hidden, no clip-path, no prefers-color-scheme, no address and no picture; and each
    rule is about the section's own classes and ids."""
    css = look.RULES_CSS
    assert css.strip() and css in look.PAGE_CSS
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", re.sub(r"#[a-z][\w-]*", "", css))
    for banned in ("!important", "overflow: hidden", "clip-path", "prefers-color-scheme", "http", "url(", "rgb(", "rgba(", "@import"):
        assert banned not in css, banned
    for selector in re.findall(r"^([^{}@/\n][^{}\n]*)\{", css, re.M):
        for part in re.split(r",(?![^()]*\))", selector):                     # not the commas inside :is(...)
            assert re.match(r"\s*(:root|\.block\.ia-|fieldset\.block\.ia-|\.ia-|#rules-|#settings-sections (#rules-|#look-choice |\.ia-)|#settings-sections\s*$)", part), part
    assert "position: sticky; bottom: 0;" in css
    assert ".answer" not in css.replace(".ia-answer", "")                       # the one rule of the class answer stays today's


def test_rules_css_gives_the_words_of_the_marks_and_units_in_both_languages():
    """The marks, the words of a refusal and the units are drawn by the style rules from words of aid/review/i18n.py, as strings of
    CSS on the root in the page's language (the load script names it on <html>), Dutch unless English is chosen; a field takes its
    unit and the words of its refusal by its classes (ia-unit-<unit>, ia-problem-<kind>), so that they turn with the language without
    a handler and stay through every event of the page library."""
    css = look.RULES_CSS
    nl, en = STRINGS["nl"], STRINGS["en"]
    [dutch] = re.findall(r"^:root \{([^}]*)\}", css, re.M)
    [english] = re.findall(r'^:root\[lang="en"\] \{([^}]*)\}', css, re.M)
    for strings, block in ((nl, dutch), (en, english)):
        assert f'--ia-rules-changed: "{strings["rules_changed"]}";' in block and f'--ia-rules-refused: "{strings["rules_refused"]}";' in block
        for unit in ("percent", "euro", "days", "cases", "working-days"):
            assert f'--ia-rules-unit-{unit}: "{strings[f"rules_unit:{unit}"]}";' in block, unit
        for kind in KINDS:
            assert f'--ia-rules-problem-{kind}: "{strings[f"settings_problem:{kind}"]}";' in block, kind
    for unit in UNITS.values():
        assert f".block.ia-unit-{unit} {{ --ia-unit: var(--ia-rules-unit-{unit}); }}" in css
    for kind in KINDS:
        assert f".block.ia-problem-{kind} {{ --ia-problem-words: var(--ia-rules-problem-{kind}); }}" in css
    assert "content: var(--ia-rules-changed)" in css and "content: var(--ia-rules-refused)" in css and "content: var(--ia-unit" in css
    assert "content: var(--ia-problem-words, none)" in css
    for tone in ("done", "info", "problem"):
        assert f".block.ia-answer.tone-{tone} .prose p::before" in css, tone


@pytest.mark.parametrize("name", NEW)
def test_each_new_handler_has_a_name_of_its_own(tmp_path, madeup_out, name):
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    assert len(fns_named(page, name)) == 1


@pytest.mark.parametrize("look_id", ("standaard", "grootboek", "glas", "glas-donker"))
def test_the_words_and_marks_of_the_section_hold_their_contrast_in_every_look(look_id):
    """The new words of the section on their grounds, in each look: "Meer uitleg" in the colour of a link (--ia-ring, which the looks
    give the links) on the section; the words of a mark on the tint of its tone; the words of a refusal under a field and the count of
    the changes on the section; and the icon of the answer's tone, its sign in the section's colour on the tone's colour, 4.5:1 as
    well, though a mark needs 3:1."""
    from aid.review import looks
    from aid.tests.test_settings_tab import contrast
    tokens = looks.look_tokens(look_id)
    pairs = [("--ia-ring", "--ia-surface"), ("--ia-ink", "--ia-attention-tint"), ("--ia-ink", "--ia-problem-tint"),
             ("--ia-problem", "--ia-surface"), ("--ia-ink", "--ia-surface"), ("--ia-muted", "--ia-surface"),
             ("--ia-surface", "--ia-done"), ("--ia-surface", "--ia-muted"), ("--ia-surface", "--ia-problem"),
             ("--ia-attention", "--ia-attention-tint"), ("--ia-problem", "--ia-problem-tint")]
    for one, two in pairs:
        assert contrast(tokens[one], tokens[two]) >= 4.5, (look_id, one, two)
    css = look.RULES_CSS
    assert "summary {" in css and "color: var(--ia-ring)" in css and "color: var(--ia-accent)" not in css


def test_the_focus_never_hides_behind_the_save_bar():
    """The save bar stays at the foot of the window while the section scrolls, so while the section is shown the page keeps room
    above the bar when it scrolls a field, a fold or a choice that the Tab key reaches into view: scroll-padding-bottom on the root
    (a scroll-margin of the fields alone does not do: the browser leaves a field that lies inside the window where it is, under the
    bar), of the bar's tallest height but at most 30 percent of the window. A long answer of a refusal does not make the bar taller
    than that room, since the answer scrolls within a height of its own, lower in a low window. The root's rule is not inside an
    @media rule, where the page library puts its own prefix before it, which no root matches."""
    css = look.RULES_CSS
    room = int(re.search(r"--ia-savebar-room: (\d+)px;", css.split(":root[lang")[0])[1])
    [rule] = re.findall(r"^(:root:has\(#rules-savebar\)[^{]*)\{ scroll-padding-bottom: min\(var\(--ia-savebar-room\), 30vh\); \}", css, re.M)
    assert ':not(:has([style*="display: none"] #rules-savebar))' in rule                  # not while another section or tab is shown
    assert "scroll-margin" not in css
    answer = re.search(r"^\.block\.ia-answer \{([^}]*)\}", css, re.M)[1]
    cap = int(re.search(r"max-height: (\d+)px;", answer)[1])
    assert "overflow-y: auto;" in answer and 60 <= cap and cap + 110 <= room <= 240
    low = css.split("@media (max-height: 719.98px) {")[1].split("\n}\n")[0]
    assert int(re.search(r"\.block\.ia-answer \{ max-height: (\d+)px; \}", low)[1]) < cap
    narrow = css.split("@media (max-width: 1099.98px), (max-height: 599.98px) {")[1].split("\n}\n")[0]
    assert ":root" not in narrow and ":root" not in low
    # In a narrow or low window, and so at 200 percent zoom, the bar stays at the foot of the window as design 7.3 asks (the gate of
    # Task 8 found it out of view there, below the section): it is lower, with less padding, smaller buttons, the save button at its
    # own width and the old and the new value of one change left out, so that it stays within the room kept for it.
    assert "position: static" not in css
    assert ".ia-savebar { gap: 4px 8px; padding: 8px 28px; }" in narrow
    assert "#settings-sections .ia-savebar > button { min-height: 36px; padding: 6px 12px; }" in narrow
    assert "#settings-sections .ia-savebar > button.primary { min-width: 0; }" in narrow
    assert ".ia-changes-detail { display: none; }" in narrow


def test_the_classes_of_the_rows_are_there_for_the_later_sections():
    """The plan's classes for the later sections (Tasks 4 to 6): ia-row for a form row, ia-row-narrow for a short field, ia-unit
    on a field's block with its unit after the field (its word from a modifier class ia-unit-<unit>), ia-help for a short help line
    (the page library's help of a row looks the same), ia-more for the fold of the full help, ia-savebar for a save bar whose buttons
    keep their size in any section of the settings tab, and ia-changed and ia-refused as the marks of a field."""
    css = look.RULES_CSS
    assert ".ia-help, .block.ia-row .info-text {" in css or ".block.ia-row .info-text, .ia-help {" in css
    assert ".block.ia-row.ia-unit > label.container::after {" in css
    assert "#settings-sections .ia-savebar > button {" in css and "#settings-sections #rules-savebar > button" not in css
    for name in ("ia-row-narrow", "ia-more", "ia-savebar", "ia-changed", "ia-refused"):
        assert f".{name}" in css, name


def test_the_mark_and_the_words_stand_right_under_the_field():
    """The mark of a change or a refusal and the words of a refusal stand in the field's own column right under its box (in the
    box's container, after the box), so that a label or a help line of several lines leaves no gap above them."""
    css = look.RULES_CSS
    mark = re.search(r"^\.block\.ia-row\.ia-changed > label\.container > \.input-container::before \{([^}]*)\}", css, re.M)[1]
    words = re.search(r"^\.block\.ia-row\.ia-refused > label\.container > \.input-container::after \{([^}]*)\}", css, re.M)[1]
    assert "content: var(--ia-rules-changed);" in mark and "order: 2;" in mark
    assert "content: var(--ia-problem-words, none);" in words and "order: 3;" in words and "color: var(--ia-problem);" in words
    assert "flex-wrap: wrap;" in re.search(r"^\.block\.ia-row > label\.container > \.input-container \{([^}]*)\}", css, re.M)[1]
    assert "validation-error" not in css


# --- P26: the two switches ---

def test_the_two_switches_of_p26_are_ticks_beside_the_rules_they_change(tmp_path, madeup_out):
    """"Leverdatum van de leverancier altijd overnemen" is a tick right under the margin of the delivery date, and "Afzender van de
    e-mail gebruiken" a tick right under the wait for an answer; each with its short help and its full help folded under it."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    fields = fields_of(page)
    assert all(isinstance(fields[field], gr.Checkbox) for field in BUYER_SWITCHES)
    assert not any(isinstance(fields[field], gr.Checkbox) for field in BUYER_FIELDS if field not in BUYER_SWITCHES)
    order = [name for block in inside(section(page, "regels")) for name, field in fields.items() if block is field]
    assert order.index("always_take_delivery_date") == order.index("lead_time_tolerance_days") + 1
    assert order.index("sender_as_supplier_address") == order.index("ask_wait_working_days") + 1
    nl, en = STRINGS["nl"], STRINGS["en"]
    assert (nl["settings_field:always_take_delivery_date"], en["settings_field:always_take_delivery_date"]) == (
        "Leverdatum van de leverancier altijd overnemen", "Always take over the supplier's delivery date")
    assert (nl["settings_field:sender_as_supplier_address"], en["settings_field:sender_as_supplier_address"]) == (
        "Geen e-mailadres bij de leverancier? Vraag de afzender van de e-mail", "No address for the supplier? Ask the sender of the e-mail")
    for field in BUYER_SWITCHES:
        for strings in (nl, en):
            assert strings[f"settings_help:{field}"] and "—" not in strings[f"settings_help:{field}"]


def test_a_switch_shows_on_and_off_in_the_save_bar():
    nl, en = STRINGS["nl"], STRINGS["en"]
    assert (nl["rules_on"], nl["rules_off"], en["rules_on"], en["rules_off"]) == ("aan", "uit", "on", "off")


def test_a_switch_is_set_as_a_rule_and_marked_when_changed():
    """A tick of P26 has its name in the weight of the other rules' names, and a changed tick carries the mark "Gewijzigd, nog niet
    opgeslagen" after its name, as a changed field carries it under its box (seen in a browser on 4 December 2026)."""
    css = look.RULES_CSS
    assert ".block.ia-row > label.checkbox-container > .label-text { font-weight: 600; color: var(--ia-ink); }" in css
    assert ".block.ia-row.ia-changed > label.checkbox-container::after { content: var(--ia-rules-changed);" in css
