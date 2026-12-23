"""Tests of the plain faults and the wrong words of the tab 'In Exact invoeren' (part 1 of the work of 22 December 2026): the list of
confirmations to attach is linear and counts a case that was checked again once; the words of the tab, of the Beoordelen table, of the
answer after a close and of the digest name the work that waits in Exact; an article price whose old value is unknown shows the price
entered last; a line change ticked and not yet checked says so."""
import time
from datetime import datetime
from pathlib import Path

from aid.case import open_case
from aid.execution.ops import WriteOp
from aid.execution.writer import PreparedWriter
from aid.review.hand_list import confirmations

NOW = datetime(2026, 12, 22, 9, 0)


def conf_case(cases: Path, po: str, minute: int, name: str = "MU_conf.pdf", content: bytes = b"%PDF one") -> tuple[str, str]:
    """A made-up case of the PO with one input file of this content: (its id, the path of the file in its input folder)."""
    source = cases.parent / "src" / f"{po}_{minute}" / name
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(content)
    made = open_case(cases, "confirmation", [source], po, datetime(2026, 12, 22, 8, minute))
    return made.case_id, str(made.root / "input" / name)


def attach(writer: PreparedWriter, case_id: str, po: str, document: str, at: datetime, status: bool = True) -> None:
    writer.apply(WriteOp(kind="attach_document", po_number=po, version=1, document=document), case_id, "R01", {}, at)
    if status:
        writer.apply(WriteOp(kind="set_status", po_number=po, version=1, old_value="Besteld", new_value="Bevestigd"), case_id, "R01", {}, at)


