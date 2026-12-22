"""Tests of the settings tab in its compact form, in which each section fits one window of 1366 x 768. "Uw regels" as rows of a label,
a field and a short help line under three headings, the full help of each rule behind a "?" (a script of the page, no server call),
the save bar shown only while something is changed, at the right of the first heading; "Leveranciers" with its form hidden until a
row is picked or "Leverancier toevoegen" is pressed, and a close button; "Postvak en AI", "Koppeling met Exact" and "Stand van de
assistent" compact, the samples of Exact's parts in a frame that scrolls inside itself, and the log of the assistant exactly fifteen
lines. The compact form has four handlers of its own, rules_bar_shown, supplier_form_opened, supplier_form_closed and
compact_relabelled, and its own style rules (COMPACT_CSS of aid/review/look.py); the other handlers of the tab keep their wiring."""
import re
from html import escape as escape_html

from aid.review import look
from aid.review.buyer_settings import BUYER_FIELDS
from aid.review.i18n import STRINGS
from aid.review.page import COMPACT_GROUPS, import_gradio, suppliers_table_html
from aid.tests.helpers import shown_headings
from aid.tests.test_settings_tab import BUYER, SHOWN, section, tab

FILLED = dict(zip(BUYER_FIELDS, SHOWN))
NL, EN = STRINGS["nl"], STRINGS["en"]
GROUPS = ("handle", "messages", "digest")
# always_take_delivery_date stands under the margin of the delivery date, sender_as_supplier_address under the wait for an answer
ORDER = ("price_pct", "price_abs", "lead_time_tolerance_days", "always_take_delivery_date", "first_cases_review",
         "ask_wait_working_days", "sender_as_supplier_address", "buyer_name", "buyer_email", "approver_email", "own_addresses",
         "digest", "digest_time", "language")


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


def compact_css() -> str:
    return look.COMPACT_CSS


def compact_js() -> str:
    """The block of the compact settings tab in PAGE_JS, from its comment to the first block another part of the page appends after it
    (a constant *_JS of look.py, such as _REVIEW_JS), so that a test of this block does not read the blocks of other parts."""
    js = look.PAGE_JS
    start = js.index("// Instellingen compact:")
    later = [js.index(block) for name, block in vars(look).items()
             if name.endswith("_JS") and name != "PAGE_JS" and isinstance(block, str) and js.find(block) > start]
    return js[start:min(later, default=len(js))]


# --- Uw regels ---

def test_rules_stand_under_three_headings_in_order(tmp_path, madeup_out):
    """The section shows three headings of its own, in Dutch and in English, each over its rules: what the assistant may handle itself,
    then questions, messages and approval (the own addresses of the test mode among them), then the digest with its time on one row,
    the language and the look. The four headings of the settings groups (settings_group) stay on the page as hidden carriers of their
    relabel; the control "Uiterlijk" stands last."""
    gr = import_gradio()
    page = built(tmp_path, madeup_out)
    assert [NL[f"compact_group:{group}"] for group in GROUPS] == [
        "Wat de assistent zelf mag afhandelen", "Vragen, berichten en fiattering", "Dagoverzicht, taal en uiterlijk"]
    assert [EN[f"compact_group:{group}"] for group in GROUPS] == [
        "What the assistant may handle itself", "Questions, messages and approval", "Digest, language and look"]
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
    assert [block.elem_id for block in heads] == [f"rules-head-{group}" for group in GROUPS]          # each under a name of its own
    shown = [block for block in inside(rules) if getattr(block, "label", None) in labels]
    flat = inside(rules)
    for at, (group, names) in enumerate(COMPACT_GROUPS):       # each heading before its own rules and after those of the group before
        first = shown[ORDER.index(names[0])]
        assert flat.index(heads[at]) < flat.index(first)
        if at:
            assert flat.index(shown[ORDER.index(COMPACT_GROUPS[at - 1][1][-1])]) < flat.index(heads[at])
    row = by_id(page, "rules-digest-row")
    assert isinstance(row, gr.Row) and [block.label for block in inside(row) if getattr(block, "label", None) in labels] == [
        NL["settings_field:digest"], NL["settings_field:digest_time"]]
    head = by_id(page, "rules-first-head")
    assert isinstance(head, gr.Row) and head.children[0] is heads[0] and head.children[-1] is by_id(page, "rules-savebar")
    assert by_id(page, "look-part") in flat and flat.index(by_id(page, "look-part")) > flat.index(shown[ORDER.index("language")])


