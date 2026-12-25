"""What the tabs "Prijslijst" and "Bestanden" of the review page draw themselves (round 3 of the redesign, design of 22 December 2026,
sections 9 and 10): the list of suppliers with what its search finds, the title and the lines of the three steps of the supplier
chosen, and the table of the files handled last. Each function draws HTML from the facts it is given and does not import the page
library, so that it is tested on its own (aid/tests/test_view_lists.py); aid/review/page.py reads the facts and shows the parts.

Every text stands there in both languages (both of aid/review/layout.py), so that the language switch asks the server for nothing, and
every name of a supplier and of a file is escaped, also as the value of an attribute. The rules and the script of the two tabs are in
aid/review/view_lists.py; the script opens and closes the steps, and presses the buttons of the page library.
"""
import itertools
import json
import re
from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from datetime import date, datetime
from html import escape

from aid.pricelist import StoredPrices, is_supplier_name, same_supplier, supplier_named
from aid.review.i18n import STRINGS
from aid.review.intake import Handled
from aid.review.layout import both, button, group, item, link, notice, step_line
from aid.review.list_files import Waiting
from aid.review.pricelist_page import counted, when
from aid.review.rows import ICONS

_READS = itertools.count(1)                                          # each drawing of the comparison gets a number, by which the script sees a new one


def _counted(key: str, count: int) -> str:
    """A count in words in both languages, in the singular for one (counted of aid/review/pricelist_page.py)."""
    return "".join(f'<span lang="{language}">{escape(counted(key, count, language))}</span>' for language in STRINGS)


# --- "Prijslijst": the list of suppliers ---

def side_head_html() -> str:
    """The title of the list, with the words that the script of the tab gives the page library's own controls in the page's
    language (data-words: the search under it and the two drop zones), as JSON by language."""
    words = {language: {"find": strings["pricelist_find"], "placeholder": strings["pricelist_find_placeholder"],
                        "export": strings["pricelist_drop:export"], "list": strings["pricelist_drop:list"]} for language, strings in STRINGS.items()}
    return f'<div class="ia-list-head ia-both" data-words="{escape(json.dumps(words, ensure_ascii=False))}"><h2>{both("pricelist_tab")}</h2></div>'


def suppliers(stored: Iterable[str], known: Iterable[str], chosen: str | None) -> tuple[list[str], list[str]]:
    """The names of the list in its two groups, each by name without regard to case: the suppliers with stored purchase prices, and
    the other suppliers of the settings (known) with the one chosen when neither names it. A name that differs from another one in
    capitals or spaces only is that supplier, and a name that is none (is_supplier_name) is left out."""
    held, others = list(stored), []
    for name in (*known, chosen or ""):
        name = name.strip()
        if name and is_supplier_name(name) and supplier_named(name, [*held, *others]) not in (*held, *others):
            others.append(name)
    return tuple(sorted(names, key=lambda name: (name.casefold(), name)) for names in (held, others))


def suppliers_html(articles: Mapping[str, int], known: Iterable[str], late: Collection[str], year: int, chosen: str | None, typed: str,
                   waits: Collection[str] = ()) -> str:
    """The list of suppliers: the two groups (suppliers), each row with the number of its purchase prices (articles, for the suppliers
    with stored ones) and, for a supplier of `late`, that no price list of it was put on the list this year, or, for one of `waits`, that a
    list that the buyer kept is ready: its first day is here. What is typed in the
    search leaves the names that hold it, with a row on top that adds it as a new supplier while none has that very name. data-query is
    the search that the list answers, and data-enter the name that Enter takes: the supplier with that name, else the only one found,
    else the new one; "" while more than one is found, so that Enter makes no new supplier of a part of a name."""
    wanted = " ".join(typed.split())
    groups = suppliers(articles, known, chosen)
    names = [name for group_names in groups for name in group_names]
    found = [name for name in names if wanted.casefold() in name.casefold()]
    exact, here, valid = supplier_named(wanted, names), supplier_named(chosen, names), is_supplier_name(wanted)
    enter = exact if exact in names else found[0] if len(found) == 1 else "" if found or not valid else wanted

    def row(name: str) -> str:
        count = _counted("pricelist_articles", articles[name]) if name in articles else ""
        ready = any(same_supplier(name, one) for one in waits)
        said = f'<span class="lists-ready">{both("pricelist_list_ready")}</span>' if ready else f'<span class="lists-late">{both("pricelist_no_list", year=year)}</span>'
        second = ("", said) if ready or name in late else None
        return item((escape(name), count), second, value=name, chosen=name == here)

    parts = []
    if wanted and valid and exact not in names:
        parts.append(f'<div class="lists-add">{item((ICONS["plus"] + both("pricelist_add", name=wanted), ""), value=wanted)}</div>')
    if not valid:
        parts.append(f'<p class="ia-text lists-none">{both("pricelist_refused:name")}</p>')
    for key, group_names in zip(("with", "without"), groups):
        if shown := [name for name in group_names if name in found]:
            parts += [group(both(f"pricelist_group:{key}"), len(shown)), *map(row, shown)]
    if not names and not wanted:
        parts.append(f'<p class="ia-text lists-none">{both("pricelist_suppliers_none")}</p>')
    return f'<div class="ia-both" data-query="{escape(typed)}" data-enter="{escape(enter if wanted else "")}">{"".join(parts)}</div>'


