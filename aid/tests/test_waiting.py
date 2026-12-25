"""Tests of what the buyer changed on the tab "Instellingen" and did not save (design of round 4, the part "Instellingen"): the notes of
aid/review/waiting.py, the fill of the tab that leaves these fields as they are, in "Uw regels", in the form of a supplier and in the
set-up pages of "Koppeling met Exact", and the words "1 niet opgeslagen" in the list at the left. The fill came back over what was typed
each time the buyer went to another tab of the bar and returned, without a word."""
from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest

from aid.review import look, rail, waiting
from aid.review.buyer_settings import BUYER_FIELDS
from aid.review.i18n import STRINGS
from aid.review.page import NEW_SUPPLIER, SUPPLIER_PARTS, import_gradio
from aid.review.rules_view import rule_classes
from aid.tests.css_rules import rule
from aid.tests.test_settings_tab import BUYER, SHOWN, by_hand, held, tab

NL, EN = STRINGS["nl"], STRINGS["en"]
SAME = {"__type__": "update"}
FILLED = dict(zip(BUYER_FIELDS, SHOWN))
N = len(BUYER_FIELDS)
UNSAVED = ["answer", "ia-answer", "tone-attention"]


@contextmanager
def open_page(name: str):
    """The handlers called inside belong to one open page, as the page library says it for an event of that page."""
    from gradio.context import LocalContext
    before = LocalContext.request.set(SimpleNamespace(session_hash=name))
    try:
        yield
    finally:
        LocalContext.request.reset(before)


@pytest.fixture
def on_a_page():
    with open_page(uuid4().hex):
        yield


def fn_of(page, name: str):
    [found] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
    return found


def form(**changes) -> list:
    """The fourteen texts of "Uw regels" as the page shows them, with the changes typed over them."""
    return [changes.get(field, FILLED[field]) for field in BUYER_FIELDS]


# --- the notes ---

def test_the_notes_are_of_one_open_page():
    """Two windows never see each other's fields, and a page loaded anew, which the library gives another name, starts from the file.
    Outside an event of a page nothing is noted."""
    notes = waiting.Waiting()
    with open_page("one"):
        assert notes.keep("rules", {"price_pct": "3"}) == {"price_pct": "3"} == notes.of("rules") and notes.of("supplier") == {}
    with open_page("two"):
        assert notes.of("rules") == {}
        notes.keep("rules", {"price_pct": "4"})
    with open_page("one"):
        assert notes.of("rules") == {"price_pct": "3"}
        notes.of("rules")["price_pct"] = "5"                                    # what is given is a copy
        assert notes.of("rules") == {"price_pct": "3"} and notes.keep("rules", {}) == {} == notes.of("rules")
    assert notes.keep("rules", {"price_pct": "6"}) == {"price_pct": "6"} and notes.of("rules") == {}


def test_the_notes_of_the_page_unused_longest_go_first():
    """A page that is closed says nothing, so the notes keep to a number of pages and stay small on a server that runs for weeks."""
    notes = waiting.Waiting()
    for page in range(waiting.PAGES + 1):
        with open_page(f"page {page}"):
            notes.keep("rules", {"price_pct": str(page)})
        with open_page("page 0"):
            notes.keep("rules", {"price_pct": "first"})                          # used after each other one
    kept = []
    for page in range(waiting.PAGES + 1):
        with open_page(f"page {page}"):
            kept.append(bool(notes.of("rules")))
    assert kept == [True, False] + [True] * (waiting.PAGES - 1)


def test_a_field_waits_while_it_differs_from_what_the_form_was_filled_with():
    """A space around a text is no change and an empty field is one with nothing in it, as a save reads them; a form of which the page
    knows no fill has nothing of the buyer in it."""
    notes = waiting.Waiting()
    with open_page("one"):
        assert notes.typed("po", {"po_label": "Order"}) == {}
        notes.filled("po", {"po_label": "Order", "date_label": None, "per_piece": False})
        assert notes.typed("po", {"po_label": " Order ", "date_label": "", "per_piece": False, "other": "x"}) == {}
        assert notes.typed("po", {"po_label": "Bestelling", "date_label": "", "per_piece": True}) == {"po_label": "Bestelling", "per_piece": True}
        assert notes.of("po") == {"po_label": "Bestelling", "per_piece": True}


