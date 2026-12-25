"""Tests of the tab "In Exact invoeren" as a view of the page's layout (design of 22 December 2026, section 8): the facts of its
rows (aid/review/hand_list.py), its HTML (aid/review/enter.py), the handlers that draw it and the controls of today that stay in the
page behind it (_hand_tab of aid/review/page.py, panel of aid/review/price_review.py), and its style rules and script
(aid/review/view_enter.py). No browser. Every order, price and supplier is made up."""
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from decimal import Decimal
from html.parser import HTMLParser

import pytest

from aid.case import load_case
from aid.execution.by_hand import MARKS_FILE, changes, link_put_back, mark
from aid.execution.writer import PREPARED_FILE, UNDO_RULE_ID, PreparedWriter
from aid.po_store import PoStore
from aid.review import enter, hand_list, layout, look, order_blocks, order_blocks_look, price_review, view_enter
from aid.review.i18n import STRINGS
from aid.review.page import import_gradio
from aid.tests.conftest import REPO_ROOT, deps
from aid.tests.css_rules import blocks as style_blocks, check_bans, rule, selectors
from aid.tests.fakes import case_result
from aid.tests.test_hand_list import LATER, NOW, Asking, article, on_line, one, ran
from aid.tests.test_hand_tab import hand_tab, inside, shown, tab_page, value_of

NL, EN = STRINGS["nl"], STRINGS["en"]
ODD = 'KM"<b>&\'x'                                         # a code that would be markup, were it not escaped


# --- a piece of HTML, read as a browser reads it ---

class Node:
    """An element of a piece of HTML: its name, its attributes, and in it its texts and its elements in their order."""

    def __init__(self, tag: str, attributes: dict[str, str | None]):
        self.tag, self.attributes, self.inside = tag, attributes, []

    def __getitem__(self, name: str) -> str | None:
        return self.attributes.get(name)

    def all(self, tag: str = "", kind: str = "", **attributes: str) -> list["Node"]:
        """The elements in it with this name, this class and these attributes ("_" for "-"; "" for any value), in their order."""
        found = []
        for child in self.inside:
            if isinstance(child, Node):
                fits = (not tag or child.tag == tag) and (not kind or kind in (child["class"] or "").split()) and all(
                    name.replace("_", "-") in child.attributes and value in ("", child[name.replace("_", "-")])
                    for name, value in attributes.items())
                found += ([child] if fits else []) + child.all(tag, kind, **attributes)
        return found

    def one(self, tag: str = "", kind: str = "", **attributes: str) -> "Node":
        [found] = self.all(tag, kind, **attributes)
        return found

    def said(self, language: str = "nl") -> str:
        """Its text as the page shows it in the language: what stands in an element of the other language is hidden there."""
        words = [child if isinstance(child, str) else child.said(language) for child in self.inside
                 if isinstance(child, str) or child["lang"] in (None, language)]
        return " ".join("".join(words).split()) if self.tag == "" else "".join(words)


class _Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("", {})
        self.open = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs))
        self.open[-1].inside.append(node)
        if tag not in ("input", "br"):
            self.open.append(node)

    def handle_startendtag(self, tag, attrs):
        self.open[-1].inside.append(Node(tag, dict(attrs)))

    def handle_endtag(self, tag):
        assert self.open[-1].tag == tag, (self.open[-1].tag, tag)        # every element closed, in its order
        self.open.pop()

    def handle_data(self, data):
        self.open[-1].inside.append(data)


def tree(text: str) -> Node:
    found = _Tree()
    found.feed(text)
    found.close()
    assert found.open == [found.root], [node.tag for node in found.open]
    return found.root


def said(node: Node, language: str = "nl") -> str:
    return " ".join(node.said(language).split())


def cells(row: Node, language: str = "nl") -> list[str]:
    return [said(cell, language) for cell in row.all("td")]


def seen_words(node: Node, language: str = "nl") -> str:
    """The text without what only a screen reader reads."""
    words = [child if isinstance(child, str) else seen_words(child, language) for child in node.inside
             if isinstance(child, str) or child["lang"] in (None, language) and "ia-sr" not in (child["class"] or "").split()]
    return " ".join("".join(f" {word} " for word in words).split())


def in_both(make) -> dict[str, list[dict]]:
    """What a function gives for a language, for both, as the page gives it to aid/review/enter.py."""
    return {language: make(language) for language in STRINGS}


# --- the facts of the rows ---

def table_of(asking: Asking, store, language: str = "nl") -> list[dict]:
    open_ = asking.open()
    return hand_list.table_rows(hand_list.blocks(open_, store, asking.root, language), open_, store, asking.root, language)


def test_a_row_of_the_table_knows_its_group(tmp_path, madeup_out):
    """The rows of one order stand together, and so do the article prices of one price list, which the group names as the dropdown
    "Prijslijst" of today does: the supplier and the time it was put on the list. A price that a confirmation asked stands under its
    supplier, and one that two lists ask under the newest. So a tick on a group is what "Groep invoeren" and "Prijslijst invoeren"
    of today are."""
    d = deps(tmp_path, madeup_out)
    asking = Asking(tmp_path, d.store)
    asking.prepared = asking.root / "prepared"                             # where the page keeps the list, and price_lists looks
    asking.writer = PreparedWriter(asking.prepared)
    case = asking.case("250108")
    asking.ask(case, on_line("po_line_price", "250108", "1", "12.50", "12.70"), article("KM-0801", "12.70"))
    asking.ask(asking.case("250114"), on_line("po_line_date", "250114", "1", "2026-11-16", "2026-W48"))
    load_case(asking.root, case).write_step(8, "result", case_result(case, "closed", supplier="S08"))
    for list_id, codes in (("pricelist_S05_20261221T010000", ("KM-0501", "KM-0502")), ("pricelist_S05_20261222T010000", ("KM-0502", "KM-0503"))):
        for code in codes:
            asking.writer.apply(article(code, "2.10", old="2.00"), list_id, "P01", {}, NOW)
    rows = {row["item"]: (row["group"], row["group_name"]) for row in table_of(asking, d.store) if row["order"] is None}
    assert rows == {"KM-0801": ("articles:S08", "S08"),
                    "KM-0501": ("articles:pricelist_S05_20261221T010000", "S05 (21-12-2026 01:00)"),
                    "KM-0502": ("articles:pricelist_S05_20261222T010000", "S05 (22-12-2026 01:00)"),
                    "KM-0503": ("articles:pricelist_S05_20261222T010000", "S05 (22-12-2026 01:00)")}
    orders = {row["order"]: (row["group"], row["group_name"]) for row in table_of(asking, d.store) if row["order"] is not None}
    assert orders == {"250108": ("po:250108", "S08"), "250114": ("po:250114", "S14")}
    # a price that is put back carries the id of its list, but no list has it to enter: it stands under the supplier
    [entered] = [change for change in asking.open() if change.article_code == "KM-0501"]
    mark(asking.prepared, entered.ids, "entered", NOW)
    undone = asking.writer.apply(article("KM-0501", "2.00", old="2.10"), "pricelist_S05_20261221T010000", UNDO_RULE_ID, {}, LATER)
    link_put_back(asking.prepared, undone.entry_id, entered.ids[0], LATER)
    [back] = [row for row in table_of(asking, d.store) if row["item"] == "KM-0501"]
    assert (back["back"], back["group"], back["group_name"]) == (True, "articles:S05", "S05")


def test_the_hint_of_the_authorization_stands_with_the_rows_of_its_order(tmp_path, madeup_out):
    """An order above the limit must be approved again after the change: every row of that order says so, for the row of its group,
    and the text above the list no longer does. No amount."""
    d = deps(tmp_path, madeup_out)
    asking = Asking(tmp_path, d.store)
    asking.ask(asking.case("250108"), on_line("po_line_price", "250108", "1", "12.50", "12.70"), article("KM-0801", "12.70"))     # total 58.50
    asking.ask(asking.case("250114"), on_line("po_line_date", "250114", "1", "2026-11-16", "2026-W48"))                         # total 272.40
    limited = PoStore(d.store.root, Decimal("100.13"))
    for language, strings in STRINGS.items():
        rows = table_of(asking, limited, language)
        assert [(row["order"], row["hint"]) for row in rows] == [("250108", ""), ("250114", strings["hand_hint"]), (None, "")]
        above = hand_list.intro(hand_list.blocks(asking.open(), limited, asking.root, language), 0, language)
        assert above == strings["hand_intro"]
    assert {row["hint"] for row in table_of(asking, d.store)} == {""}


def test_the_lines_above_the_list_are_given_by_the_key_of_their_text():
    """The head of the view draws in both languages what today's text above the list says in one: the same lines, by their key."""
    assert hand_list.intro_lines(nothing=False, passed=0) == [("hand_intro", {})]
    assert hand_list.intro_lines(nothing=True, passed=0, test_mode=True, routed=True) == [
        ("hand_intro_route", {}), ("hand_test_mode", {}), ("hand_nothing", {})]
    assert hand_list.intro_lines(nothing=True, passed=1) == [("hand_intro", {}), ("hand_unreadable_one", {})]
    assert hand_list.intro_lines(nothing=False, passed=3) == [("hand_intro", {}), ("hand_unreadable_many", {"n": 3})]
    for language, strings in STRINGS.items():
        assert hand_list.intro([], 3, language, test_mode=True) == "\n\n".join(
            (strings["hand_intro"], strings["hand_test_mode"], strings["hand_unreadable_many"].format(n=3)))


def test_the_handled_changes_say_what_happened_and_what_can_be_put_back(tmp_path, madeup_out):
    """Each handled change as a row, the newest first and with the value of today's list: what happened to it, on which day, and
    which of the two buttons it has. The buyer's own tick or drop can go back on the list; the old value can be asked for once the
    change stands in Exact, by whoever put it there."""
    d, prepared, _ = ran(tmp_path, madeup_out, "MU08", "MU14")
    root = d.settings.cases_root
    price, prices, date = (one(prepared, kind) for kind in ("po_line_price", "article_price", "po_line_date"))
    mark(prepared, price.ids, "entered", datetime(2026, 11, 18, 10, 0))
    mark(prepared, prices.ids, "dropped", datetime(2026, 11, 18, 11, 0))
    mark(prepared, date.ids, "seen", datetime(2026, 11, 19, 8, 0), by="version 2")
    writer = PreparedWriter(prepared)
    for at, (kind, line_id, new, by) in enumerate((("po_line_quantity", "2", "60", "exact"), ("po_line_date", "2", "2026-11-23", "export"))):
        [entry] = [writer.apply(on_line(kind, "250108", line_id, "50" if kind.endswith("quantity") else "2026-11-16", new), price.case_ids[0],
                                "B01", {}, datetime(2026, 11, 9, 9, 0))]
        mark(prepared, [entry.entry_id], "entered" if by == "exact" else "seen", datetime(2026, 11, 10 + at, 10, 0), by=by)
    old = writer.apply(on_line("po_line_price", "250108", "2", "1.00", "1.10"), price.case_ids[0], "B01", {}, NOW)
    mark(prepared, [old.entry_id], "entered", datetime(2026, 11, 5, 9, 0))                                    # more than 14 days ago
    all_ = changes(prepared)[0]
    rows = hand_list.done_table_rows(all_, LATER, "nl", d.store, root)
    today = hand_list.done_rows(all_, LATER, "nl", store=d.store, cases_root=root)
    assert [row["value"] for row in rows] == [value for _, value in today]
    assert [hand_list.label_of(change, d.store, root, "nl") for change in hand_list.handled(all_, LATER)] == [row["label"] for row in rows]
    shown = [(row["order"], row["supplier"], row["line"], row["item"], row["field"], row["old"], row["new"], row["how"], row["day"],
              row["reopen"], row["put_back"]) for row in rows]
    assert shown == [
        ("250114", "S14", "1", "KM-1401", "Leverdatum", "16-11-2026", "week 48 (2026): 23-11-2026 t/m 27-11-2026",
         "gezien in versie 2 van de inkooporder", "19-11-2026", False, True),
        (None, "S08", "", "KM-0801", "Inkoopprijs", "onbekend", "12,70", "niet ingevoerd", "18-11-2026", True, False),
        ("250108", "S08", "1", "KM-0801", "Prijs", "12,50", "12,70", "door u ingevoerd, nog niet gecontroleerd", "18-11-2026", True, True),
        ("250108", "S08", "2", "KM-0802", "Leverdatum", "16-11-2026", "23-11-2026", "gezien in een export uit Exact", "11-11-2026", False, True),
        ("250108", "S08", "2", "KM-0802", "Aantal", "50", "60", "door de assistent in Exact gezet", "10-11-2026", False, True)]
    english = hand_list.done_table_rows(all_, LATER, "en", d.store, root)
    assert [row["how"] for row in english] == ["seen in version 2 of the purchase order", "not entered", "entered by you, not checked yet",
                                               "seen in an export from Exact", "put into Exact by the assistant"]
    assert not any(row["back"] or row["tryout"] for row in rows)
    # a put-back and a change of a try-out document are marked, as on the list
    marked = [change.model_copy(update={"puts_back": "e1", "tryout": True}) if change.ids == price.ids else change for change in all_]
    assert [row["item"] for row in hand_list.done_table_rows(marked, LATER, "nl", d.store, root) if row["back"] and row["tryout"]] == ["KM-0801"]