# --- "Prijslijst": the supplier chosen and the three steps ---

def title_html(name: str, waits: Iterable[Waiting] = ()) -> str:
    """The title of the work: the supplier chosen, or what the tab is for while none is. Out of sight beside it is what the script of the tab
    puts in its place: the lists that the buyer kept and whose first day is here (waiting of aid/review/list_files.py), at the start of the
    tab those of every supplier and in step 2 that of the supplier chosen."""
    own = [one for one in waits if not name or same_supplier(name, one.supplier)]
    ready = f'<div class="lists-ready-for" hidden>{ready_html(own[:3], bool(name))}</div>' if own else ""
    return f'<h2 class="ia-both">{escape(name) if name else both("pricelist_title_none")}</h2>{ready}'


def ready_html(waits: Iterable[Waiting], chosen: bool) -> str:
    """The notice of the lists that are ready, a line for each with the press that opens it, which the script of the tab passes on to the
    page library's own button. `chosen` says that the supplier is chosen already, so that the line need not name it."""
    def line(one: Waiting) -> str:
        day = date.fromisoformat(one.start).strftime("%d-%m-%Y")
        said = both("pricelist_ready_own", day=day) if chosen else both("pricelist_ready", supplier=one.supplier, day=day)
        kind, sign = ("ia-btn", "") if chosen else ("ia-go", ICONS["chevron"])                # the press of the open supplier, or the link to another
        press = f'<button type="button" class="{kind}" data-act="pricelist-open" data-value="{escape(one.supplier)}">{both("pricelist_ready_open")}{sign}</button>'
        return f'<li><p><b>{said}</b> {escape(one.file)}</p><span class="lists-does">{press}</span></li>'
    return f'<div class="ia-notice tone-done lists-notices ia-both">{ICONS["done"]}<div><ul>{"".join(map(line, waits))}</ul></div></div>'


def notice_html(key: str) -> str:
    """One of the two notices of the tab, its first sentence in bold: that the columns of the export of articles are not set
    ("pricelist_unset"), with "Instellen", or that the stored purchase prices cannot be read ("pricelist_stored_unreadable")."""
    said = {language: strings[key].partition(". ") for language, strings in STRINGS.items()}
    first, rest = ({language: parts[at] + end for language, parts in said.items()} for at, end in ((0, "."), (2, "")))
    unset = key == "pricelist_unset"
    drawn = notice("attention" if unset else "problem", _spans(first), _spans(rest), link(both("other_setup"), act="pricelist-setup") if unset else "")
    return f'<div class="ia-both">{drawn}</div>'


def _step(step: str, number: int, read: str = "", again: str = "", ask: str = "") -> str:
    """The line of a step (step_line of aid/review/layout.py) with, once it is done, what was read behind its name and the press that
    opens it again, and with what the step asks for under it, which the style rules show until it is done. A screen
    reader hears that it is done."""
    name = both(f"pricelist_step:{step}")
    line = step_line(step, number, name, f'{name}<span class="lists-read">{read}<span class="ia-sr">, {both("stair:ok")}</span></span>' if read else "",
                     link(both(again), act=f"pricelist-again:{number}") if again else "")
    return f'<div class="ia-both">{line}{f"""<p class="ia-text lists-ask">{both(ask)}</p>""" if ask else ""}</div>'