# --- "Uw regels" ---

def test_a_rule_that_is_not_saved_stays_when_the_buyer_comes_back(tmp_path, madeup_out, on_a_page):
    """The fill of the tab leaves a changed rule as the buyer left it and gives every other one what the file says now; after it the
    changed one has its mark again and the save bar its count, also of a value that a save refused, with the reason."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    opened, typed, after = fn_of(page, "buyer_opened").fn, fn_of(page, "rules_typed").fn, fn_of(page, "rules_after_fill").fn
    at = {field: i for i, field in enumerate(BUYER_FIELDS)}
    assert opened("nl")[1:N + 1] == tuple(SHOWN)
    changed = form(ask_wait_working_days="5", price_pct="200")
    typed(*changed, FILLED, {}, "", "nl")
    by_hand(path, first_cases_review=4)
    values = opened("nl")[1:N + 2]
    assert values[at["ask_wait_working_days"]] == values[at["price_pct"]] == SAME and values[at["first_cases_review"]] == "4"
    assert values[N]["ask_wait_working_days"] == "3" and values[N]["first_cases_review"] == "4"          # what the file says: a change shows against it
    shown = form(ask_wait_working_days="5", price_pct="200", first_cases_review="4")
    *marks, changes, undo, refused = after(*shown, values[N], "nl")
    assert [field for field, mark in zip(BUYER_FIELDS, marks) if "ia-changed" in mark["elem_classes"]] == ["price_pct", "ask_wait_working_days"]
    assert NL["rules_count:many"].format(count=2) in changes["value"] and undo["visible"] is True and refused == {}
    # a save that refuses one of them: the refusal is kept as well
    answer = fn_of(page, "save_buyer").fn(*shown, values[N], "nl")[0]
    fn_of(page, "rules_checked").fn(*shown, values[N], answer, "nl")
    *marks, changes, undo, refused = after(*shown, opened("nl")[N + 1], "nl")
    assert marks[at["price_pct"]]["elem_classes"] == rule_classes("price_pct", "ia-changed", "ia-refused", "ia-problem-percent")
    assert refused == {"price_pct": ["200", "percent"]}


def test_a_rule_that_shows_the_value_of_the_file_is_not_sent_again(tmp_path, madeup_out, on_a_page):
    """The answer of the fill came after the first letters that the buyer typed, on a slow line or while the server was busy, and wrote
    over them. The page knows what the rules show, so it sends only what the file says otherwise now; after "Ongedaan maken" and after a
    save it still sends each value that the rules do not show."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    opened, after, at = fn_of(page, "buyer_opened").fn, fn_of(page, "rules_after_fill").fn, BUYER_FIELDS.index("first_cases_review")
    first = opened("nl")[1:N + 2]
    assert first[:N] == tuple(SHOWN)
    after(*first[:N], first[N], "nl")
    again = opened("nl")[1:N + 2]
    assert again[:N] == (SAME,) * N and again[N] == first[N]
    by_hand(path, first_cases_review=4)
    assert opened("nl")[1:N + 1] == tuple("4" if i == at else SAME for i in range(N))
    undone = fn_of(page, "rules_undone").fn("nl")                       # the rules show the 4 now, and then the file goes back
    assert undone[at]["value"] == "4" and opened("nl")[1 + at] == SAME
    by_hand(path, first_cases_review=0)
    assert opened("nl")[1 + at] == "0"
    typed = form(ask_wait_working_days="5")
    note, _, *values, filled = fn_of(page, "save_buyer").fn(*typed, first[N], "nl")
    fn_of(page, "rules_checked").fn(*values, filled, note, "nl")
    by_hand(path, ask_wait_working_days=3)
    assert opened("nl")[1 + BUYER_FIELDS.index("ask_wait_working_days")] == "3"


