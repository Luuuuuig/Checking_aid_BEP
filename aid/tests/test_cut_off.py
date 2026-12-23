"""Tests of the rule of a scan whose page is cut off at its bottom edge (aid/readers/cut_off.py, and the pipeline's rule C01 of
aid/pipeline.py, "A scan cut off at its edge"; package P31, Task 15; section 6.4 of the design of 7 December 2026).

With the setting scan_reading on, the intake places a scan by the text of its searchable copy, and its case reads the copy as it reads a PDF
with a text layer. A scan whose picture ends where its table does not, so that the item lines stop at its bottom edge and the lines under the
edge are not on the document, used to leave the order lines under the edge unmatched, and the rules asked the supplier about a line missing
(R07) that the supplier had confirmed. These tests hold that such a scan goes to the buyer as a whole case, with a reason of its own in both
languages and nothing asked or prepared, and that no scan whose last line only stands low on its page is taken for one:

- the rule itself, on copies made with a stand-in for the engine, so that the page and its boxes are exact: the edge of the rule, one item
  line alone, a page without one, a footer, two pages, a code that stands inside another;
- the thirteen practice scans of aid/practice/scans read with the real engine: only s08, cut off under its second line, is cut off, and s13,
  whose last line stands low on its page with paper under it, is not;
- the pipeline, end to end, over the practice scans placed by the intake (with the helpers of the tests of the checks of a scan, aid/tests/
  test_scan_checks.py): the whole case to the buyer under C01 with the evidence in the case folder and in the audit, also when the reading has
  the line that is not on the scan; the setting off, a PDF with text and a scan that is not cut off as before; the reason on the page and in
  the digest in both languages and in the table of the manual.

No test calls an AI service or the network. The real engine is that of aid/readers/ocr_text.py, asked once for each picture of the test
session (Replaying of aid/tests/test_scan_checks.py).
"""
import json
from datetime import date
from pathlib import Path

import pytest
from PIL import Image

from aid import pipeline
from aid.comparison import Findings, Match
from aid.notify import build_digest
from aid.pipeline import SCAN_CUT_OFF, SCAN_CUT_RULE, SCAN_CUT_STEP, run_case
from aid.practice import make
from aid.practice.make import SCANS, expected
from aid.readers.cut_off import NEXT_ROW, CutOff, cut_off
from aid.readers.ocr_text import Reading, Segment, searchable_copy
from aid.review.app import load_case_view, page_rows
from aid.review.i18n import STRINGS, reason_label
from aid.sources.upload import open_upload_case
from aid.tests.conftest import REPO_ROOT, deps
from aid.tests.helpers import answer_from_spec
from aid.tests.test_ocr_text import box, made_from, with_stand_in
from aid.tests.test_scan_checks import ocr, outcome, run, said  # noqa: F401  (ocr and said are fixtures of that module)

CODES = ["KM-0001", "KM-0002", "KM-0003"]
POINTS = 72 / 200                                                                    # the points of a pixel of a picture at 200 dpi
CUT, LOW, SHARP = SCANS / "s08_cut_MU01.pdf", SCANS / "s13_low_last_line_MU01.pdf", SCANS / "s01_sharp_MU01.pdf"
LABEL = {"nl": ("De scan is afgesneden: regels onder de rand staan er niet op. De assistent vroeg de leverancier niets en bereidde niets voor: "
                "controleer de orderbevestiging zelf, of vraag de leverancier om een volledige scan."),
         "en": ("The scan is cut off: lines below the edge are not on it. The assistant asked the supplier nothing and prepared nothing: "
                "check the confirmation yourself, or ask the supplier for a complete scan.")}


# --- the rule, on pages made with a stand-in for the engine ---

def table(*tops: int, code: str = "KM-000", height: int = 34) -> list[Segment]:
    """The lines of a made-up table as the engine reads them (pixels at 200 dpi): the head of the document, and an item line for each top,
    each as high as `height`, with the code `code` and its number."""
    head = [Segment(box(60, 30, 700, 30 + height), "Orderbevestiging", 0.99)]
    return head + [Segment(box(60, top, 700, top + height), f"{number} {code}{number} Bout 6 st 12,50", 0.99) for number, top in enumerate(tops, 1)]