def test_the_confirmations_are_given_as_rows(tmp_path):
    """Each confirmation to attach as a row: the order, its supplier, the file, the day, and the remark that the status stays as it is
    or that it is a try-out's, which is attached nowhere."""
    made = {"date": "2026-11-19", "po_number": "250114", "file": "MU14_conf.pdf", "set_status": True, "case_id": "250114_20261119T090000"}
    found = [made, {**made, "set_status": False}, {**made, "set_status": False, "tryout": True}]
    rows = hand_list.confirmation_table_rows(found, tmp_path / "cases", "nl")
    assert rows[0] == {"order": "250114", "supplier": "", "file": "MU14_conf.pdf", "day": "19-11-2026", "note": "", "waits": False}
    assert [(row["note"], row["waits"]) for row in rows] == [("", False), (NL["hand_attach_only"], True), (NL["hand_confirmation_tryout"], False)]
    assert [row["note"] for row in hand_list.confirmation_table_rows(found, tmp_path / "cases", "en")] == [
        "", EN["hand_attach_only"], EN["hand_confirmation_tryout"]]
    assert hand_list.confirmation_table_rows([], tmp_path / "cases", "nl") == []


# --- the list at the left and the heads ---

COUNTS = {"open": 3, "attach": 6, "done": 0, "tasks": 0}


def test_the_list_has_a_row_per_view_with_its_count():
    """The list at the left: its title with the button that reads the list again, and a row per view with its count and one line; the
    tasks of the price lists only while there is one, and the handled changes always last, for that work is finished. A count that cannot
    be read is a question mark. The row of the view on screen is marked by the script, so that a drawing of the server never changes the
    view."""
    drawn = tree(enter.views(COUNTS))
    nav = drawn.one("nav")
    assert "ia-both" in nav["class"] and nav.one("h2")["id"] == nav["aria-labelledby"] and said(nav.one("h2")) == NL["hand_tab"]
    refresh = nav.one("button", kind="ia-icon-btn")
    assert refresh["data-enter-act"] == "refresh" and (said(refresh), said(refresh, "en")) == (NL["refresh"], EN["refresh"])
    rows = nav.all("button", kind="ia-item")
    assert [row["data-value"] for row in rows] == ["open", "attach", "done"] and not any("aria-current" in row.attributes for row in rows)
    assert [seen_words(row) for row in rows] == ["Nog invoeren 3 Wijzigingen voor Exact", "Bijvoegen 6 Bevestigingen van 7 dagen",
                                                 "Afgehandeld 0 Laatste 14 dagen"]
    assert seen_words(rows[0], "en") == "To enter 3 Changes for Exact"
    with_tasks = tree(enter.views({**COUNTS, "tasks": 2})).all("button", kind="ia-item")
    assert [row["data-value"] for row in with_tasks] == ["open", "attach", "tasks", "done"]
    assert (seen_words(with_tasks[2]), seen_words(with_tasks[2], "en")) == ("Ontbreekt 2 Artikelen en prijzen", "Missing 2 Articles and prices")
    unread = tree(enter.views(dict.fromkeys(COUNTS, "?"))).all("button", kind="ia-item")
    assert [seen_words(row).split(" ")[-1 - len(NL[f"enter_about:{row['data-value']}"].split())] for row in unread] == ["?"] * 4
    assert enter.views(COUNTS) == enter.views(COUNTS)              # the same facts, the same HTML: the page library then draws nothing


def head_of(view: str, language: str = "nl", **facts) -> tuple[str, str, list[str], str]:
    """The head of a view as (its title, the line under it, its notices, the muted line in place of a table)."""
    counts = {**COUNTS, **facts.pop("counts", {})}
    [part] = tree(enter.titles(counts, facts.pop("lines", [("hand_intro", {})]), **facts)).all(data_view=view)
    state, nothing = part.all("p", kind="ia-state"), part.all("p", kind="ia-enter-nothing")
    assert part.one("header", kind="ia-head") and len(state) <= 1 and len(nothing) <= 1
    return (said(part.one("h2"), language), said(state[0], language) if state else "",
            [said(notice, language) for notice in part.all(kind="ia-notice")], said(nothing[0], language) if nothing else "")


def warned(view: str, **facts) -> bool:
    """Whether the line under the title of a view stands behind the icon of a warning."""
    [part] = tree(enter.titles({**COUNTS, **facts.pop("counts", {})}, facts.pop("lines", [("hand_intro", {})]), **facts)).all(data_view=view)
    [state] = part.all("p", kind="ia-state")
    return bool(state.all("svg", kind="ia-icon-attention")) and "tone-attention" in state["class"].split()


def test_each_view_has_its_head():
    """The title of each view and one line under it that says what to do, with what of the text above the list of today is no part of that
    line: the lines of the list that could not be read, as a notice, and "Er is niets in te voeren", in the place of the table."""
    assert head_of("open") == ("Nog invoeren", "Voer ze in Exact in en vink ze hier af.", [], "")
    assert head_of("open", "en")[:2] == ("To enter", "Enter them in Exact and tick them off here.")
    lines = [("hand_intro_route", {}), ("hand_unreadable_many", {"n": 3})]
    assert head_of("open", lines=lines) == ("Nog invoeren", "Vink aan wat de assistent in Exact mag zetten, of voer het zelf in en vink het hier af.",
                                            [NL["hand_unreadable_many"].format(n=3)], "")
    assert head_of("open", lines=[("hand_intro", {}), ("hand_nothing", {})])[3] == NL["hand_nothing"]
    # the confirmations: one, more, none, only of try-outs, and a file that cannot be read, which says so itself
    assert head_of("attach") == ("Bevestigingen om bij te voegen", "Voeg ze in Exact bij en zet de status op Bevestigd.", [], "")
    assert head_of("attach", counts={"attach": 1})[1] == "Voeg haar in Exact bij en zet de status op Bevestigd."
    assert head_of("attach", counts={"attach": 0})[1] == "Er zijn geen bevestigingen om bij te voegen."
    assert head_of("attach", counts={"attach": 0}, tryouts=True)[1] == NL["hand_confirmations_tryouts_only"]
    failed = {language: strings["settings_failed"].format(code="PermissionError") for language, strings in STRINGS.items()}
    assert head_of("attach", counts={"attach": "?"}, failed=failed) == ("Bevestigingen om bij te voegen", "", [failed["nl"]], "")
    assert head_of("attach", "en", counts={"attach": "?"}, failed=failed)[2] == [failed["en"]]
    assert head_of("done") == ("Afgehandeld", NL["hand_done_empty"], [], "")
    assert head_of("done", counts={"done": 2})[1] == "U kunt een wijziging weer op de lijst zetten."
    assert head_of("done", counts={"done": "?"})[1] == ""                      # the note above the table says why
    assert head_of("tasks", counts={"tasks": 2})[:2] == ("Ontbrekende artikelen en prijzen", "Vul ze in Exact aan en rond de taak hier af.")
    assert enter.titles(COUNTS, lines) == enter.titles(COUNTS, lines)


def test_in_the_test_mode_the_line_itself_names_the_test_exact():
    """The line under the title of everything that is done in Exact says that it is for the test Exact, behind the icon of a warning: it
    guards the real administration, so it stays, but it takes no bar above the table. Out of the test mode there is no icon, and neither
    has a line that asks for nothing in Exact."""
    said_nl = {"open": "Voer ze in het test-Exact in en vink ze hier af.", "attach": "Voeg ze in het test-Exact bij en zet de status op Bevestigd.",
               "tasks": "Vul ze in het test-Exact aan en rond de taak hier af."}
    said_en = {"open": "Enter them in the test Exact and tick them off here.", "attach": "Attach them in the test Exact and set the status to Bevestigd.",
               "tasks": "Add them in the test Exact and complete the task here."}
    test_mode, some = [("hand_intro", {}), ("hand_test_mode", {})], {"tasks": 2, "done": 2}
    for view, words in said_nl.items():
        assert (head_of(view, counts=some, lines=test_mode), head_of(view, "en", counts=some, lines=test_mode)[1]) == (
            (said(tree(enter.titles(COUNTS, test_mode)).one(data_view=view).one("h2")), words, [], ""), said_en[view])
        assert warned(view, counts=some, lines=test_mode) and not warned(view, counts=some), view
        assert "test" not in head_of(view, counts=some)[1], view
    assert head_of("attach", counts={"attach": 1}, lines=test_mode)[1] == "Voeg haar in het test-Exact bij en zet de status op Bevestigd."
    assert head_of("open", lines=[("hand_intro_route", {}), ("hand_test_mode", {})])[1] == (
        "Vink aan wat de assistent in het test-Exact mag zetten, of voer het zelf in en vink het hier af.")
    for view, facts in (("done", {}), ("done", {"counts": some}), ("attach", {"counts": {"attach": 0}})):
        assert not warned(view, lines=test_mode, **facts), view


# --- the tables ---