def test_confirmations_stay_linear_in_the_rows(tmp_path):
    """Finding confirmations-cannot-be-ticked, part A (1): the list was quadratic in the rows of prepared_changes.csv (4.3 s at 10,800
    rows) and ran at every press. It is one pass now: twice the rows take about twice the time, not four times (judged by the ratio, so
    that a busy machine does not fail it), and 5,000 rows give the rows they gave."""
    def made(count: int) -> Path:
        prepared = tmp_path / str(count) / "cases" / "prepared"
        writer = PreparedWriter(prepared)
        for number in range(count // 2):
            case = f"{250000 + number}_20261222T090000"
            attach(writer, case, str(250000 + number), str(tmp_path / "cases" / case / "input" / "c.pdf"), datetime(2026, 12, 22, 8, number % 60))
        return prepared

    def timed(prepared: Path) -> float:
        best = 1e9
        for _ in range(3):
            began = time.perf_counter()
            found = confirmations(prepared, NOW)
            best = min(best, time.perf_counter() - began)
        return best

    small, large = made(2500), made(5000)
    assert len(confirmations(large, NOW)) == 2500 and all(item["set_status"] for item in confirmations(large, NOW))
    assert timed(large) < 3.0 * timed(small) + 0.05


def test_a_case_checked_again_counts_its_confirmation_once(tmp_path):
    """Finding confirmations-cannot-be-ticked, part A (2): rows of one order with the same file content are one row, with the newest
    day. A re-check of a closed case lists the order twice, from two case folders; the file of another content stays a row of its own."""
    cases = tmp_path / "cases"
    writer = PreparedWriter(cases / "prepared")
    old_id, old_doc = conf_case(cases, "250101", 1)
    new_id, new_doc = conf_case(cases, "250101", 2)
    other_id, other_doc = conf_case(cases, "250101", 3, name="other.pdf", content=b"%PDF two")
    attach(writer, old_id, "250101", old_doc, datetime(2026, 12, 20, 9, 0))
    attach(writer, new_id, "250101", new_doc, datetime(2026, 12, 22, 8, 0))
    attach(writer, other_id, "250101", other_doc, datetime(2026, 12, 21, 8, 0))
    found = confirmations(cases / "prepared", NOW)
    assert [(item["po_number"], item["file"], item["date"], item["case_id"]) for item in found] == [
        ("250101", "MU_conf.pdf", "2026-12-22", new_id), ("250101", "other.pdf", "2026-12-21", other_id)]


def test_files_whose_content_cannot_be_read_are_never_merged(tmp_path):
    """A row whose case or file is gone has no content to compare: it stays a row of its own, as before."""
    cases = tmp_path / "cases"
    writer = PreparedWriter(cases / "prepared")
    for number in (1, 2):
        attach(writer, f"250102_2026122{number}T090000", "250102", str(cases / "gone" / "input" / "x.pdf"), datetime(2026, 12, 21, 9, number))
    assert len(confirmations(cases / "prepared", NOW)) == 2


# --- the words: the intro, the Beoordelen table, the answer after a close, the digest ---

from aid.execution.by_hand import changes, mark, open_changes  # noqa: E402
from aid.review import hand_list  # noqa: E402
from aid.review.hand_list import blocks, done_rows, done_text, intro  # noqa: E402
from aid.review.i18n import STRINGS  # noqa: E402
from aid.tests.test_hand_list import Asking, article, on_line  # noqa: E402

NL, EN = STRINGS["nl"], STRINGS["en"]


def test_the_intro_says_that_confirmations_wait_when_no_change_is_open():
    """Finding last-step-announced-nowhere (a): with no change open and confirmations waiting, the intro says so in place of 'Er is
    niets in te voeren'; with nothing waiting it says what it said."""
    for language, strings in (("nl", NL), ("en", EN)):
        assert intro([], 0, language, to_attach=0) == f"{strings['hand_intro']}\n\n{strings['hand_nothing']}"
        assert intro([], 0, language) == intro([], 0, language, to_attach=0)
        one, many = intro([], 0, language, to_attach=1), intro([], 0, language, to_attach=3)
        assert one == f"{strings['hand_intro']}\n\n{strings['hand_nothing_attach_one']}"
        assert many == f"{strings['hand_intro']}\n\n{strings['hand_nothing_attach_many'].format(n=3)}"
        assert strings["hand_nothing"] not in one + many
    assert "Bevestigd" in NL["hand_nothing_attach_many"] and "Bevestigd" in EN["hand_nothing_attach_many"]
    shown_open = [("po:250108", "Inkooporder 250108 (S08)", [("regel 1", "a")])]
    assert intro(shown_open, 0, "nl", to_attach=2) == intro(shown_open, 0, "nl")          # a change is open: the intro is as it was


def test_the_beoordelen_table_says_what_is_left_in_exact_for_a_closed_case():
    """Finding last-step-announced-nowhere (b): a closed case with a confirmation to attach says so, with open changes too it says both;
    every other state keeps its words."""
    from aid.review.page import _todo
    from aid.review.status import CaseLine

    closed = CaseLine("c1", "250101", "S01", datetime(2026, 12, 22, 9, 0), "closed_itself", None)
    assert _todo(closed, set()) == "nothing" and _todo(closed, {"c1"}) == "closed_changes"
    assert _todo(closed, set(), {"c1"}) == "closed_attach" and _todo(closed, {"c1"}, {"c1"}) == "closed_changes_attach"
    assert _todo(closed._replace(state="closed_by_you"), set(), {"c1"}) == "closed_attach"
    assert _todo(closed._replace(state="review"), {"c1"}, {"c1"}) == "review"
    assert NL["todo:closed_attach"] == "Voeg de bevestiging in Exact bij en zet de status op Bevestigd: tabblad In Exact invoeren."
    assert EN["todo:closed_changes_attach"] == "Enter the changes in Exact and attach the confirmation: tab Enter in Exact."
    assert NL["todo:closed_changes"] == "Voer de wijzigingen in Exact in: tabblad In Exact invoeren."          # as it was


def test_the_answer_after_a_close_ends_with_what_is_left_in_exact(tmp_path, madeup_out):
    """Finding last-step-announced-nowhere (c): the answer of a close of a case that is now closed ends with what is left in Exact for
    this order; not for a case that stays open, and not when nothing is left."""
    from aid.execution.writer import PreparedWriter
    from aid.pipeline import run_case
    from aid.review.app import decide
    from aid.review.page import close_text
    from aid.sources.upload import open_upload_case
    from aid.tests.conftest import deps

    d = deps(tmp_path, madeup_out, writer=PreparedWriter(tmp_path / "cases" / "prepared"))
    case = open_upload_case(d.settings.cases_root, [madeup_out / "MU07_conf.pdf"], "250107", "confirmation", d.clock())
    run_case(case, d)
    decide(case, "RI1", "confirm")
    text, still_open = close_text(case, d, "nl")
    assert still_open is False
    assert text == ("De zaak is nu: afgesloten. In Exact nog te doen voor deze order: 1 wijziging invoeren, de bevestiging bijvoegen en de "
                    "status op Bevestigd zetten. [Naar In Exact invoeren](?tab=invoeren&order=250107)")
    mark(tmp_path / "cases" / "prepared", [entry for change in open_changes(tmp_path / "cases" / "prepared") for entry in change.ids],
         "entered", datetime(2026, 11, 12, 10, 0))
    from aid.review.exact_work import left_text, work_of_case
    work = work_of_case(tmp_path / "cases" / "prepared", datetime(2026, 11, 12, 11, 0), case.case_id)
    assert (work.changes, work.attach, work.status) == (0, True, True)
    assert left_text(work, "en") == "Still to do in Exact for this order: attach the confirmation and set the status to Bevestigd."
    assert left_text(work._replace(changes=2, status=False), "en") == "Still to do in Exact for this order: enter 2 changes and attach the confirmation."
    assert left_text(work._replace(attach=False, status=False), "nl") == ""


def test_the_digest_names_the_confirmations_too():
    """Finding last-step-announced-nowhere (d): the first line of the digest counts the confirmations to attach as well, with the link,
    also on a day without changes; with none waiting it is the line it was."""
    from datetime import date

    from aid.notify import build_digest, list_link
    from aid.tests.conftest import SETTINGS

    link = list_link(SETTINGS)
    day = date(2026, 12, 22)
    assert f"In Exact in te voeren: 1 wijziging. Open het tabblad In Exact invoeren: {link}" in build_digest([], [], SETTINGS, day, to_enter=1).text
    both = build_digest([], [], SETTINGS, day, to_enter=2, to_attach=3).text
    assert f"In Exact in te voeren: 2 wijzigingen en 3 bevestigingen om bij te voegen. Open het tabblad In Exact invoeren: {link}" in both
    only = build_digest([], [], SETTINGS, day, to_enter=0, to_attach=1).text
    assert f"In Exact bij te voegen: 1 bevestiging. Open het tabblad In Exact invoeren: {link}" in only
    assert "In Exact" not in build_digest([], [], SETTINGS, day, to_enter=0, to_attach=0).text
    english = SETTINGS.model_copy(update={"language": "en"})
    assert f"To enter in Exact: 1 change and 2 confirmations to attach. Open the tab Enter in Exact: {list_link(english)}" in build_digest(
        [], [], english, day, to_enter=1, to_attach=2).text
    assert f"To attach in Exact: 2 confirmations. Open the tab Enter in Exact: {list_link(english)}" in build_digest(
        [], [], english, day, to_enter=0, to_attach=2).text


# --- d and e: the price entered last, the ticks not checked yet ---

def test_an_article_price_with_an_unknown_old_value_shows_the_price_entered_last(tmp_path, madeup_out):
    from aid.tests.conftest import deps

    d = deps(tmp_path, madeup_out)
    asking = Asking(tmp_path, d.store)
    [first] = asking.ask(asking.case("250108"), article("KM-0801", "12.63"))
    mark(asking.prepared, [first], "entered", datetime(2026, 12, 20, 10, 0))
    [second] = asking.ask(asking.case("250108"), article("KM-0801", "12.70"))
    [other] = asking.ask(asking.case("250108"), article("KM-0802", "3.00"))
    found = changes(asking.prepared)[0]
    earlier = hand_list.last_prices(found)
    assert earlier == {"KM-0801": ("12.63", "2026-12-20")}
    listed = blocks([change for change in found if change.state == "open"], d.store, asking.root, "nl", earlier=earlier)
    texts = [text for _, _, rows in listed for text, _ in rows]
    assert "artikel KM-0801: inkoopprijs 12,63 (door u ingevoerd op 20-12-2026) → 12,70" in texts
    assert "artikel KM-0802: nieuwe inkoopprijs 3,00 (geen vorige prijs in deze wijziging)" in texts          # nothing entered before: as it was
    english = blocks([change for change in found if change.state == "open"], d.store, asking.root, "en", earlier=earlier)
    assert "article KM-0801: purchase price 12.63 (entered by you on 20-12-2026) → 12.70" in [text for _, _, rows in english for text, _ in rows]
    plain = blocks([change for change in found if change.state == "open"], d.store, asking.root, "nl")
    assert "artikel KM-0801: nieuwe inkoopprijs 12,70 (geen vorige prijs in deze wijziging)" in [text for _, _, rows in plain for text, _ in rows]
    assert (second, other) and len(earlier) == 1


def test_a_put_back_as_the_last_entered_price_leaves_no_earlier_price(tmp_path, madeup_out):
    from aid.execution.writer import UNDO_RULE_ID
    from aid.tests.conftest import deps

    d = deps(tmp_path, madeup_out)
    asking = Asking(tmp_path, d.store)
    [first] = asking.ask(asking.case("250108"), article("KM-0801", "12.63"))
    mark(asking.prepared, [first], "entered", datetime(2026, 12, 20, 10, 0))
    assert hand_list.last_prices(changes(asking.prepared)[0]) == {"KM-0801": ("12.63", "2026-12-20")}
    mark(asking.prepared, [first], "reopened", datetime(2026, 12, 21, 10, 0))
    assert hand_list.last_prices(changes(asking.prepared)[0]) == {}                                # the tick was taken back
    assert UNDO_RULE_ID


def test_a_tick_that_no_print_has_shown_says_so_in_the_handled_list(tmp_path, madeup_out):
    from aid.tests.conftest import deps

    d = deps(tmp_path, madeup_out)
    asking = Asking(tmp_path, d.store)
    price, date_, art = asking.ask(asking.case("250108"), on_line("po_line_price", "250108", "1", "12.50", "12.70"),
                                   on_line("po_line_date", "250108", "1", "2026-11-16", "2026-11-23"), article("KM-0801", "12.70"))
    mark(asking.prepared, [price, art], "entered", datetime(2026, 12, 22, 10, 0))
    mark(asking.prepared, [date_], "dropped", datetime(2026, 12, 22, 10, 0))
    found = changes(asking.prepared)[0]
    now = datetime(2026, 12, 22, 12, 0)
    rows = done_rows(found, now, "nl", store=d.store, cases_root=asking.root)
    texts = [text for text, _ in rows]
    [line] = [text for text in texts if "prijs 12,50" in text]
    assert line.endswith("(door u afgevinkt op 22-12-2026, nog niet gecontroleerd)")
    assert [text for text in texts if "artikel" in text][0].endswith("(door u afgevinkt op 22-12-2026)")              # an article price is never checked
    assert [text for text in texts if "leverdatum" in text][0].endswith("(niet ingevoerd, op 22-12-2026)")
    assert hand_list.unchecked_count(found, now) == 1
    assert done_text(rows, "nl", unchecked=1).split("\n\n")[1] == NL["hand_unchecked_one"]
    assert done_text(rows, "en", unchecked=2).split("\n\n")[1] == EN["hand_unchecked_many"].format(n=2)
    assert done_text(rows, "nl") == done_text(rows, "nl", unchecked=0) and NL["hand_unchecked_one"] not in done_text(rows, "nl")
    english = [text for text, _ in done_rows(found, now, "en", store=d.store, cases_root=asking.root)]
    assert any(text.endswith("(ticked by you on 22-12-2026, not checked yet)") for text in english)
    assert "nieuwe afdruk" in NL["hand_unchecked_one"] and "export" in NL["hand_unchecked_one"]


def test_the_answer_after_a_close_has_a_link_to_the_tab():
    """Finding last-step-announced-nowhere (c): the answer of a close ends with a link that opens the tab, with the order in its address
    so that the search field of the tab is filled."""
    from aid.review.exact_work import go_link

    assert go_link("250107", "nl") == "[Naar In Exact invoeren](?tab=invoeren&order=250107)"
    assert go_link("250107", "en") == "[Go to Enter in Exact](?tab=invoeren&order=250107)"
    assert go_link(None, "nl") == "[Naar In Exact invoeren](?tab=invoeren)"
    assert go_link("25 01&07", "nl").endswith("order=25%2001%2607)")
