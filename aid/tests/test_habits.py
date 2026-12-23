"""Tests of the rules that the aid suggests from what the buyer keeps deciding the same way (aid/review/habits.py): a price above the
limit that he took over eight times in a row over three days or more, without the tick for the article's price, suggests the supplier's
setting "Prijsverschil altijd overnemen"; a missing Incoterm that he left or acknowledged five times in a row suggests "geen vraag over
een ontbrekende leveringsconditie"; nothing for a supplier that has the rule, and nothing for six months after a "Nee"; and nothing is
switched on without the buyer's press. The history is made up under tmp_path (aid/tests/figures_fixture.py): about a hundred and fifty cases
of twenty suppliers, each built to show one rule or one boundary."""
import codecs
import itertools
import json
import shutil
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from aid.madeup.generate import BOLD, Row, Text, pdf_bytes
from aid.review import habits
from aid.review.buyer_settings import SUPPLIER_TICKS
from aid.review.habits import Habit
from aid.review.i18n import STRINGS
from aid.settings import load_settings
from aid.tests.conftest import SETTINGS
from aid.tests.figures_fixture import close_record, item, mark, price_write, put_case, undo_record
from aid.tryout_mark import FIRST_ROW

NOW = datetime(2026, 12, 22, 9, 0)               # a Tuesday
NL, EN = STRINGS["nl"], STRINGS["en"]
PRICE, MESSAGES_OFF = "price above threshold", "messages off for this supplier"
RULE_PRICE, RULE_INCOTERM = "price_taken_over_suppliers", "incoterm_not_needed_suppliers"
TRYOUT = pdf_bytes([[Row([Text(0, FIRST_ROW, BOLD, 14)])]], "made-up try-out order confirmation")
MONDAY = datetime(2026, 10, 5, 10, 0)
_numbers = itertools.count(1)


def price_case(cases: Path, supplier: str, closed: datetime, choice: str = "confirm", *, article: bool = False, prices: tuple[str, str] = ("2.00", "2.10"),
               undone: bool = False, **more) -> Path:
    """A case of the supplier whose one point, a price above the threshold, the buyer decided at `closed`."""
    records = [close_record(closed, {"RI1": (choice, article)})] + ([undo_record(closed + timedelta(hours=1), "w")] if undone else [])
    return put_case(cases, f"26{next(_numbers):04d}", closed - timedelta(hours=2), supplier=supplier, items=(item(1, PRICE, "price", *prices),),
                    records=records, **more)


def incoterm_case(cases: Path, supplier: str, closed: datetime, choice: str = "keep", *, present: bool = False) -> Path:
    """A case of the supplier whose one point, the missing Incoterm (or, with `present`, another Incoterm than the order's), was decided."""
    return put_case(cases, f"26{next(_numbers):04d}", closed - timedelta(hours=2), supplier=supplier, records=[close_record(closed, {"RI1": (choice, False)})],
                    items=(item(1, MESSAGES_OFF, "required_info", "FCA Rotterdam", "EXW" if present else None),))


def weekly(cases: Path, supplier: str, count: int, *, start: datetime = MONDAY, choice: str = "confirm", **more) -> list[Path]:
    """`count` price points of the supplier, one a week from `start`, each decided as `choice`."""
    return [price_case(cases, supplier, start + timedelta(days=7 * n), choice, **more) for n in range(count)]