def test_an_order_with_one_change_is_one_row(tmp_path, madeup_out):
    """One row and one tick box for one change: the order with its supplier, the article with its line, the field, the old and the new
    value. The tick box has the value of today's tick box, is named as that box is, and is the tick of its order as well. The article
    prices keep the row of their group above them, also when there is one, and leave the cell of the order empty. "" when nothing is
    open."""
    d = deps(tmp_path, madeup_out)
    asking = Asking(tmp_path, d.store)
    asking.ask(asking.case("250108"), on_line("po_line_price", "250108", "1", "12.50", "12.70"), article("KM-0801", "12.70"))
    asking.ask(asking.case("250114"), on_line("po_line_date", "250114", "1", "2026-11-16", "2026-W48"))
    rows = in_both(lambda language: table_of(asking, d.store, language))
    values = [row["value"] for row in rows["nl"]]
    drawn = tree(enter.changes_table(rows, [values[1]]))
    frame = drawn.inside[0]
    assert "ia-both" in frame["class"] and re.fullmatch(r"\d+", frame["data-read"])
    table = frame.one("table", kind="ia-table")
    heads = table.one("thead").all("th")
    assert [seen_words(head) for head in heads] == ["", "Inkooporder", "Artikel", "Veld", "Oud", "", "Nieuw"]
    assert heads[0].one("input", id="hand-tick-all-box", type="checkbox") and said(heads[0]) == NL["other_tick_all"]
    bodies = [body.all("tr") for body in table.all("tbody")]
    assert [[row["class"] for row in body] for body in bodies] == [["ia-enter-row is-alone"], ["ia-enter-row is-alone"], ["is-group", "ia-enter-row"]]
    changed = [body[-1] for body in bodies]
    boxes = [row.one("input") for row in changed]
    assert [(box["data-value"], box["data-group"]) for box in boxes] == list(zip(values, ("po:250108", "po:250114", "articles:")))
    assert ["checked" in box.attributes for box in boxes] == [False, True, False]
    assert [said(row.one("label")) for row in changed] == [row["label"] for row in rows["nl"]]            # the names of today's tick boxes
    assert [said(row.one("label"), "en") for row in changed] == [row["label"] for row in rows["en"]]
    assert [[seen_words(cell) for cell in row.all("td")] for row in changed] == [
        ["", "250108 S08", "KM-0801 regel 1", "Prijs", "12,50", "", "12,70"],
        ["", "250114 S14", "KM-1401 regel 1", "Leverdatum", "16-11-2026", "", "week 48 (2026): 23-11-2026 t/m 27-11-2026"],
        ["", "", "KM-0801", "Inkoopprijs", "onbekend", "", "12,70"]]
    assert seen_words(changed[1], "en") == "250114 S14 KM-1401 line 1 Delivery date 16-11-2026 week 48 (2026): 23-11-2026 to 27-11-2026"
    assert [seen_words(bodies[2][0], language) for language in STRINGS] == ["Artikelprijzen", "Article prices"]
    assert enter.changes_table({"nl": [], "en": []}, []) == ""
    assert enter.changes_table(rows, []) != enter.changes_table(rows, [])                                # each drawing has its number


def test_an_order_with_more_changes_has_a_row_above_them(tmp_path, madeup_out):
    """An order with two changes or more, and the prices of one list: a row that names them, with a tick box for all, and under it a row per
    change whose cell of the order is empty. Each group is a body of the table of its own, in which that row stays in view."""
    d = deps(tmp_path, madeup_out)
    asking = Asking(tmp_path, d.store)
    asking.prepared = asking.root / "prepared"                             # where the page keeps the list, and price_lists looks
    asking.writer = PreparedWriter(asking.prepared)
    asking.ask(asking.case("250104"), on_line("po_line_price", "250104", "1", "2.00", "2.10"), on_line("po_line_quantity", "250104", "2", "5", "6"),
               on_line("po_line_date", "250104", "2", "2026-11-16", "2026-11-20"))
    asking.ask(asking.case("250108"), on_line("po_line_price", "250108", "1", "12.50", "12.70"))
    for code in ("KM-0501", "KM-0502"):
        asking.writer.apply(article(code, "2.10", old="2.00"), "pricelist_S05_20261222T010000", "P01", {}, NOW)
    rows = in_both(lambda language: table_of(asking, d.store, language))
    bodies = [body.all("tr") for body in tree(enter.changes_table(rows, [])).all("tbody")]
    assert [len(body) for body in bodies] == [4, 1, 3]
    order, _, prices = bodies
    assert [row["class"] for row in order] == ["is-group", *["ia-enter-row"] * 3] == [*(row["class"] for row in prices), "ia-enter-row"]
    assert [seen_words(order[0], language) for language in STRINGS] == ["Inkooporder 250104 S04", "Purchase order 250104 S04"]
    assert seen_words(prices[0]) == "Prijslijst S05 22-12-2026 01:00 Prijzen downloaden (csv voor Excel)"       # with its file, as with the switch
    assert (order[0].one("input")["data-group"], prices[0].one("input")["data-group"]) == ("po:250104", "articles:pricelist_S05_20261222T010000")
    assert "data-value" not in order[0].one("input").attributes                                  # a tick for the whole of it, no change itself
    assert [said(order[0].one("label"), language) for language in STRINGS] == [
        "Alle wijzigingen van Inkooporder 250104 selecteren", "Select all changes of Purchase order 250104"]
    for body in (order, prices):
        assert {row.one("input")["data-group"] for row in body[1:]} == {body[0].one("input")["data-group"]}
        assert [seen_words(row.one("td", kind="ia-enter-order")) for row in body[1:]] == [""] * (len(body) - 1)
    # what can be ticked is what today's tick boxes hold, each change once
    ticks = [box["data-value"] for body in bodies for row in body for box in row.all("input") if "data-value" in box.attributes]
    assert ticks == [row["value"] for row in rows["nl"]]


def copies_in(node: Node, language: str = "nl") -> list[tuple[str, str]]:
    """The copy buttons that the page shows in the language: (what each copies, its name)."""
    found = []
    for child in node.inside:
        if isinstance(child, Node) and child["lang"] in (None, language):
            found += [(child["data-copy"], said(child, language))] if "data-copy" in child.attributes else copies_in(child, language)
    return found


def test_the_copy_buttons_copy_what_todays_copy(tmp_path, madeup_out):
    """What a button copies and its name are those of the copy buttons of today (hand_list.copy_buttons), in the language of the page: a
    price stands in Exact with a comma in Dutch and with a point in English, so it has a button in each."""
    d = deps(tmp_path, madeup_out)
    asking = Asking(tmp_path, d.store)
    asking.ask(asking.case("250108"), on_line("po_line_price", "250108", "1", "12.50", "12.70"), article("KM-0801", "12.70"))
    asking.ask(asking.case("250114"), on_line("po_line_date", "250114", "1", "2026-11-16", "2026-W48"))
    body = tree(enter.changes_table(in_both(lambda language: table_of(asking, d.store, language)), [])).one("table").all("tr")[1:]
    for language, value in (("nl", "12,70"), ("en", "12.70")):
        drawn = [copies_in(row, language) for row in body]
        assert [[text for text, _ in row] for row in drawn] == [["250108", "KM-0801", value], ["250114", "KM-1401"], [], ["KM-0801", value]]
        today = {(text, name) for buttons in hand_list.copy_buttons(asking.open(), asking.root, language).values() for text, _, name in buttons}
        assert {pair for row in drawn for pair in row} == today
    assert [text for text, _ in copies_in(body[0])] == ["250108", "KM-0801", "12,70"]
    # of an order with more changes the row above them has the button of its number
    asking.ask(asking.case("250108"), on_line("po_line_quantity", "250108", "2", "50", "60"))
    body = tree(enter.changes_table(in_both(lambda language: table_of(asking, d.store, language)), [])).one("table").all("tr")[1:]
    assert [[text for text, _ in copies_in(row)] for row in body[:3]] == [["250108"], ["KM-0801", "12,70"], ["KM-0802", "60"]]


def test_a_note_a_hint_and_the_marks_stand_with_their_row(tmp_path, madeup_out):
    """The hint of the authorization stands in the row of its order, or, when that order has one change, on a line under it, with the note of
    the change; a note always stands on a line under its change. "Terugzetten" stands before the field and the mark of a try-out document
    behind the new value; a text of a document is text, never markup."""
    d = deps(tmp_path, madeup_out)
    asking = Asking(tmp_path, d.store)
    asking.ask(asking.case("250108"), article(ODD, "12.70"))
    asking.ask(asking.case("250108"), on_line("po_line_price", "250108", "1", "12.50", "12.70"))

    def told(language: str) -> list[dict]:
        rows = table_of(asking, d.store, language)
        rows[0] |= {"hint": STRINGS[language]["hand_hint"], "note": f"Exact {language} <i>12,80</i>", "back": True, "tryout": True}
        rows[1] |= {"group_name": 'S08 <img src="x">'}
        return rows
    drawn = enter.changes_table(in_both(told), [])
    assert "<b>" not in drawn and "<i>" not in drawn and "<img" not in drawn
    body = tree(drawn).one("table").all("tr")[1:]
    assert [row["class"] for row in body] == ["ia-enter-row is-alone", "ia-enter-note is-alone", "is-group", "ia-enter-row"]
    assert seen_words(body[0]) == "250108 S08 KM-0801 regel 1 Terugzetten Prijs 12,50 12,70 (proefdocument)"
    assert seen_words(body[0], "en") == "250108 S08 KM-0801 line 1 Put back Price 12.50 12.70 (try-out document)"
    assert body[1]["data-for"] == body[0].one("input")["data-value"]
    assert (seen_words(body[1]), seen_words(body[1], "en")) == (f"{NL['hand_hint']} Exact nl <i>12,80</i>", f"{EN['hand_hint']} Exact en <i>12,80</i>")
    assert len(body[1].all("svg", kind="ia-icon-attention")) == 2                                 # each on a line of its own
    assert seen_words(body[2]) == 'Artikelprijzen S08 <img src="x">'
    assert copies_in(body[3])[0] == (ODD, NL["hand_copy:article"].format(text=ODD)) and seen_words(body[3]).startswith(ODD)

    # an order with more changes says the hint once, in its row, and the note of a change stands under that change
    asking.ask(asking.case("250108"), on_line("po_line_quantity", "250108", "2", "50", "60"))

    def told_more(language: str) -> list[dict]:
        rows = table_of(asking, d.store, language)
        return [rows[0] | {"hint": STRINGS[language]["hand_hint"]}, rows[1] | {"hint": STRINGS[language]["hand_hint"], "note": "Exact toont nu 55."}, *rows[2:]]
    body = tree(enter.changes_table(in_both(told_more), [])).all("tbody")[0].all("tr")
    assert [row["class"] for row in body] == ["is-group", "ia-enter-row", "ia-enter-row", "ia-enter-note"]
    assert seen_words(body[0]) == f"Inkooporder 250108 S08 {NL['hand_hint']}" and EN["hand_hint"] in seen_words(body[0], "en")
    assert (seen_words(body[3]), body[3]["data-for"]) == ("Exact toont nu 55.", body[2].one("input")["data-value"])


def test_the_confirmations_stand_in_a_table_with_what_to_copy():
    """The confirmations to attach: the order and the name of the file with a copy button, the supplier, the day and the remark."""
    rows = [{"order": "250114", "supplier": "S14", "file": 'conf "<b>&.pdf', "day": "19-11-2026", "note": "", "waits": False},
            {"order": "250111", "supplier": "", "file": "MU11_conf.pdf", "day": "18-11-2026", "note": "", "waits": True},
            {"order": "", "supplier": "", "file": "PROEF.pdf", "day": "18-11-2026", "note": "", "waits": False}]

    def told(language: str) -> list[dict]:
        strings = STRINGS[language]
        return [rows[0], {**rows[1], "note": strings["hand_attach_only"]}, {**rows[2], "note": strings["hand_confirmation_tryout"]}]
    drawn = enter.attach_table(in_both(told))
    table = tree(drawn).one("table")
    assert "<b>&" not in drawn and [seen_words(head) for head in table.all("th")] == ["Inkooporder", "Leverancier", "Bestand", "Datum", "Opmerking"]
    body = table.one("tbody").all("tr")
    assert [[seen_words(cell) for cell in row.all("td")] for row in body] == [
        ["250114", "S14", 'conf "<b>&.pdf', "19-11-2026", ""], ["250111", "", "MU11_conf.pdf", "18-11-2026", NL["hand_attach_only"]],
        ["", "", "PROEF.pdf", "18-11-2026", NL["hand_confirmation_tryout"]]]
    assert seen_words(body[1], "en").endswith(EN["hand_attach_only"])
    assert copies_in(body[0]) == [("250114", "Kopieer 250114, inkoopordernummer"), ('conf "<b>&.pdf', 'Kopieer conf "<b>&.pdf, bestandsnaam')]
    assert [len(row.all("svg", kind="ia-icon-attention")) for row in body] == [0, 1, 0]
    assert enter.attach_table({"nl": [], "en": []}) == ""