def page_of(tmp_path, monkeypatch, segments: list[Segment], height: int) -> Path:
    """The searchable copy of a blank page, 1000 pixels wide and `height` high, that the stand-in engine reads as `segments`."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    return made_from(tmp_path, monkeypatch, segments, size=(1000, height))[0]


@pytest.mark.parametrize("room, cut", [(0, True), (50, True), (52, True), (54, False), (900, False)])
def test_a_page_whose_next_line_would_not_fit_under_the_last_item_line_is_cut_off(tmp_path, monkeypatch, room, cut):
    """Item lines 42 pixels apart (15.1 points, one pitch), boxes 34 pixels high: the next line would end one pitch under the last, and the
    rule asks for 1.25 pitches (52.5 pixels, 18.9 points) between the bottom of the last item line and the bottom edge. A picture that ends
    with the line, or 50 or 52 pixels under it, is cut off; one with 54 pixels, or with a page of room, is not."""
    last = 184 + 34
    found = cut_off(page_of(tmp_path, monkeypatch, table(100, 142, 184), last + room), CODES)
    assert (found is not None) is cut
    if cut:
        assert found == CutOff(page=1, line=4, text="3 KM-0003 Bout 6 st 12,50", bottom=round(last * POINTS, 2),
                               height=round((last + room) * POINTS, 2), gap=round(room * POINTS, 2), pitch=round(42 * POINTS, 2),
                               limit=round(NEXT_ROW * 42 * POINTS, 2))


def test_the_pitch_is_that_of_the_table_and_not_a_fixed_distance(tmp_path, monkeypatch):
    """A table of looser lines, 80 pixels apart (28.8 points), needs 100 pixels under its last line, where one of 42 pixels needs 52: the
    same room, 80 pixels, is enough for the tight table and not for the loose one."""
    tight = cut_off(page_of(tmp_path / "tight", monkeypatch, table(100, 142, 184), 218 + 80), CODES)
    loose = cut_off(page_of(tmp_path / "loose", monkeypatch, table(100, 180, 260), 294 + 80), CODES)
    assert tight is None and loose is not None and (loose.pitch, loose.limit) == (28.8, 36.0)


def test_one_item_line_is_measured_by_the_other_lines_of_the_page_and_a_lone_line_by_its_own_height(tmp_path, monkeypatch):
    """A page with one item line and head lines 42 pixels apart has that pitch: 50 pixels under the line is cut off, 56 is not. A page
    with one line and nothing else has no pitch to measure, and takes 1.2 heights of the line, 40.8 pixels, so that it needs 51: 48 pixels
    under it is cut off and 54 is not."""
    head = [Segment(box(60, top, 700, top + 34), "Orderbevestiging", 0.99) for top in (30, 72, 114)]
    item = Segment(box(60, 156, 700, 190), "1 KM-0001 Bout 6 st 12,50", 0.99)
    for room, cut in ((50, True), (56, False)):
        assert (cut_off(page_of(tmp_path / f"head{room}", monkeypatch, [*head, item], 190 + room), CODES) is not None) is cut
    alone = Segment(box(60, 100, 700, 134), "1 KM-0001 Bout 6 st 12,50", 0.99)
    for room, cut in ((48, True), (54, False)):
        assert (cut_off(page_of(tmp_path / f"alone{room}", monkeypatch, [alone], 134 + room), CODES) is not None) is cut


def test_a_page_without_an_item_line_is_not_judged_and_a_footer_is_no_item_line(tmp_path, monkeypatch):
    """Where the table is is told by the item codes: a page whose lines hold none is not judged, though a line touches its bottom edge,
    and a footer or a total under the table, at the very bottom of the page, neither makes the page cut off nor hides that it is."""
    nothing = [Segment(box(60, 100, 700, 134), "Algemene voorwaarden", 0.99), Segment(box(60, 166, 700, 200), "Pagina 2 van 2", 0.99)]
    assert cut_off(page_of(tmp_path / "terms", monkeypatch, nothing, 200), CODES) is None
    footer = Segment(box(60, 1160, 700, 1194), "Pagina 1 van 1", 0.99)
    assert cut_off(page_of(tmp_path / "footer", monkeypatch, [*table(100, 142, 184), footer], 1200), CODES) is None
    total = Segment(box(60, 222, 700, 256), "Totaal", 0.99)                         # a line that holds no code, cut through by the edge
    assert cut_off(page_of(tmp_path / "cut", monkeypatch, [*table(100, 142, 184), total], 250), CODES) is not None


def test_a_code_counts_only_as_a_word_of_its_own(tmp_path, monkeypatch):
    """KM-1 is not an item code of the line "KM-12": no letter or digit may stand right before or after a code, and case and the white
    space of the text do not matter."""
    segments = table(100, 142, 184, code="KM-1")                                   # the codes KM-11, KM-12, KM-13
    cut_page = page_of(tmp_path, monkeypatch, segments, 218)
    assert cut_off(cut_page, ["KM-1"]) is None and cut_off(cut_page, []) is None
    assert cut_off(cut_page, ["km-12"]).text == "2 KM-12 Bout 6 st 12,50"
    assert cut_off(cut_page, ["KM-12", "KM-13"]).text == "3 KM-13 Bout 6 st 12,50"


def test_a_pdf_that_is_no_copy_and_a_copy_without_a_line_are_not_judged(tmp_path, monkeypatch, madeup_out):
    """A made-up PDF with a text layer has no record, and a copy of a blank page has a record without lines: neither is cut off."""
    assert cut_off(madeup_out / "MU01_conf.pdf", ["KM-1001"]) is None
    assert cut_off(page_of(tmp_path, monkeypatch, [], 100), CODES) is None


def two_pages(tmp_path, monkeypatch, first: tuple[list[Segment], int], second: tuple[list[Segment], int]) -> Path:
    """The searchable copy of a scan of two pages, each as the stand-in engine reads it: segments, and the height of the page in pixels."""
    with_stand_in(monkeypatch, Reading(first[0], 0, 0), Reading(second[0], 0, 0))
    tmp_path.mkdir(parents=True, exist_ok=True)
    source = tmp_path / "two.pdf"
    source.write_bytes(make._picture_pdf([Image.new("L", (1000, first[1]), 255), Image.new("L", (1000, second[1]), 255)], "two"))
    dest = tmp_path / "copy.pdf"
    searchable_copy(source, dest)
    return dest


def test_every_page_of_a_scan_is_judged_and_the_first_that_is_cut_off_is_named(tmp_path, monkeypatch):
    """The first page cut off is named, whether it is the first or the second of the file; a table that goes on to the next page and
    ends high on that page leaves nothing cut off when the first page has room under its last line."""
    full, ends_high = table(100, 142, 184), table(100, 142)
    assert cut_off(two_pages(tmp_path / "a", monkeypatch, (full, 218), (ends_high, 600)), CODES).page == 1
    assert cut_off(two_pages(tmp_path / "b", monkeypatch, (full, 500), (full, 218)), CODES).page == 2
    assert cut_off(two_pages(tmp_path / "c", monkeypatch, (full, 500), (ends_high, 600)), CODES) is None


# --- the practice scans, read with the real engine ---

def test_only_the_cut_practice_scan_is_cut_off_and_the_scan_with_its_last_line_low_is_not(tmp_path):
    """The thirteen practice scans, each copied with the real engine and judged by the item codes expected.csv gives it: s08, cut off
    under line 2 of MU01, is cut off at line 2, about 2 points above the edge; s13, the same page cropped close under line 3 so that
    line 3 stands at 85 percent of the page with 40 points of paper under it, is not, nor is any other scan (one of two pages, a slant,
    a photo)."""
    found = {}
    for name in sorted({row["file"] for row in expected(SCANS)}):
        codes = [row["item_code"] for row in expected(SCANS) if row["file"] == name]
        found[name] = cut_off(_copy_of(tmp_path, SCANS / name), codes)
    assert len(found) == 13 and {name for name, one in found.items() if one is not None} == {"s08_cut_MU01.pdf"}
    cut = found["s08_cut_MU01.pdf"]
    assert (cut.page, cut.text.split()[:2]) == (1, ["2", "KM-1002"]) and 0 <= cut.gap < 6.0       # about 2 points under the line
    assert cut.limit > 17.0                                                                          # where 19 points are needed
    assert found["s13_low_last_line_MU01.pdf"] is None


def _copy_of(folder: Path, scan: Path) -> Path:
    copy = folder / f"{scan.stem}.searchable.pdf"
    searchable_copy(scan, copy)
    return copy


# --- the pipeline, end to end ---

def printed(keep: int) -> str:
    """The answer of a perfect reader of MU01 with its first `keep` lines: what the cut scan prints is two of the three."""
    given = json.loads(answer_from_spec("MU01"))
    given["lines"] = given["lines"][:keep]
    return json.dumps(given)


def audit_of(ran) -> dict:
    return json.loads((ran.case.root / "audit.json").read_text(encoding="utf-8"))


def test_a_scan_cut_off_at_its_edge_goes_whole_to_the_buyer_and_the_supplier_is_asked_nothing(tmp_path, madeup_out, ocr):
    """The practice scan s08, MU01 cut off under its second line, read as it prints (two lines of three): the purchase order has a third
    line that the scan does not hold, and the rules used to ask the supplier about it (R07, "line missing"). The picture ends 2 points under
    the second line, so the case goes to the buyer whole, by the pipeline's own rule C01 with the reason that the scan is cut off: one REVIEW
    action that covers the finding of the missing line, no question, no message, nothing prepared or written, and every review item has that
    reason. The evidence is a step of the case, 02_cut_off, and of the audit, with the decision of the rule."""
    ran = run(tmp_path, madeup_out, CUT, printed(2))
    r = ran.result
    assert r.error is None and r.status == "review" and (r.messages, r.write_entries) == ([], [])
    assert [(flag.flag_id, flag.field) for flag in r.findings.flags] == [("F1", "line_presence")] and r.findings.uncompared == []
    assert SCAN_CUT_RULE == "C01" and SCAN_CUT_OFF == "scan cut off: lines below the edge are not on it"
    assert [(a.rule_id, a.route, a.finding_ids, a.reason) for a in r.actions] == [("C01", "REVIEW", ["F1"], SCAN_CUT_OFF)]
    assert [(item.finding_id, item.field, item.reason) for item in r.review_items] == [("F1", "line_presence", SCAN_CUT_OFF)]
    evidence = ran.case.read_step("cut_off")
    assert (evidence["page"], evidence["text"].split()[:2]) == (1, ["2", "KM-1002"]) and 0 <= evidence["gap"] < 6.0
    assert evidence["limit"] == round(NEXT_ROW * evidence["pitch"], 2) and evidence["height"] == pytest.approx(208.08, abs=0.01)
    assert (ran.case.root / "steps" / SCAN_CUT_STEP).is_file()
    names = [step["name"] for step in audit_of(ran)["steps"]]
    assert names.count("cut_off") == 1 and names.index("cut_off") == names.index("read_document") + 1
    assert [decision["rule_id"] for decision in audit_of(ran)["decisions"]] == ["C01"]


def test_the_same_page_goes_whole_to_the_buyer_when_the_reading_has_the_line_that_is_not_on_it(tmp_path, madeup_out, ocr):
    """A model that makes up the third line of the cut scan (it knows the order) gives a line that no line of the copy holds: its values are
    not proven and its match is uncertain. The case still goes whole to the buyer under C01, and no question is asked."""
    ran = run(tmp_path, madeup_out, CUT, printed(3))
    assert [(a.rule_id, a.route, a.reason) for a in ran.result.actions] == [("C01", "REVIEW", SCAN_CUT_OFF)]
    assert (ran.result.status, ran.result.messages, ran.result.write_entries) == ("review", [], [])
    assert {item.reason for item in ran.result.review_items} == {SCAN_CUT_OFF} and ran.case.read_step("cut_off")["page"] == 1


def test_with_the_setting_off_the_cut_scan_is_left_to_the_rules_as_before(tmp_path, madeup_out, ocr):
    """The case of the cut scan, run again with scan_reading off, is what it was before the rule: no step of the evidence, no action of
    C01, and the supplier is asked about the line that the scan lacks (R07), which is what the rule is there to stop."""
    ran = run(tmp_path, madeup_out, CUT, printed(2))
    assert [a.rule_id for a in ran.result.actions] == ["C01"] and (ran.case.root / "steps" / SCAN_CUT_STEP).exists()
    off = ran.deps.model_copy(update={"settings": ran.deps.settings.model_copy(update={"scan_reading": False})})
    again = run_case(ran.case, off, rerun=True)
    assert [(a.rule_id, a.route) for a in again.actions] == [("R07", "ASK")] and again.status == "waiting"
    assert [(message["rule_id"], message["template"]) for message in again.messages] == [("R07", "line_missing_extra")]
    assert not (ran.case.root / "steps" / SCAN_CUT_STEP).exists()


def test_a_scan_whose_last_line_stands_low_with_paper_under_it_is_read_as_before(tmp_path, madeup_out, ocr):
    """s13 is the page of MU01 cropped 40 points under line 3, whole: the same case as the sharp scan of the whole page, line for line, with
    the same outcome, no action of C01 and no step of the evidence."""
    low = run(tmp_path / "low", madeup_out, LOW, printed(3))
    sharp = run(tmp_path / "sharp", madeup_out, SHARP, printed(3))
    assert SCAN_CUT_RULE not in [a.rule_id for a in low.result.actions] and not (low.case.root / "steps" / SCAN_CUT_STEP).exists()
    assert outcome(low) == outcome(sharp) and outcome(low)["uncertain"] == [] and len(outcome(low)["pairs"]) == 3


def test_a_pdf_with_text_is_never_judged(tmp_path, madeup_out, ocr):
    """MU04 as a made-up PDF with a text layer, with scan_reading on: it has no copy and no record, no step of the evidence is written,
    and the outcome of its case is what it is with the setting off."""
    answer = answer_from_spec("MU04")
    on = run(tmp_path / "on", madeup_out, madeup_out / "MU04_conf.pdf", answer)
    assert SCAN_CUT_RULE not in [a.rule_id for a in on.result.actions] and not (on.case.root / "steps" / SCAN_CUT_STEP).exists()
    off = run_case(on.case, on.deps.model_copy(update={"settings": on.deps.settings.model_copy(update={"scan_reading": False})}), rerun=True)
    assert [(a.rule_id, a.route) for a in on.result.actions] == [(a.rule_id, a.route) for a in off.actions] and on.result.status == off.status


def test_a_case_that_ran_before_the_rule_runs_again_and_a_stale_step_goes(tmp_path, madeup_out, ocr):
    """A step file that an earlier attempt of the case left is removed when the run judges the page not cut off, as the other steps are."""
    ran = run(tmp_path, madeup_out, LOW, printed(3))
    stale = ran.case.root / "steps" / SCAN_CUT_STEP
    stale.write_text("{}", encoding="utf-8")
    again = run_case(ran.case, ran.deps, rerun=True)
    assert not stale.exists() and again.status == ran.result.status and SCAN_CUT_RULE not in [a.rule_id for a in again.actions]


def test_a_scan_cut_off_takes_nothing_off_the_list_of_changes_to_enter_in_exact(tmp_path, madeup_out, monkeypatch):
    """The open changes of the list "In Exact invoeren" that a document names again as Exact holds them leave the list (withdrawn), but
    only for a case that the aid compares and does not hand to the buyer whole: a guessed order and a reading that left lines out take
    nothing off the list, and a scan cut off takes nothing off it either. With a stand-in for withdraw, a case with its findings and its
    list read asks for the withdrawal of line 1's price once, and a case whose scan is cut off does not ask."""
    d = deps(tmp_path, madeup_out)
    case = open_upload_case(d.settings.cases_root, [madeup_out / "MU01_conf.pdf"], "250101", "confirmation", d.clock())
    asked = []
    monkeypatch.setattr(pipeline, "withdraw", lambda *arguments, **named: asked.append(arguments[2]))
    findings = Findings(version=1, flags=[], matches=[Match(field="price", po_line_ids=["1"], doc_line_ids=["1"], value="12.50")], uncompared=[])
    for evidence in (None, CutOff(page=1, line=9, text="2 KM-1002", bottom=205.9, height=208.08, gap=2.18, pitch=15.1, limit=18.88)):
        run_of_the_case = pipeline._Run(case, d)
        run_of_the_case.findings, run_of_the_case.listed, run_of_the_case.scan_cut = findings, True, evidence
        run_of_the_case.withdrawn(object())
    assert asked == [{("1", "price")}]