def declined(cases: Path, supplier: str, rule: str, at: str) -> None:
    with open(cases / "suggestions_declined.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"supplier": supplier, "rule": rule, "at": at}) + "\n")


@pytest.fixture(scope="module")
def cases(tmp_path_factory):
    """Twenty suppliers, each with a history that shows one rule or one boundary (the comments say which)."""
    root = tmp_path_factory.mktemp("habits") / "cases"
    # S07: nine price differences taken over on nine Mondays, one of 25 percent (8.00 to 10.00), the others 5 percent; a try-out's "keep" in
    # between, which counts for nothing; and five times a missing Incoterm left as it was, on five days
    for n in range(9):
        price_case(root, "S07", MONDAY + timedelta(days=7 * n), prices=("8.00", "10.00") if n == 4 else ("2.00", "2.10"))
    price_case(root, "S07", datetime(2026, 11, 20, 10, 0), "keep", name="PROEF orderbevestiging 260000.pdf", content=TRYOUT)
    for day in (1, 2, 3, 4, 7):
        incoterm_case(root, "S07", datetime(2026, 12, day, 11, 0))
    # S09: eight in a row over exactly three days (3, 3 and 2 a day): the least that makes a suggestion
    for day, count in ((2, 3), (9, 3), (16, 2)):
        for hour in range(count):
            price_case(root, "S09", datetime(2026, 11, day, 10 + hour, 0))
    # S08: eight in a row but on two days; S10: seven on seven days
    for day in (2, 9):
        for hour in range(4):
            price_case(root, "S08", datetime(2026, 11, day, 10 + hour, 0))
    weekly(root, "S10", 7)
    # S11: six and then a "keep"; S12: four, one of them undone, four; S13: ten that also took the article's price; S14: three of those, then eight
    weekly(root, "S11", 6)
    price_case(root, "S11", MONDAY + timedelta(days=42), "keep")
    weekly(root, "S12", 4)
    price_case(root, "S12", MONDAY + timedelta(days=28), undone=True)
    weekly(root, "S12", 4, start=MONDAY + timedelta(days=35))
    weekly(root, "S13", 10, article=True)
    weekly(root, "S14", 3, article=True)
    weekly(root, "S14", 8, start=MONDAY + timedelta(days=21))
    # S15 has the rule; S16, S17 and S18 said "Nee": S16 less than six months ago, S17 exactly six, S18 to another suggestion
    for supplier in ("S15", "S16", "S17", "S18"):
        weekly(root, supplier, 9)
    declined(root, "S16", RULE_PRICE, "2026-06-22T09:01:00")
    declined(root, "S17", RULE_PRICE, "2026-06-22T09:00:00")
    declined(root, "S18", RULE_INCOTERM, "2026-12-01T09:00:00")
    # S19: eight and then a point of two prices decided apart; S20: nine and then a question to the supplier
    weekly(root, "S19", 8)
    put_case(root, f"26{next(_numbers):04d}", MONDAY + timedelta(days=56), supplier="S19",
             items=(item(1, PRICE, "price", "2.00", "2.10"), item(2, PRICE, "price", "3.00", "3.10")),
             records=[close_record(MONDAY + timedelta(days=58), {"RI1": ("confirm", False), "RI2": ("keep", False)})])
    weekly(root, "S20", 9)
    price_case(root, "S20", MONDAY + timedelta(days=63), "ask")
    # the Incoterm: S05 five times "keep"; S06 three times "keep" and twice "confirm"; S04 four; S03 four and one other Incoterm; S02 four and then
    # a question; S21 has the rule
    for supplier, choices in (("S05", ["keep"] * 5), ("S06", ["keep", "confirm", "keep", "confirm", "keep"]), ("S04", ["keep"] * 4),
                              ("S02", ["keep"] * 4 + ["ask"]), ("S21", ["keep"] * 5)):
        for n, choice in enumerate(choices):
            incoterm_case(root, supplier, datetime(2026, 12, 1 + n, 11, 0), choice)
    for n in range(4):
        incoterm_case(root, "S03", datetime(2026, 12, 1 + n, 11, 0))
    incoterm_case(root, "S03", datetime(2026, 12, 5, 11, 0), present=True)
    return root


HAVE = SETTINGS.model_copy(update={RULE_PRICE: ["S15"], RULE_INCOTERM: ["S21"]})


def found(cases: Path, settings=HAVE, now: datetime = NOW) -> dict[tuple[str, str], Habit]:
    return {(habit.kind, habit.supplier): habit for habit in habits.habits(cases, settings, now)}


# --- the rules ---

def test_the_suggestions_are_those_of_the_rules_in_their_order(cases):
    assert [(habit.kind, habit.supplier, habit.times, habit.days) for habit in habits.habits(cases, HAVE, NOW)] == [
        ("price", "S07", 9, 9), ("price", "S09", 8, 3), ("price", "S14", 8, 8), ("price", "S17", 9, 9), ("price", "S18", 9, 9),
        ("incoterm", "S05", 5, 5), ("incoterm", "S06", 5, 5), ("incoterm", "S07", 5, 5)]


def test_a_price_taken_over_nine_times_is_a_suggestion_with_its_period_and_its_largest_difference(cases):
    price = found(cases)[("price", "S07")]
    assert price == Habit("price", "S07", RULE_PRICE, 9, 9, date(2026, 10, 5), date(2026, 11, 30), Decimal("25"))     # 8.00 to 10.00


def test_a_missing_incoterm_left_five_times_is_a_suggestion_without_a_difference(cases):
    assert found(cases)[("incoterm", "S07")] == Habit("incoterm", "S07", RULE_INCOTERM, 5, 5, date(2026, 12, 1), date(2026, 12, 7), None)


def test_eight_in_a_row_on_two_days_and_seven_in_a_row_are_no_suggestion_and_eight_on_three_days_is(cases):
    assert ("price", "S08") not in found(cases) and ("price", "S10") not in found(cases)
    assert found(cases)[("price", "S09")].first == date(2026, 11, 2) and found(cases)[("price", "S09")].last == date(2026, 11, 16)


def test_another_decision_an_undo_and_the_article_price_end_the_run(cases):
    seen = found(cases)
    assert [name for name in ("S11", "S12", "S13", "S19", "S20") if ("price", name) in seen] == []     # keep; undone; article; mixed; ask
    assert seen[("price", "S14")].times == 8 and seen[("price", "S14")].first == date(2026, 10, 26)      # the three before it took the article's price


def test_a_takeover_marked_niet_invoeren_ends_the_run_and_one_taken_back_counts_again(tmp_path):
    root = tmp_path / "cases"
    for n in range(10):                                  # ten takeovers, one a week, the n-th prepared as the entry "w<n>"
        day = MONDAY + timedelta(days=7 * n)
        price_case(root, "S01", day, writes=(price_write("c", "260000", "1", "2.00", "2.10", f"w{n}", day, rule="B01"),))
    assert found(root)[("price", "S01")].times == 10
    mark(root, "w0", "dropped", NOW - timedelta(days=3))
    assert found(root)[("price", "S01")].times == 9                                  # the run goes back to the one after the dropped one
    mark(root, "w4", "dropped", NOW - timedelta(days=2))
    assert ("price", "S01") not in found(root)                                       # five in a row after it
    mark(root, "w4", "reopened", NOW - timedelta(days=1))
    assert found(root)[("price", "S01")].times == 9


def test_a_decision_on_a_try_out_or_on_another_incoterm_neither_ends_nor_makes_a_run(cases):
    seen = found(cases)
    assert seen[("price", "S07")].times == 9                                                           # the try-out's "keep" is no decision
    assert ("incoterm", "S03") not in seen                                                             # four missing, and one that was another Incoterm


def test_an_incoterm_left_or_acknowledged_counts_and_a_question_ends_the_run(cases):
    seen = found(cases)
    assert seen[("incoterm", "S06")].times == 5 and ("incoterm", "S05") in seen
    assert ("incoterm", "S04") not in seen and ("incoterm", "S02") not in seen


def test_nothing_is_suggested_for_a_supplier_that_has_the_rule_already(cases):
    assert not [habit for habit in habits.habits(cases, HAVE, NOW) if habit.supplier in ("S15", "S21")]
    assert found(cases, SETTINGS)[("price", "S15")].times == 9 and found(cases, SETTINGS)[("incoterm", "S21")].times == 5      # without the rule they are


def test_a_nee_holds_for_six_months_and_for_the_rule_it_was_said_to(cases):
    seen = found(cases)
    assert ("price", "S16") not in seen                                                               # said "Nee" at 9:01, six months back at 9:00
    assert ("price", "S17") in seen                                                                   # said "Nee" exactly six months ago
    assert ("price", "S18") in seen                                                                   # said "Nee" to the other rule
    assert ("price", "S16") in found(cases, now=datetime(2026, 12, 22, 9, 1))                          # a minute later it is six months


def test_six_months_end_on_the_same_day_of_the_month_and_a_short_month_gives_its_last_day(tmp_path):
    cases = tmp_path / "cases"
    weekly(cases, "S07", 9)
    declined(cases, "S07", RULE_PRICE, "2026-08-31T12:00:00")                                          # six months later: 28 February 2027
    assert habits.habits(cases, SETTINGS, datetime(2027, 2, 28, 11, 59)) == []
    assert [habit.supplier for habit in habits.habits(cases, SETTINGS, datetime(2027, 2, 28, 12, 0))] == ["S07"]


def test_a_line_of_the_file_of_nees_that_cannot_be_read_is_passed_over(tmp_path):
    cases = tmp_path / "cases"
    weekly(cases, "S07", 9)
    (cases / habits.DECLINED_FILE).write_text('{torn\n{"supplier": "S07"}\n[1]\n{"supplier": "S07", "rule": "' + RULE_PRICE + '", "at": "no time"}\n',
                                              encoding="utf-8")
    assert [habit.supplier for habit in habits.habits(cases, SETTINGS, NOW)] == ["S07"]


def test_without_cases_there_is_no_suggestion(tmp_path):
    assert habits.habits(tmp_path / "cases", SETTINGS, NOW) == []


def test_the_rules_are_the_ticks_of_the_supplier_form():
    assert {kind: SUPPLIER_TICKS[tick] for kind, tick in habits.TICKS.items()} == habits.RULES == {"price": RULE_PRICE, "incoterm": RULE_INCOTERM}
    assert (habits.TIMES, habits.DAYS, habits.MONTHS) == ({"price": 8, "incoterm": 5}, 3, 6)


def test_looking_writes_nothing(cases):
    before = {str(path): (path.stat().st_size, path.stat().st_mtime_ns) for path in cases.rglob("*") if path.is_file()}
    habits.habits(cases, HAVE, NOW)
    assert {str(path): (path.stat().st_size, path.stat().st_mtime_ns) for path in cases.rglob("*") if path.is_file()} == before


# --- the answers of the buyer ---

def own_copy(cases: Path, tmp_path: Path) -> Path:
    shutil.copytree(cases, tmp_path / "copy")
    return tmp_path / "copy"


def test_a_nee_is_one_line_in_a_file_of_its_own_and_the_suggestion_is_gone(cases, tmp_path):
    root = own_copy(cases, tmp_path)
    habit = found(root)[("price", "S07")]
    habits.decline(root, habit, datetime(2026, 12, 22, 9, 30))
    habits.decline(root, found(root)[("incoterm", "S05")], datetime(2026, 12, 22, 9, 31))
    lines = (root / habits.DECLINED_FILE).read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines[-2:]] == [{"supplier": "S07", "rule": RULE_PRICE, "at": "2026-12-22T09:30:00"},
                                                          {"supplier": "S05", "rule": RULE_INCOTERM, "at": "2026-12-22T09:31:00"}]
    seen = found(root, now=datetime(2026, 12, 23, 9, 0))
    assert ("price", "S07") not in seen and ("incoterm", "S05") not in seen and ("incoterm", "S07") in seen          # the other rule of S07 stays
    assert ("price", "S07") in found(root, now=datetime(2027, 6, 22, 9, 30))                                           # six months later it is back


