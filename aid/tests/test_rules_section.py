"""Tests of the section "Uw regels" in the settings redesign (plan of 3 December 2026, Task 3): each field in the sentence of its
rule with its full help behind the "?" of the rule, the marks of a changed and of a refused field, the count of the changes and
"Ongedaan maken" in the save bar at the foot of the section and the look of the answer of the save; and the style rules of the form
rows, the folds and the save bar of the other sections of the settings (RULES_CSS of aid/review/look.py). The HTML of the section and
its style rules have their tests in test_view_rules.py. The handlers of today (buyer_opened, save_buyer, buyer_relabel) keep their
wiring; the new ones are rules_typed, rules_undone, rules_checked, rules_after_fill and rules_relabelled, and a script in the browser
that keeps the focus in the save bar when "Ongedaan maken" goes."""
import html
import re

import pytest

from aid.review import look
from aid.review.buyer_settings import BUYER_FIELDS, BUYER_SWITCHES
from aid.review.i18n import STRINGS
from aid.review.layout import both
from aid.review.page import COMPACT_GROUPS, build_app, import_gradio
from aid.review.rules_view import rule_classes as classes          # the classes of a field in its sentence, then the marks given
from aid.tests.conftest import deps
from aid.tests.css_rules import rule
from aid.tests.test_settings_tab import BUYER, SHOWN, by_hand, handler, section, tab

FILLED = dict(zip(BUYER_FIELDS, SHOWN))
N = len(BUYER_FIELDS)                                  # the fields of the form: fourteen since P26
SAME = {"__type__": "update"}
NEW = ("rules_typed", "rules_undone", "rules_checked", "rules_after_fill", "rules_relabelled", "rules_settled")
SAVED, UNCHANGED = STRINGS["nl"]["settings_buyer_saved"], STRINGS["nl"]["settings_buyer_unchanged"]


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


def refusal(field: str, kind: str) -> list[str]:
    """The classes of a refused field: changed, refused, and the kind of its problem, whose words the style rules draw under it."""
    return classes(field, "ia-changed", "ia-refused", f"ia-problem-{kind}")


def typed(**changes) -> list:
    """The twelve texts of the form, BUYER as the page shows it with the changes typed over it."""
    return [changes.get(field, FILLED[field]) for field in BUYER_FIELDS]


# --- the rows and their help ---

def test_each_rule_field_stands_in_a_sentence_with_its_full_help_behind_the_question_mark(tmp_path, madeup_out):
    """Each field of "Uw regels" stands in the sentence of its rule, with today's label and one short help line, which the style rules
    keep for a screen reader; today's full help stands in the page beside it, behind the "?" of the rule's name, in both languages, so
    that opening it asks the server nothing. The field of the own addresses stands in the part of the test mode."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    fields = fields_of(page)
    # the rules stand in the order of the three headings of the page, with the two switches of P26 in the sentence of the delivery
    # date and right after the wait for an answer, and the language of the messages under the name and the address that end them
    assert list(fields) == [field for group, grouped in COMPACT_GROUPS for field in grouped]
    assert list(fields) == ["price_pct", "price_abs", "lead_time_tolerance_days", "always_take_delivery_date", "first_cases_review",
                            "ask_wait_working_days", "sender_as_supplier_address", "buyer_name", "buyer_email", "language",
                            "approver_email", "own_addresses", "digest", "digest_time"]
    for field, block in fields.items():
        assert block.label == nl[f"settings_field:{field}"] and block.info == nl[f"settings_short:{field}"], field
        assert block.elem_classes == classes(field), field
        sentence = block.parent
        while sentence.elem_classes != ["ia-rule-say"]:                      # the page library puts a field in a form of its own
            sentence = sentence.parent
        name, beside = sentence.parent.children
        assert sentence.parent.elem_classes == ["ia-rule"] and beside is sentence and isinstance(name, gr.HTML), field
        assert '<details class="ia-question' in name.value and "http" not in name.value, field
        for code, strings in STRINGS.items():                                   # both languages; the style rules show the page's
            assert f'<span lang="{code}">{html.escape(strings[f"settings_help:{field}"])}</span>' in name.value, (field, code)
    [own] = [block for block in inside(section(page, "regels")) if getattr(block, "elem_id", None) == "settings-own-addresses"]
    assert fields["own_addresses"] in inside(own) and [block for block in fields.values() if block in inside(own)] == [fields["own_addresses"]]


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
    assert nl["settings_short:price_pct"] == "De assistent wijzigt de prijs binnen dit percentage en het bedrag ernaast."
    assert nl["settings_short:ask_wait_working_days"] == "Zonder antwoord binnen deze tijd komt de zaak naar u."
    words = {"rules_more": ("Meer uitleg", "More explanation"), "rules_undo": ("Ongedaan maken", "Undo"),
             "rules_changed": ("Gewijzigd, nog niet opgeslagen", "Changed, not saved yet"), "rules_refused": ("Niet opgeslagen", "Not saved"),
             "rules_count:one": ("1 wijziging in Uw regels", "1 change in Your rules"),
             "rules_count:many": ("{count} wijzigingen in Uw regels", "{count} changes in Your rules"),
             "rules_empty": ("leeg", "empty")}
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
    # values longer than a line, as the own addresses are, stand in their field: the bar names the field alone and stays one line high
    many = ", ".join(f"s{n:02d}@example.com" for n in range(12))
    changes = f.fn(*typed(own_addresses=many), FILLED, {}, "", "nl")[N]["value"]
    assert f'<span class="ia-both ia-changes-detail">{both("settings_field:own_addresses")}</span>' in changes and "s05@" not in changes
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
    field being changed loses its mark of a refusal (and keeps its mark of a change). The words under the sentence are drawn by the style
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
    same press, first puts the focus on "Wijzigingen opslaan", so that the focus does not fall to the page when the pressed button
    goes. It does not scroll for it: in a narrow window the bar sticks to the foot of what scrolls, and the browser would move the
    rules, to bring a button into view that is in view already."""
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
    assert focus.queue is False and "http" not in focus.js and "preventScroll: true" in focus.js


