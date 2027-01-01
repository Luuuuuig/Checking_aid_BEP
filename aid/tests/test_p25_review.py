"""Tests of P25 points 1 to 3 on the review page, the part that needs no layout (round 2 of the page redesign, plan of 4 December
2026, Task 3 part A): the points of one supplier's line that could not be paired as one group (point_groups of aid/review/points.py),
its heading and the sentence of its cause in both languages, the saver that puts a choice on every item of a group (group_saver),
and the marks on the two documents with the number of their point and a dashed edge for the lines of an unpaired line; then
(Task 3 part B) the block of such a line in the decision panel of layout B, its three choices, and the count of a block as one point.

The case of these tests is MU10 (purchase order 250110) run on the recorded reading with the quote of line 1 changed by one digit,
as MU10 was read before the repair of the quoted line (0659a2c), and with the item code of line 1 marked unsure by the reader
itself: since the repair of 7 December 2026 the aid finds a value that is printed once without its quote, so a wrong quote alone
no longer makes the code unsure. The item code of line 1 is then unsure, so line 1 is paired with no line of the purchase order
and gives five items "match uncertain". Made-up data only; the AI service is a stand-in client, and nothing leaves the PC."""
import io
import json
import math

import gradio
import pytest
from PIL import Image, ImageChops, ImageColor

from aid.pipeline import CaseResult, run_case
from aid.readers.llm_client import RecordedClient
from aid.readers.supplier_llm import read_supplier_document
from aid.review import look, view_case
from aid.review.app import LineMark, build_app, close_case, load_case_view
from aid.review.app import _decisions
from aid.review.app import FlagRow, Unpaired, _line_number
from aid.review.i18n import STRINGS
from aid.review.page import MARK_PAD, NUMBER_DISC, NUMBER_ROOM, PointGroup, _marked, group_words, numbered_marks, point_groups
from aid.review.points import points_of
from aid.sources.upload import open_upload_case
from aid.tests.conftest import deps
from aid.tests.css_rules import rule
from aid.tests.test_quoted_line import PRINTED, RECORDED, StandIn, quoting_line_1, recorded_answer
from aid.tests.test_review import boxed, handler_of

UNSURE = {"nl": "Regel 1 van de leverancier kon niet aan een regel van de inkooporder worden gekoppeld: de artikelcode kon niet zeker "
                "worden gelezen, dus is niets van deze regel vergeleken.",
          "en": "Line 1 of the supplier could not be paired with a line of the purchase order: its item code could not be read with "
                "certainty, so nothing of this line was compared."}
MISSING = {"nl": "Regel 1 van de leverancier kon niet aan een regel van de inkooporder worden gekoppeld: de artikelcode ontbreekt, "
                 "dus is niets van deze regel vergeleken.",
           "en": "Line 1 of the supplier could not be paired with a line of the purchase order: its item code is missing, so nothing "
                 "of this line was compared."}
OTHER = {"nl": "Regel 1 van de leverancier kon niet zeker aan een regel van de inkooporder worden gekoppeld, dus is niets van deze "
               "regel vergeleken.",
         "en": "Line 1 of the supplier could not be paired with certainty with a line of the purchase order, so nothing of this line "
               "was compared."}
HEADING = {"nl": "Regel 1: niet gekoppeld", "en": "Line 1: not paired"}
LINE_1 = ("RI1", "RI2", "RI3", "RI4", "RI5")         # price, quantity, unit, delivery date and line presence of line 1


def mu10(tmp_path, madeup_out, client):
    """The dependencies and the case of MU10, run with the reading of `client`."""
    d = deps(tmp_path, madeup_out)
    c = open_upload_case(d.settings.cases_root, [madeup_out / "MU10_conf.pdf"], "250110", "confirmation", d.clock())
    run_case(c, d.model_copy(update={"reader": lambda path, kind: read_supplier_document(path, client, kind)}))
    return d, c


def unsure_case(tmp_path, madeup_out):
    """MU10 with the code of line 1 unsure (see the module docstring)."""
    answer = json.loads(quoting_line_1(recorded_answer(madeup_out), PRINTED.replace("20,00", "21,00"), "5 %"))
    answer["lines"][0]["item_code"]["uncertain"] = True
    return mu10(tmp_path, madeup_out, StandIn(json.dumps(answer)))


def shown(d, c) -> tuple:
    """The outputs of show, the page's handler of the case chosen, for the case in Dutch."""
    return handler_of(build_app(d), "show").fn(c.case_id, "nl")


def rows_of(state: dict) -> list:
    return state["lists"]["flags"] + state["lists"]["uncompared"]