def test_a_nee_makes_the_file_and_nothing_else(tmp_path):
    root = tmp_path / "cases"
    weekly(root, "S07", 9)
    before = {path for path in root.rglob("*")}
    habit = habits.habits(root, SETTINGS, NOW)[0]
    habits.decline(root, habit, NOW)
    assert {path for path in root.rglob("*")} - before == {root / habits.DECLINED_FILE}


def settings_file(tmp_path: Path, **values) -> tuple[Path, dict]:
    """A made-up settings file with odd bytes (a byte order mark, four spaces, the line ends of Windows), as the settings tab writes it."""
    data = json.loads(SETTINGS.model_dump_json()) | {"cases_root": "cases", "po_store_root": "po_store", "watched_folder": "inbox", "reader": "parser",
                                                       "buyer_name": "J\u00fcrgen"} | values
    path = tmp_path / "settings.json"
    path.write_bytes(odd(data))
    return path, data


def odd(data: dict) -> bytes:
    text = json.dumps(data, indent=4).replace('"authorization_limit": "5000"', '"authorization_limit": 5000.00')
    return codecs.BOM_UTF8 + text.replace("\n", "\r\n").encode("utf-8")


def test_a_ja_writes_the_supplier_into_its_setting_and_every_other_byte_of_the_file_stays(tmp_path):
    path, data = settings_file(tmp_path, **{RULE_PRICE: ["S02"]})
    price = Habit("price", "S07", RULE_PRICE, 9, 9, date(2026, 10, 5), date(2026, 11, 30), Decimal("25"))
    saved = habits.accept(path, price)
    assert saved.status == "saved" and saved.settings.price_taken_over_suppliers == ["S02", "S07"]
    assert path.read_bytes() == odd(data | {RULE_PRICE: ["S02", "S07"]})
    other = habits.accept(path, Habit("incoterm", "S07", RULE_INCOTERM, 5, 5, date(2026, 12, 1), date(2026, 12, 7), None))
    assert other.status == "saved" and path.read_bytes() == odd(data | {RULE_PRICE: ["S02", "S07"], RULE_INCOTERM: ["S07"]})
    assert load_settings(path).incoterm_not_needed_suppliers == ["S07"]


