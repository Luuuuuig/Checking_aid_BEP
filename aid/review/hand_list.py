"""The list "In Exact invoeren" as the review page shows it, without the page library: the open changes of aid/execution/by_hand.py in
blocks, each change one row in the page's language (aid/review/page.py builds the tab from it, its strings are in aid/review/i18n.py).

blocks gives one block per PO in the order of the PO numbers (numbers as numbers), its changes by line (numbers as numbers) and then
price, date and quantity, and then one block "Artikelprijzen" with the article prices by article code, whichever order or price list
asked them. A block is (its id, its heading, its rows). The id is "po:<PO number>", or "articles" (ARTICLES). The heading of a PO's
block is "Inkooporder <number> (<supplier>)": the supplier as the PO as it stands names it (PoStore.as_it_stands of aid/po_store.py:
its latest PDF version, or a look from an export filed after it, as for the PO of a cart), else as the result of the newest case of
the block that knows one, and without the brackets when neither does. When the PO as it stands is above the authorization, the
heading has a second line, the hint that the order must be approved again after the change; the PO's total and the limit are shown
nowhere. A row is (its text, its value): the text of row_text, and the value the entry ids of the change
joined by "+" (ids_of splits it again).

row_text shows the line, the item code of that line in the version the change's case was compared with (step 01 of the case: of the
newest case that holds the change's version, "onbekend" when none does), the kind of the value, and the old and the new value in the
page's language: a price or a quantity with the decimal comma in Dutch and the point in English, a day as dd-mm-yyyy, a week as
"week 47 (2026): 16-11-2026 t/m 20-11-2026" (its first and its last day as the comparison counts them, Monday to Friday, with "to" in
English; _day_or_week), a range as its two days joined by "/", and "onbekend" for a value the aid does not know, such as the old
purchase price of an article that it never read. An article price shows its article code. The undo of an entered article price whose price
before it the aid never read (its new value unknown) reads "artikel KM-0801: inkoopprijs 12,70 terugzetten naar de prijs van
daarvoor": the buyer puts back the price that Exact held before. The put-back of a write that a program made in Exact into a field
that was empty before it reads "... → leeg": the buyer empties the field (_emptied). No rule code is shown. A change of try-out
documents (Change.tryout: the list gives the rows of cases made from a try-out a place of their own, aid/execution/by_hand.py, so a
change is all from try-outs or not at all) carries "(proefdocument)" behind its row, in the test mode and out of it, so that a
made-up change is never shown as one to enter in the real Exact.

What the controls of the tab show is made here as well: tick_rows, the group of tick boxes (a row of a PO's block after the first line
of its heading, so that each tick box names its order), block_choices, the dropdown of the blocks, price_lists, the price lists
whose article prices are still to enter, for the one press that marks the article prices of one list as entered (each named by its
supplier and the time it was put on the list, "S01 (20-11-2026 09:30)", the newest first), and intro, the text above them: the
intro, then the lines that apply, in the test mode (the setting test_mode) "Proefstand: voer deze wijzigingen alleen in het test-Exact
in.", "Er is niets in te voeren." when nothing is open (or that confirmations wait), and how many lines of the list could not be read (intro_lines gives the same
lines by the key of their text, for the head of the view, which stands in both languages).

The page shows the list, the confirmations and the handled changes as tables (aid/review/enter.py), whose rows are made here:
table_rows gives a row per open change, with the group it stands in: its order, with the hint of an order above the authorization, or
the price list that asks an article price; confirmation_table_rows and done_table_rows give those of the two other tables.

A standard charge (aid/charges.py) is a row of its order's block after the changes of its lines: "Regel toevoegen: Transportkosten, 45,00 (artikel INK,
aantal 1)", the buyer adding a line with the free-text article INK in Exact. copy_parts offers the order number, INK, the description and the amount to
copy (COPY_PARTS holds "description" between the article and the value). Put back, it is "Regel verwijderen: ..." (the amount as the old value, none as
the new): the buyer removes the line again. The button into Exact never sends it (exact_route.sendable refuses its kind).

A row that puts a change back in Exact (linked by the mark puts_back, aid/execution/by_hand.py) shows "Terugzetten: " before its row,
"Inkooporder 250108 (S08), Terugzetten: regel 1 (KM-0801): prijs 12,70 → 12,50" among the tick boxes. An open row of a PO line whose
line shows, in the print of its order that the aid was given last (the latest PDF version or the latest look from an export),
given after the change was asked, neither its old nor its new value has the note of what Exact shows now after it: "... prijs
12,50 → 12,70. Exact toont nu 12,80." (note_value of by_hand); for a delivery date that is, or is shown beside, a week, a sentence follows
that says whether the day Exact shows falls in the week ("... Exact toont nu 18-01-2027. 18-01-2027 valt niet in week 4 (2027): 7
dagen ervoor.", delivery_check). A row whose tick a print ended (Change.ended of by_hand: the buyer
had ticked it, and a print given after the tick contradicts it) says that in the place of that note, with the value the print
showed, whatever it is: "... U vinkte dit af, maar de inkooporder die daarna binnenkwam toont 12,50. Voer de wijziging in Exact
in, of vink opnieuw af als zij er al in staat."; or, when the line could not be found in that print, that it could not. When the
tick the print ended was the aid's own, made through a route (Change.ended_by "exact"), the note says so: "De assistent zette dit
in Exact, maar de inkooporder die daarna binnenkwam toont 12,50. ...".

copy_parts gives what the buyer copies from a row into Exact, and copy_buttons the buttons for it (the tables of
aid/review/enter.py draw them, the script of aid/review/view_enter.py copies): one for the order number, one for the item or article
code and one for the new value, each named by the text it copies, "Kopieer 250108", "Kopieer KM-0801", "Kopieer 12,70". The new
value is offered only when it can be pasted as it stands (a price, a quantity, one day): a week or a range of days is the buyer's
to choose a day from (one_value).

On a page built with a route into Exact (aid/execution/exact_route.py, which gives none in this version) the tab has a button that
puts the ticked changes into Exact, and the list says so: intro begins with "De assistent zet alleen iets in Exact als u daarom
vraagt. ..." in the place of the intro (hand_intro_route); a row that the button keeps off ends with a note after any other
(blocks, given exact_route.doubts): a write in doubt, "Niet zeker of dit in Exact staat: kijk in Exact en vink de regel af als het er
staat." or, for a change a route fed by a file took over, "Aan Exact doorgegeven en nog niet verwerkt: ..."; a write in Exact whose
row was not ticked off, "De assistent heeft dit in Exact gezet, maar kon de regel niet afvinken: vink hem zelf af.", without the note
of a print that ended an earlier tick of the row, which came before that write, and with the note of what Exact shows now only when
the store was given the print that shows it after that write; a put-back, which the button never writes, "Dit
terugzetten voert de assistent niet zelf in Exact in: voer het zelf in en vink de regel af.", or, while the change it puts back is
still marked entered by the aid and the route read in Exact before its write another value than the put-back's, an empty field or
nothing (exact_route.route_read), a note of its own for each that says what it read there; the button writes a change only when
one_value holds for it, the rule of the copy buttons, and its value is in the normal form of the aid's own writers
(exact_route.sendable); and among the handled changes a change the aid put into Exact reads "(door de assistent in Exact gezet op
18-11-2026)" (the mark "entered" by "exact"), and the note of "Oude waarde op de lijst zetten" on it names, under the same condition, what
the route read in Exact before the aid's write when that is not the value the put-back names (_other_before). Without a route none
of this shows.

Beside the list the tab has two sections. done_rows gives the section "Afgehandeld in de laatste 14 dagen": the changes entered, seen or
dropped in that time, the newest first, each as label_of names it, followed by how the aid knows it, "(door u afgevinkt op 18-11-2026)",
"(gezien in versie 2 van de inkooporder)", "(gezien in een export uit Exact)" or "(niet ingevoerd, op 18-11-2026)"; done_text makes the
section's text of them. take_back is its button "Oude waarde op de lijst zetten": on a change entered or seen it prepares the old value as the
value to enter, through the undo of the review page's close (aid/review/close.py, undo) for a change of a case, so that the case's
write log, step 09 and audit record hold it, and through undo_entry on the price list's own write-log folder for a change of a price
list (<cases_root>/pricelists/<day>, where the import's command keeps it); it links the new row to the entry it puts back and says
what happened, never "Ongedaan gemaakt": the change stays among the handled ones as it was, next to its put-back. The put-back
names the old value of the row, the purchase order's as the aid read it; when the aid's own records give another value for what
Exact held before the change (the last change of the place entered or seen before it, else what the order as it stands shows),
the note of a put-back made now ends with one more sentence that says so and asks the buyer to look in Exact which value goes
back (_other_before, "Let op: ..."). An article price
whose old price the aid never read, a change that was not entered and a put-back itself are not put back, and the note says so,
before anything else is looked at. A put-back never replaces a newer change: while a later change of the same line or article that
another document asked is open, entered or seen (_newer), nothing is prepared, and the note names that change and says what the
buyer can do: when it asks this change's old value itself, nothing needs putting back (enter it while it is on the list; once it is
entered or seen, the change was put back already); else drop it while it is on the list, or put it back and tick its put-back off
once it is entered, or, when the aid can never put it back, put the old value back in Exact himself. An entered or seen newer
change counts only while the marks say that Exact holds its value and its own put-back is not entered or seen: once its put-back
is entered or seen, or another row entered after it set another value, it no longer counts. The put-back is worked out first
(by_hand.put_back_state, nothing written): it is made when it would stand open on the list, "Deze wijziging is al teruggedraaid."
is said when the marks say that Exact holds the old value already, whatever newer change there is, and the note to pass on to the
researcher is left for a state the rules cannot give. A put-back that exists already is not made again: open, the note says that it
is on the list; dropped, it is put on the list again; entered or seen, the change was put back already; replaced by a newer change,
or dropped with a newer row after it, it does not return to the list while a row after it is open or a newer change of the change
still counts (as _newer counts it), and is made again, a second undo of the same entry, once nothing stands in its way.
confirmations gives the section "Bevestigingen om bij te voegen", the view between the list and the handled changes: the
rows that attach a confirmation, without a tick, while the newest row of their case that attaches it or sets the status is at most
7 days old, each with the day of that row, the order, the file and whether the status is to be set to Bevestigd as well (the case's
last row that sets the status sets Bevestigd); confirmation_lines and confirmations_text show them, under the section's heading and a
line that counts them and says what to do. The list is made in one pass (confirmation_rows, which gives the entry ids, the path and the
sha256 as well, for the steps of aid/review/order_blocks.py), and rows of one order with the same file content, as the case's case.json
holds its sha256, are one row, the newest, so that a case checked again counts its confirmation once.
last_prices gives an article price whose old value the aid never read the price that the buyer entered last for that article, with its
day ("artikel KM-0801: inkoopprijs 12,63 (door u ingevoerd op 20-12-2026) → 12,70"); a tick of the buyer's on a line of an order that no
print has shown yet says "nog niet gecontroleerd" in the handled list (_unchecked), with a line above the list that counts them.
"""
import json
import re
from collections.abc import Mapping
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path, PureWindowsPath

