"""What the safe mode would have meant (aid/safety_check.py): the recorded answers of the closed cases held against their documents with the mode
on, without the AI service, writing nothing and changing no case."""
import csv
import hashlib
import json
import shutil
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from aid import safety_check
from aid.pipeline import run_case
from aid.po_store import PoStore
from aid.readers.order_check import order_checker
from aid.sources.upload import open_upload_case
from aid.tests import safe_set
from aid.tests.conftest import SETTINGS, deps
from aid.tests.test_order_check import StandIn

NOW = datetime(2026, 11, 16, 8, 0)


def tree(root: Path) -> dict[str, str]:
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(root.rglob("*")) if path.is_file()}


def fill(tmp_path, madeup_out):
    """Three closed cases in one cases folder: a right answer, an answer that hides a price, and a case read without the check."""
    d = deps(tmp_path, madeup_out)
    cases = [("MU01", safe_set.perfect("MU01"), "250101", 0), ("MU07", safe_set.hidden("MU07", "texts"), "250107", 1), ("MU02", None, "250102", 2)]
    for name, form, po_number, minute in cases:
        run_d = d if form is None else d.model_copy(update={"checker": order_checker(StandIn(json.dumps({"answer": "ok"}), json.dumps(form)), False)})
        case = open_upload_case(d.settings.cases_root, [safe_set.MADEUP / f"{name}_conf.pdf"], po_number, "confirmation", NOW + timedelta(minutes=minute))
        assert run_case(case, run_d).status in ("closed", "review")
    return d.settings.model_copy(update={"cases_root": tmp_path / "cases", "po_store_root": tmp_path / "store"})


def test_the_trial_counts_the_closed_cases_those_that_would_come_to_the_buyer_and_those_not_judged(tmp_path, madeup_out):
    settings = fill(tmp_path, madeup_out)
    before = tree(tmp_path)
    report = safety_check.trial(settings, days=30, now=NOW + timedelta(days=1))
    assert tree(tmp_path) == before                                    # it writes nothing and changes no case
    by_case = {row.case_id.split("_")[0]: row for row in report.rows}
    assert report.closed == len(report.rows) and report.closed >= 2
    assert by_case["250101"].judged and not by_case["250101"].comes_to_buyer
    hidden = by_case["250107"]
    assert hidden.judged and hidden.comes_to_buyer and any("KM-0701" in line for line in hidden.lines)
    assert report.to_buyer == sum(row.comes_to_buyer for row in report.rows) and report.judged + report.not_judged == report.closed


def test_a_case_read_by_another_reader_is_counted_apart(tmp_path, madeup_out):
    settings = fill(tmp_path, madeup_out)
    report = safety_check.trial(settings, days=30, now=NOW + timedelta(days=1))
    other = [row for row in report.rows if not row.judged]
    assert [row.case_id.split("_")[0] for row in other] == ["250102"] and report.not_judged == 1 and not other[0].comes_to_buyer


def test_days_and_a_cases_folder(tmp_path, madeup_out):
    settings = fill(tmp_path, madeup_out)
    assert safety_check.trial(settings, days=1, now=NOW + timedelta(days=40)).closed == 0
    elsewhere = settings.model_copy(update={"cases_root": tmp_path / "nowhere"})
    assert safety_check.trial(elsewhere, days=30, now=NOW + timedelta(days=1), cases_root=tmp_path / "cases").closed >= 2


def test_the_sentence_in_both_languages_and_the_table_and_the_csv(tmp_path, madeup_out, capsys):
    settings = fill(tmp_path, madeup_out)
    report = safety_check.trial(settings, days=30, now=NOW + timedelta(days=1))
    nl, en = safety_check.sentence(report, "nl"), safety_check.sentence(report, "en")
    assert nl.startswith("In de laatste 30 dagen") and "vanzelf" in nl and en.startswith("In the last 30 days")
    assert not {chr(8212), chr(8211)} & set(nl + en)
    table = safety_check.table(report, "nl")
    assert "250107" in table and "KM-0701" in table
    target = tmp_path / "rows.csv"
    safety_check.write_csv(report, target)
    with target.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert {"case_id", "po_number", "supplier", "judged", "comes_to_buyer", "reasons"} <= set(rows[0]) and len(rows) == report.closed


def test_the_command_prints_the_table_and_writes_the_rows(tmp_path, madeup_out, capsys):
    settings = fill(tmp_path, madeup_out)
    file = tmp_path / "settings.json"
    file.write_text(settings.model_dump_json(), encoding="utf-8")
    assert safety_check.main(["--settings", str(file), "--days", "30", "--csv", str(tmp_path / "out.csv"), "--now", "2026-11-17T08:00:00"]) == 0
    out = capsys.readouterr().out
    assert "250107" in out and (tmp_path / "out.csv").is_file()
    assert safety_check.main(["--settings", str(tmp_path / "missing.json")]) == 2


