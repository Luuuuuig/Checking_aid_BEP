"""Tests of single-case re-check without wiping the data folder (aid/review/recheck.py, Bestanden and Beoordelen controls, and the CLI)."""
import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from aid.case import Case, open_case
from aid.evalscripts.case_runs import ListedCase, folders, runs_of
from aid.execution.writer import LOG_FILE as WRITE_LOG
from aid.messaging import MESSAGES, SENT_FILE
from aid.pipeline import RESULT_FILE, CaseResult, Deps, record_dispositions, run_case
from aid.review import intake, recheck
from aid.review import status as aid_status
from aid.review.app import CAPTURE_FILE, DECISIONS_FILE, build_app, close_case, decide, list_open_cases
from aid.review.close import CLOSE_NAME, REPLACED, replaced
from aid.review.i18n import STRINGS
from aid.runner import STATE_FILE, _Loop, _pass
from aid.tests.conftest import deps as conftest_deps
from aid.tests.fakes import case_result
from aid.tests.test_hand_tab import file_given, files_opened, files_relabel, tab_page, uploaded
from aid.tests.test_review import LATER, NOW, by_elem_id, called, done_writer, handler_of, left_to_the_buyer, run, sending_page

NL, EN = STRINGS["nl"], STRINGS["en"]


def deps(tmp_path, madeup_out, writer=None):
    """The made-up Deps of conftest.deps with the watched folder and the PO store root under tmp_path, so that a runner pass never
    makes the relative watched folder of the default settings in the repository."""
    d = conftest_deps(tmp_path, madeup_out, writer=writer)
    s = d.settings.model_copy(update={"po_store_root": d.store.root, "watched_folder": tmp_path / "inbox"})
    return d.model_copy(update={"settings": s})


def snapshot_tree(root: Path) -> dict[str, bytes]:
    """Every file under `root` mapped by relative POSIX path to its exact bytes."""
    if not root.exists():
        return {}
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


def handler(page, name: str):
    """The first handler function of `name` bound on `page`."""
    [f, *_] = [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]
    return f.fn


# --- Core recheck_case behaviour ---

def test_rechecking_a_closed_case_leaves_it_and_other_data_untouched_and_runner_processes_new_case(tmp_path, madeup_out):
    """Re-checking a manually closed case leaves the old closed case, other cases and the PO store
    byte-for-byte untouched, opens a new folder sorting strictly after the old one even in the same second, logs recheck_manual to
    intake.jsonl, and _pass(_Loop(d)) processes the new case cleanly with case_runs intact."""
    d = deps(tmp_path, madeup_out)
    root = Path(d.settings.cases_root)
    other, other_result = run(d, madeup_out, "MU01", "250101", now=NOW)
    record_dispositions(other, other_result)
    assert other_result.status == "closed"
    old, old_result = run(d, madeup_out, "MU07", "250107", now=NOW + timedelta(minutes=1))
    record_dispositions(old, old_result)
    assert old_result.status == "review"
    decide(old, "RI1", "keep")
    assert close_case(old, d).status == "closed"

    old_before = snapshot_tree(old.root)
    other_before = snapshot_tree(other.root)
    store_before = snapshot_tree(d.store.root)

    # Same timestamp as old's opening: _not_before must still place the new folder strictly after old
    same_second = NOW + timedelta(minutes=1)
    new = recheck.recheck_case(root, old.case_id, now=same_second, language="nl")

    assert new.case_id != old.case_id and new.case_id > old.case_id
    assert new.kind == "confirmation" and new.po_number == "250107"
    assert [p.read_bytes() for p in new.input_files] == [p.read_bytes() for p in old.input_files]
    assert not (new.root / "steps" / RESULT_FILE).exists()
    assert snapshot_tree(old.root) == old_before
    assert snapshot_tree(other.root) == other_before
    assert snapshot_tree(d.store.root) == store_before

    # Intake log immediately shows the manual recheck with live "being read" status
    nl_rows = intake.rows(root, "nl")
    en_rows = intake.rows(root, "en")
    assert nl_rows[0][1:] == ["MU07_conf.pdf", "Opnieuw ter controle aangeboden voor inkooporder 250107. Nu: wordt gelezen."]
    assert en_rows[0][1:] == ["MU07_conf.pdf", "Submitted again for purchase order 250107. Now: being read."]

    # Next runner pass processes the new case without touching old, other, or the PO store
    _pass(_Loop(d))
    assert (new.root / "steps" / RESULT_FILE).is_file()
    assert (new.root / "dispositions.csv").is_file()
    assert CaseResult.model_validate_json((new.root / "steps" / RESULT_FILE).read_text(encoding="utf-8")).status == "review"
    assert snapshot_tree(old.root) == old_before
    assert snapshot_tree(other.root) == other_before
    assert snapshot_tree(d.store.root) == store_before

    # Evaluation case_runs sees both runs of the same confirmation cleanly
    all_folders = folders(root)
    assert not all_folders.unreadable
    grouped = runs_of(ListedCase("C01", "250107", "confirmation", "", "", ""), all_folders)
    assert grouped.reason == "" and [r.folder.name for r in grouped.runs] == [old.case_id, new.case_id]