from aid.case import load_case, names_a_folder
from aid.comparison import date_matches, date_span
from aid.charges import ARTICLE as CHARGE_ARTICLE
from aid.execution.by_hand import (ADD_KIND, ARTICLE_KIND, EXPORT, FOLDER, KINDS, LINE_KINDS, Change, changes, item_code, link_put_back,
                                   newest_version, note_given, note_value, place_of, prepared_rows, put_back_of, put_back_state, reopen,
                                   same_value, shown_now)
from aid.execution import exact_route
from aid.execution.exact_route import BY_HAND, OTHER_BEFORE, UNTICKED, WRITTEN, Held
from aid.execution.writer import LOG_FILE, UNDO_RULE_ID, WriteLog, WriteLogEntry, read_before, undo_entry
from aid.pipeline import CaseResult, Deps
from aid.po_store import PoStore, PoVersion
from aid.pricelist import list_of
from aid.review.close import undo
from aid.review.i18n import STRINGS
from aid.routing import CONFIRMED

TAB = "invoeren"                                 # the id of the tab on the page, and the value of tab= in an address that selects it
ARTICLES = "articles"                            # the id of the block of the article prices
PO_BLOCK = "po:"                                 # the start of the id of a PO's block
COPY_PARTS = ("order", "article", "description", "value")       # what a row gives the buyer to copy into Exact, in the order of the work there
DONE_DAYS, CONFIRMATION_DAYS = 14, 7             # how far back the two sections under the list look
PRICELISTS = "pricelists"                        # under cases_root: the write-log folders of the price-list import (aid/pricelist.py)
_HELD = ("entered", "seen")                      # the states in which the marks say that Exact holds a change's value
_ATTACH, _DETACH, _STATUS = "attach_document", "detach_document", "set_status"
_DECIMAL = {"nl": ",", "en": "."}
_NUMBERS = ("po_line_price", "po_line_quantity", "article_price", ADD_KIND)     # the kinds whose values are numbers
_DAY = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
_WEEK = re.compile(r"(\d{4})-W(\d{2})")
_MARKDOWN = re.compile(r"([\\`*_\[\]<>~])")      # the marks that change how Markdown shows a name in the middle of a line


def blocks(open_: list[Change], store: PoStore, cases_root: Path, language: str, doubted: Mapping[str, Held | str] | None = None,
           earlier: Mapping[str, tuple[str, str]] | None = None, was: Mapping[str, str] | None = None) -> list[tuple[str, str, list[tuple[str, str]]]]:
    """The open changes in blocks, as the tab shows them (see the module docstring): (block id, heading, [(row text, value)]). On a
    page with a route into Exact, doubted holds the changes that the button keeps off (exact_route.doubts: the first entry id of a
    change, and why, as an exact_route.Held or as the kind alone), whose rows carry a note of it: a write in doubt, a write in Exact
    whose row was not ticked off, a put-back for the buyer to enter. `earlier` (last_prices) gives an article price whose old value is
    unknown the price the buyer entered last for that article. `was` (hand_missed.changed_today) names, after a row, the value it
    replaced on the list today."""
    strings = STRINGS[language]
    orders: dict[str, list[Change]] = {}
    articles = []
    for change in open_:
        if block_of(change) == ARTICLES:
            articles.append(change)
        else:
            orders.setdefault(change.po_number, []).append(change)
    shown = []
    for po_number in sorted(orders, key=_natural):
        changes = sorted(orders[po_number], key=lambda change: (_natural("" if change.kind == ADD_KIND else change.line_id or ""), _kind_order(change.kind)))
        shown.append((f"{PO_BLOCK}{po_number}", _heading(po_number, changes, store, cases_root, strings),
                      _rows(changes, store, cases_root, language, doubted, earlier, was)))
    if articles:
        articles.sort(key=lambda change: change.article_code or "")
        shown.append((ARTICLES, strings["hand_block_articles"], _rows(articles, store, cases_root, language, doubted, earlier, was)))
    return shown


def _kind_order(kind: str) -> int:
    """The place of a kind among the changes of one line: price, date, quantity, and a new line (which has no line) after them."""
    return LINE_KINDS.index(kind) if kind in LINE_KINDS else len(LINE_KINDS)


def row_text(change: Change, cases_root: Path, language: str, earlier: Mapping[str, tuple[str, str]] | None = None) -> str:
    """One change as its row shows it (see the module docstring), with "Terugzetten: " before the row of a put-back and
    "(proefdocument)" behind the row of a change of try-out documents. A put-back without a value to put back shows "leeg" for it
    when the field was empty before the write it puts back (_emptied), and "onbekend" when the aid knows no old value. A new
    article price without a recorded previous value uses its own label, or, when `earlier` (last_prices) holds a price that the buyer
    entered for the article, shows that price with its day as the old value."""
    strings = STRINGS[language]
    old, new = (_value(value, change.kind, language) for value in (change.old_value, change.new_value))
    emptied = _emptied(change, cases_root)
    new = strings["hand_empty"] if emptied else new
    mark = f" {strings['hand_tryout']}" if change.tryout else ""
    if change.kind == ARTICLE_KIND:
        back = change.rule_id == UNDO_RULE_ID and change.new_value is None and not emptied
        key = "hand_row:article_price"
        if back:
            key = "hand_row:article_price_back"
        elif change.old_value is None and change.new_value is not None:
            key = "hand_row:article_price_unrecorded"
            entered = None if change.tryout else (earlier or {}).get(change.article_code or "")
            if entered is not None:
                key, old = "hand_row:article_price_entered", _value(entered[0], ARTICLE_KIND, language)
                return strings[key].format(item=change.article_code, old=old, new=new, day=_day_or_week(entered[1], language)) + mark
        text = strings[key].format(item=change.article_code, old=old, new=new)
        if (day := start_day(change, cases_root)) is not None and not back:
            text += strings["hand_per"].format(day=day)
        if not back and not emptied and _three_decimals(change.new_value):
            text += strings["hand_rounds"]
    elif change.kind == ADD_KIND:                # a new line: its description and amount, in the free-text article the buyer gives it in Exact
        key = "hand_row:po_line_add_back" if change.new_value is None else "hand_row:po_line_add"
        text = strings[key].format(description=change.description or strings["hand_unknown"], article=CHARGE_ARTICLE, old=old, new=new)
    else:
        item = item_code(change, cases_root) or strings["hand_unknown"]
        text = strings[f"hand_row:{change.kind}"].format(line=change.line_id, item=item, old=old, new=new)
    return (strings["hand_put_back_row"].format(row=text) if change.puts_back else text) + mark


def _three_decimals(value: str | None) -> bool:
    """Whether a price has three decimals or more that are not zero."""
    return value is not None and re.fullmatch(r"-?[0-9]+\.[0-9]{2}[0-9]*[1-9]0*", value) is not None


def _emptied(change: Change, cases_root: Path | None) -> bool:
    """Whether the change is a put-back, without a value to put back, of a write that a program made in a system into a field
    that was empty before it (read_before of aid/execution/writer.py, on the entry it puts back in the write log of its case):
    the buyer then empties the field, where a put-back whose old value the aid does not know asks him for that value. A write
    log that is not there, or cannot be read, says nothing."""
    if change.new_value is not None or change.puts_back is None or cases_root is None:
        return False
    try:
        folder = _log_folder(Path(cases_root), change.case_ids[-1], change.puts_back)
        entry = next((entry for entry in WriteLog(folder).entries() if entry.entry_id == change.puts_back), None) if folder is not None else None
    except (OSError, ValueError):
        return False
    return entry is not None and entry.status == "done" and read_before(entry) == "empty"


def block_of(change: Change) -> str:
    """The id of the block a change belongs to: "articles" for an article price, else "po:<PO number>"."""
    return ARTICLES if change.kind == ARTICLE_KIND else f"{PO_BLOCK}{change.po_number}"


def ids_of(value: str) -> list[str]:
    """The entry ids of a row's value: its parts between the "+" signs."""
    return [entry_id for entry_id in (value or "").split("+") if entry_id]