def test_a_ja_for_a_supplier_that_has_the_rule_writes_nothing(tmp_path):
    path, data = settings_file(tmp_path, **{RULE_PRICE: ["S07"]})
    before, stamp = path.read_bytes(), path.stat().st_mtime_ns
    saved = habits.accept(path, Habit("price", "S07", RULE_PRICE, 9, 9, date(2026, 10, 5), date(2026, 11, 30), None))
    assert saved.status == "unchanged" and path.read_bytes() == before and path.stat().st_mtime_ns == stamp


def test_a_ja_that_cannot_be_written_says_so_and_names_no_value(tmp_path):
    saved = habits.accept(tmp_path / "gone.json", Habit("price", "S07", RULE_PRICE, 9, 9, date(2026, 10, 5), date(2026, 11, 30), None))
    assert (saved.status, saved.error) == ("failed", "FileNotFoundError")
    broken = tmp_path / "broken.json"
    broken.write_text('{"language": ', encoding="utf-8")
    saved = habits.accept(broken, Habit("price", "S07", RULE_PRICE, 9, 9, date(2026, 10, 5), date(2026, 11, 30), None))
    assert saved.status == "failed" and broken.read_text(encoding="utf-8") == '{"language": '


def test_finding_a_habit_never_turns_a_rule_on(cases, tmp_path):
    path, data = settings_file(tmp_path)
    before = path.read_bytes()
    habits.habits(cases, load_settings(path), NOW)
    assert path.read_bytes() == before