def export_step_html(stored: StoredPrices | None, named: bool) -> str:
    """Step 1, the purchase prices from Exact: done with the export filed last, its number of articles and when it came in. `named` says that the
    export names the supplier of each row itself, so that it can be filed without a supplier chosen."""
    read = "" if stored is None else (f'{escape(stored.file)}, <span class="lists-filed">{_counted("pricelist_articles", len(stored.prices))} '
                                      f'{both("pricelist_filed_at", time=when(stored.stored_at))}</span>')
    return _step("export", 1, read, "pricelist_export_again", "pricelist_export_ask_named" if named else "pricelist_export_ask")


def list_step_html(file: str = "") -> str:
    """Step 2, the price list of the supplier: done with the list that was compared, the row of its titles when that is not the first one, and
    its price column. The script of the tab writes the list and that row also before anything was compared, while step 3 asks which price
    applies, and the column that the comparison names."""
    row = f'<span class="lists-row-read">, {both("pricelist_row_read")} <span class="lists-row-no"></span></span>'
    return _step("list", 2, f'<span class="lists-file-read">{escape(file)}</span>{row}<span class="lists-column-read"></span>', "pricelist_list_again", "pricelist_list_ask")


def more_press_html() -> str:
    """The link "Meer keuzes" in step 2, which opens the fields that a list seldom needs. The script writes how many of them hold a value
    behind its name (data-words), so that a choice that counts is never out of sight; data-none is the empty choice of a column field."""
    words = {language: {key: strings[text] for key, text in (("none", "pricelist_more"), ("one", "pricelist_filled_one"), ("many", "pricelist_filled_many"))}
             for language, strings in STRINGS.items()}
    empty = [strings["pricelist_no_column"] for strings in STRINGS.values()]
    return (f'<div class="ia-both lists-more" data-words="{escape(json.dumps(words, ensure_ascii=False))}" data-none="{escape(json.dumps(empty))}">'
            f'<button type="button" class="ia-go" data-act="pricelist-more" aria-expanded="false" aria-controls="pricelist-more"><span>{both("pricelist_more")}</span>'
            f'{ICONS["chevron"]}</button></div>')


def said_signs_html() -> str:
    """The icon beside what the tab says of a list in step 2: that the buyer must do something, or, for a sentence that only tells (it
    starts with words in *...*), the one of information. The style rules show one of the two."""
    return ICONS["attention"] + ICONS["info"]


def asking_html() -> str:
    """Under the questions of a list: that the prices are being compared with the answer just given, while that takes longer than a moment.
    data-first holds the sentences of a view that waits for an answer, which the question itself says already."""
    first = [strings[f"pricelist_tier:{key}"].partition(".")[0].replace("*", "") for strings in STRINGS.values() for key in ("first", "first_quantity")]
    return f'<p class="ia-both lists-busy" data-first="{escape(json.dumps(first, ensure_ascii=False))}">{both("pricelist_busy:view")}</p>'


def compare_step_html() -> str:
    """Step 3, the comparison; its sentence is the page's own part in the place of the table (pricelist_table_empty)."""
    return _step("compare", 3)


def beside_press_html(step: str) -> str:
    """What stands beside the press of a step (export, list or compare): the way back from a step that was opened again, which the last
    step has none of, and the sentence that says what is being done while the press runs."""
    back = f'<div class="ia-both lists-cancel">{button(both("pricelist_cancel"), act="pricelist-cancel", kind="quiet")}</div>' if step != "compare" else ""
    chosen = ""
    if step == "compare":                            # the count of what is ticked, which the script of the tab writes with these words
        keys = ("none", "prices_one", "prices_many", "tasks_one", "tasks_many")
        words = {language: {key: strings[f"pricelist_chosen:{key}"] for key in keys} for language, strings in STRINGS.items()}
        chosen = f'<p class="lists-chosen" data-words="{escape(json.dumps(words, ensure_ascii=False))}"></p>'
    scan = f'<p class="ia-both lists-busy is-scan">{both("pricelist_busy:scan")}</p>' if step == "list" else ""      # a scan takes long: how long
    return f'<div class="lists-beside">{back}{chosen}<p class="ia-both lists-busy">{both(f"pricelist_busy:{step}")}</p>{scan}</div>'