def test_a_supplier_name_or_a_reason_that_starts_a_formula_stands_as_text_in_the_csv(tmp_path):
    """The names and the quoted sentences come from the documents of suppliers: opened in Excel, a cell that starts with = would be
    computed."""
    rows = [safety_check.Row(case_id="c1", po_number="250101", supplier="=HYPERLINK(\"http://example.com\";\"x\")", judged=True, comes_to_buyer=True,
                             rules=["S04"], lines=["@SUM(1+1)", "tweede reden"]),
            safety_check.Row(case_id="c2", po_number="+250102", supplier="Bakker & Zoon B.V.", judged=True)]
    target = tmp_path / "rows.csv"
    safety_check.write_csv(safety_check.Report(days=30, rows=rows), target)
    with target.open(encoding="utf-8", newline="") as source:
        read = list(csv.DictReader(source))
    assert read[0]["supplier"].startswith("'=HYPERLINK(") and read[0]["reasons"] == "'@SUM(1+1) / tweede reden"
    assert read[1]["po_number"] == "'+250102" and read[1]["supplier"] == "Bakker & Zoon B.V." and read[1]["judged"] == "1"


def test_one_folder_that_could_not_be_read_is_told_as_one():
    said = {n: [safety_check._unreadable_words(safety_check.Report(days=30, rows=[], unreadable=n), language) for language in ("nl", "en")] for n in (0, 1, 2)}
    assert said == {0: ["", ""], 1: [" 1 map kon niet worden gelezen.", " 1 folder could not be read."],
                    2: [" 2 mappen konden niet worden gelezen.", " 2 folders could not be read."]}


def test_a_failure_of_the_page_sentence_says_so_and_never_raises(tmp_path):
    settings = SETTINGS.model_copy(update={"cases_root": tmp_path / "none", "po_store_root": tmp_path / "none2"})
    assert "0" in safety_check.page_sentence(settings, "nl")


def test_switches_turned_on_after_the_case_closed_are_not_counted_as_the_safe_modes_work(tmp_path, madeup_out):
    settings = fill(tmp_path, madeup_out)
    before = safety_check.trial(settings, days=30, now=NOW + timedelta(days=1))
    later = settings.model_copy(update={"review_suppliers": ["S01", "S07"], "messages_off_suppliers": ["S01", "S07"], "first_cases_review": 5,
                                        "authorization_limit": Decimal("1")})
    report = safety_check.trial(later, days=30, now=NOW + timedelta(days=1))
    assert [(row.case_id, row.comes_to_buyer, row.waits, row.rules) for row in report.rows] == [
        (row.case_id, row.comes_to_buyer, row.waits, row.rules) for row in before.rows]
    assert not {row.case_id.split("_")[0]: row for row in report.rows}["250101"].comes_to_buyer


def test_a_case_is_judged_against_the_version_it_was_closed_with(tmp_path, madeup_out):
    settings = fill(tmp_path, madeup_out)
    before = safety_check.trial(settings, days=30, now=NOW + timedelta(days=1))
    store = PoStore(settings.po_store_root)
    old = store.versions("250101")[-1]
    folder = store.root / "250101" / "v2"                              # the order changed after the case had closed
    shutil.copytree(store.root / "250101" / f"v{old.version}", folder)
    data = json.loads((folder / "po.json").read_text(encoding="utf-8"))
    data["version"] = 2
    data["document"]["lines"][0]["quantity"]["value"] = "999"
    (folder / "po.json").write_text(json.dumps(data), encoding="utf-8")
    report = safety_check.trial(settings, days=30, now=NOW + timedelta(days=1))
    assert [(row.case_id, row.judged, row.comes_to_buyer, row.rules) for row in report.rows] == [
        (row.case_id, row.judged, row.comes_to_buyer, row.rules) for row in before.rows]


def test_a_case_whose_record_names_no_version_is_not_judged(tmp_path, madeup_out):
    settings = fill(tmp_path, madeup_out)
    case = next(path for path in sorted(settings.cases_root.iterdir()) if path.name.startswith("250101"))
    (step,) = case.glob("steps/03_version.json")
    record = json.loads(step.read_text(encoding="utf-8"))
    step.write_text(json.dumps({**record, "version": None}), encoding="utf-8")
    report = safety_check.trial(settings, days=30, now=NOW + timedelta(days=1))
    row = next(row for row in report.rows if row.case_id == case.name)
    assert not row.judged and row.cause == "no_order"
    assert "niet precies" in safety_check.sentence(report, "nl")


def test_only_a_case_a_rule_of_the_safe_mode_stops_came_to_you(tmp_path, madeup_out):
    """A case the recorded answer leaves to the buyer for a difference (a routing rule), with every value found on the page, did not come to the
    buyer through the safe mode."""
    settings = fill(tmp_path, madeup_out)
    store = PoStore(settings.po_store_root)
    case = next(path for path in sorted(settings.cases_root.iterdir()) if path.name.startswith("250101"))
    step = case / "steps" / "01_po_versions.json"
    data = json.loads(step.read_text(encoding="utf-8"))
    data["versions"][-1]["document"]["lines"][0]["unit_price"]["value"] = "0.01"          # the order it closed with, made to differ
    step.write_text(json.dumps(data), encoding="utf-8")
    report = safety_check.trial(settings, days=30, now=NOW + timedelta(days=1))
    row = next(row for row in report.rows if row.case_id == case.name)
    assert row.judged and not row.comes_to_buyer and row.rules and not set(row.rules) & safety_check.SAFE_RULES and store