def test_rechecking_untouched_review_and_failed_cases_replaces_old_and_cleans_digest_state(tmp_path, madeup_out):
    """An untouched open review or failed case is finished as replaced so it leaves the open queue and does not double-count in R11;
    digest_state.json drops the replaced id if listed, and is never spuriously created when absent."""
    d = deps(tmp_path, madeup_out)
    root = Path(d.settings.cases_root)
    failed, failed_res = run(d, madeup_out, "MU05", "250105", now=NOW)
    assert failed_res.status == "failed"
    assert not (root / STATE_FILE).exists()

    # Re-check untouched failed case when digest_state.json does not exist yet
    new_failed = recheck.recheck_case(root, failed.case_id, now=LATER, language="nl")
    assert not (root / STATE_FILE).exists()
    assert replaced(failed)
    old_failed_res = CaseResult.model_validate_json((failed.root / "steps" / RESULT_FILE).read_text(encoding="utf-8"))
    assert old_failed_res.status == "closed" and old_failed_res.supplier is None
    assert failed.case_id not in {line.case_id for line in aid_status.case_lines(root, LATER)}
    assert new_failed.case_id in {line.case_id for line in aid_status.case_lines(root, LATER)}

    # Re-check untouched review case with its id listed in digest_state.json
    review, review_res = run(d, madeup_out, "MU07", "250107", now=LATER + timedelta(minutes=1))
    assert review_res.status == "review"
    state_path = root / STATE_FILE
    state_path.write_text(json.dumps({"last_sent": None, "reported": [review.case_id, "keep_me"], "skipped": []}), encoding="utf-8")

    new_review = recheck.recheck_case(root, review.case_id, now=LATER + timedelta(minutes=2), language="en")
    assert replaced(review)
    old_review_res = CaseResult.model_validate_json((review.root / "steps" / RESULT_FILE).read_text(encoding="utf-8"))
    assert old_review_res.status == "closed" and old_review_res.supplier is None
    assert review.read_step(CLOSE_NAME)["records"][-1]["action"] == REPLACED
    assert review.read_step(CLOSE_NAME)["records"][-1]["by"] == new_review.case_id
    assert json.loads(state_path.read_text(encoding="utf-8"))["reported"] == ["keep_me"]
    assert review.case_id not in {summary.case_id for summary in list_open_cases(root)}

    # Runner processes both new cases
    _pass(_Loop(d))
    assert (new_failed.root / "steps" / RESULT_FILE).is_file()
    assert (new_review.root / "steps" / RESULT_FILE).is_file()


