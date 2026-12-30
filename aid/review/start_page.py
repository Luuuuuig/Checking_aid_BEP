"""The words of the case list of the tab "Beoordelen" and the HTML of its start page, the work while no case is open (design of 22
December 2026, sections 7.1 and 7.2). Facts come in and HTML goes out: a case is a CaseLine of aid/review/status.py with its Facts of
aid/review/start_facts.py, and nothing here reads a file or needs the page library.

The list. At its top stands the way back to the start page (overview_html). A row says what is to decide in a word or two (open_words),
and list_label puts a row in the four lines of one label, which the script of the view (aid/review/view_start.py) lays out as two lines
of two parts.

The start page has a head with the number of cases that wait for the buyer (head_html), a notice for each problem of the assistant and
one for the questions that did not go out (notices_html), and one table of the last 7 days (table_html), of which the buyer sees one of
the four VIEWS; the heading over it is the switch between them (views_html). Each block holds both languages, as the parts of
aid/review/layout.py do. Names and values are escaped, and a row names its case in data-case, by which the script opens it: a case
that waits for the buyer on this tab, one that is closed or that waits for something else as a case file on the tab "Overzicht"."""
import re
from collections import Counter
from collections.abc import Callable, Sequence
from datetime import datetime
from html import escape
from typing import NamedTuple

from aid.review import hand_list, layout
from aid.review import status as aid_status
from aid.review.i18n import STRINGS
from aid.review.layout import both
from aid.review.rows import ICONS
from aid.review.start_facts import CHANGES, Asked, Change, Facts

VIEWS = ("closed", "supplier", "busy", "all")    # in the order of their buttons; "busy" only while a case stands in it
IN_VIEW = {"closed_itself": "closed", "waiting": "supplier", "waiting_po": "busy", "copilot_wait": "busy", "reading": "busy"}
OPENED = ("review", "failed", "look")            # what the buyer decides or looks at: a press in its row opens it on "Beoordelen"
# The tone of each state in the table; one that is not named here is as it should be and has none.
TONES = {"review": "attention", "look": "attention", "failed": "problem", "waiting_po": "waiting", "copilot_wait": "waiting",
         "reading": "waiting", "waiting": "waiting"}
# While one of these problems of the assistant stands, no new case comes in; and the section of the settings where each is handled.
STANDSTILL = ("stopped", "given_up", "no_pass_ever", "no_pass")
PLACES = {kind: told.place for kind, told in layout.PROBLEMS.items()}
# The section where the cause of a question that could not be sent is mended; the mailbox for one that is not named here. With the causes
# of NO_MAILBOX there is no mailbox, so that one that is connected, or his own e-mail, sends the question; any other names its own way out.
CAUSE_PLACES = {"no_address": "leveranciers", "test_mode": "regels"}
NO_MAILBOX = (None, "no_mailer", "no_mailbox")
COLUMNS = {"order": "start_column:order", "supplier": "start_column:supplier", "time": "start_column:date", "state": "all_column:state",
           "did": "start_column:did", "todo": "all_column:todo", "again": "review_recheck"}

# What stands before the name of an attachment that came through the mailbox: the time and the mark under which the assistant saved the
# e-mail it came with (aid/sources/microsoft_mail.py).
_SAVED_MAIL = re.compile(r"\d{8}T\d{6}_[0-9a-f]{12}\.eml/(?=.)")
_HYPHENED = re.compile(r"\S+-\S+")                # a word with a hyphen in it
_WHOLE_NAME = 12                                 # the letters that a cell of the suppliers holds in any case; a longer name has a title

Words = dict[str, str]                           # a text in each language


def _each(text: Callable[[str, dict[str, str]], str]) -> Words:
    """A text in each language, by a function of the language and its texts."""
    return {language: text(language, strings) for language, strings in STRINGS.items()}


def _spans(words: Words) -> str:
    """Words in both languages, as both() of aid/review/layout.py gives a text of aid/review/i18n.py."""
    return "".join(f'<span lang="{language}">{escape(text)}</span>' for language, text in words.items())