def test_the_save_bar_shows_only_with_a_change(tmp_path, madeup_out):
    """The save bar stands at the right of the first heading, hidden while nothing is changed: rules_bar_shown, chained after each of
    the four handlers that give the count of the changes (rules_typed, rules_settled, rules_undone, rules_checked), shows it while the
    count says something and hides it while the count is empty and the answer line is empty. A key typed, a value pasted (the change
    of a field), "Ongedaan maken" and a refused save, each as its own handler answers it."""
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
    checked = bound(page, "rules_checked").fn(*refused, FILLED, NL["settings_buyer_refused"], "nl")
    assert fn(checked[len(BUYER_FIELDS)]["value"], NL["settings_buyer_refused"])["visible"] is True
    css = compact_css()
    assert "#settings-sections #rules-savebar {" in css and "position: static;" in css.split("#settings-sections #rules-savebar {")[1].split("}")[0]


def test_a_save_keeps_its_answer_in_view(tmp_path, madeup_out):
    """A save that succeeds empties the count of the changes; the bar stays in view while its answer line holds an answer
    ("Opgeslagen...", or a refusal), so that the answer of the save is read and the focused "Regels opslaan" stays in the page,
    until the next change empties a saved answer, "Ongedaan maken" empties it, or the language switch clears it (rules_bar_shown is
    chained after buyer_relabel too), and when the form is filled anew as the tab is chosen (after rules_after_fill)."""
    page = built(tmp_path, madeup_out)
    fn = bound(page, "rules_typed")
    shown = fns_named(page, "rules_bar_shown")
    show = shown[0].fn
    assert show("", NL["settings_buyer_saved"]) == {"__type__": "update", "visible": True}
    assert show("", EN["settings_buyer_saved"])["visible"] is True and show("  ", "  ")["visible"] is False
    values = [FILLED[field] if field != "price_pct" else "5" for field in BUYER_FIELDS]
    typed = fn.fn(*values, FILLED, {}, NL["settings_buyer_saved"], "nl")         # the next change empties a saved answer
    assert typed[-1]["value"] == "" and show(typed[len(BUYER_FIELDS)]["value"], "")["visible"] is True
    befores = {bound(page, name)._id: name for name in ("buyer_relabel", "rules_after_fill")}
    assert sorted(befores[f.trigger_after] for f in shown if f.trigger_after in befores) == ["buyer_relabel", "rules_after_fill"]
    assert len(shown) == 6


def test_undo_puts_the_focus_back_on_the_field(tmp_path, madeup_out):
    """"Ongedaan maken" hides the bar with the button that had the focus; a script of the browser, chained after the bar's
    rules_bar_shown that follows rules_undone, puts the focus on the field typed in last (which the page's script notes as keys
    come), or on the first rule field, so that a keyboard keeps its place."""
    page = built(tmp_path, madeup_out)
    undone = bound(page, "rules_undone")
    [after_undo] = [f for f in fns_named(page, "rules_bar_shown") if f.trigger_after == undone._id]
    [back] = [f for f in page.fns.values() if f.fn is None and f.trigger_after == after_undo._id]
    assert "#rules-compact" in back.js and ".focus(" in back.js and "iaRuleTyped" in back.js and back.queue is False
    js = compact_js()
    assert "iaRuleTyped" in js and "#rules-compact" in js


def test_a_refused_answer_wraps_on_a_line_of_its_own():
    """The answer of a refused save is never cut: the answer line has no height of its own, and while it holds a refusal (tone
    problem) the bar takes a whole line under the first heading, where the answer wraps."""
    css = compact_css()
    for rule in re.findall(r"[^{}]*#rules-savebar[^{}]*\{[^}]*\}", css):
        if "ia-answer" in rule or "settings-buyer-note" in rule:
            assert "max-height" not in rule, rule
    assert re.search(r"#rules-first-head:has\(#settings-buyer-note\.tone-problem\) \{[^}]*flex-wrap: wrap;", css)
    assert re.search(r"#rules-first-head:has\(#settings-buyer-note\.tone-problem\) > #rules-savebar \{[^}]*flex: 1 1 100%;", css)