# --- "Prijslijst": the comparison ---

SHOWN = ("all", "price", "new", "absent", "review", "same")          # the groups of the comparison, in the order of the presses above it
_BOLD = re.compile(r"\*\*(.+?)\*\*")


# What stands above the comparison, by the key of its text: how soon it is read (0 first), what it offers to do about it (the press, as the
# script of the tab knows it, and the word of that press), and whether it is always in sight, since it says why prices are held back.
# What is not named here comes last, without a press.
_NOTICES = {
    "pricelist_from_one": (0, "", "", True), "pricelist_from_many": (0, "", "", True), "pricelist_compared_on": (0, "", "", True),
    "pricelist_taxed": (1, "pricelist-field:price", "price", True), "pricelist_two_currencies": (1, "", "", True),
    "pricelist_two_currencies_unnamed": (1, "", "", True), "pricelist_half_currency": (1, "", "", True),
    "pricelist_scan_around": (1, "", "", True), "pricelist_missed": (1, "", "", True), "pricelist_exact_per": (1, "", "", True),
    "pricelist_check_supplier": (2, "pricelist-again:2", "list", False), "pricelist_check_same_file": (2, "pricelist-again:2", "list", False),
    "pricelist_check_older": (2, "pricelist-again:2", "list", False),
    "pricelist_per_other_one": (3, "pricelist-per-piece", "per_piece", False), "pricelist_per_other_many": (3, "pricelist-per-piece", "per_piece", False),
    "pricelist_twice_one": (3, "pricelist-field:quantity", "quantity", False), "pricelist_twice_many": (3, "pricelist-field:quantity", "quantity", False),
    "pricelist_pack_line": (3, "pricelist-field:basis", "basis", False), "pricelist_pair_line": (3, "", "", False),
    "pricelist_check_shift_up": (4, "pricelist-field:price", "price", False), "pricelist_check_shift_down": (4, "pricelist-field:price", "price", False),
    "pricelist_check_later_year": (4, "pricelist-field:price", "price", False), "pricelist_check_discount": (4, "pricelist-field:discount", "discount", False),
    "pricelist_scan_titles": (4, "", "", False), "pricelist_retail": (4, "", "", False),
    "pricelist_list_from": (5, "pricelist-field:list_from", "day", False), "pricelist_list_to": (5, "pricelist-field:list_to", "day", False),
}
_LAST = (5, "", "", False)
_IN_SIGHT = 2                                       # so many notices; the others open with one press


def view_rows(view: Mapping | None) -> dict | None:
    """What a view (the comparison that the page keeps) says of its rows, each in the order of the table: its group (one of SHOWN),
    the article that a tick chooses (pick) or the task (task), "" for none, its place in the list and whether its price is an advisory
    one; with the notices and the facts. The plain comparison offers no choice, and what it has to say stands in the note. None for no
    view."""
    if not view:
        return None
    if "rows" in view:
        rows = [{**row, "group": {"up": "price", "down": "price"}.get(row["group"], row["group"])} for row in view["rows"]]
        per = view["cols"].get("basis")                  # the column that a sentence about prices per pack asks for is chosen: the count per other quantity says the rest
        notices = [line for line in view["notices"] if not (per and getattr(line, "key", "") == "pricelist_pack_line" and f" {per} " in line)]
        return {"rows": rows, "notices": notices, "facts": view["facts"], "start": view.get("start", ""), "asks": view.get("discount_ask", False),
                "column": view["cols"].get("price", ""), "sheet": not view.get("paper")}
    groups = {"unchanged": "same", "unknown article": "new"}
    rows = [{"group": "price" if len(row) == 3 else groups.get(row[1], "review"), "pick": "", "task": "", "place": "", "advisory": False} for row in view["plan"]]
    return {"rows": rows, "notices": [], "facts": [], "column": view["columns"].get("price", "")}


def _drawn(line: str) -> str:
    """What of a sentence of the comparison the page draws (Said of aid/review/list_checks.py); a sentence without a key is drawn whole."""
    return getattr(line, "short", line)