def tick_rows(listed: list[tuple[str, str, list[tuple[str, str]]]]) -> list[tuple[str, str]]:
    """The group of tick boxes: every row of the blocks in their order, as (label, value); a row of a PO's block after the first line
    of the block's heading, "Inkooporder 250108 (S08), regel 1 (KM-0801): prijs 12,50 → 12,70", an article price as its row."""
    return [(text if block_id == ARTICLES else f"{_title(heading)}, {text}", value) for block_id, heading, rows in listed for text, value in rows]


def table_rows(listed: list[tuple[str, str, list[tuple[str, str]]]], open_: list[Change], store: PoStore, cases_root: Path,
               language: str, earlier: Mapping[str, tuple[str, str]] | None = None) -> list[dict]:
    """The rows of the table of the open changes (aid/review/enter.py, changes_table), one per row of the blocks given (blocks, made of
    open_) in their order, each a dict: the cells of _cells, "value" (as tick_rows gives it), "label" (the tick box's label of
    tick_rows), "supplier" (as the block's heading names it for a PO line, as the price list or the case that asked it names it for
    an article price; "" for none), "note" (what the row's text says after the change itself: the note of a print or of the button,
    "" for none), "copies" (the copy parts of copy_parts, by part), "group" and "group_name" (the rows that stand together: for a PO
    line the id of its block and its supplier; for an article price the newest price list that asks it, named as price_lists names
    it, else its supplier), "list" (the case id of that price list, "" for none) and "hint" (the hint of an order above the authorization,
    "" for none). A row whose change is not among open_ is left out. With `earlier` (last_prices) the "old" of an article price whose
    old value is unknown is the price entered last, with its day in "old_day"."""
    strings = STRINGS[language]
    by_value = {"+".join(change.ids): change for change in open_}
    labels = dict((value, label) for label, value in tick_rows(listed))
    asked: dict[str, tuple[str, str, str]] = {}             # the group of the row of an article price that a price list asks
    for label, case_id, values in price_lists(open_, cases_root, language):          # the newest list first
        for value in values:
            asked.setdefault(value, (f"{ARTICLES}:{case_id}", label, case_id))
    found = []
    for block_id, heading, rows in listed:
        for text, value in rows:
            change = by_value.get(value)
            if change is None:
                continue
            base = row_text(change, cases_root, language, earlier)
            supplier = _row_supplier(change, block_id, heading, store, cases_root, strings)
            group, name, by_list = asked.get(value, (f"{ARTICLES}:{supplier}", supplier, "")) if block_id == ARTICLES else (block_id, supplier, "")
            found.append({**_cells(change, cases_root, language, earlier), "value": value, "label": labels.get(value, text), "supplier": supplier,
                          "note": _note_of(text[len(base):], strings) if text.startswith(base) else "",
                          "copies": dict(copy_parts(change, cases_root, language)), "group": group, "group_name": name, "list": by_list,
                          "hint": heading.partition("\n")[2]})
    return found


def _note_of(behind: str, strings: dict[str, str]) -> str:
    """What stands behind a change in the text of its row, as the note under its row of the table: without the stop before it, and a note
    that only says which value the row had until today (hand_was) without its brackets."""
    note = behind.lstrip(". ").strip()
    return note[1:-1] if note.startswith(strings["hand_was"].partition("{")[0]) else note


def _cells(change: Change, cases_root: Path, language: str, earlier: Mapping[str, tuple[str, str]] | None = None) -> dict:
    """What a row of a table says of a change, open or handled: "order" (the PO number; None for an article price), "line" ("" for a line
    that is new in the order), "item" (the item code as row_text shows it, the article code, or the free-text article of a new line),
    "field" (the words of the kind of value), "description" (of a new line, else ""), "old" and "new" (as row_text shows them; the new
    value of an article price put back to the price before it reads that; a new line has no value before it, and put back its amount is the
    old value and the line goes), "back" (a put-back) and "tryout" (a change of try-out documents). With `earlier` (last_prices) the "old"
    of an article price whose old value is unknown is the price entered last, and "old_day" the day of it ("" for any other). "told" is what
    an article price says under its new value: the day it starts, and that Exact may round it, as row_text says them behind it."""
    strings, article, charge = STRINGS[language], change.kind == ARTICLE_KIND, change.kind == ADD_KIND
    old, new = (_value(one, change.kind, language) for one in (change.old_value, change.new_value))
    old_day, told, emptied = "", [], _emptied(change, cases_root)
    if article and change.old_value is None and not change.tryout and (earlier or {}).get(change.article_code or ""):
        price, day = earlier[change.article_code]
        old, old_day = _value(price, ARTICLE_KIND, language), _day_or_week(day, language)
    if article and change.new_value is not None and not emptied:
        if (starts := start_day(change, cases_root)) is not None:
            told.append(strings["hand_per"].format(day=starts))
        if _three_decimals(change.new_value):
            told.append(strings["hand_rounds"])
    if emptied:
        new = strings["hand_empty"]
    if charge:
        old, new = ("", new) if change.new_value is not None else (old, strings["other_remove_line"])
    elif article and change.rule_id == UNDO_RULE_ID and change.new_value is None:
        new = strings["other_back_before"]
    return {"order": None if article else change.po_number, "line": "" if charge else change.line_id or "",
            "item": (change.article_code or "") if article else CHARGE_ARTICLE if charge else (item_code(change, cases_root) or strings["hand_unknown"]),
            "field": strings[f"other_field:{change.kind}"], "description": (change.description or "") if charge else "",
            "old": old, "new": new, "back": bool(change.puts_back), "tryout": change.tryout, "old_day": old_day,
            "told": [text.strip(" ·") for text in told]}


def _row_supplier(change: Change, block_id: str, heading: str, store: PoStore, cases_root: Path, strings: dict[str, str]) -> str:
    """The supplier of a row of the table: for a PO line as its block's heading names it (_heading), for an article price as the price
    list that asked it names it (list_of of aid/pricelist.py), else as the result of a case that asked it; "" for none."""
    if block_id != ARTICLES:
        standing = _as_it_stands(store, change.po_number)
        return (standing.supplier if standing is not None else None) or _supplier([change], cases_root) or ""
    for case_id in change.case_ids:
        listed = list_of(case_id)
        if listed is not None and not _is_case(Path(cases_root), case_id):
            return listed[0]
        supplier = _case_supplier(case_id, cases_root)
        if supplier:
            return supplier
    return ""


def block_choices(listed: list[tuple[str, str, list[tuple[str, str]]]]) -> list[tuple[str, str]]:
    """The dropdown of the blocks: the first line of each heading, and the block's id."""
    return [(_title(heading), block_id) for block_id, heading, _ in listed]


def copy_parts(change: Change, cases_root: Path, language: str) -> list[tuple[str, str]]:
    """What the buyer copies from a row into Exact, as (the part, the text), in the order of COPY_PARTS: the order number of a change
    of a PO line; the item code of that line (item_code, as row_text shows it) or the article code of an article price, when one is
    known; and the new value as the row shows it in the page's language, when it is one value that can be pasted as it stands: a
    price or a quantity, or a day as dd-mm-yyyy. A week and a range of days are no date to paste, since the buyer chooses the day,
    and neither is a value the aid does not know or the field that a put-back empties. An article price gives no order: the buyer
    opens the article."""
    parts = []
    if change.kind == ARTICLE_KIND:
        code = change.article_code
    else:
        if change.po_number:
            parts.append(("order", change.po_number))
        code = CHARGE_ARTICLE if change.kind == ADD_KIND else item_code(change, cases_root)
    if code:
        parts.append(("article", code))
    if change.kind == ADD_KIND and change.description:
        parts.append(("description", change.description))
    if one_value(change):
        parts.append(("value", _value(change.new_value, change.kind, language)))
    return parts


def one_value(change: Change) -> bool:
    """Whether the change's new value is one value that can be pasted, or written, as it stands: a price or a quantity, or one day.
    A week and a range of days are not (the buyer chooses the day), and neither is a value the aid does not know ("onbekend") or the
    field that a put-back empties ("leeg"). The rule of the copy buttons (copy_parts), and of the button that puts a change into
    Exact (aid/review/page.py)."""
    new = change.new_value
    return new is not None and bool(change.kind in _NUMBERS or _DAY.fullmatch(new))


def copy_buttons(open_: list[Change], cases_root: Path, language: str) -> dict[str, list[tuple[str, str, str]]]:
    """The copy buttons of the rows of the list: for the value of each row (the entry ids of its change joined by "+", as tick_rows
    gives it, so that the page finds a row's buttons by its tick box) its buttons as (the text to copy, the words on the button, the
    name a screen reader reads), in the page's language and in the order of copy_parts. The words on a button are the text it
    copies ("Kopieer 12,70"), so that the buyer sees what will stand in Exact. A row with nothing to copy has no entry."""
    strings = STRINGS[language]
    found = {}
    for change in open_:
        buttons = [(text, strings["hand_copy"].format(text=text), strings[f"hand_copy:{part}"].format(text=text))
                   for part, text in copy_parts(change, cases_root, language)]
        if buttons:
            found["+".join(change.ids)] = buttons
    return found