def reading_with(c, item_code: dict | None) -> None:
    """The recorded reading of the case (its step 02) with the item code of line 1 replaced; None leaves a step that is no reading."""
    path = c.root / "steps" / "02_read_document.json"
    if item_code is None:
        path.write_text("not a reading", encoding="utf-8")
        return
    reading = json.loads(path.read_text(encoding="utf-8"))
    reading["lines"][0]["item_code"] = item_code
    path.write_text(json.dumps(reading), encoding="utf-8")


def row(item_id: str, field: str = "price", line: str = "1") -> FlagRow:
    return FlagRow(item_id=item_id, field=field, line=line, po_value="", doc_value="", po_source="", doc_source="", thumbnail=None)


# --- one group for the points of one line ---

def test_five_uncertain_items_of_one_line_make_one_group(tmp_path, madeup_out):
    """P25 points 2 and 3: the five items "match uncertain" of the supplier's line 1 are one group, numbered 1, with the line and the
    cause the case's records give; the state show keeps the case in holds what the grouping reads. Every other item is a group of its
    own, and the groups are numbered in the order of the items, a group at its first item; rows that are no review item are left out."""
    d, c = unsure_case(tmp_path, madeup_out)
    result = CaseResult.model_validate_json((c.root / "steps" / "08_result.json").read_text(encoding="utf-8"))
    assert [(item.item_id, item.reason) for item in result.review_items] == [(item_id, "match uncertain") for item_id in LINE_1]
    state = shown(d, c)[7]
    assert set(state["unpaired"]) == set(LINE_1)
    assert point_groups(rows_of(state), state) == [PointGroup(number=1, item_ids=LINE_1, line=1, cause="unsure")]

    plain_deps, plain = mu10(tmp_path / "plain", madeup_out, RecordedClient(RECORDED))       # the reading as recorded: one price flag
    state = shown(plain_deps, plain)[7]
    assert state["unpaired"] == {} and point_groups(rows_of(state), state) == [PointGroup(number=1, item_ids=("RI1",), line=None, cause=None)]

    unpaired = {"unpaired": {item_id: Unpaired(doc_lines=(line,), line=int(line), cause="other")
                             for item_id, line in (("RI2", "3"), ("RI3", "4"), ("RI4", "3"), ("RI6", "4"))}}
    rows = [row("RI7"), row("RI2", "quantity"), row("RI1"), row("RI3"), row("RI4", "unit"), row("RI6", "unit"), row("M1"), row("U1")]
    assert point_groups(rows, unpaired) == [PointGroup(1, ("RI1",), None, None), PointGroup(2, ("RI2", "RI4"), 3, "other"),
                                            PointGroup(3, ("RI3", "RI6"), 4, "other"), PointGroup(4, ("RI7",), None, None)]
    assert point_groups(rows, {}) == [PointGroup(n, (f"RI{i}",), None, None) for n, i in enumerate((1, 2, 3, 4, 6, 7), 1)]


def test_a_settled_item_is_no_point_of_a_saved_case(tmp_path, madeup_out):
    """A review item is settled once the message it reports as not sent was sent after all (ruling C7): the page shows no row for it,
    and points_of, by which the lists count and name the points of a case, does not name it as something left to decide."""
    result = CaseResult.model_validate_json((mu10(tmp_path, madeup_out, RecordedClient(RECORDED))[1].root / "steps" / "08_result.json")
                                            .read_text(encoding="utf-8"))
    [item] = result.review_items
    unsent = item.model_copy(update={"item_id": "RI2", "finding_id": None, "reason": "message not sent", "field": None})
    both = result.model_copy(update={"review_items": [item, unsent]})
    assert [group.item_ids for group in points_of(both)] == [("RI1",), ("RI2",)]
    done = result.model_copy(update={"review_items": [item, unsent.model_copy(update={"settled": True})]})
    assert [group.item_ids for group in points_of(done)] == [("RI1",)]


def test_the_group_names_its_cause_in_one_sentence_in_both_languages(tmp_path, madeup_out):
    """The heading "Regel {n}: niet gekoppeld" / "Line {n}: not paired" and one plain sentence why nothing of the line was compared,
    word for word as the design (section 6) gives it; an ordinary point has neither."""
    d, c = unsure_case(tmp_path, madeup_out)
    state = shown(d, c)[7]
    [group] = point_groups(rows_of(state), state)
    for language in ("nl", "en"):
        heading, sentence = group_words(group, language)
        assert (heading, sentence) == (HEADING[language], UNSURE[language])
        assert sentence.endswith(".") and sentence.count(".") == 1
        assert STRINGS[language]["p25_unpaired:unsure"].format(n=1) == sentence
    assert group_words(PointGroup(number=2, item_ids=("RI6",), line=None, cause=None), "nl") == ("", "")
    assert group_words(PointGroup(number=2, item_ids=("RI6",), line=12, cause="missing"), "en")[0] == "Line 12: not paired"