def done_row(**more) -> dict:
    return {"value": "e1+e2", "label": "Inkooporder 250108 (S08), regel 1", "order": "250108", "supplier": "S08", "line": "1", "item": "KM-0801",
            "field": "Prijs", "old": "12,50", "new": "12,70", "back": False, "tryout": False, "how": "door u ingevoerd", "day": "18-11-2026",
            "reopen": True, "put_back": True, **more}


def test_the_handled_changes_stand_in_a_table_with_their_buttons():
    """The handled changes in the columns of the open ones, so that a change keeps its place when it moves from the one list to the other: in
    the place of the tick box the mark of how it ended, and after the values what happened, with its day, and the buttons the change has,
    each with the value of today's list and, for a screen reader, the change it is about."""
    rows = [done_row(), done_row(value="e3", order=None, line="", item=ODD, reopen=False, back=True, tryout=True), done_row(value="e4", put_back=False)]
    drawn = enter.done_table({"nl": rows, "en": [row | {"old": "12.50", "new": "12.70"} for row in rows]})
    frame = tree(drawn).inside[0]
    assert frame["data-read"] and "<b>&" not in drawn
    open_heads = tree(enter.changes_table({"nl": [CHANGE], "en": [CHANGE]}, [])).all("th")
    assert [seen_words(head) for head in frame.all("th")] == [*(seen_words(head) for head in open_heads), "", ""]
    assert [said(head) for head in frame.all("th")[-2:]] == [NL["enter_how"], NL["enter_actions"]]
    body = frame.one("tbody").all("tr")
    assert [seen_words(cell) for cell in body[0].all("td")] == [
        "", "250108 S08", "KM-0801 regel 1", "Prijs", "12,50", "", "12,70", "18-11-2026 · door u ingevoerd", "Weer op de lijst Oude waarde op de lijst"]
    assert seen_words(body[0].all("td")[-1], "en") == "Back on the list Old value on the list"
    assert [seen_words(cell) for cell in body[1].all("td")][:7] == ["", "Artikelprijs S08", ODD, "Terugzetten Prijs", "12,50", "", "12,70 (proefdocument)"]
    assert "12.50" in seen_words(body[0], "en") and "line 1" in seen_words(body[0], "en")
    # the arrow leads from the old value to the new one, and a new line has no old one
    added = enter.done_table({language: [done_row(line="", item="INK", old="", new="18,50"), done_row()] for language in ("nl", "en")})
    assert [len(row.one("td", kind="ia-enter-arrow").all("svg")) for row in tree(added).one("tbody").all("tr")] == [0, 1]
    # a check once Exact holds the value, a cross for a change that was not entered
    assert [row.all("td")[0]["class"] for row in body] == ["ia-enter-mark is-done", "ia-enter-mark is-done", "ia-enter-mark is-problem"]
    pressed = [[(button["data-enter-act"], button["data-value"]) for button in row.all("button")] for row in body]
    assert pressed == [[("reopen", "e1+e2"), ("put_back", "e1+e2")], [("put_back", "e3")], [("reopen", "e4")]]
    assert said(body[0].all("button")[0]) == "Weer op de lijst: Inkooporder 250108 (S08), regel 1"
    assert enter.done_table({"nl": [], "en": []}) == ""


def test_the_tasks_of_the_price_lists_stand_in_a_table():
    """What a price list misses: the article with its copy button, its supplier, what is missing, the price on the list and its place,
    each row with the value of today's tick box of that task."""
    rows = [{"value": "S08|KM-0811", "code": "KM-0811", "supplier": "S08", "missing": "Niet in Exact-export · adviesprijs", "price": "31,20 EUR", "place": "regel 14"},
            {"value": "k2", "code": ODD, "supplier": "S08", "missing": "Prijs ontbreekt", "price": "", "place": "regel 15"}]
    drawn = enter.tasks_table({"nl": rows, "en": [row | {"missing": "Price missing"} for row in rows]})
    frame = tree(drawn).inside[0]
    assert frame["data-read"] and "<b>&" not in drawn
    heads = frame.all("th")
    assert [seen_words(head) for head in heads] == ["", "Artikel", "Leverancier", "Wat er ontbreekt", "Prijs op de lijst", "Plaats"]
    assert said(heads[0]) == "Alle taken selecteren" and heads[0].one("input", type="checkbox")
    body = frame.one("tbody").all("tr")
    assert [row.one("input")["data-value"] for row in body] == ["S08|KM-0811", "k2"]
    assert said(body[0].one("label")) == "Taak KM-0811 selecteren" and said(body[0].one("label"), "en") == "Select task KM-0811"
    assert [seen_words(cell) for cell in body[0].all("td")] == ["", "KM-0811", "S08", "Niet in Exact-export · adviesprijs", "31,20 EUR", "regel 14"]
    assert seen_words(body[1], "en") == f"{ODD} S08 Price missing regel 15"
    assert copies_in(body[1]) == [(ODD, NL["hand_copy:article"].format(text=ODD))]
    assert enter.tasks_table({"nl": [], "en": []}) == ""


CHANGE = {"value": "e1", "label": "x", "order": "250108", "supplier": "S08", "line": "1", "item": "KM-0801", "field": "Prijs", "old": "1", "new": "2",
          "back": True, "tryout": True, "note": "n", "copies": {"order": "250108", "article": "KM-0801", "value": "2"}, "group": "po:250108",
          "group_name": "S08", "hint": "h", "old_day": "24-11-2026", "told": ["per 23-12-2026"], "list": ""}
TASK = {"value": "k", "code": "KM", "supplier": "S08", "missing": "m", "price": "1", "place": "p"}
CONFIRMATION = {"order": "250108", "supplier": "S08", "file": "f.pdf", "day": "18-11-2026", "note": "n", "waits": True}


@pytest.mark.parametrize("ends", [{"nl": "", "en": ""}, {"nl": "1", "en": "2"}], ids=["same", "differs"])
@pytest.mark.parametrize("draw, row", [(lambda drawn: enter.changes_table(drawn, []), CHANGE), (enter.done_table, done_row()),
                                       (enter.attach_table, CONFIRMATION), (enter.tasks_table, TASK)], ids=["changes", "done", "attach", "tasks"])
def test_no_value_of_a_row_is_markup(draw, row, ends):
    """Every value of a row can come from a document, a file or an export: whichever of them holds marks, it is drawn as text and as the
    whole value of its attribute, in both languages, also where it differs between them."""
    def with_marks(value, language):
        odd = ODD + ends[language]
        return {part: odd for part in value} if isinstance(value, dict) else odd if isinstance(value, str) else value
    for key in row:
        html = draw({language: [row | {key: with_marks(row[key], language)}] for language in STRINGS})
        assert "<b>&" not in html, key
        named = {value for node in tree(html).all() for value in node.attributes.values() if value and "KM" in value}
        assert named <= {"KM", "KM-0801", *(ODD + end for end in ends.values())}, key
    whole = draw({language: [{key: with_marks(value, language) for key, value in row.items()}] for language in STRINGS})
    assert "<b>&" not in whole and all(said(tree(whole), language).count(ODD + ends[language]) >= 4 for language in STRINGS)


@pytest.mark.parametrize("draw", ["views", "titles", "changes", "done", "attach", "tasks"])
def test_what_is_drawn_stands_in_both_languages(draw):
    """The outer element of each block has the class by which the style hides the other language, so that the language switch asks the
    server for nothing; every text that differs stands once in each language."""
    html = {"views": lambda: enter.views({**COUNTS, "tasks": 1}), "titles": lambda: enter.titles(COUNTS, [("hand_intro", {}), ("hand_test_mode", {})]),
            "changes": lambda: enter.changes_table({"nl": [CHANGE], "en": [CHANGE]}, []), "done": lambda: enter.done_table({"nl": [done_row()], "en": [done_row()]}),
            "attach": lambda: enter.attach_table({"nl": [CONFIRMATION], "en": [CONFIRMATION]}),
            "tasks": lambda: enter.tasks_table({"nl": [TASK], "en": [TASK]})}[draw]()
    outer = [node for node in tree(html).inside if isinstance(node, Node)]
    assert outer and all("ia-both" in node["class"].split() for node in outer)
    assert html.count('<span lang="nl">') == html.count('<span lang="en">') > 0
    assert not re.search(r"https?:", html) and "aria-label=" not in html and " title=" not in html      # no text of one language alone


def test_the_html_is_made_without_the_page_library():
    code = "import sys; import aid.review.enter; assert 'gradio' not in sys.modules"
    subprocess.run([sys.executable, "-c", code], check=True, cwd=REPO_ROOT)


# --- the handlers that draw the tab ---

def listeners(page, name: str) -> list:
    """Every listener of the page that runs the function of that name."""
    return [f for f in page.fns.values() if getattr(f.fn, "__name__", "") == name]


def run(page, name: str, *args):
    return listeners(page, name)[0].fn(*args)


def at(page, elem_id: str):
    [found] = [block for block in page.blocks.values() if getattr(block, "elem_id", None) == elem_id]
    return found


def counted(page, name: str = "hand_views_drawn") -> dict[str, str]:
    """The views in the list at the left with their counts, as a handler draws them."""
    rows = tree(run(page, name)[0]).all("button", kind="ia-item")
    return {row["data-value"]: said(row.one(kind="ia-item-a").inside[-1]) for row in rows}


def heads(page, view: str, language: str = "nl") -> str:
    """The head of a view as its handler draws it, as text."""
    return seen_words(tree(run(page, "hand_views_drawn")[1]).one(data_view=view), language)


def handled_table(page) -> str:
    """The table of the handled changes as the handler of the views draws it."""
    return run(page, "hand_views_drawn")[2]


def tasks_table(page) -> str:
    """The table of the tasks of the price lists as the handler of the views draws it."""
    return run(page, "hand_views_drawn")[3]


def two_tasks(root) -> None:
    """Two open tasks of a price list, and one that was finished, in the file where the tab "Prijslijst" puts them."""
    path = price_review.todo_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "k1": {"name": "S08", "kind": "new", "code": "KM-0811", "price": "31,20 EUR", "where": "p. 14", "amount": "31.20", "currency": "EUR", "basis": "1"},
        "k2": {"name": "S08", "kind": "price", "code": ODD, "price": "", "where": "rij 15", "advisory": True},
        "k3": {"name": "S08", "kind": "new", "code": "KM-0899", "price": "", "where": "rij 16", "closed": "2026-11-12T09:00:00"}}), encoding="utf-8")