def _whole_codes(words: Words) -> str:
    """Words in both languages, as _spans gives them, with each code of an article and each day in an element of its own, which the style
    rules keep on one line: a browser breaks a line after a hyphen too."""
    whole = r"<bdi>\g<0></bdi>"                                 # a name of its own: Python 3.11 takes no backslash inside the braces of an f-string
    return "".join(f'<span lang="{language}">{_HYPHENED.sub(whole, escape(text))}</span>' for language, text in words.items())


def _titled(words: Words) -> str:
    """The attributes of an element whose title is these words: the script of the view sets it in the language of the page."""
    return "".join(f' data-title-{language}="{escape(text)}"' for language, text in words.items())


def _counted(key: str, n: int) -> str:
    """The text of a count, "<key>_one" for one and "<key>_many" for any other number."""
    return both(f"{key}_one") if n == 1 else both(f"{key}_many", n=n)


def _order(line: aid_status.CaseLine) -> str | Words:
    """The number of a case's order, or that it is not known."""
    return line.po_number or _each(lambda language, strings: strings["unknown_po"])


def document_name(file: str) -> str:
    """The name of a document as the buyer knows it: of an attachment that came through the mailbox its own name alone."""
    saved = _SAVED_MAIL.match(file)
    return file[saved.end():] if saved else file


# --- the list ---

def title_html() -> str:
    """The title of the list, and with it, not shown, the icon of "Lijst vernieuwen": the page library puts only a text on a button, so
    the script of the view copies the icon onto it."""
    return f'<h2 class="ia-both">{both("review_tab")}</h2><span hidden>{ICONS["refresh"]}</span>'


def overview_html() -> str:
    """The first row of the list, over the cases: the start page, to which it leads back from a case. The script of the view marks it as
    the chosen row while the start page is what the buyer sees."""
    return (f'<div class="ia-both"><button type="button" class="ia-item is-one" data-ia-home="1"><span class="ia-item-a">'
            f'<span>{both("start_overview")}</span><span></span></span></button></div>')


def open_words(points: Sequence[str], strings: dict[str, str]) -> str:
    """What is open in a case, by the words of its points (Facts.points): "prijs", "3× prijs" or "prijs, aantal"; the number of its
    points, "4 punten", for more kinds than that, for two that are too long together, and for a point without a word."""
    number = strings["item_one"] if len(points) == 1 else strings["items_many"].format(n=len(points))
    if not points or "other" in points:
        return number
    words = [strings[f"start_open:{point}"] for point in points]
    if len(set(points)) == 1:
        return words[0] if len(points) == 1 else f"{len(points)}× {words[0]}"
    text = ", ".join(words)
    return text if len(points) == 2 and len(text) <= 20 else number


def row_word(state: str, facts: Facts | None, number: int, strings: dict[str, str]) -> str:
    """What stands at the right of a case in the list: what is open in it while it waits for a decision, by its `number` of points when
    its files cannot be read at this moment; nothing while it waits for its order, as the heading over it says so; and else the state it
    has ("failed", "handled", "waiting" or "closed")."""
    if state == "review":
        return open_words(facts.points if facts is not None else ("other",) * number, strings)
    return "" if state == "waiting_po" else strings[f"start_open:{state}"]


def list_label(name: str, right: str, left: str, day: datetime | str) -> str:
    """The label of a row of the list: its name, what is open, its supplier and the day it came in, each on a line of its own. The
    day is a text when the case's own file holds no time that can be read."""
    return "\n".join((name, right, left, day.strftime("%d-%m") if isinstance(day, datetime) else day))


# --- what the assistant did ---

def _value(value: str, field: str, language: str) -> str:
    """A value of the order or of the document, as the page shows it elsewhere: a number with the decimal mark of the language, a day
    as dd-mm-yyyy, a week by its number, and the unit for pieces by its word."""
    if field == "delivery_date":
        return hand_list._named(value, language)
    if field == "unit" and value == "pc":
        return STRINGS[language]["unit:pc"]
    return hand_list._value(value, "po_line_price", language) if field in ("price", "quantity", "article_price") else value