def media_blocks(css: str) -> list[tuple[str, str]]:
    """The @media blocks of a style sheet: (the condition, the body)."""
    found, at = [], 0
    while (start := css.find("@media", at)) >= 0:
        open_at = css.index("{", start)
        depth, end = 1, open_at + 1
        while depth:
            depth += {"{": 1, "}": -1}.get(css[end], 0)
            end += 1
        found.append((css[start + 6:open_at].strip(), css[open_at + 1:end - 1]))
        at = end
    return found


WIDE_AND_HIGH = "(min-width: 1100px) and (min-height: 600px)"


def test_window_height_caps_hold_only_in_a_wide_and_high_window():
    """A frame whose height follows the window's (the fields and the column choices of Exact's parts, their samples, the table
    of the suppliers) is capped only in a window of at least 1100 x 600 CSS px; in a narrower or lower one, and so at 200 percent
    zoom, it is as high as its content and the page scrolls, as the page's other rules for a narrow window have it, so that no frame
    shrinks to nothing."""
    css = compact_css()
    outside = css
    for condition, body in media_blocks(css):
        outside = outside.replace(body, "")
        if "100vh" in body:
            assert condition == WIDE_AND_HIGH, condition
    assert "100vh" not in outside
    [(_, wide)] = [block for block in media_blocks(css) if block[0] == WIDE_AND_HIGH]
    for frame in ("#exact-po-step-2", "#exact-export-step-2", "#exact-articles-step-2", ".ia-suppliers-scroll", "#exact-block .ia-scroll"):
        assert frame in wide, frame


def test_the_look_control_wraps_in_a_narrow_window():
    """Below 1200 px the control "Uiterlijk" stands under its label and its four choices wrap, as the other segmented controls."""
    css = compact_css()
    narrow = "".join(body for condition, body in media_blocks(css) if condition == "(max-width: 1199.98px)")
    assert "#look-part fieldset.block.ia-row > .wrap { grid-column: 1; grid-row: 2; flex-wrap: wrap; }" in narrow
    assert "#rules-digest-row { flex-wrap: wrap; }" in narrow


def test_rule_rows_have_the_widths_of_the_design():
    """In a window of 1366 px and more a rule row is a label of 292 px, the field with its unit in 316 px (a number's field of 84 px
    and its unit, with 20 px between them) and the short help line with its "?" in the rest, whatever the section's own width; the
    digest, "vanaf" and its time share one row that does not wrap."""
    css = compact_css()
    assert "--ia-cols: 292px 84px 212px minmax(0, 1fr);" in css          # the field's 316 px: a number of 84, its unit in the rest
    assert "cqw" not in css
    assert re.search(r"#rules-digest-row \{[^}]*flex-wrap: nowrap;", css)


def test_the_look_and_the_test_mode_keep_their_help_behind_a_question_mark(tmp_path, madeup_out):
    """The help of the control "Uiterlijk" and that of the switch of the test mode (in "Koppeling met Exact") are folded right after
    their control, in both languages, so that the page's script puts a "?" after them; the line of "Uiterlijk" shows a short line of
    the style rules in the page's language, and the switch's own help line only its "?"."""
    gr = import_gradio()
    page = built(tmp_path, madeup_out)
    look_part = by_id(page, "look-part")
    flat = inside(look_part)
    fold = flat[-1]
    assert isinstance(fold, gr.HTML) and "ia-more-block" in fold.elem_classes
    for code in STRINGS:
        assert STRINGS[code]["look_choice_help"] in fold.value
    place = by_id(page, "exact-overview-switch")
    blocks = inside(place)
    [switch] = [block for block in blocks if isinstance(block, gr.Checkbox)]
    folds = [block for block in blocks if isinstance(block, gr.HTML) and "ia-more-block" in (block.elem_classes or [])]
    assert len(folds) == 1 and blocks.index(switch) < blocks.index(folds[0])
    for code in STRINGS:
        assert escape_html(STRINGS[code]["tryout_switch_help"]) in folds[0].value
    js = compact_js()
    assert "#exact-overview-switch" in js
    css = look.PAGE_CSS
    for code in STRINGS:
        assert f'--ia-compact-look: "{STRINGS[code]["compact_look"]}";' in css
    assert [NL["compact_look"], EN["compact_look"]] == ["Alleen in deze browser.", "In this browser only."]