def _does(line: str, about: Mapping) -> tuple:
    """How a sentence stands above the comparison (_NOTICES). A list on paper has no columns to choose from."""
    rank, act, word, holds = _NOTICES.get(getattr(line, "key", ""), _LAST)
    column = act in ("pricelist-field:price", "pricelist-field:basis", "pricelist-field:quantity", "pricelist-field:discount")
    return (rank, "", "", holds) if column and not about.get("sheet", True) else (rank, act, word, holds)


def _notices_html(about: Mapping, strings: Mapping[str, str], offers: bool) -> str:
    """The notices above the comparison as one block with a line for each: what keeps prices off the list and what is wrong with the list
    as a whole first, at most two in sight and the others behind one press that says how many; what holds prices back is always in sight. A
    line has the press that does something about it beside it, a press that the line above it has already only there. The one about the day that the prices start has the two presses of the page
    library's own for it (to compare on that day, and to keep the list until then), which show while those are in the page."""
    lines = sorted((line for line in about["notices"] if _drawn(line)), key=lambda line: _does(line, about)[0])
    parts, folded, beside = [], 0, ""
    for at, line in enumerate(lines):
        rank, act, word, holds = _does(line, about)
        act, beside = "" if act == beside else act, act
        filled = "quiet" if offers or at else "primary"      # the press that gives the first rows to choose from
        press = button(escape(strings[f"pricelist_do:{word}"]), act=act, kind=filled) if word == "per_piece" else link(escape(strings[f"pricelist_do:{word}"]), act=act) if act else ""
        presses, day = press, rank == 0
        if day:
            start = date.fromisoformat(about["start"]).strftime("%d-%m-%Y") if about.get("start") else ""
            other = getattr(line, "key", "") != "pricelist_compared_on" and start
            presses = button(escape(strings["pricelist_compare_day"].format(day=start)), act="pricelist-day", kind=filled) if other else ""
            presses += "" if any("data-day" in part for part in parts) else button(escape(strings["pricelist_remember"]), act="pricelist-remember", kind="quiet")
        away = at >= _IN_SIGHT and not holds
        folded += away
        parts.append(f'<li{" data-more" if away else ""}{" data-day" if day else ""}><p>{_marked(_drawn(line))}</p>{f"""<span class="lists-does">{presses}</span>""" if presses else ""}</li>')
    if not parts:
        return ""
    more = ""
    if folded:
        count = strings["pricelist_notices_one"] if folded == 1 else strings["pricelist_notices_many"].format(n=folded)
        more = (f'<button type="button" class="ia-go lists-notices-more" data-act="pricelist-notices" aria-expanded="false" data-less="{escape(strings["pricelist_notices_less"])}">'
                f'<span>{escape(count)}</span>{ICONS["chevron"]}</button>')
    return f'<div class="ia-notice tone-attention lists-notices">{ICONS["attention"]}<div><ul>{"".join(parts)}</ul>{more}</div></div>'


def _facts_html(about: Mapping, strings: Mapping[str, str]) -> str:
    """How the prices were read, and what else is to be known of them, in one small line; what can be put right has its press."""
    parts = []
    for line in filter(_drawn, about["facts"]):
        _, act, word, _ = _does(line, about)
        parts.append(_marked(_drawn(line)) + (" " + link(escape(strings[f"pricelist_do:{word}"]), act=act) if act else ""))
    return f'<p class="lists-facts">{" ".join(parts)}</p>' if parts else ""


def _marked(text: str) -> str:
    """A sentence with its bold words, escaped."""
    return _BOLD.sub(r"<b>\1</b>", escape(text))