def price_lists(open_: list[Change], cases_root: Path, language: str) -> list[tuple[str, str, list[str]]]:
    """The price lists whose article prices are still to enter, the newest first: (the label, the case id of the list, the values of
    its rows on the list, each the entry ids of a change joined by "+"). A price list is a case id that the price-list import gives
    (list_of of aid/pricelist.py) and that is no case folder; a case id that cannot be the name of a folder (a supplier's name with
    a slash, or a very long one) is a price list without a look at the file system. Its label names the supplier and when the list
    was put on the list, "S01 (20-11-2026 09:30)". An article price that a confirmation asked too is a row of the list as well: it
    is one change. A put-back ("Terugzetten") and any other row that undoes a change is no row of a price list, though it carries
    the case id of the change it undoes: the buyer who says that a list's prices are in Exact does not say that an old price is
    back. So a change is a row of the lists whose own rows ask it, never by an undo row, and a list is not given for a put-back
    alone. A list of a supplier that was put on the list again holds the rows of the newer one: of two lists of one supplier with
    the same rows only the newest is given, since either press would mark the same rows."""
    found: dict[str, list[str]] = {}
    asked_by = {row.entry_id: row.case_id for row in prepared_rows(Path(cases_root) / FOLDER, (ARTICLE_KIND,))
                if row.rule_id != UNDO_RULE_ID}          # the case of each row that asks an article price and undoes none
    for change in open_:
        if change.kind == ARTICLE_KIND:
            for case_id in dict.fromkeys(asked_by[entry_id] for entry_id in change.ids if entry_id in asked_by):
                if list_of(case_id) is not None and not _is_case(Path(cases_root), case_id):
                    found.setdefault(case_id, []).append("+".join(change.ids))
    lists = sorted(((*list_of(case_id), case_id) for case_id in found), key=lambda one: (one[0], one[2]))
    lists.sort(key=lambda one: one[1], reverse=True)         # the newest first; lists of one moment by their supplier
    given, shown = set(), []
    for supplier, moment, case_id in lists:
        rows = (supplier, frozenset(found[case_id]))
        if rows not in given:
            given.add(rows)
            shown.append((f"{supplier} ({_day_or_week(moment.date().isoformat(), language)} {moment:%H:%M})", case_id, found[case_id]))
    return shown


def intro(listed: list[tuple[str, str, list[tuple[str, str]]]], passed: int, language: str, test_mode: bool = False,
          routed: bool = False, to_attach: int = 0, helpers: bool = False) -> str:
    """The text above the list, as Markdown: the lines of intro_lines in the language, a paragraph each. The hint of an order above the
    authorization is not among them: it stands in the row of its order (table_rows), or in its block (aid/review/order_blocks.py)."""
    return "\n\n".join(STRINGS[language][key].format(**values)
                       for key, values in intro_lines(not listed, passed, test_mode, routed, to_attach, helpers))


def intro_lines(nothing: bool, passed: int, test_mode: bool = False, routed: bool = False, to_attach: int = 0,
                helpers: bool = False) -> list[tuple[str, dict[str, int]]]:
    """The lines above the list, each as the key of its text and the values the text takes: the intro, in the test mode the line that
    the changes go into the test Exact only, "Er is niets in te voeren." when nothing is listed, and how many lines of the list could
    not be read (passed), with which nothing is said of an empty list. On a page with a route into Exact (routed) the intro says that
    the button puts the ticked changes into Exact, or that the buyer enters them themselves (hand_intro_route). With no change open and
    `to_attach` confirmations waiting (confirmations without the try-outs) it says that they wait, in place of "Er is niets in te
    voeren.", since the buyer still attaches them in Exact and sets the status. With the blocks of the switch hand_helpers (`helpers`)
    the list itself says what waits, so that no line of an empty list stands above it."""
    lines: list[tuple[str, dict[str, int]]] = [("hand_intro_route" if routed else "hand_intro_helpers" if helpers else "hand_intro", {})]
    if test_mode:
        lines.append(("hand_test_mode", {}))
    if nothing and not passed and not helpers:
        lines.append(("hand_nothing", {}) if not to_attach else ("hand_nothing_attach_one" if to_attach == 1 else "hand_nothing_attach_many",
                                                                {"n": to_attach}))
    if passed:
        lines.append(("hand_unreadable_one", {}) if passed == 1 else ("hand_unreadable_many", {"n": passed}))
    return lines


# --- the parts of a block and of a row ---

def _rows(changes: list[Change], store: PoStore, cases_root: Path, language: str,
          doubted: Mapping[str, Held | str] | None = None, earlier: Mapping[str, tuple[str, str]] | None = None,
          was: Mapping[str, str] | None = None) -> list[tuple[str, str]]:
    """The rows of open changes: each row's text, with the note of what Exact shows now when there is one, and its value. The row of
    an article price with an unknown old value has the price entered last as its old value (row_text, `earlier`)."""
    found = []
    for change in changes:
        text = _noted(change, store, cases_root, language, doubted)
        if earlier and change.kind == ARTICLE_KIND and change.old_value is None:
            plain, richer = row_text(change, cases_root, language), row_text(change, cases_root, language, earlier)
            text = richer + text[len(plain):] if plain != richer and text.startswith(plain) else text
        value = "+".join(change.ids)
        if was and value in was:
            text += " " + STRINGS[language]["hand_was"].format(value=_value(was[value] or None, change.kind, language))
        found.append((text, value))
    return found


def _noted(change: Change, store: PoStore, cases_root: Path, language: str, doubted: Mapping[str, Held | str] | None = None) -> str:
    """An open change's row with a note after it. A row that a print put back on the list (the buyer had ticked it, and the
    purchase order that came in afterwards contradicts the tick: Change.ended, by_hand.contradict) says so, with the value that
    print showed for the line, or that the line could not be found in it. Any other row has the note of what Exact shows now when
    a newer version of its order shows neither its old nor its new value (note_value of aid/execution/by_hand.py). On a page with a
    route into Exact, a row that the button keeps off (doubted) ends with a note of its own after any other (_held_note), after one
    space when the text before it ends with a full stop already, as the notes of the prints do. A row whose change the button put
    into Exact without ticking it off (UNTICKED) leaves out the note of a print that ended an earlier tick of it: that print came
    before the write, since the button writes only an open change, and its advice to enter the change no longer holds. Such a row
    keeps the note of what Exact shows now only when the store was given the print that shows it after the button's verified line
    (_noted_since)."""
    held = (doubted or {}).get(change.ids[0])
    unticked = held is not None and (held if isinstance(held, str) else held.kind) == UNTICKED
    if unticked and change.ended is not None:    # the print's note is older than the button's write: left out
        text = row_text(change, cases_root, language)
    elif unticked:                               # what a print shows, only when it came after the button's write
        text = _noted_since(change, store, cases_root, language, None if isinstance(held, str) else held.at)
    else:
        text = _noted_by_prints(change, store, cases_root, language)
    if held is None:
        return text
    return f"{text}{' ' if text.endswith('.') else '. '}{_held_note(change, held, language)}"


def _held_note(change: Change, held: Held | str, language: str) -> str:
    """The note of a row that the button keeps off (exact_route.doubt_of), by why: a write in doubt, not sure whether it is in Exact
    or handed over to Exact and not applied yet, to look in Exact and tick the row off once it is there; a write in Exact whose row
    was not ticked off, to tick it off; a put-back, which the button never writes, to enter it and tick it off, and, when the route
    read in Exact before its write of the change put back what is not the put-back's value, what it read there: the value, that the
    field was empty, or that it read nothing, each a note of its own, to look in Exact which value goes back. A kind it does not
    know is a write in doubt."""
    kind, before = (held, None) if isinstance(held, str) else (held.kind, held.before)
    strings = STRINGS[language]
    if kind == UNTICKED:
        return strings["hand_exact_unticked_row"]
    if kind == BY_HAND:
        return strings["hand_exact_put_back_hand_row"]
    if kind == OTHER_BEFORE:
        if before is None:
            return strings["hand_exact_put_back_unread_row"]
        if before == "":
            return strings["hand_exact_put_back_empty_row"]
        return strings["hand_exact_put_back_other_row"].format(value=_value(before, change.kind, language))
    return strings["hand_exact_handed_over_row" if kind == "handed_over" else "hand_exact_unsure_row"]


def _noted_since(change: Change, store: PoStore, cases_root: Path, language: str, since: datetime | None) -> str:
    """The row of a change that the button put into Exact without ticking it off (UNTICKED, _noted), with the note of what Exact
    shows now (note_value of by_hand) only when the store was given the print that shows it after `since`, the time of the button's
    verified line (note_given): a print given before that write showed what Exact held before it, which the route's read back has
    since replaced. Without a time to compare (None) the note is left out."""
    text, noted = row_text(change, cases_root, language), note_given(change, store, cases_root)
    if noted is None or since is None or noted[1].timestamp() <= since.timestamp():
        return text
    return _shows_now(text, change, noted[0], language)


def _noted_by_prints(change: Change, store: PoStore, cases_root: Path, language: str) -> str:
    """An open change's row with the note of the prints of its order, when there is one (_noted). A print that ended a tick the aid
    made through a route (Change.ended_by "exact") says that the assistant put the change into Exact, not that the buyer ticked it."""
    text, strings = row_text(change, cases_root, language), STRINGS[language]
    if change.ended is not None:
        shown, suffix = change.ended[1], "_exact" if change.ended_by == WRITTEN else ""      # the aid's own tick, through a route
        if shown is None:
            return f"{text}. {strings[f'hand_tick_ended_unfound{suffix}']}"
        return f"{text}. {strings[f'hand_tick_ended{suffix}'].format(value=_value(shown, change.kind, language))}"
    other = note_value(change, store, cases_root)
    return text if other is None else _shows_now(text, change, other, language)