@pytest.mark.parametrize("touch", ["decision", "write", "sent", "handled", "waiting", "replaced"])
def test_rechecking_a_touched_or_non_open_case_leaves_old_untouched(tmp_path, madeup_out, touch):
    """Any case with buyer decisions, writes, sent messages, a handled mark, waiting status or an existing replacement record is left
    100% untouched when re-checked."""
    d = deps(tmp_path, madeup_out)
    root = Path(d.settings.cases_root)
    if touch == "handled":
        old, _ = run(d, madeup_out, "MU05", "250105", now=NOW)
        (old.root / aid_status.HANDLED_FILE).write_text(json.dumps({"at": NOW.isoformat()}) + "\n", encoding="utf-8")
    else:
        old, _ = run(d, madeup_out, "MU07", "250107", now=NOW)
        if touch == "decision":
            decide(old, "RI1", "keep")
        elif touch == "write":
            (old.root / WRITE_LOG).write_text('{"entry_id": "E1"}\n', encoding="utf-8")
        elif touch == "sent":
            (old.root / MESSAGES / SENT_FILE).write_text('{"message_id": "<m1@example.com>"}\n', encoding="utf-8")
        elif touch == "waiting":
            old.write_step(8, "result", case_result(old.case_id, "waiting", supplier="S07"))
        elif touch == "replaced":
            first = recheck.recheck_case(root, old.case_id, now=NOW + timedelta(seconds=5), language="nl")
            assert replaced(old) and first.case_id != old.case_id

    before = snapshot_tree(old.root)
    new = recheck.recheck_case(root, old.case_id, now=LATER, language="nl")
    assert new.case_id != old.case_id
    assert snapshot_tree(old.root) == before


def test_recheck_refuses_non_confirmation_capture_carts_and_missing_input_files(tmp_path, madeup_out):
    """Non-confirmation cases, capture carts and cases missing their input files raise ValueError without creating any folder."""
    root = tmp_path / "cases"
    conf = madeup_out / "MU01_conf.pdf"
    cart_file = tmp_path / "cart.html"
    cart_file.write_text("<html>cart</html>", encoding="utf-8")

    cart = open_case(root, "cart", [cart_file], "250101", NOW)
    capture = open_case(root, "confirmation", [conf], "250101", NOW + timedelta(seconds=2))
    (capture.root / CAPTURE_FILE).write_text('{"url": "https://shop.example"}\n', encoding="utf-8")
    missing = open_case(root, "confirmation", [conf], "250101", NOW + timedelta(seconds=4))
    missing.input_files[0].unlink()
    pending = open_case(root, "confirmation", [madeup_out / "MU02_conf.pdf"], "250102", NOW + timedelta(seconds=6))

    before_folders = sorted(p.name for p in root.iterdir())
    for bad in (cart, capture, missing, pending):
        with pytest.raises(ValueError):
            recheck.recheck_case(root, bad.case_id, now=LATER)
    assert sorted(p.name for p in root.iterdir()) == before_folders
    assert not (root / intake.INTAKE_FILE).exists()

    # existing_confirmation_cases skips carts and capture carts; recheck_from_upload refuses unmatched files
    unmatched = tmp_path / "unmatched.pdf"
    unmatched.write_bytes(b"%PDF-1.4 never-seen")
    assert recheck.existing_confirmation_cases(root, unmatched) == []
    with pytest.raises(ValueError):
        recheck.recheck_from_upload(root, unmatched, now=LATER)
    assert recheck.existing_confirmation_cases(root, cart_file) == []
    # capture cart is excluded from existing_confirmation_cases (missing still has case.json hash, so test on fresh root)
    cap_root = tmp_path / "cap_only"
    cap = open_case(cap_root, "confirmation", [conf], "250101", NOW)
    (cap.root / CAPTURE_FILE).write_text("{}\n", encoding="utf-8")
    assert recheck.existing_confirmation_cases(cap_root, conf) == []