def test_the_views_count_what_there_is_to_do(tmp_path, madeup_out):
    """The list of views is read from the files: the open changes, the confirmations to attach, the changes handled in the last 14 days
    and the open tasks of the price lists, whose view is there only while there is one. A press of the tab changes the counts, and the
    timer's handler reads the same. Nothing is written."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    assert counted(page) == {"open": "3", "attach": "2", "done": "0"} == counted(page, "hand_views_ticked")
    assert heads(page, "open") == "Nog invoeren Voer ze in Exact in en vink ze hier af." and NL["hand_done_empty"] in heads(page, "done")
    price = value_of(shown(page, "list_opened", "nl"), "prijs 12,50")
    run(page, "changes_entered", [price], "nl")
    two_tasks(d.settings.cases_root)
    before = {path: path.read_bytes() for path in d.settings.cases_root.rglob("*") if path.is_file()}
    assert counted(page) == {"open": "2", "attach": "2", "done": "1", "tasks": "2"} == counted(page, "hand_views_ticked")
    run(page, "changes_dropped", [value for _, value in shown(page, "list_opened", "nl")["rows"]["choices"]], "nl")
    # nothing to enter while confirmations wait: their number is the press that shows them, and one stands in the singular
    assert counted(page)["open"] == "0" and heads(page, "open").endswith("Er is niets in te voeren. Er wachten 2 bevestigingen")
    [go] = tree(run(page, "hand_views_drawn")[1]).one("p", kind="ia-enter-nothing").all("button")
    assert (go["data-enter-act"], go["data-value"]) == ("view", "attach") and "view: (press) => { enterSeen(press.dataset.value);" in view_enter.JS
    assert head_of("open", lines=[("hand_intro", {}), ("hand_nothing_attach_one", {"n": 1})])[3] == "Er is niets in te voeren. Er wacht 1 bevestiging"
    assert {path for path in d.settings.cases_root.rglob("*") if path.is_file()} == set(before)


def test_a_list_that_cannot_be_read_is_no_empty_list(tmp_path, madeup_out):
    """A list that was changed outside the assistant counts "?" and says nothing of an empty list; the note of the list says what to do
    (test_hand_tab), and the head of the confirmations, which stand in the same file, that they could not be read. The timer then
    leaves the counts as they are, as it leaves the tab's label, and the table of the handled changes stays as it was."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    rows = prepared / PREPARED_FILE
    rows.write_bytes(rows.read_bytes().replace(b",", b";"))
    same = {"__type__": "update"}
    assert counted(page) == {"open": "?", "attach": "?", "done": "?"}
    assert NL["hand_nothing"] not in heads(page, "open") and heads(page, "done") == "Afgehandeld"
    for language, strings in STRINGS.items():
        assert heads(page, "attach", language) == f"{strings['hand_confirmations']} {strings['hand_list_changed']}"
    assert run(page, "confirmations_drawn", "nl") == ""
    assert run(page, "hand_views_ticked") == (same, same) and handled_table(page) == same