def test_the_reason_stands_on_the_page_and_in_the_digest_in_both_languages(tmp_path, madeup_out, ocr):
    """The page and the digest say the reason by its label, in Dutch and in English, and the labels are the sentences of the table of the
    manual; the key of the label is the reason of the records."""
    ran = run(tmp_path, madeup_out, CUT, printed(2))
    for language in ("nl", "en"):
        assert reason_label(SCAN_CUT_OFF, STRINGS[language]) == LABEL[language]
        assert LABEL[language] in str(page_rows(load_case_view(ran.case).flags, language)), language
        digest = build_digest([ran.result], [], ran.deps.settings.model_copy(update={"language": language}), date(2026, 12, 7))
        assert LABEL[language] in digest.text, language
    assert set(STRINGS["nl"]) == set(STRINGS["en"])


def test_the_reason_is_in_the_manuals_table_and_the_setting_names_it():
    """The table of reasons of the manual (2.4) holds the reason with its two labels, and the row of scan_reading (3.2) says that a scan
    whose page is cut off stays with the buyer."""
    manual = (REPO_ROOT / "aid" / "MANUAL.md").read_text(encoding="utf-8")
    assert f"| {SCAN_CUT_OFF} | {LABEL['nl']} | {LABEL['en']} |" in manual
    [row] = [line for line in manual.split("\n") if line.startswith("| `scan_reading` |")]
    assert "**A scan that is cut off.**" in manual and "02_cut_off.json only with the setting scan_reading on" in manual
    assert "page is cut off" in row and "section 3.15" in row