# --- the words ---

def test_the_sentence_says_how_often_when_and_how_large_and_that_the_rule_holds_for_every_difference(cases):
    price = found(cases)[("price", "S07")]
    assert habits.sentence(price, NL) == ("U nam het prijsverschil van S07 de laatste 9 keer over, tussen 05-10-2026 en 30-11-2026 (grootste verschil: 25%). "
                                          "Als de assistent het voortaan zelf overneemt, geldt dat voor elk verschil, hoe groot ook.")
    assert habits.sentence(price, EN) == ("You took over the price difference of S07 the last 9 times, between 05-10-2026 and 30-11-2026 (largest difference: "
                                          "25%). If the assistant takes it over by itself from now on, that holds for every difference, however large.")
    incoterm = found(cases)[("incoterm", "S07")]
    assert habits.sentence(incoterm, NL) == (
        "Bij S07 liet u een ontbrekende leveringsconditie (Incoterm) de laatste 5 keer zo, tussen 01-12-2026 en 07-12-2026. Als de assistent die "
        "voortaan niet meer vraagt, geldt dat voor elke bevestiging van deze leverancier waarop de Incoterm ontbreekt.")
    assert habits.sentence(incoterm, EN).startswith("With S07 you left a missing delivery term (Incoterm) as it was the last 5 times, between 01-12-2026")