def test_own_addresses_wait_only_while_the_test_mode_shows_them(tmp_path, madeup_out, on_a_page):
    """Their row is hidden while the test mode is off and a save leaves them out, so the bar would count a change that the buyer does not
    see and cannot save: the fill gives them the file's value then."""
    path, page, _ = tab(tmp_path, madeup_out, **(BUYER | {"test_mode": True}))
    opened, typed, own = fn_of(page, "buyer_opened").fn, fn_of(page, "rules_typed").fn, 1 + BUYER_FIELDS.index("own_addresses")
    file = opened("nl")[own]
    typed(*form(own_addresses="a@example.com"), FILLED | {"own_addresses": file}, {}, "", "nl")
    assert opened("nl")[own] == SAME
    by_hand(path, test_mode=False)
    assert opened("nl")[own] == file


def test_own_addresses_stop_waiting_when_the_test_mode_goes_off_in_another_section(tmp_path, madeup_out, on_a_page):
    """The switch of the test mode stands in "Koppeling met Exact". Back in "Uw regels" the row was gone, while the bar and the list went on
    counting a change that the buyer could not see, and its save answered that nothing was changed. The section now lets go of it when it
    is chosen: the file's text is in the field again, and what else waits stays, with its count."""
    path, page, _ = tab(tmp_path, madeup_out, **(BUYER | {"test_mode": True}))
    typed, left, own = fn_of(page, "rules_typed").fn, fn_of(page, "rules_own_left"), BUYER_FIELDS.index("own_addresses")
    file = fn_of(page, "buyer_opened").fn("nl")[1 + own]
    filled = FILLED | {"own_addresses": file}
    for others, count in (({}, 0), ({"price_pct": "3"}, 1)):
        given = form(own_addresses="not an address", **others)
        by_hand(path, test_mode=True)
        typed(*given, filled, {"own_addresses": ["not an address", "email"]}, "", "nl")
        assert left.fn(*given, filled, "nl") == (SAME,) * (N + 3)                         # the test mode is on: the row shows it
        by_hand(path, test_mode=False)
        *fields, changes, undo, refused = left.fn(*given, filled, "nl")
        assert fields[own]["value"] == file and "ia-changed" not in fields[own]["elem_classes"] and all("value" not in one for at, one in enumerate(fields) if at != own)
        assert (changes["visible"], undo["visible"], refused) == (bool(count), bool(count), {}) and waiting.WAITING.of("rules") == others
        assert not count or rail.waiting_style("regels", 1) in changes["value"] and NL["settings_field:own_addresses"] not in changes["value"]
        assert left.fn(*form(**others), filled, "nl") == (SAME,) * (N + 3)                # and once is enough
    [shown] = [at for at, f in page.fns.items() if getattr(f.fn, "__name__", "") == "own_part_shown"]
    assert left.trigger_after == shown