def _changed(change: Change, language: str, strings: dict[str, str]) -> str:
    """A change in words: "Prijs, regel 1: 12,50 wordt 12,70", or its new value alone when its write names no earlier one."""
    field = CHANGES[change.kind]
    if field == "po_line_add":                   # a line for costs that stood beside the lines of the confirmation
        return strings["start_did:added"].format(what=change.where or strings["other_field:po_line_add"], new=_value(change.new or "", "price", language))
    if field == "article_price":
        what = f"{strings['kind:article_price']} {change.where}".strip()
    else:
        what = strings[f"field:{field}"] + (f", {strings['line_word']} {change.where}" if change.where else "")
    new = _value(change.new or "", field, language)
    if not change.old:
        return strings["start_did:set"].format(what=what, new=new)
    return strings["start_did:change"].format(what=what, old=_value(change.old, field, language), new=new)


def _question(asked: Asked, language: str, strings: dict[str, str]) -> str:
    """What a question asks in words: "Vraag over aantal, regel 1: 10 of 12"."""
    if asked.field == "line_presence":
        if asked.line and not asked.other:
            return strings["start_did:ask_missing"].format(line=asked.line, code=asked.old)
        return strings["start_did:ask_extra"].format(code=asked.new or asked.other)
    what = strings["start_did:ask_terms"] if asked.field == "required_info" else strings[f"start_open:{asked.field}"]
    if asked.line:
        what += f", {strings['line_word']} {asked.line}"
    if not (asked.old and asked.new):
        return strings["start_did:ask_gone"].format(what=what)
    return strings["start_did:ask_values"].format(what=what, old=_value(asked.old, asked.field, language),
                                                  new=_value(asked.new, asked.field, language))


def did_words(line: aid_status.CaseLine, facts: Facts | None, reader: str) -> tuple[Words, Words | None]:
    """What the assistant did with a case, in one sentence, and all of it when there is more than the sentence says. `reader` is the
    reader of the settings, which a case that waits to be read names. A layout that the assistant does not know, the most common
    failure, has a short sentence of its own here; the panel of the case says it in full."""
    if line.state in ("failed", "handled") and line.reason == "parser":
        return _each(lambda language, strings: strings["start_did:parser"]), None
    if line.state in ("failed", "handled"):
        return _each(lambda language, strings: _capital(aid_status.fail_text(line.reason, language))), None
    if line.state in ("copilot_wait", "reading", "waiting_po"):
        return _each(lambda language, strings: strings[f"start_did:{line.state}"].format(
            service=aid_status.waits_for(reader, strings) or "Copilot")), None
    if line.state == "review":
        return _each(lambda language, strings: strings["start_did:review"]), None
    if facts is None:                            # its files cannot be read at this moment
        return _each(lambda language, strings: ""), None
    if line.state == "waiting":
        if not facts.asked:
            return _each(lambda language, strings: strings["start_did:ask"]), None
        return _first_of(facts.asked, _question)
    if facts.changes:
        return _first_of(facts.changes, _changed)
    kind = ("yours" if line.state == "closed_by_you" else "within" if facts.differs else "cart_equal" if facts.kind == "cart" else "equal")
    return _each(lambda language, strings: strings[f"start_did:{kind}"]), None


def _first_of(things: tuple, words: Callable) -> tuple[Words, Words | None]:
    """The first of the things in words with the number of the others, "... en nog 2", and all of them; None for one thing alone."""
    if len(things) == 1:
        return _each(lambda language, strings: words(things[0], language, strings)), None
    return (_each(lambda language, strings: f"{words(things[0], language, strings)} {strings['start_did:more'].format(n=len(things) - 1)}"),
            _each(lambda language, strings: "; ".join(words(thing, language, strings) for thing in things)))


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


# --- the head and the notices ---