def _shows_now(text: str, change: Change, shown: str, language: str) -> str:
    """The row's text with the note of what Exact shows now ("... Exact toont nu 16-11-2026."), and, for a delivery date where either
    that day or the date the change asks for is a week, the sentence of delivery_check after it: whether the day Exact shows falls in
    the week. Display only: the value of the note is note_value of aid/execution/by_hand.py, which this does not touch."""
    note = f"{text}. {STRINGS[language]['hand_exact_shows'].format(value=_value(shown, change.kind, language))}"
    check = delivery_check(shown, change.new_value, language) if change.kind == "po_line_date" and change.new_value else ""
    return f"{note} {check}" if check else note


def _heading(po_number: str, changes: list[Change], store: PoStore, cases_root: Path, strings: dict[str, str]) -> str:
    """The heading of a PO's block: the order and its supplier, and on a second line the hint when the PO as it stands is above
    the authorization."""
    standing = _as_it_stands(store, po_number)
    supplier = (standing.supplier if standing is not None else None) or _supplier(changes, cases_root)
    heading = (strings["hand_block_po"].format(number=po_number, supplier=supplier) if supplier
               else strings["hand_block_po_alone"].format(number=po_number))
    return f"{heading}\n{strings['hand_hint']}" if standing is not None and standing.above_authorization else heading


def _as_it_stands(store: PoStore, po_number: str) -> PoVersion | None:
    """The PO as it stands in the store: its latest PDF version, or its latest look from an export when that came after it
    (PoStore.as_it_stands); None for a PO the store does not know, or when the store cannot be read."""
    try:
        return store.as_it_stands(po_number)
    except (OSError, ValueError):
        return None


def _supplier(changes: list[Change], cases_root: Path) -> str | None:
    """The supplier that the result of a case of the changes names, the newest case first; None when none does."""
    for case_id in reversed([case_id for change in changes for case_id in change.case_ids]):
        try:
            supplier = CaseResult.model_validate(load_case(cases_root, case_id).read_step("result")).supplier
        except (OSError, ValueError):
            continue
        if supplier:
            return supplier
    return None


_START_DAYS: dict = {}                           # (write log, its modified time, its size) -> entry id -> the start day of its price


def start_day(change: Change, cases_root: Path | None) -> str | None:
    """The day an article price starts to hold, as dd-mm-yyyy, when the price list that asked it gave one: the valid_from of the row in
    the evidence of its entry in the price list's write log (<cases_root>/pricelists/<day>/write_log.jsonl). None for any other change,
    for a list without such a day and for a write log that cannot be read; a fault here only leaves the day out."""
    if cases_root is None or change.kind != ARTICLE_KIND:
        return None
    try:
        for case_id in change.case_ids:
            listed = list_of(case_id)
            log = Path(cases_root) / PRICELISTS / f"{listed[1]:%Y-%m-%d}" / LOG_FILE if listed is not None else None
            if log is None or not log.is_file():
                continue
            stat = log.stat()
            found = _START_DAYS.get((log, stat.st_mtime_ns, stat.st_size))
            if found is None:
                found = {entry.entry_id: ((entry.evidence.get("row") or {}).get("valid_from") if isinstance(entry.evidence, dict) else None)
                         for entry in WriteLog(log.parent).entries()}
                _START_DAYS[(log, stat.st_mtime_ns, stat.st_size)] = found
            for entry_id in change.ids:
                if found.get(entry_id):
                    return _day_or_week(found[entry_id], "nl")
    except (OSError, ValueError, TypeError):
        return None
    return None


def _value(value: str | None, kind: str, language: str) -> str:
    """A value of a change in the language (see the module docstring); a price in two decimals at least."""
    if value is None:
        return STRINGS[language]["hand_unknown"]
    if kind == ARTICLE_KIND and re.fullmatch(r"-?[0-9]+(?:\.[0-9]{0,1})?", value):
        value = format(Decimal(value).quantize(Decimal("0.01")), "f")
    if kind in _NUMBERS:
        return value.replace(".", _DECIMAL[language])
    return "/".join(_day_or_week(part, language) for part in value.split("/")) if kind == "po_line_date" else value


def _day_or_week(text: str, language: str) -> str:
    """A day as dd-mm-yyyy, a week as its name and its days, "week 47 (2026): 16-11-2026 t/m 20-11-2026" ("to" in English), anything
    else as it is. The days of a week are those the comparison counts for it (date_span of aid/comparison.py: Monday to Friday of
    the ISO week), so that the page never shows other days than the aid compares with; a week that date_span refuses (one that does
    not exist) shows by its name alone, as it did before the days were shown. Every delivery date of the page goes through here."""
    if day := _DAY.fullmatch(text):
        return f"{day[3]}-{day[2]}-{day[1]}"
    if week := _WEEK.fullmatch(text):
        name = STRINGS[language]["hand_week_name"].format(week=int(week[2]), year=week[1])
        try:
            first, last = date_span(text)
        except ValueError:
            return name
        return STRINGS[language]["hand_week"].format(week=int(week[2]), year=week[1], first=f"{first:%d-%m-%Y}", last=f"{last:%d-%m-%Y}")
    return text


def _named(value: str, language: str) -> str:
    """A delivery date as the sentence of delivery_check names it: a day as dd-mm-yyyy, a week by its name alone ("week 4 (2027)", the
    days being shown beside it elsewhere), a range as its two days joined by "/"."""
    return "/".join(STRINGS[language]["hand_week_name"].format(week=int(week[2]), year=week[1]) if (week := _WEEK.fullmatch(part))
                    else _day_or_week(part, language) for part in value.split("/"))


def delivery_check(po_value: str, doc_value: str, language: str) -> str:
    """The check of a delivery date of the order against one of the document, in one sentence of the language, where either of them is
    a week: "27-01-2027 valt in week 4 (2027)." when the days of the order's date lie within those of the document's (date_matches
    of aid/comparison.py, the comparison's own function), and otherwise "18-01-2027 valt niet in week 4 (2027): 7 dagen ervoor."
    ("... 7 days before."): the order's date lies before the first day of the document's date, counted from its own first day, or
    after the last day of the document's, counted from its own last day, in calendar days (date_span). For a day, the usual order's
    date, both are the same day. "" when neither value is a week, or either cannot be read as a delivery date in normal form: nothing
    is raised. The sentence is for the page only; nothing the aid reads, compares or records takes it."""
    if not any(_WEEK.fullmatch(value) for value in (po_value, doc_value)):
        return ""
    try:
        po_first, po_last = date_span(po_value)
        doc_first, doc_last = date_span(doc_value)
        within = date_matches(po_value, doc_value)
    except ValueError:
        return ""
    strings, names = STRINGS[language], {"po": _named(po_value, language), "doc": _named(doc_value, language)}
    if within:
        return strings["date_check:in"].format(**names)
    before = po_first < doc_first
    count = (doc_first - po_first).days if before else (po_last - doc_last).days
    days = strings["date_check:day" if count == 1 else "date_check:days"].format(n=count)
    return strings["date_check:before" if before else "date_check:after"].format(days=days, **names)


def _natural(text: str) -> tuple:
    """A number by its value, before any text, which follows by its letters: "2" before "10", "99999" before "250104"."""
    return (0, int(text), text) if text.isdecimal() else (1, 0, text)


def _title(heading: str) -> str:
    """The first line of a heading."""
    return heading.partition("\n")[0]


def _markdown(text: str) -> str:
    """A text with the marks Markdown reads escaped, so that a name shows as it is."""
    return _MARKDOWN.sub(r"\\\1", text)


# --- the two sections under the list ---

def done_rows(all_: list[Change], now: datetime, language: str, days: int = DONE_DAYS, store: PoStore | None = None,
              cases_root: Path | None = None) -> list[tuple[str, str]]:
    """The section "Afgehandeld in de laatste 14 dagen" (see the module docstring): the changes of all_ entered, seen or dropped at most
    `days` before now (a mark after now counts too), the newest mark first, each as (its text, its value). The text is the change as
    label_of names it, followed by how the aid knows it; the value is its entry ids joined by "+", as on the list. Without the store
    and the cases root an order is named without its supplier and a line without its item code."""
    strings = STRINGS[language]
    return [(f"{label_of(change, store, cases_root, language)} {_how(change, strings, language)}", "+".join(change.ids))
            for change in handled(all_, now, days)]


def handled(all_: list[Change], now: datetime, days: int = DONE_DAYS) -> list[Change]:
    """The changes of all_ entered, seen or dropped at most `days` before now (a mark after now counts too), the newest mark first."""
    done = [change for change in all_ if change.state in ("entered", "seen", "dropped") and change.marked_at is not None
            and _within(change.marked_at, now, days)]
    return sorted(done, key=lambda change: _aware(datetime.fromisoformat(change.marked_at)), reverse=True)     # stable: one time keeps the order


def done_table_rows(all_: list[Change], now: datetime, language: str, store: PoStore, cases_root: Path) -> list[dict]:
    """The handled changes as the rows of a table (aid/review/enter.py, done_table), those of done_rows in the same order, each a dict:
    the cells of _cells, "value" (as done_rows gives it), "label" (label_of), "supplier" (as table_rows names it), "how" (what happened
    to it, without the day), "day", and which of the two buttons under today's text it has: "reopen" ("Weer op de lijst zetten") for
    the buyer's own tick or drop, "put_back" ("Oude waarde op de lijst zetten") while the marks say that Exact holds its value. What a
    press then says stays with taken_back of aid/review/page.py and with take_back."""
    strings = STRINGS[language]
    found = []
    for change in handled(all_, now):
        written = change.state == "entered" and change.marked_by == WRITTEN
        what = ("export" if change.marked_by == EXPORT else "seen") if change.state == "seen" else "written" if written else (
            "unchecked" if _unchecked(change) else change.state)
        found.append({**_cells(change, cases_root, language), "value": "+".join(change.ids),
                      "label": label_of(change, store, cases_root, language),
                      "supplier": _row_supplier(change, block_of(change), "", store, cases_root, strings),
                      "how": strings[f"enter_done:{what}"].format(n=(change.marked_by or "").removeprefix("version ")),
                      "day": _day_or_week(datetime.fromisoformat(change.marked_at).date().isoformat(), language),
                      "reopen": change.state in ("entered", "dropped") and not written, "put_back": change.state in _HELD})
    return found