def test_lines_of_the_list_that_cannot_be_read_are_a_notice(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    (prepared / MARKS_FILE).write_text('{"entry_id": "9f0e", "mark": "ent', encoding="utf-8")
    assert NL["hand_unreadable_one"] in heads(page, "open") and EN["hand_unreadable_one"] in heads(page, "open", "en")


def test_the_tasks_have_a_table_and_a_sentence_when_their_file_cannot_be_read(tmp_path, madeup_out):
    """The open tasks in their table, not the finished one. A file of the tasks that cannot be read has no table: its view counts "?", and the
    panel says why in the language of the page (price_review.panel), so that the tasks do not disappear without a word."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    assert tasks_table(page) == "" and "tasks" not in counted(page)
    two_tasks(d.settings.cases_root)
    body = tree(tasks_table(page)).one("tbody").all("tr")
    assert [row.one("input")["data-value"] for row in body] == ["k1", "k2"]
    assert [[seen_words(cell) for cell in row.all("td")[1:]] for row in body] == [
        ["KM-0811", "S08", "Niet in Exact-export", "31,20 EUR", "p. 14"], [ODD, "S08", "Prijs ontbreekt · adviesprijs", "", "rij 15"]]
    price_review.todo_path(d.settings.cases_root).write_text("[]", encoding="utf-8")
    assert tasks_table(page) == "" and counted(page)["tasks"] == "?"
    box, sentence, *_ = run(page, "price_tasks_shown", "nl")
    assert box["visible"] is True and sentence["value"] == "Kan de taken niet openen of opslaan."


def test_the_button_of_the_tasks_counts_them(tmp_path, madeup_out):
    """Inactive until a task is ticked, then with their number, as the two buttons of the changes; the button of today, which the panel
    leaves inactive after each read, as nothing is ticked then."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    [f] = listeners(page, "hand_tasks_counted")
    assert f.targets == [(at(page, "price-todo-items")._id, "change")] and f.outputs == [at(page, "price-todo-done")]
    assert f.fn(["k1", "k2"], "nl") == {"__type__": "update", "value": "Taken afronden (2)", "interactive": True}
    assert f.fn(["k1"], "en") == {"__type__": "update", "value": "Complete tasks (1)", "interactive": True}
    for nothing in ([], None):
        assert f.fn(nothing, "nl") == {"__type__": "update", "value": "Taken afronden", "interactive": False}
    two_tasks(d.settings.cases_root)
    assert run(page, "price_tasks_shown", "nl")[3] == {"__type__": "update", "value": "Taken afronden", "interactive": False}


def test_the_handled_changes_are_drawn_from_the_files(tmp_path, madeup_out):
    page, prepared, d = tab_page(tmp_path, madeup_out)
    assert handled_table(page) == ""
    price = value_of(shown(page, "list_opened", "nl"), "prijs 12,50")
    run(page, "changes_entered", [price], "nl")
    [row] = tree(handled_table(page)).one("tbody").all("tr")
    assert {button["data-value"] for button in row.all("button")} == {price}
    assert [seen_words(cell) for cell in row.all("td")][:4] == ["", "250108 S08", "KM-0801 regel 1", "Prijs"]


# --- how it is joined to the page of today ---

NEW = {"hand_views_drawn", "hand_views_ticked", "hand_tasks_counted", "hand_new_gone"}


def test_the_new_handlers_stand_beside_those_of_today(tmp_path, madeup_out):
    """What the tab draws is read with the list (the page loaded, the tab selected, "Lijst vernieuwen") and after each press that can
    change it, all of it in one answer, for every answer costs the browser a pass over the whole page; and its counts on the timer too:
    without the queue and without a sign of loading, writing only into the HTML of the tab. The timer leaves the tables as they are.
    None is bound to the language switch, for what they draw stands in both languages."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    [refresh] = [block for block in inside(hand_tab(page)) if isinstance(block, gr.Button) and block.value == NL["refresh"]]
    [timer] = [block for block in page.blocks.values() if isinstance(block, gr.Timer)]
    reads = sorted([(page._id, "load"), (hand_tab(page)._id, "select"), (refresh._id, "click")])
    presses = ["block_entered", "change_put_back", "change_reopened", "changes_dropped", "changes_entered", "last_undone", "price_tasks_finished",
               "pricelist_entered", "pricelist_not_entered"]
    drawn = listeners(page, "hand_views_drawn")
    assert all([block.elem_id for block in f.outputs] == ["hand-views", "hand-titles", "hand-done-table", "price-todo-table"] and not f.inputs for f in drawn)
    assert [sorted(f.targets) for f in drawn if f.trigger_after is None] == [reads]
    assert sorted(page.fns[f.trigger_after].fn.__name__ for f in drawn if f.trigger_after is not None) == presses              # one answer for each
    [ticked] = listeners(page, "hand_views_ticked")
    assert ticked.targets == [(timer._id, "tick")] and [block.elem_id for block in ticked.outputs] == ["hand-views", "hand-titles"]
    for name in NEW:
        assert all(f.queue is False and f.show_progress == "hidden" for f in listeners(page, name)), name
    [language] = [block for block in page.blocks.values() if isinstance(block, gr.Radio) and block.label == NL["language"]]
    assert not NEW & {getattr(f.fn, "__name__", "") for f in page.fns.values() if (language._id, "change") in f.targets}


def test_the_list_and_the_work_are_two_columns_of_the_skeleton(tmp_path, madeup_out):
    """The tab is a view of the skeleton: a row that holds the column of the list and the column of the work. The list is a column with its
    HTML in it, for the page library writes a class of an HTML component on two of its elements, and the list would be drawn twice."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    view = at(page, "hand-page")
    listed, work = view.children
    assert isinstance(view, gr.Row) and view.elem_classes == ["ia-view"]
    assert isinstance(listed, gr.Column) and listed.elem_classes == ["ia-list"] and [child.elem_id for child in listed.children] == ["hand-views"]
    assert isinstance(work, gr.Column) and (work.elem_id, work.elem_classes) == ("hand-work", ["ia-work"])
    assert not [block.elem_id for block in inside(view) if isinstance(block, gr.HTML) and {"ia-list", "ia-work"} & set(block.elem_classes or [])]


def test_the_script_finds_todays_buttons_at_their_places(tmp_path, madeup_out):
    """The script presses and ticks today's controls, which have no name of their own on the page: it finds them by their place. Each
    selector is read here from the script and followed in the page as it is built, so that whoever moves a button sees it fail."""
    gr = import_gradio()
    page, prepared, d = tab_page(tmp_path, madeup_out)
    script = view_enter.JS

    def buttons(parent) -> list[str]:
        return [child.value for child in parent.children if isinstance(child, gr.Button)]
    # "Lijst vernieuwen": the button of the last column of the row
    assert "carrierPressed('#hand-head > .column:last-child > button')" in script
    head = at(page, "hand-head")
    assert isinstance(head, gr.Row) and all(isinstance(child, gr.Column) for child in head.children) and buttons(head.children[-1]) == [NL["refresh"]]
    # the presses of the ticked changes: the buttons of the row in hand-actions that the buyer sees; the two that only tick are carriers
    assert "#hand-actions > .row > button:not(.ia-hidden-carrier)" in script
    [row] = [child for child in at(page, "hand-actions").children if isinstance(child, gr.Row)]
    assert buttons(row) == [NL["hand_tick_all"], NL["hand_tick_none"], NL["hand_entered"], NL["hand_dropped"]]
    assert ["ia-hidden-carrier" in button.elem_classes for button in row.children] == [True, True, False, False]
    # the two of a handled change: first back on the list, then its old value
    assert "document.querySelectorAll('#hand-done-row > button')[act === 'reopen' ? 0 : 1]" in script
    assert buttons(at(page, "hand-done-row")) == [NL["hand_reopen"], NL["hand_put_back"]]
    [reopen, put_back] = [child for child in at(page, "hand-done-row").children if isinstance(child, gr.Button)]
    assert [listeners(page, name)[0].targets for name in ("change_reopened", "change_put_back")] == [[(reopen._id, "click")], [(put_back._id, "click")]]
    # the choice of a handled change: the list sets the dropdown, whose change writes on the page which change it holds
    [dropdown] = [child for child in inside(at(page, "hand-done-row")) if isinstance(child, gr.Dropdown)]
    [told] = [f for f in page.fns.values() if (dropdown._id, "change") in f.targets]
    assert told.fn is None and "dataset.enterDone = chosen || ''" in told.js and "dataset.enterDone === value" in script
    assert listeners(page, "hand_done_picked")[0].outputs == [dropdown]


def test_everything_the_script_and_the_style_name_is_on_the_page(tmp_path, madeup_out):
    """Each id in the script and in the style rules of the view is in the page, and each class of the view that a rule names is in the
    HTML of the tab: a part that goes takes its rules with it."""
    page, prepared, d = tab_page(tmp_path, madeup_out)
    two_tasks(d.settings.cases_root)
    rows = in_both(lambda language: table_rows_with_all(page, d, language))
    html = "".join([*run(page, "hand_views_drawn"), enter.changes_table(rows, []), run(page, "confirmations_drawn", "nl"),
                    enter.done_table({language: [done_row(), done_row(step=True)] for language in STRINGS}), at(page, "hand-copy").value,
                    enter.titles(COUNTS, [("hand_intro", {}), ("hand_nothing", {})]),
                    # with the switch hand_helpers: the orders, their search, the folder and the way back
                    enter.titles({"open": 1, "done": 1, "tasks": 0}, [("hand_intro_helpers", {})], folder="bijvoegen"), enter.find(), ORDERS()])
    css, js = view_enter.CSS + order_blocks_look.CSS, view_enter.JS + order_blocks_look.JS
    ids = {getattr(block, "elem_id", None) for block in page.blocks.values()} | set(re.findall(r'\bid="([^"]+)"', html))
    selected = " ".join(head for listed in style_blocks(css).values() for head, _ in listed)
    named = set(re.findall(r"#([a-z][\w-]*)", selected)) | set(re.findall(r"#([a-z][\w-]*)", js)) | set(re.findall(r"getElementById\('([\w-]+)'\)", js))
    assert named and named <= ids, named - ids
    classes = {name for found in re.findall(r'class="([^"]+)"', html) for name in found.split()}
    # what the script itself makes: the copy of the link behind an answer, and the mark of an answer of which a part was done
    classes |= {"ia-enter-undo", "is-part"} & (set(re.findall(r"ia-enter-[\w-]+", js)) | set(re.findall(r"'(is-[\w-]+)'", js)))
    styled = set(re.findall(r"\.(ia-enter-[\w-]+|is-[\w-]+)", selected)) | set(re.findall(r"\.(ia-enter-[\w-]+)", js))
    assert styled <= classes, styled - classes
    assert {name for name in classes if name.startswith("ia-enter-")} <= styled, classes - styled


STEP = {**CHANGE, "kind": "change", "chips": [], "added": False, "week": "", "back": False, "note": "", "tryout": False, "old_day": "", "told": [],
        "list": ""}                                                        # a change among the steps of an order (order_blocks.build)
ATTACH = {"kind": "attach", "value": "attach:e2", "label": "x", "name": "250108 S08 conf.pdf", "path": "/bijvoegen/250108 S08 conf.pdf", "copied": False}


def orders(steps: list[dict], **more) -> list:
    """The orders of a language with one order in it, as order_blocks.build gives them."""
    made = {"id": "po:250108", "number": "250108", "title": "Inkooporder 250108", "supplier": "S08", "date": "2026-11-09", "hint": "h", "tryout": False,
            "search": "250108 s08", **more}
    return [order_blocks.Block(steps=steps, **made)]


def ORDERS(wrong=(("blk_folder_held", 1),)) -> str:
    """The table with a row per order, with every kind of step in it."""
    chips = [{"text": "ma 23-11-2026", "copy": "23-11-2026", "name": "Kopieer 23-11-2026"}, {"text": "vr 27-11-2026", "copy": "27-11-2026", "name": "Kopieer 27-11-2026"}]
    added = {**STEP, "added": True, "field": "Nieuwe regel", "description": "Transport"}
    steps = [{**STEP, "note": "n", "old_day": "24-11-2026", "told": ["per 23-12-2026"]}, {**STEP, "chips": chips}, added, {**added, "back": True}, ATTACH,
             {"kind": "status", "value": "status:e3", "label": "y"}, {"kind": "then"}]
    return enter.orders_table({language: orders(steps) for language in STRINGS}, [], list(wrong))


def table_rows_with_all(page, d, language: str) -> list[dict]:
    """The rows of the open changes with a note, a hint, a put-back and a try-out's mark among them, the hint in the row of a group too."""
    open_ = [change for change in changes(d.settings.cases_root / "prepared")[0] if change.state == "open"]
    rows = hand_list.table_rows(hand_list.blocks(open_, d.store, d.settings.cases_root, language), open_, d.store, d.settings.cases_root, language)
    return [rows[0] | {"note": "n", "hint": "h", "back": True, "tryout": True}, *rows[1:-1], rows[-1] | {"hint": "h"}]


def test_the_tab_on_a_share_link_has_no_views(tmp_path, madeup_out):
    """Without a settings file, or on a public share link, the tab holds its one sentence and none of the views."""
    for share, file in ((True, True), (False, False)):
        page = tab_page(tmp_path / f"{share}", madeup_out, share=share, file=file)[0]
        assert not NEW & {getattr(f.fn, "__name__", "") for f in page.fns.values()}
        assert not [block for block in page.blocks.values() if str(getattr(block, "elem_id", "")).startswith("hand-")]


# --- the style rules and the script ---

HALF, ZOOMED, NARROW = "(max-width: 1099.98px)", "(max-width: 799.98px)", "(max-width: 559.98px)"


def areas(selector: str, media: str = "") -> list[list[str]]:
    """The places of a grid of the style rules, line by line."""
    return [line.split() for line in re.findall('"([^"]+)"', rule(view_enter.CSS, selector, media)["grid-template-areas"])]


def columns(table: str, media: str = "") -> list[tuple[int, int | None]]:
    """The columns of a row of the open ("is-changes") or the handled changes, each as (its least width, its greatest, None without one)."""
    given = re.findall(r"minmax\((\d+)px, (?:(\d+)px|1fr)\)|(\d+)px", rule(view_enter.CSS, f".{table} tr", media)["grid-template-columns"])
    return [(int(fixed), int(fixed)) if fixed else (int(least), int(most) if most else None) for least, most, fixed in given]


def test_the_style_keeps_the_bans_of_the_page():
    check_bans(view_enter.CSS)
    assert view_enter.CSS in look.PAGE_CSS and "anywhere" not in view_enter.CSS


def test_one_view_at_a_time_and_the_table_scrolls_in_its_own_frame():
    """The work is one grid as high as the window, whose table takes the height it needs, or that is left, and then scrolls inside it, so that
    the title and the buttons stay in view. A view shows its own parts only; until the script has marked one, the first."""
    css = view_enter.CSS
    work = rule(css, "#hand-work")
    assert work["display"] == "grid" and work["align-content"] == "start" and work["grid-template-rows"].endswith(" max-content minmax(0, max-content) auto")
    assert areas("#hand-work")[-2:] == [["body"] * 3, ["new", "new", "again"]]
    # the frame holds the words that only a screen reader reads: they stand outside the flow, and those of the rows below its edge would
    # otherwise make the work itself longer than the window, with a second scroll bar beside that of the table
    assert rule(css, ".ia-enter-frame") == {"position": "relative", "height": "100%", "overflow": "auto", "scrollbar-width": "thin"}
    for table in ("#hand-table", "#hand-confirmations-table", "#hand-done-table", "#price-todo-table"):
        assert rule(css, table)["grid-area"] == "body"
    shown_ = {selector for head, body in style_blocks(css)[""] if body.get("display") == "contents" for selector in selectors(head)}
    assert {f'#hand-page[data-view="{view}"] .ia-enter-head[data-view="{view}"]' for view in enter.VIEWS} <= shown_
    assert '#hand-page:not([data-view]) .ia-enter-head[data-view="open"]' in shown_
    hidden = {selector for head, body in style_blocks(css)[""] if body.get("display") == "none" for selector in selectors(head)}
    for view, table in (("attach", "#hand-confirmations-table"), ("done", "#hand-done-table"), ("tasks", "#price-todo-table")):
        assert f'#hand-page:not([data-view="{view}"]) {table}' in hidden or f'#hand-page:not([data-view="{view}"]) #price-todo > *' in hidden
    assert '#hand-page[data-view]:not([data-view="open"]) #hand-table' in hidden
    assert '#hand-page[data-view="done"] #hand-copy' in hidden                                # nothing to copy there, so no empty line either


def test_the_tables_of_each_day_are_as_wide_as_those_of_the_other_tabs():
    """The table and everything above it end at the one width of the tables of each day (--ia-day-w of aid/review/layout.py): wider, a new
    value would stand far from its order. The list at the left and the bar are beside it, not in it."""
    assert "calc(100% - var(--ia-day-w) - 40px)" in rule(view_enter.CSS, "#hand-work")["padding"]
    assert "--ia-day-w: 1120px" in look.PAGE_CSS and "960px" not in view_enter.CSS
    assert rule(view_enter.CSS, ".ia-enter-table")["margin"] == "0"             # each begins at the same height, so its head stands still


def test_above_the_table_stands_one_line_and_the_answer_takes_its_place():
    """One line of 20 px under the title and no bar. What a press did stands in the place of that line, which goes meanwhile, so that the
    table does not move; once the buyer goes on the answer goes and the line is back. An error does not stand there: it is a notice above the
    table that stays. The note itself is never taken away, for a screen reader hears only what changes in a part that was there."""
    css, layout_css = view_enter.CSS, look.PAGE_CSS
    assert rule(css, ".ia-enter-head .ia-state")["grid-area"] == "line" and rule(layout_css, ".ia-state")["line-height"] == "20px"
    work = rule(css, "#hand-work")
    assert (work["--ia-enter-first"], work["grid-template-rows"][:28]) == ("32px", "var(--ia-enter-first) max-co") and areas("#hand-work")[:2] == [["title", "find", "acts"], ["line", "line", "said"]]
    under = int(rule(css, ".ia-enter-head .ia-state")["margin"].split()[2].removesuffix("px"))
    # in a window of 200 percent zoom there is less space under the line, and as much under the answer
    under_zoomed = int(rule(css, ".ia-enter-head .ia-state", ZOOMED)["margin-bottom"].removesuffix("px"))
    for note, view in (("#hand-note", "open"), ("#hand-done-note", "done")):
        assert (rule(css, f"{note} p")["line-height"], rule(css, f'{note}[data-said="new"]')["margin-bottom"]) == ("20px", f"{under}px")
        assert rule(css, f'{note}[data-said="new"]:not(.is-long)', ZOOMED) == {"margin-bottom": f"{under_zoomed}px"}
        # a long answer, as that of "Oude waarde op de lijst", which names the row the list now holds, or "Er is niets genoteerd: ...": its
        # two lines take the line and the space under it together
        assert rule(css, f"{note}.is-long") == {"min-height": f"{20 + under}px", "margin-bottom": "0"}
        assert 2 * int(rule(css, f"{note}.is-long p")["line-height"].removesuffix("px")) == 20 + under
        assert rule(css, note)["grid-area"] == "line"
        assert rule(css, f'#hand-work:has({note}[data-said="new"]) .ia-enter-head[data-view="{view}"] .ia-state') == {"display": "none"}
        assert rule(css, f'{note}[data-said="old"] > *') == {"display": "none"} and "display" not in rule(css, note)
        assert rule(css, f'{note}[data-said="problem"]')["grid-area"] == "answer"
        assert not [head for head, body in style_blocks(css)[""] if f'{note}[data-said="old"]' in selectors(head)]           # the note itself stays


def test_the_two_buttons_keep_their_width_when_a_row_is_ticked():
    """"In Exact invoeren" becomes "In Exact invoeren (12)" with the first tick: each button has the width of its words with "(99)" from the
    start, so that nothing beside it moves. Measured in the page: 148 and 122 px of words, 138 for "Taken afronden (99)", and 38 of edges."""
    css = view_enter.CSS
    widths = [rule(css, selector) for selector in ("#hand-actions > .row > button:nth-last-of-type(2)", "#hand-actions > .row > button", "#price-todo-done")]
    assert all(int(one["min-width"].removesuffix("px")) >= words + 38 for one, words in zip(widths, (148, 122, 138)))
    assert widths[1]["font-variant-numeric"] == widths[2]["font-variant-numeric"] == "tabular-nums"


def test_the_line_of_a_copy_takes_the_width_of_the_buttons_above_it():
    """"Gekopieerd: ..." and "Kopiëren is niet gelukt. ..." stand under the buttons, as wide as they are, and make them no wider. The path of a
    file, which is longer, ends in an ellipsis once it is copied, so that the list stays under the pointer; one that was not copied goes on on a
    next line, as the buyer selects it there. The paragraph holds this, not its block, on which the page library writes a least width of
    its own (min_width=0)."""
    line, block = rule(view_enter.CSS, "#hand-copy-said"), rule(view_enter.CSS, "#hand-copy")
    assert (line["width"], line["min-width"], line["overflow-wrap"]) == ("0", "100%", "break-word")
    assert rule(view_enter.CSS, "#hand-copy-said:not(.refused)") == {"overflow": "clip", "white-space": "nowrap", "text-overflow": "ellipsis"}
    assert block["grid-area"] == "said" and not {"width", "min-width"} & set(block)
    assert [line[-1] for line in areas("#hand-work")][:2] == ["acts", "said"]
    # beside the title where the view has no buttons; the line under the title stays while something is copied, for it says where it goes
    assert rule(view_enter.CSS, '#hand-page[data-view="attach"] #hand-copy')["grid-area"] == "title / said / line / said"


def test_with_a_third_button_the_buttons_take_a_line_of_their_own():
    """With a route into Exact "Aangevinkte regels in Exact zetten" stands before the two others, and there is no room for the three beside the
    title. In a window of 200 percent zoom they go on on a next line, so that the page keeps its width, and what was copied stands on a line
    of its own under them."""
    css, route = view_enter.CSS, "#hand-work:has(#hand-actions > .row > button:nth-of-type(5))"
    below = [["notices"] * 2, ["answer"] * 2, ["body"] * 2, ["new", "again"]]
    assert areas(route) == [["title", "find"], ["line"] * 2, ["acts", "said"], *below] == areas("#hand-work", ZOOMED)
    assert areas(route, ZOOMED) == [["title", "find"], ["line"] * 2, ["acts"] * 2, ["said"] * 2, *below]
    grid = rule(css, route, ZOOMED)
    assert grid["grid-template-columns"] == "minmax(0, 1fr) auto" and grid["grid-template-rows"] == "auto max-content repeat(3, auto) max-content minmax(180px, max-content) auto"
    assert rule(css, f"{route} #hand-actions > .row", ZOOMED)["flex-wrap"] == "wrap"
    assert rule(css, f"{route} #hand-copy-said", ZOOMED)["text-align"] == "left"


def test_the_line_of_new_changes_holds_its_button():
    """"Er zijn nieuwe wijzigingen" stands under the table over its whole width, so that no row moves when it comes, with "Lijst vernieuwen" in
    it at the right, which is a component of its own that is on the page always: without the line it is not on screen."""
    css = view_enter.CSS
    line, button = rule(css, "#hand-new"), rule(css, "#hand-head > .column > button")
    assert areas("#hand-work")[-1] == ["new", "new", "again"] and (line["grid-area"], line["grid-column-end"], button["grid-area"]) == ("new", "-1", "again")
    assert button["justify-self"] == "end" and button["z-index"] == "1" and line["padding"].split()[1] == "190px"      # room for the button
    assert rule(css, "#hand-work:not(:has(#hand-new)) #hand-head > .column > button") == {"display": "none"}


def test_the_open_and_the_handled_changes_have_the_same_columns():
    """The two tables are one grid of columns, so that nothing jumps between them: at each width the handled changes have the columns of the
    open ones, in which a code of 20 characters keeps to one line with its copy button (212 px, measured) and so does a week ("week 48
    (2026): 23-11-2026 t/m 27-11-2026", 302 px) at 1366 px, where the table is 970 px wide, of which its scroll bar takes 11."""
    for media in ("", ZOOMED, NARROW):
        assert columns("is-changes", media) == columns("is-done", media), media
    given = columns("is-changes")
    edges = [selector for head, body in style_blocks(view_enter.CSS)[""] if body == {"padding-right": "4px"} for selector in selectors(head)]
    assert edges == [f".{table} td:nth-child({place})" for place in (3, 4, 7) for table in ("is-changes", "is-done")]          # 10 px at the left, 4 at the right
    assert len(given) == 7 and given[2][1] - 14 >= 212 and given[1] == (128, 128)
    assert 970 - 11 - sum(most for _, most in given[:-1]) - 14 >= 302
    # a wide window has room for the name of a long supplier on one line, "Bosch Rexroth Nederland B.V." (171 px), and that week still
    wide = [rule(view_enter.CSS, f".{table}", "(min-width: 1500px)")["--ia-enter-order"] for table in ("is-changes", "is-done")]
    assert wide == ["200px"] * 2 and 1500 - 84 - 252 - 60 - 48 - 11 - sum(most for _, most in given[:-1]) - 72 - 14 >= 302        # also in a look of glass
    for media, table in ((ZOOMED, 587), (NARROW, 460)):                                        # the narrowest table of each
        assert sum(least for least, _ in columns("is-changes", media)) <= table, media
    # drawn as a grid, a table keeps the parts of a table: none of its rules takes a cell away from a screen reader but the empty one
    assert {body["display"] for head, body in style_blocks(view_enter.CSS)[""] if ".is-changes thead" in selectors(head) and "display" in body} == {"block"}
    assert rule(view_enter.CSS, ".is-changes tr")["display"] == "grid"


def test_the_row_of_an_order_stays_in_view_while_its_changes_scroll():
    """Under the head of the table, which stays in view as well: the row stands below it, on a ground of its own, for the rows pass under it. A
    tick or a button that the Tab key reaches scrolls clear of both."""
    css = view_enter.CSS
    head, group = rule(css, ".is-changes thead"), rule(css, ".is-changes .is-group")
    assert (head["position"], head["top"], group["position"]) == ("sticky", "0", "sticky") and int(head["z-index"]) > int(group["z-index"])
    high = int(group["top"].removesuffix("px"))
    top, bottom = (int(edge.removesuffix("px")) for edge in rule(layout.LAYOUT_CSS, ".ia-table th")["padding"].split()[:1] * 2)
    assert high == top + bottom + int(rule(layout.LAYOUT_CSS, ".ia-table th")["line-height"].removesuffix("px"))
    assert group["background"] == "var(--ia-soft)" and rule(layout.LAYOUT_CSS, ".ia-table th")["background"] == "var(--ia-surface)"
    # the row of an order above the authorization limit has its hint under its name: 59 px, measured
    assert int(rule(css, ".ia-enter-table tbody input")["scroll-margin-top"].removesuffix("px")) >= high + 59
    # where the order has a line of its own the head is two lines high
    assert rule(css, ".is-changes .is-group", NARROW)["top"] == f"{2 * high}px"
    assert int(rule(css, ".ia-enter-table tbody input", NARROW)["scroll-margin-top"].removesuffix("px")) >= 2 * high + 59


def test_a_copy_button_is_large_enough_to_hit():
    """The most used control of the tab: 28 by 28 px, and it makes its row no higher and its value no less whole."""
    button = rule(view_enter.CSS, ".ia-enter-copy")
    assert (button["width"], button["height"], button["margin"].split()[0]) == ("28px", "28px", "-4px")
    assert not [head for listed in style_blocks(view_enter.CSS).values() for head, body in listed if ".ia-enter-copy" in head and head != ".ia-enter-copy"
                and {"width", "height"} & set(body) and ".ia-icon" not in head]


def test_the_copy_buttons_of_a_column_stand_under_each_other():
    """The numbers of the orders and the new values have figures of one width, so that the buttons behind prices of one length stand in one
    line. A day keeps its own strokes among them, also as a new value with a copy button; an article code, which has letters and strokes,
    keeps its own figures, for it would grow by a tenth."""
    css = view_enter.CSS
    for cell in ("new", "order"):
        assert rule(css, f".ia-enter-table td.ia-enter-{cell}")["font-variant-numeric"] == "tabular-nums"
    assert rule(css, ".ia-enter-day")["font-variant-numeric"] == rule(css, ".is-tasks td.ia-enter-new")["font-variant-numeric"] == "normal"
    row = {**CHANGE, "new": "11-01-2027", "copies": {"value": "11-01-2027"}}
    [new] = tree(enter.changes_table({"nl": [row], "en": [row]}, [])).all("td", kind="ia-enter-new")
    assert [said(day) for day in new.all("span", kind="ia-enter-day")][0] == "11-01-2027" and copies_in(new)[0][0] == "11-01-2027"


def test_a_warning_of_two_lines_goes_on_under_its_words():
    """Not under its icon: the icon and the words are two boxes beside each other, in the hint of an order, the note of a row and the remark of
    a confirmation alike."""
    warned_ = rule(view_enter.CSS, ".ia-enter-warned")
    assert (warned_["display"], warned_["align-items"]) == ("flex", "flex-start") and rule(view_enter.CSS, ".ia-enter-warned > .ia-icon")["flex"] == "none"
    row = {**CHANGE, "hint": "de hint", "note": "de opmerking"}
    remark = {"order": "250114", "supplier": "S14", "file": "a.pdf", "day": "19-11-2026", "note": "wacht", "waits": True}
    for drawn, words in ((enter.changes_table({"nl": [row], "en": [row]}, []), ["de hint", "de opmerking"]), (enter.attach_table({"nl": [remark], "en": [remark]}), ["wacht"])):
        assert [said(one) for one in tree(drawn).all("span", kind="ia-enter-warned")] == words


def test_the_table_of_the_handled_changes_takes_no_press_while_it_is_busy():
    """From a press until the table is drawn again: the style takes the pointer from it, and the script a press of the keyboard."""
    assert rule(view_enter.CSS, "#hand-done-table[data-busy]")["pointer-events"] == "none"
    assert "if (!table || table.dataset.busy) return;" in view_enter.JS and "delete table.dataset.busy" in view_enter.JS


def test_half_a_screen_has_the_views_in_a_row_and_keeps_every_value():
    """Under 1100 px, with Exact on the other half of the screen: the list becomes a row of buttons above the table, which keeps its copy
    buttons and its values: no rule there or in a narrower window hides or cuts one. The narrowest gives the order a line of its own, and
    so takes away the cell of the order where it is empty."""
    css = view_enter.CSS
    assert rule(css, ".ia-enter-views", HALF)["display"] == "flex" and rule(css, "#hand-page", HALF)["grid-template-rows"] == "auto minmax(0, 1fr)"
    gone = [(media, head) for media in (HALF, "(max-width: 1019.98px)", ZOOMED, NARROW) for head, body in style_blocks(css)[media]
            if body.get("display") == "none" or "text-overflow" in body or "clip" in body.get("overflow", "")]
    assert gone == [(NARROW, ".is-changes .ia-enter-row:not(.is-alone) > .ia-enter-order")]


def test_a_long_code_or_name_of_a_file_widens_no_table():
    """A short value stays on one line with its copy button. A longer one, as the name of a file can be, goes on on a next line where its
    column ends, so that the rest of its row stays in view; its button copies it whole."""
    name = "Orderbevestiging_250114_tweede_versie_van_19_november.pdf"
    row = {"order": "250114", "supplier": "S14", "file": name, "day": "19-11-2026", "note": "", "waits": False}
    [drawn] = tree(enter.attach_table({"nl": [row], "en": [row]})).one("tbody").all("tr")
    assert [one["class"] for one in drawn.all("span", kind="ia-enter-whole")] == ["ia-enter-whole", "ia-enter-whole is-long"]
    assert [text for text, _ in copies_in(drawn)] == ["250114", name]
    css = view_enter.CSS
    assert rule(css, ".is-attach")["table-layout"] == "fixed" and rule(css, ".is-attach td")["overflow-wrap"] == "break-word"
    assert rule(css, ".ia-enter-whole")["white-space"] == "nowrap"
    broken = rule(css, ".ia-enter-whole.is-long")
    assert (broken["display"], broken["white-space"], broken["overflow-wrap"]) == ("inline-block", "normal", "break-word")
    assert broken["max-width"] == "100%"                                        # of its cell, whose width the grid or the table gives
    # a handled change names its article without a copy button, whole as well unless it is long
    for code, kind in (("KM-0801", "ia-enter-whole"), ("KM-0801-ALTERNATIEF", "ia-enter-whole is-long")):
        [row] = tree(enter.done_table({"nl": [done_row(item=code)], "en": [done_row(item=code)]})).one("tbody").all("tr")
        [_, named] = row.all("span", kind="ia-enter-whole")                     # its order, then its article
        assert (named["class"], said(named)) == (kind, code)


def test_a_week_as_the_old_value_leaves_the_new_value_in_view():
    """A change of a delivery week that is put back has the week as its old value, "week 48 (2026): 23-11-2026 t/m 27-11-2026": it goes on
    on a next line between its days where there is no room, and its column then shares the room that is left with that of the new value."""
    css, week = view_enter.CSS, ":has(td.ia-enter-old .ia-enter-day ~ .ia-enter-day)"
    assert "white-space" not in rule(css, ".ia-enter-table td.ia-enter-old") and rule(css, ".ia-enter-day")["white-space"] == "nowrap"
    wide = "(min-width: 800px)"                                                 # in a narrower window the columns are what they are
    assert columns(f"is-changes{week}", wide) == columns(f"is-done{week}", wide) == [*columns("is-changes")[:4], (104, None), *columns("is-changes")[5:]]
    row = done_row(old="week 48 (2026): 23-11-2026 t/m 27-11-2026")
    [old] = [cell for cell in tree(enter.done_table({"nl": [row], "en": [row]})).one("tbody").all("td", kind="ia-enter-old")]
    assert [said(day) for day in old.all("span", kind="ia-enter-day")] == ["23-11-2026", "27-11-2026"]


def test_what_happened_to_a_handled_change_stands_under_its_values():
    """What happened, with its day, stands under the field and the old value, and the buttons under the new one, each on one line, so that the
    columns stay those of the open changes. Where the column of the new value has no room for the two buttons beside each other (97 and
    148 px, measured, the 10 px between them and the edge of the cell) they stand with what happened on a line under the whole change."""
    css, first = view_enter.CSS, ".is-done tbody td:nth-child(-n+3)"
    assert rule(css, first) == {"grid-row": "1 / span 2"} and rule(css, ".is-done tbody tr")["grid-template-rows"] == "auto 1fr"
    assert rule(css, ".is-done td.ia-enter-how")["grid-area"] == "2 / 4 / auto / 7"
    presses = rule(css, ".is-done td.ia-enter-presses")
    assert presses["grid-area"] == "2 / 7" and presses["flex-wrap"] == "wrap" and rule(layout.LAYOUT_CSS, ".ia-go")["white-space"] == "nowrap"
    # the table at the two edges, and at 1366 px in a look of glass, whose panels float 12 px apart, each with the scroll bar of a long list
    room = [beside - 11 - sum(most for _, most in columns("is-done")[:-1]) for beside in (1280 - 364, 1020 - 104, 1366 - 444)]
    assert min(room) >= 10 + 97 + 10 + 148 and presses["gap"] == "0 var(--ia-enter-apart, 10px)"
    for media in ("(min-width: 1100px) and (max-width: 1279.98px)", "(max-width: 1019.98px)"):
        assert rule(css, first, media) == {"grid-row": "auto"}
        ends = rule(css, ".is-done td.ia-enter-how", media)["grid-column"].split(" / ")[1]
        assert rule(css, ".is-done td.ia-enter-presses", media)["grid-column"] == f"{ends} / -1", media


def test_the_narrowest_window_gives_the_order_a_line_of_its_own():
    """Under 560 px, where the bar lies on top of the page, the cells before the new value would leave it no room at all: the order then stands
    on a line of its own, and the article begins where it began. So it is in both tables, and what happened to a handled change and its
    buttons follow on lines of their own."""
    css = view_enter.CSS
    for table in ("is-changes", "is-done"):
        assert rule(css, f".{table} tr > :nth-child(2)", NARROW) == {"grid-column": "2 / -1"}
        assert rule(css, f".{table} tr > :nth-child(3)", NARROW) == {"grid-column": "2"}
        assert len(columns(table, NARROW)) == 6 and columns(table, NARROW)[-1][0] >= 95                                  # a day, whole
    assert [rule(css, f".is-done td.ia-enter-{part}", NARROW)["grid-area"] for part in ("how", "presses")] == ["3 / 2 / auto / -1", "4 / 2 / auto / -1"]
    assert css.index(NARROW) > css.index(ZOOMED) > css.index(HALF)                               # of the same weight, so the later one holds


NOTES = r"""
const vm = require('node:vm');
const { script, steps } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
class Classes extends Set { contains(name) { return this.has(name); } toggle(name, on) { if (on) this.add(name); else this.delete(name); } }
const note = (id) => ({ id, dataset: {}, classList: new Classes(), prose: { textContent: '' }, querySelector() { return this.prose; } });
const notes = { '#hand-note': note('hand-note'), '#hand-done-note': note('hand-done-note') }, reads = { '#hand-table': '1', '#hand-done-table': '1' };
const document = { querySelector: (selector) => notes[selector] || null, getElementById: () => null };
const enterRead = (table) => reads[table];
let copied = 'copied before';
const enterLine = (key, ok) => { copied = key + ok; };
const run = vm.runInContext('(() => {' + script + '; return { enterNotes, enterNoted, enterWentOn }; })()', vm.createContext({ document, enterRead, enterLine }));
const drawn = () => run.enterNotes.forEach(run.enterNoted);
process.stdout.write(JSON.stringify(steps.map(([what, which, value]) => {
  if (what === 'says') { notes[which].prose.textContent = value; drawn(); }
  if (what === 'read') { reads[which] = value; drawn(); }
  if (what === 'on') run.enterWentOn(which === 'press');
  if (what === 'copied?') return [[copied], []];
  return Object.values(notes).map((one) => [one.dataset.said || '', ...one.classList]);
})));
"""


def noted(*steps) -> list[str]:
    """What the page shows of the note of the list after each step: '' for nothing, "new", "old" or "problem", "is-long" for one of
    more than a line, and the tone of its icon. The steps: the answer of the server comes (says), a table is drawn anew (read), and the buyer ticks, copies or presses (on)."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node")
    script = view_enter.JS[view_enter.JS.index("  const enterAnswers ="):view_enter.JS.index("  const enterSync =")]
    done = subprocess.run([node, "-e", NOTES], input=json.dumps({"script": script, "steps": steps}), capture_output=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr
    return [" ".join([said_, *(name.removeprefix("tone-") for name in classes if name != "ia-answer")]) for (said_, *classes), _ in json.loads(done.stdout)]


def test_an_answer_stays_until_the_buyer_goes_on():
    """The answer of a press comes in the place of the line under the title and stays until the next tick or press, also a press on a copy
    button. The next answer shows, also when it says the same as the one before: the page library then writes nothing, but the table is drawn
    anew. A table that is drawn anew without a press, as the list read again, brings no old answer back."""
    one = NL["hand_entered_one"]
    assert noted(["says", "#hand-note", one], ["on", "tick"], ["on", "press"], ["read", "#hand-table", "2"]) == ["new done", "old done", "old done", "new done"]
    assert noted(["says", "#hand-note", one], ["on", "tick"], ["read", "#hand-table", "2"], ["says", "#hand-note", NL["hand_dropped_one"]]) == [
        "new done", "old done", "old done", "new done"]
    assert noted(["says", "#hand-note", one], ["says", "#hand-note", ""]) == ["new done", ""]
    # an answer takes away what was copied before it, as the link of the folder comes in that place; a notice leaves the line and its link alone
    assert noted(["copied?"], ["says", "#hand-note", one], ["copied?"]) == ["copied before", "new done", "true"]
    assert noted(["says", "#hand-note", NL["hand_list_changed"]], ["copied?"]) == ["problem problem", "copied before"]
    assert view_enter.JS.count("if (enterFiled) enterLine('', true);") == 1                        # and so does the line of a price list's file


@pytest.mark.parametrize("language", list(STRINGS))
def test_an_answer_shows_what_it_is(language):
    """What was done has a check, anything else to know has an i, and an error is a notice that stays while the buyer goes on, and so does a
    write into Exact that did not end well: he must be able to read it again. The script knows them by their own words, so that a text that
    is written anew keeps its tone."""
    strings = STRINGS[language]
    done = [strings[key].format(n=3) for key in ("hand_entered_one", "hand_entered_many", "hand_dropped_one", "hand_dropped_many", "hand_reopened",
                                                 "hand_exact_written_one", "hand_exact_written_many", "blk_steps_done_one", "blk_steps_done_many", "blk_undone_one",
                                                 "blk_undone_many")]
    known = [strings[key].format(n=3, row="regel 1") for key in ("hand_tick_first", "hand_nothing_noted", "hand_reopen_seen", "hand_reopen_not", "hand_put_back_listed",
                                                                 "hand_put_back_cannot", "hand_done_choose_first", "hand_exact_handed_over_one", "hand_exact_passed_many")]
    wrong = [strings["settings_failed"].format(code="PermissionError"), strings["hand_list_changed"],
             *(text for key, text in strings.items() if key.startswith("hand_exact_stop:")),
             *(strings[f"hand_exact_{what}_{many}"].format(n=3) for what in ("not_made", "unmarked", "unsure") for many in ("one", "many"))]
    # an answer of more parts: one that went wrong counts, whatever else went well
    wrong.append(f"{strings['hand_exact_written_one']} {strings['hand_exact_unsure_one']}")
    for texts, first, then in ((done, "new done", "old done"), (known, "new info", "old info"), (wrong, "problem problem", "problem problem")):
        for text in texts:
            long = "new is-long info" if first == "new info" and len(text) > 80 else first
            assert noted(["says", "#hand-note", text], ["on", "tick"]) == [long, then], text
    # the prices of a price list left out as a whole: done as well, in an answer of two lines
    assert noted(["says", "#hand-note", strings["pricelist_dropped_note"].format(n=3)]) == ["new is-long done"]
    # a row that was not noted is a notice that stays while the buyer goes on, for its old value stands in Exact now: also behind what was
    # noted, which then has its own check, and for the steps that "Niet invoeren" leaves
    missed = f'{strings["hand_missed_line"].format(number="250108", line="1")}: {strings["hand_missed_entered"]}. {strings["hand_missed_elsewhere"]}'
    for text, part in ((missed, ""), (strings["blk_steps_not_dropped"], ""), (f"{done[1]}\n{missed}", "is-part ")):
        assert noted(["says", "#hand-note", text], ["on", "tick"], ["on", "press"]) == [f"attention {part}attention"] * 3, text
    assert noted(["says", "#hand-note", f"{missed} {wrong[0]}"]) == ["problem problem"]                # an error counts most
    assert max(map(len, done)) <= 80 < len(strings["hand_nothing_noted"])        # what is done each day stands in the size of the line


def test_the_script_of_the_view_keeps_the_rules_of_the_page():
    """It is part of the page's one script; every name at its top starts with the name of the view, no text of a document is read as markup
    or as a pattern, and it holds no address. The names it uses of the shared script are there."""
    script = view_enter.JS
    assert script in look.PAGE_JS and all(name.startswith("enter") for name in re.findall(r"^  (?:const|let|function) (\w+)", script, flags=re.M))
    for banned in ("innerHTML", "http", ".replace('{text}'", "insertAdjacentHTML", "outerHTML"):
        assert banned not in script, banned
    for shared in ("carrierPressed", "shownNow"):
        assert shared in script and look.PAGE_JS.index(f"const {shared} =") < look.PAGE_JS.index(script), shared
    # copying: through the browser's clipboard, else through a field; what was copied stands in the line that stays in view
    for part in ("navigator.clipboard.writeText(text)", "document.execCommand('copy')", "getElementById('hand-copy-said')", ".split('{text}').join(text)",
                 "enterLine(ok ? 'copied' : 'failed', ok, text)", "press.classList.toggle('copied', ok)"):
        assert part in script, part
    # what the page library leaves behind when it changes the page in place: the dash of an order on the tick box that becomes a row's, and
    # the count of the last change in the bar, whose own script does not see that it went
    assert "if (tick.indeterminate) tick.indeterminate = false;" in script
    assert "delete tab.dataset.iaCount;" in script and "characterDataOldValue: true" in script and "dataset.iaCount" in look.PAGE_JS[:look.PAGE_JS.index(script)]
    assert (REPO_ROOT / "aid" / "tests" / "check_copy_buttons.js").is_file()              # the check in a real browser, run by hand