def test_a_refused_field_is_marked_and_the_answer_says_why(tmp_path, madeup_out):
    """After a press of "Wijzigingen opslaan" the save of today still refuses and says why in the answer line; then rules_checked marks
    each refused field (ia-refused, beside its mark of a change, and ia-problem-<kind>, the kind of its problem, whose words of today
    the style rules draw under the sentence in the page's language), keeps the refusals in a state for rules_typed, and gives the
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
    # the reason stands under the field, so the answer of the bar only says that nothing is saved; a screen reader hears the fields too
    assert answer.startswith('Niet opgeslagen. <span class="ia-sr">') and nl["settings_problem:percent"] in answer.split('<span class="ia-sr">')[1]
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
    rules_after_fill takes the marks, the refusals and the count away, as nothing waits for a save (test_waiting.py: what does stays)."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    fill, after, typed_fn = bound(page, "buyer_opened"), bound(page, "rules_after_fill"), bound(page, "rules_typed")
    assert after.trigger_after == fill._id and after.inputs == [*fill.outputs[1:N + 2], typed_fn.inputs[N + 3]]
    assert after.outputs == [*typed_fn.outputs[:N + 2], typed_fn.inputs[N + 1]] and (after.queue, after.show_progress) == (False, "hidden")
    *marks, changes, undo, held = after.fn(*SHOWN, FILLED, "nl")
    assert changes["visible"] is False and [mark["elem_classes"] for mark in marks] == [classes(field) for field in BUYER_FIELDS]
    assert held == {}


# --- the save bar ---

def test_the_save_button_and_answer_stand_in_the_savebar(tmp_path, madeup_out):
    """The section's own save button and its answer line stand in a bar at the foot of the section (ia-foot), under the part of the
    section that scrolls and not in it, so that the bar never lies over a field; beside them the count of the changes and "Ongedaan
    maken", hidden while nothing is changed. The save keeps its name and its listener. The bar shows only while a rule is changed or a
    save is answered (rules_bar_shown, test_round2_compact.py)."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    nl = STRINGS["nl"]
    rules = section(page, "regels")
    [bar] = [block for block in inside(rules) if getattr(block, "elem_id", None) == "rules-savebar"]
    [scrolled] = [block for block in rules.children if getattr(block, "elem_id", None) == "rules-compact"]
    assert isinstance(bar, gr.Row) and bar.elem_classes == ["ia-foot"] and bar.parent is rules
    assert rules.children.index(bar) == rules.children.index(scrolled) + 1 and bar.visible is False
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
    help lines follow the fields' own relabel (buyer_relabel), and what is typed stays. The names of the rules with their full help and
    the words of the sentences stand in the page in both languages and the style rules show the one of the root, so the switch sends
    them nothing and an open help stays open; the words of the marks and the refusals follow the root's language as well."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    en = STRINGS["en"]
    f = bound(page, "rules_relabelled")
    language = fns_named(page, "review_texts")[0].inputs[0]
    assert f.targets == [(language._id, "change")] and f.queue is False and f.show_progress == "hidden"
    assert f.inputs == [language, *bound(page, "rules_typed").inputs[:N + 1]]
    assert [block.elem_id for block in f.outputs] == ["rules-changes", "rules-undo", "settings-buyer-note"]
    drawn = [block for block in inside(section(page, "regels")) if isinstance(block, import_gradio().HTML) and "ia-both" in (block.value or "")]
    assert sum("ia-rule-name" in block.value for block in drawn) == 11 and sum(block.elem_classes == ["ia-rule-words"] for block in drawn) == 13
    assert all(block.value.count('lang="nl"') == block.value.count('lang="en"') > 0 for block in drawn)
    assert not [g for g in page.fns.values() for block in drawn if block in g.outputs]
    changes, undo, note = f.fn("en", *typed(price_pct="3"), FILLED)
    assert both("rules_count:one") in changes["value"] and changes["visible"] is True
    # what the bar says of the changes stands in both languages, so that it is in the other one at once, as the rules above it are
    assert changes["value"] == f.fn("nl", *typed(price_pct="3"), FILLED)[0]["value"]
    assert undo == {"__type__": "update", "value": en["rules_undo"], "visible": True} and note == {"__type__": "update", "elem_classes": ["answer"]}
    relabel = handler(page, "buyer_relabel")("en", "daily", "nl", "(new supplier)")
    infos = [update.get("info") for update in relabel if isinstance(update, dict) and update.get("info")]
    assert infos == [*[en[f"settings_short:{field}"] for field in BUYER_FIELDS], en["settings_supplier_language_info"]]   # the supplier form's one help line
    assert all("value" not in update for update in relabel if isinstance(update, dict) and update.get("info") and update.get("label") != en["settings_field:digest"]
               and update.get("label") != en["settings_field:language"])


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
    """The rules of the folds and of the answers name colours, corners and shadows only as --ia-* variables, so that a look restyles
    them; they hold no hex colour, no !important, no overflow: hidden, no clip-path, no prefers-color-scheme, no address
    and no picture; and each rule is about the classes of the settings."""
    css = look.RULES_CSS
    assert css.strip() and css in look.PAGE_CSS
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", re.sub(r"#[a-z][\w-]*", "", css))
    for banned in ("!important", "overflow: hidden", "clip-path", "prefers-color-scheme", "http", "url(", "rgb(", "rgba(", "@import"):
        assert banned not in css, banned
    for selector in re.findall(r"^([^{}@/\n][^{}\n]*)\{", css, re.M):
        for part in re.split(r",(?![^()]*\))", selector):                     # not the commas inside :is(...)
            assert re.match(r"\s*(:root|\.block\.ia-answer|\.ia-more)", part), part
    assert ".answer" not in css.replace(".ia-answer", "")                       # the one rule of the class answer stays today's