def done_text(rows: list[tuple[str, str]], language: str, unchecked: int = 0) -> str:
    """The section of the handled changes as Markdown: its heading in bold, then, while `unchecked` (unchecked_count) is not 0, one line
    that counts the line changes that the buyer ticked and no print has shown yet and says what checks them, then a line per change of
    done_rows, or an empty-state sentence telling the buyer what appears here when none was handled in the last 14 days."""
    strings = STRINGS[language]
    heading = f"**{strings['hand_done']}**"
    body = "\n".join(f"- {_markdown(text)}" for text, _ in rows) if rows else strings["hand_done_empty"]
    line = [strings["hand_unchecked_one" if unchecked == 1 else "hand_unchecked_many"].format(n=unchecked)] if unchecked else []
    return "\n\n".join([heading, *line, body])


def _unchecked(change: Change) -> bool:
    """Whether a handled change is a tick of the buyer's on a line of an order that no print has shown yet: the state entered, by the
    buyer, on a price, a delivery date or a quantity. An article price is never seen from a print, and a tick the aid made through a
    route says so itself."""
    return change.state == "entered" and change.marked_by == "buyer" and change.kind in LINE_KINDS


def unchecked_count(all_: list[Change], now: datetime, days: int = DONE_DAYS) -> int:
    """How many of the changes of done_rows (entered, seen or dropped at most `days` before now) are ticks of the buyer's that no print
    has shown yet (_unchecked), for the line above the handled list."""
    return sum(1 for change in all_ if _unchecked(change) and change.marked_at is not None and _within(change.marked_at, now, days))


def last_prices(all_: list[Change]) -> dict[str, tuple[str, str]]:
    """The price that the buyer entered last for each article, from the changes of the list (all_, of by_hand.changes): article code ->
    (the price in normal form, the day of the tick as yyyy-mm-dd), from the newest article price of real documents (never a try-out's)
    whose state is entered and whose new value is a price. An article whose newest tick is a put-back (it has no new value) has none:
    the price before it is not known. For the row of an article price whose old value the aid never read."""
    newest: dict[str, Change] = {}
    for change in all_:
        if change.kind != ARTICLE_KIND or change.tryout or change.state != "entered" or change.marked_at is None or not change.article_code:
            continue
        held = newest.get(change.article_code)
        if held is None or _aware(datetime.fromisoformat(change.marked_at)) >= _aware(datetime.fromisoformat(held.marked_at)):
            newest[change.article_code] = change
    return {code: (change.new_value, datetime.fromisoformat(change.marked_at).date().isoformat()) for code, change in newest.items()
            if change.new_value is not None}


def label_of(change: Change, store: PoStore | None, cases_root: Path | None, language: str) -> str:
    """A change as the tick boxes of the list name it: a change of a PO line after the first line of its order's heading, the supplier
    as the order as it stands names it (newest_version), else as a result of its cases; an article price as its row."""
    text = row_text(change, cases_root, language)
    if block_of(change) == ARTICLES:
        return text
    strings = STRINGS[language]
    version = newest_version(store, change.po_number) if store is not None else None
    supplier = (version.supplier if version is not None else None) or (_supplier([change], cases_root) if cases_root is not None else None)
    order = (strings["hand_block_po"].format(number=change.po_number, supplier=supplier) if supplier
             else strings["hand_block_po_alone"].format(number=change.po_number))
    return f"{order}, {text}"


def take_back(deps: Deps, change: Change, now: datetime, language: str) -> str:
    """"Oude waarde op de lijst zetten" on a handled change (see the module docstring), with the Deps of the page, whose writer prepares into
    <cases_root>/prepared: prepare the old value as the value to enter, link the new row to the entry it puts back, and return the
    note of what happened. The entry put back is the newest row of the change whose mark gives its state and whose old value the aid
    knows; a change of a case is put back through undo() of aid/review/close.py, one of a price list through undo_entry on the
    list's write-log folder under <cases_root>/pricelists. An entry the write log shows undone already (the manual's recipe) is
    linked to that undo instead. In this order, with nothing written: a change that can never be put back says so (an article price
    whose earlier price the aid never read, a put-back itself, an entry whose write log the aid cannot find); a newer change of its
    place refuses it (_newer), with a note that says what the buyer can do (the newer change asks the old value already, is on the
    list, was entered, or was entered and can never be put back), unless the marks say that Exact holds the old value already; and
    the put-back is worked out first (by_hand.put_back_state): one that the marks say Exact holds already gives "Deze wijziging is al
    teruggedraaid.", and the note for the researcher is left for a state the rules cannot give. A WriterError of the writer, or a
    write log that cannot be read, is raised."""
    strings = STRINGS[language]
    cases_root = Path(deps.settings.cases_root)
    prepared = cases_root / FOLDER
    if change.state not in _HELD:
        return strings["hand_put_back_not_entered"]
    linked = next((row for row in (put_back_of(prepared, entry_id) for entry_id in reversed(change.ids)) if row is not None), None)
    if linked is not None:
        return _put_back_note(deps, linked, now, language, fresh=False)
    rows = {row.entry_id: row for row in prepared_rows(prepared, KINDS)}
    if (never := _never(change, rows, cases_root)) is not None:
        return strings[never]
    entry_id = _put_back_entry(change, rows)
    found = changes(prepared)[0]
    if (newer := _newer(change, found)) is not None:
        if put_back_state(prepared, entry_id, now) == "already":
            return strings["hand_put_back_done"]     # the marks say that Exact holds the old value: nothing to put back
        named = label_of(newer, deps.store, cases_root, language)
        if same_value(change.kind, newer.new_value, rows[entry_id].old_value):
            return strings["hand_put_back_not_needed"].format(row=named) if newer.state == "open" else strings["hand_put_back_done"]
        if newer.state == "open":
            return strings["hand_put_back_newer_open"].format(row=named)
        if _never(newer, rows, cases_root) is not None:
            return strings["hand_put_back_newer_never"].format(row=named)
        return strings["hand_put_back_newer_entered"].format(row=named)
    folder = _log_folder(cases_root, rows[entry_id].case_id, entry_id)
    before = next((entry for entry in WriteLog(folder).entries() if entry.undo_of == entry_id and entry.status != "failed"), None)
    if before is not None:                       # the manual's recipe undid it before: link that undo
        link_put_back(prepared, before.entry_id, entry_id, now)
        return _put_back_note(deps, before.entry_id, now, language, fresh=False)
    return _put_back_made(deps, folder, entry_id, now, language)


def _put_back_made(deps: Deps, folder: Path, entry_id: str, now: datetime, language: str, again: bool = False) -> str:
    """Prepare the put-back of the entry, whose write log is in `folder`, link it, and say so, when by_hand.put_back_state says it
    would stand open on the list; "Deze wijziging is al teruggedraaid." when the marks say Exact holds the old value already, and
    nothing written; the note for the researcher for any other state, which the rules cannot give. With again, an entry whose
    earlier put-back newer rows replaced is undone once more (_put_back_note)."""
    strings = STRINGS[language]
    prepared = Path(deps.settings.cases_root) / FOLDER
    state = put_back_state(prepared, entry_id, now)
    if state == "already":
        return strings["hand_put_back_done"]
    if state != "open":
        return strings["hand_put_back_lost"]
    made = _undone(deps, folder, entry_id, now, again)
    if made is None:                             # the write log refuses it: not its entry, or nothing was written
        return strings["hand_put_back_cannot"]
    link_put_back(prepared, made.entry_id, entry_id, now)
    return _put_back_note(deps, made.entry_id, now, language, fresh=True)


def _never(change: Change, rows: dict, cases_root: Path) -> str | None:
    """The key of the note that a change can never be put back, or None when it can be: an article price whose earlier price the aid
    never read ("hand_put_back_unknown"); a change whose entry to put back is a put-back or another undo itself, or whose write log
    the aid cannot find ("hand_put_back_cannot")."""
    entry_id = _put_back_entry(change, rows)
    if entry_id is None:
        return "hand_put_back_unknown" if change.kind == ARTICLE_KIND else "hand_put_back_cannot"
    if rows[entry_id].rule_id == UNDO_RULE_ID or _log_folder(cases_root, rows[entry_id].case_id, entry_id) is None:
        return "hand_put_back_cannot"
    return None


def _put_back_entry(change: Change, rows: dict) -> str | None:
    """The entry a put-back of the change puts back: the newest row of the change whose mark gives its state and whose old value the
    aid knows; None when there is none."""
    known = [entry_id for entry_id in change.marked_ids if entry_id in rows and (rows[entry_id].old_value is not None or rows[entry_id].kind == ADD_KIND)]
    return known[-1] if known else None


def put_back_note(deps: Deps, made: WriteLogEntry, of: str, now: datetime, language: str) -> str:
    """The note of an undo that the page's writer prepared for an entry `of` (the review tab's own undo of a write made in a system):
    the row of a change to enter is linked as a put-back and the note says that it is on the list, not undone in Exact; a row that
    attaches, detaches or sets a status is on no list, and the note says to put the old value back in Exact."""
    if made.op.kind not in KINDS:
        return STRINGS[language]["hand_put_back_cannot"]
    link_put_back(Path(deps.settings.cases_root) / FOLDER, made.entry_id, of, now)
    return _put_back_note(deps, made.entry_id, now, language, fresh=True)