def test_a_missing_code_and_another_cause_get_their_own_sentence(tmp_path, madeup_out):
    """The cause is read from the recorded reading of the case (its step 02): the supplier line's item code marked unsure, else
    missing, else any other cause; a reading that cannot be read gives the general sentence too. The three sentences differ."""
    d, c = unsure_case(tmp_path, madeup_out)
    assert {one.cause for one in load_case_view(c).unpaired.values()} == {"unsure"}
    found = {}
    for cause, item_code in (("missing", {"value": None, "text": None, "source": None, "uncertain": False}),
                             ("other", {"value": "KM-0101", "text": "KM-0101", "source": None, "uncertain": False}),
                             ("other", None)):
        reading_with(c, item_code)
        view = load_case_view(c)
        assert {item_id: (one.line, one.cause) for item_id, one in view.unpaired.items()} == {item_id: (1, cause) for item_id in LINE_1}
        [group] = point_groups(view.uncompared, {"unpaired": view.unpaired})
        found[cause] = {language: group_words(group, language)[1] for language in ("nl", "en")}
    assert found == {"missing": MISSING, "other": OTHER}
    assert len({UNSURE["nl"], MISSING["nl"], OTHER["nl"]}) == len({UNSURE["en"], MISSING["en"], OTHER["en"]}) == 3


# --- the choice of a group ---

def test_a_choice_through_group_saver_is_saved_on_every_item(tmp_path, madeup_out):
    """group_saver(case_id, item_ids) gives the saver of a group's choice: "Vragen" saves "ask" on every item of the group, in the
    decisions file and in the state the rows are shown from, and the group's note says it was saved; then "Onopgelost" replaces it on
    every item. A group offers keep, ask and unresolved only: "confirm" is refused and saves nothing, and no choice changes nothing."""
    d, c = unsure_case(tmp_path, madeup_out)
    page = build_app(d)
    state = handler_of(page, "show").fn(c.case_id, "nl")[7]
    save = page.group_saver(c.case_id, LINE_1)
    note, hint = save("ask", "nl", state)
    assert note["value"].startswith(STRINGS["nl"]["row_saved"]) and "refused" not in note["elem_classes"]
    assert {item_id: record["decision"] for item_id, record in _decisions(c).items()} == dict.fromkeys(LINE_1, "ask")
    assert {item_id: one["decision"] for item_id, one in state["decisions"].items()} == dict.fromkeys(LINE_1, "ask")
    note, _ = save("unresolved", "en", state)
    assert note["value"].startswith(STRINGS["en"]["row_saved"])
    assert {item_id: record["decision"] for item_id, record in _decisions(c).items()} == dict.fromkeys(LINE_1, "unresolved")
    lines = (c.root / "decisions.jsonl").read_text(encoding="utf-8").splitlines()
    note, _ = save("confirm", "nl", state)
    assert note["value"] == STRINGS["nl"]["refused"] and "refused" in note["elem_classes"]
    assert (c.root / "decisions.jsonl").read_text(encoding="utf-8").splitlines() == lines
    assert save(None, "nl", state) == ({"__type__": "update"}, {"__type__": "update"})


def test_keep_on_every_item_of_a_group_lets_the_case_close(tmp_path, madeup_out):
    """"Houden" on the group keeps the order's values on every item of the line, so the close sees each item decided as today and the
    case closes; with "Onopgelost" it stays in review."""
    d, c = unsure_case(tmp_path, madeup_out)
    page = build_app(d)
    state = handler_of(page, "show").fn(c.case_id, "nl")[7]
    page.group_saver(c.case_id, LINE_1)("unresolved", "nl", state)
    assert close_case(c, d).status == "review"
    page.group_saver(c.case_id, LINE_1)("keep", "nl", state)
    assert close_case(c, d).status == "closed"


# --- the marks ---