def test_the_answer_of_a_save_has_the_sign_of_its_tone():
    """The answer line of a save starts with the sign of its tone in the colour of that tone (rules_checked gives it the class): a tick when
    it is saved, an "i" when nothing was changed, a warning when another supplier has to wait for a save and a cross when it is refused."""
    css = look.RULES_CSS
    for tone, colour in (("done", "done"), ("info", "muted"), ("attention", "attention"), ("problem", "problem")):
        found = rule(css, f".block.ia-answer.tone-{tone} .prose p::before")
        assert (found["content"], found["background"]) == ('""', f"var(--ia-{colour})"), tone
        assert f"var(--ia-sign-{tone})" in found.get("mask-image", found["mask"]), tone


def test_the_days_are_locked_while_every_later_date_is_taken_over(tmp_path, madeup_out):
    """With "altijd overnemen" ticked the days after the lead time count for nothing, so their field cannot be typed in, at each of the
    handlers that give the form its marks; it keeps its number, and another field is never locked. A number that was refused can always
    be changed."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    days = BUYER_FIELDS.index("lead_time_tolerance_days")
    typed_fn, checked, filled = (bound(page, name).fn for name in ("rules_typed", "rules_checked", "rules_after_fill"))
    for ticked in (True, False):
        form = typed(always_take_delivery_date=ticked)
        for shown in (typed_fn(*form, FILLED, {}, "", "nl"), checked(*form, FILLED, "", "nl"), filled(*form, FILLED, "nl")):
            assert shown[days]["interactive"] is not ticked and "value" not in shown[days]
            assert [i for i, update in enumerate(shown[:N]) if "interactive" in update] == [days]
    form = typed(always_take_delivery_date=True, lead_time_tolerance_days="x")
    assert checked(*form, FILLED, "", "nl")[days]["interactive"] is True
    by_hand(path, always_take_delivery_date=True)
    undone = bound(page, "rules_undone").fn("nl")
    assert (undone[days]["value"], undone[days]["interactive"]) == ("7", False)


@pytest.mark.parametrize("name", NEW)
def test_each_new_handler_has_a_name_of_its_own(tmp_path, madeup_out, name):
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    assert len(fns_named(page, name)) == 1


@pytest.mark.parametrize("look_id", ("standaard", "grootboek", "glas", "glas-donker"))
def test_the_words_and_marks_of_the_section_hold_their_contrast_in_every_look(look_id):
    """The words of the settings on their grounds, in each look: "Meer uitleg" in the colour of a link (--ia-ring, which the looks give
    the links) on the section; the words of a mark on the tint of its tone; the mark of a changed rule, the words of a refusal under
    its sentence and the count of the changes on the section; and the icon of the answer's tone, its sign in the section's colour on
    the tone's colour, 4.5:1 as well, though a mark needs 3:1."""
    from aid.review import looks
    from aid.tests.test_settings_tab import contrast
    tokens = looks.look_tokens(look_id)
    pairs = [("--ia-ring", "--ia-surface"), ("--ia-ink", "--ia-attention-tint"), ("--ia-ink", "--ia-problem-tint"),
             ("--ia-problem", "--ia-surface"), ("--ia-ink", "--ia-surface"), ("--ia-muted", "--ia-surface"),
             ("--ia-surface", "--ia-done"), ("--ia-surface", "--ia-muted"), ("--ia-surface", "--ia-problem"),
             ("--ia-attention", "--ia-attention-tint"), ("--ia-problem", "--ia-problem-tint"), ("--ia-attention", "--ia-surface")]
    for one, two in pairs:
        assert contrast(tokens[one], tokens[two]) >= 4.5, (look_id, one, two)
    css = look.RULES_CSS
    assert "summary {" in css and "color: var(--ia-ring)" in css and "color: var(--ia-accent)" not in css