def test_recheck_preserves_unknown_po_found_by_and_sender(tmp_path, madeup_out):
    """Re-checking preserves po_number=None, po_found_by and sender on the new case and formats unknown PO in intake.jsonl."""
    root = tmp_path / "cases"
    conf = madeup_out / "MU01_conf.pdf"
    unknown = open_case(root, "confirmation", [conf], None, NOW, found_by=None, sender="supplier@example.com")
    unknown.write_step(8, "result", case_result(unknown.case_id, "review", supplier="S01"))

    new_unknown = recheck.recheck_case(root, unknown.case_id, now=LATER, language="nl")
    assert new_unknown.po_number is None and new_unknown.sender == "supplier@example.com"
    assert intake.rows(root, "nl")[0][2] == "Opnieuw ter controle aangeboden (inkoopordernummer onbekend). Nu: wordt gelezen."
    assert intake.rows(root, "en")[0][2] == "Submitted again (purchase order number unknown). Now: being read."

    guessed = open_case(root, "confirmation", [conf], "250101", LATER + timedelta(minutes=1),
                        found_by="matched on lines", sender="sales@s01.example.com")
    guessed.write_step(8, "result", case_result(guessed.case_id, "closed", supplier="S01"))
    new_guessed = recheck.recheck_case(root, guessed.case_id, now=LATER + timedelta(minutes=2), language="nl")
    assert (new_guessed.po_number, new_guessed.po_found_by, new_guessed.sender) == ("250101", "matched on lines", "sales@s01.example.com")


def test_recent_recheck_choices_filters_and_sorts_newest_first(tmp_path, madeup_out):
    """recent_recheck_choices lists confirmation cases from the last 7 days plus older open/failed cases, excludes replaced cases,
    capture carts and old closed cases, and sorts newest first in both NL and EN."""
    d = deps(tmp_path, madeup_out)
    root = Path(d.settings.cases_root)
    old_closed, _ = run(d, madeup_out, "MU01", "250101", now=NOW - timedelta(days=10))
    old_open, _ = run(d, madeup_out, "MU07", "250107", now=NOW - timedelta(days=10))
    recent_closed, _ = run(d, madeup_out, "MU02", "250102", now=NOW - timedelta(hours=2))
    recent_failed, _ = run(d, madeup_out, "MU05", "250105", now=NOW - timedelta(hours=1))
    # Cart and capture case should be excluded
    cart_file = tmp_path / "cart.html"
    cart_file.write_text("<html>cart</html>", encoding="utf-8")
    cart = open_case(root, "cart", [cart_file], "250103", NOW - timedelta(minutes=30))
    cart.write_step(8, "result", case_result(cart.case_id, "review", supplier="S03"))
    cap = open_case(root, "confirmation", [madeup_out / "MU03_conf.pdf"], "250103", NOW - timedelta(minutes=20))
    (cap.root / CAPTURE_FILE).write_text("{}\n", encoding="utf-8")
    cap.write_step(8, "result", case_result(cap.case_id, "review", supplier="S03"))

    nl_choices = recheck.recent_recheck_choices(root, NOW, "nl")
    en_choices = recheck.recent_recheck_choices(root, NOW, "en")
    assert [cid for _, cid in nl_choices] == [recent_failed.case_id, recent_closed.case_id, old_open.case_id]
    assert [cid for _, cid in en_choices] == [recent_failed.case_id, recent_closed.case_id, old_open.case_id]
    assert old_closed.case_id not in {cid for _, cid in nl_choices}
    assert cart.case_id not in {cid for _, cid in nl_choices}
    assert cap.case_id not in {cid for _, cid in nl_choices}
    assert "Inkooporder 250102 · S02 (vanzelf afgesloten," in nl_choices[1][0]
    assert "Purchase order 250102 · S02 (closed by itself," in en_choices[1][0]


# --- Bestanden tab UI integration ---