def test_a_save_and_undo_leave_no_rule_waiting(tmp_path, madeup_out, on_a_page):
    """Both put what the file says in the rules, so the way back to the tab has nothing to keep and nothing to send."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    opened, typed = fn_of(page, "buyer_opened").fn, fn_of(page, "rules_typed").fn
    typed(*form(ask_wait_working_days="5"), FILLED, {}, "", "nl")
    assert [update["value"] for update in fn_of(page, "rules_undone").fn("nl")[:N]] == list(SHOWN)
    assert waiting.WAITING.of("rules") == {} and opened("nl")[1:N + 1] == (SAME,) * N
    typed(*form(ask_wait_working_days="5"), FILLED, {}, "", "nl")
    note, _, *values, filled = fn_of(page, "save_buyer").fn(*form(ask_wait_working_days="5"), FILLED, "nl")
    fn_of(page, "rules_checked").fn(*values, filled, note, "nl")
    assert list(values) == form(ask_wait_working_days="5") and waiting.WAITING.of("rules") == {} and opened("nl")[1:N + 1] == (SAME,) * N


def test_the_list_at_the_left_counts_the_rules_that_are_not_saved(tmp_path, madeup_out):
    """The bar of the changes carries the words of the list, so that they come and go with the count itself."""
    page = tab(tmp_path, madeup_out, **BUYER)[1]
    typed = fn_of(page, "rules_typed").fn
    changes = typed(*form(ask_wait_working_days="5", price_pct="3"), FILLED, {}, "", "nl")[N]["value"]
    assert rail.waiting_style("regels", 2) in changes
    assert "<style" not in typed(*form(), FILLED, {}, "", "nl")[N]["value"]


# --- "Leveranciers" ---

S07 = {"name": "S07", "email": "sales@s07.example.com", "lead_time": "10", "review": False, "off": False, "incoterm": False, "price": False, "language": ""}


def parts_of(**changes) -> list:
    return [(S07 | changes)[part] for part in SUPPLIER_PARTS]


def test_a_supplier_that_is_not_saved_stays_open_when_the_buyer_comes_back(tmp_path, madeup_out, on_a_page):
    """The form keeps its supplier and what was typed or ticked in it, every other field gets what the file says, and the form is not
    closed; once nothing waits the fill empties and closes it as before."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    opened, typed, emptied = fn_of(page, "buyer_opened"), fn_of(page, "supplier_typed").fn, fn_of(page, "supplier_form_emptied").fn
    assert typed("S07", "S07", *parts_of(email="orders@s07.example.com", off=True), S07, "") == (rail.waiting_style("leveranciers", 1), SAME)
    by_hand(path, supplier_lead_times={"S07": 15})
    dropdown, name, *parts, filled = opened.fn("nl")[N + 3:-1]
    assert "value" not in dropdown and name == SAME and emptied() == SAME
    assert dict(zip(SUPPLIER_PARTS, parts)) == {"email": SAME, "lead_time": "15", "review": False, "off": SAME, "incoterm": False, "price": False, "language": ""}
    assert filled["lead_time"] == "15" and filled["email"] == "sales@s07.example.com"
    assert typed("S07", "S07", *parts_of(), S07, "") == ("", SAME)                                  # typed back: nothing waits
    assert opened.fn("nl")[N + 3]["value"] == NEW_SUPPLIER and emptied() == {"__type__": "update", "visible": False}