def test_the_own_addresses_field_grows_to_two_lines():
    """The field of the own addresses of the test mode is not held to one line: two addresses that wrap stay readable. It holds at most
    three lines and scrolls inside itself, so that a long list (the demonstration's 23 addresses) does not push the section out of the
    window (test_page_fit.py)."""
    css = compact_css()
    assert "#settings-own-addresses .block.ia-row textarea { max-height: 72px; overflow-y: auto; }" in css
    assert "#settings-own-addresses .block.ia-row textarea { max-height: 34px" not in css


def test_the_supplier_table_keeps_its_column_widths_and_wraps_a_long_name():
    """The columns of the table of the suppliers have fixed widths (a fixed layout), so that a long name wraps in its column and never
    pushes the other columns out of view."""
    css = compact_css()
    assert "table-layout: auto" not in css and ".ia-suppliers td { white-space: nowrap; }" not in css and "th.ia-col-name, " not in css


def test_the_supplier_question_closes_like_the_rule_question():
    """The "?" beside the search of the suppliers closes on Escape and on a click elsewhere, as the "?" of a rule; its popover opens
    to the left of the "?", so that it stays in the window."""
    js = compact_js()
    assert "details.ia-question[open]" in js
    css = compact_css()
    [rule] = re.findall(r"\.ia-question\[open\] > p \{[^}]*\}", css)
    assert "right: 0;" in rule and "left: 0" not in rule and "max-width: calc(100vw - 48px);" in rule


def test_the_mailbox_save_bar_follows_the_open_step():
    """The save bar of the steps 1 to 4 of "Postvak en AI" stands right under the step that is open, by the order of the column's
    parts, so that "Postvak opslaan" stays inside its step."""
    css = compact_css()
    for step in (1, 2, 3):
        assert f":has(> #mail-step-{step} > .label-wrap.open) > #mailbox-savebar {{ order: 1; }}" in css
        for later in range(step + 1, 5):
            assert f":has(> #mail-step-{step} > .label-wrap.open) > #mail-step-{later} {{ order: 2; }}" in css
        assert f":has(> #mail-step-{step} > .label-wrap.open) > #mailbox-savebar ~ * {{ order: 2; }}" in css


def test_the_fields_of_part_1_scroll_in_a_faded_frame_above_their_buttons(tmp_path, madeup_out):
    """In part 1 of Exact the fields of step 2 stand in a frame of their own that scrolls and fades out at its foot, so that a cut
    row reads as more below, and the buttons of the steps stand under that frame, always in view."""
    page = built(tmp_path, madeup_out)
    for elem_id in ("exact-po-step-2", "exact-export-step-2", "exact-articles-step-2"):     # and the column choices of parts 2 and 3
        assert {"ia-scroll", "ia-fade"} <= set(by_id(page, elem_id).elem_classes or []), elem_id
    css = compact_css()
    assert "#exact-po-main { max-height" not in css and "#exact-step-nav-po { position: sticky" not in css


def test_the_page_script_watches_the_settings_only():
    """The page's script of the "?" watches the settings' sections only, once per frame of the browser, and not every change of
    the whole page (the timer of Beoordelen redraws often); it gives each rule field its label alone as its name, so that the "?"
    inside the label does not join the field's name."""
    js = compact_js()
    assert "observe(document.body" not in js and "requestAnimationFrame" in js and "getElementById('settings-sections')" in js
    assert "aria-labelledby" in js