def test_a_long_answer_scrolls_within_a_height_of_its_own():
    """The answer of a save stands beside its button in a bar at the foot: a long one of a refusal scrolls, so that it does not push the
    form out of the window, and in a low window it is lower still."""
    css = look.RULES_CSS
    answer = re.search(r"^\.block\.ia-answer \{([^}]*)\}", css, re.M)[1]
    cap = int(re.search(r"max-height: (\d+)px;", answer)[1])
    assert "overflow-y: auto;" in answer and 60 <= cap <= 80
    low = css.split("@media (max-height: 719.98px) {")[1].split("\n}\n")[0]
    assert 40 <= int(re.search(r"\.block\.ia-answer \{ max-height: (\d+)px; \}", low)[1]) < cap


def test_a_fold_of_help_shows_the_language_of_the_page():
    """A fold of help (ia-more) holds both languages and shows the one of the root, so that the language switch asks the server nothing."""
    css = look.RULES_CSS
    assert ':root[lang="en"] .ia-more [lang="nl"]' in css and ':root:not([lang="en"]) .ia-more [lang="en"]' in css


# --- P26: the two switches ---

def test_the_two_switches_of_p26_are_ticks_beside_the_rules_they_change(tmp_path, madeup_out):
    """"Leverdatum van de leverancier altijd overnemen" is a tick right after the margin of the delivery date, in the same sentence, and
    "Afzender van de e-mail gebruiken" a tick in the rule right under the wait for an answer; each keeps its label and its help."""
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