def test_marks_carry_the_number_of_their_point(tmp_path, madeup_out):
    """P25 point 1: each mark carries the number of its point (numbered_marks, by point_groups), and _marked draws it in a disc of
    24 pixels in the mark colour of attention in the page's margin left of the mark, with the number in white (smoothed at its edges,
    so nearly white); a mark with less than 30 pixels of margin on its left gets no disc. show draws the numbered marks: on MU10 as recorded, the one price flag is point 1 on
    both documents."""
    d, plain = mu10(tmp_path, madeup_out, RecordedClient(RECORDED))
    view = load_case_view(plain, d.store)
    page = shown(d, plain)
    state = page[7]
    numbered = numbered_marks(view.doc_marks, point_groups(rows_of(state), state))
    assert [(mark.item_id, mark.number, mark.dashed) for mark in numbered] == [("RI1", 1, False)]
    for images, pages, marks in ((page[1], view.doc_pages, view.doc_marks), (page[2]["value"], view.po_pages, view.po_marks)):
        [mark] = marks
        rendered = Image.open(io.BytesIO(pages[0])).convert("RGB")
        assert images[0].convert("RGB").tobytes() == _marked([rendered], [mark.model_copy(update={"number": 1})])[0].tobytes()

    edge, white = ImageColor.getrgb(look.TONES["attention"].mark), (255, 255, 255)
    blank = Image.new("RGB", (400, 200), white)
    box = (100.0, 100.0, 300.0, 112.0)
    [one], [two], [plain_mark] = (_marked([blank], [LineMark(page=1, box=box, item_id="RI1", number=n)]) for n in (1, 2, None))
    left, half = math.floor(box[0]) - MARK_PAD, NUMBER_DISC // 2
    centre = (left - (NUMBER_ROOM - half), round((box[1] + box[3]) / 2))
    assert one.getpixel((centre[0] - half + 2, centre[1])) == edge and one.getpixel((centre[0], centre[1] - half + 2)) == edge     # the disc
    assert any(min(one.getpixel((x, y))) >= 230 for x in range(centre[0] - 4, centre[0] + 5) for y in range(centre[1] - 6, centre[1] + 7))
    assert ImageChops.difference(one, two).getbbox() is not None                                                    # 1 is not 2
    assert ImageChops.difference(one, plain_mark).getbbox()[2] <= left                                              # only the disc
    assert ImageChops.difference(blank, plain_mark).getbbox()[0] == left                                            # no number: none
    tight = (10.0, 100.0, 300.0, 112.0)                                                                             # no margin
    assert (_marked([blank], [LineMark(page=1, box=tight, item_id="RI1", number=1)])[0].tobytes()
            == _marked([blank], [LineMark(page=1, box=tight, item_id="RI1")])[0].tobytes())


def test_a_number_stays_in_the_page_margin_beside_a_mark_that_starts_mid_page():
    """The plan's rule for the number: in the page's left margin beside the mark, left out where the page has no margin of 30
    pixels. A mark whose line starts in the middle of the page (a wrapped line, a second column) has its disc in the margin left of
    the page's ink, at the height of the mark, and never on the ink of the page; on a page whose ink starts at its very edge the
    disc is left out. Nothing of the page's ink changes but under the mark itself."""
    from PIL import ImageDraw

    edge, white = ImageColor.getrgb(look.TONES["attention"].mark), (255, 255, 255)
    page = Image.new("RGB", (400, 200), white)
    start = 300 - MARK_PAD                                                        # where the mark of a line at x 300 starts
    ImageDraw.Draw(page).rectangle((start - 40, 102, start - 2, 110), fill=(0, 0, 0))     # a word just left of the mark, on its line
    ImageDraw.Draw(page).rectangle((120, 40, 200, 48), fill=(0, 0, 0))           # the page's text starts at x 120
    mark = LineMark(page=1, box=(300.0, 100.0, 380.0, 112.0), item_id="RI1", number=1)
    [one] = _marked([page], [mark])
    [bare] = _marked([page], [mark.model_copy(update={"number": None})])
    assert one.crop((start - 45, 0, start, 200)).tobytes() == page.crop((start - 45, 0, start, 200)).tobytes()    # the word
    changed = ImageChops.difference(one, bare).getbbox()
    right = 120 - MARK_PAD - (NUMBER_ROOM - NUMBER_DISC)                          # the right side of the disc, in the margin
    assert changed is not None and changed[2] <= right and changed[0] >= right - NUMBER_DISC
    middle = (100 + 112) // 2
    assert one.getpixel((right - NUMBER_DISC + 2, middle)) == edge
    assert ImageChops.difference(one.crop((0, 0, start, 200)), page.crop((0, 0, start, 200))).getbbox()[1] >= middle - NUMBER_DISC // 2
    # the first value read from a line may have no point of its own (the unit of a price that does have one): the line keeps its number
    unit = mark.model_copy(update={"number": None, "item_id": "RI2"})
    assert _marked([page], [unit, mark])[0].tobytes() == _marked([page], [mark, unit])[0].tobytes() == one.tobytes()

    ImageDraw.Draw(page).rectangle((5, 150, 60, 158), fill=(0, 0, 0))            # ink at the page's edge: no margin of 30 pixels
    assert _marked([page], [mark])[0].tobytes() == _marked([page], [mark.model_copy(update={"number": None})])[0].tobytes()


def test_a_line_id_of_other_digits_is_named_by_its_place():
    """A line id that str.isdigit takes but int does not (a superscript two) is no number: the line is named by its place in the
    reading, and a reading without it gives no number, instead of an error that would stop the case from showing."""
    from aid.schema import DocLine, Document

    reading = Document(kind="confirmation", lines=[DocLine(line_id="a"), DocLine(line_id="\u00b2")])
    assert _line_number(None, ["\u00b2"]) is None
    assert _line_number(reading, ["\u00b2"]) == 2
    assert _line_number(None, ["7"]) == 7 and _line_number(None, []) is None