def head_html(lines: Sequence[aid_status.CaseLine], items: Sequence[aid_status.LookItem],
              first: aid_status.CaseLine | aid_status.LookItem | None) -> str:
    """The head of the start page: how many cases wait for a decision; with none of those, how many there are to look at himself, the
    failed ones and the documents without an order; else that nothing waits. Where both kinds wait the title is the number of the bar, and
    the line under it begins with the two that make it; a document without an order did not fail, so with one of those the second is
    what there is to look at himself. Then the oldest of them, `first`, which the one filled button of the page opens."""
    review = sum(line.state == "review" for line in lines)
    failed, placeless = sum(line.state == "failed" for line in lines), sum(item.state == "look" for item in items)
    look, parts = failed + placeless, ""
    if review and look:
        title = both("start_both", n=review + look)
        parts = f'<span>{both("start_both_look" if placeless else "start_both_failed", review=review, look=look)}</span> '
    else:
        title = _counted("start_title", review) if review else _counted("start_look", look) if look else both("start_none")
    if first is None:
        under = both("start_none_more")
    elif isinstance(first, aid_status.LookItem):
        under = both("start_oldest:item", file=document_name(first.file))
    elif first.supplier:
        under = both("start_oldest:supplier", order=_order(first), supplier=first.supplier.removesuffix("."))      # "B.V." ends the sentence too
    else:
        under = both("start_oldest:order", order=_order(first))
    press = layout.button(both("review_open_oldest"), act="oldest", kind="primary") if first is not None else ""
    return f'<div class="ia-both">{layout.head(title, f"""<p class="ia-state"><span>{parts}{under}</span></p>""", press)}</div>'


def notices_html(problems: Sequence[tuple[str, Words]], unsent: aid_status.Unsent, unable: str = "") -> str:
    """What is wrong, a notice each with the place where it is handled: the problems of the assistant, each its kind and its words of
    today, the most urgent first; and one for all questions that did not go out, those written as a file and those that could not be
    sent, with what to do about them; a cause that a mailbox does not take away keeps its own words and its own place. The row of each
    case says which of the two kinds its question is. `unable` is what "Documenten lezen" says of a service that cannot read (nobody
    signed in, no key). The assistant notes that only once it tried a document, and until then it stands here as a problem too, unless
    one of `problems` is about the reading already."""
    notices = [_problem(kind, words) for kind, words in problems]
    if unable and all(PLACES[kind] != "lezen" for kind, _ in problems):
        notices.append(layout.notice("problem", unable, "", _place("lezen")))
    if n := unsent.filed + unsent.failed:
        cause = f"not_sent:{unsent.cause}" if unsent.cause not in NO_MAILBOX and f"not_sent:{unsent.cause}" in STRINGS["nl"] else ""
        remedy = "" if cause and not unsent.filed else "start_unsent_more_one" if n == 1 else "start_unsent_more_many"
        more = " ".join(f"<span>{both(key)}</span>" for key in (remedy, cause) if key)
        notices.append(layout.notice("attention", _counted("start_unsent", n), more, _place(CAUSE_PLACES.get(unsent.cause, "koppelingen"))))
    return f'<div class="ia-both">{"".join(notices)}</div>' if notices else ""


def _problem(kind: str, words: Words) -> str:
    """The notice of a problem of the assistant. While it stands still that is what the notice says first; else the first sentence of
    the problem stands in bold and what to do after it."""
    if kind in STANDSTILL:
        title = both("start_stopped")
        more = _each(lambda language, strings: f"{_capital(words[language].partition(': ')[2] or words[language])}. {strings['start_stopped_more']}")
    else:
        title = _spans(_each(lambda language, strings: words[language].partition(". ")[0].rstrip(".") + "."))
        more = _each(lambda language, strings: words[language].partition(". ")[2])
    return layout.notice(layout.problem_tone(kind), title, _spans(more) if more["nl"] else "", _place(PLACES[kind]))


def _place(section: str) -> str:
    return layout.link(both(f"start_go:{section}"), go=section)


# --- the check of a case once more, from its row ---

def again_html(at: int, case_id: str, order: str | None) -> str:
    """The question before a check of a case that is closed or that waits, as it opens a second case beside it. Its button to do so goes to
    the page with the case, as the button of a row does (START_JS of aid/review/view_start.py); "Annuleren" and the case the
    buyer opens next put the question away in the browser. `at` is the moment of the press, so that no two answers are the same and
    the browser sees each new one."""
    acts = (f'<span class="ia-acts">{layout.button(both("start_cancel"), act="again-no", kind="quiet")}'
            f'{layout.button(both("review_recheck"), act="again-yes")}</span>')
    ask = both("start_again_ask", order=order or _each(lambda language, strings: strings["unknown_po"]))
    return (f'<div class="ia-both" data-at="{at}" data-case="{escape(case_id)}">'
            f'{layout.notice("attention", ask, both("start_again_more"), acts)}</div>')