def test_the_largest_difference_is_written_with_one_decimal_at_most(cases):
    habit = found(cases)[("price", "S07")]._replace(largest=Decimal("12.3456"))
    assert "(grootste verschil: 12,3%)" in habits.sentence(habit, NL) and "(largest difference: 12.3%)" in habits.sentence(habit, EN)
    assert "grootste" not in habits.sentence(habit._replace(largest=None), NL) and "largest" not in habits.sentence(habit._replace(largest=None), EN)


def test_the_two_answers_are_named_in_the_words_of_the_page(cases):
    seen = found(cases)
    assert habits.yes_label(seen[("price", "S07")], NL) == "Ja, voor S07 altijd overnemen"
    assert habits.yes_label(seen[("price", "S07")], EN) == "Yes, always take over for S07"
    assert habits.yes_label(seen[("incoterm", "S07")], NL) == "Ja, bij S07 niet meer vragen"
    assert habits.yes_label(seen[("incoterm", "S07")], EN) == "Yes, stop asking about it for S07"
    assert (habits.no_label(NL), habits.no_label(EN)) == ("Nee, blijf het vragen", "No, keep asking me")


def test_the_html_has_a_sentence_for_each_suggestion_by_its_key_and_escapes_the_name(cases):
    seen = found(cases)
    soup = BeautifulSoup(habits.html([seen[("price", "S07")], seen[("incoterm", "S05")]], NL), "html.parser")
    assert [(li["data-habit"], li.get_text()) for li in soup.select("li.ia-fig-habit")] == [
        ("price:S07", habits.sentence(seen[("price", "S07")], NL)), ("incoterm:S05", habits.sentence(seen[("incoterm", "S05")], NL))]
    assert [span.get_text() for span in soup.select("li.ia-fig-habit")[0].select("span.ia-fig-nowrap")] == ["05-10-2026", "30-11-2026"]    # a day never breaks
    odd_name = seen[("price", "S07")]._replace(supplier='<b>S&"1"</b>')
    text = habits.html([odd_name], EN)
    assert "<b>" not in text and "&lt;b&gt;S&amp;&quot;1&quot;&lt;/b&gt;" in text.replace("&#x27;", "'")
    assert BeautifulSoup(habits.html([], NL), "html.parser").get_text() == "Er zijn nu geen voorstellen."
    assert BeautifulSoup(habits.html([], EN), "html.parser").get_text() == "There are no suggestions now."


def test_a_key_finds_its_suggestion(cases):
    listed = habits.habits(cases, HAVE, NOW)
    assert habits.find(listed, "price:S09") == listed[1] and habits.find(listed, "price:S99") is None and habits.find(listed, "") is None
    assert len({habit.key for habit in listed}) == len(listed)


def test_the_words_of_the_suggestions_are_in_both_languages_without_dashes():
    keys = sorted(key for key in NL if key.startswith("figures_habit"))
    assert keys and keys == sorted(key for key in EN if key.startswith("figures_habit"))
    assert not [key for key in keys if any(char in NL[key] + EN[key] for char in "\u2013\u2014")]