def test_the_candidate_lines_get_a_dashed_mark(tmp_path, madeup_out):
    """P25 point 3: the line of the supplier that could not be paired, and its candidate line of the purchase order, are marked on
    both documents, once each, with a dashed edge (LineMark.dashed): the edge of the mark has gaps, where a solid mark has none. show
    draws them with the number of their point."""
    d, c = unsure_case(tmp_path, madeup_out)
    view = load_case_view(c, d.store)
    po_pdf = c.read_step("po_versions")["versions"][0]["pdf_path"]
    assert [(mark.page, mark.item_id, mark.dashed, mark.number) for mark in view.doc_marks + view.po_marks] == [(1, "RI1", True, None)] * 2
    assert view.doc_marks[0].box == pytest.approx(boxed(c.input_files[0], 1, 8))
    assert view.po_marks[0].box == pytest.approx(boxed(po_pdf, 1, 8))
    page = shown(d, c)
    for images, pages, marks in ((page[1], view.doc_pages, view.doc_marks), (page[2]["value"], view.po_pages, view.po_marks)):
        rendered = Image.open(io.BytesIO(pages[0])).convert("RGB")
        numbered = [mark.model_copy(update={"number": 1}) for mark in marks]
        assert images[0].convert("RGB").tobytes() == _marked([rendered], numbered)[0].tobytes()

    edge = ImageColor.getrgb(look.TONES["attention"].mark)
    blank = Image.new("RGB", (400, 200), (255, 255, 255))
    box = (100.0, 100.0, 300.0, 112.0)
    [dashed], [solid] = (_marked([blank], [LineMark(page=1, box=box, item_id="RI1", dashed=flag)]) for flag in (True, False))
    top = math.floor(box[1]) - MARK_PAD
    along = [x for x in range(math.floor(box[0]) - MARK_PAD, math.ceil(box[2]) + MARK_PAD + 1)]
    assert {solid.getpixel((x, top)) for x in along} == {edge}
    assert edge in {dashed.getpixel((x, top)) for x in along} and len({dashed.getpixel((x, top)) for x in along}) > 1
    assert dashed.getpixel((150, 106)) == solid.getpixel((150, 106))                                              # the same ground


# --- the block in the decision panel of layout B (Task 3 part B) ---

def blocks(page, state: dict, language: str = "nl") -> list:
    """The blocks that the decision panel renders for the case of `state` in the language, in their order: each row with the HTML of
    what is decided on its left, and on its right the radio of its choice and under it its foot, whose last child is its note; with
    the save bound to the radio's input (gr.render, which a test can only reach through the page's own render function)."""
    from types import SimpleNamespace

    import gradio
    from gradio.context import LocalContext
    [renderable] = page.default_config.renderables
    token = LocalContext.blocks_config.set(page.default_config)
    try:
        renderable.apply(state, language)
    finally:
        LocalContext.blocks_config.reset(token)
    saves = [f for f in page.default_config.fns.values() if getattr(f, "rendered_in", None) is renderable]
    found = []
    for one in page.default_config.blocks[renderable.container_id].children:
        if "decision-row" not in (one.elem_classes or []):          # the count of the prices under a basis from elsewhere (basis_note)
            continue
        left, right = one.children
        [what] = left.children
        radio = right.children[0].children[0] if isinstance(right.children[0], gradio.layouts.Form) else right.children[0]
        foot = right.children[1]
        [save] = [f for f in saves if f.targets == [(radio._id, "input")]]
        then = [f for f in saves if f.trigger_after is not None and page.default_config.fns.get(f.trigger_after) is save]
        found.append(SimpleNamespace(row=one, what=what, radio=radio, foot=foot, note=foot.children[-1], save=save, then=then))
    return found


def called_handler(page, name: str):
    """The page's handler of that name, one the page binds when it is built, not one a render of the decision rows made."""
    return next(f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name and getattr(f, "rendered_in", None) is None)


def said(html: str) -> str:
    """The text of a block's HTML, its tags left out and its spaces made one."""
    import html as markup
    import re
    return re.sub(r"\s+", " ", markup.unescape(re.sub(r"<[^>]+>", " ", html))).strip()


CANDIDATES = {"nl": ("Inkooporder regel 1: Terugslagklep DN20 KM-0101 · 6 st · 20,00",
                     "Leverancier regel 1: Rückschlagventil DN20 KM-0101 · 6 Stk · 20,00 · 5 %"),
              "en": ("Purchase order line 1: Terugslagklep DN20 KM-0101 · 6 st · 20,00",
                     "Supplier line 1: Rückschlagventil DN20 KM-0101 · 6 Stk · 20,00 · 5 %")}