def compared_html(table: Mapping, about: Mapping | None, language: str, done: bool = False) -> str:
    """The comparison as the page draws it, in the language it was made in: a press per group with its count, which leaves the rows of
    that group; the warnings, and the facts behind the prices in one small line; and one table, in which a row that can go on the list
    has its own tick box, in the order of those presses; once it is done a link leads to "In Exact invoeren". `about` is what view_rows gives of the view, None when nothing is known of the rows; `done` is the same
    comparison after its press, without tick boxes. "" for a table without a row."""
    strings, data = STRINGS[language], [row for row in table["data"] if any(row)]
    if not data:
        return ""
    known = about is not None and len(about["rows"]) == len(data)
    facts = about["rows"] if known else [{"group": "", "pick": "", "task": "", "place": "", "advisory": False}] * len(data)
    offers = known and not done and any(row["pick"] or row["task"] for row in facts)
    counts = Counter(row["group"] for row in facts)
    order = {group: at for at, group in enumerate(SHOWN)}                      # what asks something of the buyer first, what is equal last
    rows = sorted(zip(data, facts), key=lambda pair: order.get(pair[1]["group"], len(order)))
    column = strings["pricelist_column_read"].format(title=about["column"]) if about and about.get("column") else ""
    foot = "" if offers or done or not known or "asks" not in about else (
        strings["pricelist_foot:discount"] if about.get("asks") else
        strings["pricelist_foot:day"].format(day=date.fromisoformat(about["start"]).strftime("%d-%m-%Y")) if about.get("start") else strings["pricelist_foot:none"])
    parts = [f'<div class="lists-compare" lang="{language}" data-read="{next(_READS)}" data-show="all"{" data-said" if known and about["facts"] else ""}'
             f'{f""" data-column="{escape(column)}" """.rstrip() if column else ""}{f""" data-foot="{escape(foot)}" """.rstrip() if foot else ""}>']
    if known:
        presses = "".join(f'<button type="button" data-act="pricelist-show:{group}" aria-pressed="{"true" if group == "all" else "false"}">'
                          f'{escape(strings[f"pricelist_show:{group}"])} <b>{len(data) if group == "all" else counts[group]}</b></button>'
                          for group in SHOWN if group == "all" or counts[group])
        shows = f'<div class="lists-shows" role="group" aria-label="{escape(strings["pricelist_show"])}">{presses}</div>'
        parts.append(f'<div class="lists-top">{shows}{link(escape(strings["ended_list"]), go="invoeren") if done else ""}</div>')
        if not done:
            parts.append(_notices_html(about, strings, offers))
            can = sum(1 for row in facts if row["group"] == "price" and row["pick"])
            few = [strings["pricelist_not_all"].format(k=can, n=counts["price"])] if can and can < counts["price"] else []
            parts.append(_facts_html({**about, "facts": [*about["facts"], *few]}, strings) if about["facts"] else "")
    first, *middle, last = table["headers"]
    placed = any(row["place"] for row in facts)
    heads = [f'<th class="ia-enter-box"><label><input type="checkbox"><span class="ia-sr">{escape(strings["pricelist_tick_all"])}</span></label></th>'] if offers else []
    heads += [f'<th scope="col">{escape(first)}</th>', *(f'<th scope="col" class="ia-end-num">{escape(name)}</th>' for name in middle),
              f'<th scope="col" class="lists-came">{escape(last)}</th>']
    heads += [f'<th scope="col" class="lists-place">{escape(strings["pricelist_place"])}</th>'] if placed else []
    parts.append(f'<div class="lists-frame"><table class="ia-table lists-compared"><thead><tr>{"".join(heads)}</tr></thead><tbody>')
    for row, fact in rows:
        parts.append(_compared_row(row, fact, strings, offers, placed))
    parts.append("</tbody></table></div></div>")
    return "".join(parts)


def _compared_row(row: list[str], fact: Mapping, strings: Mapping[str, str], offers: bool, placed: bool) -> str:
    """A row of the comparison: its tick box where it can go on the list, the article, the prices, the outcome with what is to be known of
    it on a second line, and its place in the list."""
    article, *middle, outcome = row
    outcome = outcome.removesuffix(f' · {fact["place"]}') if fact["place"] else outcome
    word, _, more = outcome.partition(" · ")
    chosen = "pick" if fact["pick"] else "task" if fact["task"] else ""
    more = [more] if more else []
    listed = offers and fact["group"] in ("new", "absent") and not chosen and not fact.get("paired")      # a paired row says what it may be
    more += [strings["pricelist_listed"]] if listed else []
    more += [strings["pricelist_advisory"]] if offers and chosen and fact["advisory"] else []      # the buyer sees it where the buyer decides
    box = ""
    if offers:
        name = escape(strings["pricelist_tick_one"].format(article=article, outcome=word))
        tick = f'<label><input type="checkbox" data-{chosen}="{escape(fact[chosen])}"><span class="ia-sr">{name}</span></label>' if chosen else ""
        box = f'<td class="ia-enter-box">{tick}</td>'
    under = f'<small>{escape(" · ".join(more))}</small>' if more else ""
    where = f'<td class="lists-place">{escape(fact["place"])}</td>' if placed else ""
    cells = [escape(cell) for cell in middle]
    if fact.get("how"):                              # the price as it is compared, and under it how it came from the one on the list
        cells[1] = f'{escape(fact["price"])}<small class="lists-how">{"<br>".join(map(escape, fact["how"]))}</small>'
    return (f'<tr data-group="{fact["group"]}">{box}<td class="lists-article">{escape(article)}</td>'
            f'{"".join(f"""<td class="ia-end-num">{cell}</td>""" for cell in cells)}<td class="lists-came">{escape(word)}{under}</td>{where}</tr>')