def test_bestanden_tab_duplicate_detection_recheck_and_automatic_dedup_intact(tmp_path, madeup_out):
    """Bestanden tab detects duplicate confirmation uploads, offers Opnieuw controleren, re-checks without deleting other cases,
    refreshes Laatst verwerkt immediately, and leaves normal Aan de assistent geven + mailbox dedup untouched."""
    page, _, d = tab_page(tmp_path, madeup_out, cases=())
    root = Path(d.settings.cases_root)
    conf_bytes = (madeup_out / "MU01_conf.pdf").read_bytes()

    # First normal upload and runner pass
    first_upload = uploaded(tmp_path, "MU01_conf.pdf", conf_bytes)
    dup_check = handler(page, "file_duplicate_checked")
    assert dup_check(first_upload, "nl") == ({"__type__": "update", "visible": False}, "")
    file_given(page, first_upload, "nl")
    _pass(_Loop(d))
    [old_dir] = list(root.glob("250101_*"))
    old_before = snapshot_tree(old_dir)

    # Selecting the same PDF again shows #files-recheck and a clear duplicate note in both NL and EN
    second_upload = uploaded(tmp_path, "MU01_conf.pdf", conf_bytes)
    btn_nl, note_nl = dup_check(second_upload, "nl")
    assert btn_nl == {"__type__": "update", "value": NL["files_recheck"], "visible": True}
    assert note_nl == NL["files_duplicate_found"].format(number="250101")
    btn_en, note_en = dup_check(second_upload, "en")
    assert btn_en == {"__type__": "update", "value": EN["files_recheck"], "visible": True}
    assert note_en == EN["files_duplicate_found"].format(number="250101")

    # Clearing upload hides button WITHOUT wiping existing note; choosing a non-duplicate or .docx hides button and clears note
    assert dup_check(None, "nl") == ({"__type__": "update", "visible": False}, {"__type__": "update"})
    fresh_upload = uploaded(tmp_path, "MU02_conf.pdf", (madeup_out / "MU02_conf.pdf").read_bytes())
    assert dup_check(fresh_upload, "nl") == ({"__type__": "update", "visible": False}, "")
    docx_upload = uploaded(tmp_path, "notes.docx", b"made-up")
    assert dup_check(docx_upload, "nl") == ({"__type__": "update", "visible": False}, "")

    # Pressing normal "Aan de assistent geven" on the duplicate STILL routes through mailbox dedup and skips it
    file_given(page, second_upload, "nl")
    _pass(_Loop(d))
    assert len(list(root.glob("250101_*"))) == 1
    assert files_opened(page, "nl")["table"]["data"][0][2] == NL["files_skipped:duplicate"]

    # Now clicking "Opnieuw controleren" opens a new case, clears upload, hides button, and refreshes Laatst verwerkt
    recheck_upload = uploaded(tmp_path, "MU01_conf.pdf", conf_bytes)
    do_recheck = handler(page, "file_rechecked")
    note, listed_upd, empty_upd, upload_upd, btn_upd, kept = do_recheck(recheck_upload, "nl", {"last": None, "failed": False})
    assert note == NL["files_recheck_started"].format(number="250101")
    assert upload_upd == {"__type__": "update", "value": None}
    assert btn_upd == {"__type__": "update", "visible": False}
    assert listed_upd["visible"] is True and empty_upd["visible"] is False
    assert listed_upd["value"]["data"][0][1:] == ["MU01_conf.pdf", "Opnieuw ter controle aangeboden voor inkooporder 250101. Nu: wordt gelezen."]
    assert len(list(root.glob("250101_*"))) == 2
    assert snapshot_tree(old_dir) == old_before

    # Runner pass executes the new case; Laatst verwerkt updates live to closed_itself
    _pass(_Loop(d))
    assert files_opened(page, "nl")["table"]["data"][0][2] == "Opnieuw ter controle aangeboden voor inkooporder 250101. Nu: vanzelf afgesloten."
    assert files_opened(page, "en")["table"]["data"][0][2] == "Submitted again for purchase order 250101. Now: closed by itself."

    # The second press of a double click finds the field emptied, or the same upload still in it: the answer of the first one stays
    nothing = {"__type__": "update"}
    for second in (None, recheck_upload):
        assert do_recheck(second, "nl", kept) == (nothing, nothing, nothing, nothing, nothing, kept)
    assert len(list(root.glob("250101_*"))) == 2

    # Clicking Opnieuw controleren with no file, when none came before it, or with an unmatched file answers cleanly
    assert do_recheck(None, "nl", {"last": None, "failed": False})[0] == NL["files_recheck_none"]
    assert do_recheck(fresh_upload, "en", kept)[0] == EN["files_recheck_none"]

    # Language switch relabels #files-recheck via files_relabel
    assert files_relabel(page, "en")["recheck"] == {"__type__": "update", "value": EN["files_recheck"]}
    assert files_relabel(page, "nl")["recheck"] == {"__type__": "update", "value": NL["files_recheck"]}