def test_five_uncertain_items_of_one_line_show_as_one_block(tmp_path, madeup_out):
    """P25 points 1 to 3 in layout B: the five items "match uncertain" of the supplier's line 1 show in the decision panel as one block
    (point_groups), numbered 1 as the marks on both documents are: its heading "Regel 1: niet gekoppeld", its state word, the sentence
    of its cause and the two candidate lines, the line of the purchase order and the supplier's, each with its description and its
    values as the documents print them. One radio for the block, keyed by the first item of the point. The documents stand before the
    decisions in the page, and the marks show draws carry the number of the point, dashed."""
    d, c = unsure_case(tmp_path, madeup_out)
    page = build_app(d)
    state = handler_of(page, "show").fn(c.case_id, "nl")[7]
    [block] = blocks(page, state)
    text = said(block.what.value)
    assert text.startswith(f"1 {HEADING['nl']} ")
    assert STRINGS["nl"]["point_open"] in text and UNSURE["nl"] in text
    assert all(line in text for line in CANDIDATES["nl"]), text
    assert text.index(HEADING["nl"]) < text.index(UNSURE["nl"]) < text.index(CANDIDATES["nl"][0]) < text.index(CANDIDATES["nl"][1])
    assert "decision-row" in block.row.elem_classes and block.radio.key == f"decision-{c.case_id}-RI1"
    assert block.radio.value is None and block.note.value == ""
    view = load_case_view(c, d.store)
    assert [(mark.dashed, mark.number) for mark in numbered_marks(view.doc_marks + view.po_marks, point_groups(rows_of(state), state))] == [(True, 1)] * 2
    ordered = [block.elem_id for block in page.blocks.values() if getattr(block, "elem_id", None) in ("review-docs", "review-panel")]
    assert ordered == ["review-docs", "review-panel"]


def test_the_block_offers_keep_ask_unresolved_only(tmp_path, madeup_out):
    """The block of a line that could not be paired offers exactly "Houden", "Vragen" and "Onopgelost" ("Keep", "Ask", "Unresolved"),
    the values keep, ask and unresolved, with no "Overnemen", since there is no single value to take over, and no tick of the
    article price; the page's script gives each short word its full sentence as its title, as on any point. Its radio's input runs
    the saver of the group (group_saver), with the radio, the language and the state, answering in the block's note and the hint,
    and the lines of what is left (left_counted) and of what a close does now (closing_told) follow it."""
    d, c = unsure_case(tmp_path, madeup_out)
    page = build_app(d)
    for language, words in (("nl", ("Houden", "Vragen", "Onopgelost")), ("en", ("Keep", "Ask", "Unresolved"))):
        state = handler_of(page, "show").fn(c.case_id, language)[7]
        [block] = blocks(page, state, language)
        assert block.radio.choices == list(zip(words, ("keep", "ask", "unresolved")))
        assert block.radio.interactive is True
        assert not any(isinstance(child, gradio.Checkbox) for child in block.foot.children)
        assert block.save.fn.__name__ == "group_saved"
        _, state_block, language_block = called_handler(page, "left_counted").inputs
        assert block.save.inputs == [block.radio, language_block, state_block]
        assert block.save.outputs == [block.note, called_handler(page, "show").outputs[8]]
        assert [f.fn.__name__ for f in block.then] == ["closing_told", "left_counted"]
        titles = json.dumps({one: {decision: STRINGS[one][decision] for decision in ("confirm", "keep", "ask", "unresolved", "sent", "resend")}
                             for one in ("nl", "en")}, ensure_ascii=False)
        assert titles in look.PAGE_JS


def test_keep_on_the_block_lets_the_case_close(tmp_path, madeup_out):
    """"Houden" chosen on the block, through the save its radio's input runs, keeps the order's values on every item of the line,
    so the close sees each item decided as today and the case closes; "Onopgelost" before it leaves the case in review. The note of
    the block says it was saved and that all is decided."""
    d, c = unsure_case(tmp_path, madeup_out)
    page = build_app(d)
    state = handler_of(page, "show").fn(c.case_id, "nl")[7]
    [block] = blocks(page, state)
    note, _ = block.save.fn("unresolved", "nl", state)
    assert close_case(c, d).status == "review"
    note, _ = block.save.fn("keep", "nl", state)
    assert note["value"] == f"{STRINGS['nl']['row_saved']} {STRINGS['nl']['effect_keep']} {STRINGS['nl']['row_all_decided']}"
    assert {item_id: record["decision"] for item_id, record in _decisions(c).items()} == dict.fromkeys(LINE_1, "keep")
    [block] = blocks(page, state)
    assert block.radio.value == "keep" and block.note.value == f"{STRINGS['nl']['row_saved']} {STRINGS['nl']['effect_keep']}"
    assert close_case(c, d).status == "closed"