def test_every_rule_keeps_its_full_help_behind_the_question_mark(tmp_path, madeup_out):
    """Every rule has its full help, in both languages, in the fold right after its field; the page's script puts a "?" after the short
    help line of each row that has such a fold, which opens it as a popover under the line (aria-expanded, Escape and a click elsewhere
    close it), with no call to the server; the style rules hide the fold's own head only where the "?" stands, so that without the
    script the fold stays an ordinary fold with its head."""
    gr = import_gradio()
    page = built(tmp_path, madeup_out)
    labels = {NL[f"settings_field:{field}"]: field for field in BUYER_FIELDS}
    for block in inside(section(page, "regels")):
        field = labels.get(getattr(block, "label", None))
        if field is None:
            continue
        holder = block.parent if type(block.parent).__name__ == "Form" else block      # the page library's form around a field
        siblings = holder.parent.children
        fold = siblings[siblings.index(holder) + 1]
        assert isinstance(fold, gr.HTML) and "ia-more-block" in fold.elem_classes, field
        assert all(re.sub(r"\s+", " ", STRINGS[code][f"settings_help:{field}"]).replace('"', "&quot;")[:40] in fold.value
                   or STRINGS[code][f"settings_help:{field}"][:20] in fold.value for code in STRINGS), field
    block = compact_js()
    for needed in ("ia-help-q", "aria-expanded", "aria-controls", "Escape", "ia-more-block", "details", "summary span[lang="):
        assert needed in block, needed
    css = compact_css()
    assert ".form:has(.ia-help-q) + .block.ia-more-block" in css
    assert re.search(r"\.form:has\(\.ia-help-q\) \+ \.block\.ia-more-block \.ia-more > summary \{ display: none; \}", css)


# --- Leveranciers ---

def test_the_supplier_form_opens_on_a_row_and_on_add_and_closes(tmp_path, madeup_out):
    """The form of one supplier is hidden until a row of the table is picked or "Leverancier toevoegen" is pressed:
    supplier_form_opened, chained after supplier_row_picked and supplier_added, shows it, and supplier_form_closed, on the form's own
    close button beside its title, hides it again. Neither reads or writes the settings file."""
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


def test_the_supplier_table_takes_the_full_width_without_a_form():
    """The table of the suppliers grows to the full width of the section while the form is hidden, and stands in a frame that
    scrolls inside itself (ia-scroll) with its head fixed; its rows are 32 px without lines; the search, the count, the "?" with
    the help of the section and "Leverancier toevoegen" stand on one line above it."""
    rows = [["S01", "s01@example.com", 10, False, False], ["S02", "", "", True, False]]
    drawn = suppliers_table_html(rows, None, "", NL)
    assert drawn.startswith('<div class="ia-suppliers-scroll ia-scroll">')
    css = compact_css()
    assert "#suppliers-list { flex: 1 1 0; min-width: 0; max-width: none; }" in css
    assert "#supplier-form { flex: 0 0 360px;" in css and "border-left: 1px solid var(--ia-line);" in css
    assert ".ia-suppliers thead th { position: sticky; top: 0;" in css
    assert ".ia-suppliers td { height: 32px; padding: 6px 8px; border-bottom: 0; }" in css
    assert "#settings-sections .ia-suppliers-scroll { max-height:" in css and "overflow: auto;" in css


def test_the_supplier_help_stands_behind_a_question_mark(tmp_path, madeup_out):
    """The help line of the section stays on the page as the hidden carrier of its relabel; its words, in both languages, stand behind a
    "?" beside the count of the suppliers, as a fold whose language follows the page's."""
    gr = import_gradio()
    page = built(tmp_path, madeup_out)
    help_fold = by_id(page, "suppliers-help-q")
    assert isinstance(help_fold, gr.HTML)
    for code in STRINGS:
        assert STRINGS[code]["settings_suppliers_help"][:30] in help_fold.value
    [carrier] = [block for block in inside(section(page, "leveranciers")) if isinstance(block, gr.Markdown)
                 and block.value == NL["settings_suppliers_help"]]
    assert carrier.visible is False
    head = by_id(page, "suppliers-head")
    ids = [getattr(block, "elem_id", None) for block in inside(head)]
    assert ids.index("suppliers-search") < ids.index("suppliers-count") < ids.index("suppliers-help-q") < ids.index("suppliers-add")


# --- Postvak en AI, Koppeling met Exact, Stand van de assistent ---