# --- Beoordelen tab UI integration ---

def test_beoordelen_tab_open_case_and_all_cases_recheck_in_nl_and_en(tmp_path, madeup_out):
    """Beoordelen tab offers Opnieuw controleren both inside open/failed confirmation cases and under Alle zaken van de laatste 7 dagen,
    works in NL and EN, hides on non-eligible items, and does not appear when acting is False."""
    _, d, page, _ = sending_page(tmp_path, madeup_out)
    root = Path(d.settings.cases_root)
    parts = by_elem_id(page)
    assert "review-case-recheck" in parts and "review-recheck-row" in parts
    assert "review-recheck-pick" in parts and "review-all-recheck" in parts and "review-recheck-note" in parts
    assert parts["review-case-recheck"].visible is False

    ids = left_to_the_buyer(d, madeup_out, tmp_path)
    review_case, _ = run(d, madeup_out, "MU07", "250107", now=NOW)
    failed_case, _ = run(d, madeup_out, "MU05", "250105", now=NOW + timedelta(minutes=1))
    closed_undoable, _ = run(d.model_copy(update={"writer": done_writer()}), madeup_out, "MU01", "250101", now=NOW + timedelta(minutes=2))
    cart_file = tmp_path / "cart.html"
    cart_file.write_text("<html>cart</html>", encoding="utf-8")
    cart_case = open_case(root, "cart", [cart_file], "250109", NOW + timedelta(minutes=3))
    cart_case.write_step(8, "result", case_result(cart_case.case_id, "review", supplier="S09"))

    # Visibility of #review-case-recheck
    assert called(page, "case_recheck_shown", review_case.case_id, "nl")["review-case-recheck"] == {
        "__type__": "update", "value": NL["review_recheck"], "visible": True}
    assert called(page, "case_recheck_shown", failed_case.case_id, "en")["review-case-recheck"] == {
        "__type__": "update", "value": EN["review_recheck"], "visible": True}
    for ineligible in (None, next(iter(ids.values())), closed_undoable.case_id, cart_case.case_id):
        assert called(page, "case_recheck_shown", ineligible, "nl")["review-case-recheck"]["visible"] is False, ineligible

    # Clicking #review-case-recheck on untouched open review case replaces old and clears selection
    res = called(page, "case_rechecked", review_case.case_id, "nl")
    assert res["Markdown"] == NL["review_recheck_started"].format(number="250107")
    assert res["Zaak"]["value"] is None
    assert replaced(review_case)

    # Clicking #review-case-recheck on an untouched failed case replaces old and clears selection
    res_fail = called(page, "case_rechecked", failed_case.case_id, "en")
    assert res_fail["Markdown"] == EN["review_recheck_started"].format(number="250105")
    assert res_fail["Zaak"]["value"] is None
    assert replaced(failed_case)

    # Clicking #review-case-recheck on a decided open review case keeps old open and opens a new case
    decided_case, _ = run(d, madeup_out, "MU06", "250106", now=NOW + timedelta(minutes=5))
    decide(decided_case, "RI1", "keep")
    decided_before = snapshot_tree(decided_case.root)
    res_decided = called(page, "case_rechecked", decided_case.case_id, "nl")
    assert res_decided["Zaak"]["value"] == decided_case.case_id
    assert not replaced(decided_case) and snapshot_tree(decided_case.root) == decided_before

    # All-cases dropdown recheck: empty pick asks user to choose first
    assert called(page, "all_case_rechecked", None, "nl")["review-recheck-note"] == NL["review_recheck_pick_first"]
    assert called(page, "all_case_rechecked", None, "en")["review-recheck-note"] == EN["review_recheck_pick_first"]

    # Picking the closed confirmation case rechecks it without modifying the closed case
    closed_before = snapshot_tree(closed_undoable.root)
    refreshed = handler(page, "recheck_choices_refreshed")("nl")
    assert closed_undoable.case_id in {cid for _, cid in refreshed["choices"]}
    rechecked_all = called(page, "all_case_rechecked", closed_undoable.case_id, "en")
    assert rechecked_all["review-recheck-note"] == EN["review_recheck_started"].format(number="250101")
    assert rechecked_all["review-recheck-pick"]["value"] is None
    assert snapshot_tree(closed_undoable.root) == closed_before
    assert len(list(root.glob("250101_*"))) == 2

    # Runner processes all newly queued recheck cases
    _pass(_Loop(d))
    assert all((path / "steps" / RESULT_FILE).is_file() for path in root.glob("250101_*"))

    # Language switch relabels all Beoordelen recheck controls via review_b_relabelled
    relabelled_en = called(page, "review_b_relabelled", "en", decided_case.case_id, None)
    assert relabelled_en["review-recheck-pick"]["label"] == EN["review_recheck_pick"]
    assert relabelled_en["review-all-recheck"] == {"__type__": "update", "value": EN["review_recheck"]}
    assert relabelled_en["review-recheck-note"] == ""
    assert relabelled_en["review-case-recheck"] == {"__type__": "update", "value": EN["review_recheck"], "visible": True}

    # Share link or page without settings file (acting=False) renders no recheck controls
    no_file_page = build_app(d)
    no_file_ids = by_elem_id(no_file_page)
    for elem in ("review-case-recheck", "review-recheck-row", "review-recheck-pick", "review-all-recheck", "review-recheck-note"):
        assert elem not in no_file_ids