def test_the_case_counts_a_block_as_one_point(tmp_path, madeup_out):
    """A block counts as one point everywhere on the page: the case's label in the case list ("regel", one word for its one point, and
    not "5× regel") and in the hidden dropdown "Zaak" ("1 punt", not five), the panel's title and the line of what is left under "Zaak afsluiten" ("Nog 1 punt te besluiten."), and the
    note of a saved choice; one choice on the block decides the point. The count is that of point_groups."""
    from aid.tests.test_review_layout_b import called

    nl = STRINGS["nl"]
    d, c = unsure_case(tmp_path, madeup_out)
    page = build_app(d)
    state = handler_of(page, "show").fn(c.case_id, "nl")[7]
    assert len(point_groups(rows_of(state), state)) == 1
    [listed] = [label for label, value in called(page, "case_list_followed", c.case_id, "nl")["review-case-list"]["choices"]
                if value == c.case_id]
    assert listed.split("\n")[1] == nl["start_open:line_presence"]
    [chosen] = [label for label, value in called(page, "refreshed", "nl", c.case_id)["Zaak"]["choices"] if value == c.case_id]
    assert f": {nl['item_one']}, " in chosen
    title = called(page, "case_titled", c.case_id, state, "nl")["review-case-title"]
    assert nl["review_case_line"].format(items=nl["item_one"], time="")[:-1] in title
    assert called(page, "left_counted", c.case_id, state, "nl") == {"review-left": nl["row_left_one"]}
    [block] = blocks(page, state)
    note, _ = block.save.fn("ask", "nl", state)
    assert note["value"].endswith(nl["row_all_decided"])
    assert called(page, "left_counted", c.case_id, state, "nl") == {"review-left": nl["row_all_decided"]}


def test_the_language_switch_keeps_the_block_and_its_choice(tmp_path, madeup_out):
    """Review Focus 2: with a case open that holds a decided block, the language switch renders the block again in the other language,
    its heading, its sentence, its candidate lines and its short words (whose titles the page's script sets in the language), with
    its choice standing and its note saying it is saved; the line of what is left keeps its count, through the switch's listener of
    layout B (review_b_relabelled)."""
    from aid.tests.test_review_layout_b import called

    d, c = unsure_case(tmp_path, madeup_out)
    page = build_app(d)
    state = handler_of(page, "show").fn(c.case_id, "nl")[7]
    [block] = blocks(page, state)
    block.save.fn("ask", "nl", state)
    for language, words in (("en", ("Keep", "Ask", "Unresolved")), ("nl", ("Houden", "Vragen", "Onopgelost"))):
        [block] = blocks(page, state, language)
        text = said(block.what.value)
        assert HEADING[language] in text and UNSURE[language] in text and all(line in text for line in CANDIDATES[language])
        assert block.radio.choices == list(zip(words, ("keep", "ask", "unresolved"))) and block.radio.value == "ask"
        assert block.note.value == STRINGS[language]["row_saved"]
        relabelled = called(page, "review_b_relabelled", language, c.case_id, state)
        assert relabelled["review-left"] == STRINGS[language]["row_all_decided"]
        assert STRINGS[language]["item_one"] in relabelled["review-case-title"]


def test_the_candidate_lines_stand_beside_their_side_names_with_their_values_whole(tmp_path, madeup_out):
    """The two candidate lines stand as the picture beoordelen-b-mu10 draws them: each side's name in a column of its own, quiet
    ("Inkooporder", "Leverancier"), and beside it the line, its number and description on the first line and its values on the
    second, each value whole (a span that does not break, so that "KM-0101" never parts at its hyphen); the rules are in the
    page's style, on its variables only."""
    d, c = unsure_case(tmp_path, madeup_out)
    page = build_app(d)
    for language in ("nl", "en"):
        strings = STRINGS[language]
        state = handler_of(page, "show").fn(c.case_id, language)[7]
        [block] = blocks(page, state, language)
        value = lambda text: f'<span class="ia-p25-value">{text}</span>'
        assert (f'<dl class="ia-p25-lines"><dt>{strings["po_value"]}</dt><dd>{strings["line_word"]} 1: Terugslagklep DN20<br>'
                f'{value("KM-0101")} · {value("6 st")} · {value("20,00")}</dd>'
                f'<dt>{strings["doc_value"]}</dt><dd>{strings["line_word"]} 1: Rückschlagventil DN20<br>'
                f'{value("KM-0101")} · {value("6 Stk")} · {value("20,00")} · {value("5 %")}</dd></dl>') in block.what.value
    beside = rule(view_case.CSS, ".decision-what .ia-p25-lines")
    assert (beside["display"], beside["grid-template-columns"]) == ("grid", "80px minmax(0, 1fr)")
    assert rule(view_case.CSS, ".decision-what .ia-p25-lines > dt")["color"] == "var(--ia-muted)"
    assert rule(view_case.CSS, ".decision-what .ia-p25-lines .ia-p25-value") == {"white-space": "nowrap"}