def test_postvak_steps_show_one_line_summaries(tmp_path, madeup_out):
    """The introduction of "Postvak en AI" is one line with "Meer uitleg" holding the whole introduction (both languages in the
    page, the style rules show the page's); each of the five steps is one line: its mark, its title with its result, the word of its
    state and "Openen", drawn by the style rules from the class of its tone, in the page's language; no line between steps."""
    gr = import_gradio()
    page = built(tmp_path, madeup_out)
    intro = by_id(page, "mailbox-intro")
    assert isinstance(intro, gr.HTML)
    for code in STRINGS:
        assert STRINGS[code]["compact_mail_intro"] in intro.value and STRINGS[code]["settings_intro"][:40] in intro.value
    carrier = [block for block in inside(section(page, "koppelingen")) if isinstance(block, gr.Markdown) and block.value == NL["settings_intro"]]
    assert len(carrier) == 1 and carrier[0].visible is False
    css = compact_css()
    for tone in ("done", "attention", "problem", "info"):
        assert f"#settings-sections .ia-step.ia-step-{tone} > button.label-wrap::before {{ content: var(--ia-compact-state-{tone});" in css
        for code in STRINGS:
            assert STRINGS[code][f"compact_state:{tone}"]
    assert "#settings-sections#settings-sections .ia-step { max-width: none; border-bottom: 0; }" in css          # the full width, no line
    assert "#settings-sections#settings-sections .ia-step > button.label-wrap::after { content: var(--ia-compact-open)" in css
    assert "#settings-sections#settings-sections #mail-step-1 { border-top: 0; }" in css
    assert [NL[f"compact_state:{tone}"] for tone in ("done", "attention", "problem", "info")] == ["Klaar", "Nog te doen", "Probleem", "Niet nodig"]
    assert [EN[f"compact_state:{tone}"] for tone in ("done", "attention", "problem", "info")] == ["Done", "To do", "Problem", "Not needed"]


def test_exact_part_views_put_the_sample_in_a_scroll_frame(tmp_path, madeup_out):
    """In the parts of "Koppeling met Exact" the sample (and the choices of its columns) stands in a frame that scrolls inside
    itself (ia-scroll), so that the stepper, the step's fields and its buttons fit one window; the overview's introduction is one
    line with "Meer uitleg"."""
    gr = import_gradio()
    page = built(tmp_path, madeup_out)
    for elem_id in ("exact-po-sample", "exact-export-sample", "exact-articles-sample"):
        block = by_id(page, elem_id)
        assert {"ia-scroll", "ia-fade"} <= set(block.elem_classes or []), elem_id         # a cut row reads as more below
    css = compact_css()
    assert "#exact-block .ia-scroll { max-height:" in css and "overflow: auto;" in css.split("#exact-block .ia-scroll {")[1].split("}")[0]
    intro = by_id(page, "exact-intro-line")
    for code in STRINGS:
        assert STRINGS[code]["compact_exact_intro"] in intro.value and STRINGS[code]["exact_intro"][:40] in intro.value


def test_the_stand_log_is_fifteen_lines(tmp_path, madeup_out):
    """The log of "Stand van de assistent" shows exactly fifteen whole lines of 20 px and scrolls inside itself; its refresh and its
    answer stand on the line of the section's purpose."""
    page = built(tmp_path, madeup_out)
    log = by_id(page, "assistant-log")
    assert (log.lines, log.max_lines) == (15, 15)
    css = compact_css()
    assert "#assistant-log textarea { line-height: 20px;" in css
    assert "#assistant-refresh-row { position: absolute;" in css


def test_the_language_switch_relabels_the_compact_words(tmp_path, madeup_out):
    """One listener of the compact form on the language switch, outside the queue, gives the three headings and the close button of the
    supplier's form in the other language; the words drawn by the style rules (the states of the steps, "vanaf") are strings of the
    page's root in both languages, and the folds hold both languages."""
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
        assert f'--ia-compact-from: "{STRINGS[code]["compact_from"]}";' in css
        assert f'--ia-compact-state-done: "{STRINGS[code]["compact_state:done"]}";' in css
        assert root in css