def answer_html(at: int, tone: str, key: str, done: str = "", **values) -> str:
    """The answer of a check of a case once more, the text of a key in both languages, given at the moment `at` as the question is. `done` is
    the case for which the page's script then reads the page again: the new one it opened, or the one that cannot be checked any more."""
    new = f' data-done="{escape(done)}"' if done else ""
    return f'<div class="ia-both" data-at="{at}"{new}>{layout.notice(tone, both(key, **values))}</div>'


def gone_html(at: int, case_id: str, key: str, name: str | None) -> str:
    """The answer to a press on a case that left the list meanwhile, by the number of its order, or on a document that was noted as handled,
    by its file: the sentence that aid/review/page.py found for it (gone_why), after which too the page's script reads the page again."""
    named = {"file": document_name(name or "")} if key == "item_gone" else {"po": name or _each(lambda language, strings: strings["unknown_po"])}
    return answer_html(at, "attention", key, case_id, **named)


# --- the views and their table ---

def view_counts(lines: Sequence[aid_status.CaseLine], items: Sequence[aid_status.LookItem]) -> dict[str, int]:
    """How many cases stand in each view. A case that waits for the buyer stands in "Alle zaken" only, as the list holds it already."""
    found = Counter(IN_VIEW.get(line.state) for line in lines)
    return {view: found[view] for view in VIEWS[:-1]} | {"all": len(lines) + len(items)}


def views_html(lines: Sequence[aid_status.CaseLine], items: Sequence[aid_status.LookItem]) -> str:
    """The heading of the table, and beside it the switch between its views (ia-seg of aid/review/layout.py): a button for each view with
    its count, "Nog bezig" only while a case stands in it. The script of the view marks the one that is chosen."""
    counts = view_counts(lines, items)
    presses = "".join(f'<button type="button" data-ia-view="{view}" aria-pressed="{"true" if view == VIEWS[0] else "false"}">'
                      f'{both(f"start_view:{view}")} <span class="start-count">{counts[view]}</span></button>'
                      for view in VIEWS if view != "busy" or counts["busy"])
    return (f'<div class="ia-both start-views"><h3 class="ia-sub" id="review-week">{both("start_week")}</h3>'
            f'<div class="ia-seg" role="group" aria-labelledby="review-week"><div class="wrap">{presses}</div></div></div>')


class Row(NamedTuple):
    """A row of the table: a case, or a document that the intake left to the buyer, and what the page knows of it besides."""
    of: aid_status.CaseLine | aid_status.LookItem
    facts: Facts | None = None
    enter: bool = False                          # its changes stand on the list In Exact invoeren, still to enter
    unsent: aid_status.Unsent = aid_status.Unsent(0, 0, None)
    again: bool = False                          # the check of a case once more accepts it
    tryout: bool = False                         # its document is a try-out, with the order and the supplier of a real one
    attach: str = ""                             # what its confirmation still asks in Exact: "attach", "status" (the status alone) or ""
    noted: Words | None = None                   # what the notes of a closed case say (row_texts of aid/review/notes_view.py)
    note: str = ""                               # the gravest of those notes, by its kind (first_kinds of aid/review/notes_view.py)
    file: bool = False                           # the tab "Overzicht" is there to show its case file

    @property
    def pressed(self) -> bool:
        """Whether a press on the row opens its case file on the tab "Overzicht": a case that is closed or that waits. One that the buyer
        decides or looks at opens on "Beoordelen", by its own press (_todo)."""
        return self.file and self.of.state not in OPENED