# --- CLI python -m aid.review.recheck ---

def test_cli_rechecks_by_case_id_and_by_po_and_fails_cleanly_on_error(tmp_path, madeup_out):
    """python -m aid.review.recheck accepts an exact case_id or a PO number, reports whether the old case was replaced or kept,
    emits zero warnings under -W error, and exits non-zero on unknown targets."""
    d = deps(tmp_path, madeup_out)
    root = Path(d.settings.cases_root)
    closed, _ = run(d, madeup_out, "MU01", "250101", now=NOW)
    open_case_obj, _ = run(d, madeup_out, "MU07", "250107", now=NOW + timedelta(minutes=1))

    cmd = [sys.executable, "-B", "-W", "error", "-W", "ignore:The opentelemetry._logs module is deprecated:DeprecationWarning",
           "-m", "aid.review.recheck", "--cases", str(root)]

    # By exact case_id on closed case -> kept
    out_closed = subprocess.run([*cmd, closed.case_id], capture_output=True, text=True, check=False)
    assert out_closed.returncode == 0, out_closed.stderr
    assert f"(kept {closed.case_id})" in out_closed.stdout
    assert not replaced(closed)
    assert len(list(root.glob("250101_*"))) == 2

    # By PO number on untouched open case -> replaced
    out_po = subprocess.run([*cmd, "250107"], capture_output=True, text=True, check=False)
    assert out_po.returncode == 0, out_po.stderr
    assert f"(replaced {open_case_obj.case_id})" in out_po.stdout
    assert replaced(open_case_obj)
    assert len(list(root.glob("250107_*"))) == 2

    # Non-existent PO / case_id -> non-zero exit with clean stderr message
    out_bad = subprocess.run([*cmd, "999999"], capture_output=True, text=True, check=False)
    assert out_bad.returncode != 0 and "Error:" in out_bad.stderr