def confirmations(prepared: Path, now: datetime, days: int = CONFIRMATION_DAYS) -> list[dict]:
    """The section "Bevestigingen om bij te voegen": the rows of the folder's prepared_changes.csv that attach a confirmation,
    without a tick, while the newest row of their case that attaches it or sets the status was prepared at most `days` before now,
    so that a status that a close prepares days after the run brings its confirmation back; the newest such row first. Each is
    {"date": the day of that newest row, "po_number", "file": the name of the file, "set_status": whether the status is to be set to
    Bevestigd as well, "case_id"}, and "tryout": True for a row of a case made from a try-out, whose line confirmation_lines marks.
    The status is to be set when the last row of the case that sets the status sets Bevestigd (its undo sets Besteld again); a row
    whose attachment a later row of its case detaches (an undo) is left out. Rows of one order with the same file content (the
    sha256 of the file as its case's case.json holds it) are one row, the newest, so that a case that was checked again counts its
    confirmation once. The list is made in one pass over the rows (confirmation_rows), however long the history is."""
    return [{key: item[key] for key in ("date", "po_number", "file", "set_status", "case_id", *(["tryout"] if item.get("tryout") else []))}
            for item in confirmation_rows(prepared, now, days)]


def confirmation_rows(prepared: Path, now: datetime, days: int = CONFIRMATION_DAYS) -> list[dict]:
    """The rows of confirmations() with what the steps of the order blocks need as well: "entry_id" (the entry id of the row that
    attaches the file, or of the newest of the merged rows), "entry_ids" (those of all the merged rows, the oldest first),
    "status_entry_id" (the newest row of the case that sets the status to Bevestigd, None when there is none or the status is not to
    be set), "path" (the document as the row holds it), "sha256" (of the file, None when it cannot be read) and "at" (the time of the
    newest row, as the row holds it). One pass over the rows: a dict of the rows of each case, the last detach of each document, and
    the time of each row read once."""
    rows = prepared_rows(prepared, (_ATTACH, _DETACH, _STATUS))
    stamps = [_aware(datetime.fromisoformat(row.timestamp)) for row in rows]
    detached: dict[tuple[str, str | None], int] = {}
    of_case: dict[str, list[int]] = {}
    for index, row in enumerate(rows):
        if row.kind == _DETACH:
            detached[(row.case_id, row.document)] = index
        else:
            of_case.setdefault(row.case_id, []).append(index)
    found = []
    for index, row in enumerate(rows):
        if row.kind != _ATTACH or row.rule_id == UNDO_RULE_ID or detached.get((row.case_id, row.document), -1) > index:
            continue
        own = of_case[row.case_id]
        newest = max(own, key=stamps.__getitem__)
        if not _within(rows[newest].timestamp, now, days):
            continue
        statuses = [rows[other] for other in own if rows[other].kind == _STATUS]
        set_status = bool(statuses) and statuses[-1].new_value == CONFIRMED
        found.append((stamps[newest], {"date": datetime.fromisoformat(rows[newest].timestamp).date().isoformat(), "po_number": row.po_number,
                                       "file": PureWindowsPath(row.document or "").name, "set_status": set_status, "case_id": row.case_id,
                                       "entry_id": row.entry_id, "entry_ids": [row.entry_id],
                                       "status_entry_id": statuses[-1].entry_id if set_status else None,
                                       "status_entry_ids": [statuses[-1].entry_id] if set_status else [], "path": row.document or "",
                                       "sha256": None, "at": rows[newest].timestamp, **({"tryout": True} if row.tryout else {})}))
    ordered = [item for _, item in sorted(found, key=lambda pair: pair[0], reverse=True)]       # stable: one time keeps the order
    return _merged(ordered, Path(prepared).parent)


def _merged(ordered: list[dict], cases_root: Path) -> list[dict]:
    """The rows newest first, those of one order with the same file content merged into the newest (the first of them), which then
    holds the entry ids of all of them; a row whose file content cannot be read (its case or file is gone) is never merged."""
    kept: dict[tuple[str, str], dict] = {}
    result = []
    for item in ordered:
        item["sha256"] = _sha_of(cases_root, item["case_id"], item["path"])
        key = (item["po_number"], item["sha256"]) if item["sha256"] else None
        if key is not None and key in kept:
            kept[key]["entry_ids"] = [*item["entry_ids"], *kept[key]["entry_ids"]]
            kept[key]["status_entry_ids"] = [*item["status_entry_ids"], *kept[key]["status_entry_ids"]]
            continue
        if key is not None:
            kept[key] = item
        result.append(item)
    return result


def _sha_of(cases_root: Path, case_id: str, document: str) -> str | None:
    """The sha256 of the file a row attaches, as the case's case.json holds it for the file of that name; None when the case, its
    case.json or the file cannot be found or read."""
    name = PureWindowsPath(document or "").name
    try:
        meta = json.loads((Path(cases_root) / case_id / "case.json").read_text(encoding="utf-8"))
        return next((str(entry["sha256"]) for entry in meta["files"] if entry["name"] == name), None)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def confirmation_lines(found: list[dict], cases_root: Path, language: str) -> list[str]:
    """The confirmations as the section shows them: the day, the order with its supplier as its case's result names it, and the file,
    with "alleen bijvoegen: er staat nog iets open" after it when the status is not to be set yet (_attach_note), and "(proefdocument: niet
    bijvoegen)" behind the confirmation of a try-out instead, which is made up: nothing of it is to be done in the real Exact."""
    strings = STRINGS[language]
    lines = []
    for item in found:
        day, supplier = _day_or_week(item["date"], language), _case_supplier(item["case_id"], cases_root)
        line = (strings["hand_confirmation"].format(date=day, number=item["po_number"], supplier=supplier, file=item["file"]) if supplier
                else strings["hand_confirmation_alone"].format(date=day, number=item["po_number"], file=item["file"]))
        line = line if item["set_status"] or item.get("tryout") else f"{line} ({_attach_note(item, found, cases_root, strings)})"
        lines.append(f"{line} {strings['hand_confirmation_tryout']}" if item.get("tryout") else line)
    return lines


def _attach_note(item: dict, found: list[dict], cases_root: Path, strings: dict[str, str]) -> str:
    """The note of a confirmation whose case does not set the status: that something is still open, or only "alleen bijvoegen" once its case
    has closed and a newer confirmation of the order in the list, the parts of one delivery, asks for the status."""
    newer = found[:next(index for index, one in enumerate(found) if one is item)]
    if any(one["po_number"] == item["po_number"] and one["set_status"] and not one.get("tryout") for one in newer):
        try:
            if CaseResult.model_validate(load_case(cases_root, item["case_id"]).read_step("result")).status == "closed":
                return strings["hand_attach_alone"]
        except (OSError, ValueError):                    # a case that cannot be read may be open
            pass
    return strings["hand_attach_only"]


def confirmations_text(found: list[dict], cases_root: Path, language: str) -> str:
    """The section of the confirmations as Markdown: its heading, a line that counts them and says what to do with them ("2
    bevestigingen van de laatste 7 dagen: voeg ze in Exact bij en zet de status op Bevestigd."), then a line per confirmation; ""
    when there is none. The count leaves the try-outs out, which are made up and attached nowhere (their lines say so); with only
    try-outs the line says that there is nothing to attach, above their lines."""
    if not found:
        return ""
    strings = STRINGS[language]
    real = sum(1 for item in found if not item.get("tryout"))
    count = (strings["hand_confirmations_tryouts_only"] if not real else strings["hand_confirmations_one"] if real == 1
             else strings["hand_confirmations_many"].format(n=real))
    lines = confirmation_lines(found, cases_root, language)
    return f"## {strings['hand_confirmations']}\n\n{count}\n\n" + "\n".join(f"- {_markdown(line)}" for line in lines)


def confirmation_table_rows(found: list[dict], cases_root: Path, language: str) -> list[dict]:
    """The confirmations as the rows of a table (aid/review/enter.py, attach_table), from the same data as confirmation_lines, each a
    dict: "order", "supplier" (as its case's result names it, "" without one), "file", "day", "note" ("alleen bijvoegen: er staat nog
    iets open" while the status is not to be set yet, the try-out's mark for one of those, else "") and "waits" (whether the note is
    the first of the two)."""
    strings = STRINGS[language]
    rows = []
    for item in found:
        waits = not item["set_status"] and not item.get("tryout")
        rows.append({"order": item["po_number"] or "", "supplier": _case_supplier(item["case_id"], cases_root) or "", "file": item["file"],
                     "day": _day_or_week(item["date"], language), "waits": waits,
                     "note": strings["hand_confirmation_tryout"] if item.get("tryout") else
                     _attach_note(item, found, cases_root, strings) if waits else ""})
    return rows


def _how(change: Change, strings: dict[str, str], language: str) -> str:
    """How the aid knows that a handled change is handled: the buyer's tick or drop with its day, or the version it was seen in."""
    day = _day_or_week(datetime.fromisoformat(change.marked_at).date().isoformat(), language)
    if change.state == "seen" and change.marked_by == EXPORT:
        return strings["hand_done_seen_export"]
    if change.state == "seen":
        return strings["hand_done_seen"].format(n=(change.marked_by or "").removeprefix("version "))
    if change.state == "entered" and change.marked_by == WRITTEN:
        return strings["hand_done_written"].format(date=day)                # the aid put it into Exact through a route
    if _unchecked(change):
        return strings["hand_done_ticked_unchecked"].format(date=day)
    return strings["hand_done_dropped" if change.state == "dropped" else "hand_done_ticked"].format(date=day)