def table_html(rows: Sequence[Row], reader: str, foot: Words | None = None, folder: str = "") -> str:
    """The table of the last 7 days: every case and document once, those that wait for the buyer first, each newest first. A row names
    the view it stands in (data-view), next to "Alle zaken", which holds them all; the style rules show the rows of the view that is
    chosen, and the sentence of a view without a row (data-has names the others). `reader` is the reader of the settings, `foot` the line
    under the table: the last pass, the mailbox and the reader of the assistant; and `folder` where the questions written as a file lie."""
    needs = [*aid_status.NEEDS, "look"]
    rows = sorted(sorted(rows, key=lambda row: _moment(row), reverse=True), key=lambda row: row.of.state not in needs)
    has = {IN_VIEW[row.of.state] for row in rows if row.of.state in IN_VIEW} | ({"all"} if rows else set())
    empty = "".join(f'<p class="ia-text" data-view="{view}">{both(key)}</p>' for view, key in (
        ("closed", "start_empty:closed"), ("supplier", "start_empty:supplier"), ("all", "review_all_none")))
    head = "".join(f'<th scope="col" class="c-{name}">{_unseen(both(key)) if name == "again" else both(key)}</th>' for name, key in COLUMNS.items())
    under = f'<p class="start-foot">{_spans(foot)}</p>' if foot else ""
    return (f'<div class="ia-both start-table" data-has="{" ".join(sorted(has))}">{empty}<div class="start-scroll">'
            f'<table class="ia-table" aria-labelledby="review-week"><thead><tr>{head}</tr></thead><tbody>{"".join(_row(row, reader, folder) for row in rows)}</tbody></table></div>'
            f'{under}</div>')


def _moment(row: Row) -> datetime:
    return row.of.time if isinstance(row.of, aid_status.LookItem) else row.of.opened_at


def _unseen(html: str) -> str:
    """HTML for a screen reader alone."""
    return f'<span class="ia-sr">{html}</span>'


def _row(row: Row, reader: str, folder: str) -> str:
    """A row of the table. The number of the order is the head of the row, and stands in the name of each of its buttons. In a row that opens
    its case file (Row.pressed) it is a button itself, for the keyboard, and the row around it takes a press too, as in the other tables of
    the page (START_JS of aid/review/view_start.py). A long name of a supplier or a document is cut at the end of its cell and has a title;
    the day the case came in has the time as its title."""
    of, item = row.of, isinstance(row.of, aid_status.LookItem)
    if item:                                     # the name of a file is longer than a number, and a document has no supplier
        name = escape(document_name(of.file))
        first = f'<th scope="row" class="c-order" colspan="2"><span{_titled(dict.fromkeys(STRINGS, of.file))}>{name}</span></th>'
    else:
        name = _name(_order(of))
        supplier = of.supplier or ""
        title = _titled(dict.fromkeys(STRINGS, supplier)) if len(supplier) > _WHOLE_NAME else ""
        opens = _titled(_each(lambda language, strings: strings["start_file"].format(tab=strings["overview_tab"])))
        number = f'<button type="button" class="ia-ov-open" data-act="file"{opens}>{name}</button>' if row.pressed else f"<span>{name}</span>"
        first = f'<th scope="row" class="c-order">{number}</th><td class="c-supplier"><span{title}>{escape(supplier)}</span></td>'
    again = "" if not row.again else (
        f'<button type="button" class="ia-icon-btn" data-act="again"{_titled(_each(lambda language, strings: strings["review_recheck"]))}>'
        f'{ICONS["recheck"]}{_unseen(both("start_again", order=_order(of)))}</button>')
    mark = f' <span class="start-quiet">{both("hand_tryout")}</span>' if row.tryout else ""
    tone, state = _state(row, reader)
    came = _titled(_each(lambda language, strings: f"{strings['all_column:time']}: {_moment(row).strftime('%d-%m-%Y %H:%M')}"))
    press = ' class="is-press"' if row.pressed else ""
    return (f'<tr{press} data-case="{escape(of.item_id if item else of.case_id)}" data-view="{IN_VIEW.get(of.state, "")}">'
            f'{first}<td class="c-time"><span{came}>{_moment(row).strftime("%d-%m")}</span></td>'
            f'<td class="c-state">{layout.word(tone, _spans(state))}</td><td class="c-did">{_did(row, reader, folder)}{mark}</td>'
            f'<td class="c-todo">{_todo(row, name, reader, folder)}</td><td class="c-again">{again}</td></tr>')


def _name(words: str | Words) -> str:
    return escape(words) if isinstance(words, str) else _spans(words)


def _state(row: Row, reader: str) -> tuple[str, Words]:
    """The tone and the words of a row's state. A question that did not go out is what matters of a case that waits for its answer; one
    that waits for it is named as its view is, over the table."""
    state = row.of.state
    if state == "waiting" and (row.unsent.filed or row.unsent.failed):
        return "attention", _each(lambda language, strings: strings["start_unsent"])
    if state == "copilot_wait" and reader in aid_status.SERVICE_READERS:
        words = _each(lambda language, strings: strings["state:service_wait"].format(service=aid_status.waits_for(reader, strings)))
    else:
        words = _each(lambda language, strings: strings["start_view:supplier" if state == "waiting" else f"state:{state}"])
    return TONES.get(state, "quiet"), words