def test_a_supplier_that_the_file_lost_is_not_kept(tmp_path, madeup_out, on_a_page):
    """The supplier whose change waits was taken out of the file meanwhile: there is nothing left to change, so the form is emptied, nothing
    waits any more and the next press on a row opens that supplier."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    fn_of(page, "supplier_typed").fn("Nobody", "Nobody", *parts_of(email="x@example.com"), S07 | {"name": "Nobody"}, "")
    assert fn_of(page, "buyer_opened").fn("nl")[N + 3]["value"] == NEW_SUPPLIER and waiting.WAITING.of("supplier") == {}


def test_another_supplier_waits_until_the_form_is_saved_or_closed(tmp_path, madeup_out, on_a_page):
    """A press on another row, or on "Leverancier toevoegen", threw away what was typed. It leaves the form as it is now and says what to
    do under its buttons, in both languages, since it stands there until the buyer does it; a press on the row of the same supplier says
    nothing. The line goes once nothing waits."""
    gr = import_gradio()
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    typed, picked, added = (fn_of(page, name).fn for name in ("supplier_typed", "supplier_row_picked", "supplier_added"))
    typed("S07", "S07", *parts_of(email="orders@s07.example.com"), S07, "")
    for language, said in (("nl", "S07 is nog niet opgeslagen. Sla op, of druk op Sluiten."), ("en", "S07 is not saved yet. Save it, or press Close.")):
        kept, note = picked(gr.EventData(None, {"supplier": "S01"}), language)
        assert kept == SAME and note["elem_classes"] == UNSAVED and f'<span lang="{language}">{said}</span>' in note["value"]
        *same, again, confirm, opener = added(language)
        assert same == [SAME] * len(same) and (again, confirm, opener) == (note, SAME, SAME)
        assert typed("S07", "S07", *parts_of(email="orders@s07.example.com"), S07, note["value"])[1] == SAME
        assert typed("S07", "S07", *parts_of(), S07, note["value"])[1] == {"__type__": "update", "value": "", "elem_classes": ["answer"]}
        typed("S07", "S07", *parts_of(email="orders@s07.example.com"), S07, "")
    assert picked(gr.EventData(None, {"supplier": "S07"}), "nl")[1] == ""
    # the marks of a refused value stay with the form
    assert fn_of(page, "supplier_refusals_gone").fn() == (SAME,) * 4


def test_a_new_supplier_waits_by_the_name_typed(tmp_path, madeup_out, on_a_page):
    gr = import_gradio()
    page = tab(tmp_path, madeup_out, **BUYER)[1]
    typed, picked = fn_of(page, "supplier_typed").fn, fn_of(page, "supplier_row_picked").fn
    new = {"name": NEW_SUPPLIER, "email": "", "lead_time": "", "review": False, "off": False, "incoterm": False, "price": False, "language": ""}
    nothing = [new[part] for part in SUPPLIER_PARTS]
    for name, said in (("Bakker & Zn", "Bakker &amp; Zn is nog"), (" ", "De nieuwe leverancier is nog"),
                       ("M*Sud* <b>_Zn_", "M&#42;Sud&#42; &lt;b&gt;&#95;Zn&#95; is nog")):          # the line draws Markdown: no sign of the name is lost
        typed(NEW_SUPPLIER, name, "x@example.com", *nothing[1:], new, "")
        assert f'<span lang="nl">{said}' in picked(gr.EventData(None, {"supplier": "S01"}), "nl")[1]["value"]
    assert typed(NEW_SUPPLIER, "Bakker", *nothing, new, "")[0] and not typed(NEW_SUPPLIER, " ", *nothing, new, "")[0]
    # a form that is being filled for another supplier than the one chosen holds nothing of the buyer
    assert typed("S01", "S07", *parts_of(email="x@example.com"), S07, "") == ("", SAME)


def test_sluiten_drops_what_was_typed_and_leaves_no_row_the_chosen_one(tmp_path, madeup_out, on_a_page):
    """The words of the line promise it: "Sluiten" empties the form, puts the dropdown on no supplier, takes the marks and the note away,
    and nothing waits any more. It writes nothing."""
    path, page, _ = tab(tmp_path, madeup_out, **BUYER)
    before = held(path)
    fn_of(page, "supplier_typed").fn("S07", "S07", *parts_of(email="no address"), S07, "")
    left = fn_of(page, "supplier_form_left")
    dropdown, name, *parts, filled, note, waits = left.fn("nl")
    assert dropdown["value"] == NEW_SUPPLIER and (name["value"], *parts) == ("", "", "", False, False, False, False, "") and filled["name"] == NEW_SUPPLIER
    assert (note, waits) == ("", "") and waiting.WAITING.of("supplier") == {} and held(path) == before
    close = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == "supplier-form-close"]
    assert left.targets == [(close[0]._id, "click")] and left.queue is False
    assert fn_of(page, "supplier_marks_left").trigger_after == left._id and fn_of(page, "supplier_marks_left").fn()[-1] == {}


def test_the_notes_of_the_form_follow_the_handler_of_its_marks(tmp_path, madeup_out):
    """Two handlers of one event that both keep its last call for later start each other without end, so the one that notes what waits
    comes after the one of the marks and is not bound to the same event; the four ticks have no marks, and a handler of their own."""
    page = tab(tmp_path, madeup_out, **BUYER)[1]
    typed, ticked, kept = (fn_of(page, name) for name in ("supplier_typed", "supplier_ticked", "supplier_refusals_kept"))
    assert typed.trigger_after == kept._id and typed.trigger_mode != "always_last" and kept.trigger_mode == "always_last"
    assert fn_of(page, "supplier_settled").trigger_after == fn_of(page, "save_supplier")._id
    assert ticked.inputs == typed.inputs and ticked.outputs == typed.outputs and not {typed.queue, ticked.queue, kept.queue} - {False}
    fields = {block._id for block in typed.inputs[1:8]}                                  # the name, the address, the lead time and the ticks
    listened = [target for f in page.fns.values() if f.trigger_mode == "always_last" for target in f.targets if target[0] in fields]
    assert len(listened) == len(set(listened)) >= 7


# --- "Koppeling met Exact" ---

@pytest.mark.parametrize("opened, typed, first, change", [
    ("exact_numbers_opened", "exact_numbers_typed", "words", "PO, Zending"), ("export_opened", "export_typed", "po_number", "Order"),
    ("articles_opened", "articles_typed", "code", "Artikel nr")])
def test_a_set_up_that_is_not_saved_stays_when_the_buyer_comes_back(tmp_path, madeup_out, on_a_page, opened, typed, first, change):
    """The fill of a set-up page leaves the field that the buyer changed and fills the others; typed back, nothing waits any more."""
    page = tab(tmp_path, madeup_out, **BUYER)[1]
    fill, note = fn_of(page, opened), fn_of(page, typed)
    given = [None] * (len(fill.inputs) - 1)
    fields = len(note.inputs)
    before = [update["value"] if isinstance(update, dict) else update for update in fill.fn(*given, "nl")[:fields]]
    note.fn(change, *before[1:])
    shown = fill.fn(*given, "nl")[:fields]
    assert "value" not in shown[0] and [update["value"] if isinstance(update, dict) else update for update in shown[1:]] == before[1:]
    if "choices" in shown[0]:                                                # a dropdown still offers the column that was chosen
        assert change in [choice[1] for choice in shown[0]["choices"]]
    note.fn(*before)
    again = fill.fn(*given, "nl")[0]
    assert (again["value"] if isinstance(again, dict) else again) == before[0]


def test_the_set_up_of_the_order_pdf_stays_with_its_title_row(tmp_path, madeup_out, on_a_page):
    """The words of the title row and the meaning of each belong together, so they stay as one; a label typed stays by itself."""
    page = tab(tmp_path, madeup_out, **BUYER)[1]
    fill, note, found = fn_of(page, "exact_opened"), fn_of(page, "exact_typed"), fn_of(page, "exact_title_typed")
    values = [update["value"] if isinstance(update, dict) and "value" in update else update for update in fill.fn("nl")]
    form_now = values[1:1 + len(note.inputs)]
    row = note.inputs.index([block for block in note.inputs if type(block).__name__ == "State"][0])
    note.fn("Ordernummer", *form_now[1:])
    shown = fill.fn("nl")
    assert shown[1] == SAME and shown[2] == values[2] and shown[1 + row] == values[1 + row]
    found.fn(*form_now[:row], ["Artikel", "Aantal"], "item_code", "quantity", *form_now[row + 3:])
    shown = fill.fn("nl")
    assert shown[1] == values[1] and shown[1 + row] == shown[2 + row] == shown[3 + row] == SAME
    assert note.inputs == found.inputs and note.trigger_mode == "always_last" and note.queue is False and found.queue is False


# --- the list at the left ---

def test_the_words_of_the_list_stand_under_the_name_of_the_section():
    """The triangle of what waits for the buyer and the count, in both languages, for the section named; nothing while nothing waits."""
    style = rail.waiting_style("regels", 1)
    assert style.startswith("<style>") and '[data-tab-id="regels"]' in style and "--ia-attention" in style
    assert '--ia-rail-state: "1 niet opgeslagen"' in style and ':root[lang="en"] ' in style and '"1 not saved"' in style
    assert '"2 niet opgeslagen"' in rail.waiting_style("leveranciers", 2) and rail.waiting_style("regels", 0) == ""
    # "Leveranciers" has its number of suppliers in the text after its name, so the words stand in the other one, under the name
    at = '#settings-sections > .tab-wrapper > [role="tablist"] > [data-tab-id="leveranciers"]'
    before = rule(look.RAIL_CSS, f"{at}::before")
    assert (before["content"], before["order"], before["position"]) == ("var(--ia-rail-state)", "1", "static")
    assert rule(look.RAIL_CSS, f"{at}::after")["content"] == "var(--ia-rail-count)" and rule(look.RAIL_CSS, at)["flex-direction"] == "column"
    # in the row of a narrow window too, where the other generated texts are gone and the count stood under the name
    row = "(max-width: 1099.98px)"
    assert rule(look.RAIL_CSS, at, row)["display"] == "grid"
    assert rule(look.RAIL_CSS, f"{at}::before", row) == {"display": "block", "grid-column": "1 / span 2", "grid-row": "2"}
    assert rule(look.RAIL_CSS, f"{at}::after", row) == {"position": "static", "grid-column": "2", "grid-row": "1"}