def _put_back_note(deps: Deps, row_id: str, now: datetime, language: str, fresh: bool) -> str:
    """The note of a press of "Oude waarde op de lijst zetten" by the state of the put-back row `row_id`: open, the row on the list when it was
    made now (fresh), else that the put-back is on the list already; dropped, put on the list again; entered or seen, or held by Exact
    by the marks, or not on the list at all (a writer that made it in a system), the change was put back already. Replaced by newer
    rows of its place, or dropped with newer rows after it, so that it cannot return to the list: the change was put back already
    when the marks say that Exact holds its old value; while a row after the put-back is open, or a newer change of the change still
    counts (_newer: on the list, or entered or seen and still in Exact), that the put-back does not return to the list (the newer
    change is the decision now); once nothing stands in its way (the rows after it were dropped, are already held, were cancelled or
    put back), the put-back is made again, a new undo of the same entry, so that a put-back can always be made when nothing newer
    stands in its way (_in_the_way)."""
    strings = STRINGS[language]
    cases_root = Path(deps.settings.cases_root)
    prepared = cases_root / FOLDER
    found = changes(prepared)[0]
    put = next((change for change in found if row_id in change.ids), None)
    if put is None or put.state in (*_HELD, "already"):
        return strings["hand_put_back_done"]
    state = put.state
    if state == "dropped":                       # put on the list again, when nothing came after it; else as if replaced
        state = reopen(prepared, put.ids, now)
        if state == "open":
            put, fresh = next(change for change in changes(prepared)[0] if row_id in change.ids), True
        elif state == "already":
            return strings["hand_put_back_done"]
    if state == "replaced" and put.puts_back is not None:
        of = next((row for row in prepared_rows(prepared, KINDS) if row.entry_id == put.puts_back), None)
        owner = next((change for change in found if put.puts_back in change.ids), None)
        if of is not None and put_back_state(prepared, of.entry_id, now) == "already":
            return strings["hand_put_back_done"]
        folder = _log_folder(cases_root, of.case_id, of.entry_id) if of is not None else None
        if folder is not None and owner is not None and not _in_the_way(put, owner, found):
            return _put_back_made(deps, folder, of.entry_id, now, language, again=True)
    if put.state != "open":
        return strings["hand_reopen_not"]
    if not fresh:
        return strings["hand_put_back_on_list"]
    listed = "hand_put_back_listed_empty" if _emptied(put, cases_root) else "hand_put_back_listed"      # empty the field, or enter the old value
    return strings[listed].format(row=label_of(put, deps.store, cases_root, language)) + _other_before(deps, put, found, language)


def _other_before(deps: Deps, put: Change, found: list[Change], language: str) -> str:
    """The sentence after the note of a put-back made now, when the aid's own records give another value for what Exact held before
    the change than the one the put-back names (the old value of the change's row, which is the purchase order's as the aid read
    it): the value of the last change of the place that was entered or seen before the change put back, by the marks, else the
    value that the order as it stands shows (by_hand.shown_now) when that is neither the value entered nor the value the put-back
    names; "" when the records give no other value. The put-back itself names the row's value, as before. The sentence is for the
    put-back of a change of the list alone. The put-back of a write that a program made in a system names the value the program
    read there before it wrote, or none when the field was empty (read_before of aid/execution/writer.py): that is no reading of
    the purchase order that the aid's records could set right, so it has no such sentence, and neither has a put-back that names
    no value. A change that the aid put into Exact through a route, while the records still speak for it (exact_route.route_read:
    still marked "entered" by "exact" by the list's own reading of `found`, and a verified line of the route's log for the entry put
    back), is judged by what the route read in Exact before that write: the sentence names that value, with the route as its
    source, when it differs from the put-back's, and when the route read an empty field or nothing, a sentence of its own says so;
    the row of the put-back on the list names the same (exact_route.doubt_of), and the button of the tab never writes a put-back.
    Without such a reading the records above are asked, as for any change."""
    strings = STRINGS[language]
    place = place_of(put)
    at = next((index for index, one in enumerate(found) if put.puts_back in one.ids), None)
    if at is None or put.new_value is None:      # no row of the list is put back, or no value is named
        return ""
    if found[at].state == "entered" and found[at].marked_by == WRITTEN:        # put into Exact through a route: what it read there
        try:
            read = exact_route.route_read(put, found, exact_route.records(Path(deps.settings.cases_root) / FOLDER))
        except OSError:                          # a log that cannot be read says nothing
            read = None
        if read is not None:
            if read.before is None:
                return " " + strings["hand_put_back_other_route_unread"]
            if read.before == "":
                return " " + strings["hand_put_back_other_route_empty"]
            if same_value(put.kind, read.before, put.new_value):
                return ""
            return " " + strings["hand_put_back_other"].format(old=_value(put.new_value, put.kind, language),
                                                               value=_value(read.before, put.kind, language),
                                                               source=strings["hand_put_back_source:route"])
    held = [one.new_value for one in found[:at] if place_of(one) == place and one.state in _HELD]
    known, source = (held[-1], "marks") if held else (shown_now(put, deps.store, Path(deps.settings.cases_root)), "look")
    if known is None or same_value(put.kind, known, put.new_value) or (source == "look" and same_value(put.kind, known, put.old_value)):
        return ""
    return " " + strings["hand_put_back_other"].format(old=_value(put.new_value, put.kind, language), value=_value(known, put.kind, language),
                                                       source=strings[f"hand_put_back_source:{source}"])


def _newer(change: Change, found: list[Change]) -> Change | None:
    """The newest change of the change's place asked after it that is open, entered or seen and is no undo: a change that another
    document asked, which a put-back of `change` must not replace (the put-back would become the last change of the place); None
    when there is none. An entered or seen newer change counts only while the marks say that Exact holds its value (the last entered
    or seen change of the place has it) and its own put-back is not entered or seen: once its put-back is entered or seen, or another
    row entered after it set another value, Exact no longer holds it. So the refusal can always be lifted: by dropping the newer
    change, by putting it back and ticking its put-back off (a put-back that newer rows replaced is made again once nothing after it
    stands in its way, _in_the_way), or, for one that can never be put back, by the buyer putting the old value back in Exact himself."""
    place = place_of(change)
    at = next((index for index, one in enumerate(found) if change.ids[0] in one.ids), None)
    put_back = {one.puts_back for one in found if one.puts_back is not None and one.state in _HELD}
    held = [one.new_value for one in found if place_of(one) == place and one.state in _HELD]       # the last: what Exact holds
    later = [one for one in found[at + 1:] if place_of(one) == place and one.rule_id != UNDO_RULE_ID and not put_back & set(one.ids)
             and (one.state == "open" or (one.state in _HELD and same_value(one.kind, one.new_value, held[-1])))] if at is not None else []
    return later[-1] if later else None


def _in_the_way(put: Change, owner: Change, found: list[Change]) -> bool:
    """Whether something after the put-back `put` of a change of `owner` stands in the way of a new put-back: a row of its place
    after it that is open (on the list), or a newer change of `owner` that still counts (_newer)."""
    place = place_of(put)
    at = next((index for index, one in enumerate(found) if put.ids[0] in one.ids), None)
    return (at is None or any(place_of(one) == place and one.state == "open" for one in found[at + 1:])
            or _newer(owner, found) is not None)


def _log_folder(cases_root: Path, case_id: str, entry_id: str) -> Path | None:
    """The folder whose write log holds the entry: the folder of its case, or the price list's write-log folder under
    <cases_root>/pricelists that holds it (the newest first); None when there is none. A write log that cannot be read is passed by.
    A case id that cannot be the name of a folder is no case's, without a look at the file system."""
    if _is_case(cases_root, case_id):
        return cases_root / case_id
    for log in sorted((cases_root / PRICELISTS).glob(f"*/{LOG_FILE}"), reverse=True):
        try:
            if any(entry.entry_id == entry_id for entry in WriteLog(log.parent).entries()):
                return log.parent
        except ValueError:
            continue
    return None


def _is_case(cases_root: Path, case_id: str) -> bool:
    """Whether the case id is that of a case with a folder: an id that cannot be the name of a folder (names_a_folder of
    aid/case.py) is none, and the file system is not asked."""
    return names_a_folder(case_id) and (cases_root / case_id / "case.json").is_file()


def _undone(deps: Deps, folder: Path, entry_id: str, now: datetime, again: bool = False) -> WriteLogEntry | None:
    """The undo of the entry, prepared through the page's writer: undo() of the review page's close for an entry of a case, so that
    the case's write log, step 09 and audit record hold it, and undo_entry on the folder for an entry of a price list; with again,
    also for an entry undone already. None when the entry cannot be undone (undone already, or an undo itself)."""
    if (folder / "case.json").is_file():
        return undo(load_case(folder.parent, folder.name), entry_id, deps, again=again)
    return undo_entry(folder, entry_id, deps.writer, now, again=again)


def _case_supplier(case_id: str, cases_root: Path) -> str | None:
    """The supplier that the result of the case names; None without one."""
    try:
        return CaseResult.model_validate(load_case(cases_root, case_id).read_step("result")).supplier
    except (OSError, ValueError):
        return None


def _within(text: str, now: datetime, days: int) -> bool:
    """Whether the time in the text lies at most `days` days before now; a time after now counts as within."""
    return _aware(now) - _aware(datetime.fromisoformat(text)) <= timedelta(days=days)


def _aware(moment: datetime) -> datetime:
    """A time with its zone; a time without one is local time, so that one with a zone and one without compare."""
    return moment if moment.utcoffset() is not None else moment.astimezone()