def test_items_decided_one_by_one_show_the_block_decided(tmp_path, madeup_out):
    """The items of a line that could not be paired that an older page decided one by one, each with a decision that stands but not
    one choice of the block for all (here "Overnemen" on each, which the block does not offer), show the block decided, as the line
    of what is left and the close see it: no choice of the block marked, the state word "Besloten" (the row's class
    decision-settled, whose rules hide "Te besluiten"), and the note "Opgeslagen." with the sentence that its items were decided
    one by one. One item decided alone leaves the block open, as the line of what is left does."""
    from aid.review.page import decision_text
    from aid.tests.test_review_layout_b import called

    d, c = unsure_case(tmp_path, madeup_out)
    page = build_app(d)
    assert decision_text(c, "RI1", "keep", False, "nl")[1]
    state = handler_of(page, "show").fn(c.case_id, "nl")[7]
    [block] = blocks(page, state)
    assert block.radio.value is None and block.note.value == "" and "decision-settled" not in block.row.elem_classes
    assert called(page, "left_counted", c.case_id, state, "nl") == {"review-left": STRINGS["nl"]["row_left_one"]}
    assert all(decision_text(c, item, "confirm", False, "nl")[1] for item in LINE_1)
    for language in ("nl", "en"):
        strings = STRINGS[language]
        state = handler_of(page, "show").fn(c.case_id, language)[7]
        [block] = blocks(page, state, language)
        assert block.radio.value is None and "decision-settled" in block.row.elem_classes
        assert block.note.value == f"{strings['row_saved']} {strings['p25_unpaired:apart']}"
        assert called(page, "left_counted", c.case_id, state, language) == {"review-left": strings["row_all_decided"]}
    assert STRINGS["nl"]["p25_unpaired:apart"] == "De onderdelen van dit punt zijn elk apart besloten."
    assert STRINGS["en"]["p25_unpaired:apart"] == "The parts of this point were each decided on their own."
    settled = ".decision-row.decision-settled:not(:has(input:checked))"
    assert rule(view_case.CSS, f"{settled} .ia-point-open") == {"display": "none"}
    assert rule(view_case.CSS, f"{settled} .ia-point-decided") == {"display": "inline"}
    assert close_case(c, d).status == "closed"


def outgoing_of(page, state: dict, language: str = "nl"):
    """The block with the id review-outgoing that the decision panel renders for the state (the fold of the message that closing sends)."""
    from gradio.context import LocalContext
    [renderable] = page.default_config.renderables
    token = LocalContext.blocks_config.set(page.default_config)
    try:
        renderable.apply(state, language)
    finally:
        LocalContext.blocks_config.reset(token)
    found = [one for one in page.default_config.blocks.values() if getattr(one, "elem_id", None) == "review-outgoing"]
    return found[-1] if found else None


def test_the_point_of_a_line_that_could_not_be_paired_shows_the_message_that_asking_sends(tmp_path, madeup_out):
    """A case with only a point of an unpaired line, "Vragen" chosen on it: the page shows the fold with the message that the close
    then sends (outgoing_messages), the choice's listener refreshes the fold, and the fold is empty when "Houden" is chosen."""
    from html import escape

    from aid.review.close import outgoing_messages
    d, c = unsure_case(tmp_path, madeup_out)
    d = d.model_copy(update={"settings": d.settings.model_copy(update={"supplier_emails": {"S10": "sales@s10.example.com"}})})
    page = build_app(d)
    from aid.review.app import decide
    for item in LINE_1:
        decide(c, item, "ask")
    state = handler_of(page, "show").fn(c.case_id, "nl")[7]
    fold = outgoing_of(page, state)
    [sent] = outgoing_messages(c, d)
    assert fold is not None and 'aria-label="Bericht dat bij afsluiten naar S10 gaat"' in fold.value and escape(sent.message.subject) in fold.value
    assert escape(sent.message.body.splitlines()[0]) in fold.value and "niet met zekerheid koppelen" in fold.value
    assert [f for f in page.default_config.fns.values() if f.outputs[:1] == [fold] and f.trigger_after is not None]
    for item in LINE_1:
        decide(c, item, "keep")
    state = handler_of(page, "show").fn(c.case_id, "nl")[7]
    assert outgoing_of(page, state).value == ""