def _did(row: Row, reader: str, folder: str) -> str:
    """What the assistant did; of several changes or questions the first is seen, and all of them are the title and what a screen
    reader says. In the view of the cases that wait for a supplier: the day the question left, that it did not, or the folder where it
    lies as a file, behind a wide space, which goes away at the end of a line. So stands what a note on the confirmation of a closed case
    is about, the gravest one, with all of them as its title."""
    if isinstance(row.of, aid_status.LookItem):
        return both("start_did:stuck" if row.of.reason == aid_status.STUCK_KIND else "start_did:look")
    words, whole = did_words(row.of, row.facts, reader)
    seen = _whole_codes(words)
    text = seen if whole is None else f'<span aria-hidden="true"{_titled(whole)}>{seen}</span>{_unseen(_spans(whole))}'
    if row.noted and row.note:
        text += (f'\u2002<span class="ia-tag{"" if row.note in ("freight", "linked") else " tone-attention"} start-note" aria-hidden="true"{_titled(row.noted)}>'
                 f'{both(f"start_note:{row.note}")}</span>{_unseen(_spans(row.noted))}')
    if row.of.state != "waiting":
        return text
    if row.unsent.filed or row.unsent.failed:
        tag = both("start_unsent_file", folder=folder) if row.unsent.filed and folder else both("start_unsent_tag")
        return f'{text}\u2002<span class="ia-tag tone-attention start-out">{tag}</span>'
    if row.facts is not None and row.facts.sent_at is not None:
        return f'{text}\u2002<span class="start-out">{both("start_sent", day=row.facts.sent_at.strftime("%d-%m"))}</span>'
    return text


def _left(row: Row) -> str:
    """What a closed case still asks in Exact, the key after "todo:": its changes to enter, its confirmation to attach, its status to set."""
    return "".join(("closed", "_changes" if row.enter else "", f"_{row.attach}" if row.attach else "")) if row.enter or row.attach else ""


def _todo(row: Row, name: str, reader: str, folder: str) -> str:
    """What the buyer does: a press that opens the case or the place where it is done, or that there is nothing to do, with the
    longer sentence for his state as its title. A question that lies ready as a file he sends himself; one that could not be sent he asks
    himself, since the supplier knows of none."""
    state, about = row.of.state, _unseen(f" {name}")
    stuck = state == "look" and row.of.reason == aid_status.STUCK_KIND
    opens = {"review": "start_do:review", "failed": "start_do:failed", "look": "start_do:failed" if stuck else "start_do:look"}
    if state in opens:
        return layout.link(both(opens[state]) + about, act="open")
    if left := _left(row):
        # the list that holds it: a confirmation alone stands on "Bijvoegen", a view that the switch hand_helpers takes into the first one
        there = f'data-enter-view="{"open" if row.enter else "attach"}" data-order="{escape(row.of.po_number or "")}"'
        return (f'<span {there}{_titled(_each(lambda language, strings: strings[f"todo:{left}"]))}>'
                f'{layout.link(both("hand_tab") + about, go="invoeren")}</span>')
    if state == "copilot_wait" and reader in aid_status.SERVICE_READERS:
        return layout.link(both("start_do:service") + about, go="lezen")
    if state == "waiting" and row.unsent.filed:
        send = _titled(_each(lambda language, strings: strings["start_do:send_long"].format(folder=folder))) if folder else ""
        return f'<span class="start-quiet"{send}>{both("start_do:send")}</span>'
    if state == "waiting" and row.unsent.failed:
        return f'<span class="start-quiet"{_titled(_each(lambda language, strings: strings["start_do:ask_long"]))}>{both("start_do:ask")}</span>'
    long = f"todo:{state}" if state in ("waiting", "waiting_po", "reading", "copilot_wait") else "todo:nothing"
    return f'<span class="start-quiet"{_titled(_each(lambda language, strings: strings[long]))}>{both("start_do:nothing")}</span>'