def facts(asked: str | None, name: str, stored: StoredPrices | None, named: bool) -> str:
    """What the script of the tab must know of the supplier that the parts were drawn for, as JSON: what stood in the supplier's field
    at that moment, by which the script tells a draw for the supplier chosen now from an older one, the supplier it names, whether
    its purchase prices are stored, whether the export names its suppliers itself, and a stamp of the export filed last, which
    another one changes."""
    return json.dumps({"asked": asked or "", "supplier": name, "stored": stored is not None, "named": named,
                       "stamp": f"{stored.stored_at} {len(stored.prices)} {stored.file}" if stored is not None else ""}, ensure_ascii=False)


# --- "Bestanden" ---

def files_title_html() -> str:
    """The title of the tab, above its introduction."""
    return f'<h2 class="ia-both">{both("files_page")}</h2>'


def refresh_html() -> str:
    """"Lijst vernieuwen" beside the title of the list, which the script of the tab passes on to the page library's own button."""
    return f'<div class="ia-both">{button(ICONS["refresh"] + both("refresh"), act="files-refresh", kind="quiet")}</div>'


def handled_html(lines: list[Handled], now: datetime, points: Mapping[str, int], opens: Collection[str]) -> str:
    """The table "Laatst verwerkt" (handled of aid/review/intake.py): when, short for the eye and whole as the title of the cell, the
    file, what the assistant did with it, under that the reason where there is one, which asks for a look when the order was a guess, and
    under that what its case is now: the points left to decide of a case that waits for the buyer (points, by case id), else the word of
    its state, red for a failed one. A line about a case that another file opened tells nothing of that case but its link. A case that the page can open (opens) has its
    link. A file that failed without a case has its own words in red. "" without a line."""
    def row(line: Handled) -> str:
        day, clock = line.time.split(" ")
        date = "" if day == f"{now:%d-%m-%Y}" else f"{day[:5]} "
        left = points.get(line.case, 0) if line.now is None and line.opened else 0
        why = f'<span class="lists-why{" tone-attention" if line.asks else ""}">{_spans(line.why)}</span>' if line.why else ""
        if left:
            under = f'<span class="lists-now tone-attention">{both("files_points_one") if left == 1 else both("files_points", n=left)}</span>'
        elif line.now is not None:
            under = f'<span class="lists-now{" tone-problem" if line.failed else ""}">{_spans(line.now)}</span>'
        else:
            under = ""
        alone = ' class="tone-problem"' if line.failed and line.now is None else ""
        opened = link(both("files_open_case"), act=f"files-case:{line.case}") if line.case in opens else ""
        return (f'<tr><td class="lists-time" title="{escape(line.time)}">{date}<span class="ia-num">{clock}</span></td><td class="lists-file">{escape(line.file)}</td>'
                f'<td><span{alone}>{_spans(line.label)}</span>{why}{under}</td><td class="lists-open">{opened}</td></tr>')

    if not lines:
        return ""
    titles = "".join(f'<th scope="col">{both(f"files_column:{column}")}</th>' for column in ("time", "file", "what"))
    return (f'<table class="ia-table ia-both lists-handled" aria-labelledby="files-done"><thead><tr>{titles}<td></td></tr></thead>'
            f'<tbody>{"".join(map(row, lines))}</tbody></table>')


def _spans(texts: Mapping[str, str]) -> str:
    """A text that is already in both languages, each in a span that names its language, escaped."""
    return "".join(f'<span lang="{language}">{escape(text)}</span>' for language, text in texts.items())
